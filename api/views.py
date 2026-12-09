import hmac
import json
import logging
import os
import re
from decimal import Decimal

from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Count
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import ensure_csrf_cookie
from django.utils.decorators import method_decorator
from django.utils.dateparse import parse_datetime
from django.utils.timezone import is_naive, make_aware
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.throttling import UserRateThrottle

from core.models import Veiculo
from lugares.models import Aeroporto, Cidade, RotaRodoviaria
from lugares.services import RotaComPontoIndisponivel, obter_ou_calcular_rota
from lugares.services_clima import obter_clima_viagem
from lugares.services_places import TIPOS_AUTOCOMPLETE, TIPOS_BUSCA, buscar_places, sugerir_places
from simulador.planejamento import (
    ConflitoAgenda, aviso_localizacao, conflito_item, local_previsto, substituir_sobreposicoes,
)
from simulador.services import calcular_simulacao_viagem
from viagens.models import CenarioViagem, Deslocamento, Hospedagem, LinkSalvo, Passeio, Viagem
from viagens.services_ia import extrair_deslocamento_de_imagem, extrair_hospedagem_de_imagem
from viagens.services_importacao import importar_dados_viagem
from viagens.views import MAX_IMAGEM_IA_BYTES, MIME_TYPES_IMAGEM_PERMITIDOS
from .serializers import (
    AeroportoSerializer,
    CidadeSerializer,
    DeslocamentoSerializer,
    HospedagemSerializer,
    LinkSalvoSerializer,
    PasseioSerializer,
    UserSerializer,
    VeiculoSerializer,
    ViagemListSerializer,
)

logger = logging.getLogger(__name__)


def _obter_viagem_autorizada(user, viagem_id: int, bloquear=False) -> Viagem | None:
    viagens = Viagem.objects.select_for_update() if bloquear else Viagem.objects.all()
    viagem = get_object_or_404(viagens, id=viagem_id)
    if not viagem.usuario_tem_acesso(user):
        return None
    return viagem


def _validar_agenda(item, dados):
    ids = dados.get('substituir_conflitos', [])
    if not isinstance(ids, list) or any(type(pk) is not int or pk < 1 for pk in ids):
        raise ValidationError({'substituir_conflitos': 'Informe os IDs dos conflitos que deseja substituir.'})
    try:
        substituir_sobreposicoes(item, ids)
    except ConflitoAgenda as exc:
        return Response({
            'codigo': 'sobreposicao_agenda',
            'erro': str(exc),
            'conflitos': exc.conflitos,
        }, status=status.HTTP_409_CONFLICT)
    return None


def _item_agendado(serializer, viagem):
    item = serializer.instance or serializer.Meta.model(viagem=viagem)
    for campo, valor in serializer.validated_data.items():
        setattr(item, campo, valor)
    return item


def _montar_payload_viagem_completa(viagem: Viagem) -> dict:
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

    return {
        'viagem': ViagemListSerializer(viagem).data,
        'deslocamentos': DeslocamentoSerializer(deslocamentos, many=True).data,
        'hospedagens': HospedagemSerializer(
            hospedagens,
            many=True,
            context={'scores_hospedagens': simulacao['scores_hospedagens']},
        ).data,
        'passeios': PasseioSerializer(passeios, many=True).data,
        'links_salvos': LinkSalvoSerializer(links_salvos, many=True).data,
        'simulacao': simulacao,
    }


