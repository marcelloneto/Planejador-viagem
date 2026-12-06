import datetime
import difflib
import json
import logging
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from django.conf import settings
from google import genai
from google.genai import types

logger = logging.getLogger(__name__)

_GENAI_CLIENTS: dict[str, genai.Client] = {}

STOPWORDS_HOTEL = {
    "hotel", "hoteis", "pousada", "pousadas", "resort", "resorts", "spa",
    "praia", "beach", "porto", "mar", "centro", "flat", "flats", "suite",
    "suites", "park", "parque", "palace", "plaza", "vila", "villa", "casa",
    "club", "clube", "inn", "boutique", "all", "inclusive", "adults", "only",
    "somente", "adultos", "by", "de", "da", "do", "das", "dos", "e", "em",
}


def _carregar_env() -> None:
    """Carrega variáveis do arquivo .env (na raiz do projeto ou diretório atual) se ainda não estiverem no ambiente."""
    candidatos = [
        Path(__file__).resolve().parent.parent / ".env",
        Path.cwd() / ".env",
    ]
    env_path = next((p for p in candidatos if p.is_file()), None)
    if not env_path:
        return

    try:
        from dotenv import load_dotenv
        load_dotenv(env_path, override=False)
        return
    except ImportError:
        pass

    for linha in env_path.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.split("=", 1)
        chave = chave.strip()
        valor = valor.strip().strip('"').strip("'")
        if chave and chave not in os.environ:
            os.environ[chave] = valor


def _obter_modelos_ia() -> list[str]:
    _carregar_env()
    primario = (
        os.getenv("GEMINI_MODEL")
        or getattr(settings, "GEMINI_MODEL", "")
        or "gemma-4-31b-it"
    ).strip()
    fallback = (
        os.getenv("GEMINI_FALLBACK_MODEL")
        or getattr(settings, "GEMINI_FALLBACK_MODEL", "")
        or "gemma-4-26b-a4b-it"
    ).strip()
    modelos: list[str] = []
    for m in (primario, fallback):
        if m and m not in modelos:
            modelos.append(m)
    return modelos


def _gerar_json_com_fallback(
    client: genai.Client,
    contents: list,
    schema: types.Schema,
    etapa: str,
) -> tuple[dict, dict]:
    modelos = _obter_modelos_ia()
    ultimo_erro: Exception | None = None
    ultimo_dados: dict = {}
    ultima_telemetria: dict = {}

    for idx, modelo in enumerate(modelos):
        inicio = time.perf_counter()
        try:
            response = client.models.generate_content(
                model=modelo,
                contents=contents,
                config=types.GenerateContentConfig(
                    temperature=0.1,
                    response_mime_type="application/json",
                    response_schema=schema,
                ),
            )
            duracao_s = time.perf_counter() - inicio
            telemetria = _registrar_telemetria_ia(modelo, response, duracao_s)
            dados = _extrair_json_texto(response.text or "{}")
            campos_uteis = [
                k for k, v in dados.items()
                if not k.startswith("_") and v is not None and str(v).strip() != ""
            ]
            logger.info("[IA %s] modelo=%s | campos extraídos: %s", etapa, modelo, campos_uteis)

            ultimo_dados = dados
            ultima_telemetria = telemetria

            if campos_uteis or idx == len(modelos) - 1:
                return dados, telemetria

            logger.warning(
                "[IA %s] modelo %s retornou todos os campos nulos; tentando fallback.",
                etapa,
                modelo,
            )
        except Exception as e:
            ultimo_erro = e
            logger.warning("[IA %s] falha no modelo %s (%s); tentando próximo fallback.", etapa, modelo, e)

    if ultimo_dados:
        return ultimo_dados, ultima_telemetria
    if ultimo_erro:
        raise ultimo_erro
    return {}, {}


def _obter_api_key() -> str:
    _carregar_env()
    chave = (
        os.getenv("GEMINI_API_KEY")
        or os.getenv("GOOGLE_API_KEY")
        or getattr(settings, "GEMINI_API_KEY", "")
        or ""
    ).strip()
    if not chave:
        raise ValueError("Chave de API não encontrada. Defina GEMINI_API_KEY no arquivo .env.")
    return chave


def _obter_genai_client() -> genai.Client:
    api_key = _obter_api_key()
    client = _GENAI_CLIENTS.get(api_key)
    if client is None:
        client = genai.Client(api_key=api_key)
        _GENAI_CLIENTS[api_key] = client
    return client


