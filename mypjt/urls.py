"""
URL configuration for mypjt project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from accounts.views import CustomRegisterView 

urlpatterns = [
    path('admin/', admin.site.urls),
    path("api/movies/", include("movies.urls")),
    path("api/community/", include("community.urls")),
    path("api/community/", include("community.urls")),
    path('api/notifications/', include('notifications.urls')),
    path("api/accounts/", include("accounts.urls")),
    path('accounts/', include('dj_rest_auth.urls')),
    # 회원가입: 커스텀 RegisterView 사용
    path('accounts/signup/', CustomRegisterView.as_view(), name='account_signup'),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)