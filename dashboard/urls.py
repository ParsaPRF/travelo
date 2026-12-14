from django.urls import path

from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.overview, name='overview'),
    path('profile/', views.profile_edit, name='profile'),
    path('password/', views.password_change, name='password'),
    path('testimonial/', views.testimonial_edit, name='testimonial'),
    path('posts/', views.post_list, name='post_list'),
    path('posts/new/', views.post_create, name='post_create'),
    path('posts/<int:pk>/', views.post_detail, name='post_detail'),
    path('posts/<int:pk>/edit/', views.post_edit, name='post_edit'),
    path('posts/<int:pk>/delete/', views.post_delete, name='post_delete'),
    path(
        'posts/<int:pk>/login-require/',
        views.post_login_require,
        name='post_login_require',
    ),
    path(
        'posts/<int:pk>/comments/<int:comment_id>/approve/',
        views.comment_approve,
        name='comment_approve',
    ),
    path(
        'posts/<int:pk>/comments/<int:comment_id>/reply/',
        views.comment_reply,
        name='comment_reply',
    ),
]
