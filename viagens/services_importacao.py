from decimal import Decimal, InvalidOperation
from django.db import transaction
from django.utils.dateparse import parse_date, parse_datetime, parse_time
from django.utils.timezone import is_naive, make_aware

from lugares.models import Aeroporto, Cidade
from lugares.services import obter_ou_calcular_rota
from simulador.planejamento import ConflitoAgenda, substituir_sobreposicoes, titulo_item
from .models import Deslocamento, Hospedagem, LinkSalvo, Passeio, Viagem


def converter_datetime(valor_str):
    if not valor_str:
        return None
    dt = parse_datetime(str(valor_str).strip())
    if dt and is_naive(dt):
        return make_aware(dt)
    return dt


def _to_decimal(valor, padrao: Decimal | None = Decimal('0.00')) -> Decimal | None:
    if valor is None or str(valor).strip() == "":
        return padrao
    try:
        return Decimal(str(valor).replace(',', '.').strip())
    except (InvalidOperation, ValueError):
        return padrao


def _to_int(valor, padrao: int | None = 0) -> int | None:
    if valor is None or str(valor).strip() == "":
        return padrao
    try:
        return int(valor)
    except (TypeError, ValueError):
        return padrao


def obter_ou_criar_cidade(nome: str | None, estado: str = '', pais: str = 'Brasil') -> Cidade | None:
    nome_limpo = (nome or '').strip()
    if not nome_limpo:
        return None
    estado_limpo = (estado or '').strip()
    pais_limpo = (pais or 'Brasil').strip() or 'Brasil'

    existente = Cidade.objects.filter(
        nome__iexact=nome_limpo,
        estado__iexact=estado_limpo,
    ).first()
    if existente:
        return existente

    cidade, _ = Cidade.objects.get_or_create(
        nome=nome_limpo,
        estado=estado_limpo,
        pais=pais_limpo,
    )
    return cidade


def _normalizar_payload_em_grupos(payload) -> dict[str, list[dict]]:
    """
    Normaliza qualquer um dos dois formatos suportados:
    1) Agrupado: {"deslocamentos": [...], "hospedagens": [...], "passeios": [...], "links_salvos": [...]}
    2) Lista (ou objeto único) com campo "tipo": [{"tipo": "hospedagem", ...}, ...]
    """
    grupos: dict[str, list[dict]] = {
        'deslocamentos': [],
        'hospedagens': [],
        'passeios': [],
        'links_salvos': [],
    }

    if isinstance(payload, dict):
        chaves_grupo = ('deslocamentos', 'hospedagens', 'passeios', 'links_salvos', 'links')
        if any(k in payload for k in chaves_grupo):
            grupos['deslocamentos'].extend(payload.get('deslocamentos') or [])
            grupos['hospedagens'].extend(payload.get('hospedagens') or [])
            grupos['passeios'].extend(payload.get('passeios') or [])
            grupos['links_salvos'].extend(payload.get('links_salvos') or [])
            grupos['links_salvos'].extend(payload.get('links') or [])
            return grupos
        itens = [payload]
    elif isinstance(payload, list):
        itens = payload
    else:
        raise ValueError("O JSON deve ser um objeto ou uma lista de objetos.")

    mapa_tipo = {
        'deslocamento': 'deslocamentos',
        'hospedagem': 'hospedagens',
        'passeio': 'passeios',
        'link': 'links_salvos',
        'link_salvo': 'links_salvos',
    }
    for item in itens:
        if not isinstance(item, dict):
            continue
        chave = mapa_tipo.get(str(item.get('tipo', '')).strip().lower())
        if chave:
            grupos[chave].append(item)

    return grupos


