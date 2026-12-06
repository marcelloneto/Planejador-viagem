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
from django.db.models import Count
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import ensure_csrf_cookie
from django.utils.decorators import method_decorator
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.models import Veiculo
from lugares.models import Aeroporto, Cidade, RotaRodoviaria
from lugares.services import obter_ou_calcular_rota
from lugares.services_clima import obter_clima_viagem
from simulador.services import calcular_simulacao_viagem
from viagens.models import Deslocamento, Hospedagem, LinkSalvo, Passeio, Viagem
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


def _obter_viagem_autorizada(user, viagem_id: int) -> Viagem | None:
    viagem = get_object_or_404(Viagem, id=viagem_id)
    if not viagem.usuario_tem_acesso(user):
        return None
    return viagem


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


class RotaCalcularView(APIView):
    def get(self, request):
        origem_id = request.GET.get('origem_id')
        destino_id = request.GET.get('destino_id')
        forcar = request.GET.get('forcar') == '1'

        if not origem_id or not destino_id:
            return Response({'ok': False, 'erro': 'Origem e destino são obrigatórios.'}, status=400)
        try:
            origem = get_object_or_404(Cidade, id=int(origem_id))
            destino = get_object_or_404(Cidade, id=int(destino_id))
        except (TypeError, ValueError):
            return Response({'ok': False, 'erro': 'IDs de cidade inválidos.'}, status=400)

        resultado = obter_ou_calcular_rota(origem, destino, forcar_recalculo=forcar)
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
            .select_related('criador')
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


class ViagemDeslocamentoCreateView(APIView):
    def post(self, request, viagem_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id)
        if viagem is None:
            return Response({'erro': 'Sem permissão.'}, status=403)

        serializer = DeslocamentoSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        obj = serializer.save(viagem=viagem)
        if obj.meio_transporte in [Deslocamento.MeioTransporte.CARRO_PROPRIO, Deslocamento.MeioTransporte.CARRO_ALUGADO]:
            if not obj.distancia_km or obj.distancia_km <= 0:
                rota = obter_ou_calcular_rota(obj.origem_cidade, obj.destino_cidade)
                obj.distancia_km = rota['distancia_km']
                if not obj.valor_pedagios or obj.valor_pedagios <= 0:
                    obj.valor_pedagios = rota['valor_pedagios']
                obj.save(update_fields=['distancia_km', 'valor_pedagios'])

        return Response(_montar_payload_viagem_completa(viagem), status=status.HTTP_201_CREATED)


class ViagemDeslocamentoDetailView(APIView):
    def patch(self, request, viagem_id, item_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id)
        if viagem is None:
            return Response({'erro': 'Sem permissão.'}, status=403)
        deslocamento = get_object_or_404(Deslocamento, id=item_id, viagem=viagem)

        serializer = DeslocamentoSerializer(deslocamento, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        obj = serializer.save()
        if obj.meio_transporte in [Deslocamento.MeioTransporte.CARRO_PROPRIO, Deslocamento.MeioTransporte.CARRO_ALUGADO]:
            if not obj.distancia_km or obj.distancia_km <= 0:
                rota = obter_ou_calcular_rota(obj.origem_cidade, obj.destino_cidade)
                obj.distancia_km = rota['distancia_km']
                if not obj.valor_pedagios or obj.valor_pedagios <= 0:
                    obj.valor_pedagios = rota['valor_pedagios']
                obj.save(update_fields=['distancia_km', 'valor_pedagios'])
            else:
                RotaRodoviaria.objects.update_or_create(
                    origem=obj.origem_cidade,
                    destino=obj.destino_cidade,
                    defaults={
                        'distancia_km': obj.distancia_km,
                        'valor_pedagios': obj.valor_pedagios or Decimal('0.00'),
                        'fonte_calculo': 'Confirmado/Editado',
                    },
                )

        return Response(_montar_payload_viagem_completa(viagem))

    def delete(self, request, viagem_id, item_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id)
        if viagem is None:
            return Response({'erro': 'Sem permissão.'}, status=403)
        deslocamento = get_object_or_404(Deslocamento, id=item_id, viagem=viagem)
        deslocamento.delete()
        return Response(_montar_payload_viagem_completa(viagem))


class ViagemHospedagemCreateView(APIView):
    def post(self, request, viagem_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id)
        if viagem is None:
            return Response({'erro': 'Sem permissão.'}, status=403)
        serializer = HospedagemSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        serializer.save(viagem=viagem)
        return Response(_montar_payload_viagem_completa(viagem), status=status.HTTP_201_CREATED)


class ViagemHospedagemDetailView(APIView):
    def patch(self, request, viagem_id, item_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id)
        if viagem is None:
            return Response({'erro': 'Sem permissão.'}, status=403)
        hospedagem = get_object_or_404(Hospedagem, id=item_id, viagem=viagem)
        serializer = HospedagemSerializer(hospedagem, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        serializer.save()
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
    def post(self, request, viagem_id):
        viagem = _obter_viagem_autorizada(request.user, viagem_id)
        if viagem is None:
            return Response({'ok': False, 'erro': 'Sem permissão.'}, status=403)

        tipo = request.data.get('tipo')
        item_id = request.data.get('id')
        if 'selecionado' not in request.data:
            return Response({'ok': False, 'erro': 'Campo selecionado é obrigatório.'}, status=400)
        selecionado = bool(request.data.get('selecionado'))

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
