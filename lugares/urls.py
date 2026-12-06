from django.urls import path
from . import views

app_name = 'lugares'

urlpatterns = [
    path('', views.gerenciar_lugares, name='gerenciar'),
    path('api/distancia/', views.api_calcular_distancia, name='api_distancia'),
]