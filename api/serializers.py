from decimal import Decimal
from django.contrib.auth.models import User
from rest_framework import serializers

from core.models import Veiculo
from lugares.models import Aeroporto, Cidade
from viagens.models import (
    Deslocamento,
    Hospedagem,
    LinkSalvo,
    Passeio,
    Viagem,
    extrair_url_mapa_embed,
    url_mapa_embed_valida,
)


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'is_staff']


class VeiculoSerializer(serializers.ModelSerializer):
    tipo_combustivel_display = serializers.CharField(
        source='get_tipo_combustivel_display', read_only=True
    )

    class Meta:
        model = Veiculo
        fields = [
            'id', 'apelido', 'modelo', 'eh_proprio', 'tipo_combustivel',
            'tipo_combustivel_display', 'consumo_rodoviario_km_l',
            'consumo_urbano_km_l', 'consumo_alcool_rodoviario_km_l',
            'consumo_alcool_urbano_km_l', 'capacidade_tanque_litros',
            'ativo', 'criado_em',
        ]
        read_only_fields = ['id', 'criado_em']


class AeroportoSerializer(serializers.ModelSerializer):
    cidade_nome = serializers.CharField(source='cidade.nome', read_only=True)
    cidade_estado = serializers.CharField(source='cidade.estado', read_only=True)

    class Meta:
        model = Aeroporto
        fields = ['id', 'cidade', 'cidade_nome', 'cidade_estado', 'nome', 'codigo_iata']


class CidadeSerializer(serializers.ModelSerializer):
    aeroportos = AeroportoSerializer(many=True, read_only=True)

    class Meta:
        model = Cidade
        fields = ['id', 'nome', 'estado', 'pais', 'latitude', 'longitude', 'aeroportos']


class DeslocamentoSerializer(serializers.ModelSerializer):
    origem_cidade_nome = serializers.CharField(source='origem_cidade.nome', read_only=True)
    origem_cidade_estado = serializers.CharField(source='origem_cidade.estado', read_only=True)
    destino_cidade_nome = serializers.CharField(source='destino_cidade.nome', read_only=True)
    destino_cidade_estado = serializers.CharField(source='destino_cidade.estado', read_only=True)
    origem_aeroporto_iata = serializers.CharField(source='origem_aeroporto.codigo_iata', read_only=True, default=None)
    destino_aeroporto_iata = serializers.CharField(source='destino_aeroporto.codigo_iata', read_only=True, default=None)
    meio_transporte_display = serializers.CharField(source='get_meio_transporte_display', read_only=True)
    veiculo_apelido = serializers.CharField(source='veiculo.apelido', read_only=True, default=None)

    duracao_horas = serializers.FloatField(read_only=True)
    preco_gasolina_efetivo = serializers.FloatField(read_only=True)
    preco_alcool_efetivo = serializers.FloatField(read_only=True)
    consumo_gasolina_efetivo = serializers.FloatField(read_only=True)
    consumo_alcool_efetivo = serializers.FloatField(read_only=True)
    custo_gasolina_comparativo = serializers.FloatField(read_only=True)
    custo_alcool_comparativo = serializers.FloatField(read_only=True)
    custo_combustivel_calculado = serializers.FloatField(read_only=True)
    custo_total = serializers.FloatField(read_only=True)

    class Meta:
        model = Deslocamento
        fields = [
            'id', 'viagem', 'origem_cidade', 'origem_cidade_nome', 'origem_cidade_estado',
            'destino_cidade', 'destino_cidade_nome', 'destino_cidade_estado',
            'origem_aeroporto', 'origem_aeroporto_iata',
            'destino_aeroporto', 'destino_aeroporto_iata',
            'origem_place_id', 'destino_place_id',
            'meio_transporte', 'meio_transporte_display', 'companhia_ou_descricao',
            'link_oferta', 'data_hora_saida', 'data_hora_chegada',
            'valor_passagem_unitaria', 'taxas_extras',
            'veiculo', 'veiculo_apelido', 'tipo_combustivel', 'distancia_km',
            'consumo_manual_km_l', 'preco_combustivel_litro', 'preco_alcool_litro',
            'valor_pedagios', 'valor_diaria_aluguel', 'dias_aluguel', 'selecionado',
            'duracao_horas', 'preco_gasolina_efetivo', 'preco_alcool_efetivo',
            'consumo_gasolina_efetivo', 'consumo_alcool_efetivo',
            'custo_gasolina_comparativo', 'custo_alcool_comparativo',
            'custo_combustivel_calculado', 'custo_total',
        ]
        read_only_fields = ['id', 'viagem']

    def validate(self, attrs):
        saida = attrs.get('data_hora_saida', getattr(self.instance, 'data_hora_saida', None))
        chegada = attrs.get('data_hora_chegada', getattr(self.instance, 'data_hora_chegada', None))
        if saida and chegada and chegada <= saida:
            raise serializers.ValidationError({
                'data_hora_chegada': 'A data/hora de chegada deve ser posterior à saída.'
            })
        mudou_rota = False
        for lado in ('origem', 'destino'):
            campo_cidade = f'{lado}_cidade'
            campo_aeroporto = f'{lado}_aeroporto'
            campo_ponto = f'{lado}_place_id'
            cidade = attrs.get(campo_cidade, getattr(self.instance, campo_cidade, None))
            aeroporto = attrs.get(campo_aeroporto)
            if aeroporto and cidade and aeroporto.cidade_id != cidade.pk:
                raise serializers.ValidationError({campo_aeroporto: 'Selecione um aeroporto da cidade informada.'})
            if self.instance and campo_cidade in attrs and cidade != getattr(self.instance, campo_cidade):
                attrs.setdefault(campo_aeroporto, None)
                attrs.setdefault(campo_ponto, '')
                mudou_rota = True
            if self.instance and campo_ponto in attrs and attrs[campo_ponto] != getattr(self.instance, campo_ponto):
                mudou_rota = True
        if mudou_rota:
            attrs.setdefault('distancia_km', Decimal('0.0'))
            attrs.setdefault('valor_pedagios', Decimal('0.00'))
        return attrs


