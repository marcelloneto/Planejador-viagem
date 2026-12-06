import datetime
import json
import logging
import urllib.parse
import urllib.request
from collections import Counter, defaultdict

from django.core.cache import cache

from .models import Cidade
from .services import _obter_user_agent, buscar_coordenadas_cidade

logger = logging.getLogger(__name__)

TTL_PREVISAO_SEG = 3 * 3600       # 3 horas
TTL_HISTORICO_SEG = 7 * 86400     # 7 dias
HORIZONTE_PREVISAO_DIAS = 15


def interpretar_weather_code(code: int | None, is_day: int | bool = 1) -> tuple[str, str]:
    """Converte código WMO do Open-Meteo + is_day em (chave_icone, descricao_pt)."""
    dia = bool(is_day)
    if code is None:
        return ('nublado', 'Tempo variável')

    if code == 0:
        return ('sol', 'Céu limpo') if dia else ('lua', 'Noite limpa')
    if code in (1, 2):
        return ('parcial_dia', 'Parcialmente nublado') if dia else ('parcial_noite', 'Parcialmente nublado')
    if code == 3:
        return ('nublado', 'Nublado')
    if code in (45, 48):
        return ('neblina', 'Neblina')
    if code in (51, 53, 55, 56, 57):
        return ('garoa', 'Garoa')
    if code in (61, 63, 65, 66, 67, 80, 81, 82):
        return ('chuva', 'Chuva')
    if code in (71, 73, 75, 77, 85, 86):
        return ('neve', 'Neve')
    if code in (95, 96, 99):
        return ('tempestade', 'Tempestade')
    return ('nublado', 'Tempo variável')


def _garantir_coordenadas(cidade: Cidade) -> bool:
    if cidade.latitude is not None and cidade.longitude is not None:
        return True
    lat, lon = buscar_coordenadas_cidade(cidade.nome, cidade.estado, cidade.pais)
    if lat is not None and lon is not None:
        cidade.latitude, cidade.longitude = lat, lon
        cidade.save(update_fields=['latitude', 'longitude'])
        return True
    return False


def _get_json(url: str, timeout: int = 6) -> dict | None:
    req = urllib.request.Request(url, headers={'User-Agent': _obter_user_agent()})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except Exception as e:
        logger.warning("Falha ao consultar Open-Meteo (%s): %s", url[:120], e)
        return None


def _extrair_hora_iso(valor: str | None) -> str | None:
    if not valor or 'T' not in valor:
        return None
    return valor.split('T', 1)[1][:5]


def _substituir_ano_seguro(data_ref: datetime.date, ano: int) -> datetime.date:
    try:
        return data_ref.replace(year=ano)
    except ValueError:
        # 29/02 em ano não bissexto -> 28/02
        return datetime.date(ano, data_ref.month, 28)