def _obter_maps_api_key() -> str:
    """Obtém a chave específica do Google Maps do .env/settings, com fallback para a chave da IA."""
    _carregar_env()
    chave_maps = (
        os.getenv("GOOGLE_MAPS_API_KEY")
        or os.getenv("MAPS_API_KEY")
        or getattr(settings, "GOOGLE_MAPS_API_KEY", "")
        or ""
    ).strip()
    if chave_maps:
        return chave_maps
    return _obter_api_key()


def _obter_nominatim_user_agent() -> str:
    """Obtém o User-Agent do Nominatim via .env/settings sem exigir domínio próprio."""
    _carregar_env()
    ua = (
        os.getenv("NOMINATIM_USER_AGENT")
        or getattr(settings, "NOMINATIM_USER_AGENT", "")
        or ""
    ).strip()
    return ua or "PlanejadorViagem/1.0 (sistema-local)"


def _registrar_telemetria_ia(modelo: str, response, duracao_s: float) -> dict:
    """Registra no log os dados de uso do modelo, tokens (incluindo pensamento) e tempo."""
    usage = getattr(response, "usage_metadata", None)
    tokens_entrada = getattr(usage, "prompt_token_count", None)
    tokens_pensamento = getattr(usage, "thoughts_token_count", None)
    tokens_saida = getattr(usage, "candidates_token_count", None)
    tokens_total = getattr(usage, "total_token_count", None)
    tokens_cached = getattr(usage, "cached_content_token_count", None)

    telemetria = {
        "modelo": modelo,
        "duracao_segundos": round(duracao_s, 2),
        "tokens_entrada": tokens_entrada,
        "tokens_pensamento": tokens_pensamento,
        "tokens_saida": tokens_saida,
        "tokens_total": tokens_total,
        "tokens_cached": tokens_cached,
    }

    logger.info(
        "[IA TELEMETRIA] modelo=%s | tempo=%.2fs | entrada=%s | pensamento=%s | saida=%s | total=%s | cached=%s",
        modelo, duracao_s, tokens_entrada, tokens_pensamento, tokens_saida, tokens_total, tokens_cached,
    )
    return telemetria


def _simplificar_nome_hotel(nome: str, cidade: str | None = None) -> str:
    """Remove sufixos comerciais comuns de OTAs para obter o nome comercial limpo no Google Maps."""
    limpo = re.sub(r"\s*[-–|]\s*.*$", "", nome).strip()
    limpo = re.sub(r"\(.*?\)", "", limpo).strip()

    sufixos = [
        r"\badults\s+only\b",
        r"\bsomente\s+adultos\b",
        r"\ball\s+inclusive\b",
        r"\bby\s+[\w\s]+$",
        r"\bresort\s*&\s*spa\b",
    ]
    for padrao in sufixos:
        limpo = re.sub(padrao, "", limpo, flags=re.IGNORECASE).strip()

    if cidade:
        cid_esc = re.escape(cidade.strip())
        limpo = re.sub(rf"\b{cid_esc}\b", "", limpo, flags=re.IGNORECASE).strip()

    limpo = re.sub(r"\s{2,}", " ", limpo).strip(" -–,")
    return limpo or nome.strip()


def _tokens_distintivos(texto_norm: str, tokens_cidade: set[str]) -> set[str]:
    return {
        t for t in texto_norm.split()
        if len(t) >= 3 and t not in STOPWORDS_HOTEL and t not in tokens_cidade
    }


