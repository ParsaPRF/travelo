from django import template

register = template.Library()


@register.simple_tag
def footer_destinations(limit=6):
    # same categories the home page shows
    from website.views import destination_cards
    return destination_cards(limit)