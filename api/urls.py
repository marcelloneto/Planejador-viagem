from django.urls import path
from . import views

app_name = 'api'

urlpatterns = [
    # Auth
    path('auth/me/', views.AuthMeView.as_view(), name='auth_me'),
    path('auth/login/', views.AuthLoginView.as_view(), name='auth_login'),
    path('auth/register/', views.AuthRegisterView.as_view(), name='auth_register'),
    path('auth/logout/', views.AuthLogoutView.as_view(), name='auth_logout'),

    # Veículos
    path('veiculos/', views.VeiculoListCreateView.as_view(), name='veiculos_list'),
    path('veiculos/<int:veiculo_id>/', views.VeiculoDetailView.as_view(), name='veiculos_detail'),

    # Lugares
    path('cidades/', views.CidadeListCreateView.as_view(), name='cidades_list'),
    path('cidades/<int:cidade_id>/', views.CidadeDetailView.as_view(), name='cidades_detail'),
    path('aeroportos/', views.AeroportoListCreateView.as_view(), name='aeroportos_list'),
    path('aeroportos/<int:aeroporto_id>/', views.AeroportoDetailView.as_view(), name='aeroportos_detail'),
    path('rotas/calcular/', views.RotaCalcularView.as_view(), name='rotas_calcular'),
    path('lugares/buscar/', views.BuscaPlacesView.as_view(), name='lugares_buscar'),
    path('lugares/sugestoes/', views.SugestoesPlacesView.as_view(), name='lugares_sugestoes'),

    # Viagens & Simulador
    path('viagens/', views.ViagemListCreateView.as_view(), name='viagens_list'),
    path('viagens/<int:viagem_id>/', views.ViagemDetailView.as_view(), name='viagens_detail'),
    path('viagens/<int:viagem_id>/clima/', views.ViagemClimaView.as_view(), name='viagens_clima'),
    path('viagens/<int:viagem_id>/local-previsto/', views.ViagemLocalPrevistoView.as_view(), name='viagens_local_previsto'),
    path('viagens/<int:viagem_id>/cenarios/', views.ViagemCenariosView.as_view(), name='viagens_cenarios'),
    path('viagens/<int:viagem_id>/cenarios/<str:letra>/', views.ViagemCenariosView.as_view(), name='viagens_cenario_salvar'),
    path('viagens/<int:viagem_id>/toggle/', views.ViagemToggleItemView.as_view(), name='viagens_toggle'),
    path('viagens/<int:viagem_id>/importar-json/', views.ViagemImportarJsonView.as_view(), name='viagens_importar_json'),
    path('viagens/<int:viagem_id>/ia/hospedagem/', views.ViagemExtrairHospedagemIAView.as_view(), name='viagens_ia_hospedagem'),
    path('viagens/<int:viagem_id>/ia/deslocamento/', views.ViagemExtrairDeslocamentoIAView.as_view(), name='viagens_ia_deslocamento'),

    # Itens da viagem
    path('viagens/<int:viagem_id>/deslocamentos/', views.ViagemDeslocamentoCreateView.as_view(), name='deslocamentos_create'),
    path('viagens/<int:viagem_id>/deslocamentos/<int:item_id>/', views.ViagemDeslocamentoDetailView.as_view(), name='deslocamentos_detail'),

    path('viagens/<int:viagem_id>/hospedagens/', views.ViagemHospedagemCreateView.as_view(), name='hospedagens_create'),
    path('viagens/<int:viagem_id>/hospedagens/<int:item_id>/', views.ViagemHospedagemDetailView.as_view(), name='hospedagens_detail'),

    path('viagens/<int:viagem_id>/passeios/', views.ViagemPasseioCreateView.as_view(), name='passeios_create'),
    path('viagens/<int:viagem_id>/passeios/<int:item_id>/', views.ViagemPasseioDetailView.as_view(), name='passeios_detail'),

    path('viagens/<int:viagem_id>/links/', views.ViagemLinkCreateView.as_view(), name='links_create'),
    path('viagens/<int:viagem_id>/links/<int:item_id>/', views.ViagemLinkDetailView.as_view(), name='links_detail'),
]