@transaction.atomic
def importar_dados_viagem(viagem: Viagem, user, payload, calcular_rotas: bool = True) -> dict[str, int]:
    Viagem.objects.select_for_update().only('pk').get(pk=viagem.pk)
    grupos = _normalizar_payload_em_grupos(payload)
    contadores = {'deslocamento': 0, 'hospedagem': 0, 'passeio': 0, 'link': 0}

    # 1. Deslocamentos
    meios_validos = set(Deslocamento.MeioTransporte.values)
    combustiveis_validos = set(Deslocamento.TipoCombustivel.values)

    for d in grupos['deslocamentos']:
        origem_iata = (d.get('origem_iata') or d.get('aeroporto_origem_iata') or '').strip().upper()
        destino_iata = (d.get('destino_iata') or d.get('aeroporto_destino_iata') or '').strip().upper()

        origem_aero = Aeroporto.objects.filter(codigo_iata=origem_iata).select_related('cidade').first() if origem_iata else None
        destino_aero = Aeroporto.objects.filter(codigo_iata=destino_iata).select_related('cidade').first() if destino_iata else None

        origem = (
            origem_aero.cidade if origem_aero else obter_ou_criar_cidade(
                d.get('origem_cidade'), d.get('origem_estado', '')
            )
        )
        destino = (
            destino_aero.cidade if destino_aero else obter_ou_criar_cidade(
                d.get('destino_cidade'), d.get('destino_estado', '')
            )
        )
        dt_saida = converter_datetime(d.get('data_hora_saida'))
        dt_chegada = converter_datetime(d.get('data_hora_chegada'))

        if not (origem and destino and dt_saida and dt_chegada):
            raise ValueError(
                "Deslocamento inválido: origem, destino, data_hora_saida e data_hora_chegada são obrigatórios."
            )
        if dt_chegada <= dt_saida:
            raise ValueError("Deslocamento inválido: a chegada deve ser posterior à saída.")

        meio = d.get('meio_transporte', Deslocamento.MeioTransporte.AVIAO)
        if meio not in meios_validos:
            meio = Deslocamento.MeioTransporte.AVIAO

        tipo_comb = d.get('tipo_combustivel', Deslocamento.TipoCombustivel.GASOLINA)
        if tipo_comb not in combustiveis_validos:
            tipo_comb = Deslocamento.TipoCombustivel.GASOLINA

        dist_km = _to_decimal(d.get('distancia_km'), Decimal('0.0'))
        pedagios = _to_decimal(d.get('valor_pedagios'), Decimal('0.00'))

        if calcular_rotas and meio in [Deslocamento.MeioTransporte.CARRO_PROPRIO, Deslocamento.MeioTransporte.CARRO_ALUGADO] and dist_km <= 0:
            rota = obter_ou_calcular_rota(origem, destino)
            dist_km = rota['distancia_km']
            if pedagios <= 0:
                pedagios = rota['valor_pedagios']

        preco_gas = _to_decimal(d.get('preco_combustivel_litro'), None)
        preco_alc = _to_decimal(d.get('preco_alcool_litro'), None)

        item = Deslocamento(
            viagem=viagem,
            origem_cidade=origem,
            destino_cidade=destino,
            origem_aeroporto=origem_aero,
            destino_aeroporto=destino_aero,
            meio_transporte=meio,
            tipo_combustivel=tipo_comb,
            companhia_ou_descricao=d.get('companhia_ou_descricao', '') or '',
            link_oferta=d.get('link_oferta', '') or '',
            data_hora_saida=dt_saida,
            data_hora_chegada=dt_chegada,
            valor_passagem_unitaria=_to_decimal(d.get('valor_passagem_unitaria'), Decimal('0.00')),
            taxas_extras=_to_decimal(d.get('taxas_extras'), Decimal('0.00')),
            distancia_km=dist_km,
            consumo_manual_km_l=_to_decimal(d.get('consumo_manual_km_l'), None),
            preco_combustivel_litro=preco_gas if (preco_gas and preco_gas > 0) else None,
            preco_alcool_litro=preco_alc if (preco_alc and preco_alc > 0) else None,
            valor_pedagios=pedagios,
            valor_diaria_aluguel=_to_decimal(d.get('valor_diaria_aluguel'), Decimal('0.00')),
            dias_aluguel=max(0, _to_int(d.get('dias_aluguel'), 0)),
            selecionado=bool(d.get('selecionado', True)),
        )
        _salvar_item_importado(item)
        contadores['deslocamento'] += 1

    # 2. Hospedagens
    regimes_validos = set(Hospedagem.RegimeAlimentacao.values)
    for h in grupos['hospedagens']:
        cidade = obter_ou_criar_cidade(
            h.get('cidade_nome') or h.get('cidade'),
            h.get('cidade_estado') or h.get('estado', ''),
        )
        if not cidade:
            raise ValueError("Hospedagem inválida: cidade é obrigatória.")

        checkin_hora = parse_time(str(h.get('horario_checkin') or '14:00')) or parse_time('14:00')
        checkout_hora = parse_time(str(h.get('horario_checkout') or '12:00')) or parse_time('12:00')
        data_checkin = parse_date(str(h['data_checkin'])) if h.get('data_checkin') else None

        regime = h.get('regime_alimentacao', Hospedagem.RegimeAlimentacao.CAFE_MANHA)
        if regime not in regimes_validos:
            regime = Hospedagem.RegimeAlimentacao.CAFE_MANHA

        item = Hospedagem(
            viagem=viagem,
            cidade=cidade,
            nome=h.get('nome') or 'Hospedagem Importada',
            endereco=h.get('endereco', '') or '',
            valor_diaria=_to_decimal(h.get('valor_diaria'), Decimal('0.00')),
            quantidade_diarias=max(1, _to_int(h.get('quantidade_diarias'), 1)),
            taxa_limpeza_ou_servico=_to_decimal(h.get('taxa_limpeza_ou_servico'), Decimal('0.00')),
            data_checkin=data_checkin,
            horario_checkin=checkin_hora,
            horario_checkout=checkout_hora,
            regime_alimentacao=regime,
            distancia_praia_m=_to_int(h.get('distancia_praia_m'), None),
            distancia_centro_m=_to_int(h.get('distancia_centro_m'), None),
            avaliacao_publica=_to_decimal(h.get('avaliacao_publica'), Decimal('8.0')),
            link_reserva=h.get('link_reserva', '') or '',
            link_mapa_embed=h.get('link_mapa_embed', '') or '',
            observacoes=h.get('observacoes_extracao') or h.get('observacoes', '') or '',
            selecionado=bool(h.get('selecionado', False)),
        )
        _salvar_item_importado(item)
        contadores['hospedagem'] += 1

    # 3. Passeios
    for p in grupos['passeios']:
        cidade = obter_ou_criar_cidade(
            p.get('cidade_nome') or p.get('cidade'),
            p.get('cidade_estado') or p.get('estado', ''),
        )
        dt_inicio = converter_datetime(p.get('data_hora_inicio'))
        if not (cidade and dt_inicio):
            raise ValueError("Passeio inválido: cidade e data_hora_inicio são obrigatórios.")

        custo_unit = p.get('custo_unitario')
        if custo_unit is None:
            custo_unit = p.get('valor_por_pessoa', 0)

        custo_loc = p.get('custo_deslocamento_local')
        if custo_loc is None:
            custo_loc = p.get('custo_transporte_local', 0)

        link_ref = p.get('link_referencia') or p.get('link_ingresso') or ''

        Passeio.objects.create(
            viagem=viagem,
            cidade=cidade,
            nome=p.get('nome') or 'Passeio Importado',
            descricao=p.get('descricao', '') or '',
            link_referencia=link_ref,
            link_mapa_embed=p.get('link_mapa_embed', '') or '',
            data_hora_inicio=dt_inicio,
            duracao_horas=_to_decimal(p.get('duracao_horas'), Decimal('2.0')),
            custo_unitario=_to_decimal(custo_unit, Decimal('0.00')),
            custo_deslocamento_local=_to_decimal(custo_loc, Decimal('0.00')),
            selecionado=bool(p.get('selecionado', True)),
        )
        contadores['passeio'] += 1

    # 4. Links Salvos
    categorias_validas = set(LinkSalvo.Categoria.values)
    for lk in grupos['links_salvos']:
        cidade = None
        if lk.get('cidade_nome') or lk.get('cidade'):
            cidade = obter_ou_criar_cidade(
                lk.get('cidade_nome') or lk.get('cidade'),
                lk.get('cidade_estado') or lk.get('estado', ''),
            )

        categoria = lk.get('categoria', LinkSalvo.Categoria.ROTEIRO_DICA)
        if categoria not in categorias_validas:
            categoria = LinkSalvo.Categoria.ROTEIRO_DICA

        LinkSalvo.objects.create(
            proprietario=user,
            viagem=viagem,
            cidade=cidade,
            titulo=lk.get('titulo') or 'Referência',
            url=lk.get('url') or 'https://',
            categoria=categoria,
            valor_referencia=_to_decimal(lk.get('valor_referencia'), None),
            observacoes=lk.get('observacoes', '') or '',
        )
        contadores['link'] += 1

    return contadores


def _salvar_item_importado(item):
    try:
        substituir_sobreposicoes(item)
    except ConflitoAgenda as exc:
        raise ValueError(
            f'{titulo_item(item)} está sobreposto a um item ativo. '
            'Ajuste o período ou importe essa alternativa com "selecionado": false.'
        ) from exc
    item.save()
