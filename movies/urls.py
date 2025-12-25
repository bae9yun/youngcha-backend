from django.urls import path
from . import views

urlpatterns = [
    path("", views.movie_list, name="movie-list"),
    path("genres/", views.genre_list, name="genre-list"),
    path("<int:pk>/", views.movie_detail, name="movie-detail"),
    path('<int:movie_pk>/like/', views.like_movie, name='like_movie'),
    path('<int:movie_pk>/reviews/', views.create_review, name='create_review'),
    path('<int:movie_pk>/reviews/<int:review_pk>/', views.review_update_delete, name='review_update_delete'),
    path('<int:movie_pk>/rating/', views.create_or_update_rating, name='create_or_update_rating'),
    path("<int:movie_pk>/rating/delete/", views.delete_rating, name="delete_rating"), 
    path("<int:movie_pk>/rate-review/", views.rate_and_review, name="rate_and_review"),
    path("people/<int:person_pk>/", views.person_detail, name="person-detail"),
    path("<int:movie_pk>/reviews/<int:review_pk>/like/", views.toggle_review_like, name="toggle_review_like"),
    path('users/<int:user_id>/reviews/', views.user_reviews, name='user-reviews'),
    path('users/<int:user_id>/ratings/', views.user_ratings, name='user-ratings'),
    path('recommendations/hero/', views.hero_recommendations, name='hero-recommendations'),
    path('recommendations/', views.movie_recommendations, name='movie-recommendations'),
]
