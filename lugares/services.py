import json
import logging
import math
import os
import urllib.error
import urllib.parse
import urllib.request
from decimal import Decimal

from django.conf import settings
from .models import RotaRodoviaria

logger = logging.getLogger(__name__)


def _obter_user_agent() -> str:
    return (
        os.getenv('NOMINATIM_USER_AGENT')
        or getattr(settings, 'NOMINATIM_USER_AGENT', '')
        or 'PlanejadorViagensDjango/1.0'
    ).strip()


def buscar_coordenadas_cidade(nome: str, estado: str, pais: str = "Brasil"):
    query = urllib.parse.quote(f"{nome}, {estado}, {pais}")
    url = f"https://nominatim.openstreetmap.org/search?q={query}&format=json&limit=1"
    req = urllib.request.Request(url, headers={'User-Agent': _obter_user_agent()})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            dados = json.loads(resp.read().decode('utf-8'))
            if dados:
                return Decimal(str(round(float(dados[0]['lat']), 6))), Decimal(str(round(float(dados[0]['lon']), 6)))
    except Exception as e:
        logger.warning("Falha ao buscar coordenadas para '%s - %s': %s", nome, estado, e)
    return None, None


def calcular_distancia_osrm(origem, destino) -> tuple[Decimal, Decimal, str]:
    """
    Calcula distância (km) e duração real (horas) via OSRM, com fallback Haversine.
    Retorna (distancia_km, duracao_horas, fonte_real).
    """
    if not (origem.latitude and origem.longitude and destino.latitude and destino.longitude):
        return Decimal('0.0'), Decimal('0.00'), 'Sem coordenadas'

    coords = f"{origem.longitude},{origem.latitude};{destino.longitude},{destino.latitude}"
    url = f"http://router.project-osrm.org/route/v1/driving/{coords}?overview=false"

    try:
        req = urllib.request.Request(url, headers={'User-Agent': _obter_user_agent()})
        with urllib.request.urlopen(req, timeout=5) as resp:
            dados = json.loads(resp.read().decode('utf-8'))
            if dados.get('code') == 'Ok' and dados.get('routes'):
                rota = dados['routes'][0]
                metros = float(rota.get('distance') or 0)
                dist_km = Decimal(str(round(metros / 1000.0, 1)))
                dur_seg = float(rota.get('duration') or 0)
                if dur_seg > 0:
                    dur_h = Decimal(str(round(dur_seg / 3600.0, 2)))
                else:
                    dur_h = Decimal(str(round(float(dist_km) / 80.0, 2)))
                return dist_km, dur_h, 'OSRM (OpenStreetMap)'
    except Exception as e:
        logger.warning("Falha no OSRM (%s -> %s), usando fallback Haversine: %s", origem, destino, e)

    lat1, lon1 = math.radians(float(origem.latitude)), math.radians(float(origem.longitude))
    lat2, lon2 = math.radians(float(destino.latitude)), math.radians(float(destino.longitude))
    dlat, dlon = lat2 - lat1, lon2 - lon1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    distancia_reta_km = 6371.0 * (2 * math.asin(math.sqrt(a)))
    dist_km = Decimal(str(round(distancia_reta_km * 1.22, 1)))
    dur_h = Decimal(str(round(float(dist_km) / 80.0, 2)))
    return dist_km, dur_h, 'Estimativa Haversine'


