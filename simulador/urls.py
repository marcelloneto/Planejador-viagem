from django.urls import path
from . import views

app_name = 'simulador'

urlpatterns = [
    path('viagem/<int:viagem_id>/', views.painel_simulador, name='painel'),
    path('api/viagem/<int:viagem_id>/toggle/', views.api_toggle_item, name='api_toggle'),
    path('api/viagem/<int:viagem_id>/hotel/<int:hotel_id>/diarias/', views.api_atualizar_diarias_hotel, name='api_diarias_hotel'),
]