def _consultar_previsao(cidade: Cidade, data_inicio: datetime.date, data_fim: datetime.date) -> dict | None:
    hoje = datetime.date.today()
    limite = hoje + datetime.timedelta(days=HORIZONTE_PREVISAO_DIAS)
    inicio_req = max(data_inicio, hoje)
    fim_req = min(data_fim, limite)
    if fim_req < inicio_req:
        fim_req = inicio_req

    params = urllib.parse.urlencode({
        'latitude': float(cidade.latitude),
        'longitude': float(cidade.longitude),
        'daily': 'temperature_2m_min,temperature_2m_max,weather_code,precipitation_probability_max,precipitation_sum,sunrise,sunset,uv_index_max',
        'hourly': 'temperature_2m,weather_code,precipitation_probability,precipitation,apparent_temperature,wind_speed_10m,cloud_cover,is_day,uv_index',
        'current': 'temperature_2m,is_day,weather_code',
        'start_date': inicio_req.isoformat(),
        'end_date': fim_req.isoformat(),
        'timezone': 'auto',
    })
    url = f"https://api.open-meteo.com/v1/forecast?{params}"
    payload = _get_json(url)
    if not payload:
        return None

    # Clima atual
    atual = None
    cur = payload.get('current') or {}
    if cur.get('temperature_2m') is not None:
        icone_cur, desc_cur = interpretar_weather_code(cur.get('weather_code'), cur.get('is_day', 1))
        atual = {
            'temp': round(float(cur['temperature_2m']), 1),
            'weather_code': cur.get('weather_code'),
            'is_day': bool(cur.get('is_day', 1)),
            'icone': icone_cur,
            'descricao': desc_cur,
        }

    # Diário
    por_dia: dict[str, dict] = {}
    daily = payload.get('daily') or {}
    datas = daily.get('time') or []
    mins = daily.get('temperature_2m_min') or []
    maxs = daily.get('temperature_2m_max') or []
    codes = daily.get('weather_code') or []
    probs = daily.get('precipitation_probability_max') or []
    prec_sums = daily.get('precipitation_sum') or []
    uvs = daily.get('uv_index_max') or []
    sunrises = daily.get('sunrise') or []
    sunsets = daily.get('sunset') or []

    for idx, data_iso in enumerate(datas):
        try:
            d_obj = datetime.date.fromisoformat(data_iso)
            chave_br = d_obj.strftime('%d/%m/%Y')
        except ValueError:
            continue
        code = codes[idx] if idx < len(codes) else None
        icone, desc = interpretar_weather_code(code, is_day=1)
        por_dia[chave_br] = {
            'data': chave_br,
            'tipo': 'previsao',
            'temp_min': round(float(mins[idx]), 1) if idx < len(mins) and mins[idx] is not None else None,
            'temp_max': round(float(maxs[idx]), 1) if idx < len(maxs) and maxs[idx] is not None else None,
            'weather_code': code,
            'icone': icone,
            'descricao': desc,
            'prob_chuva_max': int(round(probs[idx])) if idx < len(probs) and probs[idx] is not None else None,
            'precipitacao_mm': round(float(prec_sums[idx]), 1) if idx < len(prec_sums) and prec_sums[idx] is not None else 0.0,
            'uv_max': round(float(uvs[idx]), 1) if idx < len(uvs) and uvs[idx] is not None else None,
            'sunrise': _extrair_hora_iso(sunrises[idx]) if idx < len(sunrises) else None,
            'sunset': _extrair_hora_iso(sunsets[idx]) if idx < len(sunsets) else None,
        }

    # Horário
    por_hora: dict[str, dict[str, dict]] = defaultdict(dict)
    hourly = payload.get('hourly') or {}
    h_times = hourly.get('time') or []
    h_temps = hourly.get('temperature_2m') or []
    h_codes = hourly.get('weather_code') or []
    h_probs = hourly.get('precipitation_probability') or []
    h_prec = hourly.get('precipitation') or []
    h_app = hourly.get('apparent_temperature') or []
    h_wind = hourly.get('wind_speed_10m') or []
    h_cloud = hourly.get('cloud_cover') or []
    h_is_day = hourly.get('is_day') or []
    h_uv = hourly.get('uv_index') or []

    for idx, ts in enumerate(h_times):
        if 'T' not in ts:
            continue
        data_iso, hora_str = ts.split('T', 1)
        try:
            chave_br = datetime.date.fromisoformat(data_iso).strftime('%d/%m/%Y')
        except ValueError:
            continue
        hora_chave = hora_str[:5]
        code = h_codes[idx] if idx < len(h_codes) else None
        is_day_val = h_is_day[idx] if idx < len(h_is_day) else 1
        icone, desc = interpretar_weather_code(code, is_day_val)
        por_hora[chave_br][hora_chave] = {
            'temp': round(float(h_temps[idx]), 1) if idx < len(h_temps) and h_temps[idx] is not None else None,
            'sensacao': round(float(h_app[idx]), 1) if idx < len(h_app) and h_app[idx] is not None else None,
            'weather_code': code,
            'is_day': bool(is_day_val),
            'icone': icone,
            'descricao': desc,
            'prob_chuva': int(round(h_probs[idx])) if idx < len(h_probs) and h_probs[idx] is not None else None,
            'precipitacao_mm': round(float(h_prec[idx]), 1) if idx < len(h_prec) and h_prec[idx] is not None else 0.0,
            'vento_kmh': round(float(h_wind[idx]), 1) if idx < len(h_wind) and h_wind[idx] is not None else None,
            'nuvens_pct': int(round(h_cloud[idx])) if idx < len(h_cloud) and h_cloud[idx] is not None else None,
            'uv_index': round(float(h_uv[idx]), 1) if idx < len(h_uv) and h_uv[idx] is not None else None,
        }

    # Resumo consolidado e alertas
    lista_dias = list(por_dia.values())
    temp_mins = [d['temp_min'] for d in lista_dias if d['temp_min'] is not None]
    temp_maxs = [d['temp_max'] for d in lista_dias if d['temp_max'] is not None]
    probs_max = [d['prob_chuva_max'] for d in lista_dias if d['prob_chuva_max'] is not None]
    precs_dias = [d['precipitacao_mm'] for d in lista_dias if d.get('precipitacao_mm') is not None]
    uvs_max = [d['uv_max'] for d in lista_dias if d['uv_max'] is not None]
    icones_cont = Counter(d['icone'] for d in lista_dias)
    icone_dom = icones_cont.most_common(1)[0][0] if icones_cont else 'sol'

    alertas = []
    if probs_max and max(probs_max) >= 70:
        alertas.append(f"Alta chance de chuva no período (até {max(probs_max)}%).")
    if precs_dias and max(precs_dias) >= 15.0:
        alertas.append(f"Possibilidade de chuva forte (até {max(precs_dias):.1f} mm/dia).")
    if uvs_max and max(uvs_max) >= 8.0:
        alertas.append(f"Índice UV muito alto/extremo (até {max(uvs_max)}).")

    return {
        'tipo': 'previsao',
        'atual': atual,
        'resumo_periodo': {
            'temp_min': min(temp_mins) if temp_mins else None,
            'temp_max': max(temp_maxs) if temp_maxs else None,
            'prob_chuva_max': max(probs_max) if probs_max else None,
            'precipitacao_total_mm': round(sum(precs_dias), 1) if precs_dias else 0.0,
            'precipitacao_media_mm': round(sum(precs_dias) / len(precs_dias), 1) if precs_dias else 0.0,
            'pct_dias_chuva': None,
            'uv_max': max(uvs_max) if uvs_max else None,
            'icone': icone_dom,
            'descricao': lista_dias[0]['descricao'] if lista_dias else 'Previsão',
        },
        'alertas_clima': alertas,
        'por_dia': por_dia,
        'por_hora': dict(por_hora),
    }


