import secrets

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Avg, Count, F, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.html import strip_tags
from django.views.decorators.http import require_POST

from accounts.models import Follow
from blog.emails import send_comment_confirmation
from blog.forms import CommentForm
from blog.models import Comment, Post, PostLike, PostReview


def excerpt(text, word_limit=20):
    # strip the editor html first, a card should not show half a tag
    plain = ' '.join(strip_tags(str(text).replace('<', ' <')).split())
    words = plain.split()
    if len(words) > word_limit:
        return ' '.join(words[:word_limit]) + ' ...'
    return plain


def with_feedback(posts):
    """Add the like count, the review count and the average stars to each row."""
    return posts.annotate(
        likes_count=Count('likes', distinct=True),
        reviews_count=Count('reviews', distinct=True),
        average_rating=Avg('reviews__stars'),
    ).distinct()


def visible_post(request, pk):
    """The post behind a url, or a 404: same rule as the page itself."""
    post = get_object_or_404(Post, pk=pk)
    if not post.is_published:
        raise Http404('No post matches the given query.')
    if post.is_private and post.author_id != request.user.id:
        raise Http404('No post matches the given query.')
    return post


def published_posts():
    # only posts that are published, already dated, and not marked private
    return Post.objects.filter(
        status=True, published_date__lte=timezone.now(), is_private=False
    )


def archive_metadata(request, page, title, description):
    url = request.build_absolute_uri(request.path)
    if page.number > 1:
        url += f'?page={page.number}'
        title += f' - Page {page.number}'
        description = f'Page {page.number}. {description}'
    return {
        'seo_title': title,
        'seo_description': description,
        'seo_canonical': url,
        'robots': 'index, follow' if page.paginator.count else 'noindex, follow',
    }


def blog_view(request, **kwargs):
    posts = with_feedback(published_posts())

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

    # same newest-first order on every page, so a page boundary can't shuffle
    posts = posts.order_by('-created_date', '-pk')
    # the profile shows a grid, so it fits more than the reading list does
    paginator = Paginator(posts, 6 if author is not None else 3)
    page_obj = paginator.get_page(request.GET.get('page'))

    for post in page_obj:
        post.excerpt_text = excerpt(post.content, 30)

    if author is not None:
        # the author page is a profile, like the one on YouTube: who it is,
        # the numbers, a follow button, then the stories that are public
        is_self = request.user.is_authenticated and request.user == author
        is_following = follows_you = False
        if request.user.is_authenticated and not is_self:
            is_following = Follow.objects.filter(
                follower=request.user, following=author
            ).exists()
            follows_you = Follow.objects.filter(
                follower=author, following=request.user
            ).exists()
        profile = author.profile
        return render(request, 'blog/author-profile.html', {
            'author': author,
            'author_profile': profile,
            'posts': page_obj,
            'posts_count': page_obj.paginator.count,
            'followers_count': Follow.objects.filter(following=author).count(),
            'following_count': Follow.objects.filter(follower=author).count(),
            'is_following': is_following,
            'follows_you': follows_you,
            'is_self': is_self,
            # the share card of a profile is the person, not the site
            **archive_metadata(request, page_obj, profile.display_name,
                               profile.bio or f'Travel stories by {profile.display_name} on Travelo.'),
            'seo_image': request.build_absolute_uri(profile.avatar.url) if profile.avatar else '',
            'og_type': 'profile',
        })

    context = {
        'posts': page_obj,
        'cat_name': cat_name,
        'author_username': author_username,
        'author': author,
        'tag_name': tag_name,
    }
    # a filtered list is its own page: the title says what it holds
    if cat_name:
        context['seo_title'] = 'Stories about {}'.format(cat_name)
        context['seo_description'] = (
            'Every Travelo story filed under {}: what we saw, where we stayed '
            'and what we would do differently.'.format(cat_name)
        )
    elif tag_name:
        context['seo_title'] = f'Stories tagged {tag_name}'
        context['seo_description'] = f'Explore travel stories tagged {tag_name} on Travelo, with routes and tips from our writers.'
    else:
        context['seo_title'] = 'Travel Blog and Trip Reports'
        context['seo_description'] = 'Read the latest Travelo trip reports, from city walks to mountain camps, with routes, places to stay and tips from the road.'
    context.update(archive_metadata(request, page_obj, context['seo_title'], context['seo_description']))
    return render(request, 'blog/blog-home.html', context)


@login_required
def blog_following(request):
    """Everything the people this reader follows have published."""
    posts = (
        with_feedback(published_posts())
        .filter(author__followers__follower=request.user)
        .distinct()
    )
    for post in posts:
        post.excerpt_text = excerpt(post.content, 30)

    posts = posts.order_by('-published_date', '-pk')
    page_obj = Paginator(posts, 6).get_page(request.GET.get('page'))

    return render(request, 'blog/blog-home.html', {
        'posts': page_obj,
        'following': True,
        'following_count': request.user.following.count(),
        # behind the login, so there is nothing for a crawler to index
        'robots': 'noindex, nofollow',
        'seo_title': 'From people you follow',
    })


