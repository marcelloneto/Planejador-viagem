import json
from datetime import date, datetime
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils.timezone import make_aware

from core.models import Veiculo
from lugares.models import Cidade
from .models import (
    Deslocamento,
    Hospedagem,
    HotelCadastro,
    LinkSalvo,
    Passeio,
    Viagem,
    extrair_url_mapa_embed,
    url_mapa_embed_valida,
)
from .services_ia import _buscar_hotel_no_banco


class ViagensModelsEViewsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="marcello", password="Password123!")
        self.client.login(username="marcello", password="Password123!")

        self.c_londrina = Cidade.objects.create(nome="Londrina", estado="PR")
        self.c_recife = Cidade.objects.create(nome="Recife", estado="PE")
        self.c_porto = Cidade.objects.create(nome="Porto de Galinhas", estado="PE")

        self.viagem = Viagem.objects.create(
            titulo="Nordeste 2027",
            criador=self.user,
            qtd_viajantes=2,
            preco_combustivel_padrao=Decimal("6.00"),
            preco_alcool_padrao=Decimal("4.00"),
        )
        self.veiculo = Veiculo.objects.create(
            proprietario=self.user,
            apelido="Civic",
            consumo_rodoviario_km_l=Decimal("12.00"),
            consumo_alcool_rodoviario_km_l=Decimal("8.00"),
        )

    def test_calculos_deslocamento_aviao_onibus_carro_proprio_e_alugado(self):
        saida = make_aware(datetime(2027, 4, 14, 8, 0))
        chegada = make_aware(datetime(2027, 4, 14, 12, 0))

        voo = Deslocamento.objects.create(
            viagem=self.viagem,
            origem_cidade=self.c_londrina,
            destino_cidade=self.c_recife,
            meio_transporte=Deslocamento.MeioTransporte.AVIAO,
            data_hora_saida=saida,
            data_hora_chegada=chegada,
            valor_passagem_unitaria=Decimal("500.00"),
            taxas_extras=Decimal("120.00"),
        )
        # 2 viajantes * 500 + 120 = 1120
        self.assertEqual(voo.custo_total, Decimal("1120.00"))
        self.assertEqual(voo.duracao_horas, 4.0)

        carro_gas = Deslocamento.objects.create(
            viagem=self.viagem,
            origem_cidade=self.c_recife,
            destino_cidade=self.c_porto,
            meio_transporte=Deslocamento.MeioTransporte.CARRO_PROPRIO,
            tipo_combustivel=Deslocamento.TipoCombustivel.GASOLINA,
            veiculo=self.veiculo,
            distancia_km=Decimal("120.0"),
            valor_pedagios=Decimal("15.00"),
            data_hora_saida=saida,
            data_hora_chegada=chegada,
        )
        # 120 km / 12 km/L * R$ 6.00 = R$ 60.00 + R$ 15.00 = R$ 75.00
        self.assertEqual(carro_gas.custo_gasolina_comparativo, Decimal("60.00"))
        # 120 km / 8 km/L * R$ 4.00 = R$ 60.00
        self.assertEqual(carro_gas.custo_alcool_comparativo, Decimal("60.00"))
        self.assertEqual(carro_gas.custo_total, Decimal("75.00"))

        carro_alugado_alc = Deslocamento.objects.create(
            viagem=self.viagem,
            origem_cidade=self.c_recife,
            destino_cidade=self.c_porto,
            meio_transporte=Deslocamento.MeioTransporte.CARRO_ALUGADO,
            tipo_combustivel=Deslocamento.TipoCombustivel.ALCOOL,
            veiculo=self.veiculo,
            distancia_km=Decimal("80.0"),
            valor_pedagios=Decimal("10.00"),
            valor_diaria_aluguel=Decimal("150.00"),
            dias_aluguel=3,
            data_hora_saida=saida,
            data_hora_chegada=chegada,
        )
        # 80 / 8 * 4 = 40 + 10 pedágio + 450 aluguel = 500
        self.assertEqual(carro_alugado_alc.custo_total, Decimal("500.00"))

    def test_deslocamento_clean_com_campos_nulos_e_invalidos(self):
        d_nulo = Deslocamento(viagem=self.viagem, origem_cidade=self.c_londrina, destino_cidade=self.c_recife)
        # Não deve lançar TypeError quando datas são None
        d_nulo.clean()

        d_inv = Deslocamento(
            viagem=self.viagem,
            origem_cidade=self.c_londrina,
            destino_cidade=self.c_recife,
            data_hora_saida=make_aware(datetime(2027, 4, 14, 12, 0)),
            data_hora_chegada=make_aware(datetime(2027, 4, 14, 10, 0)),
        )
        with self.assertRaises(ValidationError):
            d_inv.clean()

    def test_hospedagem_score_custo_e_sanitizacao_mapa(self):
        h1 = Hospedagem.objects.create(
            viagem=self.viagem,
            cidade=self.c_porto,
            nome="Kembali Hotel",
            endereco="Merepe II",
            valor_diaria=Decimal("400.00"),
            quantidade_diarias=3,
            taxa_limpeza_ou_servico=Decimal("50.00"),
            data_checkin=date(2027, 4, 14),
            avaliacao_publica=Decimal("9.4"),
            regime_alimentacao=Hospedagem.RegimeAlimentacao.CAFE_MANHA,
            distancia_praia_m=100,
            selecionado=True,
        )
        self.assertEqual(h1.custo_total, Decimal("1250.00"))
        self.assertEqual(h1.data_checkout_calculada, date(2027, 4, 17))
        score = h1.calcular_score_relativo(Decimal("400.00"), Decimal("800.00"))
        self.assertGreater(score, 8.0)

        # Verifica extração de src de <iframe> e bloqueio de esquemas inválidos
        iframe = '<iframe src="https://www.google.com/maps/embed?pb=123" width="600"></iframe>'
        extraida = extrair_url_mapa_embed(iframe)
        self.assertEqual(extraida, "https://www.google.com/maps/embed?pb=123")
        self.assertTrue(url_mapa_embed_valida(extraida))
        self.assertFalse(url_mapa_embed_valida("javascript:alert(1)"))
        self.assertFalse(url_mapa_embed_valida("https://evil.example.com/embed"))

        # URL automática sem link_mapa_embed manual (sem e com GOOGLE_MAPS_EMBED_API_KEY)
        from unittest.mock import patch
        with patch.dict("os.environ", {"GOOGLE_MAPS_EMBED_API_KEY": "", "USE_GOOGLE_MAPS_EMBED_API": "False"}):
            self.assertTrue(h1.url_mapa_embed_efetiva.startswith("https://maps.google.com/maps?"))
            self.assertIn("output=embed", h1.url_mapa_embed_efetiva)
            self.assertIn("Kembali+Hotel", h1.url_mapa_embed_efetiva)

        with patch.dict("os.environ", {"GOOGLE_MAPS_EMBED_API_KEY": "chave-embed-teste"}):
            self.assertTrue(h1.url_mapa_embed_efetiva.startswith("https://www.google.com/maps/embed/v1/place?"))
            self.assertIn("key=chave-embed-teste", h1.url_mapa_embed_efetiva)

        self.assertTrue(h1.url_google_maps_externo.startswith("https://www.google.com/maps/search/?api=1"))

        # Prioriza link_mapa_embed manual quando informado
        h1.link_mapa_embed = "https://www.google.com/maps/embed?pb=manual"
        self.assertEqual(h1.url_mapa_embed_efetiva, "https://www.google.com/maps/embed?pb=manual")

    def test_passeio_custo_total(self):
        p = Passeio.objects.create(
            viagem=self.viagem,
            cidade=self.c_porto,
            nome="Piscinas Naturais",
            data_hora_inicio=make_aware(datetime(2027, 4, 15, 9, 0)),
            duracao_horas=Decimal("3.0"),
            custo_unitario=Decimal("80.00"),
            custo_deslocamento_local=Decimal("40.00"),
        )
        # 2 viajantes * 80 + 40 = 200
        self.assertEqual(p.custo_total, Decimal("200.00"))

    def test_criar_viagem_via_post(self):
        resp = self.client.post(
            reverse("viagens:lista"),
            {
                "titulo": "Férias Sul",
                "cidade_origem": self.c_londrina.id,
                "qtd_viajantes": "3",
                "preco_combustivel_padrao": "6,25",
                "preco_alcool_padrao": "4,15",
            },
        )
        self.assertEqual(resp.status_code, 302)
        v = Viagem.objects.get(titulo="Férias Sul")
        self.assertEqual(v.qtd_viajantes, 3)
        self.assertEqual(v.preco_combustivel_padrao, Decimal("6.25"))
        self.assertEqual(v.preco_alcool_padrao, Decimal("4.15"))

    def test_adicionar_link_define_proprietario(self):
        resp = self.client.post(
            reverse("viagens:add_link", args=[self.viagem.id]),
            {
                "categoria": LinkSalvo.Categoria.HOSPEDAGEM,
                "cidade": self.c_porto.id,
                "titulo": "Promo Kembali",
                "url": "https://example.com/kembali",
                "valor_referencia": "550.00",
                "observacoes": "Cupom 10%",
            },
        )
        self.assertEqual(resp.status_code, 302)
        link = LinkSalvo.objects.get(titulo="Promo Kembali")
        self.assertEqual(link.proprietario, self.user)
        self.assertEqual(link.viagem, self.viagem)

    def test_editar_hospedagem_redireciona_sem_mensagem_de_erro(self):
        h = Hospedagem.objects.create(
            viagem=self.viagem,
            cidade=self.c_porto,
            nome="Hotel Teste",
            valor_diaria=Decimal("300.00"),
            quantidade_diarias=2,
        )
        resp = self.client.post(
            reverse("viagens:editar_hospedagem", args=[self.viagem.id, h.id]),
            {
                "cidade": self.c_porto.id,
                "nome": "Hotel Teste Atualizado",
                "endereco": "Rua A, 10",
                "data_checkin": "2027-04-14",
                "valor_diaria": "350.00",
                "quantidade_diarias": "3",
                "taxa_limpeza_ou_servico": "0.00",
                "horario_checkin": "14:00",
                "horario_checkout": "12:00",
                "regime_alimentacao": Hospedagem.RegimeAlimentacao.CAFE_MANHA,
                "avaliacao_publica": "9.0",
                "selecionado": "on",
            },
            follow=True,
        )
        self.assertRedirects(resp, reverse("simulador:painel", args=[self.viagem.id]))
        h.refresh_from_db()
        self.assertEqual(h.nome, "Hotel Teste Atualizado")
        self.assertTrue(h.selecionado)
        msgs = list(resp.context["messages"])
        self.assertTrue(any("atualizada" in str(m) for m in msgs))
        self.assertFalse(any("Erro ao atualizar" in str(m) for m in msgs))

    def test_agenda_classica_pede_confirmacao_antes_de_substituir_hotel(self):
        h = Hospedagem.objects.create(
            viagem=self.viagem, cidade=self.c_porto, nome='Hotel ativo', valor_diaria=300,
            data_checkin=date(2027, 4, 14), quantidade_diarias=2, selecionado=True,
        )
        dados = {
            'cidade': self.c_porto.id, 'nome': 'Novo hotel', 'data_checkin': '2027-04-14',
            'valor_diaria': '350.00', 'quantidade_diarias': '2', 'taxa_limpeza_ou_servico': '0.00',
            'horario_checkin': '14:00', 'horario_checkout': '12:00', 'avaliacao_publica': '9.0',
            'regime_alimentacao': Hospedagem.RegimeAlimentacao.CAFE_MANHA, 'selecionado': 'on',
        }
        url = reverse('viagens:add_hospedagem', args=[self.viagem.id])
        resp = self.client.post(url, dados)
        self.assertContains(resp, h.nome, status_code=409)
        self.assertEqual(self.viagem.hospedagens.count(), 1)
        resp = self.client.post(url, {**dados, 'substituir_conflitos': str(h.id)})
        self.assertRedirects(resp, reverse('simulador:painel', args=[self.viagem.id]))
        self.assertEqual(self.viagem.hospedagens.get(selecionado=True).nome, 'Novo hotel')

    def test_importar_json_ambos_formatos_com_passeio_e_link(self):
        # Formato 1: Agrupado (como lote_01.json)
        payload_agrupado = {
            "hospedagens": [
                {
                    "cidade_nome": "Porto de Galinhas",
                    "cidade_estado": "PE",
                    "nome": "Kembali Hotel",
                    "valor_diaria": 566.00,
                    "quantidade_diarias": 4,
                    "regime_alimentacao": "CAFE_MANHA",
                }
            ],
            "passeios": [
                {
                    "cidade_nome": "Porto de Galinhas",
                    "cidade_estado": "PE",
                    "nome": "Buggy Ponta a Ponta",
                    "data_hora_inicio": "2027-04-15T09:00:00",
                    "duracao_horas": 4.0,
                    "custo_unitario": 120.00,
                    "custo_deslocamento_local": 30.00,
                    "link_referencia": "https://example.com/buggy",
                }
            ],
            "links_salvos": [
                {
                    "titulo": "Restaurante Barcaxeira",
                    "url": "https://example.com/barcaxeira",
                    "categoria": "OUTRO",  # inválida -> fallback ROTEIRO_DICA
                }
            ],
        }
        resp1 = self.client.post(
            reverse("viagens:importar_json", args=[self.viagem.id]),
            {"json_payload": json.dumps(payload_agrupado)},
        )
        self.assertEqual(resp1.status_code, 302)
        self.assertEqual(self.viagem.hospedagens.count(), 1)
        self.assertEqual(self.viagem.passeios.count(), 1)
        self.assertEqual(self.viagem.links_salvos.count(), 1)
        self.assertEqual(self.viagem.links_salvos.first().proprietario, self.user)
        self.assertEqual(self.viagem.links_salvos.first().categoria, LinkSalvo.Categoria.ROTEIRO_DICA)

        # Formato 2: Lista com chave "tipo" (incluindo aliases legados em passeio)
        payload_lista = [
            {
                "tipo": "passeio",
                "cidade": "Recife",
                "estado": "PE",
                "nome": "Instituto Ricardo Brennand",
                "data_hora_inicio": "2027-04-16T14:00:00",
                "valor_por_pessoa": 50.00,
                "custo_transporte_local": 25.00,
                "link_ingresso": "https://example.com/irb",
            },
            {
                "tipo": "link",
                "titulo": "Dica Recife",
                "url": "https://example.com/recife",
                "categoria": "ROTEIRO_DICA",
            },
        ]
        resp2 = self.client.post(
            reverse("viagens:importar_json", args=[self.viagem.id]),
            {"json_payload": json.dumps(payload_lista)},
        )
        self.assertEqual(resp2.status_code, 302)
        self.assertEqual(self.viagem.passeios.count(), 2)
        self.assertEqual(self.viagem.links_salvos.count(), 2)
        irb = self.viagem.passeios.get(nome="Instituto Ricardo Brennand")
        self.assertEqual(irb.custo_unitario, Decimal("50.00"))
        self.assertEqual(irb.custo_deslocamento_local, Decimal("25.00"))

    def test_upload_ia_rejeita_mime_invalido(self):
        arquivo_txt = SimpleUploadedFile("teste.txt", b"conteudo", content_type="text/plain")
        resp = self.client.post(
            reverse("viagens:extrair_hospedagem_ia", args=[self.viagem.id]),
            {"imagem": arquivo_txt},
        )
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(resp.json()["ok"])

    def test_buscar_hotel_no_banco_sem_falso_positivo(self):
        HotelCadastro.objects.create(
            nome="Kembali Hotel",
            cidade=self.c_porto,
            endereco="Loteamento Merepe II, Porto de Galinhas - PE",
            avaliacao_publica=Decimal("9.4"),
        )
        HotelCadastro.objects.create(
            nome="Pousada Praia Azul",
            cidade=self.c_porto,
            endereco="Rua da Praia, 100, Porto de Galinhas - PE",
        )

        # Deve casar Kembali mesmo com sufixos comerciais de OTA
        encontrado = _buscar_hotel_no_banco(
            "Kembali Hotel Porto de Galinhas Adults Only",
            "Kembali Hotel",
            "Porto de Galinhas",
        )
        self.assertIsNotNone(encontrado)
        self.assertEqual(encontrado.nome, "Kembali Hotel")

        # NÃO deve casar "Hotel Praia Mar" com "Pousada Praia Azul" por causa da palavra genérica "praia"
        falso_positivo = _buscar_hotel_no_banco(
            "Hotel Praia Mar",
            "Hotel Praia Mar",
            "Porto de Galinhas",
        )
        self.assertIsNone(falso_positivo)
