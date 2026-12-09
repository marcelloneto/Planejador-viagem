from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal

from django.utils.timezone import localtime

from viagens.models import Viagem
from .planejamento import avisos_planejamento, cobertura_hospedagens


def _hospedagem_sobrepoe_estadia(hospedagem, data_inicio, data_fim) -> bool:
    if not hospedagem.data_checkin or not hospedagem.data_checkout_calculada:
        return False
    if data_fim > data_inicio:
        return (
            hospedagem.data_checkin < data_fim
            and hospedagem.data_checkout_calculada > data_inicio
        )
    return hospedagem.data_checkin == data_inicio


def calcular_simulacao_viagem(
    viagem: Viagem,
    deslocamentos=None,
    hospedagens=None,
    passeios=None,
    incluir_cronograma=True,
) -> dict:
    if deslocamentos is None:
        deslocamentos = list(
            viagem.deslocamentos.select_related(
                'origem_cidade', 'destino_cidade', 'origem_aeroporto', 'destino_aeroporto', 'veiculo'
            ).all()
        )
    if hospedagens is None:
        hospedagens = list(viagem.hospedagens.select_related('cidade').all())
    if passeios is None:
        passeios = list(viagem.passeios.select_related('cidade').all())

    deslocamentos_ativos = sorted(
        (d for d in deslocamentos if d.selecionado),
        key=lambda x: x.data_hora_saida,
    )
    # Só contabiliza hospedagens selecionadas E com data de entrada definida
    hospedagens_ativas = [
        h for h in hospedagens if h.selecionado and h.data_checkin is not None
    ]
    passeios_ativos = sorted(
        (p for p in passeios if p.selecionado),
        key=lambda x: x.data_hora_inicio,
    )

    # 1. Custos Consolidados
    custo_deslocamentos = sum((d.custo_total for d in deslocamentos_ativos), Decimal('0.00'))
    custo_hospedagens = sum((h.custo_total for h in hospedagens_ativas), Decimal('0.00'))
    custo_passeios = sum((p.custo_total for p in passeios_ativos), Decimal('0.00'))
    custo_total_geral = custo_deslocamentos + custo_hospedagens + custo_passeios
    custo_por_pessoa = (
        round(custo_total_geral / viagem.qtd_viajantes, 2)
        if viagem.qtd_viajantes > 0
        else custo_total_geral
    )

    # 2. Estadias por Destino (Tempo líquido: chegada -> saída)
    estadias_destinos = []
    tempo_total_transito_h = sum((d.duracao_horas for d in deslocamentos_ativos), 0.0)
    tempo_total_util_h = 0.0

    for idx in range(len(deslocamentos_ativos) - 1):
        trecho_chegada = deslocamentos_ativos[idx]
        trecho_saida = deslocamentos_ativos[idx + 1]

        cidade_atual = trecho_chegada.destino_cidade
        dt_chegada = localtime(trecho_chegada.data_hora_chegada)
        dt_saida = localtime(trecho_saida.data_hora_saida)
        if dt_saida < dt_chegada or trecho_saida.origem_cidade_id != cidade_atual.id:
            continue

        horas_no_local = max(0.0, round((dt_saida - dt_chegada).total_seconds() / 3600, 2))
        tempo_total_util_h += horas_no_local

        data_inicio_estadia = dt_chegada.date()
        data_fim_estadia = dt_saida.date()
        noites_reais = max(0, (data_fim_estadia - data_inicio_estadia).days)

        # Filtra hotéis da cidade que realmente sobrepõem o período desta parada específica
        hoteis_cidade = [
            h for h in hospedagens_ativas
            if h.cidade_id == cidade_atual.id
            and _hospedagem_sobrepoe_estadia(h, data_inicio_estadia, data_fim_estadia)
        ]
        diarias_selecionadas = sum(h.quantidade_diarias for h in hoteis_cidade)
        noites_cobertas = cobertura_hospedagens(hoteis_cidade, data_inicio_estadia, data_fim_estadia)

        alertas = []
        if noites_cobertas < noites_reais:
            alertas.append(f"Faltam hospedagens para {noites_reais - noites_cobertas} noite(s) da estadia.")
        if diarias_selecionadas > noites_cobertas:
            alertas.append(f"Há {diarias_selecionadas - noites_cobertas} diária(s) sobrepostas ou fora da estadia.")

        if hoteis_cidade:
            hoteis_ordenados = sorted(
                hoteis_cidade,
                key=lambda h: h.data_checkin if h.data_checkin else data_inicio_estadia,
            )
            primeiro_hotel = hoteis_ordenados[0]
            if dt_chegada.time() < primeiro_hotel.horario_checkin:
                alertas.append(
                    f"Chegada às {dt_chegada.strftime('%H:%M')} (antes do check-in às {primeiro_hotel.horario_checkin.strftime('%H:%M')})."
                )
            ultimo_hotel = hoteis_ordenados[-1]
            if dt_saida.time() > ultimo_hotel.horario_checkout:
                alertas.append(
                    f"Saída às {dt_saida.strftime('%H:%M')} (após o check-out às {ultimo_hotel.horario_checkout.strftime('%H:%M')})."
                )

            if ultimo_hotel.data_checkout_calculada and ultimo_hotel.data_checkout_calculada < data_fim_estadia:
                alertas.append(
                    f"Hospedagem encerra em {ultimo_hotel.data_checkout_calculada.strftime('%d/%m')}, antes da saída em {dt_saida.strftime('%d/%m')}."
                )

        estadias_destinos.append({
            'cidade_id': cidade_atual.id,
            'cidade_nome': f"{cidade_atual.nome} - {cidade_atual.estado}",
            'chegada': dt_chegada.strftime('%d/%m/%Y %H:%M'),
            'saida': dt_saida.strftime('%d/%m/%Y %H:%M'),
            'horas_uteis': horas_no_local,
            'dias_equivalentes': round(horas_no_local / 24, 1),
            'noites_reais': noites_reais,
            'diarias_selecionadas': diarias_selecionadas,
            'noites_cobertas': noites_cobertas,
            'alertas': alertas,
        })

    # 3. Ranking / Score das Hospedagens por Cidade
    precos_por_cidade = defaultdict(list)
    for h in hospedagens:
        precos_por_cidade[h.cidade_id].append(h.valor_diaria)

    scores_hospedagens = {}
    for h in hospedagens:
        lista_precos = precos_por_cidade[h.cidade_id]
        menor = min(lista_precos)
        maior = max(lista_precos)
        scores_hospedagens[h.id] = h.calcular_score_relativo(menor, maior)

    # 4. Cronograma de 24 Divisões por Dia (00h a 23h)
    cronograma_dias = (
        _gerar_grade_24h(deslocamentos_ativos, passeios_ativos, hospedagens_ativas)
        if incluir_cronograma else []
    )

    # 5. Métricas Consolidadas de Quilometragem (Trecho, Dia, Período, Total)
    distancias = _calcular_metricas_distancia(deslocamentos_ativos, passeios_ativos)

    return {
        'resumo': {
            'custo_deslocamentos': float(custo_deslocamentos),
            'custo_hospedagens': float(custo_hospedagens),
            'custo_passeios': float(custo_passeios),
            'custo_total_geral': float(custo_total_geral),
            'custo_por_pessoa': float(custo_por_pessoa),
            'qtd_viajantes': viagem.qtd_viajantes,
            'tempo_total_transito_h': round(tempo_total_transito_h, 1),
            'tempo_total_util_h': round(tempo_total_util_h, 1),
            'km_total_geral': distancias['km_total_geral'],
            'km_carro': distancias['km_carro'],
        },
        'estadias_destinos': estadias_destinos,
        'scores_hospedagens': scores_hospedagens,
        'cronograma_dias': cronograma_dias,
        'distancias': distancias,
        'avisos_planejamento': avisos_planejamento(viagem, deslocamentos_ativos, hospedagens_ativas),
    }


