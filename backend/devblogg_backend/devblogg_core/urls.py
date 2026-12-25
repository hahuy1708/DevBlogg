from django.urls import path

from . import post_views as views
from .models import ModerationAction


urlpatterns = [
    path('posts/', views.Feed.as_view(), name='feed'),
    path('posts/me/', views.MyPosts.as_view(), name='my_posts'),
    path('posts/me/drafts/', views.MyPosts.as_view(drafts=True), name='my_drafts'),
    path('posts/<uuid:pk>/', views.MyPost.as_view(), name='manage_post'),
    path('posts/<uuid:pk>/publish/', views.PostAction.as_view(), name='submit_post'),
    path('posts/<slug:slug>/', views.Article.as_view(), name='article'),
    path('moderation/queue/', views.Queue.as_view(), name='review_queue'),
    path('moderation/posts/<uuid:pk>/claim/', views.review_action(ModerationAction.CLAIM_POST)),
    path('moderation/posts/<uuid:pk>/release/', views.review_action(ModerationAction.RELEASE_POST)),
    path('moderation/posts/<uuid:pk>/approve/', views.review_action(ModerationAction.APPROVE_POST)),
    path('moderation/posts/<uuid:pk>/reject/', views.review_action(ModerationAction.REJECT_POST)),
]
