from django.contrib import admin
from .models import Cidade, Aeroporto, RotaRodoviaria


@admin.register(Cidade)
class CidadeAdmin(admin.ModelAdmin):
    list_display = ('nome', 'estado', 'pais', 'latitude', 'longitude')
    list_filter = ('estado', 'pais')
    search_fields = ('nome', 'estado')


@admin.register(Aeroporto)
class AeroportoAdmin(admin.ModelAdmin):
    list_display = ('codigo_iata', 'nome', 'cidade')
    search_fields = ('codigo_iata', 'nome', 'cidade__nome')


@admin.register(RotaRodoviaria)
class RotaRodoviariaAdmin(admin.ModelAdmin):
    list_display = ('origem', 'destino', 'distancia_km', 'duracao_horas', 'valor_pedagios', 'fonte_calculo', 'atualizado_em')
    search_fields = ('origem__nome', 'destino__nome')