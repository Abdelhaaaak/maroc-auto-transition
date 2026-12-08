# 🚗⚡ Maroc : transition automobile, thermique vs électrique

Projet data de bout en bout sur une question d'actualité : **avec un gasoil proche de 17 DH/L, la voiture électrique devient-elle une alternative crédible au Maroc ?**

| Volet | Question | Statut |
|---|---|---|
| **1. Infrastructure** | Où sont les bornes de recharge, et quelles villes en manquent ? | ✅ terminé |
| 2. Marché | Comment évolue le mix diesel / essence / hybride / électrique ? Quel CA estimé ? | 🟡 en cours |
| 3. Coût total (TCO) | À partir de combien de km/an l'électrique est-il plus rentable que le diesel ? | ⚪ à venir |

---

## Volet 1 : Bornes de recharge

### 🔑 Résultats clés (données du 08/12/2026)

- **160 sites de recharge** et **270 points de charge** recensés au Maroc
- **45,6 %** des sites proposent la recharge rapide (≥ 50 kW ou DC)
- **9 villes sur 31** n'ont pas de borne rapide à moins de 25 km
- **Le Sud est presque coupé du réseau rapide :** la première borne rapide est à **976 km de Dakhla**, **503 km de Laâyoune** et **189 km d'Errachidia**. Guelmim n'a aucune borne dans un rayon de 25 km.
- Le réseau s'accélère : **+49 sites ajoutés en 2025**, l'année record
- Le connecteur **Type 2** (AC) domine, devant le **CCS** (recharge rapide DC)
- ⚠️ L'opérateur n'est pas renseigné pour **43 %** des sites : c'est une limite de la source participative

### 📊 Dashboard Power BI

**Vue d'ensemble**
![Vue d'ensemble](docs/images/page1.png)

**Déserts de recharge**
![Déserts de recharge](docs/images/page2.png)

**Technologie & réseau**
![Technologie & réseau](docs/images/page3.png)

### ⚙️ Pipeline

```
src/fetch_bornes.py      → collecte via l'API Open Charge Map   → data/raw/ocm_maroc_<date>.json
src/clean_bornes.py      → nettoyage + modèle en étoile          → data/processed/dim_bornes.csv, fact_connecteurs.csv, dim_villes.csv
src/couverture_villes.py → analyse des déserts de recharge       → data/processed/couverture_villes.csv
dashboard_bornes_maroc.pbix → dashboard Power BI (3 pages)
```

### 🧠 Choix méthodologiques

- **Rattachement géographique :** le champ « ville » d'Open Charge Map est saisi librement (Casa, Casablanca, الدار البيضاء…). Chaque borne est donc rattachée à la ville la plus proche d'un référentiel de 31 villes et 12 régions si elle se trouve à moins de 25 km. Sinon, elle est classée « Hors agglomération » (bornes d'autoroute, par exemple).
- **Classes de vitesse :** Normale AC ≤ 22 kW · Accélérée 23–49 kW · Rapide DC 50–149 kW · Ultra-rapide ≥ 150 kW (puissance maximale du site).
- **Couverture d'une ville :** distance au site rapide opérationnel le plus proche, avec 4 niveaux : couverte, partielle, faible, désert (> 100 km).

### ⚠️ Limites

- Open Charge Map est une base **participative** : certaines bornes peuvent manquer ou ne plus être à jour.
- Les distances sont calculées **à vol d'oiseau** (formule de Haversine), pas par la route.
- L'« année d'ajout » correspond à la date d'enregistrement dans Open Charge Map, pas à la mise en service réelle.

---

## 🚀 Reproduire le projet

```bash
pip install -r requirements.txt
copy .env.example .env          # puis colle ta clé Open Charge Map (gratuite) dans .env
python src/fetch_bornes.py
python src/clean_bornes.py
python src/couverture_villes.py
```

Ouvre ensuite `dashboard_bornes_maroc.pbix` et clique sur **Actualiser**. Le guide détaillé est dans [docs/guide_powerbi.md](docs/guide_powerbi.md).

## 🛠️ Stack

Python (pandas, numpy, requests) · API REST · Power BI (Power Query, DAX, Azure Maps) · Git

---

**Abdelhak Bouazizi** · Data Analyst · [LinkedIn](https://www.linkedin.com/in/abdelhakbouazizi-930353345) · [GitHub](https://github.com/Abdelhaaaak)
