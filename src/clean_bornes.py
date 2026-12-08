"""
Étape 2 — Nettoyage et modélisation pour Power BI.

Lit le fichier brut le plus récent de data/raw/ et produit dans data/processed/ :
    dim_bornes.csv        1 ligne par site de recharge (station)
    fact_connecteurs.csv  1 ligne par type de connecteur d'un site
    dim_villes.csv        référentiel des villes (pour la relation Power BI)

Usage :
    python src/clean_bornes.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
OUT_DIR = ROOT / "data" / "processed"
VILLES = ROOT / "data" / "reference" / "villes_maroc.csv"

RAYON_VILLE_KM = 25  # une borne à moins de 25 km d'une ville est rattachée à cette ville

OPERATEURS = [  # (mot-clé dans le nom OCM, nom normalisé)
    ("fastvolt", "Fastvolt (Afriquia)"),
    ("afriquia", "Fastvolt (Afriquia)"),
    ("tesla", "Tesla"),
    ("total", "TotalEnergies"),
    ("shell", "Shell"),
    ("vivo", "Shell"),
    ("ionity", "Ionity"),
    ("winxo", "Winxo"),
    ("ismart", "iSmart (UM6P)"),
    ("i-smart", "iSmart (UM6P)"),
    ("business owner", "Établissement privé"),
    ("unknown", "Inconnu"),
]


# ---------------------------------------------------------------- utilitaires
def haversine_km(lat1, lon1, lat2, lon2):
    """Distance à vol d'oiseau (km), vectorisée avec numpy."""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * np.arcsin(np.sqrt(a))


def g(d: dict | None, *keys, default=None):
    """Accès sûr à un champ imbriqué : g(poi, 'AddressInfo', 'Town')."""
    for k in keys:
        if not isinstance(d, dict):
            return default
        d = d.get(k)
    return default if d is None else d


def normaliser_operateur(nom: str | None) -> str:
    if not nom:
        return "Inconnu"
    low = nom.lower()
    for cle, propre in OPERATEURS:
        if cle in low:
            return propre
    return nom.strip()


def classe_vitesse(kw: float | None, est_dc: bool) -> str:
    if pd.isna(kw) or kw is None or kw <= 0:
        return "Rapide DC (puissance n.c.)" if est_dc else "Non renseignée"
    if kw >= 150:
        return "Ultra-rapide (≥150 kW)"
    if kw >= 50:
        return "Rapide DC (50–149 kW)"
    if kw > 22:
        return "Accélérée (23–49 kW)"
    return "Normale AC (≤22 kW)"


ORDRE_VITESSE = {
    "Normale AC (≤22 kW)": 1,
    "Accélérée (23–49 kW)": 2,
    "Rapide DC (50–149 kW)": 3,
    "Rapide DC (puissance n.c.)": 3,
    "Ultra-rapide (≥150 kW)": 4,
    "Non renseignée": 0,
}


# ---------------------------------------------------------------- traitement
def charger_brut() -> tuple[list[dict], str]:
    fichiers = sorted(RAW_DIR.glob("ocm_maroc_*.json"))
    if not fichiers:
        raise SystemExit("❌ Aucun fichier brut : lance d'abord src/fetch_bornes.py")
    f = fichiers[-1]
    return json.loads(f.read_text(encoding="utf-8")), f.stem.replace("ocm_maroc_", "")