def _buscar_hotel_no_banco(nome: str | None, nome_busca: str | None, cidade_nome: str | None):
    """
    Busca hotel igual ou altamente similar no cadastro local para reaproveitar endereço
    e dados estáveis sem gerar falsos positivos por palavras genéricas.
    """
    from viagens.models import HotelCadastro, normalizar_nome_hotel

    candidatos_norm: list[str] = []
    for bruto in [nome_busca, nome]:
        if bruto and bruto.strip():
            for variante in [_simplificar_nome_hotel(bruto.strip(), cidade_nome), bruto.strip()]:
                norm = normalizar_nome_hotel(variante)
                if norm and norm not in candidatos_norm:
                    candidatos_norm.append(norm)

    if not candidatos_norm:
        return None

    qs_base = HotelCadastro.objects.select_related("cidade").exclude(endereco="")
    qs_cidade = qs_base.filter(cidade__nome__icontains=cidade_nome.strip()) if cidade_nome else qs_base

    # 1. Correspondência exata (priorizando mesma cidade)
    for norm in candidatos_norm:
        hotel = qs_cidade.filter(nome_normalizado=norm).first() or qs_base.filter(nome_normalizado=norm).first()
        if hotel:
            return hotel

    # 2. Correspondência por similaridade forte e tokens distintivos (restrita à mesma cidade quando informada)
    tokens_cidade = set(normalizar_nome_hotel(cidade_nome).split()) if cidade_nome else set()
    candidatos_banco = list(qs_cidade)
    if not candidatos_banco:
        return None

    melhor_hotel = None
    melhor_pontuacao = 0.0

    for hotel in candidatos_banco:
        h_norm = hotel.nome_normalizado
        if not h_norm:
            continue
        h_tokens = _tokens_distintivos(h_norm, tokens_cidade)

        for norm in candidatos_norm:
            q_tokens = _tokens_distintivos(norm, tokens_cidade)

            # Se nenhum dos lados tem tokens distintivos (ex.: apenas "Hotel Praia"), não casa
            if not q_tokens or not h_tokens:
                continue

            intersecao = q_tokens & h_tokens
            if not intersecao:
                continue

            uniao = q_tokens | h_tokens
            jaccard = len(intersecao) / len(uniao)
            ratio = difflib.SequenceMatcher(None, norm, h_norm).ratio()

            # Caso A: nomes quase idênticos em tokens distintivos (ex.: "kembali" == "kembali")
            if q_tokens == h_tokens and any(len(t) >= 4 for t in intersecao):
                pontuacao = max(ratio, 0.95)
            # Caso B: alta sobreposição de múltiplos tokens distintivos ou alta similaridade textual
            elif (len(intersecao) >= 2 and jaccard >= 0.6) or (jaccard >= 0.65 and ratio >= 0.78):
                pontuacao = (jaccard + ratio) / 2.0
            else:
                continue

            if pontuacao > melhor_pontuacao:
                melhor_pontuacao = pontuacao
                melhor_hotel = hotel

    return melhor_hotel


def _buscar_endereco_nominatim(
    nome: str | None,
    nome_busca: str | None,
    cidade: str | None,
    uf: str | None,
) -> str | None:
    """Consulta o OpenStreetMap (Nominatim) respeitando limite de 1 req/s."""
    candidatos: list[str] = []
    for bruto in [nome_busca, nome]:
        if bruto and bruto.strip():
            limpo = _simplificar_nome_hotel(bruto.strip(), cidade)
            for item in [limpo, bruto.strip()]:
                if item and item not in candidatos:
                    candidatos.append(item)

    if not candidatos:
        return None

    local = ", ".join(p.strip() for p in [cidade, uf, "Brasil"] if p and p.strip())
    consultas = [f"{c}, {local}" if local else c for c in candidatos]
    user_agent = _obter_nominatim_user_agent()

    for idx, consulta in enumerate(consultas):
        if idx > 0:
            time.sleep(1.0)
        params = urllib.parse.urlencode({
            "q": consulta,
            "format": "json",
            "limit": 1,
            "addressdetails": 0,
        })
        url = f"https://nominatim.openstreetmap.org/search?{params}"
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": user_agent,
                "Accept-Language": "pt-BR,pt;q=0.9",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=6) as resp:
                resultados = json.loads(resp.read().decode("utf-8"))
            if resultados:
                display_name = (resultados[0].get("display_name") or "").strip()
                if display_name:
                    logger.info("[IA ENDERECO] encontrado via OpenStreetMap com '%s': %s", consulta, display_name)
                    return display_name
        except Exception as e:
            logger.warning("[IA ENDERECO] erro no OpenStreetMap para '%s': %s", consulta, e)

    return None


