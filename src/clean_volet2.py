"""
Volet 2 — Nettoyage et modélisation pour Power BI : marché, marques, motorisations, prix, CA estimé.

Entrées (data/raw/) : sorties de scrape_ventes_marques.py et scrape_prix_neuf.py
Références (data/reference/) : marche_annuel_aivam.csv, complements_*.csv, dim_marques.csv

Sorties (data/processed/) :
    v2_dim_date.csv                 calendrier mensuel
    v2_dim_marques.csv              marque, pays, zone, groupe, prix de référence catalogue
    v2_fact_marche_mensuel.csv      ventes totales par mois (+ source, qualité)
    v2_fact_marche_annuel.csv       ventes totales par an (référence AIVAM)
    v2_fact_marques_mensuel.csv     ventes par marque et par mois + CA estimé (fourchette)
    v2_fact_motorisations.csv       ventes par motorisation et par an (harmonisées)
    v2_fact_prix_modeles.csv        catalogue des prix par modèle (wandaloo)

Usage : python src/clean_volet2.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, REF, OUT = ROOT / "data" / "raw", ROOT / "data" / "reference", ROOT / "data" / "processed"


def lire(p: Path) -> pd.DataFrame:
    return pd.read_csv(p, encoding="utf-8-sig")


# ---------------------------------------------------------------- marché
def marche_mensuel() -> pd.DataFrame:
    m = lire(RAW / "ventes_marche_mensuel.csv").assign(source="AIVAM via moteur.ma")
    comp = lire(REF / "complements_marche_2026.csv")
    m = pd.concat([m, comp], ignore_index=True)
    m = m.drop_duplicates(["annee", "mois"], keep="first")
    m[["annee", "mois"]] = m[["annee", "mois"]].astype(int)
    m["date"] = pd.to_datetime(dict(year=m.annee, month=m.mois, day=1)).dt.date
    # 2021 : seuls octobre–décembre sont publiés sur le site
    nb_mois = m.groupby("annee")["mois"].transform("count")
    m["qualite"] = np.where((nb_mois < 12) & (m["annee"] < 2026), "Année incomplète", "OK")
    return m.sort_values(["annee", "mois"])[["date", "annee", "mois", "ventes_vp", "ventes_vul",
                                             "ventes_total", "source", "qualite"]]


def marche_annuel(mens: pd.DataFrame) -> pd.DataFrame:
    a = lire(REF / "marche_annuel_aivam.csv")[["annee", "ventes_total"]]
    ytd = mens[mens.annee == mens.annee.max()]
    a = pd.concat([a, pd.DataFrame([{"annee": int(ytd.annee.iloc[0]), "ventes_total": ytd.ventes_total.sum()}])])
    a["periode"] = np.where(a.annee == ytd.annee.iloc[0], f"Janv–{['','Janv','Févr','Mars','Avr','Mai','Juin','Juil','Août','Sept','Oct','Nov','Déc'][ytd.mois.max()]}", "Année complète")
    a["evolution_pct"] = (a.ventes_total.pct_change() * 100).round(1)
    a.loc[a.periode != "Année complète", "evolution_pct"] = np.nan  # pas de comparaison année partielle vs complète
    return a


# ---------------------------------------------------------------- motorisations
def motorisations(mens: pd.DataFrame) -> pd.DataFrame:
    mo = lire(RAW / "ventes_motorisations.csv")
    # 2019–2020 : le site donne à la fois le détail et un total « non séparé » → on garde le détail
    detail = mo[mo.motorisation != "HEV + PHEV + BEV (non séparé)"].groupby("annee").size()
    mo = mo[~((mo.motorisation == "HEV + PHEV + BEV (non séparé)") & mo.annee.isin(detail.index))]
    mo = mo.assign(base="VP + VUL", source="AIVAM via moteur.ma")
    mo["periode"] = np.where(mo.annee == 2025, "Janv–Nov", "Année complète")  # vérifié : total 2025 = cumul fin nov.

    # Thermique (diesel + essence) non publié avant 2023 : total marché − électrifiés
    annuel = lire(REF / "marche_annuel_aivam.csv").set_index("annee")["ventes_total"]
    lignes = []
    for an, g in mo.groupby("annee"):
        if not g.motorisation.str.contains("Diesel").any() and an in annuel.index:
            lignes.append({"annee": an, "motorisation": "Diesel + essence (non séparé)",
                           "ventes": annuel[an] - g.ventes.sum(), "base": "VP + VUL",
                           "periode": "Année complète", "source": "Déduit : marché total − électrifiés"})
    mo = pd.concat([mo, pd.DataFrame(lignes)], ignore_index=True)

    # 2026 (VP uniquement, presse) + thermique déduit du marché VP Janv–Nov
    c26 = lire(REF / "complements_motorisations_2026.csv")
    VP_JANV_NOV_2026 = 199_825  # cumul VP à fin novembre 2026 (AIVAM via Le Matin, 03/12/2026)
    therm26 = VP_JANV_NOV_2026 - c26.ventes.sum()
    c26 = pd.concat([c26, pd.DataFrame([{"annee": 2026, "periode": "Janv–Nov", "base": "VP",
                                          "motorisation": "Diesel + essence (non séparé)", "ventes": therm26,
                                          "source": "Déduit : VP Janv–Nov (199 825) − électrifiés"}])])
    c26["periode"] = "Janv–Nov"
    mo = pd.concat([mo, c26], ignore_index=True)

    # Libellés harmonisés
    familles = {
        "Hybride (HEV)": "Hybride (HEV)",
        "Hybride rechargeable (PHEV)": "Hybride rechargeable (PHEV)",
        "Hybride rechargeable (PHEV) et autres": "Hybride rechargeable (PHEV)",
        "Électrique (BEV)": "Électrique (BEV)",
        "HEV + PHEV + BEV (non séparé)": "Électrifié (non détaillé)",
        "Diesel + essence (non séparé)": "Thermique (diesel + essence)",
    }
    mo["motorisation"] = mo["motorisation"].map(familles).fillna(mo["motorisation"])
    mo["famille"] = np.where(mo.motorisation.str.startswith("Thermique"), "Thermique", "Électrifié")
    ordre = {"Thermique (diesel + essence)": 1, "Hybride (HEV)": 2, "Hybride rechargeable (PHEV)": 3,
             "Électrique (BEV)": 4, "Électrifié (non détaillé)": 5}
    mo["ordre"] = mo.motorisation.map(ordre)
    mo["part_pct"] = (mo.ventes / mo.groupby("annee").ventes.transform("sum") * 100).round(2)
    return mo.sort_values(["annee", "ordre"])[["annee", "periode", "base", "motorisation", "famille",
                                               "ordre", "ventes", "part_pct", "source"]]


# ---------------------------------------------------------------- prix & marques
def prix_modeles() -> pd.DataFrame:
    fichier = sorted(RAW.glob("wandaloo_modeles_*.csv"))[-1]
    w = lire(fichier)
    w["energie_unique"] = w["energie_unique"].replace({"Reev": "REEV (électrique à prolongateur)"})
    w.loc[w.energies.isna(), "energie_unique"] = "Non renseignée"
    w["est_electrifie"] = np.where(w.energie_unique.isin(
        ["Électrique", "Hybride", "Hybride rechargeable", "REEV (électrique à prolongateur)"]), "Oui", "Non")
    w["gamme_prix"] = pd.cut(w.prix_min_dh, [0, 200_000, 300_000, 500_000, 1_000_000, np.inf],
                             labels=["< 200 k DH", "200–300 k DH", "300–500 k DH", "500 k–1 M DH", "> 1 M DH"])
    return w


def dim_marques(prix: pd.DataFrame) -> pd.DataFrame:
    d = lire(REF / "dim_marques.csv")
    stats = prix.groupby("marque_slug").agg(nb_modeles=("modele", "count"),
                                            prix_bas_dh=("prix_min_dh", lambda x: x.quantile(0.25)),
                                            prix_haut_dh=("prix_min_dh", "median"),
                                            part_modeles_electrifies=("est_electrifie", lambda s: (s == "Oui").mean()))
    d = d.merge(stats, left_on="slug_wandaloo", right_index=True, how="left")
    # « Autres marques » : médiane des marques chinoises du catalogue (l'essentiel de ce groupe)
    chinoises = ["avatr", "baic", "chery", "deepal", "denza", "exeed", "gac", "geely", "gwm", "hyptec", "icaur",
                 "jac", "jaecoo", "jetour", "leapmotor", "lynk-et-co", "omoda", "rox", "seres", "soueast", "xpeng", "zeekr"]
    autres = prix[prix.marque_slug.isin(chinoises)]
    i = d.marque == "Autres marques"
    d.loc[i, ["prix_bas_dh", "prix_haut_dh", "nb_modeles"]] = [autres.prix_min_dh.quantile(0.25),
                                                               autres.prix_min_dh.median(), len(autres)]
    d["part_modeles_electrifies"] = (d["part_modeles_electrifies"] * 100).round(1)
    return d


def marques_mensuel(dim: pd.DataFrame) -> pd.DataFrame:
    vm = lire(RAW / "ventes_marques_mensuel.csv")
    vm[["annee", "mois"]] = vm[["annee", "mois"]].astype(int)
    vm["date"] = pd.to_datetime(dict(year=vm.annee, month=vm.mois, day=1)).dt.date
    vm = vm.merge(dim[["marque", "zone", "prix_bas_dh", "prix_haut_dh"]], on="marque", how="left")
    # CA estimé (millions de DH). Les ventes se concentrent sur l'entrée de gamme, d'où le prix d'ENTRÉE des modèles :
    # fourchette basse = 1er quartile des prix d'entrée de la marque ; haute = médiane des prix d'entrée.
    vm["ca_estime_bas_mdh"] = (vm.ventes_total * vm.prix_bas_dh / 1e6).round(1)
    vm["ca_estime_haut_mdh"] = (vm.ventes_total * vm.prix_haut_dh / 1e6).round(1)
    vm["ca_estime_mdh"] = ((vm.ca_estime_bas_mdh + vm.ca_estime_haut_mdh) / 2).round(1)
    vm["mois_complets"] = vm.groupby("annee")["mois"].transform("nunique") >= 12
    vm.loc[vm.annee == vm.annee.max(), "mois_complets"] = True  # année en cours
    return vm[["date", "annee", "mois", "rang", "marque", "zone", "ventes_vp", "ventes_vul", "ventes_total",
               "part_marche_pct", "evolution_pct", "ca_estime_bas_mdh", "ca_estime_mdh", "ca_estime_haut_mdh", "mois_complets"]]


def dim_date(mens: pd.DataFrame) -> pd.DataFrame:
    d = pd.DataFrame({"date": pd.date_range(f"{mens.annee.min()}-01-01", f"{mens.annee.max()}-12-01", freq="MS")})
    noms = ["Janv", "Févr", "Mars", "Avr", "Mai", "Juin", "Juil", "Août", "Sept", "Oct", "Nov", "Déc"]
    d["annee"], d["mois"] = d.date.dt.year, d.date.dt.month
    d["mois_nom"] = d.mois.map(lambda x: noms[x - 1])
    d["trimestre"] = "T" + d.date.dt.quarter.astype(str)
    d["annee_mois"] = d.date.dt.strftime("%Y-%m")
    d["date"] = d.date.dt.date
    return d


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    mens = marche_mensuel()
    tables = {
        "v2_fact_marche_mensuel": mens,
        "v2_fact_marche_annuel": marche_annuel(mens),
        "v2_fact_motorisations": motorisations(mens),
    }
    prix = prix_modeles()
    dim = dim_marques(prix)
    tables.update({
        "v2_fact_prix_modeles": prix,
        "v2_dim_marques": dim,
        "v2_fact_marques_mensuel": marques_mensuel(dim),
        "v2_dim_date": dim_date(mens),
    })
    for nom, df in tables.items():
        df.to_csv(OUT / f"{nom}.csv", index=False, encoding="utf-8-sig")
        print(f"✅ {nom:<28} {len(df):>5} lignes")


if __name__ == "__main__":
    main()
