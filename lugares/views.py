from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from .forms import AeroportoForm, CidadeForm
from .models import Cidade
from .services import RotaComPontoIndisponivel, obter_ou_calcular_rota


@login_required
def api_calcular_distancia(request):
    origem_id = request.GET.get('origem_id')
    destino_id = request.GET.get('destino_id')
    forcar = request.GET.get('forcar') == '1'
    origem_ponto = request.GET.get('origem_place_id', '').strip()
    destino_ponto = request.GET.get('destino_place_id', '').strip()

    if len(origem_ponto) > 512 or len(destino_ponto) > 512:
        return JsonResponse({'ok': False, 'erro': 'Identificador de ponto inválido.'}, status=400)
    if not origem_id or not destino_id:
        return JsonResponse({'ok': False, 'erro': 'Origem e destino são obrigatórios.'}, status=400)

    try:
        origem_pk = int(origem_id)
        destino_pk = int(destino_id)
    except (TypeError, ValueError):
        return JsonResponse({'ok': False, 'erro': 'IDs de origem e destino devem ser numéricos.'}, status=400)

    origem = get_object_or_404(Cidade, id=origem_pk)
    destino = get_object_or_404(Cidade, id=destino_pk)

    try:
        resultado = obter_ou_calcular_rota(
            origem, destino, forcar_recalculo=forcar,
            origem_place_id=origem_ponto, destino_place_id=destino_ponto,
        )
    except RotaComPontoIndisponivel as exc:
        return JsonResponse({'ok': False, 'erro': str(exc)}, status=502)
    return JsonResponse({
        'ok': True,
        'distancia_km': float(resultado['distancia_km']),
        'duracao_horas': float(resultado['duracao_horas']),
        'valor_pedagios': float(resultado['valor_pedagios']),
        'fonte': resultado['fonte'],
        'do_cache': resultado['do_cache'],
        'pedagios_disponiveis': resultado['pedagios_disponiveis'],
        'aviso': resultado['aviso'],
        'origem': str(origem),
        'destino': str(destino),
    })


@login_required
def gerenciar_lugares(request):
    cidades = Cidade.objects.prefetch_related('aeroportos').all()
    form_cidade = CidadeForm()
    form_aeroporto = AeroportoForm()

    if request.method == 'POST':
        tipo_form = request.POST.get('tipo_form')
        if tipo_form == 'cidade':
            form_cidade = CidadeForm(request.POST)
            if form_cidade.is_valid():
                c = form_cidade.save()
                messages.success(request, f"Cidade '{c}' adicionada!")
                return redirect('lugares:gerenciar')
            messages.error(request, "Não foi possível adicionar a cidade. Verifique os campos destacados.")
        elif tipo_form == 'aeroporto':
            form_aeroporto = AeroportoForm(request.POST)
            if form_aeroporto.is_valid():
                a = form_aeroporto.save()
                messages.success(request, f"Aeroporto '{a.codigo_iata}' adicionado!")
                return redirect('lugares:gerenciar')
            messages.error(request, "Não foi possível adicionar o aeroporto. Verifique os campos destacados.")

    return render(request, 'lugares/gerenciar.html', {
        'cidades': cidades,
        'form_cidade': form_cidade,
        'form_aeroporto': form_aeroporto,
    })
