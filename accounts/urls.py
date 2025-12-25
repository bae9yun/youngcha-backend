from django.urls import path
from . import views

app_name = 'accounts'
urlpatterns = [
    path('profile/', views.profile, name='profile'),
    path('check-username/', views.check_username),
    path('check-email/', views.check_email),
    path('check-nickname/', views.check_nickname),
    path('follow/<int:user_pk>/', views.toggle_follow, name='toggle-follow'),
    path('users/<int:user_pk>/', views.user_profile_detail, name='user-profile-detail'),
    path('users/<int:user_pk>/followers/', views.followers, name='user-followers'),
    path('users/<int:user_pk>/following/', views.following, name='user-following'),
]