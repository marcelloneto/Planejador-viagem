from django.urls import path
from . import views

app_name = 'core'

urlpatterns = [
    path('veiculos/', views.lista_veiculos, name='veiculos'),
    path('veiculos/<int:veiculo_id>/excluir/', views.excluir_veiculo, name='excluir_veiculo'),
    path('veiculos/<int:veiculo_id>/editar/', views.editar_veiculo, name='editar_veiculo'),
]