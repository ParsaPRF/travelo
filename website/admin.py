from django.contrib import admin

from website.models import Contact, Newsletter, Testimonial


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    date_hierarchy = 'created_date'
    list_display = ('name', 'email', 'subject', 'created_date')
    list_filter = ('created_date',)
    search_fields = ('name', 'email', 'subject', 'message')
    readonly_fields = ('created_date', 'updated_date')


@admin.register(Newsletter)
class NewsletterAdmin(admin.ModelAdmin):
    list_display = ('email', 'created_date')
    search_fields = ('email',)
    readonly_fields = ('created_date',)

@admin.register(Testimonial)
class TestimonialAdmin(admin.ModelAdmin):
    """Moderate the quotes that are shown on the home page."""

    list_display = ('author_name_column', 'quote_excerpt', 'is_published', 'created_date')
    list_filter = ('is_published', 'created_date')
    search_fields = ('quote', 'author__username', 'author__first_name', 'author__last_name')
    list_select_related = ('author',)
    readonly_fields = ('created_date', 'updated_date')
    actions = ('publish', 'unpublish')

    @admin.display(description='author', ordering='author__username')
    def author_name_column(self, obj):
        return obj.author_name

    @admin.display(description='quote')
    def quote_excerpt(self, obj):
        return obj.quote[:80]

    @admin.action(description='Publish the selected testimonials')
    def publish(self, request, queryset):
        updated = queryset.update(is_published=True)
        self.message_user(request, f'{updated} testimonial(s) published.')

    @admin.action(description='Hide the selected testimonials')
    def unpublish(self, request, queryset):
        updated = queryset.update(is_published=False)
        self.message_user(request, f'{updated} testimonial(s) hidden.')
