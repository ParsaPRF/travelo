from django.contrib import admin
from django_summernote.admin import SummernoteModelAdmin

from blog.models import Category, Comment, CommentReply, Post


@admin.register(Post)
class PostAdmin(SummernoteModelAdmin):
    date_hierarchy = 'created_date'
    empty_value_display = '-empty-'
    list_display = ('title', 'author', 'category_list', 'counted_views', 'status',
                    'is_private', 'login_require', 'published_date', 'created_date')
    list_filter = ('status', 'is_private', 'author', 'category')
    search_fields = ('title', 'content')
    summernote_fields = ('content',)
    filter_horizontal = ('category',)
    autocomplete_fields = ('author',)

    @admin.display(description='categories')
    def category_list(self, obj):
        return ', '.join(c.name for c in obj.category.all())


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    date_hierarchy = 'created_date'
    empty_value_display = '-empty-'
    list_display = ('name', 'post', 'approved', 'created_date')
    list_filter = ('post', 'approved')
    # 'post' is a foreign key, 'post__title' is the actual text to search
    search_fields = ('name', 'email', 'subject', 'message', 'post__title')
    actions = ('approve_comment',)

    @admin.action(description='Approve selected comments')
    def approve_comment(self, request, queryset):
        updated = queryset.update(approved=True)
        self.message_user(request, f'{updated} comment(s) approved.')


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'parent', 'is_parent_column')
    list_filter = ('parent',)
    search_fields = ('name',)
    autocomplete_fields = ('parent',)

    @admin.display(description='group')
    def is_parent_column(self, obj):
        return obj.is_parent


@admin.register(CommentReply)
class CommentReplyAdmin(admin.ModelAdmin):
    list_display = ('author', 'comment', 'created_date')
    search_fields = ('author__username', 'message', 'comment__name')
    autocomplete_fields = ('author', 'comment')
