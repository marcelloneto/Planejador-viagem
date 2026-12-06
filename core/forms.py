from django import forms
from .models import Veiculo


class VeiculoForm(forms.ModelForm):
    class Meta:
        model = Veiculo
        fields = [
            'apelido', 'modelo', 'tipo_combustivel',
            'consumo_rodoviario_km_l', 'consumo_urbano_km_l',
            'consumo_alcool_rodoviario_km_l', 'consumo_alcool_urbano_km_l',
            'capacidade_tanque_litros', 'eh_proprio', 'ativo'
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        campos_decimais = [
            'consumo_rodoviario_km_l', 'consumo_urbano_km_l',
            'consumo_alcool_rodoviario_km_l', 'consumo_alcool_urbano_km_l',
            'capacidade_tanque_litros'
        ]
        for name, field in self.fields.items():
            if name in campos_decimais:
                field.localize = True
                field.widget.is_localized = True
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs['class'] = 'form-check-input'
            elif isinstance(field.widget, forms.Select):
                field.widget.attrs['class'] = 'form-select form-select-sm'
            else:
                field.widget.attrs['class'] = 'form-control form-control-sm'