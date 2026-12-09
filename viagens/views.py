import json
import logging
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from lugares.models import Cidade, RotaRodoviaria
from lugares.services import RotaComPontoIndisponivel, obter_ou_calcular_rota
from simulador.planejamento import ConflitoAgenda, salvar_item_agendado
from .forms import (
    DeslocamentoForm,
    HospedagemForm,
    LinkSalvoForm,
    PasseioForm,
    ViagemConfigForm,
    ViagemCriarForm,
    formatar_erros_form,
)
from .models import Deslocamento, Hospedagem, LinkSalvo, Passeio, Viagem
from .services_ia import extrair_deslocamento_de_imagem, extrair_hospedagem_de_imagem
from .services_importacao import importar_dados_viagem, obter_ou_criar_cidade

logger = logging.getLogger(__name__)

MAX_IMAGEM_IA_BYTES = 10 * 1024 * 1024  # 10 MB
MIME_TYPES_IMAGEM_PERMITIDOS = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
    "image/gif",
}


def _salvar_agenda_classica(request, viagem, form, item):
    ids = request.POST.get('substituir_conflitos', '').split(',')
    try:
        salvar_item_agendado(item, [int(pk) for pk in ids if pk.isascii() and pk.isdecimal() and len(pk) <= 19])
    except ConflitoAgenda as exc:
        return render(request, 'viagens/conflito_agenda.html', {
            'viagem': viagem, 'form': form, 'conflitos': exc.conflitos,
            'ids': ','.join(str(item['id']) for item in exc.conflitos),
        }, status=409)
    return None


def _validar_upload_imagem_ia(request):
    if request.method != "POST" or "imagem" not in request.FILES:
        return None, JsonResponse({"ok": False, "erro": "Envie uma imagem."}, status=400)

    arquivo = request.FILES["imagem"]
    if arquivo.size > MAX_IMAGEM_IA_BYTES:
        return None, JsonResponse(
            {"ok": False, "erro": "A imagem excede o tamanho máximo permitido (10 MB)."},
            status=400,
        )

    mime_type = (arquivo.content_type or "").lower().strip()
    if mime_type not in MIME_TYPES_IMAGEM_PERMITIDOS:
        return None, JsonResponse(
            {"ok": False, "erro": "Formato de imagem não suportado. Envie PNG, JPG, WEBP ou GIF."},
            status=400,
        )

    return arquivo, None


def _parse_campos_existentes(request) -> dict | None:
    raw_campos = request.POST.get("campos_existentes")
    if not raw_campos:
        return None
    try:
        parsed = json.loads(raw_campos)
        return parsed if isinstance(parsed, dict) else None
    except (json.JSONDecodeError, TypeError):
        return None


@login_required
def lista_viagens(request):
    viagens = Viagem.acessiveis_por(request.user).order_by('-criado_em')

    if request.method == 'POST':
        form = ViagemCriarForm(request.POST)
        if form.is_valid():
            nova = form.save(commit=False)
            nova.criador = request.user
            nova.save()
            messages.success(request, f"Viagem '{nova.titulo}' criada!")
            return redirect('simulador:painel', viagem_id=nova.id)
        messages.error(request, f"Não foi possível criar a viagem: {formatar_erros_form(form)}")
    else:
        form = ViagemCriarForm()

    return render(request, 'viagens/lista_viagens.html', {'viagens': viagens, 'form': form})


@login_required
def criar_cidade_rapida(request, viagem_id):
    viagem = get_object_or_404(Viagem, id=viagem_id)
    if not viagem.usuario_tem_acesso(request.user):
        return redirect('viagens:lista')

    if request.method == 'POST':
        nome = request.POST.get('nome', '').strip()
        estado = request.POST.get('estado', '').strip().upper()
        pais = request.POST.get('pais', 'Brasil').strip()
        if nome:
            obter_ou_criar_cidade(nome, estado, pais)
            messages.success(request, f"Cidade '{nome} - {estado}' cadastrada!")
        else:
            messages.error(request, "Informe o nome da cidade.")
    return redirect('simulador:painel', viagem_id=viagem.id)


