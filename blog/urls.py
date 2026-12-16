from django.urls import path

from blog import views
from blog.feeds import LatestEntriesFeed

app_name = 'blog'

urlpatterns = [
    path('', views.blog_view, name='index'),
    path('search/', views.blog_search, name='search'),
    path('following/', views.blog_following, name='following'),
    path('category/<str:cat_name>/', views.blog_view, name='category'),
    path('tag/<str:tag_name>/', views.blog_view, name='tag'),
    path('author/<str:author_username>/', views.blog_view, name='author'),
    path('<int:pid>/', views.blog_single, name='single'),
    path('<int:pid>/like/', views.post_like, name='like'),
    path('<int:pid>/review/', views.post_review, name='review'),
    path('comment/<str:token>/confirm/', views.comment_confirm, name='comment_confirm'),
    path('rss/feed/', LatestEntriesFeed(), name='feed'),
]