"""
Étape 3 — Analyse de couverture : quelles villes sont des « déserts de recharge » ?

Pour chaque ville du référentiel :
    - nombre de sites et de points de charge dans un rayon de 25 km
    - distance au site le plus proche (tous types) et au site RAPIDE le plus proche
    - un statut de couverture lisible pour le dashboard

Usage :
    python src/couverture_villes.py      (après clean_bornes.py)
Sortie :
    data/processed/couverture_villes.csv
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from clean_bornes import RAYON_VILLE_KM, haversine_km

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"


def statut(row) -> str:
    if row["dist_borne_rapide_km"] <= RAYON_VILLE_KM:
        return "1 - Couverte (recharge rapide)"
    if row["dist_borne_km"] <= RAYON_VILLE_KM:
        return "2 - Partielle (recharge lente uniquement)"
    if row["dist_borne_rapide_km"] <= 100:
        return "3 - Faible (rapide à moins de 100 km)"
    return "4 - Désert de recharge (>100 km)"


def main() -> None:
    bornes = pd.read_csv(PROC / "dim_bornes.csv")
    villes = pd.read_csv(PROC / "dim_villes.csv")
    ops = bornes[bornes["est_operationnelle"] != "Non"]
    rap = ops[ops["est_rapide"] == "Oui"]

    def dist_matrix(df):
        if df.empty:
            return np.full((len(villes), 1), np.inf)
        return haversine_km(villes["latitude"].values[:, None], villes["longitude"].values[:, None],
                            df["latitude"].values[None, :], df["longitude"].values[None, :])

    d_all, d_rap = dist_matrix(ops), dist_matrix(rap)
    dans_rayon = d_all <= RAYON_VILLE_KM

    out = villes.copy()
    out["nb_sites_25km"] = dans_rayon.sum(axis=1)
    out["nb_points_25km"] = (dans_rayon * ops["nb_points_charge"].values[None, :]).sum(axis=1) if len(ops) else 0
    out["nb_sites_rapides_25km"] = (d_rap <= RAYON_VILLE_KM).sum(axis=1) if len(rap) else 0
    out["dist_borne_km"] = d_all.min(axis=1).round(1)
    out["dist_borne_rapide_km"] = d_rap.min(axis=1).round(1)
    out["statut_couverture"] = out.apply(statut, axis=1)
    out = out.sort_values(["statut_couverture", "dist_borne_rapide_km"], ascending=[False, False])

    out.to_csv(PROC / "couverture_villes.csv", index=False, encoding="utf-8-sig")
    print("✅ couverture_villes.csv")
    print(out["statut_couverture"].value_counts().sort_index().to_string())
    print("\nVilles les moins bien desservies :")
    print(out[["ville", "dist_borne_rapide_km", "statut_couverture"]].head(6).to_string(index=False))


if __name__ == "__main__":
    main()
