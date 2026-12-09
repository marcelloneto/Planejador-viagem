import json
import logging
import os
import re
import urllib.error
import urllib.request
from django.db.models import Q

from .models import Aeroporto, Cidade

logger = logging.getLogger(__name__)
TIPOS_BUSCA = {
    'airport': ('aeroporto', {'airport', 'international_airport', 'airstrip'}),
    'bus_station': ('rodoviária', {'bus_station', 'transit_station', 'transit_depot'}),
    'lodging': (
        'hotel', {'lodging', 'hotel', 'motel', 'hostel', 'resort_hotel', 'guest_house', 'bed_and_breakfast'},
    ),
}
TIPOS_AUTOCOMPLETE = {
    'airport': ['airport', 'international_airport', 'airstrip'],
    'bus_station': ['bus_station', 'transit_station', 'transit_depot'],
    'lodging': ['hotel', 'lodging', 'resort_hotel', 'hostel', 'guest_house'],
    'cidade': ['(cities)'],
}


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


def _preparar_consulta(consulta, tipo, cidade):
    if not tipo:
        return f'{consulta}, {cidade}' if cidade and cidade.nome.casefold() not in consulta.casefold() else consulta

    if tipo == 'airport':
        aeroporto = Aeroporto.objects.select_related('cidade').filter(codigo_iata__iexact=consulta).first()
        if aeroporto:
            return f'{aeroporto.nome}, {aeroporto.cidade}'

    cidades_pelo_nome = list(Cidade.objects.filter(nome__iexact=consulta)[:2])
    cidade_consultada = cidades_pelo_nome[0] if len(cidades_pelo_nome) == 1 else None
    if tipo == 'airport' and cidade_consultada:
        aeroportos = list(cidade_consultada.aeroportos.all()[:2])
        if len(aeroportos) == 1:
            return f'{aeroportos[0].nome}, {cidade_consultada}'

    categoria = TIPOS_BUSCA[tipo][0]
    referencia = cidade_consultada or cidade
    if cidade_consultada:
        return f'{categoria} em {cidade_consultada}'
    if tipo != 'lodging' and not re.search(rf'\b{categoria}', consulta, re.IGNORECASE):
        consulta = f'{categoria} {consulta}'
    if referencia and referencia.nome.casefold() not in consulta.casefold():
        consulta = f'{consulta}, {referencia}'
    return consulta


def _consultar_places(acao, dados, campos):
    chave = os.getenv('GOOGLE_PLACES_API_KEY', '').strip() or os.getenv('GOOGLE_MAPS_API_KEY', '').strip()
    if not chave:
        raise ValueError('A busca do Google Maps ainda não está configurada. Use o catálogo de cidades e aeroportos.')
    req = urllib.request.Request(
        f'https://places.googleapis.com/v1/places:{acao}',
        data=json.dumps(dados).encode('utf-8'),
        headers={
            'Content-Type': 'application/json',
            'X-Goog-Api-Key': chave,
            'X-Goog-FieldMask': campos,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=6) as resposta:
            return json.load(resposta)
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        logger.warning('Busca do Google Places indisponível (%s)', type(exc).__name__)
        raise RuntimeError('O Google Maps está indisponível para esta busca. Tente novamente ou use o catálogo.') from exc


def buscar_places(consulta, tipo='', cidade=None):
    dados = {
        'textQuery': _preparar_consulta(consulta, tipo, cidade),
        'languageCode': 'pt-BR', 'regionCode': 'BR', 'pageSize': 6,
    }
    if tipo:
        dados['includedType'] = tipo
    resposta = _consultar_places(
        'searchText', dados,
        'places.id,places.displayName,places.formattedAddress,places.addressComponents,'
        'places.attributions,places.types',
    )
    resultados = []
    for place in resposta.get('places', []):
        if not place.get('id'):
            continue
        if tipo and not TIPOS_BUSCA[tipo][1].intersection(place.get('types', [])):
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


def _cidade_da_sugestao(nome, contexto, apenas_cidade):
    if apenas_cidade:
        # Na coleção (cities), o texto principal é o município.
        cidade_nome = nome
        sufixo = contexto
    else:
        # Para um estabelecimento, só inferimos se o complemento traz "Cidade - UF"
        # ou "Cidade, UF". Assim, o nome de uma rua ou bairro por si só não preenche a cidade.
        local = re.search(r'(?:^|,)\s*([^,–]+?)\s*(?:\s+[-–]\s+|,\s*)([A-Z]{2})(?=\s*,|$)', contexto)
        if not local:
            return None, ''
        cidade_nome, uf = local.groups()
        sufixo = contexto[local.start(2):]

    cidades = Cidade.objects.filter(nome__iexact=cidade_nome.strip())
    regiao = sufixo.split(',', 1)[0].strip()
    if regiao not in ('', 'Brasil', 'Brazil') and (',' in sufixo or re.fullmatch(r'[A-Z]{2}', regiao)):
        cidades = cidades.filter(estado__iexact=regiao)
    if sufixo.rstrip().endswith(('Brasil', 'Brazil')):
        cidades = cidades.filter(pais__iexact='Brasil')
    candidatas = list(cidades[:2])
    if len(candidatas) == 1:
        return candidatas[0].id, str(candidatas[0])
    return None, ''


def sugerir_places(consulta, tipo='', cidade=None):
    entrada = consulta if tipo == 'cidade' else _preparar_consulta(consulta, tipo, None)
    dados = {'input': entrada, 'languageCode': 'pt-BR', 'regionCode': 'BR'}
    if tipo:
        dados['includedPrimaryTypes'] = TIPOS_AUTOCOMPLETE[tipo]
    if cidade and cidade.latitude is not None and cidade.longitude is not None:
        dados['locationBias'] = {'circle': {
            'center': {'latitude': float(cidade.latitude), 'longitude': float(cidade.longitude)},
            'radius': 50000.0,
        }}
    elif cidade and tipo != 'cidade' and cidade.nome.casefold() not in entrada.casefold():
        dados['input'] = f'{entrada}, {cidade}'

    resposta = _consultar_places(
        'autocomplete', dados,
        'suggestions.placePrediction.placeId,suggestions.placePrediction.structuredFormat,'
        'suggestions.placePrediction.text',
    )
    resultados = []
    for sugestao in resposta.get('suggestions', []):
        place = sugestao.get('placePrediction', {})
        if not place.get('placeId'):
            continue
        formato = place.get('structuredFormat', {})
        nome = formato.get('mainText', {}).get('text') or place.get('text', {}).get('text', '')
        contexto = formato.get('secondaryText', {}).get('text', '')
        cidade_id, cidade_nome = _cidade_da_sugestao(nome, contexto, tipo == 'cidade')
        resultados.append({
            'id': place['placeId'],
            'nome': nome,
            'endereco': contexto,
            'cidade_id': cidade_id,
            'cidade_nome': cidade_nome,
            'atribuicoes': [],
        })
    return resultados
