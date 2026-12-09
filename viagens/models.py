import os
import re
import unicodedata
from datetime import timedelta
from decimal import Decimal
from urllib.parse import urlencode, urlparse

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from core.models import Veiculo
from lugares.models import Aeroporto, Cidade


DOMINIOS_MAPA_PERMITIDOS = (
    "google.com",
    "google.com.br",
    "openstreetmap.org",
    "bing.com",
)


def normalizar_nome_hotel(texto: str | None) -> str:
    if not texto:
        return ""
    sem_acento = unicodedata.normalize("NFKD", texto)
    ascii_str = sem_acento.encode("ascii", "ignore").decode("ascii").lower()
    return " ".join("".join(ch if ch.isalnum() else " " for ch in ascii_str).split())


def extrair_url_mapa_embed(valor: str | None) -> str:
    """Extrai o atributo src se o usuário colou um <iframe> inteiro e remove espaços."""
    texto = (valor or "").strip()
    if not texto:
        return ""
    match = re.search(r'<iframe[^>]+src=["\']([^"\']+)["\']', texto, flags=re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return texto


def url_mapa_embed_valida(url: str) -> bool:
    if not url:
        return True
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        return False
    host = parsed.hostname.lower()
    return any(host == dom or host.endswith(f".{dom}") for dom in DOMINIOS_MAPA_PERMITIDOS)


def _montar_query_mapa(
    nome: str | None,
    endereco: str | None,
    cidade_nome: str = "",
    cidade_estado: str = "",
) -> str:
    nome_limpo = (nome or "").strip()
    end_limpo = (endereco or "").strip()
    cid_limpo = (cidade_nome or "").strip()
    uf_limpa = (cidade_estado or "").strip()

    partes: list[str] = []
    if nome_limpo and nome_limpo.lower() not in end_limpo.lower():
        partes.append(nome_limpo)
    if end_limpo:
        partes.append(end_limpo)

    texto_atual = " ".join(partes).lower()
    if cid_limpo and cid_limpo.lower() not in texto_atual:
        partes.append(f"{cid_limpo} - {uf_limpa}" if uf_limpa else cid_limpo)
    elif uf_limpa and uf_limpa.lower() not in texto_atual and partes:
        partes.append(uf_limpa)

    return ", ".join(p for p in partes if p)


def gerar_url_mapa_embed(
    nome: str | None,
    endereco: str | None,
    cidade_nome: str = "",
    cidade_estado: str = "",
) -> str:
    query = _montar_query_mapa(nome, endereco, cidade_nome, cidade_estado)
    if not query:
        return ""

    embed_key = os.getenv("GOOGLE_MAPS_EMBED_API_KEY", "").strip()
    if not embed_key and os.getenv("USE_GOOGLE_MAPS_EMBED_API", "").strip().lower() in ("true", "1", "yes"):
        embed_key = os.getenv("GOOGLE_MAPS_API_KEY", "").strip()

    if embed_key:
        params = urlencode({
            "key": embed_key,
            "q": query,
            "language": "pt-BR",
            "zoom": "15",
        })
        return f"https://www.google.com/maps/embed/v1/place?{params}"

    params = urlencode({
        "q": query,
        "z": "15",
        "hl": "pt-BR",
        "output": "embed",
    })
    return f"https://maps.google.com/maps?{params}"


def gerar_url_google_maps_externo(
    nome: str | None,
    endereco: str | None,
    cidade_nome: str = "",
    cidade_estado: str = "",
    place_id: str = "",
) -> str:
    query = _montar_query_mapa(nome, endereco, cidade_nome, cidade_estado)
    if not query:
        return ""
    params = {"api": "1", "query": query}
    if place_id:
        params["query_place_id"] = place_id
    return f"https://www.google.com/maps/search/?{urlencode(params)}"


class Viagem(models.Model):
    titulo = models.CharField(max_length=150)
    descricao = models.TextField(blank=True)
    criador = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='viagens_criadas'
    )
    participantes = models.ManyToManyField(
        User, related_name='viagens_participando', blank=True,
        help_text="Usuários com quem esta viagem é compartilhada"
    )
    cidade_origem = models.ForeignKey(
        Cidade, on_delete=models.PROTECT, null=True, blank=True,
        related_name='viagens_com_origem', verbose_name='Cidade de origem',
    )
    origem_place_id = models.CharField(max_length=512, blank=True, verbose_name='Ponto de partida no Google Maps')
    qtd_viajantes = models.PositiveIntegerField(
        default=1, help_text="Multiplica passagens/ingressos e divide o custo por pessoa"
    )
    preco_combustivel_padrao = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal('6.10'),
        verbose_name="Preço Gasolina Padrão (R$/L)"
    )
    preco_alcool_padrao = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal('4.10'),
        verbose_name="Preço Álcool/Etanol Padrão (R$/L)"
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Viagem"
        verbose_name_plural = "Viagens"
        ordering = ['-criado_em']

    def usuario_tem_acesso(self, user: User) -> bool:
        if not user.is_authenticated:
            return False
        return self.criador_id == user.id or self.participantes.filter(id=user.id).exists()

    @classmethod
    def acessiveis_por(cls, user: User):
        return cls.objects.filter(Q(criador=user) | Q(participantes=user)).distinct()

    def __str__(self):
        return self.titulo