def _gerar_grade_24h(deslocamentos_ativos, passeios_ativos, hospedagens_ativas) -> list:
    eventos_dt = []
    tz_padrao = None

    # Pré-converte todos os datetimes para o fuso local uma única vez fora do loop 24h
    intervalos_deslocamentos = []
    for d in deslocamentos_ativos:
        d_ini = localtime(d.data_hora_saida)
        d_fim = localtime(d.data_hora_chegada)
        intervalos_deslocamentos.append((
            d_ini,
            d_fim,
            f"{d.get_meio_transporte_display()}: {d.origem_cidade.nome} → {d.destino_cidade.nome}",
            d.companhia_ou_descricao,
        ))
        eventos_dt.extend([d_ini, d_fim])
        if not tz_padrao:
            tz_padrao = d_ini.tzinfo

    intervalos_passeios = []
    for p in passeios_ativos:
        p_ini = localtime(p.data_hora_inicio)
        p_fim = localtime(p.data_hora_fim)
        intervalos_passeios.append((p_ini, p_fim, p.nome, p.cidade.nome))
        eventos_dt.extend([p_ini, p_fim])
        if not tz_padrao:
            tz_padrao = p_ini.tzinfo

    intervalos_hoteis = []
    for h in hospedagens_ativas:
        if h.data_checkin and h.data_checkout_calculada:
            titulo_hotel = f"Hotel: {h.nome}"
            cidade_hotel = h.cidade.nome
            for dia_idx in range(1, h.quantidade_diarias + 1):
                dia_pernoite = h.data_checkin + timedelta(days=dia_idx)
                h_ini = datetime.combine(dia_pernoite, datetime.min.time()).replace(hour=0, minute=0)
                h_fim = datetime.combine(dia_pernoite, datetime.min.time()).replace(hour=7, minute=0)
                if tz_padrao:
                    h_ini = h_ini.replace(tzinfo=tz_padrao)
                    h_fim = h_fim.replace(tzinfo=tz_padrao)
                intervalos_hoteis.append((h_ini, h_fim, titulo_hotel, cidade_hotel))
                eventos_dt.extend([h_ini, h_fim])

    if not eventos_dt:
        return []

    data_inicio = min(eventos_dt).date()
    data_fim = max(eventos_dt).date()
    total_dias = min((data_fim - data_inicio).days + 1, 45)

    tz_uso = tz_padrao or eventos_dt[0].tzinfo
    primeiro_embarque = intervalos_deslocamentos[0][0] if intervalos_deslocamentos else None
    ultimo_desembarque = intervalos_deslocamentos[-1][1] if intervalos_deslocamentos else None

    dias_semana_pt = ('Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom')
    grade = []

    for offset in range(total_dias):
        dia_atual = data_inicio + timedelta(days=offset)
        horas_slot = []

        for hora in range(24):
            slot_inicio = datetime.combine(dia_atual, datetime.min.time()).replace(
                hour=hora, tzinfo=tz_uso
            )
            slot_fim = slot_inicio + timedelta(hours=1)

            status = 'LIVRE'
            titulo = ''
            detalhe = ''

            # Prioridade 1: Deslocamento (Trânsito)
            for d_ini, d_fim, d_titulo, d_detalhe in intervalos_deslocamentos:
                if d_ini < slot_fim and d_fim > slot_inicio:
                    status = 'TRANSITO'
                    titulo = d_titulo
                    detalhe = d_detalhe
                    break

            # Prioridade 2: Passeio agendado
            if status == 'LIVRE':
                for p_ini, p_fim, p_titulo, p_detalhe in intervalos_passeios:
                    if p_ini < slot_fim and p_fim > slot_inicio:
                        status = 'PASSEIO'
                        titulo = p_titulo
                        detalhe = p_detalhe
                        break

            # Prioridade 3: Ocupação visual de pernoite no hotel (00:00 às 07:00)
            if status == 'LIVRE':
                for h_ini, h_fim, h_titulo, h_detalhe in intervalos_hoteis:
                    if h_ini <= slot_inicio < h_fim:
                        status = 'HOSPEDAGEM'
                        titulo = h_titulo
                        detalhe = h_detalhe
                        break

            # Prioridade 4: Livre no destino (entre primeiro embarque e último desembarque)
            if status == 'LIVRE' and primeiro_embarque is not None and ultimo_desembarque is not None:
                if primeiro_embarque <= slot_inicio < ultimo_desembarque:
                    status = 'DISPONIVEL_DESTINO'
                    titulo = 'Livre no destino'
                else:
                    status = 'FORA_VIAGEM'

            horas_slot.append({
                'hora': f"{hora:02d}:00",
                'status': status,
                'titulo': titulo,
                'detalhe': detalhe,
            })

        grade.append({
            'data': dia_atual.strftime('%d/%m/%Y'),
            'dia_semana': dias_semana_pt[dia_atual.weekday()],
            'horas': horas_slot,
        })

    return grade


