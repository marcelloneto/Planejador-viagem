import json
import logging
import os
import urllib.error
import urllib.request
from django.db.models import Q

from .models import Cidade

logger = logging.getLogger(__name__)
TIPOS_TERMINAL = {'airport', 'bus_station'}


def _cidade_place(componentes):
    def componente(tipo):
        return next((parte for parte in componentes if tipo in parte.get('types', [])), {})

    estado = componente('administrative_area_level_1')
    pais = componente('country')
    candidatos = [
        componente(tipo).get('longText')
        for tipo in ('locality', 'administrative_area_level_2', 'postal_town')
    ]
    for nome in dict.fromkeys(filter(None, candidatos)):
        cidades = Cidade.objects.filter(nome__iexact=nome)
        if pais.get('longText'):
            cidades = cidades.filter(pais__iexact=pais['longText'])
        if estado:
            cidades = cidades.filter(Q(estado__iexact=estado.get('shortText', '')) | Q(estado__iexact=estado.get('longText', '')))
        candidatas = list(cidades[:2])
        if len(candidatas) == 1:
            return candidatas[0].pk, str(candidatas[0])
    return None, ', '.join(filter(None, [next(filter(None, candidatos), None), estado.get('shortText')]))


def buscar_places(consulta, tipo=''):
    chave = os.getenv('GOOGLE_PLACES_API_KEY', '').strip() or os.getenv('GOOGLE_MAPS_API_KEY', '').strip()
    if not chave:
        raise ValueError('A busca do Google Maps ainda não está configurada. Use o catálogo de cidades e aeroportos.')
    dados = {'textQuery': consulta, 'languageCode': 'pt-BR', 'regionCode': 'BR', 'pageSize': 6}
    if tipo in TIPOS_TERMINAL:
        dados.update(includedType=tipo, strictTypeFiltering=True)
    req = urllib.request.Request(
        'https://places.googleapis.com/v1/places:searchText',
        data=json.dumps(dados).encode('utf-8'),
        headers={
            'Content-Type': 'application/json',
            'X-Goog-Api-Key': chave,
            'X-Goog-FieldMask': 'places.id,places.displayName,places.formattedAddress,places.addressComponents,places.attributions',
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=6) as resposta:
            places = json.load(resposta).get('places', [])
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        logger.warning('Busca do Google Places indisponível (%s)', type(exc).__name__)
        raise RuntimeError('O Google Maps está indisponível para esta busca. Tente novamente ou use o catálogo.') from exc

    resultados = []
    for place in places:
        if not place.get('id'):
            continue
        cidade_id, cidade_nome = _cidade_place(place.get('addressComponents', []))
        resultados.append({
            'id': place['id'],
            'nome': place.get('displayName', {}).get('text', ''),
            'endereco': place.get('formattedAddress', ''),
            'cidade_id': cidade_id,
            'cidade_nome': cidade_nome,
            'atribuicoes': place.get('attributions', []),
        })
    return resultados
