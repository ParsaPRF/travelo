from datetime import timedelta
from urllib.parse import parse_qs, urlparse

from django.conf import settings
from django.contrib import messages
from django.db.models import Count, Q, Sum
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone

from blog.models import Category, Post
from blog.views import excerpt, with_feedback
from website.forms import ContactForm, NewsletterForm
from website.models import Testimonial

# the clip behind the "Enjoy Video" block
VIDEO_URL = 'https://www.youtube.com/watch?v=f59dDEk57i0'

# the quote carousel: how many slides at most, and what counts as a fresh story
MAX_TESTIMONIALS = 6
NEW_POST_DAYS = 30


def published_posts():
    # same rule as the blog app: published flag, a date in the past, no privacy
    return Post.objects.filter(
        status=True, published_date__lte=timezone.now(), is_private=False
    )


def youtube_id(url):
    parsed = urlparse(url)
    if parsed.hostname and 'youtu.be' in parsed.hostname:
        return parsed.path.strip('/')
    return parse_qs(parsed.query).get('v', [''])[0]


def destination_cards(limit=6):
    # one card per category, most viewed first
    cards = []
    categories = (
        Category.objects
        .annotate(
            place_count=Count(
                'post',
                filter=Q(post__status=True, post__published_date__lte=timezone.now()),
                distinct=True,
            ),
            views=Sum(
                'post__counted_views',
                filter=Q(post__status=True, post__published_date__lte=timezone.now()),
            ),
        )
        .filter(place_count__gt=0)
        .order_by('-views', '-place_count', 'name')[:limit]
    )
    for category in categories:
        post = published_posts().filter(category=category).order_by('-published_date').first()
        cards.append({
            'name': category.name,
            'url': reverse('blog:category', kwargs={'cat_name': category.name}),
            'count': category.place_count,
            'image_url': post.image_url if post else '',
        })
    return cards


def active_posts():
    """Posts that are new or that got feedback, which is how big the carousel is.

    A testimonial is a reaction to the blog, so the home page never shows more
    quotes than there are stories to react to right now.
    """
    now = timezone.now()
    fresh = published_posts().filter(
        published_date__gte=now - timedelta(days=NEW_POST_DAYS)
    )
    discussed = published_posts().filter(comment__approved=True)
    return published_posts().filter(Q(pk__in=fresh) | Q(pk__in=discussed)).distinct()


def home_testimonials():
    """At most one quote per story that is new or has feedback."""
    limit = min(MAX_TESTIMONIALS, active_posts().count())
    if not limit:
        return Testimonial.objects.none()
    return Testimonial.objects.filter(
        is_published=True, author__is_active=True,
    ).select_related('author', 'author__profile')[:limit]


def site_description(destinations):
    """One sentence about the site, naming the countries it has stories on."""
    names = [card['name'] for card in destinations if card.get('name')][:4]
    if not names:
        return settings.SITE_DESCRIPTION
    if len(names) == 1:
        return 'Travel stories about {}: where we stayed and what we would do differently.'.format(names[0])
    return 'Travel stories about {}: where we stayed and what we would do differently next time.'.format(
        ', '.join(names[:-1]) + ' and ' + names[-1]
    )


def index_view(request):
    destinations = destination_cards()
    popular_places = list(
        with_feedback(published_posts())
        .order_by('-counted_views', '-published_date')[:6]
    )
    for post in popular_places:
        post.excerpt_text = excerpt(post.content, 18)

    # logged in readers get a feed of the people they follow, on top of the
    # usual "most read" list
    following_posts = []
    following_count = 0
    if request.user.is_authenticated:
        following_count = request.user.following.count()
        following_posts = list(
            with_feedback(published_posts())
            .filter(author__followers__follower=request.user)
            .order_by('-published_date', '-pk')[:3]
        )
        for post in following_posts:
            post.excerpt_text = excerpt(post.content, 18)

    context = {
        'destinations': destinations,
        'popular_places': popular_places,
        'following_posts': following_posts,
        'following_count': following_count,
        'recent_trips': with_feedback(published_posts()).order_by('-published_date')[:3],
        'testimonials': home_testimonials(),
        'video_url': VIDEO_URL,
        'video_id': youtube_id(VIDEO_URL),
        'posts_count': published_posts().count(),
        # the front page is the site itself; the sentence names the countries
        # it links to, so it is not the same text on every page
        'seo_title': 'Travel Stories, Destinations and Trip Ideas | Travelo',
        'seo_description': site_description(destinations),
    }
    return render(request, 'website/index.html', context)


def about_view(request):
    return render(request, 'website/about.html', {
        'seo_title': 'About Travelo',
        'seo_description': 'Who writes Travelo, how the stories are chosen and why '
                           'we publish the route and not only the view.',
    })


def contact_view(request):
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Your message was sent, thanks!')
            return redirect('website:contact')
        messages.error(request, 'Your message was not sent, please check the form.')
    else:
        form = ContactForm()

    return render(request, 'website/contact.html', {
        'form': form,
        'seo_title': 'Contact Travelo',
        'seo_description': 'Ask the Travelo team about a destination, suggest a travel story or send feedback using our contact form.',
    })


def newsletter_view(request):
    if request.method == 'POST':
        form = NewsletterForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'You are subscribed now.')
        else:
            messages.error(request, 'That email could not be subscribed.')

    # a plain GET (or a direct visit) just goes back home instead of crashing
    return redirect('website:index')
