# Planejador de Viagens & Simulador de Roteiros

Aplicação web em Django para planejamento financeiro e logístico de viagens, comparando cenários de deslocamento (avião, ônibus, carro próprio/alugado com comparativo gasolina vs. etanol), hospedagens com score relativo, passeios, links de referência e cronograma dinâmico de 24 horas por dia.

## Principais funcionalidades

- **Simulador em tempo real (`simulador`)**: ativação/desativação de trechos, hotéis e passeios com recálculo imediato de custos totais, custo por pessoa, tempo útil vs. trânsito, quilometragem e grade diária 24h.
- **Gestão de viagens (`viagens`)**: CRUD completo de deslocamentos, hospedagens, passeios e links salvos; importação em lote via JSON (web e CLI); extração assistida por IA (Gemini) a partir de prints de hospedagens e voos.
- **Base geográfica (`lugares`)**: cadastro de cidades e aeroportos (IATA), seed inicial (`seed_lugares`) e cache local de rotas rodoviárias/pedágios (`RotaRodoviaria`) integrando Google Routes API e OSRM/Nominatim.
- **Veículos (`core`)**: cadastro de veículos próprios ou de referência com consumos urbano/rodoviário (gasolina e etanol).

## Pré-requisitos

- Python 3.12+
- PostgreSQL 15+ (para execução local padrão)

## Instalação e configuração

1. Recomendado manter o repositório em uma pasta local fora do OneDrive (ex.: `C:\dev\Planejador_viagem`) e versionado via Git.
2. Crie e ative o ambiente virtual e instale as dependências:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
3. Copie `.env.example` para `.env` e preencha suas credenciais:
   ```powershell
   Copy-Item .env.example .env
   ```
4. Aplique as migrações e carregue cidades/aeroportos iniciais:
   ```powershell
   python manage.py migrate
   python manage.py seed_lugares
   python manage.py createsuperuser
   ```
5. Instale e compile o frontend React (Vite + TypeScript + Tailwind):
   ```powershell
   cd frontend
   npm install
   npm run build
   cd ..
   ```
6. Inicie o servidor Django (já serve o build do React em `http://127.0.0.1:8000/`):
   ```powershell
   python manage.py runserver
   ```
   > Para desenvolvimento com hot-reload do React, rode também `npm run dev` dentro de `frontend/` e acesse `http://127.0.0.1:5173/`.

## Comandos úteis

- **Importar lote via CLI**:
  ```powershell
  python manage.py importar_lote dados_importacao/lote_01.json --usuario <username> --viagem "Minha Viagem" --viajantes 2
  ```
- **Verificar integridade e migrações**:
  ```powershell
  python manage.py check
  python manage.py makemigrations --check --dry-run
  ```
- **Executar testes**:
  ```powershell
  python manage.py test
  ```
  > Para rodar os testes de forma isolada sem depender de um servidor PostgreSQL local, defina `USE_SQLITE_FOR_TESTS=True` no ambiente antes de executar `python manage.py test`.