def _consultar_places_textsearch(consulta: str, api_key: str) -> str | None:
    """Consulta o endpoint Places API (New) via POST solicitando apenas o endereço formatado."""
    url = "https://places.googleapis.com/v1/places:searchText"
    corpo = json.dumps({
        "textQuery": consulta,
        "languageCode": "pt-BR",
        "maxResultCount": 1,
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=corpo,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-Goog-Api-Key": api_key,
            "X-Goog-FieldMask": "places.formattedAddress",
            "User-Agent": "PlanejadorViagem/1.0",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detalhe = e.read().decode("utf-8", errors="ignore")
        logger.warning("[IA ENDERECO] HTTP %s para '%s': %s", e.code, consulta, detalhe)
        return None

    lugares = payload.get("places") or []
    if lugares:
        return (lugares[0].get("formattedAddress") or "").strip() or None

    return None


def _buscar_endereco_por_nome(
    nome: str | None,
    nome_busca: str | None,
    cidade: str | None,
    uf: str | None,
) -> str | None:
    """Pesquisa o endereço do hotel na Places API (New) e retorna na primeira instância encontrada."""
    api_key = _obter_maps_api_key()
    if not api_key:
        logger.warning("[IA ENDERECO] Nenhuma chave de API encontrada para consulta de endereço.")
        return None

    candidatos_nome: list[str] = []
    for bruto in [nome_busca, nome]:
        if bruto and bruto.strip():
            b = bruto.strip()
            simplificado = _simplificar_nome_hotel(b, cidade)
            if simplificado and simplificado not in candidatos_nome:
                candidatos_nome.append(simplificado)
            if b not in candidatos_nome:
                candidatos_nome.append(b)

    if not candidatos_nome:
        return None

    local = ", ".join(p.strip() for p in [cidade, uf] if p and p.strip())

    consultas: list[str] = []
    for n in candidatos_nome:
        if local:
            q_com_local = f"{n}, {local}"
            if q_com_local not in consultas:
                consultas.append(q_com_local)
        if n not in consultas:
            consultas.append(n)

    for consulta in consultas:
        try:
            endereco = _consultar_places_textsearch(consulta, api_key)
            if endereco:
                logger.info("[IA ENDERECO] encontrado (1ª ocorrência) com '%s': %s", consulta, endereco)
                return endereco
        except Exception as e:
            logger.warning("[IA ENDERECO] erro ao consultar '%s': %s", consulta, e)

    logger.info("[IA ENDERECO] nenhum endereço encontrado nas tentativas: %s", consultas)
    return None


def _formatar_campos_existentes(campos_existentes: dict | None) -> str:
    if not campos_existentes:
        return "Nenhum campo preenchido previamente. Extraia todos os campos relevantes."
    preenchidos = {
        k: v for k, v in campos_existentes.items()
        if v is not None and str(v).strip() != ""
    }
    if not preenchidos:
        return "Nenhum campo preenchido previamente. Extraia todos os campos relevantes."
    linhas = [f"- {k}: {v}" for k, v in preenchidos.items()]
    return (
        "Os campos abaixo JÁ estão preenchidos pelo usuário; NÃO gaste esforço neles e retorne null para eles, "
        "focando apenas nos campos que ainda estão vazios:\n" + "\n".join(linhas)
    )


def _schema_hospedagem() -> types.Schema:
    return types.Schema(
        type=types.Type.OBJECT,
        properties={
            "nome": types.Schema(type=types.Type.STRING, nullable=True),
            "nome_busca": types.Schema(type=types.Type.STRING, nullable=True),
            "cidade_nome": types.Schema(type=types.Type.STRING, nullable=True),
            "estado_uf": types.Schema(type=types.Type.STRING, nullable=True),
            "endereco": types.Schema(type=types.Type.STRING, nullable=True),
            "data_checkin": types.Schema(type=types.Type.STRING, nullable=True),
            "valor_diaria": types.Schema(type=types.Type.NUMBER, nullable=True),
            "quantidade_diarias": types.Schema(type=types.Type.INTEGER, nullable=True),
            "taxa_limpeza_ou_servico": types.Schema(type=types.Type.NUMBER, nullable=True),
            "regime_alimentacao": types.Schema(
                type=types.Type.STRING,
                enum=["NENHUM", "CAFE_MANHA", "MEIA_PENSAO", "PENSAO_COMPLETA", "ALL_INCLUSIVE"],
                nullable=True,
            ),
            "avaliacao_publica": types.Schema(type=types.Type.NUMBER, nullable=True),
            "observacoes": types.Schema(type=types.Type.STRING, nullable=True),
        },
    )


def _schema_deslocamento() -> types.Schema:
    return types.Schema(
        type=types.Type.OBJECT,
        properties={
            "meio_transporte": types.Schema(
                type=types.Type.STRING,
                enum=["AVIAO", "ONIBUS", "CARRO_PROPRIO", "CARRO_ALUGADO"],
                nullable=True,
            ),
            "cidade_origem_nome": types.Schema(type=types.Type.STRING, nullable=True),
            "cidade_origem_uf": types.Schema(type=types.Type.STRING, nullable=True),
            "cidade_destino_nome": types.Schema(type=types.Type.STRING, nullable=True),
            "cidade_destino_uf": types.Schema(type=types.Type.STRING, nullable=True),
            "aeroporto_origem_iata": types.Schema(type=types.Type.STRING, nullable=True),
            "aeroporto_destino_iata": types.Schema(type=types.Type.STRING, nullable=True),
            "companhia_ou_descricao": types.Schema(type=types.Type.STRING, nullable=True),
            "data_hora_saida": types.Schema(type=types.Type.STRING, nullable=True),
            "data_hora_chegada": types.Schema(type=types.Type.STRING, nullable=True),
            "valor_passagem_unitaria": types.Schema(type=types.Type.NUMBER, nullable=True),
            "taxas_extras": types.Schema(type=types.Type.NUMBER, nullable=True),
            "observacoes": types.Schema(type=types.Type.STRING, nullable=True),
        },
    )


def _montar_prompt_hospedagem(campos_existentes: dict | None = None) -> str:
    hoje = datetime.date.today()
    hoje_str = hoje.isoformat()
    proximo_ano = hoje.year + 1
    bloco_existentes = _formatar_campos_existentes(campos_existentes)

    return f"""
Analise este print de busca, oferta ou resumo de compra/checkout de hospedagem e extraia os dados para o formulário do sistema.
Data de referência de hoje: {hoje_str} (ano atual: {hoje.year}, próximo ano: {proximo_ano}).

IMPORTANTE: O print pode ser PARCIAL (por exemplo, mostrar apenas o resumo de datas, regime de alimentação e valores da compra, sem mostrar o nome do hotel ou a cidade). Nesses casos, extraia normalmente TODOS os campos visíveis (datas, diárias, valores, taxas, regime, observações) e retorne null apenas para os campos que realmente não aparecem na imagem.

{bloco_existentes}

Regras obrigatórias:
1. "nome": nome do hotel/acomodação conforme exibido no anúncio (ex: "Kembali Hotel Porto de Galinhas Adults Only"). Se não estiver visível na imagem, retorne null.
2. "nome_busca": nome comercial curto e limpo como o hotel é cadastrado no Google Maps, removendo sufixos promocionais, público-alvo ou nome da praia/cidade repetida (ex: "Kembali Hotel"). Se não houver nome do hotel, retorne null.
3. "data_checkin": mesmo que a data esteja cortada ou abreviada (ex: "Qua. 14 ab..." ou "Segunda-feira, 5 de abril de 2027"), identifique o dia, mês e ano no formato YYYY-MM-DD (ex: "2027-04-05"). Se o ano não aparecer, infira a próxima data futura igual ou posterior a {hoje_str}. Retorne null apenas se não houver nenhuma pista de data.
4. "quantidade_diarias": extraia o número de noites/diárias (ex: "11 diárias" ou "10 NOITES" -> 11 ou 10). Se houver check-in e check-out completos, calcule a diferença em noites.
5. "valor_diaria" e "taxa_limpeza_ou_servico": observe como os valores são apresentados na imagem:
  - Se "Taxas e impostos" ou "Taxa de limpeza/serviço" aparecerem separados (ex.: "1 quarto e 11 diárias: R$ 2.829,37" e "Taxas e impostos: R$ 141,46"), preencha "taxa_limpeza_ou_servico" com esse valor (ex.: 141.46) e calcule "valor_diaria" dividindo o subtotal das diárias pelo número de diárias (ex.: 2829.37 / 11 = 257.22).
  - Se houver um valor menor destacado especificamente como preço no PIX e um valor maior (riscado ou cheio), use o valor cheio/sem desconto Pix como base e registre o preço no PIX em "observacoes".
  - Se o desconto for promocional/campanha (ex.: Black Friday, oferta relâmpago, cupom) e NÃO for exclusivo no Pix, use o preço atual da oferta e registre o valor riscado em "observacoes".
  - Se houver apenas o valor total de N noites sem taxas separadas, divida o total pelo número de noites para obter "valor_diaria".
6. Em "observacoes", registre sempre detalhes complementares relevantes (ex.: preço no Pix, valor original riscado, cashback/Tripcash, política de cancelamento "Não reembolsável", tipo de quarto, valor total do pacote).
7. "endereco": se o endereço estiver visível na imagem OU se você conhecer o endereço real e exato do hotel com alta segurança, preencha aqui; se não estiver visível e você não tiver certeza absoluta, retorne null (não invente).
8. "regime_alimentacao": mapeie para "NENHUM", "CAFE_MANHA", "MEIA_PENSAO", "PENSAO_COMPLETA" ou "ALL_INCLUSIVE".
9. "avaliacao_publica": se houver nota numérica na escala 0-10 (ex: 9.4), use esse valor; se houver apenas estrelas, converta de forma proporcional ou retorne null.
10. "cidade_nome" e "estado_uf": ex: cidade_nome="Porto de Galinhas" ou "Ipojuca", estado_uf="PE".
"""


def _extrair_json_texto(texto: str) -> dict:
    limpo = (texto or "").strip()
    if not limpo:
        return {}
    try:
        return json.loads(limpo)
    except json.JSONDecodeError:
        pass
    limpo = re.sub(r"^```(?:json)?\s*", "", limpo, flags=re.IGNORECASE)
    limpo = re.sub(r"\s*```$", "", limpo)
    inicio = limpo.find("{")
    fim = limpo.rfind("}")
    if inicio != -1 and fim != -1 and fim >= inicio:
        limpo = limpo[inicio : fim + 1]
    return json.loads(limpo)


def _resolver_cidade_id(nome: str | None, uf: str | None) -> int | None:
    from lugares.models import Cidade

    nome_limpo = (nome or "").strip()
    uf_limpa = (uf or "").strip()
    if not nome_limpo:
        return None

    qs = Cidade.objects.filter(nome__icontains=nome_limpo)
    if uf_limpa:
        qs_uf = qs.filter(estado__iexact=uf_limpa)
        if qs_uf.exists():
            qs = qs_uf
    cidade = qs.first()
    return cidade.id if cidade else None


def _resolver_aeroporto_id(iata: str | None) -> int | None:
    from lugares.models import Aeroporto

    codigo = (iata or "").strip().upper()
    if not codigo:
        return None

    obj = Aeroporto.objects.filter(codigo_iata__iexact=codigo).first()
    return obj.id if obj else None


def extrair_hospedagem_de_imagem(
    imagem_bytes: bytes,
    mime_type: str = "image/png",
    campos_existentes: dict | None = None,
) -> dict:
    client = _obter_genai_client()
    prompt = _montar_prompt_hospedagem(campos_existentes=campos_existentes)
    part_img = types.Part.from_bytes(data=imagem_bytes, mime_type=mime_type)

    dados, telemetria = _gerar_json_com_fallback(
        client=client,
        contents=[part_img, prompt],
        schema=_schema_hospedagem(),
        etapa="HOSPEDAGEM",
    )

    nome_ref = dados.get("nome") or (campos_existentes or {}).get("nome")
    nome_busca_ref = dados.get("nome_busca")
    cidade_ref = dados.get("cidade_nome") or (campos_existentes or {}).get("cidade_nome")
    uf_ref = dados.get("estado_uf") or (campos_existentes or {}).get("estado_uf")

    ja_tem_endereco_form = bool(campos_existentes and str(campos_existentes.get("endereco") or "").strip())
    endereco_ia = (dados.get("endereco") or "").strip()

    # 1. Verifica cadastro local do hotel no banco antes de gastar API externa de mapa
    hotel_banco = None
    if not ja_tem_endereco_form:
        try:
            hotel_banco = _buscar_hotel_no_banco(nome_ref, nome_busca_ref, cidade_ref)
        except Exception as e:
            logger.warning("[IA ENDERECO] erro ao consultar cadastro de hotéis no banco: %s", e)

    if hotel_banco and hotel_banco.endereco:
        dados["endereco"] = hotel_banco.endereco
        if not dados.get("avaliacao_publica") and hotel_banco.avaliacao_publica is not None:
            dados["avaliacao_publica"] = float(hotel_banco.avaliacao_publica)
        if not dados.get("regime_alimentacao") and hotel_banco.regime_alimentacao:
            dados["regime_alimentacao"] = hotel_banco.regime_alimentacao
        if not cidade_ref and hotel_banco.cidade:
            dados["cidade_nome"] = hotel_banco.cidade.nome
            uf_ref = hotel_banco.cidade.estado
        logger.info("[IA ENDERECO] encontrado no cadastro de hotéis ('%s'): %s", hotel_banco.nome, dados["endereco"])
    elif endereco_ia:
        dados["endereco"] = endereco_ia
        logger.info("[IA ENDERECO] obtido via IA: %s", endereco_ia)
    elif ja_tem_endereco_form:
        logger.info("[IA ENDERECO] já preenchido no formulário; consultas externas dispensadas.")
    else:
        endereco_osm = _buscar_endereco_nominatim(nome_ref, nome_busca_ref, cidade_ref, uf_ref)
        if endereco_osm:
            dados["endereco"] = endereco_osm
        else:
            endereco_places = _buscar_endereco_por_nome(nome_ref, nome_busca_ref, cidade_ref, uf_ref)
            if endereco_places:
                dados["endereco"] = endereco_places

    dados["cidade_id"] = _resolver_cidade_id(dados.get("cidade_nome"), uf_ref)
    dados["_telemetria"] = telemetria
    return dados


def _montar_prompt_deslocamento(campos_existentes: dict | None = None) -> str:
    hoje = datetime.date.today()
    hoje_str = hoje.isoformat()
    bloco_existentes = _formatar_campos_existentes(campos_existentes)

    return f"""
Analise este print de busca/itinerário de deslocamento (especialmente voo/passagem aérea) e extraia os dados do trajeto principal (origem inicial ao destino final, sem registrar pernas de escala separadas).
Data de referência de hoje: {hoje_str}.

{bloco_existentes}

Regras obrigatórias:
1. "meio_transporte": use "AVIAO", "ONIBUS", "CARRO_PROPRIO" ou "CARRO_ALUGADO".
2. "cidade_origem_nome", "cidade_origem_uf", "cidade_destino_nome", "cidade_destino_uf": identifique a cidade de origem inicial e a cidade de destino final. Se houver conexão/parada intermediária, mencione apenas na descrição.
3. "aeroporto_origem_iata" e "aeroporto_destino_iata": códigos IATA de 3 letras em maiúsculo quando visíveis ou conhecidos (ex: "REC", "LDB").
4. "data_hora_saida" e "data_hora_chegada": formato ISO local "YYYY-MM-DDTHH:MM". Atenção a "+1" na chegada (indica dia seguinte).
5. "companhia_ou_descricao": companhia aérea, código(s) de voo e resumo do trajeto (ex: "LATAM - LA-3677 / JJ-4562 (REC -> GRU -> LDB, 1 parada)").
6. "valor_passagem_unitaria": valor por pessoa; se não houver preço visível na imagem, retorne null.
  - Se houver valor menor exclusivo no PIX e valor maior cheio/riscado, use o valor cheio como base e registre o PIX em "observacoes".
  - Se o desconto for promocional/campanha não exclusivo no Pix, use o preço atual da oferta e registre o original em "observacoes".
  - Se o valor exibido for o total para múltiplos passageiros, divida pelo número de passageiros correspondente e registre o total em "observacoes".
7. "taxas_extras": taxas/bagagem se visíveis separadamente; caso contrário, retorne null.
8. "observacoes": detalhes complementares relevantes da oferta/voo.
"""


def extrair_deslocamento_de_imagem(
    imagem_bytes: bytes,
    mime_type: str = "image/jpeg",
    campos_existentes: dict | None = None,
) -> dict:
    client = _obter_genai_client()
    prompt = _montar_prompt_deslocamento(campos_existentes=campos_existentes)
    part_img = types.Part.from_bytes(data=imagem_bytes, mime_type=mime_type)

    dados, telemetria = _gerar_json_com_fallback(
        client=client,
        contents=[part_img, prompt],
        schema=_schema_deslocamento(),
        etapa="DESLOCAMENTO",
    )

    dados["origem_cidade_id"] = _resolver_cidade_id(
        dados.get("cidade_origem_nome"), dados.get("cidade_origem_uf")
    )
    dados["destino_cidade_id"] = _resolver_cidade_id(
        dados.get("cidade_destino_nome"), dados.get("cidade_destino_uf")
    )
    dados["origem_aeroporto_id"] = _resolver_aeroporto_id(dados.get("aeroporto_origem_iata"))
    dados["destino_aeroporto_id"] = _resolver_aeroporto_id(dados.get("aeroporto_destino_iata"))
    dados["_telemetria"] = telemetria
    return dados
