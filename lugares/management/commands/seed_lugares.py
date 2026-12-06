from django.core.management.base import BaseCommand
from lugares.models import Cidade, Aeroporto


class Command(BaseCommand):
    help = "Popula cidades e aeroportos principais no banco de dados"

    def handle(self, *args, **options):
        dados = [
            # Paraná e Sul
            {"cidade": ("Londrina", "PR"), "aeroportos": [("LDB", "Aeroporto Governador José Richa")]},
            {"cidade": ("Curitiba", "PR"), "aeroportos": [("CWB", "Aeroporto Internacional Afonso Pena")]},
            {"cidade": ("Foz do Iguaçu", "PR"), "aeroportos": [("IGU", "Aeroporto Internacional Cataratas")]},
            {"cidade": ("Maringá", "PR"), "aeroportos": [("MGF", "Aeroporto Regional Silvio Name Júnior")]},
            {"cidade": ("Florianópolis", "SC"), "aeroportos": [("FLN", "Aeroporto Internacional Hercílio Luz")]},
            {"cidade": ("Navegantes", "SC"), "aeroportos": [("NVT", "Aeroporto Internacional Ministro Victor Konder")]},
            {"cidade": ("Balneário Camboriú", "SC"), "aeroportos": []},
            {"cidade": ("Gramado", "RS"), "aeroportos": []},
            {"cidade": ("Porto Alegre", "RS"), "aeroportos": [("POA", "Aeroporto Internacional Salgado Filho")]},

            # Sudeste
            {"cidade": ("São Paulo", "SP"), "aeroportos": [
                ("GRU", "Aeroporto Internacional de Guarulhos"),
                ("CGH", "Aeroporto de Congonhas"),
            ]},
            {"cidade": ("Campinas", "SP"), "aeroportos": [("VCP", "Aeroporto Internacional de Viracopos")]},
            {"cidade": ("Rio de Janeiro", "RJ"), "aeroportos": [
                ("GIG", "Aeroporto Internacional Tom Jobim (Galeão)"),
                ("SDU", "Aeroporto Santos Dumont"),
            ]},
            {"cidade": ("Belo Horizonte", "MG"), "aeroportos": [("CNF", "Aeroporto Internacional de Confins")]},

            # Nordeste
            {"cidade": ("Recife", "PE"), "aeroportos": [("REC", "Aeroporto Internacional dos Guararapes")]},
            {"cidade": ("Porto de Galinhas", "PE"), "aeroportos": []},
            {"cidade": ("Maceió", "AL"), "aeroportos": [("MCZ", "Aeroporto Internacional Zumbi dos Palmares")]},
            {"cidade": ("Maragogi", "AL"), "aeroportos": []},
            {"cidade": ("Salvador", "BA"), "aeroportos": [("SSA", "Aeroporto Internacional Deputado Luís Eduardo Magalhães")]},
            {"cidade": ("Porto Seguro", "BA"), "aeroportos": [("BPS", "Aeroporto Internacional de Porto Seguro")]},
            {"cidade": ("Fortaleza", "CE"), "aeroportos": [("FOR", "Aeroporto Internacional Pinto Martins")]},
            {"cidade": ("Natal", "RN"), "aeroportos": [("NAT", "Aeroporto Internacional Governador Aluízio Alves")]},
            {"cidade": ("João Pessoa", "PB"), "aeroportos": [("JPA", "Aeroporto Internacional Presidente Castro Pinto")]},
            {"cidade": ("Fernando de Noronha", "PE"), "aeroportos": [("FEN", "Aeroporto Governador Carlos Wilson")]},
        ]

        cidades_criadas = 0
        aeroportos_criados = 0

        for item in dados:
            nome_cidade, uf = item["cidade"]
            cidade, created = Cidade.objects.get_or_create(
                nome=nome_cidade,
                estado=uf,
                pais="Brasil"
            )
            if created:
                cidades_criadas += 1

            for iata, nome_aero in item["aeroportos"]:
                _, aero_created = Aeroporto.objects.get_or_create(
                    codigo_iata=iata,
                    defaults={"cidade": cidade, "nome": nome_aero}
                )
                if aero_created:
                    aeroportos_criados += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Carga concluída: {cidades_criadas} cidades novas e {aeroportos_criados} aeroportos novos."
            )
        )