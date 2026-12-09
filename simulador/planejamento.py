from datetime import datetime, time

from django.db import transaction
from django.utils.timezone import localtime, make_aware

from viagens.models import Deslocamento, Hospedagem, Viagem


class ConflitoAgenda(ValueError):
    def __init__(self, conflitos):
        self.conflitos = conflitos
        super().__init__('Já há itens ativos no mesmo período.')


def periodo_item(item):
    if isinstance(item, Deslocamento):
        return item.data_hora_saida, item.data_hora_chegada
    if item.data_checkin is None:
        return None, None
    checkin, checkout = (
        time.fromisoformat(horario) if isinstance(horario, str) else horario
        for horario in (item.horario_checkin, item.horario_checkout)
    )
    return (
        make_aware(datetime.combine(item.data_checkin, checkin)),
        make_aware(datetime.combine(item.data_checkout_calculada, checkout)),
    )


def titulo_item(item):
    if isinstance(item, Deslocamento):
        trecho = f'{item.origem_cidade.nome} → {item.destino_cidade.nome}'
        return f'{trecho} · {item.companhia_ou_descricao or item.get_meio_transporte_display()}'
    return item.nome


def sobrepoe(item, outro):
    inicio, fim = periodo_item(item)
    outro_inicio, outro_fim = periodo_item(outro)
    if inicio is None or fim is None or outro_inicio is None or outro_fim is None:
        return False
    return inicio < fim and outro_inicio < outro_fim and max(inicio, outro_inicio) < min(fim, outro_fim)


def _formatar_momento(valor):
    if isinstance(valor, datetime):
        return localtime(valor).strftime('%d/%m/%Y %H:%M')
    return valor.strftime('%d/%m/%Y')


def conflito_item(item):
    inicio, fim = periodo_item(item)
    return {
        'id': item.pk,
        'titulo': titulo_item(item),
        'inicio': _formatar_momento(inicio),
        'fim': _formatar_momento(fim),
    }


def substituir_sobreposicoes(item, ids_confirmados=()):
    if not item.selecionado:
        return
    modelo = type(item)
    ativos = modelo.objects.filter(viagem_id=item.viagem_id, selecionado=True).exclude(pk=item.pk)
    destinos = ('origem_cidade', 'destino_cidade') if isinstance(item, Deslocamento) else ('cidade',)
    conflitos = [outro for outro in ativos.select_related(*destinos) if sobrepoe(item, outro)]
    ids_atuais = {outro.pk for outro in conflitos}
    if ids_atuais and not ids_atuais.issubset(ids_confirmados):
        raise ConflitoAgenda([conflito_item(outro) for outro in conflitos])
    if ids_atuais:
        ativos.filter(pk__in=ids_atuais).update(selecionado=False)


@transaction.atomic
def salvar_item_agendado(item, ids_confirmados=(), **save_kwargs):
    Viagem.objects.select_for_update().only('pk').get(pk=item.viagem_id)
    substituir_sobreposicoes(item, ids_confirmados)
    item.save(**save_kwargs)


def local_previsto(viagem, momento=None, *, excluir_tipo='', excluir_id=None, deslocamentos=None, hospedagens=None):
    if momento is None:
        return viagem.cidade_origem, 'cidade de origem do planejamento'

    if deslocamentos is None:
        deslocamentos = viagem.deslocamentos.filter(selecionado=True).select_related('destino_cidade', 'origem_cidade')
    if hospedagens is None:
        hospedagens = viagem.hospedagens.filter(selecionado=True).select_related('cidade')

    cidade, motivo = viagem.cidade_origem, 'cidade de origem do planejamento'
    referencia = None
    for trecho in deslocamentos:
        if excluir_tipo == 'deslocamento' and trecho.pk == excluir_id:
            continue
        if trecho.data_hora_saida <= momento < trecho.data_hora_chegada:
            return None, f'Deslocamento previsto em andamento: {titulo_item(trecho)}'
        if trecho.data_hora_chegada <= momento and (referencia is None or trecho.data_hora_chegada > referencia):
            cidade, motivo = trecho.destino_cidade, 'última chegada registrada'
            referencia = trecho.data_hora_chegada

    for hotel in hospedagens:
        if not hotel.data_checkin or (excluir_tipo == 'hospedagem' and hotel.pk == excluir_id):
            continue
        inicio, fim = periodo_item(hotel)
        if inicio <= momento and (referencia is None or inicio > referencia):
            cidade = hotel.cidade
            motivo = 'hospedagem ativa no período' if momento < fim else 'última hospedagem registrada'
            referencia = inicio
    return cidade, motivo


def aviso_localizacao(cidade, motivo, cidade_informada_id):
    if cidade and cidade_informada_id and cidade.pk != cidade_informada_id:
        return f'Localização prevista: {cidade} ({motivo}). Confira as datas e a cidade escolhida.'
    if not cidade and motivo.startswith('Deslocamento previsto'):
        return f'{motivo}. Confira as datas e a cidade escolhida.'
    return ''


def avisos_planejamento(viagem, deslocamentos, hospedagens):
    avisos = []
    for tipo, itens in (('deslocamento', deslocamentos), ('hospedagem', hospedagens)):
        for indice, item in enumerate(itens):
            for outro in itens[indice + 1:]:
                if sobrepoe(item, outro):
                    avisos.append(f'Períodos sobrepostos: {titulo_item(item)} e {titulo_item(outro)}.')
            if tipo == 'deslocamento':
                momento, cidade_id = item.data_hora_saida, item.origem_cidade_id
            else:
                momento, _ = periodo_item(item)
                cidade_id = item.cidade_id
            cidade, motivo = local_previsto(
                viagem, momento, excluir_tipo=tipo, excluir_id=item.pk,
                deslocamentos=deslocamentos, hospedagens=hospedagens,
            )
            aviso = aviso_localizacao(cidade, motivo, cidade_id)
            if aviso:
                avisos.append(f'{titulo_item(item)} — {aviso}')
    return avisos


def cobertura_hospedagens(hoteis, inicio, fim):
    intervalos = sorted(
        (max(inicio, hotel.data_checkin), min(fim, hotel.data_checkout_calculada))
        for hotel in hoteis
    )
    noites_cobertas = 0
    ultimo_fim = inicio
    for comeco, termino in intervalos:
        comeco = max(comeco, ultimo_fim)
        if termino > comeco:
            noites_cobertas += (termino - comeco).days
            ultimo_fim = termino
    return noites_cobertas
