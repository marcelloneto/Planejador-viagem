import json
from datetime import date, datetime
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils.timezone import make_aware

from lugares.models import Cidade
from viagens.models import Deslocamento, Hospedagem, Passeio, Viagem
from .services import calcular_simulacao_viagem


class SimuladorTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="simulador_user", password="Password123!")
        self.client.login(username="simulador_user", password="Password123!")

        self.c_londrina = Cidade.objects.create(nome="Londrina", estado="PR")
        self.c_recife = Cidade.objects.create(nome="Recife", estado="PE")
        self.c_porto = Cidade.objects.create(nome="Porto de Galinhas", estado="PE")

        self.viagem = Viagem.objects.create(
            titulo="Roteiro Pernambuco",
            criador=self.user,
            qtd_viajantes=2,
        )

    def test_simulacao_com_duas_passagens_pela_mesma_cidade_e_grade_24h(self):
        # Londrina -> Recife (10/04 15:00)
        Deslocamento.objects.create(
            viagem=self.viagem,
            origem_cidade=self.c_londrina,
            destino_cidade=self.c_recife,
            meio_transporte=Deslocamento.MeioTransporte.AVIAO,
            data_hora_saida=make_aware(datetime(2027, 4, 10, 11, 0)),
            data_hora_chegada=make_aware(datetime(2027, 4, 10, 15, 0)),
            valor_passagem_unitaria=Decimal("400.00"),
            selecionado=True,
        )
        # Recife -> Porto de Galinhas (12/04 10:00 -> 11:30) -> 2 noites em Recife (10 a 12)
        Deslocamento.objects.create(
            viagem=self.viagem,
            origem_cidade=self.c_recife,
            destino_cidade=self.c_porto,
            meio_transporte=Deslocamento.MeioTransporte.CARRO_ALUGADO,
            distancia_km=Decimal("65.0"),
            data_hora_saida=make_aware(datetime(2027, 4, 12, 10, 0)),
            data_hora_chegada=make_aware(datetime(2027, 4, 12, 11, 30)),
            valor_diaria_aluguel=Decimal("100.00"),
            dias_aluguel=2,
            selecionado=True,
        )
        # Porto -> Recife (14/04 14:30 -> 16:00) -> 2 noites em Porto (12 a 14)
        Deslocamento.objects.create(
            viagem=self.viagem,
            origem_cidade=self.c_porto,
            destino_cidade=self.c_recife,
            meio_transporte=Deslocamento.MeioTransporte.CARRO_ALUGADO,
            distancia_km=Decimal("65.0"),
            data_hora_saida=make_aware(datetime(2027, 4, 14, 14, 30)),
            data_hora_chegada=make_aware(datetime(2027, 4, 14, 16, 0)),
            selecionado=True,
        )
        # Recife -> Londrina (15/04 11:00 -> 15:00) -> 1 noite em Recife (14 a 15)
        Deslocamento.objects.create(
            viagem=self.viagem,
            origem_cidade=self.c_recife,
            destino_cidade=self.c_londrina,
            meio_transporte=Deslocamento.MeioTransporte.AVIAO,
            data_hora_saida=make_aware(datetime(2027, 4, 15, 11, 0)),
            data_hora_chegada=make_aware(datetime(2027, 4, 15, 15, 0)),
            valor_passagem_unitaria=Decimal("400.00"),
            selecionado=True,
        )

        # Hotéis correspondentes a cada parada (2 estadias distintas em Recife!)
        Hospedagem.objects.create(
            viagem=self.viagem,
            cidade=self.c_recife,
            nome="Hotel Recife Ida",
            valor_diaria=Decimal("250.00"),
            quantidade_diarias=2,
            data_checkin=date(2027, 4, 10),
            selecionado=True,
        )
        Hospedagem.objects.create(
            viagem=self.viagem,
            cidade=self.c_porto,
            nome="Hotel Porto",
            valor_diaria=Decimal("500.00"),
            quantidade_diarias=2,
            data_checkin=date(2027, 4, 12),
            selecionado=True,
        )
        Hospedagem.objects.create(
            viagem=self.viagem,
            cidade=self.c_recife,
            nome="Hotel Recife Volta",
            valor_diaria=Decimal("300.00"),
            quantidade_diarias=1,
            data_checkin=date(2027, 4, 14),
            selecionado=True,
        )

        Passeio.objects.create(
            viagem=self.viagem,
            cidade=self.c_porto,
            nome="Jangada",
            data_hora_inicio=make_aware(datetime(2027, 4, 13, 9, 0)),
            duracao_horas=Decimal("2.0"),
            custo_unitario=Decimal("70.00"),
            selecionado=True,
        )

        sim = calcular_simulacao_viagem(self.viagem)
        estadias = sim["estadias_destinos"]
        self.assertEqual(len(estadias), 3)

        # Parada 1 (Recife ida): 2 noites reais, 2 diárias selecionadas (NÃO soma a volta!)
        self.assertEqual(estadias[0]["noites_reais"], 2)
        self.assertEqual(estadias[0]["diarias_selecionadas"], 2)
        self.assertEqual(estadias[0]["alertas"], [])

        # Parada 2 (Porto): 2 noites reais, 2 diárias selecionadas
        self.assertEqual(estadias[1]["noites_reais"], 2)
        self.assertEqual(estadias[1]["diarias_selecionadas"], 2)

        # Parada 3 (Recife volta): 1 noite real, 1 diária selecionada (NÃO soma a ida!)
        self.assertEqual(estadias[2]["noites_reais"], 1)
        self.assertEqual(estadias[2]["diarias_selecionadas"], 1)
        self.assertEqual(estadias[2]["alertas"], [])

        # Grade 24h gerada para 6 dias (10/04 a 15/04), 24 slots por dia
        self.assertEqual(len(sim["cronograma_dias"]), 6)
        self.assertTrue(all(len(d["horas"]) == 24 for d in sim["cronograma_dias"]))

        # Verifica que o passeio aparece na grade do dia 13/04 às 09:00
        dia_13 = next(d for d in sim["cronograma_dias"] if d["data"] == "13/04/2027")
        slot_09 = next(h for h in dia_13["horas"] if h["hora"] == "09:00")
        self.assertEqual(slot_09["status"], "PASSEIO")
        self.assertEqual(slot_09["titulo"], "Jangada")

    def test_diarias_duplicadas_nao_cobrem_noites_distintas(self):
        for origem, destino, dia in (
            (self.c_londrina, self.c_recife, 10),
            (self.c_recife, self.c_londrina, 12),
        ):
            Deslocamento.objects.create(
                viagem=self.viagem, origem_cidade=origem, destino_cidade=destino,
                data_hora_saida=make_aware(datetime(2027, 4, dia, 15)),
                data_hora_chegada=make_aware(datetime(2027, 4, dia, 17)),
            )
        for nome in ('Hotel A', 'Hotel B'):
            Hospedagem.objects.create(
                viagem=self.viagem, cidade=self.c_recife, nome=nome,
                data_checkin=date(2027, 4, 10), valor_diaria=300, selecionado=True,
            )
        simulacao = calcular_simulacao_viagem(self.viagem)
        estadia = simulacao['estadias_destinos'][0]
        self.assertEqual(estadia['diarias_selecionadas'], 2)
        self.assertEqual(estadia['noites_cobertas'], 1)
        self.assertIn('Faltam hospedagens para 1 noite(s) da estadia.', estadia['alertas'])
        self.assertTrue(any('sobrepostos' in aviso for aviso in simulacao['avisos_planejamento']))

    def test_api_toggle_item_deslocamento_hospedagem_e_passeio(self):
        d = Deslocamento.objects.create(
            viagem=self.viagem,
            origem_cidade=self.c_londrina,
            destino_cidade=self.c_recife,
            data_hora_saida=make_aware(datetime(2027, 4, 10, 10, 0)),
            data_hora_chegada=make_aware(datetime(2027, 4, 10, 14, 0)),
            valor_passagem_unitaria=Decimal("300.00"),
            selecionado=True,
        )
        h_sem_data = Hospedagem.objects.create(
            viagem=self.viagem,
            cidade=self.c_recife,
            nome="Hotel Sem Data",
            valor_diaria=Decimal("200.00"),
            quantidade_diarias=2,
            data_checkin=None,
            selecionado=False,
        )
        h_com_data = Hospedagem.objects.create(
            viagem=self.viagem,
            cidade=self.c_recife,
            nome="Hotel Com Data",
            valor_diaria=Decimal("250.00"),
            quantidade_diarias=2,
            data_checkin=date(2027, 4, 10),
            selecionado=False,
        )
        p = Passeio.objects.create(
            viagem=self.viagem,
            cidade=self.c_recife,
            nome="Passeio Catamarã",
            data_hora_inicio=make_aware(datetime(2027, 4, 11, 15, 0)),
            custo_unitario=Decimal("50.00"),
            selecionado=True,
        )

        url_toggle = reverse("simulador:api_toggle", args=[self.viagem.id])

        # 1. Tentar ativar hospedagem sem data -> HTTP 400
        resp_sem_data = self.client.post(
            url_toggle,
            data=json.dumps({"tipo": "hospedagem", "id": h_sem_data.id, "selecionado": True}),
            content_type="application/json",
        )
        self.assertEqual(resp_sem_data.status_code, 400)
        self.assertFalse(resp_sem_data.json()["ok"])

        # 2. Ativar hospedagem com data -> HTTP 200 (sem UnboundLocalError!)
        resp_com_data = self.client.post(
            url_toggle,
            data=json.dumps({"tipo": "hospedagem", "id": h_com_data.id, "selecionado": True}),
            content_type="application/json",
        )
        self.assertEqual(resp_com_data.status_code, 200)
        self.assertTrue(resp_com_data.json()["ok"])
        h_com_data.refresh_from_db()
        self.assertTrue(h_com_data.selecionado)

        # 3. Desativar deslocamento e passeio
        resp_d = self.client.post(
            url_toggle,
            data=json.dumps({"tipo": "deslocamento", "id": d.id, "selecionado": False}),
            content_type="application/json",
        )
        self.assertEqual(resp_d.status_code, 200)
        d.refresh_from_db()
        self.assertFalse(d.selecionado)

        resp_p = self.client.post(
            url_toggle,
            data=json.dumps({"tipo": "passeio", "id": p.id, "selecionado": False}),
            content_type="application/json",
        )
        self.assertEqual(resp_p.status_code, 200)
        p.refresh_from_db()
        self.assertFalse(p.selecionado)

        # 4. JSON inválido -> HTTP 400
        resp_bad = self.client.post(url_toggle, data="{invalido", content_type="application/json")
        self.assertEqual(resp_bad.status_code, 400)

    def test_api_atualizar_diarias_hotel(self):
        h = Hospedagem.objects.create(
            viagem=self.viagem,
            cidade=self.c_recife,
            nome="Hotel Diarias",
            valor_diaria=Decimal("200.00"),
            quantidade_diarias=2,
            taxa_limpeza_ou_servico=Decimal("50.00"),
            data_checkin=date(2027, 4, 10),
            selecionado=True,
        )
        url = reverse("simulador:api_diarias_hotel", args=[self.viagem.id, h.id])
        resp = self.client.post(
            url,
            data=json.dumps({"quantidade_diarias": 5}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["custo_hotel"], 1050.0)
        h.refresh_from_db()
        self.assertEqual(h.quantidade_diarias, 5)

    def test_painel_simulador_renderiza_com_json_script_e_ids_unicos(self):
        resp = self.client.get(reverse("simulador:painel", args=[self.viagem.id]))
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertIn('id="simulacao-data"', html)
        self.assertIn('id="id_hospedagem_nome"', html)
        self.assertIn('id="id_passeio_nome"', html)
