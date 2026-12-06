from django.contrib import admin
from .models import Deslocamento, Hospedagem, HotelCadastro, LinkSalvo, Passeio, Viagem


@admin.register(Viagem)
class ViagemAdmin(admin.ModelAdmin):
    list_display = ('titulo', 'criador', 'qtd_viajantes', 'preco_combustivel_padrao', 'preco_alcool_padrao', 'criado_em')
    filter_horizontal = ('participantes',)


@admin.register(Deslocamento)
class DeslocamentoAdmin(admin.ModelAdmin):
    list_display = ('viagem', 'origem_cidade', 'destino_cidade', 'meio_transporte', 'data_hora_saida', 'data_hora_chegada', 'selecionado')
    list_filter = ('viagem', 'meio_transporte', 'selecionado')


@admin.register(HotelCadastro)
class HotelCadastroAdmin(admin.ModelAdmin):
    list_display = ('nome', 'cidade', 'avaliacao_publica', 'regime_alimentacao', 'atualizado_em')
    list_filter = ('cidade', 'regime_alimentacao')
    search_fields = ('nome', 'nome_normalizado', 'endereco')


@admin.register(Hospedagem)
class HospedagemAdmin(admin.ModelAdmin):
    list_display = ('nome', 'cidade', 'viagem', 'valor_diaria', 'quantidade_diarias', 'avaliacao_publica', 'selecionado')
    list_filter = ('viagem', 'cidade', 'regime_alimentacao', 'selecionado')


@admin.register(Passeio)
class PasseioAdmin(admin.ModelAdmin):
    list_display = ('nome', 'cidade', 'viagem', 'data_hora_inicio', 'duracao_horas', 'selecionado')
    list_filter = ('viagem', 'cidade', 'selecionado')


@admin.register(LinkSalvo)
class LinkSalvoAdmin(admin.ModelAdmin):
    list_display = ('titulo', 'categoria', 'cidade', 'viagem', 'valor_referencia', 'proprietario')
    list_filter = ('categoria', 'viagem')
