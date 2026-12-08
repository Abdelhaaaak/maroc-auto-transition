"""
Étape 1 — Collecte des bornes de recharge au Maroc via l'API OpenChargeMap.

Usage :
    python src/fetch_bornes.py

Prérequis : une clé API gratuite dans le fichier .env (voir .env.example).
Sortie    : data/raw/ocm_maroc_AAAA-MM-JJ.json  (réponse brute, non modifiée)
"""
from __future__ import annotations

import json
import os
import sys
from datetime import date
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
API_URL = "https://api.openchargemap.io/v3/poi/"


def fetch(api_key: str) -> list[dict]:
    params = {
        "output": "json",
        "countrycode": "MA",
        "maxresults": 5000,   # largement au-dessus du nombre de bornes au Maroc
        "compact": "false",   # objets complets (opérateur, statut, connecteurs…)
        "verbose": "false",
    }
    headers = {"X-API-Key": api_key, "User-Agent": "maroc-auto-transition/1.0"}
    r = requests.get(API_URL, params=params, headers=headers, timeout=60)
    r.raise_for_status()
    data = r.json()
    if not isinstance(data, list):
        raise ValueError(f"Réponse inattendue de l'API : {str(data)[:200]}")
    return data


def main() -> None:
    load_dotenv(ROOT / ".env")
    api_key = os.getenv("OCM_API_KEY")
    if not api_key or api_key == "colle_ta_cle_ici":
        sys.exit("❌ OCM_API_KEY manquante : copie .env.example en .env et colle ta clé.")

    data = fetch(api_key)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    out = RAW_DIR / f"ocm_maroc_{date.today().isoformat()}.json"
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✅ {len(data)} sites de recharge récupérés → {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
