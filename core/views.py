from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import Veiculo
from .forms import VeiculoForm


@login_required
def lista_veiculos(request):
    veiculos = Veiculo.objects.filter(proprietario=request.user)
    if request.method == 'POST':
        form = VeiculoForm(request.POST)
        if form.is_valid():
            veiculo = form.save(commit=False)
            veiculo.proprietario = request.user
            veiculo.save()
            messages.success(request, f"Veículo '{veiculo.apelido}' cadastrado com sucesso!")
            return redirect('core:veiculos')
        else:
            messages.error(request, "Verifique os dados informados.")
    else:
        form = VeiculoForm()

    return render(request, 'core/veiculos.html', {
        'veiculos': veiculos,
        'form': form,
    })


@login_required
def excluir_veiculo(request, veiculo_id):
    veiculo = get_object_or_404(Veiculo, id=veiculo_id, proprietario=request.user)
    if request.method == 'POST':
        nome = veiculo.apelido
        veiculo.delete()
        messages.success(request, f"Veículo '{nome}' removido.")
    return redirect('core:veiculos')

@login_required
def editar_veiculo(request, veiculo_id):
    veiculo = get_object_or_404(Veiculo, id=veiculo_id, proprietario=request.user)
    if request.method == 'POST':
        form = VeiculoForm(request.POST, instance=veiculo)
        if form.is_valid():
            form.save()
            messages.success(request, f"Veículo '{veiculo.apelido}' atualizado!")
        else:
            messages.error(request, f"Erro ao atualizar veículo: {form.errors.as_text()}")
    return redirect('core:veiculos')  # ajuste caso o name da sua view de lista seja outro (ex: 'core:lista_veiculos')