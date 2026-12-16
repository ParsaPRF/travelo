from django.contrib import admin

from .models import Follow, PendingSignup, Profile


@admin.register(PendingSignup)
class PendingSignupAdmin(admin.ModelAdmin):
    """Signups waiting for their code: handy when someone says the mail never
    arrived, the row says whether it is expired or locked."""

    list_display = ('username', 'email', 'created_at', 'expires_at', 'attempts')
    list_filter = ('created_at',)
    search_fields = ('username', 'email')
    ordering = ('-created_at',)
    readonly_fields = (
        'username', 'email', 'password_hash', 'code_hash',
        'created_at', 'expires_at', 'attempts',
    )


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'location', 'website', 'updated_at')
    search_fields = ('user__username', 'user__email', 'bio', 'location')
    autocomplete_fields = ('user',)


@admin.register(Follow)
class FollowAdmin(admin.ModelAdmin):
    list_display = ('follower', 'following', 'created_at')
    search_fields = ('follower__username', 'following__username')
    autocomplete_fields = ('follower', 'following')
