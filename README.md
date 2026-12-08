# 🚗⚡ Maroc : transition automobile, thermique vs électrique

Projet data de bout en bout sur la question suivante : **avec un gasoil proche de 17 DH/L, la voiture électrique devient-elle une alternative crédible au Maroc ?**

| Volet | Question | Statut |
|---|---|---|
| 1. Infrastructure | Où sont les bornes de recharge, et quelles villes en manquent ? | 🟢 en cours |
| 2. Marché | Comment évolue le mix diesel / essence / hybride / électrique ? (AIVAM) | ⚪ à venir |
| 3. Coût total (TCO) | À partir de combien de km/an l'électrique est-il plus rentable que le diesel ? | ⚪ à venir |

## Volet 1 : Bornes de recharge

**Source :** [OpenChargeMap](https://openchargemap.org) (API publique, données participatives)

```
src/fetch_bornes.py      → collecte via l'API          → data/raw/ocm_maroc_<date>.json
src/clean_bornes.py      → nettoyage + modélisation     → data/processed/dim_bornes.csv, fact_connecteurs.csv, dim_villes.csv
src/couverture_villes.py → analyse des déserts de recharge → data/processed/couverture_villes.csv
```

Les CSV alimentent le dashboard Power BI (voir [docs/guide_powerbi.md](docs/guide_powerbi.md)).

### Choix méthodologiques
- **Rattachement géographique :** le champ « ville » d'OpenChargeMap est saisi librement (Casa, Casablanca, الدار البيضاء…). Chaque borne est donc rattachée à la ville la plus proche du référentiel (31 villes, 12 régions) si elle se trouve à moins de 25 km. Sinon, elle est classée « Hors agglomération » (bornes d'autoroute, par exemple).
- **Classes de vitesse :** Normale AC ≤22 kW · Accélérée 23–49 kW · Rapide DC 50–149 kW · Ultra-rapide ≥150 kW (puissance maximale du site).
- **Couverture d'une ville :** distance au site rapide opérationnel le plus proche, avec 4 niveaux (couverte → désert de recharge à plus de 100 km).

## Lancer le projet

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (macOS/Linux : source .venv/bin/activate)
pip install -r requirements.txt

copy .env.example .env          # puis colle ta clé OpenChargeMap dans .env
python src/fetch_bornes.py
python src/clean_bornes.py
python src/couverture_villes.py
```

## Stack
Python (pandas, numpy, requests) · Power BI · Git

---
*Auteur : Abdelhak Bouazizi · Data Analyst*