def _consultar_historico(cidade: Cidade, data_inicio: datetime.date, data_fim: datetime.date) -> dict | None:
    """Calcula média climática dos últimos 3 anos completos para datas > 16 dias no futuro."""
    hoje = datetime.date.today()
    ano_base = hoje.year - 1
    anos = [ano_base - 2, ano_base - 1, ano_base]
    total_dias = min(max(1, (data_fim - data_inicio).days + 1), 30)

    acum_por_offset: dict[int, dict] = {
        i: {'mins': [], 'maxs': [], 'precs': [], 'codes': []}
        for i in range(total_dias)
    }

    for ano in anos:
        d_ini_hist = _substituir_ano_seguro(data_inicio, ano)
        d_fim_hist = d_ini_hist + datetime.timedelta(days=total_dias - 1)
        if d_fim_hist >= hoje:
            continue

        params = urllib.parse.urlencode({
            'latitude': float(cidade.latitude),
            'longitude': float(cidade.longitude),
            'start_date': d_ini_hist.isoformat(),
            'end_date': d_fim_hist.isoformat(),
            'daily': 'temperature_2m_min,temperature_2m_max,precipitation_sum,weather_code',
            'timezone': 'auto',
        })
        payload = _get_json(f"https://archive-api.open-meteo.com/v1/archive?{params}")
        if not payload:
            continue

        daily = payload.get('daily') or {}
        mins = daily.get('temperature_2m_min') or []
        maxs = daily.get('temperature_2m_max') or []
        precs = daily.get('precipitation_sum') or []
        codes = daily.get('weather_code') or []

        for i in range(min(total_dias, len(daily.get('time') or []))):
            if i < len(mins) and mins[i] is not None:
                acum_por_offset[i]['mins'].append(float(mins[i]))
            if i < len(maxs) and maxs[i] is not None:
                acum_por_offset[i]['maxs'].append(float(maxs[i]))
            if i < len(precs) and precs[i] is not None:
                acum_por_offset[i]['precs'].append(float(precs[i]))
            if i < len(codes) and codes[i] is not None:
                acum_por_offset[i]['codes'].append(int(codes[i]))

    por_dia: dict[str, dict] = {}
    todos_mins, todos_maxs, todas_precs = [], [], []
    dias_com_chuva = 0
    total_amostras_chuva = 0

    for i in range(total_dias):
        bucket = acum_por_offset[i]
        if not bucket['mins'] and not bucket['maxs']:
            continue
        data_alvo = data_inicio + datetime.timedelta(days=i)
        chave_br = data_alvo.strftime('%d/%m/%Y')

        t_min = round(sum(bucket['mins']) / len(bucket['mins']), 1) if bucket['mins'] else None
        t_max = round(sum(bucket['maxs']) / len(bucket['maxs']), 1) if bucket['maxs'] else None
        p_med = round(sum(bucket['precs']) / len(bucket['precs']), 1) if bucket['precs'] else 0.0
        code_dom = Counter(bucket['codes']).most_common(1)[0][0] if bucket['codes'] else 2
        icone, desc = interpretar_weather_code(code_dom, is_day=1)

        if t_min is not None:
            todos_mins.append(t_min)
        if t_max is not None:
            todos_maxs.append(t_max)
        todas_precs.extend(bucket['precs'])
        for p in bucket['precs']:
            total_amostras_chuva += 1
            if p >= 1.0:
                dias_com_chuva += 1

        prob_est = int(round((sum(1 for p in bucket['precs'] if p >= 1.0) / len(bucket['precs'])) * 100)) if bucket['precs'] else None

        por_dia[chave_br] = {
            'data': chave_br,
            'tipo': 'historico',
            'temp_min': t_min,
            'temp_max': t_max,
            'weather_code': code_dom,
            'icone': icone,
            'descricao': f"{desc} (média histórica)",
            'prob_chuva_max': prob_est,
            'precipitacao_mm': p_med,
            'precipitacao_media_mm': p_med,
            'uv_max': None,
            'sunrise': None,
            'sunset': None,
        }

    if not por_dia:
        return None

    # Busca opcional do clima atual na cidade (melhor esforço)
    atual = None
    cur_params = urllib.parse.urlencode({
        'latitude': float(cidade.latitude),
        'longitude': float(cidade.longitude),
        'current': 'temperature_2m,is_day,weather_code',
        'timezone': 'auto',
    })
    cur_payload = _get_json(f"https://api.open-meteo.com/v1/forecast?{cur_params}", timeout=4)
    if cur_payload and (cur_payload.get('current') or {}).get('temperature_2m') is not None:
        cur = cur_payload['current']
        icone_cur, desc_cur = interpretar_weather_code(cur.get('weather_code'), cur.get('is_day', 1))
        atual = {
            'temp': round(float(cur['temperature_2m']), 1),
            'weather_code': cur.get('weather_code'),
            'is_day': bool(cur.get('is_day', 1)),
            'icone': icone_cur,
            'descricao': desc_cur,
        }

    pct_chuva = int(round((dias_com_chuva / total_amostras_chuva) * 100)) if total_amostras_chuva else 0
    prec_media = round(sum(todas_precs) / len(todas_precs), 1) if todas_precs else 0.0
    icones_dom = Counter(d['icone'] for d in por_dia.values()).most_common(1)[0][0]

    alertas = []
    if pct_chuva >= 50:
        alertas.append(f"Época historicamente chuvosa ({pct_chuva}% dos dias com chuva nos últimos 3 anos).")

    return {
        'tipo': 'historico',
        'atual': atual,
        'resumo_periodo': {
            'temp_min': round(sum(todos_mins) / len(todos_mins), 1) if todos_mins else None,
            'temp_max': round(sum(todos_maxs) / len(todos_maxs), 1) if todos_maxs else None,
            'prob_chuva_max': pct_chuva,
            'precipitacao_total_mm': round(sum(d['precipitacao_mm'] for d in por_dia.values()), 1),
            'precipitacao_media_mm': prec_media,
            'pct_dias_chuva': pct_chuva,
            'uv_max': None,
            'icone': icones_dom,
            'descricao': 'Média climática (últimos 3 anos)',
        },
        'alertas_clima': alertas,
        'por_dia': por_dia,
        'por_hora': {},
    }


