from django.urls import path
from . import views

urlpatterns = [
    path('articles/', views.ArticleListCreateAPIView.as_view(), name='article-list-create'),
    path('articles/popular/', views.popular_articles, name='popular-articles'),
    path('articles/<int:pk>/', views.ArticleDetailAPIView.as_view(), name='article-detail'),
    path('articles/<int:pk>/like/', views.like_article, name='article-like'),
    path('articles/<int:article_pk>/comments/', views.CommentCreateAPIView.as_view(), name='comment-create'),
    path('comments/<int:pk>/', views.CommentDetailAPIView.as_view(), name='comment-detail'),
]