import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path


def carregar_env():
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.is_file():
        return
    for linha in env_path.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        k, v = linha.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


def consultar_places(consulta: str, api_key: str) -> dict:
    url = "https://places.googleapis.com/v1/places:searchText"
    corpo = json.dumps({
        "textQuery": consulta,
        "languageCode": "pt-BR",
        "maxResultCount": 2,
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=corpo,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-Goog-Api-Key": api_key,
            "X-Goog-FieldMask": "places.displayName,places.formattedAddress",
        },
    )

    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            dt = time.perf_counter() - t0
            return {
                "ok": True,
                "status": resp.status,
                "tempo_s": round(dt, 2),
                "data": json.loads(resp.read().decode("utf-8")),
            }
    except urllib.error.HTTPError as e:
        dt = time.perf_counter() - t0
        return {
            "ok": False,
            "status": e.code,
            "tempo_s": round(dt, 2),
            "erro": e.read().decode("utf-8", errors="ignore"),
        }
    except Exception as e:
        dt = time.perf_counter() - t0
        return {
            "ok": False,
            "status": None,
            "tempo_s": round(dt, 2),
            "erro": f"{type(e).__name__}: {e}",
        }


def testar_vetor_kembali():
    carregar_env()
    api_key = (
        os.getenv("GOOGLE_MAPS_API_KEY")
        or os.getenv("MAPS_API_KEY")
        or os.getenv("GEMINI_API_KEY")
        or os.getenv("GOOGLE_API_KEY")
        or ""
    ).strip()

    if not api_key:
        print("ERRO: Nenhuma chave encontrada no .env")
        return

    vetor_consultas = [
        "Kembali Hotel, Porto de Galinhas, PE",
        "Kembali Hotel Porto de Galinhas",
        "Kembali Hotel",
        "Kembali Hotel Porto de Galinhas Adults Only, Porto de Galinhas, PE",
        "Kembali Hotel Porto de Galinhas Adults Only",
    ]

    for i, consulta in enumerate(vetor_consultas, start=1):
        print(f"\n[{i}/{len(vetor_consultas)}] Consultando: '{consulta}'")
        res = consultar_places(consulta, api_key)
        if res["ok"]:
            lugares = res["data"].get("places") or []
            print(f"  -> HTTP {res['status']} em {res['tempo_s']}s | {len(lugares)} resultado(s)")
            for idx, lugar in enumerate(lugares, start=1):
                nome = ((lugar.get("displayName") or {}).get("text")) or ""
                end = lugar.get("formattedAddress") or ""
                print(f"     {idx}) {nome} | {end}")
        else:
            print(f"  -> FALHA em {res['tempo_s']}s (status={res['status']}): {res['erro']}")


if __name__ == "__main__":
    testar_vetor_kembali()