def blog_single(request, pid):
    post = visible_post(request, pid)

    if post.login_require and not request.user.is_authenticated:
        return redirect('{}?next={}'.format(
            reverse('accounts:login'), post.get_absolute_url()
        ))

    if request.method == 'POST':
        form = CommentForm(request.POST, post=post, user=request.user)
        if form.is_valid():
            comment = form.save(commit=False)
            # the post comes from the url, not the form
            comment.post = post
            if request.user.is_authenticated:
                # like a comment box on YouTube: the account is the identity,
                # and the stars go straight into the post rating
                comment.user = request.user
                comment.name = comment.display_name
                comment.email = request.user.email
                comment.confirmed = True
                comment.save()
                if comment.stars:
                    PostReview.objects.update_or_create(
                        post=post, user=request.user,
                        defaults={'stars': comment.stars},
                    )
                messages.success(
                    request, 'Your comment is saved and waits for approval.',
                )
            else:
                comment.confirmed = False
                comment.confirm_token = secrets.token_urlsafe(32)
                comment.save()
                if send_comment_confirmation(request, comment):
                    messages.success(
                        request,
                        'Almost done: open the link we mailed to {} to keep '
                        'your comment.'.format(comment.email),
                    )
                else:
                    messages.error(
                        request,
                        'We could not send the confirmation mail, please try again later.',
                    )
            return redirect(post.get_absolute_url())
        messages.error(request, 'Your comment was not submitted, please check the form.')
    else:
        form = CommentForm(post=post, user=request.user)

    # count a view once per session so a refresh does not inflate the counter
    counted = request.session.get('counted_posts', [])
    if post.id not in counted:
        Post.objects.filter(pk=post.pk).update(counted_views=F('counted_views') + 1)
        counted.append(post.id)
        request.session['counted_posts'] = counted

    comments = Comment.objects.filter(
        post=post, approved=True, confirmed=True,
    ).select_related('user__profile').prefetch_related('replies__author__profile')

    prev_post = published_posts().filter(
        created_date__lt=post.created_date
    ).order_by('-created_date').first()
    next_post = published_posts().filter(
        created_date__gt=post.created_date
    ).order_by('created_date').first()

    reviews = post.reviews.select_related('user')
    rating = reviews.aggregate(average=Avg('stars'), total=Count('pk'))
    my_review = None
    liked = False
    if request.user.is_authenticated:
        my_review = reviews.filter(user=request.user).first()
        liked = post.likes.filter(user=request.user).exists()

    context = {
        'post': post,
        'prev_post': prev_post,
        'next_post': next_post,
        'comments': comments,
        'form': form,
        'likes_count': post.likes.count(),
        'liked': liked,
        'reviews_count': rating['total'] or 0,
        'average_rating': rating['average'] or 0,
        'my_review': my_review,
        'star_choices': PostReview.STARS,
        'can_review': post.author_id != request.user.id,
        # what a crawler and a share card need to know about this one page
        'seo_title': post.title,
        'seo_description': excerpt(post.content, 30),
        'seo_image': request.build_absolute_uri(post.image_url) if post.image else '',
        'robots': 'noindex, nofollow' if post.is_private or post.login_require else 'index, follow',
        'og_type': 'article',
        'author_url': request.build_absolute_uri(post.author.profile.get_absolute_url())
                      if post.author else '',
    }
    return render(request, 'blog/blog-single.html', context)


@login_required
@require_POST
def post_like(request, pid):
    """Heart a post, or take the heart back."""
    post = visible_post(request, pid)
    like, created = PostLike.objects.get_or_create(post=post, user=request.user)
    if created:
        messages.success(request, 'Saved to your liked stories.')
    else:
        like.delete()
        messages.success(request, 'Removed from your liked stories.')
    return redirect(post.get_absolute_url() + '#feedback')


@login_required
@require_POST
def post_review(request, pid):
    """Give or change the stars on a post; one review per person."""
    post = visible_post(request, pid)
    if post.author_id == request.user.id:
        messages.error(request, 'You cannot review your own story.')
        return redirect(post.get_absolute_url() + '#feedback')

    try:
        stars = int(request.POST.get('stars', ''))
    except (TypeError, ValueError):
        stars = 0
    if stars not in dict(PostReview.STARS):
        messages.error(request, 'Pick a rating between one and five stars.')
        return redirect(post.get_absolute_url() + '#feedback')

    PostReview.objects.update_or_create(
        post=post, user=request.user, defaults={'stars': stars},
    )
    messages.success(request, 'Thanks, your rating is saved.')
    return redirect(post.get_absolute_url() + '#feedback')


def comment_confirm(request, token):
    """The link in the mail: keep the comment, attach the account if it exists."""
    comment = get_object_or_404(Comment, confirm_token=token)
    if comment.confirmed:
        messages.info(request, 'That comment is already confirmed.')
        return redirect(comment.post.get_absolute_url())

    comment.confirm()
    messages.success(
        request,
        'Thanks, your comment is kept and waits for the author to approve it.',
    )
    return redirect(comment.post.get_absolute_url() + '#comments')


def blog_category(request, cat_name):
    return blog_view(request, cat_name=cat_name)


def blog_search(request):
    query = request.GET.get('s', '').strip()
    posts = with_feedback(published_posts())
    if query:
        # title or content
        posts = posts.filter(title__icontains=query) | posts.filter(content__icontains=query)
    posts = posts.distinct()

    for post in posts:
        post.excerpt_text = excerpt(post.content, 30)

    # same newest-first order on every page, so a page boundary can't shuffle
    posts = posts.order_by('-created_date', '-pk')
    paginator = Paginator(posts, 3)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'posts': page_obj,
        'query': query,
        # a result page is a view of the archive, not a page of its own
        'robots': 'noindex, follow',
        'seo_title': 'Search: {}'.format(query) if query else 'Search',
    }
    return render(request, 'blog/blog-home.html', context)