class Deslocamento(models.Model):
    class MeioTransporte(models.TextChoices):
        AVIAO = 'AVIAO', 'Avião'
        CARRO_PROPRIO = 'CARRO_PROPRIO', 'Carro Próprio'
        CARRO_ALUGADO = 'CARRO_ALUGADO', 'Carro Alugado'
        ONIBUS = 'ONIBUS', 'Ônibus'

    class TipoCombustivel(models.TextChoices):
        GASOLINA = 'GASOLINA', 'Gasolina'
        ALCOOL = 'ALCOOL', 'Álcool (Etanol)'

    viagem = models.ForeignKey(
        Viagem, on_delete=models.CASCADE, related_name='deslocamentos'
    )
    origem_cidade = models.ForeignKey(
        Cidade, on_delete=models.PROTECT, related_name='partidas'
    )
    destino_cidade = models.ForeignKey(
        Cidade, on_delete=models.PROTECT, related_name='chegadas'
    )
    origem_aeroporto = models.ForeignKey(
        Aeroporto, on_delete=models.SET_NULL, null=True, blank=True, related_name='voos_saida'
    )
    destino_aeroporto = models.ForeignKey(
        Aeroporto, on_delete=models.SET_NULL, null=True, blank=True, related_name='voos_chegada'
    )
    origem_place_id = models.CharField(max_length=512, blank=True)
    destino_place_id = models.CharField(max_length=512, blank=True)
    meio_transporte = models.CharField(
        max_length=20, choices=MeioTransporte.choices, default=MeioTransporte.AVIAO
    )
    companhia_ou_descricao = models.CharField(max_length=100, blank=True)
    link_oferta = models.URLField(max_length=500, blank=True)

    data_hora_saida = models.DateTimeField()
    data_hora_chegada = models.DateTimeField()

    # Custos: Avião / Ônibus
    valor_passagem_unitaria = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal('0.00')
    )
    taxas_extras = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal('0.00')
    )

    # Custos: Carro
    veiculo = models.ForeignKey(
        Veiculo, on_delete=models.SET_NULL, null=True, blank=True
    )
    tipo_combustivel = models.CharField(
        max_length=15, choices=TipoCombustivel.choices, default=TipoCombustivel.GASOLINA,
        verbose_name="Combustível Utilizado"
    )
    distancia_km = models.DecimalField(
        max_digits=7, decimal_places=1, default=Decimal('0.0')
    )
    consumo_manual_km_l = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True
    )
    preco_combustivel_litro = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        verbose_name="Preço Gasolina neste trecho (opcional)"
    )
    preco_alcool_litro = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        verbose_name="Preço Álcool neste trecho (opcional)"
    )
    valor_pedagios = models.DecimalField(
        max_digits=8, decimal_places=2, default=Decimal('0.00')
    )
    valor_diaria_aluguel = models.DecimalField(
        max_digits=8, decimal_places=2, default=Decimal('0.00')
    )
    dias_aluguel = models.PositiveIntegerField(default=0)

    selecionado = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Deslocamento"
        verbose_name_plural = "Deslocamentos"
        ordering = ['data_hora_saida']

    def clean(self):
        if (
            self.data_hora_saida
            and self.data_hora_chegada
            and self.data_hora_chegada <= self.data_hora_saida
        ):
            raise ValidationError("A data/hora de chegada deve ser posterior à saída.")

    @property
    def duracao_horas(self) -> float:
        delta = self.data_hora_chegada - self.data_hora_saida
        return round(delta.total_seconds() / 3600, 2)

    @property
    def preco_gasolina_efetivo(self) -> Decimal:
        if self.preco_combustivel_litro and self.preco_combustivel_litro > 0:
            return self.preco_combustivel_litro
        return self.viagem.preco_combustivel_padrao

    @property
    def preco_alcool_efetivo(self) -> Decimal:
        if self.preco_alcool_litro and self.preco_alcool_litro > 0:
            return self.preco_alcool_litro
        return self.viagem.preco_alcool_padrao

    @property
    def consumo_gasolina_efetivo(self) -> Decimal:
        if (
            self.tipo_combustivel == self.TipoCombustivel.GASOLINA
            and self.consumo_manual_km_l
            and self.consumo_manual_km_l > 0
        ):
            return self.consumo_manual_km_l
        if self.veiculo and self.veiculo.consumo_rodoviario_km_l > 0:
            return self.veiculo.consumo_rodoviario_km_l
        return Decimal('11.00')

    @property
    def consumo_alcool_efetivo(self) -> Decimal:
        if (
            self.tipo_combustivel == self.TipoCombustivel.ALCOOL
            and self.consumo_manual_km_l
            and self.consumo_manual_km_l > 0
        ):
            return self.consumo_manual_km_l
        if self.veiculo and getattr(self.veiculo, 'consumo_alcool_rodoviario_km_l', None):
            if self.veiculo.consumo_alcool_rodoviario_km_l > 0:
                return self.veiculo.consumo_alcool_rodoviario_km_l
        return round(self.consumo_gasolina_efetivo * Decimal('0.70'), 2)

    @property
    def consumo_efetivo_km_l(self) -> Decimal:
        if self.tipo_combustivel == self.TipoCombustivel.ALCOOL:
            return self.consumo_alcool_efetivo
        return self.consumo_gasolina_efetivo

    @property
    def custo_gasolina_comparativo(self) -> Decimal:
        if self.distancia_km <= 0:
            return Decimal('0.00')
        return round((self.distancia_km / self.consumo_gasolina_efetivo) * self.preco_gasolina_efetivo, 2)

    @property
    def custo_alcool_comparativo(self) -> Decimal:
        if self.distancia_km <= 0:
            return Decimal('0.00')
        return round((self.distancia_km / self.consumo_alcool_efetivo) * self.preco_alcool_efetivo, 2)

    @property
    def custo_combustivel_calculado(self) -> Decimal:
        if self.meio_transporte not in [self.MeioTransporte.CARRO_PROPRIO, self.MeioTransporte.CARRO_ALUGADO]:
            return Decimal('0.00')
        if self.tipo_combustivel == self.TipoCombustivel.ALCOOL:
            return self.custo_alcool_comparativo
        return self.custo_gasolina_comparativo

    @property
    def custo_total(self) -> Decimal:
        if self.meio_transporte in [self.MeioTransporte.AVIAO, self.MeioTransporte.ONIBUS]:
            return round(
                (self.valor_passagem_unitaria * self.viagem.qtd_viajantes) + self.taxas_extras, 2
            )
        custo_aluguel = (
            self.valor_diaria_aluguel * self.dias_aluguel
            if self.meio_transporte == self.MeioTransporte.CARRO_ALUGADO
            else Decimal('0.00')
        )
        return round(
            self.custo_combustivel_calculado + self.valor_pedagios + custo_aluguel, 2
        )

    def __str__(self):
        return f"{self.origem_cidade.nome} -> {self.destino_cidade.nome} ({self.get_meio_transporte_display()})"


