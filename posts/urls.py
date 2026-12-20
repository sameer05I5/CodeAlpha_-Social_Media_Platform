from django.urls import path

from . import views

urlpatterns = [
    path('', views.home_view, name='home'),
    path('explore/', views.explore_view, name='explore'),
    path('posts/create/', views.create_post_view, name='create_post'),
    path('posts/<int:pk>/', views.post_detail_view, name='post_detail'),
    path('posts/<int:pk>/edit/', views.edit_post_view, name='edit_post'),
    path('posts/<int:pk>/delete/', views.delete_post_view, name='delete_post'),
    path('posts/<int:pk>/like/', views.toggle_like_view, name='toggle_like'),
    path('posts/<int:pk>/comment/', views.add_comment_view, name='add_comment'),
    path('comments/<int:pk>/delete/', views.delete_comment_view, name='delete_comment'),
]
