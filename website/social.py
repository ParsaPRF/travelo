"""Where the social icons in the header and the footer go.

The site does not have accounts of its own on these networks yet, so every icon
points at that network's page about the site's subject - travel - instead of a
dead ``href="#"``.  When real profiles exist, replace the URL here: both the top
bar, the footer and the Instagram thumbnails read this one dict through the
``social_links`` context processor.
"""

SOCIAL_LINKS = {
    # network: the travel page of that network
    'instagram': 'https://www.instagram.com/explore/tags/travel/',
    'linkedin': 'https://www.linkedin.com/feed/hashtag/travel/',
    'facebook': 'https://www.facebook.com/hashtag/travel',
    'x': 'https://x.com/hashtag/travel',
    'pinterest': 'https://www.pinterest.com/search/pins/?q=travel',
    # the same clip the "Enjoy Video" block plays
    'youtube': 'https://www.youtube.com/watch?v=f59dDEk57i0',
}
