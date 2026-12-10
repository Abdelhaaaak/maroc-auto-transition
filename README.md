# 🚗⚡ Maroc : transition automobile, thermique vs électrique

![Aperçu du dashboard](docs/images/page1.png)

Projet data de bout en bout sur une question d'actualité : **avec un gasoil proche de 17 DH/L, la voiture électrique devient-elle une alternative crédible au Maroc ?**

| Volet | Question | Statut |
|---|---|---|
| **1. Infrastructure** | Où sont les bornes de recharge, et quelles villes en manquent ? | ✅ terminé |
| **2. Marché** | Comment évolue le mix thermique / hybride / électrique ? Quel CA estimé ? | ✅ terminé |
| **3. Coût total (TCO)** | À partir de combien de km/an l'électrique est-il plus rentable que le diesel ? | ✅ terminé |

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

## Volet 2 : Marché, motorisations et chiffre d'affaires estimé

### 🔑 Résultats clés

- **235 372 véhicules neufs vendus en 2025**, un record (+33 % sur un an), après le creux du Covid en 2020 (133 308)
- **La part électrifiée des voitures particulières atteint 15,8 %** sur janvier–novembre 2026, contre moins de 1 % en 2018
- **L'hybride rechargeable (PHEV) décolle :** 0,4 % des ventes en 2023, **7,3 %** en 2026. Le 100 % électrique reste marginal (≈ 1 %), ce qui est cohérent avec le manque de bornes rapides mis en évidence dans le volet 1
- **CA estimé du marché 2025 : ≈ 63 Md DH** (fourchette de 55 à 70 Md DH)
- **Les marques hors top 15 (« Autres marques », majoritairement chinoises) pèsent 19 % des ventes en 2026**, contre 5 % en 2017. Elles sont **2e en CA estimé en 2025**, derrière Renault et devant Dacia

### 📊 Dashboard

![Marché & transition](docs/images/page4.png)

### ⚙️ Pipeline

```
src/scrape_ventes_marques.py → ventes AIVAM via moteur.ma : marché mensuel, marques, motorisations (2016–2026)
src/scrape_prix_neuf.py      → catalogue des prix des voitures neuves au Maroc (wandaloo.com, 373 modèles)
src/clean_volet2.py          → harmonisation, compléments 2026, CA estimé → data/processed/v2_*.csv
```

### 🧠 Choix méthodologiques

- **Contrôles de cohérence :** la somme des 12 mois est égale au cumul annuel AIVAM, et la somme des motorisations 2024 est égale au marché total. Ce contrôle a révélé que les motorisations 2025 couvrent **janvier–novembre** seulement : elles sont étiquetées comme telles.
- **Pages redirigées :** quand un mois n'est pas publié, le site redirige vers la page annuelle. Le scraper le détecte, via l'adresse canonique, pour ne pas compter deux fois le classement annuel.
- **Total du marché :** il est lu dans les données du graphique de chaque page annuelle (VP/VUL mois par mois), plus fiables que les classements, qui sont limités au top 15.
- **CA estimé = ventes × prix d'entrée catalogue.** Les ventes se concentrent sur l'entrée de gamme ; la fourchette basse correspond au 1er quartile des prix d'entrée de la marque, la haute à leur médiane.

### ⚠️ Limites

- L'AIVAM ne sépare pas **diesel et essence** : ils sont regroupés en « Thermique ».
- 2026 : chiffres de janvier à novembre, **voitures particulières uniquement** (communiqué AIVAM repris par la presse). Les années précédentes incluent les VUL.
- Le CA est une **estimation** : prix catalogue de décembre 2026 appliqués à toutes les années, remises non comptées.
- Le détail mensuel par marque n'est complet qu'**à partir de 2023**.

---

## Volet 3 : Coût total de possession (TCO), diesel vs électrique

### 🔑 Résultats clés

Comparaison sur **5 ans** de deux paires de SUV compacts vendus au Maroc (prix catalogue décembre 2026, gasoil à 15,8 DH/L) :

