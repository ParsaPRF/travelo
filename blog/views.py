from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from django.db.models import F, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.html import strip_tags

from blog.forms import CommentForm
from blog.models import Comment, Post


def excerpt(text, word_limit=20):
    # strip the editor html first, a card should not show half a tag
    plain = ' '.join(strip_tags(str(text).replace('<', ' <')).split())
    words = plain.split()
    if len(words) > word_limit:
        return ' '.join(words[:word_limit]) + ' ...'
    return plain


def published_posts():
    # only posts that are published, already dated, and not marked private
    return Post.objects.filter(
        status=True, published_date__lte=timezone.now(), is_private=False
    )


def blog_view(request, **kwargs):
    posts = published_posts()

    cat_name = kwargs.get('cat_name')
    if cat_name is not None:
        # a parent category ("Destinations") also brings its countries along
        posts = posts.filter(Q(category__name=cat_name) | Q(category__parent__name=cat_name))

    author = None
    author_username = kwargs.get('author_username')
    if author_username is not None:
        # an unknown name is a 404, not an empty list that looks like a blog
        author = get_object_or_404(get_user_model(), username=author_username)
        posts = posts.filter(author=author)

    tag_name = kwargs.get('tag_name')
    if tag_name is not None:
        posts = posts.filter(tags__name__in=[tag_name])

    # distinct() because filtering on a many-to-many returns the post twice
    posts = posts.distinct()

    for post in posts:
        post.excerpt_text = excerpt(post.content, 30)

    paginator = Paginator(posts, 3)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'posts': page_obj,
        'cat_name': cat_name,
        'author_username': author_username,
        'author': author,
        'tag_name': tag_name,
    }
    return render(request, 'blog/blog-home.html', context)


def blog_single(request, pid):
    post = get_object_or_404(Post, pk=pid)
    # a draft or a post scheduled for later does not exist for a reader yet
    if not post.is_published:
        raise Http404('No post matches the given query.')
    # a private post is the author's own copy of the page, nobody else's
    if post.is_private and post.author_id != request.user.id:
        raise Http404('No post matches the given query.')

    if post.login_require and not request.user.is_authenticated:
        return redirect('accounts:login')

    if request.method == 'POST':
        form = CommentForm(request.POST, post=post)
        if form.is_valid():
            comment = form.save(commit=False)
            # the post comes from the url, not the form
            comment.post = post
            if not comment.name or not comment.name.strip():
                comment.name = 'unknown'
            comment.save()
            messages.success(request, 'Your comment was submitted and waits for approval.')
            return redirect(post.get_absolute_url())
        messages.error(request, 'Your comment was not submitted, please check the form.')
    else:
        form = CommentForm(post=post)

    # count a view once per session so a refresh does not inflate the counter
    counted = request.session.get('counted_posts', [])
    if post.id not in counted:
        Post.objects.filter(pk=post.pk).update(counted_views=F('counted_views') + 1)
        counted.append(post.id)
        request.session['counted_posts'] = counted

    comments = Comment.objects.filter(post=post, approved=True).prefetch_related(
        'replies__author__profile'
    )

    prev_post = published_posts().filter(
        created_date__lt=post.created_date
    ).order_by('-created_date').first()
    next_post = published_posts().filter(
        created_date__gt=post.created_date
    ).order_by('created_date').first()

    context = {
        'post': post,
        'prev_post': prev_post,
        'next_post': next_post,
        'comments': comments,
        'form': form,
    }
    return render(request, 'blog/blog-single.html', context)


def blog_category(request, cat_name):
    return blog_view(request, cat_name=cat_name)


def blog_search(request):
    query = request.GET.get('s', '').strip()
    posts = published_posts()
    if query:
        # title or content
        posts = posts.filter(title__icontains=query) | posts.filter(content__icontains=query)
    posts = posts.distinct()

    for post in posts:
        post.excerpt_text = excerpt(post.content, 30)

    paginator = Paginator(posts, 3)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {'posts': page_obj, 'query': query}
    return render(request, 'blog/blog-home.html', context)