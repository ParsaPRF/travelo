from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import F
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.html import strip_tags

from blog.forms import CommentForm
from blog.models import Comment, Post


def excerpt(text, word_limit=20):
    # short text for the cards in the list page. the editor saves rich text so
    # the html tags have to go away first, otherwise a card shows a broken tag
    plain = ' '.join(strip_tags(str(text).replace('<', ' <')).split())
    words = plain.split()
    if len(words) > word_limit:
        return ' '.join(words[:word_limit]) + ' ...'
    return plain


def published_posts():
    # status=True alone is not enough, a post also needs a publish date
    return Post.objects.filter(status=True, published_date__lte=timezone.now())


def blog_view(request, **kwargs):
    posts = published_posts()

    cat_name = kwargs.get('cat_name')
    if cat_name is not None:
        posts = posts.filter(category__name=cat_name)

    author_username = kwargs.get('author_username')
    if author_username is not None:
        posts = posts.filter(author__username=author_username)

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
        'tag_name': tag_name,
    }
    return render(request, 'blog/blog-home.html', context)


def blog_single(request, pid):
    post = get_object_or_404(published_posts(), pk=pid)

    if post.login_require and not request.user.is_authenticated:
        return redirect('accounts:login')

    if request.method == 'POST':
        form = CommentForm(request.POST, post=post)
        if form.is_valid():
            comment = form.save(commit=False)
            # the post comes from the url, not from a hidden field the visitor
            # could change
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

    comments = Comment.objects.filter(post=post, approved=True)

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
        # searching the title as well, content only was a bit useless
        posts = posts.filter(title__icontains=query) | posts.filter(content__icontains=query)
    posts = posts.distinct()

    for post in posts:
        post.excerpt_text = excerpt(post.content, 30)

    paginator = Paginator(posts, 3)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {'posts': page_obj, 'query': query}
    return render(request, 'blog/blog-home.html', context)