def obter_clima_periodo_cidade(
    cidade: Cidade,
    data_inicio: datetime.date,
    data_fim: datetime.date,
) -> dict | None:
    if not _garantir_coordenadas(cidade):
        return None

    hoje = datetime.date.today()
    limite_previsao = hoje + datetime.timedelta(days=HORIZONTE_PREVISAO_DIAS)
    eh_previsao = data_inicio <= limite_previsao

    cache_key = f"clima:v2:{cidade.id}:{'prev' if eh_previsao else 'hist'}:{data_inicio.isoformat()}:{data_fim.isoformat()}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    if eh_previsao:
        resultado = _consultar_previsao(cidade, data_inicio, data_fim)
        ttl = TTL_PREVISAO_SEG
    else:
        resultado = _consultar_historico(cidade, data_inicio, data_fim)
        ttl = TTL_HISTORICO_SEG

    if resultado:
        cache.set(cache_key, resultado, ttl)
    return resultado


def obter_clima_viagem(viagem) -> dict:
    from simulador.services import calcular_simulacao_viagem

    sim = calcular_simulacao_viagem(viagem)
    estadias = sim.get('estadias_destinos') or []

    cidades_map = {
        c.id: c for c in Cidade.objects.filter(id__in=[e['cidade_id'] for e in estadias])
    }

    estadias_clima = []
    grade_clima: dict[str, dict] = {}

    for est in estadias:
        cidade = cidades_map.get(est['cidade_id'])
        if not cidade:
            estadias_clima.append(None)
            continue

        try:
            d_ini = datetime.datetime.strptime(est['chegada'], '%d/%m/%Y %H:%M').date()
            d_fim = datetime.datetime.strptime(est['saida'], '%d/%m/%Y %H:%M').date()
        except ValueError:
            estadias_clima.append(None)
            continue

        clima = obter_clima_periodo_cidade(cidade, d_ini, d_fim)
        if not clima:
            estadias_clima.append(None)
            continue

        estadias_clima.append({
            'cidade_id': cidade.id,
            'cidade_nome': est['cidade_nome'],
            'tipo': clima['tipo'],
            'atual': clima['atual'],
            'resumo_periodo': clima['resumo_periodo'],
            'alertas_clima': clima['alertas_clima'],
        })

        for data_br, dia_info in clima['por_dia'].items():
            grade_clima[data_br] = {
                'cidade_nome': cidade.nome,
                'tipo': clima['tipo'],
                'dia': dia_info,
                'horas': clima['por_hora'].get(data_br, {}),
            }

    return {
        'ok': True,
        'estadias_clima': estadias_clima,
        'grade_clima': grade_clima,
    }