class HotelCadastro(models.Model):
    nome = models.CharField(max_length=255)
    nome_normalizado = models.CharField(max_length=255, db_index=True)
    cidade = models.ForeignKey(
        "lugares.Cidade",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="hoteis_cadastrados",
    )
    endereco = models.CharField(max_length=500, blank=True, default="")
    avaliacao_publica = models.DecimalField(max_digits=3, decimal_places=1, null=True, blank=True)
    regime_alimentacao = models.CharField(max_length=30, blank=True, default="")
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["nome"]

    def save(self, *args, **kwargs):
        self.nome_normalizado = normalizar_nome_hotel(self.nome)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.nome


class Hospedagem(models.Model):
    class RegimeAlimentacao(models.TextChoices):
        NENHUM = 'NENHUM', 'Sem alimentação inclusa'
        CAFE_MANHA = 'CAFE_MANHA', 'Café da Manhã'
        MEIA_PENSAO = 'MEIA_PENSAO', 'Meia-Pensão'
        PENSAO_COMPLETA = 'PENSAO_COMPLETA', 'Pensão Completa'
        ALL_INCLUSIVE = 'ALL_INCLUSIVE', 'All Inclusive'

    viagem = models.ForeignKey(
        Viagem, on_delete=models.CASCADE, related_name='hospedagens'
    )
    cidade = models.ForeignKey(
        Cidade, on_delete=models.PROTECT, related_name='hospedagens'
    )
    nome = models.CharField(max_length=150)
    hotel = models.ForeignKey(
        HotelCadastro,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="hospedagens",
    )
    endereco = models.CharField(max_length=255, blank=True)
    link_reserva = models.URLField(max_length=500, blank=True)
    link_mapa_embed = models.TextField(blank=True)
    google_place_id = models.CharField(max_length=512, blank=True)

    # Inventário Flexível (desvinculado de datas fixas)
    valor_diaria = models.DecimalField(max_digits=10, decimal_places=2)
    quantidade_diarias = models.PositiveIntegerField(
        default=1, help_text="Número de noites simuladas para esta hospedagem"
    )
    taxa_limpeza_ou_servico = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal('0.00')
    )
    data_checkin = models.DateField(
        null=True, blank=True,
        verbose_name="Data de Entrada (opcional)",
        help_text="Deixe em branco para encaixar automaticamente na chegada à cidade"
    )
    horario_checkin = models.TimeField(default='14:00')
    horario_checkout = models.TimeField(default='12:00')

    # Critérios de Decisão / Ranking
    regime_alimentacao = models.CharField(
        max_length=20, choices=RegimeAlimentacao.choices, default=RegimeAlimentacao.CAFE_MANHA
    )
    distancia_praia_m = models.PositiveIntegerField(null=True, blank=True)
    distancia_centro_m = models.PositiveIntegerField(null=True, blank=True)
    avaliacao_publica = models.DecimalField(
        max_digits=3, decimal_places=1, default=Decimal('8.0')
    )
    observacoes = models.TextField(blank=True)

    selecionado = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Hospedagem"
        verbose_name_plural = "Hospedagens"
        ordering = ['cidade', 'valor_diaria']

    def clean(self):
        if self.link_mapa_embed:
            url_limpa = extrair_url_mapa_embed(self.link_mapa_embed)
            if not url_mapa_embed_valida(url_limpa):
                raise ValidationError({
                    'link_mapa_embed': (
                        "Informe uma URL HTTPS válida de embed (Google Maps, OpenStreetMap ou Bing Maps)."
                    )
                })
            self.link_mapa_embed = url_limpa

    def save(self, *args, **kwargs):
        update_fields = kwargs.get('update_fields')
        if self.link_mapa_embed and (update_fields is None or 'link_mapa_embed' in update_fields):
            url_limpa = extrair_url_mapa_embed(self.link_mapa_embed)
            self.link_mapa_embed = url_limpa if url_mapa_embed_valida(url_limpa) else ""

        if not self.data_checkin:
            self.selecionado = False

        super().save(*args, **kwargs)

        campos_hotel = {'nome', 'cidade', 'endereco', 'avaliacao_publica', 'regime_alimentacao', 'hotel'}
        if update_fields is None or campos_hotel.intersection(update_fields):
            registrar_hotel_de_hospedagem(self)

    @property
    def custo_total(self) -> Decimal:
        return round(
            (self.valor_diaria * self.quantidade_diarias) + self.taxa_limpeza_ou_servico, 2
        )

    @property
    def data_checkout_calculada(self):
        if self.data_checkin:
            return self.data_checkin + timedelta(days=self.quantidade_diarias)
        return None

    @property
    def url_mapa_embed_efetiva(self) -> str:
        if self.link_mapa_embed:
            limpa = extrair_url_mapa_embed(self.link_mapa_embed)
            if limpa and url_mapa_embed_valida(limpa):
                return limpa
        cidade_nome = self.cidade.nome if self.cidade_id else ""
        cidade_estado = self.cidade.estado if self.cidade_id else ""
        if not (self.endereco or (self.nome and cidade_nome)):
            return ""
        return gerar_url_mapa_embed(self.nome, self.endereco, cidade_nome, cidade_estado)

    @property
    def url_google_maps_externo(self) -> str:
        cidade_nome = self.cidade.nome if self.cidade_id else ""
        cidade_estado = self.cidade.estado if self.cidade_id else ""
        return gerar_url_google_maps_externo(
            self.nome, self.endereco, cidade_nome, cidade_estado, place_id=self.google_place_id,
        )

    @property
    def pontuacao_alimentacao(self) -> float:
        pesos = {
            self.RegimeAlimentacao.NENHUM: 2.0,
            self.RegimeAlimentacao.CAFE_MANHA: 5.5,
            self.RegimeAlimentacao.MEIA_PENSAO: 7.5,
            self.RegimeAlimentacao.PENSAO_COMPLETA: 9.0,
            self.RegimeAlimentacao.ALL_INCLUSIVE: 10.0,
        }
        return pesos.get(self.regime_alimentacao, 5.0)

    @property
    def pontuacao_localizacao(self) -> float:
        notas = []
        if self.distancia_praia_m is not None:
            notas.append(max(0.0, 10.0 - max(0, self.distancia_praia_m - 200) / 300.0))
        if self.distancia_centro_m is not None:
            notas.append(max(0.0, 10.0 - max(0, self.distancia_centro_m - 300) / 400.0))
        return round(sum(notas) / len(notas), 2) if notas else 5.0

    def calcular_score_relativo(self, menor_diaria_cidade: Decimal, maior_diaria_cidade: Decimal) -> float:
        nota_av = float(min(Decimal('10.0'), self.avaliacao_publica))
        if maior_diaria_cidade > menor_diaria_cidade:
            proporcao = float(
                (maior_diaria_cidade - self.valor_diaria) / (maior_diaria_cidade - menor_diaria_cidade)
            )
            nota_preco = proporcao * 10.0
        else:
            nota_preco = 10.0

        score = (
            (nota_av * 0.35) +
            (nota_preco * 0.35) +
            (self.pontuacao_localizacao * 0.15) +
            (self.pontuacao_alimentacao * 0.15)
        )
        return round(score, 2)

    def __str__(self):
        return f"{self.nome} ({self.cidade.nome}) - R$ {self.valor_diaria}/diária"


