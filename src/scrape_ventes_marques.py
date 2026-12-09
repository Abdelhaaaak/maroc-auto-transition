"""
Volet 2 — Étape 2 : ventes de voitures neuves au Maroc (source AIVAM, publiée sur moteur.ma).

Pour chaque année, la PAGE ANNUELLE donne :
    - le total du marché mois par mois (VP / VUL), caché dans le code du graphique
    - le classement annuel des marques (top 20)
    - la répartition par motorisation (quand l'AIVAM la publie)
Pour chaque mois, la PAGE MENSUELLE donne le classement des marques du mois (top 15).
Si une page mensuelle n'existe pas, le site redirige vers la page annuelle : on la détecte et on l'ignore.

Usage :
    python src/scrape_ventes_marques.py                 # 2016 → année en cours
    python src/scrape_ventes_marques.py 2025 2026       # certaines années
    python src/scrape_ventes_marques.py --fichier page.html   # tester le parseur sur une page enregistrée

Sorties (data/raw/) :
    ventes_marche_mensuel.csv      annee, mois, ventes_vp, ventes_vul, ventes_total
    ventes_marques_mensuel.csv     annee, mois, rang, marque, VP, VUL, total, évolution, part (+ « Autres marques »)
    ventes_marques_annuel.csv      annee, rang, marque, VP, VUL, total, évolution, part
    ventes_motorisations.csv       annee, mois (vide = année entière), motorisation, ventes, part_pct
"""
from __future__ import annotations

import json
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
BASE = "https://moteur.ma/fr/statistiques-ventes-automobiles-maroc/"
PAUSE_S = 2.0
HEADERS = {
    "User-Agent": "Mozilla/5.0 (projet data personnel maroc-auto-transition; contact: github.com/Abdelhaaaak)",
    "Accept-Language": "fr-FR,fr;q=0.9",
}


# ---------------------------------------------------------------- utilitaires
def to_int(txt) -> int | None:
    s = str(txt).strip()
    if s in ("-", "–", "—"):
        return 0
    if not re.fullmatch(r"[\d\s  .]+", s):
        return None
    chiffres = re.sub(r"\D", "", s)
    return int(chiffres) if chiffres else None


def to_pct(txt) -> float | None:
    m = re.search(r"[-+−]?\s*\d+(?:[.,]\d+)?", str(txt).replace("‎", ""))
    if not m:
        return None
    return float(m.group().replace(",", ".").replace("−", "-").replace(" ", ""))


def type_de_page(soup: BeautifulSoup) -> str:
    """'annuelle' ou 'mensuelle', d'après l'adresse canonique (…/2018/ vs …/2018/09/)."""
    can = soup.find("link", rel="canonical")
    href = (can.get("href") if can else "") or ""
    dernier = [p for p in href.rstrip("/").split("/") if p][-1] if href else ""
    return "annuelle" if re.fullmatch(r"\d{4}", dernier) else "mensuelle"


# ---------------------------------------------------------------- parseurs
def lire_classement(soup: BeautifulSoup) -> pd.DataFrame:
    """1er tableau dont l'en-tête contient « Marque »."""
    for table in soup.find_all("table"):
        lignes = table.find_all("tr")
        if not lignes:
            continue
        entetes = [c.get_text(" ", strip=True).lower() for c in lignes[0].find_all(["th", "td"])]
        if not any(e == "marque" for e in entetes):
            continue
        idx = {nom: i for i, e in enumerate(entetes)
               for nom in ("marque", "vp", "vul", "total", "évol", "part") if e.startswith(nom)}
        data = []
        for tr in lignes[1:]:
            cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
            if len(cells) < len(entetes):
                continue
            data.append({
                "rang": len(data) + 1,
                "marque": cells[idx["marque"]],
                "ventes_vp": to_int(cells[idx["vp"]]) if "vp" in idx else None,
                "ventes_vul": to_int(cells[idx["vul"]]) if "vul" in idx else None,
                "ventes_total": to_int(cells[idx["total"]]) if "total" in idx else None,
                "evolution_pct": to_pct(cells[idx["évol"]]) if "évol" in idx else None,
                "part_marche_pct": to_pct(cells[idx["part"]]) if "part" in idx else None,
            })
        return pd.DataFrame(data)
    return pd.DataFrame()


def lire_marche_mensuel(html: str) -> pd.DataFrame:
    """Données du graphique : const S = [{"month":1,"vp":12821,"vu":806}, …]"""
    m = re.search(r"const\s+S\s*=\s*(\[.*?\])\s*,\s*J\s*=", html, flags=re.S)
    if not m:
        return pd.DataFrame()
    try:
        data = json.loads(m.group(1))
    except json.JSONDecodeError:
        return pd.DataFrame()
    df = pd.DataFrame(data).rename(columns={"month": "mois", "vp": "ventes_vp", "vu": "ventes_vul"})
    df["ventes_total"] = df["ventes_vp"].fillna(0) + df["ventes_vul"].fillna(0)
    return df


