from django.contrib import admin
from .models import Veiculo

@admin.register(Veiculo)
class VeiculoAdmin(admin.ModelAdmin):
    list_display = ('apelido', 'modelo', 'proprietario', 'eh_proprio', 'tipo_combustivel', 'consumo_rodoviario_km_l', 'ativo')
    list_filter = ('eh_proprio', 'tipo_combustivel', 'ativo')
    search_fields = ('apelido', 'modelo')