def _validar_upload_imagem(request):
    if 'imagem' not in request.FILES:
        return None, Response({'ok': False, 'erro': 'Envie uma imagem.'}, status=status.HTTP_400_BAD_REQUEST)
    arquivo = request.FILES['imagem']
    if arquivo.size > MAX_IMAGEM_IA_BYTES:
        return None, Response(
            {'ok': False, 'erro': 'A imagem excede o tamanho máximo permitido (10 MB).'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    mime_type = (arquivo.content_type or '').lower().strip()
    if mime_type not in MIME_TYPES_IMAGEM_PERMITIDOS:
        return None, Response(
            {'ok': False, 'erro': 'Formato não suportado. Envie PNG, JPG, WEBP ou GIF.'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    return arquivo, None


def _parse_campos_existentes(request) -> dict | None:
    raw = request.POST.get('campos_existentes')
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else None
    except (json.JSONDecodeError, TypeError):
        return None


# ==================== AUTH ====================

def _cadastro_habilitado() -> bool:
    return os.getenv('ALLOW_USER_REGISTRATION', 'True').strip().lower() in ('true', '1', 'yes', 'on')


def _codigo_convite_configurado() -> str:
    return os.getenv('REGISTRATION_INVITE_CODE', '').strip()


@method_decorator(ensure_csrf_cookie, name='dispatch')
class AuthMeView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({
            'authenticated': request.user.is_authenticated,
            'user': UserSerializer(request.user).data if request.user.is_authenticated else None,
            'registration_enabled': _cadastro_habilitado(),
            'invite_code_required': bool(_codigo_convite_configurado()),
        })


@method_decorator(ensure_csrf_cookie, name='dispatch')
class AuthLoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        username = (request.data.get('username') or '').strip()
        password = request.data.get('password') or ''
        user = authenticate(request, username=username, password=password)
        if user is None:
            return Response(
                {'ok': False, 'erro': 'Usuário ou senha inválidos.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        login(request, user)
        return Response({'ok': True, 'user': UserSerializer(user).data})


@method_decorator(ensure_csrf_cookie, name='dispatch')
class AuthRegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        if not _cadastro_habilitado():
            return Response(
                {'ok': False, 'erro': 'O cadastro de novos usuários está desativado no momento.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        codigo_esperado = _codigo_convite_configurado()
        if codigo_esperado:
            invite_code = (request.data.get('invite_code') or '').strip()
            if not invite_code or not hmac.compare_digest(invite_code, codigo_esperado):
                return Response(
                    {'ok': False, 'erro': 'Código de convite inválido.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        username = (request.data.get('username') or '').strip()
        first_name = (request.data.get('first_name') or '').strip()[:150]
        email = (request.data.get('email') or '').strip()
        password = request.data.get('password') or ''
        password_confirm = request.data.get('password_confirm') or ''

        if not username:
            return Response(
                {'ok': False, 'erro': 'Informe um nome de usuário.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(username) < 3 or len(username) > 150:
            return Response(
                {'ok': False, 'erro': 'O nome de usuário deve ter entre 3 e 150 caracteres.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if any(c.isspace() for c in username) or not re.fullmatch(r'^[\w.@+-]+$', username):
            return Response(
                {'ok': False, 'erro': 'O nome de usuário não pode conter espaços e deve usar apenas letras, números ou @/./+/-/_. '},
                status=status.HTTP_400_BAD_REQUEST,
            )

        User = get_user_model()
        if User.objects.filter(username__iexact=username).exists():
            return Response(
                {'ok': False, 'erro': 'Este nome de usuário já está em uso.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if email:
            try:
                validate_email(email)
            except DjangoValidationError:
                return Response(
                    {'ok': False, 'erro': 'Informe um endereço de e-mail válido.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if User.objects.filter(email__iexact=email).exists():
                return Response(
                    {'ok': False, 'erro': 'Este e-mail já está cadastrado em outra conta.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        if not password:
            return Response(
                {'ok': False, 'erro': 'Informe uma senha.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if password != password_confirm:
            return Response(
                {'ok': False, 'erro': 'As senhas informadas não conferem.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        candidato = User(username=username, first_name=first_name, email=email)
        try:
            validate_password(password, user=candidato)
        except DjangoValidationError as exc:
            return Response(
                {'ok': False, 'erro': ' '.join(exc.messages), 'erros': list(exc.messages)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=first_name,
        )
        login(request, user)
        return Response(
            {'ok': True, 'user': UserSerializer(user).data},
            status=status.HTTP_201_CREATED,
        )


class AuthLogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        logout(request)
        return Response({'ok': True})


# ==================== VEÍCULOS ====================

class VeiculoListCreateView(APIView):
    def get(self, request):
        qs = Veiculo.objects.filter(proprietario=request.user)
        return Response(VeiculoSerializer(qs, many=True).data)

    def post(self, request):
        serializer = VeiculoSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(proprietario=request.user)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class VeiculoDetailView(APIView):
    def patch(self, request, veiculo_id):
        veiculo = get_object_or_404(Veiculo, id=veiculo_id, proprietario=request.user)
        serializer = VeiculoSerializer(veiculo, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, veiculo_id):
        veiculo = get_object_or_404(Veiculo, id=veiculo_id, proprietario=request.user)
        veiculo.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ==================== LUGARES ====================

class CidadeListCreateView(APIView):
    def get(self, request):
        cidades = Cidade.objects.prefetch_related('aeroportos').all()
        return Response(CidadeSerializer(cidades, many=True).data)

    def post(self, request):
        serializer = CidadeSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class CidadeDetailView(APIView):
    def delete(self, request, cidade_id):
        cidade = get_object_or_404(Cidade, id=cidade_id)
        try:
            cidade.delete()
        except ProtectedError:
            return Response(
                {'erro': 'Esta cidade está vinculada a deslocamentos, hospedagens ou passeios e não pode ser removida.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class AeroportoListCreateView(APIView):
    def get(self, request):
        aeroportos = Aeroporto.objects.select_related('cidade').all()
        return Response(AeroportoSerializer(aeroportos, many=True).data)

    def post(self, request):
        serializer = AeroportoSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class AeroportoDetailView(APIView):
    def delete(self, request, aeroporto_id):
        aeroporto = get_object_or_404(Aeroporto, id=aeroporto_id)
        aeroporto.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class BuscaPlacesThrottle(UserRateThrottle):
    rate = '20/min'
    scope = 'lugares_places'


class BuscaPlacesView(APIView):
    throttle_classes = [BuscaPlacesThrottle]
    tipos = TIPOS_BUSCA
    pesquisar = staticmethod(buscar_places)

    def get(self, request):
        consulta = request.query_params.get('q', '').strip()
        tipo = request.query_params.get('tipo', '')
        if not 3 <= len(consulta) <= 180 or (tipo and tipo not in self.tipos):
            return Response({'erro': 'Informe uma busca de 3 a 180 caracteres e um tipo válido.'}, status=400)
        cidade = None
        if cidade_id := request.query_params.get('cidade'):
            if not cidade_id.isascii() or not cidade_id.isdecimal() or len(cidade_id) > 18:
                return Response({'erro': 'Cidade inválida.'}, status=400)
            cidade = Cidade.objects.filter(pk=int(cidade_id)).first()
        try:
            resultados = self.pesquisar(consulta, tipo, cidade)
        except ValueError as exc:
            return Response({'erro': str(exc)}, status=503)
        except RuntimeError as exc:
            return Response({'erro': str(exc)}, status=502)
        return Response({'resultados': resultados})


class SugestoesPlacesView(BuscaPlacesView):
    tipos = TIPOS_AUTOCOMPLETE
    pesquisar = staticmethod(sugerir_places)


class RotaCalcularView(APIView):
    def get(self, request):
        origem_id = request.GET.get('origem_id')
        destino_id = request.GET.get('destino_id')
        forcar = request.GET.get('forcar') == '1'
        origem_ponto = request.GET.get('origem_place_id', '').strip()
        destino_ponto = request.GET.get('destino_place_id', '').strip()

        if len(origem_ponto) > 512 or len(destino_ponto) > 512:
            return Response({'ok': False, 'erro': 'Identificador de ponto inválido.'}, status=400)
        if not origem_id or not destino_id:
            return Response({'ok': False, 'erro': 'Origem e destino são obrigatórios.'}, status=400)
        try:
            origem = get_object_or_404(Cidade, id=int(origem_id))
            destino = get_object_or_404(Cidade, id=int(destino_id))
        except (TypeError, ValueError):
            return Response({'ok': False, 'erro': 'IDs de cidade inválidos.'}, status=400)

        try:
            resultado = obter_ou_calcular_rota(
                origem, destino, forcar_recalculo=forcar,
                origem_place_id=origem_ponto, destino_place_id=destino_ponto,
            )
        except RotaComPontoIndisponivel as exc:
            return Response({'ok': False, 'erro': str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        return Response({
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


# ==================== VIAGENS & SIMULADOR ====================

class ViagemListCreateView(APIView):
    def get(self, request):
        viagens = (
            Viagem.acessiveis_por(request.user)
            .select_related('criador', 'cidade_origem')
            .annotate(
                total_deslocamentos=Count('deslocamentos', distinct=True),
                total_hospedagens=Count('hospedagens', distinct=True),
                total_passeios=Count('passeios', distinct=True),
                total_links=Count('links_salvos', distinct=True),
            )
            .order_by('-criado_em')
        )
        return Response(ViagemListSerializer(viagens, many=True).data)

    def post(self, request):
        serializer = ViagemListSerializer(data=request.data)
        if serializer.is_valid():
            viagem = serializer.save(criador=request.user)
            return Response(ViagemListSerializer(viagem).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ViagemDetailView(APIView):
    def get(self, request, viagem_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id)
        if viagem is None:
            return Response({'erro': 'Sem permissão para acessar esta viagem.'}, status=403)
        return Response(_montar_payload_viagem_completa(viagem))

    def patch(self, request, viagem_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id)
        if viagem is None:
            return Response({'erro': 'Sem permissão.'}, status=403)
        serializer = ViagemListSerializer(viagem, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(_montar_payload_viagem_completa(viagem))
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, viagem_id):
        viagem = get_object_or_404(Viagem, id=viagem_id, criador=request.user)
        viagem.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ViagemLocalPrevistoView(APIView):
    def get(self, request, viagem_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id)
        if viagem is None:
            return Response({'erro': 'Sem permissão.'}, status=403)
        try:
            raw = request.query_params.get('momento', '')
            momento = parse_datetime(raw) if raw else None
            if raw and momento is None:
                raise ValueError
            if momento and is_naive(momento):
                momento = make_aware(momento)
            cidade_informada = int(request.query_params.get('cidade') or 0)
            excluir_id = int(request.query_params.get('excluir_id') or 0)
        except ValueError:
            return Response({'erro': 'Informe uma data, hora e cidade válidas.'}, status=400)
        cidade, motivo = local_previsto(
            viagem, momento, excluir_tipo=request.query_params.get('tipo', ''), excluir_id=excluir_id,
        )
        return Response({
            'cidade_id': cidade.pk if cidade else None,
            'cidade_nome': str(cidade) if cidade else '',
            'motivo': motivo if cidade or momento else '',
            'aviso': aviso_localizacao(cidade, motivo, cidade_informada) if momento else '',
        })


class ViagemCenariosView(APIView):
    def get(self, request, viagem_id, letra=None):
        viagem = _obter_viagem_autorizada(request.user, viagem_id)
        if viagem is None:
            return Response({'erro': 'Sem permissão.'}, status=403)
        cenarios = self._listar(viagem)
        if letra is None:
            return Response(cenarios)
        if letra not in cenarios:
            return Response({'erro': 'Combinação ainda não salva.'}, status=404)
        return Response(cenarios[letra])

    @transaction.atomic
    def put(self, request, viagem_id, letra=None):
        viagem = _obter_viagem_autorizada(request.user, viagem_id, bloquear=True)
        if viagem is None:
            return Response({'erro': 'Sem permissão.'}, status=403)
        if letra not in CenarioViagem.Letra.values:
            return Response({'erro': 'Selecione a combinação A ou B.'}, status=400)
        cenario, _ = viagem.cenarios.get_or_create(letra=letra)
        cenario.deslocamentos.set(viagem.deslocamentos.filter(selecionado=True))
        cenario.hospedagens.set(viagem.hospedagens.filter(selecionado=True, data_checkin__isnull=False))
        cenario.passeios.set(viagem.passeios.filter(selecionado=True))
        return Response(self._listar(viagem))

    @staticmethod
    def _listar(viagem):
        resultados = {}
        for cenario in viagem.cenarios.order_by('letra'):
            deslocamentos = list(cenario.deslocamentos.filter(viagem=viagem).select_related(
                'viagem', 'origem_cidade', 'destino_cidade', 'veiculo',
            ))
            hospedagens = list(cenario.hospedagens.filter(viagem=viagem).select_related('cidade'))
            passeios = list(cenario.passeios.filter(viagem=viagem).select_related('viagem', 'cidade'))
            for item in [*deslocamentos, *hospedagens, *passeios]:
                item.selecionado = True
            simulacao = calcular_simulacao_viagem(
                viagem, deslocamentos, hospedagens, passeios, incluir_cronograma=False,
            )
            resultados[cenario.letra] = {
                'resumo': simulacao['resumo'],
                'deslocamentos': [_descricao_cenario(item) for item in deslocamentos],
                'hospedagens': [_descricao_cenario(item) for item in hospedagens],
                'passeios': [item.nome for item in passeios],
                'avisos': simulacao['avisos_planejamento'] + [
                    f"{estadia['cidade_nome']}: {aviso}" for estadia in simulacao['estadias_destinos']
                    for aviso in estadia['alertas']
                ],
            }
        return resultados


def _descricao_cenario(item):
    if isinstance(item, Hospedagem) and not item.data_checkin:
        return f'{item.nome} · Sem data de entrada'
    dados = conflito_item(item)
    return f"{dados['titulo']} · {dados['inicio']} a {dados['fim']}"


class CalculoRotaIndisponivel(APIException):
    status_code = status.HTTP_502_BAD_GATEWAY


def _preencher_distancia_rodoviaria(trecho):
    try:
        rota = obter_ou_calcular_rota(
            trecho.origem_cidade, trecho.destino_cidade,
            origem_place_id=trecho.origem_place_id, destino_place_id=trecho.destino_place_id,
        )
    except RotaComPontoIndisponivel as exc:
        raise CalculoRotaIndisponivel(str(exc)) from exc
    trecho.distancia_km = rota['distancia_km']
    if not trecho.valor_pedagios or trecho.valor_pedagios <= 0:
        trecho.valor_pedagios = rota['valor_pedagios']


class ViagemDeslocamentoCreateView(APIView):
    @transaction.atomic
    def post(self, request, viagem_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id, bloquear=True)
        if viagem is None:
            return Response({'erro': 'Sem permissão.'}, status=403)

        serializer = DeslocamentoSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        obj = _item_agendado(serializer, viagem)
        conflito = _validar_agenda(obj, request.data)
        if conflito is not None:
            return conflito
        if obj.meio_transporte in [Deslocamento.MeioTransporte.CARRO_PROPRIO, Deslocamento.MeioTransporte.CARRO_ALUGADO]:
            if not obj.distancia_km or obj.distancia_km <= 0:
                _preencher_distancia_rodoviaria(obj)
        obj.save()

        return Response(_montar_payload_viagem_completa(viagem), status=status.HTTP_201_CREATED)


class ViagemDeslocamentoDetailView(APIView):
    @transaction.atomic
    def patch(self, request, viagem_id, item_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id, bloquear=True)
        if viagem is None:
            return Response({'erro': 'Sem permissão.'}, status=403)
        deslocamento = get_object_or_404(Deslocamento, id=item_id, viagem=viagem)

        serializer = DeslocamentoSerializer(deslocamento, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        obj = _item_agendado(serializer, viagem)
        conflito = _validar_agenda(obj, request.data)
        if conflito is not None:
            return conflito
        if obj.meio_transporte in [Deslocamento.MeioTransporte.CARRO_PROPRIO, Deslocamento.MeioTransporte.CARRO_ALUGADO]:
            if not obj.distancia_km or obj.distancia_km <= 0:
                _preencher_distancia_rodoviaria(obj)
            elif not (obj.origem_place_id or obj.destino_place_id):
                RotaRodoviaria.objects.update_or_create(
                    origem=obj.origem_cidade,
                    destino=obj.destino_cidade,
                    defaults={
                        'distancia_km': obj.distancia_km,
                        'valor_pedagios': obj.valor_pedagios or Decimal('0.00'),
                        'fonte_calculo': 'Confirmado/Editado',
                    },
                )
        obj.save()

        return Response(_montar_payload_viagem_completa(viagem))

    def delete(self, request, viagem_id, item_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id)
        if viagem is None:
            return Response({'erro': 'Sem permissão.'}, status=403)
        deslocamento = get_object_or_404(Deslocamento, id=item_id, viagem=viagem)
        deslocamento.delete()
        return Response(_montar_payload_viagem_completa(viagem))


class ViagemHospedagemCreateView(APIView):
    @transaction.atomic
    def post(self, request, viagem_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id, bloquear=True)
        if viagem is None:
            return Response({'erro': 'Sem permissão.'}, status=403)
        serializer = HospedagemSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        obj = _item_agendado(serializer, viagem)
        conflito = _validar_agenda(obj, request.data)
        if conflito is not None:
            return conflito
        obj.save()
        return Response(_montar_payload_viagem_completa(viagem), status=status.HTTP_201_CREATED)


class ViagemHospedagemDetailView(APIView):
    @transaction.atomic
    def patch(self, request, viagem_id, item_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id, bloquear=True)
        if viagem is None:
            return Response({'erro': 'Sem permissão.'}, status=403)
        hospedagem = get_object_or_404(Hospedagem, id=item_id, viagem=viagem)
        serializer = HospedagemSerializer(hospedagem, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        obj = _item_agendado(serializer, viagem)
        conflito = _validar_agenda(obj, request.data)
        if conflito is not None:
            return conflito
        obj.save()
        return Response(_montar_payload_viagem_completa(viagem))

    def delete(self, request, viagem_id, item_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id)
        if viagem is None:
            return Response({'erro': 'Sem permissão.'}, status=403)
        hospedagem = get_object_or_404(Hospedagem, id=item_id, viagem=viagem)
        hospedagem.delete()
        return Response(_montar_payload_viagem_completa(viagem))


class ViagemPasseioCreateView(APIView):
    def post(self, request, viagem_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id)
        if viagem is None:
            return Response({'erro': 'Sem permissão.'}, status=403)
        serializer = PasseioSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        serializer.save(viagem=viagem)
        return Response(_montar_payload_viagem_completa(viagem), status=status.HTTP_201_CREATED)


class ViagemPasseioDetailView(APIView):
    def patch(self, request, viagem_id, item_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id)
        if viagem is None:
            return Response({'erro': 'Sem permissão.'}, status=403)
        passeio = get_object_or_404(Passeio, id=item_id, viagem=viagem)
        serializer = PasseioSerializer(passeio, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        serializer.save()
        return Response(_montar_payload_viagem_completa(viagem))

    def delete(self, request, viagem_id, item_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id)
        if viagem is None:
            return Response({'erro': 'Sem permissão.'}, status=403)
        passeio = get_object_or_404(Passeio, id=item_id, viagem=viagem)
        passeio.delete()
        return Response(_montar_payload_viagem_completa(viagem))


class ViagemLinkCreateView(APIView):
    def post(self, request, viagem_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id)
        if viagem is None:
            return Response({'erro': 'Sem permissão.'}, status=403)
        serializer = LinkSalvoSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        serializer.save(viagem=viagem, proprietario=request.user)
        return Response(_montar_payload_viagem_completa(viagem), status=status.HTTP_201_CREATED)


class ViagemLinkDetailView(APIView):
    def patch(self, request, viagem_id, item_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id)
        if viagem is None:
            return Response({'erro': 'Sem permissão.'}, status=403)
        link = get_object_or_404(LinkSalvo, id=item_id, viagem=viagem)
        serializer = LinkSalvoSerializer(link, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        serializer.save()
        return Response(_montar_payload_viagem_completa(viagem))

    def delete(self, request, viagem_id, item_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id)
        if viagem is None:
            return Response({'erro': 'Sem permissão.'}, status=403)
        link = get_object_or_404(LinkSalvo, id=item_id, viagem=viagem)
        link.delete()
        return Response(_montar_payload_viagem_completa(viagem))


class ViagemClimaView(APIView):
    def get(self, request, viagem_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id)
        if viagem is None:
            return Response({'ok': False, 'erro': 'Sem permissão.'}, status=403)
        return Response(obter_clima_viagem(viagem))


class ViagemToggleItemView(APIView):
    @transaction.atomic
    def post(self, request, viagem_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id, bloquear=True)
        if viagem is None:
            return Response({'ok': False, 'erro': 'Sem permissão.'}, status=403)

        tipo = request.data.get('tipo')
        item_id = request.data.get('id')
        if 'selecionado' not in request.data:
            return Response({'ok': False, 'erro': 'Campo selecionado é obrigatório.'}, status=400)
        selecionado = request.data['selecionado']
        if type(selecionado) is not bool:
            return Response({'ok': False, 'erro': 'Campo selecionado deve ser verdadeiro ou falso.'}, status=400)

        if tipo == 'deslocamento':
            obj = get_object_or_404(Deslocamento, id=item_id, viagem=viagem)
        elif tipo == 'hospedagem':
            obj = get_object_or_404(Hospedagem, id=item_id, viagem=viagem)
            if selecionado and not obj.data_checkin:
                return Response({
                    'ok': False,
                    'erro': 'Defina a data de entrada (check-in) antes de ativar esta hospedagem no orçamento.',
                }, status=400)
        elif tipo == 'passeio':
            obj = get_object_or_404(Passeio, id=item_id, viagem=viagem)
        else:
            return Response({'ok': False, 'erro': 'Tipo inválido.'}, status=400)

        obj.selecionado = selecionado
        if tipo in ('deslocamento', 'hospedagem'):
            conflito = _validar_agenda(obj, request.data)
            if conflito is not None:
                return conflito
        obj.save(update_fields=['selecionado'])
        payload = _montar_payload_viagem_completa(viagem)
        payload['ok'] = True
        return Response(payload)


class ViagemImportarJsonView(APIView):
    def post(self, request, viagem_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id)
        if viagem is None:
            return Response({'ok': False, 'erro': 'Sem permissão.'}, status=403)

        raw = request.data.get('payload')
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except json.JSONDecodeError:
                return Response({'ok': False, 'erro': 'JSON inválido. Verifique a sintaxe.'}, status=400)

        if raw is None:
            return Response({'ok': False, 'erro': 'Informe o conteúdo JSON.'}, status=400)

        try:
            contadores = importar_dados_viagem(viagem, request.user, raw, calcular_rotas=True)
        except ValueError as e:
            return Response({'ok': False, 'erro': str(e)}, status=400)
        except Exception:
            logger.exception("Erro ao importar JSON via API para viagem %s", viagem.id)
            return Response({'ok': False, 'erro': 'Erro inesperado ao importar JSON.'}, status=500)

        payload = _montar_payload_viagem_completa(viagem)
        payload['ok'] = True
        payload['contadores'] = contadores
        return Response(payload)


class ViagemExtrairHospedagemIAView(APIView):
    def post(self, request, viagem_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id)
        if viagem is None:
            return Response({'ok': False, 'erro': 'Sem permissão.'}, status=403)

        arquivo, erro_resp = _validar_upload_imagem(request)
        if erro_resp:
            return erro_resp

        try:
            dados = extrair_hospedagem_de_imagem(
                arquivo.read(),
                mime_type=arquivo.content_type or 'image/png',
                campos_existentes=_parse_campos_existentes(request),
            )
            return Response({'ok': True, 'dados': dados})
        except ValueError as e:
            return Response({'ok': False, 'erro': str(e)}, status=400)
        except Exception:
            logger.exception("Falha IA hospedagem (viagem %s)", viagem.id)
            return Response(
                {'ok': False, 'erro': 'Não foi possível analisar a imagem no momento.'},
                status=500,
            )


class ViagemExtrairDeslocamentoIAView(APIView):
    def post(self, request, viagem_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id)
        if viagem is None:
            return Response({'ok': False, 'erro': 'Sem permissão.'}, status=403)

        arquivo, erro_resp = _validar_upload_imagem(request)
        if erro_resp:
            return erro_resp

        try:
            dados = extrair_deslocamento_de_imagem(
                arquivo.read(),
                mime_type=arquivo.content_type or 'image/jpeg',
                campos_existentes=_parse_campos_existentes(request),
            )
            return Response({'ok': True, 'dados': dados})
        except ValueError as e:
            return Response({'ok': False, 'erro': str(e)}, status=400)
        except Exception:
            logger.exception("Falha IA deslocamento (viagem %s)", viagem.id)
            return Response(
                {'ok': False, 'erro': 'Não foi possível analisar a imagem no momento.'},
                status=500,
            )