def registrar_hotel_de_hospedagem(hospedagem: Hospedagem) -> HotelCadastro | None:
    """Cria ou atualiza o registro estável do hotel a partir de uma Hospedagem salva."""
    nome_limpo = (hospedagem.nome or "").strip()
    if not nome_limpo:
        return None

    norm = normalizar_nome_hotel(nome_limpo)
    if not norm:
        return None

    hotel = hospedagem.hotel
    if not hotel:
        qs = HotelCadastro.objects.filter(nome_normalizado=norm)
        if getattr(hospedagem, "cidade_id", None):
            hotel = qs.filter(cidade_id=hospedagem.cidade_id).first() or qs.first()
        else:
            hotel = qs.first()

    if not hotel:
        hotel = HotelCadastro(nome=nome_limpo, nome_normalizado=norm)

    if len(nome_limpo) > len((hotel.nome or "").strip()):
        hotel.nome = nome_limpo

    if getattr(hospedagem, "cidade_id", None) and not hotel.cidade_id:
        hotel.cidade_id = hospedagem.cidade_id

    endereco_novo = (getattr(hospedagem, "endereco", None) or "").strip()
    if endereco_novo and not (hotel.endereco or "").strip():
        hotel.endereco = endereco_novo

    avaliacao_nova = getattr(hospedagem, "avaliacao_publica", None)
    if avaliacao_nova is not None and hotel.avaliacao_publica is None:
        hotel.avaliacao_publica = avaliacao_nova

    regime_novo = (getattr(hospedagem, "regime_alimentacao", None) or "").strip()
    if regime_novo and regime_novo != "NENHUM" and not (hotel.regime_alimentacao or "").strip():
        hotel.regime_alimentacao = regime_novo

    hotel.save()

    if hospedagem.hotel_id != hotel.id:
        hospedagem.hotel = hotel
        Hospedagem.objects.filter(pk=hospedagem.pk).update(hotel=hotel)

    return hotel