@login_required
def importar_json_viagem(request, viagem_id):
    viagem = get_object_or_404(Viagem, id=viagem_id)
    if not viagem.usuario_tem_acesso(request.user):
        return redirect('viagens:lista')

    if request.method == 'POST':
        raw_json = request.POST.get('json_payload', '').strip()
        try:
            payload = json.loads(raw_json)
            contadores = importar_dados_viagem(viagem, request.user, payload, calcular_rotas=True)
            messages.success(
                request,
                f"Importação concluída: {contadores['deslocamento']} deslocamento(s), "
                f"{contadores['hospedagem']} hospedagem(ns), {contadores['passeio']} passeio(s), "
                f"{contadores['link']} link(s)."
            )
        except json.JSONDecodeError:
            messages.error(request, "JSON inválido. Verifique a sintaxe antes de importar.")
        except ValueError as e:
            messages.error(request, f"Erro nos dados do JSON: {e}")
        except Exception:
            logger.exception("Erro inesperado ao importar JSON para viagem %s", viagem.id)
            messages.error(request, "Erro inesperado ao processar o JSON. Verifique o formato enviado.")

    return redirect('simulador:painel', viagem_id=viagem.id)


@login_required
@transaction.atomic
def adicionar_deslocamento(request, viagem_id):
    viagem = get_object_or_404(Viagem.objects.select_for_update(), id=viagem_id)
    if not viagem.usuario_tem_acesso(request.user):
        return redirect('viagens:lista')

    if request.method == 'POST':
        form = DeslocamentoForm(request.POST, user=request.user)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.viagem = viagem

            if obj.meio_transporte in [Deslocamento.MeioTransporte.CARRO_PROPRIO, Deslocamento.MeioTransporte.CARRO_ALUGADO]:
                if not obj.distancia_km or obj.distancia_km <= 0:
                    rota = obter_ou_calcular_rota(obj.origem_cidade, obj.destino_cidade)
                    obj.distancia_km = rota['distancia_km']
                    if not obj.valor_pedagios or obj.valor_pedagios <= 0:
                        obj.valor_pedagios = rota['valor_pedagios']

            conflito = _salvar_agenda_classica(request, viagem, form, obj)
            if conflito is not None:
                return conflito
            messages.success(request, "Deslocamento adicionado!")
        else:
            messages.error(request, f"Erro ao salvar deslocamento: {formatar_erros_form(form)}")
    return redirect('simulador:painel', viagem_id=viagem.id)