def obter_ou_calcular_rota(origem, destino, forcar_recalculo: bool = False) -> dict:
    """
    1. Busca primeiro no banco de dados (RotaRodoviaria).
    2. Se não existir (ou forcar_recalculo=True), consulta Google Routes API / OSRM e salva no banco.
    3. Em caso de fallback (OSRM/Haversine), preserva pedágios já salvos no cache e informa aviso claro.
    """
    if origem.id == destino.id:
        return {
            'distancia_km': Decimal('0.0'),
            'duracao_horas': Decimal('0.00'),
            'valor_pedagios': Decimal('0.00'),
            'fonte': 'Mesma cidade',
            'do_cache': True,
            'pedagios_disponiveis': True,
            'aviso': 'Origem e destino são a mesma cidade.',
        }

    rota_cache = RotaRodoviaria.objects.filter(origem=origem, destino=destino).first()

    if not forcar_recalculo and rota_cache:
        fonte_lower = (rota_cache.fonte_calculo or '').lower()
        pedagios_disp = (
            rota_cache.valor_pedagios > 0
            or 'google' in fonte_lower
            or 'confirmado' in fonte_lower
            or 'manual' in fonte_lower
        )
        return {
            'distancia_km': rota_cache.distancia_km,
            'duracao_horas': rota_cache.duracao_horas,
            'valor_pedagios': rota_cache.valor_pedagios,
            'fonte': f"{rota_cache.fonte_calculo} (Banco Local)",
            'do_cache': True,
            'pedagios_disponiveis': pedagios_disp,
            'aviso': None,
        }

    if not (origem.latitude and origem.longitude):
        lat, lon = buscar_coordenadas_cidade(origem.nome, origem.estado, origem.pais)
        if lat and lon:
            origem.latitude, origem.longitude = lat, lon
            origem.save(update_fields=['latitude', 'longitude'])

    if not (destino.latitude and destino.longitude):
        lat, lon = buscar_coordenadas_cidade(destino.nome, destino.estado, destino.pais)
        if lat and lon:
            destino.latitude, destino.longitude = lat, lon
            destino.save(update_fields=['latitude', 'longitude'])

    api_key = (
        os.getenv('GOOGLE_MAPS_ROUTE_API', '').strip()
        or os.getenv('GOOGLE_MAPS_API_KEY', '').strip()
    )
    dist_km = Decimal('0.0')
    dur_h = Decimal('0.00')
    pedagio = Decimal('0.00')
    fonte = 'OSRM (OpenStreetMap)'
    calculou_google = False
    pedagios_disponiveis = False
    aviso: str | None = None
    erro_google: str | None = None

    if api_key and origem.latitude and origem.longitude and destino.latitude and destino.longitude:
        url = "https://routes.googleapis.com/directions/v2:computeRoutes"
        payload = {
            "origin": {
                "location": {
                    "latLng": {
                        "latitude": float(origem.latitude),
                        "longitude": float(origem.longitude)
                    }
                }
            },
            "destination": {
                "location": {
                    "latLng": {
                        "latitude": float(destino.latitude),
                        "longitude": float(destino.longitude)
                    }
                }
            },
            "travelMode": "DRIVE",
            "routingPreference": "TRAFFIC_UNAWARE",
            "extraComputations": ["TOLLS"],
            "units": "METRIC"
        }
        headers = {
            "Content-Type": "application/json",
            "X-Goog-Api-Key": api_key,
            "X-Goog-FieldMask": "routes.distanceMeters,routes.duration,routes.travelAdvisory.tollInfo"
        }
        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode('utf-8'),
                headers=headers,
                method='POST'
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                dados = json.loads(resp.read().decode('utf-8'))
                if dados.get('routes'):
                    rota = dados['routes'][0]
                    dist_km = Decimal(str(round(rota.get('distanceMeters', 0) / 1000.0, 1)))
                    dur_seg = int(rota.get('duration', '0s').replace('s', ''))
                    dur_h = Decimal(str(round(dur_seg / 3600.0, 2)))

                    toll_info = rota.get('travelAdvisory', {}).get('tollInfo', {})
                    for preco in toll_info.get('estimatedPrice', []):
                        if preco.get('currencyCode') == 'BRL':
                            unidades = Decimal(str(preco.get('units', 0)))
                            nanos = Decimal(str(preco.get('nanos', 0))) / Decimal('1000000000')
                            pedagio += round(unidades + nanos, 2)

                    fonte = 'Google Routes API'
                    calculou_google = True
                    pedagios_disponiveis = True
        except urllib.error.HTTPError as e:
            detalhe_erro = e.read().decode('utf-8', errors='ignore')
            logger.warning("Erro HTTP %s na Google Routes API (%s -> %s): %s", e.code, origem, destino, detalhe_erro)
            if e.code == 403:
                erro_google = (
                    "Google Routes API retornou HTTP 403 (verifique se a Routes API está habilitada e "
                    "permitida na chave GOOGLE_MAPS_ROUTE_API)."
                )
            else:
                erro_google = f"Google Routes API retornou HTTP {e.code}."
        except Exception as e:
            logger.warning("Erro na Google Routes API (%s -> %s): %s", origem, destino, e)
            erro_google = f"Falha ao consultar a Google Routes API ({type(e).__name__})."

    if not calculou_google:
        dist_km, dur_h, fonte = calcular_distancia_osrm(origem, destino)
        pedagios_disponiveis = False

        pedagio_preservado = rota_cache.valor_pedagios if (rota_cache and rota_cache.valor_pedagios > 0) else Decimal('0.00')
        if pedagio_preservado > 0:
            pedagio = pedagio_preservado
            prefixo = f"{erro_google} " if erro_google else ""
            aviso = (
                f"{prefixo}Distância calculada via {fonte}; "
                f"pedágio de R$ {pedagio:.2f} mantido do cache local."
            )
        else:
            if erro_google:
                aviso = (
                    f"{erro_google} Distância calculada via {fonte}, sem pedágios automáticos — "
                    "informe o pedágio manualmente."
                )
            elif not api_key:
                aviso = (
                    f"Chave GOOGLE_MAPS_ROUTE_API não configurada. Distância calculada via {fonte}, "
                    "sem pedágios automáticos."
                )
            else:
                aviso = f"Distância calculada via {fonte}, sem pedágios automáticos."

    if dist_km > 0:
        RotaRodoviaria.objects.update_or_create(
            origem=origem,
            destino=destino,
            defaults={
                'distancia_km': dist_km,
                'duracao_horas': dur_h,
                'valor_pedagios': pedagio,
                'fonte_calculo': fonte,
            }
        )

    return {
        'distancia_km': dist_km,
        'duracao_horas': dur_h,
        'valor_pedagios': pedagio,
        'fonte': fonte,
        'do_cache': False,
        'pedagios_disponiveis': pedagios_disponiveis,
        'aviso': aviso,
    }