class Passeio(models.Model):
    viagem = models.ForeignKey(
        Viagem, on_delete=models.CASCADE, related_name='passeios'
    )
    cidade = models.ForeignKey(
        Cidade, on_delete=models.PROTECT, related_name='passeios'
    )
    nome = models.CharField(max_length=150)
    descricao = models.TextField(blank=True)
    link_referencia = models.URLField(max_length=500, blank=True)
    link_mapa_embed = models.TextField(blank=True)

    data_hora_inicio = models.DateTimeField()
    duracao_horas = models.DecimalField(
        max_digits=4, decimal_places=1, default=Decimal('2.0')
    )
    custo_unitario = models.DecimalField(
        max_digits=8, decimal_places=2, default=Decimal('0.00')
    )
    custo_deslocamento_local = models.DecimalField(
        max_digits=8, decimal_places=2, default=Decimal('0.00')
    )
    selecionado = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Passeio"
        verbose_name_plural = "Passeios"
        ordering = ['data_hora_inicio']

    @property
    def data_hora_fim(self):
        return self.data_hora_inicio + timedelta(hours=float(self.duracao_horas))

    @property
    def custo_total(self) -> Decimal:
        return round(
            (self.custo_unitario * self.viagem.qtd_viajantes) + self.custo_deslocamento_local, 2
        )

    def __str__(self):
        return f"{self.nome} ({self.cidade.nome})"