@login_required
@transaction.atomic
def editar_deslocamento(request, viagem_id, deslocamento_id):
    viagem = get_object_or_404(Viagem.objects.select_for_update(), id=viagem_id)
    if not viagem.usuario_tem_acesso(request.user):
        return redirect('viagens:lista')

    deslocamento = get_object_or_404(Deslocamento, id=deslocamento_id, viagem=viagem)
    if request.method == 'POST':
        form = DeslocamentoForm(request.POST, instance=deslocamento, user=request.user)
        if form.is_valid():
            obj = form.save(commit=False)

            removeu_ponto = False
            for lado in ('origem', 'destino'):
                if f'{lado}_cidade' in form.changed_data and getattr(obj, f'{lado}_place_id'):
                    setattr(obj, f'{lado}_place_id', '')
                    removeu_ponto = True
            if removeu_ponto and 'distancia_km' not in form.changed_data:
                obj.distancia_km = Decimal('0.0')
                if 'valor_pedagios' not in form.changed_data:
                    obj.valor_pedagios = Decimal('0.00')
            if obj.meio_transporte in [Deslocamento.MeioTransporte.CARRO_PROPRIO, Deslocamento.MeioTransporte.CARRO_ALUGADO]:
                if not obj.distancia_km or obj.distancia_km <= 0:
                    try:
                        rota = obter_ou_calcular_rota(
                            obj.origem_cidade, obj.destino_cidade,
                            origem_place_id=obj.origem_place_id, destino_place_id=obj.destino_place_id,
                        )
                    except RotaComPontoIndisponivel as exc:
                        messages.error(request, str(exc))
                        return redirect('viagens:editar_deslocamento', viagem_id=viagem.id, deslocamento_id=obj.id)
                    obj.distancia_km = rota['distancia_km']
                    if not obj.valor_pedagios or obj.valor_pedagios <= 0:
                        obj.valor_pedagios = rota['valor_pedagios']

            conflito = _salvar_agenda_classica(request, viagem, form, obj)
            if conflito is not None:
                return conflito
            if (
                obj.meio_transporte in [Deslocamento.MeioTransporte.CARRO_PROPRIO, Deslocamento.MeioTransporte.CARRO_ALUGADO]
                and form.cleaned_data['distancia_km'] > 0 and not removeu_ponto
                and not (obj.origem_place_id or obj.destino_place_id)
            ):
                RotaRodoviaria.objects.update_or_create(
                    origem=obj.origem_cidade,
                    destino=obj.destino_cidade,
                    defaults={
                        'distancia_km': obj.distancia_km,
                        'valor_pedagios': obj.valor_pedagios or Decimal('0.00'),
                        'fonte_calculo': 'Confirmado/Editado',
                    },
                )
            messages.success(request, "Deslocamento atualizado com sucesso!")
            return redirect('simulador:painel', viagem_id=viagem.id)
        messages.error(request, f"Erro ao atualizar: {formatar_erros_form(form)}")
    else:
        form = DeslocamentoForm(instance=deslocamento, user=request.user)

    return render(request, 'viagens/editar_item.html', {
        'viagem': viagem,
        'deslocamento': deslocamento,
        'form': form,
        'titulo_pagina': f"Editar Deslocamento: {deslocamento.origem_cidade.nome} → {deslocamento.destino_cidade.nome}",
        'tipo_item': 'deslocamento',
        'url_excluir': 'viagens:excluir_deslocamento',
        'item_id': deslocamento.id,
    })


@login_required
def excluir_deslocamento(request, viagem_id, deslocamento_id):
    viagem = get_object_or_404(Viagem, id=viagem_id)
    if viagem.usuario_tem_acesso(request.user) and request.method == 'POST':
        obj = get_object_or_404(Deslocamento, id=deslocamento_id, viagem=viagem)
        obj.delete()
        messages.success(request, "Deslocamento removido.")
    return redirect('simulador:painel', viagem_id=viagem.id)


