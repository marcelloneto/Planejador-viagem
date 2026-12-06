from django.db import models
from decimal import Decimal


class Cidade(models.Model):
    nome = models.CharField(max_length=120)
    estado = models.CharField(max_length=50, help_text="UF ou Província. Ex: PR, PE, AL")
    pais = models.CharField(max_length=60, default="Brasil")
    codigo_externo = models.CharField(
        max_length=50, blank=True, null=True, unique=True,
        help_text="Código IBGE ou ID de API externa"
    )
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    class Meta:
        verbose_name = "Cidade"
        verbose_name_plural = "Cidades"
        ordering = ['nome', 'estado']
        unique_together = ('nome', 'estado', 'pais')

    def __str__(self):
        return f"{self.nome} - {self.estado}"


class Aeroporto(models.Model):
    cidade = models.ForeignKey(
        Cidade, on_delete=models.CASCADE, related_name='aeroportos'
    )
    nome = models.CharField(max_length=150)
    codigo_iata = models.CharField(
        max_length=3, unique=True, db_index=True,
        help_text="Código IATA de 3 letras. Ex: LDB, REC, MCZ"
    )
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    class Meta:
        verbose_name = "Aeroporto"
        verbose_name_plural = "Aeroportos"
        ordering = ['codigo_iata']

    def save(self, *args, **kwargs):
        self.codigo_iata = self.codigo_iata.upper().strip()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.codigo_iata} - {self.nome} ({self.cidade.nome})"

class RotaRodoviaria(models.Model):
    origem = models.ForeignKey(
        Cidade, on_delete=models.CASCADE, related_name='rotas_origem'
    )
    destino = models.ForeignKey(
        Cidade, on_delete=models.CASCADE, related_name='rotas_destino'
    )
    distancia_km = models.DecimalField(max_digits=7, decimal_places=1)
    duracao_horas = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    valor_pedagios = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))
    fonte_calculo = models.CharField(
        max_length=50, default='Manual',
        help_text="Ex: Google Routes API, OSRM, Manual"
    )
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Rota Rodoviária (Cache)"
        verbose_name_plural = "Rotas Rodoviárias (Cache)"
        unique_together = ('origem', 'destino')

    def __str__(self):
        return f"{self.origem.nome} → {self.destino.nome} ({self.distancia_km} km | Pedágio: R$ {self.valor_pedagios})"