def _calcular_metricas_distancia(deslocamentos_ativos, passeios_ativos) -> dict:
    km_total_geral = 0.0
    km_carro = 0.0
    km_outros_meios = 0.0

    por_trecho = []
    por_dia = defaultdict(float)

    for idx, d in enumerate(deslocamentos_ativos, start=1):
        km = float(d.distancia_km or 0)
        km_total_geral += km

        eh_carro = d.meio_transporte in [d.MeioTransporte.CARRO_PROPRIO, d.MeioTransporte.CARRO_ALUGADO]
        if eh_carro:
            km_carro += km
        else:
            km_outros_meios += km

        dt_ini = localtime(d.data_hora_saida)
        dt_fim = localtime(d.data_hora_chegada)
        duracao_total_seg = max(1.0, (dt_fim - dt_ini).total_seconds())

        dia_cursor = dt_ini.date()
        while dia_cursor <= dt_fim.date():
            inicio_dia = datetime.combine(dia_cursor, datetime.min.time()).replace(tzinfo=dt_ini.tzinfo)
            fim_dia = inicio_dia + timedelta(days=1)

            intersecao_ini = max(dt_ini, inicio_dia)
            intersecao_fim = min(dt_fim, fim_dia)
            segundos_no_dia = max(0.0, (intersecao_fim - intersecao_ini).total_seconds())

            if segundos_no_dia > 0 and km > 0:
                km_no_dia = km * (segundos_no_dia / duracao_total_seg)
                por_dia[dia_cursor.strftime('%d/%m/%Y')] += km_no_dia

            dia_cursor += timedelta(days=1)

        por_trecho.append({
            'ordem': idx,
            'trajeto': f"{d.origem_cidade.nome} → {d.destino_cidade.nome}",
            'meio': d.get_meio_transporte_display(),
            'data': dt_ini.strftime('%d/%m/%Y'),
            'km': round(km, 1),
            'velocidade_media_kmh': round(km / d.duracao_horas, 1) if d.duracao_horas > 0 else 0.0,
        })

    km_ida = por_trecho[0]['km'] if len(por_trecho) >= 1 else 0.0
    km_volta = por_trecho[-1]['km'] if len(por_trecho) >= 2 else 0.0
    km_intermediarios = sum(t['km'] for t in por_trecho[1:-1]) if len(por_trecho) > 2 else 0.0

    lista_por_dia = [
        {'data': data_str, 'km': round(valor_km, 1)}
        for data_str, valor_km in sorted(
            por_dia.items(),
            key=lambda item: datetime.strptime(item[0], '%d/%m/%Y'),
        )
    ]

    return {
        'km_total_geral': round(km_total_geral, 1),
        'km_carro': round(km_carro, 1),
        'km_outros_meios': round(km_outros_meios, 1),
        'media_km_por_dia_rodado': round(km_total_geral / len(lista_por_dia), 1) if lista_por_dia else 0.0,
        'por_periodo': {
            'ida': round(km_ida, 1),
            'deslocamentos_internos': round(km_intermediarios, 1),
            'volta': round(km_volta, 1),
        },
        'por_trecho': por_trecho,
        'por_dia': lista_por_dia,
    }