@login_required
@transaction.atomic
def adicionar_hospedagem(request, viagem_id):
    viagem = get_object_or_404(Viagem.objects.select_for_update(), id=viagem_id)
    if not viagem.usuario_tem_acesso(request.user):
        return redirect('viagens:lista')

    if request.method == 'POST':
        form = HospedagemForm(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.viagem = viagem
            conflito = _salvar_agenda_classica(request, viagem, form, obj)
            if conflito is not None:
                return conflito
            messages.success(request, "Hospedagem adicionada!")
        else:
            messages.error(request, f"Erro ao salvar hospedagem: {formatar_erros_form(form)}")
    return redirect('simulador:painel', viagem_id=viagem.id)


@login_required
@transaction.atomic
def editar_hospedagem(request, viagem_id, hospedagem_id):
    viagem = get_object_or_404(Viagem.objects.select_for_update(), id=viagem_id)
    if not viagem.usuario_tem_acesso(request.user):
        return redirect('viagens:lista')

    hospedagem = get_object_or_404(Hospedagem, id=hospedagem_id, viagem=viagem)
    if request.method == 'POST':
        form = HospedagemForm(request.POST, instance=hospedagem)
        if form.is_valid():
            conflito = _salvar_agenda_classica(request, viagem, form, form.save(commit=False))
            if conflito is not None:
                return conflito
            messages.success(request, "Hospedagem atualizada!")
            return redirect('simulador:painel', viagem_id=viagem.id)
        messages.error(request, f"Erro ao atualizar: {formatar_erros_form(form)}")
    else:
        form = HospedagemForm(instance=hospedagem)

    return render(request, 'viagens/editar_item.html', {
        'viagem': viagem,
        'form': form,
        'titulo_pagina': f"Editar Hospedagem: {hospedagem.nome}",
        'tipo_item': 'hospedagem',
        'url_excluir': 'viagens:excluir_hospedagem',
        'item_id': hospedagem.id,
    })


@login_required
def excluir_hospedagem(request, viagem_id, hospedagem_id):
    viagem = get_object_or_404(Viagem, id=viagem_id)
    if viagem.usuario_tem_acesso(request.user) and request.method == 'POST':
        obj = get_object_or_404(Hospedagem, id=hospedagem_id, viagem=viagem)
        obj.delete()
        messages.success(request, "Hospedagem removida.")
    return redirect('simulador:painel', viagem_id=viagem.id)


@login_required
def adicionar_passeio(request, viagem_id):
    viagem = get_object_or_404(Viagem, id=viagem_id)
    if not viagem.usuario_tem_acesso(request.user):
        return redirect('viagens:lista')

    if request.method == 'POST':
        form = PasseioForm(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.viagem = viagem
            obj.save()
            messages.success(request, "Passeio adicionado!")
        else:
            messages.error(request, f"Erro ao salvar passeio: {formatar_erros_form(form)}")
    return redirect('simulador:painel', viagem_id=viagem.id)


@login_required
def editar_passeio(request, viagem_id, passeio_id):
    viagem = get_object_or_404(Viagem, id=viagem_id)
    if not viagem.usuario_tem_acesso(request.user):
        return redirect('viagens:lista')

    passeio = get_object_or_404(Passeio, id=passeio_id, viagem=viagem)
    if request.method == 'POST':
        form = PasseioForm(request.POST, instance=passeio)
        if form.is_valid():
            form.save()
            messages.success(request, "Passeio atualizado!")
            return redirect('simulador:painel', viagem_id=viagem.id)
        messages.error(request, f"Erro ao atualizar: {formatar_erros_form(form)}")
    else:
        form = PasseioForm(instance=passeio)

    return render(request, 'viagens/editar_item.html', {
        'viagem': viagem,
        'form': form,
        'titulo_pagina': f"Editar Passeio: {passeio.nome}",
        'tipo_item': 'passeio',
        'url_excluir': 'viagens:excluir_passeio',
        'item_id': passeio.id,
    })


@login_required
def excluir_passeio(request, viagem_id, passeio_id):
    viagem = get_object_or_404(Viagem, id=viagem_id)
    if viagem.usuario_tem_acesso(request.user) and request.method == 'POST':
        obj = get_object_or_404(Passeio, id=passeio_id, viagem=viagem)
        obj.delete()
        messages.success(request, "Passeio removido.")
    return redirect('simulador:painel', viagem_id=viagem.id)


@login_required
def adicionar_link(request, viagem_id):
    viagem = get_object_or_404(Viagem, id=viagem_id)
    if not viagem.usuario_tem_acesso(request.user):
        return redirect('viagens:lista')

    if request.method == 'POST':
        form = LinkSalvoForm(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.viagem = viagem
            obj.proprietario = request.user
            obj.save()
            messages.success(request, "Link salvo!")
        else:
            messages.error(request, f"Erro ao salvar link: {formatar_erros_form(form)}")
    return redirect('simulador:painel', viagem_id=viagem.id)


@login_required
def editar_link(request, viagem_id, link_id):
    viagem = get_object_or_404(Viagem, id=viagem_id)
    if not viagem.usuario_tem_acesso(request.user):
        return redirect('viagens:lista')

    link = get_object_or_404(LinkSalvo, id=link_id, viagem=viagem)
    if request.method == 'POST':
        form = LinkSalvoForm(request.POST, instance=link)
        if form.is_valid():
            form.save()
            messages.success(request, "Link atualizado!")
            return redirect('simulador:painel', viagem_id=viagem.id)
        messages.error(request, f"Erro ao atualizar: {formatar_erros_form(form)}")
    else:
        form = LinkSalvoForm(instance=link)

    return render(request, 'viagens/editar_item.html', {
        'viagem': viagem,
        'form': form,
        'titulo_pagina': f"Editar Link: {link.titulo}",
        'tipo_item': 'link',
        'url_excluir': 'viagens:excluir_link',
        'item_id': link.id,
    })


@login_required
def excluir_link(request, viagem_id, link_id):
    viagem = get_object_or_404(Viagem, id=viagem_id)
    if viagem.usuario_tem_acesso(request.user) and request.method == 'POST':
        obj = get_object_or_404(LinkSalvo, id=link_id, viagem=viagem)
        obj.delete()
        messages.success(request, "Link removido.")
    return redirect('simulador:painel', viagem_id=viagem.id)


@login_required
def atualizar_configuracoes_viagem(request, viagem_id):
    viagem = get_object_or_404(Viagem, id=viagem_id)
    if not viagem.usuario_tem_acesso(request.user):
        return redirect('viagens:lista')

    if request.method == 'POST':
        form = ViagemConfigForm(request.POST, instance=viagem)
        if form.is_valid():
            form.save()
            messages.success(request, "Configurações da viagem atualizadas!")
        else:
            messages.error(request, f"Erro ao atualizar configurações: {formatar_erros_form(form)}")
    return redirect('simulador:painel', viagem_id=viagem.id)


@login_required
def extrair_hospedagem_ia(request, viagem_id):
    viagem = get_object_or_404(Viagem, id=viagem_id)
    if not viagem.usuario_tem_acesso(request.user):
        return JsonResponse({"ok": False, "erro": "Acesso negado."}, status=403)

    arquivo, erro_resp = _validar_upload_imagem_ia(request)
    if erro_resp:
        return erro_resp

    campos_existentes = _parse_campos_existentes(request)

    try:
        dados = extrair_hospedagem_de_imagem(
            arquivo.read(),
            mime_type=arquivo.content_type or "image/png",
            campos_existentes=campos_existentes,
        )
        return JsonResponse({"ok": True, "dados": dados})
    except ValueError as e:
        logger.warning("Erro de configuração/entrada na extração de hospedagem IA: %s", e)
        return JsonResponse({"ok": False, "erro": str(e)}, status=400)
    except Exception:
        logger.exception("Falha ao extrair hospedagem via IA (viagem %s)", viagem.id)
        return JsonResponse(
            {"ok": False, "erro": "Não foi possível analisar a imagem no momento. Tente novamente."},
            status=500,
        )


@login_required
def extrair_deslocamento_ia(request, viagem_id):
    viagem = get_object_or_404(Viagem, id=viagem_id)
    if not viagem.usuario_tem_acesso(request.user):
        return JsonResponse({"ok": False, "erro": "Acesso negado."}, status=403)

    arquivo, erro_resp = _validar_upload_imagem_ia(request)
    if erro_resp:
        return erro_resp

    campos_existentes = _parse_campos_existentes(request)

    try:
        dados = extrair_deslocamento_de_imagem(
            arquivo.read(),
            mime_type=arquivo.content_type or "image/jpeg",
            campos_existentes=campos_existentes,
        )
        return JsonResponse({"ok": True, "dados": dados})
    except ValueError as e:
        logger.warning("Erro de configuração/entrada na extração de deslocamento IA: %s", e)
        return JsonResponse({"ok": False, "erro": str(e)}, status=400)
    except Exception:
        logger.exception("Falha ao extrair deslocamento via IA (viagem %s)", viagem.id)
        return JsonResponse(
            {"ok": False, "erro": "Não foi possível analisar a imagem no momento. Tente novamente."},
            status=500,
        )