def lire_motorisations(soup: BeautifulSoup) -> pd.DataFrame:
    """Section « Motorisations en … » : suite de couples (libellé, nombre[, %])."""
    titre = soup.find(lambda t: t.name in ("h2", "h3") and "motorisation" in t.get_text().lower())
    if titre is None:
        return pd.DataFrame()
    lignes = []
    for el in titre.find_all_next(string=True):
        parent = el.parent
        if parent.name in ("h2", "h3") and parent is not titre:
            break  # section suivante
        if parent.name in ("script", "style"):
            continue
        t = el.strip()
        if t:
            lignes.append(t)
    data, i = [], 0
    while i < len(lignes):
        lab = lignes[i]
        val = to_int(lignes[i + 1]) if i + 1 < len(lignes) else None
        if val is not None and to_int(lab) is None and "%" not in lab and len(lab) < 60:
            part = to_pct(lignes[i + 2]) if i + 2 < len(lignes) and "%" in lignes[i + 2] else None
            data.append({"motorisation": lab, "ventes": val, "part_pct": part})
            i += 3 if part is not None else 2
        else:
            i += 1
    return pd.DataFrame(data)


# ---------------------------------------------------------------- collecte
def get(session: requests.Session, url: str) -> str | None:
    try:
        r = session.get(url, headers=HEADERS, timeout=30)
        return r.text if r.status_code == 200 else None
    except requests.RequestException:
        return None
    finally:
        time.sleep(PAUSE_S)


def test_fichier(chemin: str) -> None:
    html = Path(chemin).read_text(encoding="utf-8", errors="ignore")
    soup = BeautifulSoup(html, "html.parser")
    print("Type de page :", type_de_page(soup))
    print("\n— Classement —"); print(lire_classement(soup).head(10).to_string(index=False))
    mm = lire_marche_mensuel(html)
    print("\n— Marché mois par mois —"); print(mm.to_string(index=False) if not mm.empty else "(aucun)")
    if not mm.empty:
        print("Total année :", int(mm["ventes_total"].sum()))
    print("\n— Motorisations —"); print(lire_motorisations(soup).to_string(index=False))


def main(args: list[str]) -> None:
    if args[:1] == ["--fichier"]:
        return test_fichier(args[1])

    aujourd_hui = date.today()
    annees = [int(a) for a in args] if args else list(range(2016, aujourd_hui.year + 1))
    session = requests.Session()
    marche, marques_m, marques_a, motor = [], [], [], []

    for annee in annees:
        # --- page annuelle
        html = get(session, f"{BASE}{annee}/")
        if html:
            soup = BeautifulSoup(html, "html.parser")
            mm = lire_marche_mensuel(html).assign(annee=annee)
            ca = lire_classement(soup).assign(annee=annee)
            mo = lire_motorisations(soup).assign(annee=annee, mois=pd.NA)
            marche.append(mm); marques_a.append(ca); motor.append(mo)
            print(f"📅 {annee} : {len(mm)} mois de marché | {len(ca)} marques | {len(mo)} motorisations")

        # --- pages mensuelles
        for mois in range(1, 13):
            if (annee, mois) >= (aujourd_hui.year, aujourd_hui.month):
                break
            html = get(session, f"{BASE}{annee}/{mois:02d}/")
            if not html:
                continue
            soup = BeautifulSoup(html, "html.parser")
            if type_de_page(soup) == "annuelle":
                continue  # mois non publié → redirection vers l'année
            df = lire_classement(soup).assign(annee=annee, mois=mois)
            mo = lire_motorisations(soup).assign(annee=annee, mois=mois)
            if not df.empty:
                marques_m.append(df)
            if not mo.empty:
                motor.append(mo)
            print(f"   ✅ {annee}-{mois:02d} : {len(df)} marques | {len(mo)} motorisations")

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    marche = pd.concat(marche, ignore_index=True) if marche else pd.DataFrame()
    if not marche.empty:
        marche = marche[["annee", "mois", "ventes_vp", "ventes_vul", "ventes_total"]]
        marche.to_csv(RAW_DIR / "ventes_marche_mensuel.csv", index=False, encoding="utf-8-sig")

    if marques_m:
        vm = pd.concat(marques_m, ignore_index=True)
        if not marche.empty:  # « Autres marques » = marché − top 15
            top = vm.groupby(["annee", "mois"])["ventes_total"].sum().rename("top").reset_index()
            autres = marche.merge(top, on=["annee", "mois"])
            autres = autres.assign(marque="Autres marques", rang=99,
                                   ventes_total=(autres["ventes_total"] - autres["top"]).clip(lower=0))
            vm = pd.concat([vm, autres[["annee", "mois", "rang", "marque", "ventes_total"]]], ignore_index=True)
        vm.to_csv(RAW_DIR / "ventes_marques_mensuel.csv", index=False, encoding="utf-8-sig")

    if marques_a:
        pd.concat(marques_a, ignore_index=True).to_csv(RAW_DIR / "ventes_marques_annuel.csv", index=False, encoding="utf-8-sig")
    if motor:
        pd.concat([m for m in motor if not m.empty] or [pd.DataFrame()], ignore_index=True) \
          .to_csv(RAW_DIR / "ventes_motorisations.csv", index=False, encoding="utf-8-sig")

    print("\n✅ Fichiers écrits dans data/raw/")
    if not marche.empty:
        print(marche.groupby("annee")["ventes_total"].sum().astype(int).to_string())


if __name__ == "__main__":
    main(sys.argv[1:])
