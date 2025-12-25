from django.urls import path
from . import views

app_name = 'notifications'
urlpatterns = [
    path('', views.notification_list, name='notification-list'),
    path('unread-count/', views.unread_notification_count, name='unread-notification-count'),
    path('<int:notification_id>/read/', views.mark_notification_as_read, name='mark-notification-as-read'),
    path('<int:notification_id>/delete/', views.delete_notification, name='delete-notification'),
]