class HospedagemSerializer(serializers.ModelSerializer):
    cidade_nome = serializers.CharField(source='cidade.nome', read_only=True)
    cidade_estado = serializers.CharField(source='cidade.estado', read_only=True)
    regime_alimentacao_display = serializers.CharField(source='get_regime_alimentacao_display', read_only=True)
    custo_total = serializers.FloatField(read_only=True)
    data_checkout_calculada = serializers.DateField(read_only=True)
    url_mapa_embed_efetiva = serializers.CharField(read_only=True)
    url_google_maps_externo = serializers.CharField(read_only=True)
    score_atual = serializers.SerializerMethodField()

    class Meta:
        model = Hospedagem
        fields = [
            'id', 'viagem', 'cidade', 'cidade_nome', 'cidade_estado',
            'nome', 'endereco', 'link_reserva', 'link_mapa_embed', 'google_place_id',
            'url_mapa_embed_efetiva', 'url_google_maps_externo',
            'valor_diaria', 'quantidade_diarias', 'taxa_limpeza_ou_servico',
            'data_checkin', 'data_checkout_calculada',
            'horario_checkin', 'horario_checkout',
            'regime_alimentacao', 'regime_alimentacao_display',
            'distancia_praia_m', 'distancia_centro_m',
            'avaliacao_publica', 'observacoes', 'selecionado',
            'custo_total', 'score_atual',
        ]
        read_only_fields = ['id', 'viagem']

    def get_score_atual(self, obj):
        scores = self.context.get('scores_hospedagens') or {}
        return scores.get(obj.id, 0)

    def validate_link_mapa_embed(self, value):
        if not value:
            return ''
        limpa = extrair_url_mapa_embed(value)
        if not url_mapa_embed_valida(limpa):
            raise serializers.ValidationError(
                'Informe uma URL HTTPS válida de embed (Google Maps, OpenStreetMap ou Bing Maps).'
            )
        return limpa

    def validate_quantidade_diarias(self, value):
        if value < 1:
            raise serializers.ValidationError('A quantidade de diárias deve ser no mínimo 1.')
        return value