| Scénario de recharge | Kia Seltos diesel vs Kia EV3 *(même marque)* | Kia Sportage diesel vs BYD Atto 3 *(même prix)* |
|---|---|---|
| **À domicile (1,17 DH/kWh)** | électrique rentable dès **17 200 km/an** | dès **9 000 km/an** |
| Borne publique AC (2,5 DH/kWh) | 22 500 km/an | 11 900 km/an |
| **Borne rapide DC (4,5 DH/kWh)** | **41 900 km/an** | 23 100 km/an |

- **100 km coûtent ≈ 93 DH en diesel, contre ≈ 18 DH en électrique rechargé à domicile.**
- À 15 000 km/an, le BYD Atto 3 fait économiser **≈ 5 100 DH par an** par rapport au Kia Sportage diesel.
- **Conclusion transversale :** l'électrique n'est rentable que si l'on peut **recharger chez soi**. Sur borne rapide, l'avantage disparaît presque. Or ces bornes sont rares hors des grands axes (volet 1), ce qui explique pourquoi les acheteurs se tournent vers l'**hybride rechargeable** plutôt que vers le 100 % électrique (volet 2).

### 📊 Dashboard

![Coût total (TCO)](docs/images/page5.png)

La page est **interactive** : des curseurs règlent les km/an, le prix du gasoil et le prix du kWh, et le seuil de rentabilité est recalculé en direct (ligne jaune au croisement des courbes).

### 🧠 Méthode

**TCO (5 ans) = prix d'achat − valeur de revente + énergie + entretien + assurance + vignette**

- **Seuil de rentabilité** : kilométrage annuel où les deux coûts totaux s'égalisent, soit (coûts fixes électrique − coûts fixes diesel) ÷ (écart de coût par km × 5 ans). Calcul en DAX, sur des paramètres « what-if ».
- **Données** : prix catalogue et consommations WLTP mixtes constructeur (wandaloo.com, Le Matin), prix du gasoil au 1er décembre 2026, électricité résidentielle (GlobalPetrolPrices), exonération de vignette des véhicules électriques (CGI, art. 260).

### ⚠️ Hypothèses et limites

- **Hypothèses de l'auteur, à affiner** : valeur de revente à 5 ans (diesel 45 %, électrique 35 %), entretien (0,25 / 0,15 DH/km), assurance (3 % du prix par an).
- Les consommations **WLTP** sont souvent inférieures aux consommations réelles (autoroute, climatisation).
- Le tarif de l'électricité au Maroc dépend de la **tranche de consommation** du foyer, et la recharge à domicile suppose un logement avec parking.
- Les remises commerciales, le financement et le coût d'une borne murale ne sont pas pris en compte.

---

## 🚀 Reproduire le projet

```bash
pip install -r requirements.txt
copy .env.example .env          # puis colle ta clé Open Charge Map (gratuite) dans .env
python src/fetch_bornes.py
python src/clean_bornes.py
python src/couverture_villes.py

# Volet 2
python src/scrape_ventes_marques.py     # ≈ 5 min (pause de 2 s entre les pages)
python src/scrape_prix_neuf.py          # ≈ 2 min
python src/clean_volet2.py

# Volet 3 : la table data/processed/v3_vehicules.csv alimente directement la page 5 du dashboard
```

Ouvre ensuite `dashboard_bornes_maroc.pbix` et clique sur **Actualiser**. Guides détaillés : [pages 1–3](docs/guide_powerbi.md) · [page 4](docs/guide_powerbi_page4.md) · [page 5](docs/guide_powerbi_page5.md).

## 🛠️ Stack

Python (pandas, numpy, requests, BeautifulSoup) · API REST · Web scraping · Power BI (Power Query, M, DAX, Azure Maps) · Git

---

**Abdelhak Bouazizi** · Data Analyst · [LinkedIn](https://www.linkedin.com/in/abdelhakbouazizi-930353345) · [GitHub](https://github.com/Abdelhaaaak)
