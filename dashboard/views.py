"""The pages a logged in person gets for their own profile and posts.

Everything here is scoped to `request.user`: the URLs carry post ids, so
every lookup repeats the author filter instead of trusting the number.
"""
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from blog.models import Comment, Post
from website.models import Testimonial

from .forms import (
    COVER_ACCEPT,
    MAX_AVATAR_MB,
    MAX_COVER_MB,
    PostForm,
    ProfileForm,
    ReplyForm,
    TestimonialForm,
)


def _own_post(request, pk):
    """404 instead of a peek at somebody else's post."""
    return get_object_or_404(Post, pk=pk, author=request.user)


def _now():
    return timezone.now()


def _live_posts(user):
    """The posts a reader can see right now: published, dated, not private."""
    return Post.objects.filter(
        author=user, status=True, published_date__lte=_now(), is_private=False
    )


def _scheduled_posts(user):
    """Published flag on, date still in the future."""
    return Post.objects.filter(
        author=user, status=True, published_date__gt=_now()
    )


def _private_posts(user):
    """Live but only for their author."""
    return Post.objects.filter(
        author=user, status=True, published_date__lte=_now(), is_private=True
    )


def _post_counts(user):
    posts = Post.objects.filter(author=user)
    # everything that is not live or scheduled is a draft. Going through pks
    # keeps a row whose status says published but has no date, a NULL
    # comparison would count it twice.
    live = _live_posts(user).values('pk')
    scheduled = _scheduled_posts(user).values('pk')
    private = _private_posts(user).values('pk')
    return {
        'posts': posts,
        'published': live.count(),
        'scheduled': scheduled.count(),
        'private': private.count(),
        # a post is a draft when it is neither live, nor scheduled, nor private
        'drafts': posts.exclude(pk__in=live).exclude(pk__in=scheduled).exclude(pk__in=private).count(),
        'total': posts.count(),
    }


@login_required
def overview(request):
    counts = _post_counts(request.user)
    posts = counts['posts']
    comments = Comment.objects.filter(post__author=request.user)

    profile = request.user.profile
    context = {
        'counts': counts,
        'total_views': posts.aggregate(total=Sum('counted_views'))['total'] or 0,
        'total_comments': comments.count(),
        'pending_comments': comments.filter(approved=False).count(),
        'recent_posts': posts.order_by('-updated_date')[:5],
        'recent_comments': comments.select_related('post').order_by('-created_date')[:5],
        'profile': profile,
        'active': 'overview',
    }
    return render(request, 'dashboard/overview.html', context)


@login_required
def profile_edit(request):
    profile = request.user.profile
    form = ProfileForm(
        request.POST or None,
        request.FILES or None,
        user=request.user,
        instance=profile,
    )
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Your profile is saved.')
        return redirect('dashboard:profile')

    context = {
        'form': form,
        'profile': request.user.profile,
        'max_avatar_mb': MAX_AVATAR_MB,
        'active': 'profile',
    }
    return render(request, 'dashboard/profile.html', context)