def construire_tables(pois: list[dict], date_extraction: str):
    bornes, connecteurs = [], []
    for p in pois:
        if g(p, "AddressInfo", "Country", "ISOCode", default="MA") != "MA":
            continue
        sid = p.get("ID")
        conns = p.get("Connections") or []
        puissances = [c.get("PowerKW") for c in conns if c.get("PowerKW")]
        a_dc = any("DC" in str(g(c, "CurrentType", "Title", default="")) or
                   g(c, "Level", "IsFastChargeCapable", default=False) for c in conns)
        nb_points_conn = sum((c.get("Quantity") or 1) for c in conns)
        operationnel = g(p, "StatusType", "IsOperational")

        bornes.append({
            "borne_id": sid,
            "nom_site": g(p, "AddressInfo", "Title"),
            "adresse": g(p, "AddressInfo", "AddressLine1"),
            "ville_ocm": g(p, "AddressInfo", "Town"),
            "latitude": g(p, "AddressInfo", "Latitude"),
            "longitude": g(p, "AddressInfo", "Longitude"),
            "operateur_brut": g(p, "OperatorInfo", "Title"),
            "operateur": normaliser_operateur(g(p, "OperatorInfo", "Title")),
            "type_usage": g(p, "UsageType", "Title", default="Non renseigné"),
            "statut": g(p, "StatusType", "Title", default="Non renseigné"),
            "est_operationnelle": "Oui" if operationnel else ("Non" if operationnel is False else "Inconnu"),
            "nb_points_charge": p.get("NumberOfPoints") or nb_points_conn or 1,
            "puissance_max_kw": max(puissances) if puissances else np.nan,
            "a_charge_dc": "Oui" if a_dc else "Non",
            "date_ajout_ocm": pd.to_datetime(p.get("DateCreated"), errors="coerce", utc=True),
            "date_derniere_verif": pd.to_datetime(p.get("DateLastVerified"), errors="coerce", utc=True),
            "date_extraction": date_extraction,
        })
        for c in conns:
            kw = c.get("PowerKW")
            est_dc = "DC" in str(g(c, "CurrentType", "Title", default=""))
            connecteurs.append({
                "borne_id": sid,
                "type_connecteur": g(c, "ConnectionType", "Title", default="Non renseigné"),
                "courant": g(c, "CurrentType", "Title", default="Non renseigné"),
                "puissance_kw": kw,
                "quantite": c.get("Quantity") or 1,
                "classe_vitesse": classe_vitesse(kw, est_dc),
            })

    dim = pd.DataFrame(bornes).dropna(subset=["latitude", "longitude"])
    fact = pd.DataFrame(connecteurs)
    fact = fact[fact["borne_id"].isin(dim["borne_id"])]
    return dim, fact


def enrichir(dim: pd.DataFrame, villes: pd.DataFrame) -> pd.DataFrame:
    # 1) Rattachement à la ville la plus proche (plus fiable que le champ "Town" saisi librement)
    d = haversine_km(dim["latitude"].values[:, None], dim["longitude"].values[:, None],
                     villes["latitude"].values[None, :], villes["longitude"].values[None, :])
    idx = d.argmin(axis=1)
    dmin = d.min(axis=1)
    dim["distance_ville_km"] = dmin.round(1)
    dim["ville"] = np.where(dmin <= RAYON_VILLE_KM, villes["ville"].values[idx], "Hors agglomération")
    dim["region"] = villes["region"].values[idx]  # région de la ville la plus proche

    # 2) Classe de vitesse du site (= meilleure puissance disponible)
    dim["classe_vitesse"] = [classe_vitesse(kw, dc == "Oui")
                             for kw, dc in zip(dim["puissance_max_kw"], dim["a_charge_dc"])]
    dim["ordre_vitesse"] = dim["classe_vitesse"].map(ORDRE_VITESSE)
    dim["est_rapide"] = np.where(dim["ordre_vitesse"] >= 3, "Oui", "Non")

    # 3) Distance à la borne rapide voisine la plus proche (pertinent pour les trajets)
    rap = dim[dim["est_rapide"] == "Oui"]
    if len(rap) >= 2:
        dr = haversine_km(dim["latitude"].values[:, None], dim["longitude"].values[:, None],
                          rap["latitude"].values[None, :], rap["longitude"].values[None, :])
        dr[dim["borne_id"].values[:, None] == rap["borne_id"].values[None, :]] = np.inf
        dim["dist_borne_rapide_voisine_km"] = dr.min(axis=1).round(1)
    else:
        dim["dist_borne_rapide_voisine_km"] = np.nan

    # 4) Dates sans fuseau (Power BI préfère) + année d'ajout
    for col in ("date_ajout_ocm", "date_derniere_verif"):
        dim[col] = dim[col].dt.tz_localize(None).dt.date
    dim["annee_ajout_ocm"] = pd.to_datetime(dim["date_ajout_ocm"]).dt.year.astype("Int64")
    return dim


def main() -> None:
    pois, date_extraction = charger_brut()
    villes = pd.read_csv(VILLES)
    dim, fact = construire_tables(pois, date_extraction)
    dim = enrichir(dim, villes)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # utf-8-sig : accents lisibles dans Excel ; séparateur décimal "." (voir guide Power BI)
    dim.to_csv(OUT_DIR / "dim_bornes.csv", index=False, encoding="utf-8-sig")
    fact.to_csv(OUT_DIR / "fact_connecteurs.csv", index=False, encoding="utf-8-sig")
    villes.to_csv(OUT_DIR / "dim_villes.csv", index=False, encoding="utf-8-sig")

    print(f"✅ {len(dim)} sites | {len(fact)} lignes connecteurs | "
          f"{int(dim['nb_points_charge'].sum())} points de charge")
    print(f"   Sites rapides (≥50 kW / DC) : {(dim['est_rapide'] == 'Oui').sum()}")
    print("   Top villes :", dim["ville"].value_counts().head(5).to_dict())


if __name__ == "__main__":
    main()
