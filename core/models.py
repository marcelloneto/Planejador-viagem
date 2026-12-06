from django.db import models
from django.contrib.auth.models import User
from decimal import Decimal


class Veiculo(models.Model):
    class TipoCombustivel(models.TextChoices):
        GASOLINA = 'GASOLINA', 'Gasolina'
        ETANOL = 'ETANOL', 'Etanol'
        DIESEL = 'DIESEL', 'Diesel'
        FLEX = 'FLEX', 'Flex'
        HIBRIDO = 'HIBRIDO', 'Híbrido'
        ELETRICO = 'ELETRICO', 'Elétrico (kWh)'

    proprietario = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='veiculos'
    )
    apelido = models.CharField(
        max_length=100, help_text="Ex: Meu Civic, Hatch 1.0 Aluguel"
    )
    modelo = models.CharField(max_length=100, blank=True)
    eh_proprio = models.BooleanField(default=True, verbose_name="É veículo próprio?")
    tipo_combustivel = models.CharField(
        max_length=15, choices=TipoCombustivel.choices, default=TipoCombustivel.FLEX
    )

    # Consumos Gasolina
    consumo_rodoviario_km_l = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal('12.00'),
        verbose_name="Consumo Gasolina Estrada (km/L)"
    )
    consumo_urbano_km_l = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        verbose_name="Consumo Gasolina Urbano (km/L)"
    )

    # Consumos Álcool / Etanol
    consumo_alcool_rodoviario_km_l = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        verbose_name="Consumo Álcool Estrada (km/L)"
    )
    consumo_alcool_urbano_km_l = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        verbose_name="Consumo Álcool Urbano (km/L)"
    )

    capacidade_tanque_litros = models.DecimalField(
        max_digits=5, decimal_places=1, null=True, blank=True
    )
    ativo = models.BooleanField(default=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Veículo"
        verbose_name_plural = "Veículos"
        ordering = ['-eh_proprio', 'apelido']

    def __str__(self):
        tag = "Próprio" if self.eh_proprio else "Referência/Aluguel"
        if self.consumo_alcool_rodoviario_km_l:
            return f"{self.apelido} ({self.consumo_rodoviario_km_l} Gas / {self.consumo_alcool_rodoviario_km_l} Álc km/L - {tag})"
        return f"{self.apelido} ({self.consumo_rodoviario_km_l} km/L - {tag})"