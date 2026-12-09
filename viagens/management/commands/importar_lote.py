import json
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from lugares.models import Cidade
from viagens.models import Viagem
from viagens.services_importacao import importar_dados_viagem


class Command(BaseCommand):
    help = "Importa em lote deslocamentos, hospedagens, passeios e links de um arquivo JSON"

    def add_arguments(self, parser):
        parser.add_argument('arquivo_json', type=str, help="Caminho para o arquivo JSON")
        parser.add_argument('--usuario', type=str, required=True, help="Username do proprietário")
        parser.add_argument('--viagem', type=str, required=True, help="Título da viagem (cria se não existir)")
        parser.add_argument('--viajantes', type=int, default=2, help="Quantidade de viajantes (padrão: 2)")
        parser.add_argument('--cidade-origem', type=int, help="ID da cidade de origem ao criar uma viagem")

    @transaction.atomic
    def handle(self, *args, **options):
        caminho = options['arquivo_json']
        username = options['usuario']
        titulo_viagem = options['viagem']
        qtd_viajantes = options['viajantes']

        try:
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            raise CommandError(f"Usuário '{username}' não encontrado.")

        try:
            with open(caminho, 'r', encoding='utf-8') as f:
                payload = json.load(f)
        except Exception as e:
            raise CommandError(f"Erro ao ler JSON: {e}")

        cidade_id = options['cidade_origem']
        if cidade_id is not None and not Cidade.objects.filter(pk=cidade_id).exists():
            raise CommandError("A cidade de origem informada não existe no catálogo.")
        viagem, v_created = Viagem.objects.get_or_create(
            titulo=titulo_viagem,
            criador=user,
            defaults={'qtd_viajantes': max(1, qtd_viajantes), 'cidade_origem_id': cidade_id},
        )
        if v_created:
            if cidade_id is None:
                raise CommandError("Informe --cidade-origem com o ID da cidade ao criar uma viagem.")
        else:
            self.stdout.write(f"Adicionando registros à viagem existente: '{viagem.titulo}'")

        try:
            contadores = importar_dados_viagem(viagem, user, payload, calcular_rotas=False)
        except Exception as e:
            raise CommandError(f"Erro na importação: {e}")

        if v_created:
            self.stdout.write(self.style.SUCCESS(f"Viagem criada: '{viagem.titulo}'"))
        self.stdout.write(
            self.style.SUCCESS(
                f"Importação concluída: {contadores['deslocamento']} deslocamento(s), "
                f"{contadores['hospedagem']} hospedagem(ns), {contadores['passeio']} passeio(s), "
                f"{contadores['link']} link(s)."
            )
        )
