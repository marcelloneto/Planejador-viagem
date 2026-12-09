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

## Roteiro e comparação

Ao criar uma viagem, escolha a cidade de origem. O simulador sugere essa cidade
no primeiro trecho e usa as chegadas e hospedagens ativas para avisar sobre
divergências de localização. Para comparar alternativas, salve os itens ativos em
**Comparar combinações A e B**, troque a seleção no simulador e salve a segunda
combinação. Cada combinação referencia os itens da viagem e recalcula os valores
quando eles são editados.

Em **Configurações da viagem**, use **Buscar endereço de partida no Google Maps**
para guardar um ponto específico. O ponto é sugerido no primeiro trecho de carro
e pode ser escolhido em outros trechos. O cálculo rodoviário envia os pontos
selecionados à Google Routes API e usa a cidade como referência em cada lado sem
ponto. Assim é possível calcular trechos dentro da mesma cidade. Em trechos já
salvos, use **Recalcular Rota / Pedágios** para atualizar a distância.

## Busca de locais

Habilite **Places API (New)** no projeto do Google Cloud e configure
`GOOGLE_PLACES_API_KEY` no ambiente Django para ativar a busca por endereços,
aeroportos, rodoviárias e hospedagens. A busca pode usar `GOOGLE_MAPS_API_KEY`
se essa chave já tiver acesso ao Places API (New).

O seletor de cidades e aeroportos filtra o catálogo local por nome, estado
ou código IATA, sem consultar o Google. Quando você solicita uma busca no Google
Maps, o app usa uma chamada a **Text Search (New)** e tenta associar o resultado à
cidade do catálogo. Para hotéis, o nome e o endereço do resultado aparecem na
prévia do formulário, e o identificador do local fica vinculado à hospedagem.

Como a busca solicita nome, endereço e componentes do endereço, ela usa o SKU
**Text Search Pro**, com franquia de **5.000 chamadas por mês**, segundo a
[tabela de preços do Google Maps Platform](https://developers.google.com/maps/billing-and-pricing/pricing#places-api-new).
Selecionar um resultado usa os dados da própria busca, sem chamar Place Details.

Na busca do Google Maps, marque **Sugerir enquanto digito** para usar o
Autocomplete (New). O app envia sugestões a partir de três caracteres, após
450 ms de pausa. A seleção dos resultados usa o identificador retornado pela
sugestão e tenta associar a cidade a partir do texto apresentado. A lupa continua
disponível para uma busca completa.

Cada requisição de sugestões usa o SKU **Autocomplete Requests**, com franquia
de **10.000 chamadas por mês**. O catálogo local continua disponível com o
Autocomplete desativado. As chamadas de busca completa seguem a franquia
separada do Text Search Pro.

## Comandos úteis

- **Importar lote via CLI**. Inclua o ID da cidade de origem ao criar uma viagem pelo comando.
  ```powershell
  python manage.py importar_lote dados_importacao/lote_01.json --usuario <username> --viagem "Minha Viagem" --viajantes 2 --cidade-origem <id-da-cidade>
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
