from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone
from blog.models import Post, Comment
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from blog.forms import CommentForm
from django.contrib import messages
from django.urls import reverse
from django.http import HttpResponseRedirect


def excerpt(text, word_limit=20):
    try:
        words = text.split()
        if len(words) > word_limit:
            return ' '.join(words[:word_limit]) + ' ...'
        return text
    except Exception:
        return text


def blog_view(request, **kwargs):
    posts = Post.objects.filter(status=1, published_date__lte=timezone.now())
    if kwargs.get('cat_name') is not None:
        posts = posts.filter(category__name=kwargs['cat_name'])
    if kwargs.get('author_username') is not None:
        posts = posts.filter(author__username=kwargs['author_username'])
    for post in posts:
        post.excerpt_text = excerpt(post.content, 30)
    if kwargs.get('tag_name') is not None:
        posts = posts.filter(tags__name__in=[kwargs['tag_name']])
    posts = Paginator(posts, 3)
    try:
        page_number = request.GET.get('page')
        posts = posts.get_page(page_number)
    except PageNotAnInteger:
        posts = posts.get_page(1)
    except EmptyPage:
        posts = posts.get_page(1)
    context = {'posts': posts}
    return render(request, 'blog/blog-home.html', context)


def blog_single(request, pid):
    if request.method == 'POST':
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            if not comment.name or comment.name.strip() == "":
                comment.name = "unknown"
            if not comment.subject or comment.subject.strip() == "":
                comment.subject = None
            comment.save()
            messages.add_message(request, messages.SUCCESS, "your ticket submitted successfully")
        else:
            messages.add_message(request, messages.ERROR, "your ticket didn't submit")
    else:
        form = CommentForm()

    posts = Post.objects.filter(status=1, published_date__lte=timezone.now())
    post = get_object_or_404(posts, pk=pid)
    if not post.login_require:
        comments = Comment.objects.filter(post=post.id, approved=True)
        post.counted_views += 1
        post.save()
        prev_post = posts.filter(created_date__lt=post.created_date).order_by('-created_date').first()
        next_post = posts.filter(created_date__gt=post.created_date).order_by('created_date').first()
        form = CommentForm()
        context = {
            'post': post,
            'prev_post': prev_post,
            'next_post': next_post,
            'comments': comments,
            'form': form,
        }
        return render(request, 'blog/blog-single.html', context)
    else:
        return HttpResponseRedirect(reverse('accounts:login'))


def blog_category(request, cat_name):
    posts = Post.objects.filter(status=1)
    posts = posts.filter(category__name=cat_name)
    context = {'posts': posts}
    return render(request, 'blog/blog-home.html', context)


def blog_search(request):
    posts = Post.objects.filter(status=1, published_date__lte=timezone.now())
    if request.method == 'GET':
        if s := request.GET.get('s'):
            posts = posts.filter(content__contains=s)
    context = {'posts': posts}
    return render(request, 'blog/blog-home.html', context)
