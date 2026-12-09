from datetime import date, datetime
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils.timezone import make_aware

from core.models import Veiculo
from lugares.models import Aeroporto, Cidade, RotaRodoviaria
from viagens.models import Deslocamento, Hospedagem, LinkSalvo, Passeio, Viagem


class ApiRestTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="react_user", password="Password123!")
        self.c_londrina = Cidade.objects.create(nome="Londrina", estado="PR")
        self.c_recife = Cidade.objects.create(nome="Recife", estado="PE")

    def test_fluxo_auth_me_login_logout(self):
        resp_anon = self.client.get(reverse("api:auth_me"))
        self.assertEqual(resp_anon.status_code, 200)
        self.assertFalse(resp_anon.json()["authenticated"])

        resp_fail = self.client.post(
            reverse("api:auth_login"),
            data={"username": "react_user", "password": "errada"},
            content_type="application/json",
        )
        self.assertEqual(resp_fail.status_code, 401)

        resp_ok = self.client.post(
            reverse("api:auth_login"),
            data={"username": "react_user", "password": "Password123!"},
            content_type="application/json",
        )
        self.assertEqual(resp_ok.status_code, 200)
        self.assertEqual(resp_ok.json()["user"]["username"], "react_user")

        resp_me = self.client.get(reverse("api:auth_me"))
        self.assertTrue(resp_me.json()["authenticated"])

        resp_out = self.client.post(reverse("api:auth_logout"))
        self.assertEqual(resp_out.status_code, 200)
        self.assertFalse(self.client.get(reverse("api:auth_me")).json()["authenticated"])

    def test_crud_veiculos_cidades_aeroportos_e_rota(self):
        self.client.login(username="react_user", password="Password123!")

        # Veículo
        r_v = self.client.post(
            reverse("api:veiculos_list"),
            data={
                "apelido": "Civic",
                "modelo": "2022",
                "tipo_combustivel": "FLEX",
                "consumo_rodoviario_km_l": "13.50",
                "consumo_alcool_rodoviario_km_l": "9.50",
                "eh_proprio": True,
                "ativo": True,
            },
            content_type="application/json",
        )
        self.assertEqual(r_v.status_code, 201)
        vid = r_v.json()["id"]

        r_vp = self.client.patch(
            reverse("api:veiculos_detail", args=[vid]),
            data={"apelido": "Civic Touring"},
            content_type="application/json",
        )
        self.assertEqual(r_vp.status_code, 200)
        self.assertEqual(r_vp.json()["apelido"], "Civic Touring")

        # Cidade e Aeroporto
        r_c = self.client.post(
            reverse("api:cidades_list"),
            data={"nome": "Maceió", "estado": "AL", "pais": "Brasil"},
            content_type="application/json",
        )
        self.assertEqual(r_c.status_code, 201)
        cid = r_c.json()["id"]

        r_a = self.client.post(
            reverse("api:aeroportos_list"),
            data={"cidade": cid, "codigo_iata": "mcz", "nome": "Zumbi dos Palmares"},
            content_type="application/json",
        )
        self.assertEqual(r_a.status_code, 201)
        self.assertEqual(r_a.json()["codigo_iata"], "MCZ")

        # Rota em cache
        RotaRodoviaria.objects.create(
            origem=self.c_londrina,
            destino=self.c_recife,
            distancia_km=Decimal("2650.0"),
            duracao_horas=Decimal("32.00"),
            valor_pedagios=Decimal("180.00"),
            fonte_calculo="Manual",
        )
        r_rota = self.client.get(
            reverse("api:rotas_calcular"),
            {"origem_id": self.c_londrina.id, "destino_id": self.c_recife.id},
        )
        self.assertEqual(r_rota.status_code, 200)
        data_rota = r_rota.json()
        self.assertEqual(data_rota["distancia_km"], 2650.0)
        self.assertTrue(data_rota["pedagios_disponiveis"])
        self.assertIsNone(data_rota["aviso"])

        # Mesma cidade retorna aviso
        r_mesma = self.client.get(
            reverse("api:rotas_calcular"),
            {"origem_id": self.c_londrina.id, "destino_id": self.c_londrina.id},
        )
        self.assertEqual(r_mesma.status_code, 200)
        self.assertEqual(r_mesma.json()["aviso"], "Origem e destino são a mesma cidade.")

    def test_configuracoes_guardam_ponto_de_partida_e_limpam_ao_trocar_cidade(self):
        self.client.force_login(self.user)
        viagem = Viagem.objects.create(titulo='Partida', criador=self.user, cidade_origem=self.c_londrina)
        url = reverse('api:viagens_detail', args=[viagem.id])
        resultado = self.client.patch(url, {'origem_place_id': 'partida-ponto'}, content_type='application/json')
        self.assertEqual(resultado.status_code, 200)
        self.assertEqual(resultado.json()['viagem']['origem_place_id'], 'partida-ponto')
        self.assertEqual(self.client.get(url).json()['viagem']['origem_place_id'], 'partida-ponto')
        resultado = self.client.patch(url, {'cidade_origem': self.c_recife.id}, content_type='application/json')
        self.assertEqual(resultado.status_code, 200)
        self.assertEqual(resultado.json()['viagem']['origem_place_id'], '')

    def test_rota_dentro_da_cidade_usa_pontos_e_preserva_cache_da_cidade(self):
        import json
        from io import BytesIO

        self.client.force_login(self.user)
        url = reverse('api:rotas_calcular')
        orcamento_cidade = RotaRodoviaria.objects.create(
            origem=self.c_londrina, destino=self.c_recife, distancia_km=Decimal('900.0'),
        )
        with patch.dict('os.environ', {'GOOGLE_MAPS_ROUTE_API': 'chave-teste'}), patch(
            'lugares.services.urllib.request.urlopen',
            side_effect=lambda *_args, **_kwargs: BytesIO(b'{"routes":[{"distanceMeters":18700,"duration":"3000s"}]}'),
        ) as chamada:
            mesma_cidade = self.client.get(url, {
                'origem_id': self.c_londrina.id, 'destino_id': self.c_londrina.id,
                'origem_place_id': 'zona-oeste', 'destino_place_id': 'zona-leste',
            })
            rota_mista = self.client.get(url, {
                'origem_id': self.c_londrina.id, 'destino_id': self.c_recife.id, 'origem_place_id': 'zona-oeste',
            })
        self.assertEqual(mesma_cidade.status_code, 200)
        self.assertEqual(mesma_cidade.json()['distancia_km'], 18.7)
        self.assertEqual(rota_mista.json()['distancia_km'], 18.7)
        primeira, segunda = (json.loads(call.args[0].data) for call in chamada.call_args_list)
        self.assertEqual(primeira['origin'], {'placeId': 'zona-oeste'})
        self.assertEqual(primeira['destination'], {'placeId': 'zona-leste'})
        self.assertEqual(segunda['destination'], {'address': 'Recife, PE, Brasil'})
        orcamento_cidade.refresh_from_db()
        self.assertEqual(orcamento_cidade.distancia_km, Decimal('900.0'))
        self.assertEqual(RotaRodoviaria.objects.count(), 1)

    def test_salvar_trecho_com_novo_ponto_recalcula_distancia(self):
        import json
        from io import BytesIO

        self.client.force_login(self.user)
        viagem = Viagem.objects.create(titulo='Pontos da rota', criador=self.user, cidade_origem=self.c_londrina)
        dados = {
            'origem_cidade': self.c_londrina.id, 'destino_cidade': self.c_londrina.id,
            'data_hora_saida': '2027-04-14T08:00', 'data_hora_chegada': '2027-04-14T12:00',
            'meio_transporte': 'CARRO_PROPRIO', 'origem_place_id': 'saida', 'destino_place_id': 'chegada',
        }
        with patch.dict('os.environ', {'GOOGLE_MAPS_ROUTE_API': 'chave-teste'}), patch(
            'lugares.services.urllib.request.urlopen',
            side_effect=[
                BytesIO(b'{"routes":[{"distanceMeters":25000,"duration":"3000s"}]}'),
                BytesIO(b'{"routes":[{"distanceMeters":41000,"duration":"4000s"}]}'),
            ],
        ) as chamada:
            criacao = self.client.post(reverse('api:deslocamentos_create', args=[viagem.id]), dados, content_type='application/json')
            self.assertEqual(criacao.status_code, 201)
            trecho = viagem.deslocamentos.get()
            self.assertEqual(trecho.distancia_km, Decimal('25.0'))
            alteracao = self.client.patch(reverse('api:deslocamentos_detail', args=[viagem.id, trecho.id]), {
                'origem_place_id': 'saida-alterada',
            }, content_type='application/json')
        self.assertEqual(alteracao.status_code, 200)
        trecho.refresh_from_db()
        self.assertEqual(trecho.distancia_km, Decimal('41.0'))
        self.assertEqual(json.loads(chamada.call_args.args[0].data)['origin'], {'placeId': 'saida-alterada'})
        self.assertFalse(RotaRodoviaria.objects.exists())

    def test_falha_da_rota_com_ponto_preserva_trecho_ativo(self):
        self.client.force_login(self.user)
        viagem = Viagem.objects.create(titulo='Rota em revisão', criador=self.user, cidade_origem=self.c_londrina)
        antigo = Deslocamento.objects.create(
            viagem=viagem, origem_cidade=self.c_londrina, destino_cidade=self.c_recife,
            data_hora_saida=make_aware(datetime(2027, 4, 14, 8)),
            data_hora_chegada=make_aware(datetime(2027, 4, 14, 12)), selecionado=True,
        )
        dados = {
            'origem_cidade': self.c_londrina.id, 'destino_cidade': self.c_recife.id,
            'data_hora_saida': '2027-04-14T09:00', 'data_hora_chegada': '2027-04-14T13:00',
            'meio_transporte': 'CARRO_PROPRIO', 'origem_place_id': 'saida',
            'substituir_conflitos': [antigo.id],
        }
        with patch.dict('os.environ', {'GOOGLE_MAPS_ROUTE_API': 'chave-teste'}), patch(
            'lugares.services.urllib.request.urlopen', side_effect=TimeoutError('tempo esgotado'),
        ) as chamada:
            resp = self.client.post(reverse('api:deslocamentos_create', args=[viagem.id]), dados, content_type='application/json')
        self.assertEqual(resp.status_code, 502)
        chamada.assert_called_once()
        antigo.refresh_from_db()
        self.assertTrue(antigo.selecionado)
        self.assertEqual(viagem.deslocamentos.count(), 1)

    def test_fluxo_completo_viagem_itens_toggle_e_importacao(self):
        self.client.login(username="react_user", password="Password123!")

        r_v = self.client.post(
            reverse("api:viagens_list"),
            data={
                "titulo": "Recife React",
                "cidade_origem": self.c_londrina.id,
                "qtd_viajantes": 2,
                "preco_combustivel_padrao": "6.10",
                "preco_alcool_padrao": "4.10",
            },
            content_type="application/json",
        )
        self.assertEqual(r_v.status_code, 201)
        viagem_id = r_v.json()["id"]

        # Criar deslocamento
        r_d = self.client.post(
            reverse("api:deslocamentos_create", args=[viagem_id]),
            data={
                "meio_transporte": "AVIAO",
                "origem_cidade": self.c_londrina.id,
                "destino_cidade": self.c_recife.id,
                "data_hora_saida": "2027-04-14T08:00:00-03:00",
                "data_hora_chegada": "2027-04-14T12:00:00-03:00",
                "valor_passagem_unitaria": "450.00",
                "taxas_extras": "100.00",
                "selecionado": True,
            },
            content_type="application/json",
        )
        self.assertEqual(r_d.status_code, 201)
        self.assertEqual(r_d.json()["simulacao"]["resumo"]["custo_deslocamentos"], 1000.0)

        # Criar hospedagem sem data -> tentar ativar -> 400
        r_h = self.client.post(
            reverse("api:hospedagens_create", args=[viagem_id]),
            data={
                "cidade": self.c_recife.id,
                "nome": "Hotel Boa Viagem",
                "valor_diaria": "300.00",
                "quantidade_diarias": 3,
                "selecionado": False,
            },
            content_type="application/json",
        )
        self.assertEqual(r_h.status_code, 201)
        hosp_data = r_h.json()["hospedagens"][0]
        hosp_id = hosp_data["id"]
        self.assertTrue(hosp_data["url_mapa_embed_efetiva"].startswith("https://"))
        self.assertTrue(hosp_data["url_google_maps_externo"].startswith("https://www.google.com/maps/search/"))

        r_t_fail = self.client.post(
            reverse("api:viagens_toggle", args=[viagem_id]),
            data={"tipo": "hospedagem", "id": hosp_id, "selecionado": True},
            content_type="application/json",
        )
        self.assertEqual(r_t_fail.status_code, 400)

        # Definir data e ativar
        r_hp = self.client.patch(
            reverse("api:hospedagens_detail", args=[viagem_id, hosp_id]),
            data={"data_checkin": "2027-04-14", "selecionado": True},
            content_type="application/json",
        )
        self.assertEqual(r_hp.status_code, 200)
        self.assertEqual(r_hp.json()["simulacao"]["resumo"]["custo_hospedagens"], 900.0)

        # Criar passeio e link
        r_p = self.client.post(
            reverse("api:passeios_create", args=[viagem_id]),
            data={
                "cidade": self.c_recife.id,
                "nome": "Olinda Histórica",
                "data_hora_inicio": "2027-04-15T09:00:00-03:00",
                "duracao_horas": "3.0",
                "custo_unitario": "60.00",
                "custo_deslocamento_local": "30.00",
                "selecionado": True,
            },
            content_type="application/json",
        )
        self.assertEqual(r_p.status_code, 201)
        self.assertEqual(r_p.json()["simulacao"]["resumo"]["custo_passeios"], 150.0)

        r_l = self.client.post(
            reverse("api:links_create", args=[viagem_id]),
            data={
                "categoria": "GASTRONOMIA",
                "titulo": "Restaurante Ponte Nova",
                "url": "https://example.com/ponte-nova",
            },
            content_type="application/json",
        )
        self.assertEqual(r_l.status_code, 201)
        self.assertEqual(len(r_l.json()["links_salvos"]), 1)

        # Importar JSON via API
        r_imp = self.client.post(
            reverse("api:viagens_importar_json", args=[viagem_id]),
            data={
                "payload": {
                    "hospedagens": [
                        {
                            "cidade_nome": "Recife",
                            "cidade_estado": "PE",
                            "nome": "Hotel Importado API",
                            "valor_diaria": 420.0,
                        }
                    ]
                }
            },
            content_type="application/json",
        )
        self.assertEqual(r_imp.status_code, 200)
        self.assertEqual(r_imp.json()["contadores"]["hospedagem"], 1)

    def test_agenda_substitui_apenas_conflitos_confirmados_e_compara_cenarios(self):
        self.client.force_login(self.user)
        viagem = Viagem.objects.create(titulo='Alternativas', criador=self.user, cidade_origem=self.c_londrina)
        trechos = reverse('api:deslocamentos_create', args=[viagem.id])
        dados = {
            'origem_cidade': self.c_londrina.id,
            'destino_cidade': self.c_recife.id,
            'data_hora_saida': '2027-04-14T08:00',
            'data_hora_chegada': '2027-04-14T12:00',
            'meio_transporte': 'AVIAO',
            'valor_passagem_unitaria': '450.00',
        }
        primeiro = self.client.post(trechos, dados, content_type='application/json').json()['deslocamentos'][0]
        url_a = reverse('api:viagens_cenario_salvar', args=[viagem.id, 'A'])
        self.assertEqual(self.client.put(url_a).status_code, 200)
        alternativa = {**dados, 'meio_transporte': 'ONIBUS', 'valor_passagem_unitaria': '120.00'}
        resp = self.client.post(trechos, alternativa, content_type='application/json')
        self.assertEqual(resp.status_code, 409)
        self.assertEqual([item['id'] for item in resp.json()['conflitos']], [primeiro['id']])
        self.assertEqual(viagem.deslocamentos.count(), 1)

        resp = self.client.post(trechos, {**alternativa, 'substituir_conflitos': [primeiro['id']]},
                                content_type='application/json')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(viagem.deslocamentos.filter(selecionado=True).get().meio_transporte, 'ONIBUS')
        local = self.client.get(reverse('api:viagens_local_previsto', args=[viagem.id]), {
            'tipo': 'deslocamento', 'momento': '2027-04-14T12:00', 'cidade': self.c_londrina.id,
        }).json()
        self.assertEqual(local['cidade_id'], self.c_recife.id)
        self.assertIn('Confira', local['aviso'])

        # Conexão imediata com outra cidade informada deve ser salva com um aviso.
        conexao = self.client.post(trechos, {
            **dados, 'data_hora_saida': '2027-04-14T12:00', 'data_hora_chegada': '2027-04-14T13:00',
            'valor_passagem_unitaria': '30.00',
        }, content_type='application/json')
        self.assertEqual(conexao.status_code, 201)
        self.assertTrue(conexao.json()['simulacao']['avisos_planejamento'])
        resultado = self.client.put(reverse('api:viagens_cenario_salvar', args=[viagem.id, 'B'])).json()
        self.assertEqual(resultado['A']['resumo']['custo_total_geral'], 450.0)
        self.assertEqual(resultado['B']['resumo']['custo_total_geral'], 150.0)
        self.assertEqual(viagem.deslocamentos.filter(selecionado=True).count(), 2)

    def test_hospedagens_sobrepostas_no_toggle_e_diarias_consecutivas(self):
        self.client.force_login(self.user)
        viagem = Viagem.objects.create(titulo='Estadias', criador=self.user, cidade_origem=self.c_recife)
        url = reverse('api:hospedagens_create', args=[viagem.id])
        hotel = {
            'cidade': self.c_recife.id, 'nome': 'Primeira opção', 'valor_diaria': '200.00',
            'data_checkin': '2027-04-14', 'quantidade_diarias': 2, 'selecionado': True,
        }
        resp = self.client.post(url, hotel, content_type='application/json')
        self.assertEqual(resp.status_code, 201)
        primeiro = resp.json()['hospedagens'][0]['id']
        resp = self.client.post(url, {
            **hotel, 'nome': 'Outra opção', 'data_checkin': '2027-04-15', 'quantidade_diarias': 1, 'selecionado': False,
        }, content_type='application/json')
        self.assertEqual(resp.status_code, 201)
        outro = viagem.hospedagens.get(nome='Outra opção')
        toggle = reverse('api:viagens_toggle', args=[viagem.id])
        dados = {'tipo': 'hospedagem', 'id': outro.id, 'selecionado': True}
        self.assertEqual(self.client.post(toggle, dados, content_type='application/json').status_code, 409)
        self.assertEqual(self.client.post(toggle, {
            **dados, 'substituir_conflitos': [primeiro],
        }, content_type='application/json').status_code, 200)
        self.assertEqual(viagem.hospedagens.filter(selecionado=True).get(), outro)
        self.assertEqual(self.client.post(url, {
            **hotel, 'nome': 'Estadia seguinte', 'data_checkin': '2027-04-16',
        }, content_type='application/json').status_code, 201)
        self.assertEqual(self.client.post(url, {
            **hotel, 'nome': 'Chegada antes do checkout', 'data_checkin': '2027-04-18', 'horario_checkin': '10:00',
        }, content_type='application/json').status_code, 409)

    def test_places_busca_terminal_e_identifica_cidade_do_catalogo(self):
        from io import BytesIO
        import json
        import os

        self.client.force_login(self.user)
        dados = {
            'places': [{
                'id': 'place-teste',
                'displayName': {'text': 'Rodoviária'},
                'types': ['bus_station', 'transit_station'],
                'formattedAddress': 'Recife, PE',
                'addressComponents': [
                    {'types': ['administrative_area_level_2'], 'longText': 'Recife'},
                    {'types': ['administrative_area_level_1'], 'shortText': 'PE'},
                    {'types': ['country'], 'longText': 'Brasil'},
                ],
            }],
        }
        with patch.dict(os.environ, {'GOOGLE_PLACES_API_KEY': 'chave-de-teste'}), patch(
            'lugares.services_places.urllib.request.urlopen', return_value=BytesIO(json.dumps(dados).encode()),
        ) as chamada:
            resp = self.client.get(reverse('api:lugares_buscar'), {'q': 'Rodoviária Recife', 'tipo': 'bus_station'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['resultados'][0]['cidade_id'], self.c_recife.id)
        self.assertEqual(json.loads(chamada.call_args.args[0].data)['includedType'], 'bus_station')

    def test_places_reformula_busca_por_cidade_ou_iata_em_uma_chamada(self):
        import json
        import os
        from io import BytesIO

        Aeroporto.objects.create(cidade=self.c_londrina, nome='Aeroporto Governador José Richa', codigo_iata='LDB')
        self.client.force_login(self.user)
        dados = {'places': [
            {'id': 'ldb', 'types': ['international_airport'], 'displayName': {'text': 'Aeroporto Governador José Richa'}},
            {'id': 'centro', 'types': ['locality'], 'displayName': {'text': 'Londrina'}},
        ]}
        for termo in ('londrina', 'LDB'):
            with self.subTest(termo=termo), patch.dict(os.environ, {'GOOGLE_PLACES_API_KEY': 'chave-de-teste'}), patch(
                'lugares.services_places.urllib.request.urlopen', return_value=BytesIO(json.dumps(dados).encode()),
            ) as chamada:
                resp = self.client.get(reverse('api:lugares_buscar'), {'q': termo, 'tipo': 'airport'})
                self.assertEqual(resp.status_code, 200)
                self.assertEqual([lugar['id'] for lugar in resp.json()['resultados']], ['ldb'])
                chamada.assert_called_once()
                requisicao = json.loads(chamada.call_args.args[0].data)
                self.assertEqual(requisicao['textQuery'], 'Aeroporto Governador José Richa, Londrina - PR')

    def test_places_hotel_identifica_cidade_e_vincula_ponto_sem_consulta_adicional(self):
        import json
        import os
        from io import BytesIO
        from urllib.parse import parse_qs, urlparse

        self.client.force_login(self.user)
        viagem = Viagem.objects.create(titulo='Hospedagem com mapa', criador=self.user, cidade_origem=self.c_recife)
        dados = {'places': [{
            'id': 'hotel-place-id', 'types': ['hotel', 'lodging'],
            'displayName': {'text': 'Hotel de exemplo no Google'},
            'formattedAddress': 'Endereço retornado pelo Google',
            'addressComponents': [
                {'types': ['locality'], 'longText': 'Recife'},
                {'types': ['administrative_area_level_1'], 'shortText': 'PE'},
                {'types': ['country'], 'longText': 'Brasil'},
            ],
        }]}
        with patch.dict(os.environ, {'GOOGLE_PLACES_API_KEY': 'chave-de-teste'}), patch(
            'lugares.services_places.urllib.request.urlopen', return_value=BytesIO(json.dumps(dados).encode()),
        ) as chamada:
            resp = self.client.get(reverse('api:lugares_buscar'), {
                'q': 'Hotel de exemplo', 'tipo': 'lodging', 'cidade': self.c_recife.id,
            })
            self.assertEqual(resp.status_code, 200)
            lugar = resp.json()['resultados'][0]
            self.assertEqual(lugar['cidade_id'], self.c_recife.id)
            self.assertEqual(lugar['endereco'], 'Endereço retornado pelo Google')
            chamada.assert_called_once()
            payload = json.loads(chamada.call_args.args[0].data)
            self.assertEqual(payload['textQuery'], 'Hotel de exemplo, Recife - PE')
            criacao = self.client.post(reverse('api:hospedagens_create', args=[viagem.id]), {
                'cidade': lugar['cidade_id'], 'nome': 'Minha opção no Recife',
                'valor_diaria': '160.00', 'google_place_id': lugar['id'],
            }, content_type='application/json')
            self.assertEqual(criacao.status_code, 201)
            chamada.assert_called_once()
        hotel = viagem.hospedagens.get()
        self.assertEqual(hotel.endereco, '')
        self.assertEqual(hotel.google_place_id, 'hotel-place-id')
        params = parse_qs(urlparse(hotel.url_google_maps_externo).query)
        self.assertEqual(params['query_place_id'], ['hotel-place-id'])

    def test_autocomplete_places_sugere_hotel_com_cidade_sem_place_details(self):
        import json
        import os
        from io import BytesIO

        self.client.force_login(self.user)
        dados = {'suggestions': [
            {'placePrediction': {
                'placeId': 'hotel-sugerido',
                'structuredFormat': {
                    'mainText': {'text': 'Hotel Central'},
                    'secondaryText': {'text': 'Av. Central, Recife - PE, Brasil'},
                },
            }},
            {'placePrediction': {
                'placeId': 'outro-hotel',
                'structuredFormat': {
                    'mainText': {'text': 'Hotel Central'},
                    'secondaryText': {'text': 'Recife - PB, Brasil'},
                },
            }},
        ]}
        with patch.dict(os.environ, {'GOOGLE_PLACES_API_KEY': 'chave-de-teste'}), patch(
            'lugares.services_places.urllib.request.urlopen', return_value=BytesIO(json.dumps(dados).encode()),
        ) as chamada:
            resp = self.client.get(reverse('api:lugares_sugestoes'), {
                'q': 'Hotel Cen', 'tipo': 'lodging', 'cidade': self.c_recife.id,
            })
        self.assertEqual(resp.status_code, 200)
        primeira, segunda = resp.json()['resultados']
        self.assertEqual(primeira['id'], 'hotel-sugerido')
        self.assertEqual(primeira['cidade_id'], self.c_recife.id)
        self.assertIsNone(segunda['cidade_id'])
        chamada.assert_called_once()
        req = chamada.call_args.args[0]
        self.assertTrue(req.full_url.endswith('/places:autocomplete'))
        payload = json.loads(req.data)
        self.assertEqual(payload['input'], 'Hotel Cen, Recife - PE')
        self.assertIn('hotel', payload['includedPrimaryTypes'])

    def test_autocomplete_places_filtra_cidades_e_valida_termo_curto(self):
        import json
        import os
        from io import BytesIO

        self.client.force_login(self.user)
        dados = {'suggestions': [{'placePrediction': {
            'placeId': 'recife-sugerida',
            'structuredFormat': {
                'mainText': {'text': 'Recife'}, 'secondaryText': {'text': 'PE, Brasil'},
            },
        }}]}
        url = reverse('api:lugares_sugestoes')
        with patch.dict(os.environ, {'GOOGLE_PLACES_API_KEY': 'chave-de-teste'}), patch(
            'lugares.services_places.urllib.request.urlopen', return_value=BytesIO(json.dumps(dados).encode()),
        ) as chamada:
            self.assertEqual(self.client.get(url, {'q': 'Re', 'tipo': 'cidade'}).status_code, 400)
            resp = self.client.get(url, {'q': 'Rec', 'tipo': 'cidade'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['resultados'][0]['cidade_id'], self.c_recife.id)
        chamada.assert_called_once()
        self.assertEqual(json.loads(chamada.call_args.args[0].data)['includedPrimaryTypes'], ['(cities)'])

    def test_endpoint_clima_viagem_respeita_permissao(self):
        from unittest.mock import patch

        outro = User.objects.create_user(username="intruso", password="Password123!")
        viagem = Viagem.objects.create(titulo="Viagem Clima", criador=self.user, qtd_viajantes=2)

        # Usuário sem acesso -> 403
        self.client.login(username="intruso", password="Password123!")
        resp_forb = self.client.get(reverse("api:viagens_clima", args=[viagem.id]))
        self.assertEqual(resp_forb.status_code, 403)

        # Criador -> 200
        self.client.login(username="react_user", password="Password123!")
        fake_clima = {"ok": True, "estadias_clima": [], "grade_clima": {}}
        with patch("api.views.obter_clima_viagem", return_value=fake_clima):
            resp_ok = self.client.get(reverse("api:viagens_clima", args=[viagem.id]))
        self.assertEqual(resp_ok.status_code, 200)
        self.assertTrue(resp_ok.json()["ok"])

    def test_cadastro_usuario_sucesso_e_validacoes(self):
        from unittest.mock import patch

        with patch.dict("os.environ", {"ALLOW_USER_REGISTRATION": "True", "REGISTRATION_INVITE_CODE": ""}):
            # 1. Cadastro com sucesso
            resp_ok = self.client.post(
                reverse("api:auth_register"),
                data={
                    "username": "novo_viajante",
                    "first_name": "Ana",
                    "email": "ana@example.com",
                    "password": "ViagemForte9!",
                    "password_confirm": "ViagemForte9!",
                },
                content_type="application/json",
            )
            self.assertEqual(resp_ok.status_code, 201)
            body = resp_ok.json()
            self.assertTrue(body["ok"])
            self.assertEqual(body["user"]["username"], "novo_viajante")

            criado = User.objects.get(username="novo_viajante")
            self.assertFalse(criado.is_superuser)
            self.assertFalse(criado.is_staff)
            self.assertEqual(criado.first_name, "Ana")

            # Sessão já autenticada automaticamente
            resp_me = self.client.get(reverse("api:auth_me"))
            self.assertTrue(resp_me.json()["authenticated"])
            self.assertTrue(resp_me.json()["registration_enabled"])
            self.assertFalse(resp_me.json()["invite_code_required"])
            self.assertEqual(resp_me.json()["user"]["username"], "novo_viajante")

            # 2. Username duplicado (case-insensitive)
            resp_dup = self.client.post(
                reverse("api:auth_register"),
                data={
                    "username": "NOVO_VIAJANTE",
                    "password": "ViagemForte9!",
                    "password_confirm": "ViagemForte9!",
                },
                content_type="application/json",
            )
            self.assertEqual(resp_dup.status_code, 400)
            self.assertIn("já está em uso", resp_dup.json()["erro"])

            # 3a. Senhas divergentes
            resp_div = self.client.post(
                reverse("api:auth_register"),
                data={
                    "username": "outro_user",
                    "password": "ViagemForte9!",
                    "password_confirm": "OutraSenha9!",
                },
                content_type="application/json",
            )
            self.assertEqual(resp_div.status_code, 400)
            self.assertIn("não conferem", resp_div.json()["erro"])

            # 3b. Senha fraca
            resp_fraca = self.client.post(
                reverse("api:auth_register"),
                data={
                    "username": "outro_user",
                    "password": "123",
                    "password_confirm": "123",
                },
                content_type="application/json",
            )
            self.assertEqual(resp_fraca.status_code, 400)
            self.assertTrue(resp_fraca.json().get("erro"))

    def test_cadastro_desativado_e_codigo_convite(self):
        from unittest.mock import patch

        # 4. Cadastro desativado -> 403
        with patch.dict("os.environ", {"ALLOW_USER_REGISTRATION": "False", "REGISTRATION_INVITE_CODE": ""}):
            resp_me = self.client.get(reverse("api:auth_me"))
            self.assertFalse(resp_me.json()["registration_enabled"])

            resp_off = self.client.post(
                reverse("api:auth_register"),
                data={
                    "username": "bloqueado",
                    "password": "ViagemForte9!",
                    "password_confirm": "ViagemForte9!",
                },
                content_type="application/json",
            )
            self.assertEqual(resp_off.status_code, 403)

        # 5. Código de convite exigido
        with patch.dict("os.environ", {"ALLOW_USER_REGISTRATION": "True", "REGISTRATION_INVITE_CODE": "FAMILIA2026"}):
            resp_me = self.client.get(reverse("api:auth_me"))
            self.assertTrue(resp_me.json()["registration_enabled"])
            self.assertTrue(resp_me.json()["invite_code_required"])

            # Código inválido -> 400
            resp_bad = self.client.post(
                reverse("api:auth_register"),
                data={
                    "username": "convidado",
                    "password": "ViagemForte9!",
                    "password_confirm": "ViagemForte9!",
                    "invite_code": "ERRADO",
                },
                content_type="application/json",
            )
            self.assertEqual(resp_bad.status_code, 400)
            self.assertIn("convite", resp_bad.json()["erro"].lower())

            # Código válido -> 201
            resp_good = self.client.post(
                reverse("api:auth_register"),
                data={
                    "username": "convidado",
                    "password": "ViagemForte9!",
                    "password_confirm": "ViagemForte9!",
                    "invite_code": "FAMILIA2026",
                },
                content_type="application/json",
            )
            self.assertEqual(resp_good.status_code, 201)
            self.assertTrue(User.objects.filter(username="convidado").exists())