class LinkSalvo(models.Model):
    class Categoria(models.TextChoices):
        PROMOCAO_VOO = 'PROMOCAO_VOO', 'Promoção / Passagem'
        HOSPEDAGEM = 'HOSPEDAGEM', 'Hotel / Acomodação'
        PASSEIO_ATRATIVO = 'PASSEIO_ATRATIVO', 'Passeio / Atrativo'
        GASTRONOMIA = 'GASTRONOMIA', 'Restaurante / Bar'
        ALUGUEL_CARRO = 'ALUGUEL_CARRO', 'Aluguel de Carro'
        ROTEIRO_DICA = 'ROTEIRO_DICA', 'Dica / Artigo / Vídeo'

    proprietario = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='links_salvos'
    )
    viagem = models.ForeignKey(
        Viagem, on_delete=models.CASCADE, related_name='links_salvos',
        null=True, blank=True
    )
    cidade = models.ForeignKey(
        Cidade, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='links_salvos'
    )
    titulo = models.CharField(max_length=150)
    url = models.URLField(max_length=500)
    categoria = models.CharField(
        max_length=20, choices=Categoria.choices, default=Categoria.ROTEIRO_DICA
    )
    valor_referencia = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Link Salvo"
        verbose_name_plural = "Links Salvos"
        ordering = ['-criado_em']

    def __str__(self):
        return f"[{self.get_categoria_display()}] {self.titulo}"


class CenarioViagem(models.Model):
    class Letra(models.TextChoices):
        A = 'A', 'Combinação A'
        B = 'B', 'Combinação B'

    viagem = models.ForeignKey(Viagem, on_delete=models.CASCADE, related_name='cenarios')
    letra = models.CharField(max_length=1, choices=Letra.choices)
    deslocamentos = models.ManyToManyField(Deslocamento, blank=True)
    hospedagens = models.ManyToManyField(Hospedagem, blank=True)
    passeios = models.ManyToManyField(Passeio, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['viagem', 'letra'], name='cenario_viagem_letra_unica'),
        ]
