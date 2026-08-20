from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('api/weather/', views.get_weather_ajax, name='get_weather'),
    path('favorites/', views.favorites_view, name='favorites'),
    path('favorites/add/', views.add_favorite, name='add_favorite'),
    path('favorites/remove/<int:fav_id>/', views.remove_favorite, name='remove_favorite'),
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),
    path('api/test-openmeteo/', views.test_open_meteo, name='test_openmeteo'),
]