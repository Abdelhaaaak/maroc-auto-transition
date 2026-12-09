"""
Volet 2 — Étape 1 : catalogue des prix des voitures neuves au Maroc (wandaloo.com).

Niveau 1 (ce script) : pour chaque marque, la liste de ses modèles avec
    fourchette de prix, motorisations proposées, puissance fiscale, puissance (ch), nb de versions.

Usage :
    python src/scrape_prix_neuf.py                 # toutes les marques
    python src/scrape_prix_neuf.py dacia byd       # seulement certaines marques (test)
    python src/scrape_prix_neuf.py --fichier page.html   # tester le parseur sur une page enregistrée

Sortie : data/raw/wandaloo_modeles_AAAA-MM-JJ.csv

Bonnes pratiques : 1 requête toutes les 2 secondes, usage personnel/non commercial,
source citée (« Prix catalogue wandaloo.com »).
"""
from __future__ import annotations

import re
import sys
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
BASE = "https://www.wandaloo.com/neuf/"
PAUSE_S = 2.0
HEADERS = {
    "User-Agent": "Mozilla/5.0 (projet data personnel maroc-auto-transition; contact: github.com/Abdelhaaaak)",
    "Accept-Language": "fr-FR,fr;q=0.9",
}

# Normalisation des motorisations affichées sur le site
ENERGIES = {
    "electrique": "Électrique",
    "électrique": "Électrique",
    "hybride rechargeable": "Hybride rechargeable",
    "phev": "Hybride rechargeable",
    "hybride": "Hybride",
    "diesel mhev": "Diesel",       # micro-hybride = thermique
    "essence mhev": "Essence",
    "diesel": "Diesel",
    "essence": "Essence",
    "gpl": "GPL",
}


# ---------------------------------------------------------------- utilitaires
def to_int(txt: str) -> int | None:
    """'132.000' -> 132000"""
    chiffres = re.sub(r"[^\d]", "", txt or "")
    return int(chiffres) if chiffres else None


def parse_prix(txt: str) -> tuple[int | None, int | None]:
    """'132.000 - 173.000 DH *' -> (132000, 173000) ; '215.000 DH *' -> (215000, 215000)"""
    nums = [to_int(x) for x in re.findall(r"\d[\d.\s]*\d|\d", txt.split("DH")[0])]
    nums = [n for n in nums if n and n > 10_000]
    if not nums:
        return None, None
    return min(nums), max(nums)


def normaliser_energies(txt: str) -> list[str]:
    """'Diesel - Essence' -> ['Diesel', 'Essence']"""
    out = []
    for morceau in re.split(r"\s*[-/,]\s*", txt or ""):
        m = morceau.strip().lower()
        if not m:
            continue
        # on teste les libellés les plus longs d'abord (« hybride rechargeable » avant « hybride »)
        for cle in sorted(ENERGIES, key=len, reverse=True):
            if cle in m:
                out.append(ENERGIES[cle])
                break
        else:
            out.append(morceau.strip().capitalize())
    return sorted(set(out))


def lister_marques(html: str) -> list[str]:
    slugs = re.findall(r"https://www\.wandaloo\.com/neuf/([a-z0-9\-]+)/\"", html)
    return sorted(set(slugs))


def parser_page_marque(html: str, marque_slug: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    bloc = soup.select_one("#modele-list")
    if bloc is None:
        return []
    lignes = []
    for li in bloc.select("ul.items > li"):
        a = li.select_one("h3 a")
        if a is None:
            continue
        prix_min, prix_max = parse_prix(li.select_one("p.prix").get_text(" ", strip=True) if li.select_one("p.prix") else "")
        details = [x.get_text(" ", strip=True) for x in li.select("ul.detail li")]
        energies = normaliser_energies(details[0]) if details else []
        cv = details[1] if len(details) > 1 else None
        ch = details[2] if len(details) > 2 else None
        stats = {s.get_text(" ", strip=True).split()[-1]: to_int(s.select_one("span").get_text())
                 for s in li.select("ul.stats li") if s.select_one("span")}
        lignes.append({
            "marque_slug": marque_slug,
            "modele": a.get_text(" ", strip=True),
            "url_modele": a.get("href"),
            "prix_min_dh": prix_min,
            "prix_max_dh": prix_max,
            "prix_milieu_dh": round((prix_min + prix_max) / 2) if prix_min and prix_max else None,
            "energies": " | ".join(energies),
            "nb_energies": len(energies),
            "energie_unique": energies[0] if len(energies) == 1 else "Mixte",
            "est_electrifie": "Oui" if any(e in ("Électrique", "Hybride", "Hybride rechargeable") for e in energies) else "Non",
            "puissance_fiscale": cv,
            "puissance_ch": ch,
            "nb_versions": stats.get("versions"),
            "date_extraction": date.today().isoformat(),
        })
    return lignes


# ---------------------------------------------------------------- collecte
def get(session: requests.Session, url: str) -> str | None:
    try:
        r = session.get(url, headers=HEADERS, timeout=30)
        if r.status_code != 200:
            print(f"   ⚠️ {r.status_code} sur {url}")
            return None
        return r.text
    except requests.RequestException as e:
        print(f"   ⚠️ erreur réseau sur {url} : {e}")
        return None
    finally:
        time.sleep(PAUSE_S)


def main(args: list[str]) -> None:
    if args[:1] == ["--fichier"]:  # mode test hors-ligne
        html = Path(args[1]).read_text(encoding="utf-8", errors="ignore")
        df = pd.DataFrame(parser_page_marque(html, "test"))
        print(df[["modele", "prix_min_dh", "prix_max_dh", "energies", "nb_versions"]].to_string(index=False))
        print(f"\n{len(lister_marques(html))} marques détectées dans la page.")
        return

    session = requests.Session()
    if args:
        marques = args
    else:
        accueil = get(session, BASE + "dacia/")  # la page d'une marque contient la liste de toutes les marques
        if not accueil:
            sys.exit("❌ Impossible de charger la liste des marques.")
        marques = lister_marques(accueil)
    print(f"🔎 {len(marques)} marques à parcourir (≈ {len(marques) * PAUSE_S / 60:.0f} min)")

    toutes = []
    for i, m in enumerate(marques, 1):
        html = get(session, f"{BASE}{m}/")
        lignes = parser_page_marque(html, m) if html else []
        toutes += lignes
        print(f"   [{i:>2}/{len(marques)}] {m:<14} {len(lignes):>3} modèles")

    df = pd.DataFrame(toutes)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    out = RAW_DIR / f"wandaloo_modeles_{date.today().isoformat()}.csv"
    df.to_csv(out, index=False, encoding="utf-8-sig")
    print(f"\n✅ {len(df)} modèles → {out.relative_to(ROOT)}")
    if not df.empty:
        print(df.groupby("energie_unique")["prix_milieu_dh"].agg(["count", "median"]).round(0).to_string())


if __name__ == "__main__":
    main(sys.argv[1:])