class PasseioSerializer(serializers.ModelSerializer):
    cidade_nome = serializers.CharField(source='cidade.nome', read_only=True)
    cidade_estado = serializers.CharField(source='cidade.estado', read_only=True)
    data_hora_fim = serializers.DateTimeField(read_only=True)
    custo_total = serializers.FloatField(read_only=True)

    class Meta:
        model = Passeio
        fields = [
            'id', 'viagem', 'cidade', 'cidade_nome', 'cidade_estado',
            'nome', 'descricao', 'link_referencia', 'link_mapa_embed',
            'data_hora_inicio', 'data_hora_fim', 'duracao_horas',
            'custo_unitario', 'custo_deslocamento_local', 'selecionado',
            'custo_total',
        ]
        read_only_fields = ['id', 'viagem']


class LinkSalvoSerializer(serializers.ModelSerializer):
    cidade_nome = serializers.CharField(source='cidade.nome', read_only=True, default=None)
    categoria_display = serializers.CharField(source='get_categoria_display', read_only=True)

    class Meta:
        model = LinkSalvo
        fields = [
            'id', 'viagem', 'cidade', 'cidade_nome',
            'titulo', 'url', 'categoria', 'categoria_display',
            'valor_referencia', 'observacoes', 'criado_em',
        ]
        read_only_fields = ['id', 'viagem', 'criado_em']


class ViagemListSerializer(serializers.ModelSerializer):
    criador_username = serializers.CharField(source='criador.username', read_only=True)
    total_deslocamentos = serializers.IntegerField(read_only=True, default=0)
    total_hospedagens = serializers.IntegerField(read_only=True, default=0)
    total_passeios = serializers.IntegerField(read_only=True, default=0)
    total_links = serializers.IntegerField(read_only=True, default=0)
    cidade_origem_nome = serializers.StringRelatedField(source='cidade_origem', read_only=True)

    class Meta:
        model = Viagem
        fields = [
            'id', 'titulo', 'descricao', 'criador', 'criador_username',
            'cidade_origem', 'cidade_origem_nome', 'origem_place_id',
            'qtd_viajantes', 'preco_combustivel_padrao', 'preco_alcool_padrao',
            'criado_em', 'atualizado_em',
            'total_deslocamentos', 'total_hospedagens', 'total_passeios', 'total_links',
        ]
        read_only_fields = ['id', 'criador', 'criado_em', 'atualizado_em']

    def validate(self, attrs):
        if (self.instance is None or 'cidade_origem' in attrs) and not attrs.get('cidade_origem'):
            raise serializers.ValidationError({'cidade_origem': 'Informe a cidade de origem do planejamento.'})
        cidade = attrs.get('cidade_origem', getattr(self.instance, 'cidade_origem', None))
        if self.instance and 'cidade_origem' in attrs and cidade != self.instance.cidade_origem:
            attrs.setdefault('origem_place_id', '')
        ponto = attrs.get('origem_place_id', getattr(self.instance, 'origem_place_id', ''))
        if ponto and not cidade:
            raise serializers.ValidationError({'cidade_origem': 'Selecione a cidade do ponto de partida.'})
        return attrs

    def validate_qtd_viajantes(self, value):
        if value < 1:
            raise serializers.ValidationError('Informe pelo menos 1 viajante.')
        return value

    def validate_preco_combustivel_padrao(self, value):
        if value <= Decimal('0.00'):
            raise serializers.ValidationError('O preço da gasolina deve ser maior que zero.')
        return value

    def validate_preco_alcool_padrao(self, value):
        if value <= Decimal('0.00'):
            raise serializers.ValidationError('O preço do álcool deve ser maior que zero.')
        return value