@login_required
def password_change(request):
    form = PasswordChangeForm(request.user, request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        # otherwise this browser is logged out by the password change
        update_session_auth_hash(request, user)
        messages.success(request, 'Your password is changed.')
        return redirect('dashboard:profile')

    return render(request, 'dashboard/password.html', {'form': form, 'active': 'password'})


@login_required
def testimonial_edit(request):
    """Write (or rewrite) the one quote this account has on the home page."""
    testimonial = Testimonial.objects.filter(author=request.user).first()
    form = TestimonialForm(request.POST or None, instance=testimonial)
    if request.method == 'POST' and form.is_valid():
        entry = form.save(commit=False)
        entry.author = request.user
        if entry.pk is None:
            # a new quote waits for an editor, exactly like a blog comment
            entry.is_published = False
        entry.save()
        if entry.is_published:
            messages.success(request, 'Your testimonial is saved.')
        else:
            messages.success(
                request,
                'Your testimonial is saved. It shows up once an editor reads it.',
            )
        return redirect('dashboard:testimonial')

    return render(request, 'dashboard/testimonial.html', {
        'form': form,
        'testimonial': testimonial,
        'active': 'testimonial',
    })


def _saved_message(post):
    """Say what just happened, because "saved" hides a schedule."""
    if post.is_scheduled:
        return (
            f'“{post.title}” is scheduled for '
            f'{timezone.localtime(post.published_date):%b %d, %H:%M}.'
        )
    if post.is_private:
        return f'“{post.title}” is saved as a private post.'
    if post.is_published:
        return f'“{post.title}” is live on the blog.'
    return f'“{post.title}” is saved as a draft.'


def _form_context(form, post):
    """Everything the post form needs, including the grouped categories."""
    selected = form['category'].value() or []
    return {
        'form': form,
        'post': post,
        'active': 'posts',
        'category_groups': form.category_groups,
        'selected_category_ids': [str(pk) for pk in selected],
        'cover_accept': COVER_ACCEPT,
        'max_cover_mb': MAX_COVER_MB,
    }


@login_required
def post_list(request):
    counts = _post_counts(request.user)
    posts = counts['posts'].annotate(
        comments_count=Count('comment', distinct=True)
    ).prefetch_related('category')

    live = _live_posts(request.user).values('pk')
    scheduled = _scheduled_posts(request.user).values('pk')
    private = _private_posts(request.user).values('pk')
    tab = request.GET.get('tab', 'all')
    if tab == 'published':
        posts = posts.filter(pk__in=live)
    elif tab == 'scheduled':
        posts = posts.filter(pk__in=scheduled)
    elif tab == 'private':
        posts = posts.filter(pk__in=private)
    elif tab == 'drafts':
        posts = posts.exclude(pk__in=live).exclude(pk__in=scheduled).exclude(pk__in=private)
    else:
        tab = 'all'

    query = request.GET.get('q', '').strip()
    if query:
        posts = posts.filter(Q(title__icontains=query) | Q(content__icontains=query))

    posts = posts.order_by('-created_date')
    page_obj = Paginator(posts, 10).get_page(request.GET.get('page'))

    context = {
        'posts': page_obj,
        'counts': counts,
        'tab': tab,
        'query': query,
        'active': 'posts',
    }
    return render(request, 'dashboard/post_list.html', context)


@login_required
def post_create(request):
    form = PostForm(
        request.POST or None,
        request.FILES or None,
        instance=Post(author=request.user),
    )
    if request.method == 'POST' and form.is_valid():
        post = form.save()
        messages.success(request, _saved_message(post))
        return redirect('dashboard:post_detail', pk=post.pk)

    return render(
        request,
        'dashboard/post_form.html',
        _form_context(form, None),
    )


@login_required
def post_edit(request, pk):
    post = _own_post(request, pk)
    form = PostForm(request.POST or None, request.FILES or None, instance=post)
    if request.method == 'POST' and form.is_valid():
        post = form.save()
        messages.success(request, _saved_message(post))
        return redirect('dashboard:post_detail', pk=post.pk)

    return render(
        request,
        'dashboard/post_form.html',
        _form_context(form, post),
    )


@login_required
@require_POST
def post_login_require(request, pk):
    """The quick switch: turn "only logged in readers" on or off."""
    post = _own_post(request, pk)
    post.login_require = not post.login_require
    post.save(update_fields=['login_require'])
    if post.login_require:
        messages.success(
            request,
            'Only logged in readers now: visitors see the story but the body asks for a login.',
        )
    else:
        messages.success(request, 'The post is public again.')
    return redirect('dashboard:post_detail', pk=post.pk)


@login_required
def post_delete(request, pk):
    post = _own_post(request, pk)
    if request.method == 'POST':
        title = post.title
        post.delete()
        messages.success(request, f'“{title}” is deleted.')
        return redirect('dashboard:post_list')

    return render(
        request,
        'dashboard/post_confirm_delete.html',
        {'post': post, 'active': 'posts'},
    )


@login_required
def post_detail(request, pk):
    post = _own_post(request, pk)
    comments = Comment.objects.filter(post=post).select_related(
        'user__profile'
    ).prefetch_related('replies__author__profile')
    approved = comments.filter(approved=True).count()

    rating = post.reviews.aggregate(average=Avg('stars'), total=Count('pk'))

    context = {
        'post': post,
        'comments': comments,
        'approved_comments': approved,
        'pending_comments': comments.count() - approved,
        'likes_count': post.likes.count(),
        'reviews_count': rating['total'] or 0,
        'average_rating': rating['average'] or 0,
        'reply_form': ReplyForm(),
        'active': 'posts',
    }
    return render(request, 'dashboard/post_detail.html', context)


@login_required
@require_POST
def comment_approve(request, pk, comment_id):
    comment = get_object_or_404(Comment, pk=comment_id, post__author=request.user)
    comment.approved = not comment.approved
    comment.save(update_fields=['approved'])
    messages.success(
        request,
        'The comment is approved and visible on the blog.'
        if comment.approved
        else 'The comment is back to pending, it is hidden from readers.',
    )
    return redirect('dashboard:post_detail', pk=pk)


@login_required
@require_POST
def comment_reply(request, pk, comment_id):
    post = _own_post(request, pk)
    comment = get_object_or_404(Comment, pk=comment_id, post=post)
    form = ReplyForm(request.POST)
    if form.is_valid():
        reply = form.save(commit=False)
        reply.comment = comment
        reply.author = request.user
        reply.save()
        messages.success(request, f'Your answer to {comment.name} is published.')
    else:
        messages.error(request, 'The answer was empty, nothing is published.')
    return redirect('dashboard:post_detail', pk=pk)
