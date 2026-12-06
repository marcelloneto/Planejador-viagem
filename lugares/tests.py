import datetime
import io
import json
import urllib.error
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from .models import Aeroporto, Cidade, RotaRodoviaria
from .services import calcular_distancia_osrm, obter_ou_calcular_rota
from .services_clima import interpretar_weather_code, obter_clima_periodo_cidade


class _FakeHttpResponse:
    def __init__(self, payload: dict):
        self._raw = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class LugaresTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="viajante", password="Password123!")
        self.client.login(username="viajante", password="Password123!")
        self.c1 = Cidade.objects.create(
            nome="Londrina",
            estado="PR",
            pais="Brasil",
            latitude=Decimal("-23.304452"),
            longitude=Decimal("-51.169582"),
        )
        self.c2 = Cidade.objects.create(
            nome="Florianópolis",
            estado="SC",
            pais="Brasil",
            latitude=Decimal("-27.594870"),
            longitude=Decimal("-48.548219"),
        )

    def test_aeroporto_normaliza_iata_para_maiusculo(self):
        aero = Aeroporto.objects.create(cidade=self.c1, nome="Governador José Richa", codigo_iata="ldb")
        self.assertEqual(aero.codigo_iata, "LDB")

    def test_obter_rota_mesma_cidade_e_cache_local(self):
        res_mesma = obter_ou_calcular_rota(self.c1, self.c1)
        self.assertEqual(res_mesma["distancia_km"], Decimal("0.0"))
        self.assertTrue(res_mesma["do_cache"])
        self.assertEqual(res_mesma["aviso"], "Origem e destino são a mesma cidade.")

        RotaRodoviaria.objects.create(
            origem=self.c1,
            destino=self.c2,
            distancia_km=Decimal("680.5"),
            duracao_horas=Decimal("8.50"),
            valor_pedagios=Decimal("62.40"),
            fonte_calculo="Manual",
        )
        res_cache = obter_ou_calcular_rota(self.c1, self.c2)
        self.assertTrue(res_cache["do_cache"])
        self.assertTrue(res_cache["pedagios_disponiveis"])
        self.assertIsNone(res_cache["aviso"])
        self.assertEqual(res_cache["distancia_km"], Decimal("680.5"))
        self.assertEqual(res_cache["valor_pedagios"], Decimal("62.40"))

    def test_fallback_osrm_com_erro_403_google_preserva_pedagio_e_usa_duracao_real(self):
        RotaRodoviaria.objects.create(
            origem=self.c1,
            destino=self.c2,
            distancia_km=Decimal("650.0"),
            duracao_horas=Decimal("8.00"),
            valor_pedagios=Decimal("74.50"),
            fonte_calculo="Manual",
        )

        def fake_urlopen(req, timeout=5):
            url = req.full_url
            if "routes.googleapis.com" in url:
                raise urllib.error.HTTPError(
                    url=url,
                    code=403,
                    msg="Forbidden",
                    hdrs={},
                    fp=io.BytesIO(b'{"error":{"code":403,"status":"PERMISSION_DENIED"}}'),
                )
            if "router.project-osrm.org" in url:
                # 685.4 km e 33120 segundos (= 9.20 horas)
                return _FakeHttpResponse({
                    "code": "Ok",
                    "routes": [{"distance": 685400, "duration": 33120}],
                })
            raise AssertionError(f"URL inesperada: {url}")

        with patch.dict("os.environ", {"GOOGLE_MAPS_ROUTE_API": "chave-route-teste"}):
            with patch("lugares.services.urllib.request.urlopen", side_effect=fake_urlopen):
                res = obter_ou_calcular_rota(self.c1, self.c2, forcar_recalculo=True)

        self.assertEqual(res["distancia_km"], Decimal("685.4"))
        self.assertEqual(res["duracao_horas"], Decimal("9.2"))
        self.assertEqual(res["fonte"], "OSRM (OpenStreetMap)")
        self.assertFalse(res["pedagios_disponiveis"])
        self.assertEqual(res["valor_pedagios"], Decimal("74.50"))
        self.assertIn("HTTP 403", res["aviso"])
        self.assertIn("mantido do cache local", res["aviso"])

        rota_db = RotaRodoviaria.objects.get(origem=self.c1, destino=self.c2)
        self.assertEqual(rota_db.valor_pedagios, Decimal("74.50"))
        self.assertEqual(rota_db.duracao_horas, Decimal("9.20"))

    def test_osrm_falha_cai_para_estimativa_haversine(self):
        with patch("lugares.services.urllib.request.urlopen", side_effect=TimeoutError("timeout")):
            dist, dur, fonte = calcular_distancia_osrm(self.c1, self.c2)

        self.assertEqual(fonte, "Estimativa Haversine")
        self.assertGreater(dist, Decimal("500.0"))
        self.assertGreater(dur, Decimal("6.0"))

    def test_api_calcular_distancia_valida_parametros_e_retorna_campos_novos(self):
        resp_missing = self.client.get(reverse("lugares:api_distancia"))
        self.assertEqual(resp_missing.status_code, 400)

        resp_invalid = self.client.get(
            reverse("lugares:api_distancia"),
            {"origem_id": "abc", "destino_id": self.c2.id},
        )
        self.assertEqual(resp_invalid.status_code, 400)

        RotaRodoviaria.objects.create(
            origem=self.c1,
            destino=self.c2,
            distancia_km=Decimal("390.0"),
            duracao_horas=Decimal("5.00"),
            valor_pedagios=Decimal("55.00"),
            fonte_calculo="Google Routes API",
        )
        resp_ok = self.client.get(
            reverse("lugares:api_distancia"),
            {"origem_id": self.c1.id, "destino_id": self.c2.id},
        )
        self.assertEqual(resp_ok.status_code, 200)
        data = resp_ok.json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["distancia_km"], 390.0)
        self.assertEqual(data["valor_pedagios"], 55.0)
        self.assertTrue(data["pedagios_disponiveis"])
        self.assertIsNone(data["aviso"])

    def test_google_routes_usa_chave_google_maps_route_api(self):
        chaves_enviadas = []

        def fake_urlopen(req, timeout=8):
            chaves_enviadas.append(req.get_header("X-goog-api-key"))
            return _FakeHttpResponse({
                "routes": [{
                    "distanceMeters": 680000,
                    "duration": "30600s",
                    "travelAdvisory": {
                        "tollInfo": {
                            "estimatedPrice": [{"currencyCode": "BRL", "units": "72", "nanos": 500000000}]
                        }
                    },
                }]
            })

        with patch.dict(
            "os.environ",
            {"GOOGLE_MAPS_ROUTE_API": "chave-rotas-exclusiva", "GOOGLE_MAPS_API_KEY": "chave-places"},
        ):
            with patch("lugares.services.urllib.request.urlopen", side_effect=fake_urlopen):
                res = obter_ou_calcular_rota(self.c1, self.c2, forcar_recalculo=True)

        self.assertEqual(chaves_enviadas, ["chave-rotas-exclusiva"])
        self.assertEqual(res["valor_pedagios"], Decimal("72.50"))
        self.assertTrue(res["pedagios_disponiveis"])
        self.assertIsNone(res["aviso"])

    def test_clima_previsao_cache_e_weather_code_dia_noite(self):
        cache.clear()
        self.assertEqual(interpretar_weather_code(0, is_day=1)[0], "sol")
        self.assertEqual(interpretar_weather_code(0, is_day=0)[0], "lua")
        self.assertEqual(interpretar_weather_code(95, is_day=1)[0], "tempestade")

        hoje = datetime.date.today()
        d1 = hoje + datetime.timedelta(days=2)
        d1_iso = d1.isoformat()
        d1_br = d1.strftime("%d/%m/%Y")

        chamadas = []

        def fake_open_meteo(req, timeout=6):
            chamadas.append(req.full_url)
            return _FakeHttpResponse({
                "current": {"temperature_2m": 27.4, "is_day": 1, "weather_code": 0},
                "daily": {
                    "time": [d1_iso],
                    "temperature_2m_min": [21.0],
                    "temperature_2m_max": [30.5],
                    "weather_code": [61],
                    "precipitation_probability_max": [80],
                    "precipitation_sum": [12.4],
                    "uv_index_max": [9.2],
                    "sunrise": [f"{d1_iso}T05:32"],
                    "sunset": [f"{d1_iso}T18:48"],
                },
                "hourly": {
                    "time": [f"{d1_iso}T09:00", f"{d1_iso}T21:00"],
                    "temperature_2m": [26.0, 22.0],
                    "weather_code": [0, 0],
                    "precipitation_probability": [10, 5],
                    "precipitation": [0.0, 0.0],
                    "apparent_temperature": [27.5, 22.0],
                    "wind_speed_10m": [14.0, 8.0],
                    "cloud_cover": [15, 10],
                    "is_day": [1, 0],
                    "uv_index": [7.5, 0.0],
                },
            })

        with patch("lugares.services_clima.urllib.request.urlopen", side_effect=fake_open_meteo):
            res1 = obter_clima_periodo_cidade(self.c2, d1, d1)
            res2 = obter_clima_periodo_cidade(self.c2, d1, d1)

        self.assertEqual(len(chamadas), 1)  # 2ª chamada veio do cache
        self.assertEqual(res1["tipo"], "previsao")
        self.assertEqual(res1["atual"]["temp"], 27.4)
        self.assertEqual(res1["por_dia"][d1_br]["sunrise"], "05:32")
        self.assertEqual(res1["por_dia"][d1_br]["precipitacao_mm"], 12.4)
        self.assertEqual(res1["resumo_periodo"]["precipitacao_total_mm"], 12.4)
        self.assertEqual(res1["por_hora"][d1_br]["09:00"]["icone"], "sol")
        self.assertEqual(res1["por_hora"][d1_br]["21:00"]["icone"], "lua")
        self.assertEqual(len(res1["alertas_clima"]), 2)  # chuva 80% + UV 9.2
        self.assertEqual(res1, res2)

    def test_clima_historico_para_viagem_distante_e_resiliencia_timeout(self):
        cache.clear()
        futuro = datetime.date.today() + datetime.timedelta(days=60)
        futuro_br = futuro.strftime("%d/%m/%Y")

        def fake_archive(req, timeout=6):
            if "archive-api.open-meteo.com" in req.full_url:
                return _FakeHttpResponse({
                    "daily": {
                        "time": ["2025-02-05"],
                        "temperature_2m_min": [20.0],
                        "temperature_2m_max": [29.0],
                        "precipitation_sum": [8.5],
                        "weather_code": [61],
                    }
                })
            return _FakeHttpResponse({
                "current": {"temperature_2m": 25.0, "is_day": 1, "weather_code": 1}
            })

        with patch("lugares.services_clima.urllib.request.urlopen", side_effect=fake_archive):
            res = obter_clima_periodo_cidade(self.c2, futuro, futuro)

        self.assertEqual(res["tipo"], "historico")
        self.assertEqual(res["resumo_periodo"]["temp_min"], 20.0)
        self.assertEqual(res["resumo_periodo"]["temp_max"], 29.0)
        self.assertEqual(res["por_dia"][futuro_br]["tipo"], "historico")
        self.assertEqual(res["por_dia"][futuro_br]["precipitacao_mm"], 8.5)

        # Timeout não deve quebrar o sistema
        cache.clear()
        with patch("lugares.services_clima.urllib.request.urlopen", side_effect=TimeoutError("timeout")):
            res_falha = obter_clima_periodo_cidade(self.c2, futuro, futuro)
        self.assertIsNone(res_falha)
