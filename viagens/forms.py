from decimal import Decimal, InvalidOperation
from django import forms

from core.models import Veiculo
from .models import Deslocamento, Hospedagem, LinkSalvo, Passeio, Viagem


class FlexibleDecimalField(forms.DecimalField):
    """Aceita separador decimal tanto com vírgula quanto com ponto."""

    def to_python(self, value):
        if isinstance(value, str):
            bruto = value.strip()
            if bruto and ',' in bruto and '.' not in bruto:
                value = bruto.replace(',', '.')
            elif bruto and ',' in bruto and '.' in bruto:
                # Ex.: "1.234,56" -> "1234.56"
                if bruto.rfind(',') > bruto.rfind('.'):
                    value = bruto.replace('.', '').replace(',', '.')
        return super().to_python(value)


def formatar_erros_form(form: forms.BaseForm) -> str:
    mensagens = []
    for campo, lista_erros in form.errors.items():
        if campo == '__all__':
            mensagens.extend(str(e) for e in lista_erros)
        else:
            label = form.fields[campo].label if campo in form.fields else campo
            for erro in lista_erros:
                mensagens.append(f"{label}: {erro}")
    return " | ".join(mensagens) if mensagens else "Verifique os dados informados."


class BootstrapFormMixin:
    """Aplica classes Bootstrap automaticamente em todos os campos."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs['class'] = 'form-check-input'
            elif isinstance(widget, forms.Select):
                widget.attrs['class'] = 'form-select form-select-sm'
            else:
                widget.attrs['class'] = 'form-control form-control-sm'


class ViagemCriarForm(BootstrapFormMixin, forms.ModelForm):
    qtd_viajantes = forms.IntegerField(min_value=1, initial=2, label="Viajantes")
    preco_combustivel_padrao = FlexibleDecimalField(
        max_digits=5, decimal_places=2, min_value=Decimal('0.01'),
        initial=Decimal('6.10'), label="Gasolina (R$/L)",
        widget=forms.TextInput(),
    )
    preco_alcool_padrao = FlexibleDecimalField(
        max_digits=5, decimal_places=2, min_value=Decimal('0.01'),
        initial=Decimal('4.10'), label="Álcool (R$/L)",
        widget=forms.TextInput(),
    )

    class Meta:
        model = Viagem
        fields = ['titulo', 'cidade_origem', 'qtd_viajantes', 'preco_combustivel_padrao', 'preco_alcool_padrao']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['cidade_origem'].required = True


class ViagemConfigForm(BootstrapFormMixin, forms.ModelForm):
    qtd_viajantes = forms.IntegerField(min_value=1, label="Qtd. Viajantes")
    preco_combustivel_padrao = FlexibleDecimalField(
        max_digits=5, decimal_places=2, min_value=Decimal('0.01'),
        label="Gasolina Padrão (R$/L)",
        widget=forms.TextInput(),
    )
    preco_alcool_padrao = FlexibleDecimalField(
        max_digits=5, decimal_places=2, min_value=Decimal('0.01'),
        label="Álcool Padrão (R$/L)",
        widget=forms.TextInput(),
    )

    class Meta:
        model = Viagem
        fields = ['qtd_viajantes', 'preco_combustivel_padrao', 'preco_alcool_padrao']


class DeslocamentoForm(BootstrapFormMixin, forms.ModelForm):
    data_hora_saida = forms.DateTimeField(
        input_formats=['%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M:%S', '%d/%m/%Y %H:%M:%S'],
        widget=forms.DateTimeInput(format='%Y-%m-%dT%H:%M', attrs={'type': 'datetime-local'})
    )
    data_hora_chegada = forms.DateTimeField(
        input_formats=['%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M:%S', '%d/%m/%Y %H:%M:%S'],
        widget=forms.DateTimeInput(format='%Y-%m-%dT%H:%M', attrs={'type': 'datetime-local'})
    )

    class Meta:
        model = Deslocamento
        fields = [
            'meio_transporte', 'origem_cidade', 'destino_cidade',
            'origem_aeroporto', 'destino_aeroporto', 'companhia_ou_descricao',
            'data_hora_saida', 'data_hora_chegada',
            'valor_passagem_unitaria', 'taxas_extras',
            'veiculo', 'tipo_combustivel', 'distancia_km', 'consumo_manual_km_l',
            'preco_combustivel_litro', 'preco_alcool_litro', 'valor_pedagios',
            'valor_diaria_aluguel', 'dias_aluguel',
            'link_oferta', 'selecionado'
        ]

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user:
            self.fields['veiculo'].queryset = Veiculo.objects.filter(proprietario=user, ativo=True)

        campos_opcionais = [
            'origem_aeroporto', 'destino_aeroporto', 'companhia_ou_descricao',
            'valor_passagem_unitaria', 'taxas_extras',
            'veiculo', 'tipo_combustivel', 'distancia_km', 'consumo_manual_km_l',
            'preco_combustivel_litro', 'preco_alcool_litro', 'valor_pedagios',
            'valor_diaria_aluguel', 'dias_aluguel', 'link_oferta'
        ]
        for campo in campos_opcionais:
            if campo in self.fields:
                self.fields[campo].required = False

        campos_decimais = [
            'distancia_km', 'consumo_manual_km_l', 'preco_combustivel_litro',
            'preco_alcool_litro', 'valor_pedagios', 'valor_passagem_unitaria',
            'taxas_extras', 'valor_diaria_aluguel'
        ]
        for campo_num in campos_decimais:
            if campo_num in self.fields:
                self.fields[campo_num].widget.attrs['step'] = 'any'

    def clean(self):
        cleaned_data = super().clean()
        for campo in ['valor_passagem_unitaria', 'taxas_extras', 'distancia_km', 'valor_pedagios', 'valor_diaria_aluguel']:
            if cleaned_data.get(campo) is None:
                cleaned_data[campo] = Decimal('0.00')

        if cleaned_data.get('dias_aluguel') is None:
            cleaned_data['dias_aluguel'] = 0

        if not cleaned_data.get('tipo_combustivel'):
            cleaned_data['tipo_combustivel'] = Deslocamento.TipoCombustivel.GASOLINA

        return cleaned_data


class HospedagemForm(BootstrapFormMixin, forms.ModelForm):
    quantidade_diarias = forms.IntegerField(min_value=1, initial=1, label="Quantidade de diárias")
    data_checkin = forms.DateField(
        required=False,
        input_formats=['%Y-%m-%d', '%d/%m/%Y'],
        widget=forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'})
    )

    class Meta:
        model = Hospedagem
        fields = [
            'cidade', 'nome', 'endereco',
            'data_checkin', 'valor_diaria', 'quantidade_diarias', 'taxa_limpeza_ou_servico',
            'horario_checkin', 'horario_checkout',
            'regime_alimentacao', 'distancia_praia_m', 'distancia_centro_m',
            'avaliacao_publica', 'link_reserva', 'link_mapa_embed',
            'observacoes', 'selecionado'
        ]
        widgets = {
            'horario_checkin': forms.TimeInput(
                format='%H:%M', attrs={'type': 'time'}
            ),
            'horario_checkout': forms.TimeInput(
                format='%H:%M', attrs={'type': 'time'}
            ),
            'link_mapa_embed': forms.Textarea(attrs={'rows': 2}),
            'observacoes': forms.Textarea(attrs={'rows': 2}),
        }


class PasseioForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Passeio
        fields = [
            'cidade', 'nome', 'descricao',
            'data_hora_inicio', 'duracao_horas',
            'custo_unitario', 'custo_deslocamento_local',
            'link_referencia', 'selecionado'
        ]
        widgets = {
            'data_hora_inicio': forms.DateTimeInput(
                format='%Y-%m-%dT%H:%M', attrs={'type': 'datetime-local'}
            ),
            'descricao': forms.Textarea(attrs={'rows': 2}),
        }


class LinkSalvoForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = LinkSalvo
        fields = ['categoria', 'cidade', 'titulo', 'url', 'valor_referencia', 'observacoes']
        widgets = {
            'observacoes': forms.Textarea(attrs={'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['cidade'].required = False
