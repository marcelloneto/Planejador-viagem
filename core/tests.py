from decimal import Decimal
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Veiculo


class VeiculoTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="motorista", password="Password123!")
        self.outro = User.objects.create_user(username="outro", password="Password123!")

    def test_str_veiculo_com_e_sem_alcool(self):
        v1 = Veiculo.objects.create(
            proprietario=self.user,
            apelido="Civic",
            consumo_rodoviario_km_l=Decimal("13.50"),
            eh_proprio=True,
        )
        self.assertIn("13.50 km/L", str(v1))
        self.assertIn("Próprio", str(v1))

        v2 = Veiculo.objects.create(
            proprietario=self.user,
            apelido="Onix Flex",
            consumo_rodoviario_km_l=Decimal("14.00"),
            consumo_alcool_rodoviario_km_l=Decimal("10.00"),
            eh_proprio=False,
        )
        self.assertIn("14.00 Gas / 10.00 Álc", str(v2))
        self.assertIn("Referência/Aluguel", str(v2))

    def test_crud_veiculos_isolado_por_usuario(self):
        self.client.login(username="motorista", password="Password123!")
        resp = self.client.post(
            reverse("core:veiculos"),
            {
                "apelido": "Corolla",
                "modelo": "2023",
                "tipo_combustivel": Veiculo.TipoCombustivel.FLEX,
                "consumo_rodoviario_km_l": "14,50",
                "eh_proprio": "on",
                "ativo": "on",
            },
        )
        self.assertEqual(resp.status_code, 302)
        veiculo = Veiculo.objects.get(apelido="Corolla")
        self.assertEqual(veiculo.proprietario, self.user)

        # Outro usuário não pode excluir
        self.client.login(username="outro", password="Password123!")
        resp_forbidden = self.client.post(reverse("core:excluir_veiculo", args=[veiculo.id]))
        self.assertEqual(resp_forbidden.status_code, 404)
        self.assertTrue(Veiculo.objects.filter(id=veiculo.id).exists())
