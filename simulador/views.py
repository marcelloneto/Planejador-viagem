import json
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_POST

from viagens.forms import DeslocamentoForm, HospedagemForm, LinkSalvoForm, PasseioForm
from viagens.models import Deslocamento, Hospedagem, Passeio, Viagem
from .planejamento import ConflitoAgenda, salvar_item_agendado
from .services import calcular_simulacao_viagem


def _salvar_agenda(item, dados, campos):
    ids = dados.get('substituir_conflitos', [])
    if not isinstance(ids, list) or any(type(pk) is not int or pk < 1 for pk in ids):
        return JsonResponse({'ok': False, 'erro': 'Informe os IDs dos itens que deseja substituir.'}, status=400)
    try:
        salvar_item_agendado(item, ids, update_fields=campos)
    except ConflitoAgenda as exc:
        return JsonResponse({'ok': False, 'erro': str(exc), 'conflitos': exc.conflitos}, status=409)
    return None


@login_required
def painel_simulador(request, viagem_id):
    viagem = get_object_or_404(Viagem, id=viagem_id)
    if not viagem.usuario_tem_acesso(request.user):
        return HttpResponseForbidden("Você não tem permissão para acessar esta viagem.")

    deslocamentos = list(
        viagem.deslocamentos.select_related(
            'origem_cidade', 'destino_cidade', 'origem_aeroporto', 'destino_aeroporto', 'veiculo'
        ).all()
    )
    hospedagens = list(viagem.hospedagens.select_related('cidade').all())
    passeios = list(viagem.passeios.select_related('cidade').all())
    links_salvos = list(viagem.links_salvos.select_related('cidade').all())

    simulacao = calcular_simulacao_viagem(
        viagem,
        deslocamentos=deslocamentos,
        hospedagens=hospedagens,
        passeios=passeios,
    )

    for h in hospedagens:
        h.score_atual = simulacao['scores_hospedagens'].get(h.id, 0)

    context = {
        'viagem': viagem,
        'deslocamentos': deslocamentos,
        'hospedagens': hospedagens,
        'passeios': passeios,
        'links_salvos': links_salvos,
        'simulacao': simulacao,
        'form_deslocamento': DeslocamentoForm(
            user=request.user, initial={'origem_cidade': viagem.cidade_origem_id}, auto_id='id_deslocamento_%s',
        ),
        'form_hospedagem': HospedagemForm(auto_id='id_hospedagem_%s'),
        'form_passeio': PasseioForm(auto_id='id_passeio_%s'),
        'form_link': LinkSalvoForm(auto_id='id_link_%s'),
    }
    return render(request, 'viagens/painel_simulador.html', context)


@login_required
@require_POST
@transaction.atomic
def api_toggle_item(request, viagem_id):
    viagem = get_object_or_404(Viagem.objects.select_for_update(), id=viagem_id)
    if not viagem.usuario_tem_acesso(request.user):
        return JsonResponse({'ok': False, 'erro': 'Sem permissão.'}, status=403)

    try:
        data = json.loads(request.body)
        if not isinstance(data, dict):
            raise ValueError("Payload deve ser um objeto JSON.")
    except (json.JSONDecodeError, ValueError, TypeError):
        return JsonResponse({'ok': False, 'erro': 'JSON inválido.'}, status=400)

    tipo = data.get('tipo')
    item_id = data.get('id')
    if 'selecionado' not in data:
        return JsonResponse({'ok': False, 'erro': 'Campo selecionado é obrigatório.'}, status=400)
    selecionado = bool(data.get('selecionado'))

    if tipo == 'deslocamento':
        obj = get_object_or_404(Deslocamento, id=item_id, viagem=viagem)
    elif tipo == 'hospedagem':
        obj = get_object_or_404(Hospedagem, id=item_id, viagem=viagem)
        if selecionado and not obj.data_checkin:
            return JsonResponse({
                'ok': False,
                'erro': 'Defina a data de entrada (check-in) no lápis de edição antes de ativar esta hospedagem no orçamento.',
            }, status=400)
    elif tipo == 'passeio':
        obj = get_object_or_404(Passeio, id=item_id, viagem=viagem)
    else:
        return JsonResponse({'ok': False, 'erro': 'Tipo inválido.'}, status=400)

    obj.selecionado = selecionado
    if tipo in ('deslocamento', 'hospedagem'):
        conflito = _salvar_agenda(obj, data, ['selecionado'])
        if conflito is not None:
            return conflito
    else:
        obj.save(update_fields=['selecionado'])

    simulacao = calcular_simulacao_viagem(viagem)
    return JsonResponse({'ok': True, 'simulacao': simulacao})


@login_required
@require_POST
@transaction.atomic
def api_atualizar_diarias_hotel(request, viagem_id, hotel_id):
    viagem = get_object_or_404(Viagem.objects.select_for_update(), id=viagem_id)
    if not viagem.usuario_tem_acesso(request.user):
        return JsonResponse({'ok': False, 'erro': 'Sem permissão.'}, status=403)

    hotel = get_object_or_404(Hospedagem, id=hotel_id, viagem=viagem)
    try:
        data = json.loads(request.body)
        if not isinstance(data, dict):
            raise ValueError
        qtd_diarias = max(1, int(data.get('quantidade_diarias', 1)))
    except (json.JSONDecodeError, ValueError, TypeError, AttributeError):
        return JsonResponse({'ok': False, 'erro': 'Quantidade de diárias inválida.'}, status=400)

    hotel.quantidade_diarias = qtd_diarias
    conflito = _salvar_agenda(hotel, data, ['quantidade_diarias'])
    if conflito is not None:
        return conflito

    simulacao = calcular_simulacao_viagem(viagem)
    return JsonResponse({
        'ok': True,
        'custo_hotel': float(hotel.custo_total),
        'simulacao': simulacao,
    })
