from django.urls import path
from . import views

app_name = 'viagens'

urlpatterns = [
    path('', views.lista_viagens, name='lista'),
    path('viagem/<int:viagem_id>/importar-json/', views.importar_json_viagem, name='importar_json'),
    path('viagem/<int:viagem_id>/add-cidade/', views.criar_cidade_rapida, name='add_cidade'),

    # Deslocamentos
    path('viagem/<int:viagem_id>/add-deslocamento/', views.adicionar_deslocamento, name='add_deslocamento'),
    path('viagem/<int:viagem_id>/deslocamento/<int:deslocamento_id>/editar/', views.editar_deslocamento, name='editar_deslocamento'),
    path('viagem/<int:viagem_id>/deslocamento/<int:deslocamento_id>/excluir/', views.excluir_deslocamento, name='excluir_deslocamento'),

    # Hospedagens
    path('viagem/<int:viagem_id>/add-hospedagem/', views.adicionar_hospedagem, name='add_hospedagem'),
    path('viagem/<int:viagem_id>/hospedagem/<int:hospedagem_id>/editar/', views.editar_hospedagem, name='editar_hospedagem'),
    path('viagem/<int:viagem_id>/hospedagem/<int:hospedagem_id>/excluir/', views.excluir_hospedagem, name='excluir_hospedagem'),

    # Passeios
    path('viagem/<int:viagem_id>/add-passeio/', views.adicionar_passeio, name='add_passeio'),
    path('viagem/<int:viagem_id>/passeio/<int:passeio_id>/editar/', views.editar_passeio, name='editar_passeio'),
    path('viagem/<int:viagem_id>/passeio/<int:passeio_id>/excluir/', views.excluir_passeio, name='excluir_passeio'),

    # Links
    path('viagem/<int:viagem_id>/add-link/', views.adicionar_link, name='add_link'),
    path('viagem/<int:viagem_id>/link/<int:link_id>/editar/', views.editar_link, name='editar_link'),
    path('viagem/<int:viagem_id>/link/<int:link_id>/excluir/', views.excluir_link, name='excluir_link'),

    path('viagem/<int:viagem_id>/configuracoes/', views.atualizar_configuracoes_viagem, name='configuracoes'),
    path('viagem/<int:viagem_id>/extrair-hospedagem-ia/', views.extrair_hospedagem_ia, name='extrair_hospedagem_ia'),
    path("<int:viagem_id>/deslocamentos/extrair-ia/", views.extrair_deslocamento_ia, name="extrair_deslocamento_ia"),
]