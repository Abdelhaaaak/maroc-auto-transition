# Guide Power BI : Page 5 « Coût total (TCO) »

## 1. Charger la table des véhicules
Placer `v3_vehicules.csv` dans `data/processed/`, puis dans Power Query, avec la fonction déjà créée (`Requête1` / `fnCSV`) :
- **Nouvelle source → Requête vide** → `= Requête1("v3_vehicules.csv")` → renommer la requête **`v3_vehicules`**.
- Vérifier : `conso` = **5,8 / 14,9…** ; `valeur_residuelle_pct` = **0,45 / 0,35** ; `entretien_dh_km` = **0,25 / 0,15**.

**Fermer et appliquer.** Aucune relation n'est nécessaire.

## 2. Créer les 3 paramètres (curseurs)
**Modélisation → Nouveau paramètre → Plage numérique** (cocher « Ajouter un segment à cette page ») :

| Nom | Min | Max | Incrément | Par défaut |
|---|---|---|---|---|
| `Km par an` | 5000 | 50000 | 1000 | 15000 |
| `Prix gasoil` | 10 | 20 | 0,1 | 15,8 |
| `Prix kWh` | 0,8 | 5 | 0,05 | 1,17 |

Chaque paramètre crée une table, un curseur et une mesure : `[Valeur Km par an]`, `[Valeur Prix gasoil]`, `[Valeur Prix kWh]`.

## 3. Créer l'axe des km (table calculée)
**Modélisation → Nouvelle table** :
```DAX
Axe km = SELECTCOLUMNS ( GENERATESERIES ( 0, 50000, 2500 ), "km", [Value] )
```

## 4. Mesures DAX (dans `_Mesures`)
```DAX
Durée (ans) = 5
```
```DAX
Coût fixe 5 ans =
SUMX ( v3_vehicules,
    v3_vehicules[prix_dh] * ( 1 - v3_vehicules[valeur_residuelle_pct] )
  + ( v3_vehicules[vignette_dh_an] + v3_vehicules[prix_dh] * v3_vehicules[assurance_pct] ) * [Durée (ans)] )
```
```DAX
Coût énergie par km =
SUMX ( v3_vehicules,
    v3_vehicules[conso] / 100
  * IF ( v3_vehicules[motorisation] = "Électrique", [Valeur Prix kWh], [Valeur Prix gasoil] ) )
```
```DAX
Coût variable par km =
[Coût énergie par km] + SUM ( v3_vehicules[entretien_dh_km] )
```
```DAX
TCO 5 ans = [Coût fixe 5 ans] + [Coût variable par km] * [Valeur Km par an] * [Durée (ans)]
```
```DAX
TCO selon km = [Coût fixe 5 ans] + [Coût variable par km] * MAX ( 'Axe km'[km] ) * [Durée (ans)]
```
```DAX
Seuil de rentabilité (km/an) =
VAR fD = CALCULATE ( [Coût fixe 5 ans],      v3_vehicules[motorisation] = "Diesel" )
VAR fE = CALCULATE ( [Coût fixe 5 ans],      v3_vehicules[motorisation] = "Électrique" )
VAR vD = CALCULATE ( [Coût variable par km], v3_vehicules[motorisation] = "Diesel" )
VAR vE = CALCULATE ( [Coût variable par km], v3_vehicules[motorisation] = "Électrique" )
RETURN IF ( vD > vE, MAX ( 0, DIVIDE ( fE - fD, ( vD - vE ) * [Durée (ans)] ) ) )
```
```DAX
Économie annuelle (DH) =
DIVIDE (
    CALCULATE ( [TCO 5 ans], v3_vehicules[motorisation] = "Diesel" )
  - CALCULATE ( [TCO 5 ans], v3_vehicules[motorisation] = "Électrique" ),
    [Durée (ans)] )
```
```DAX
Coût diesel / 100 km =
CALCULATE ( SUM ( v3_vehicules[conso] ), v3_vehicules[motorisation] = "Diesel" ) * [Valeur Prix gasoil]
```
```DAX
Coût électrique / 100 km =
CALCULATE ( SUM ( v3_vehicules[conso] ), v3_vehicules[motorisation] = "Électrique" ) * [Valeur Prix kWh]
```
Mesures pour la décomposition :
```DAX
Achat net (prix − revente) = SUMX ( v3_vehicules, v3_vehicules[prix_dh] * ( 1 - v3_vehicules[valeur_residuelle_pct] ) )
Énergie 5 ans = [Coût énergie par km] * [Valeur Km par an] * [Durée (ans)]
Entretien 5 ans = SUM ( v3_vehicules[entretien_dh_km] ) * [Valeur Km par an] * [Durée (ans)]
Assurance et vignette 5 ans = SUMX ( v3_vehicules, v3_vehicules[vignette_dh_an] + v3_vehicules[prix_dh] * v3_vehicules[assurance_pct] ) * [Durée (ans)]
```
(une mesure par ligne)

Formats : `Seuil de rentabilité` → nombre entier avec séparateur de milliers ; `Économie annuelle` → nombre entier ; coûts / 100 km → 1 décimale.

## 5. Visuels (page 16:9, positions en px)

| Visuel | Type | Champs | X | Y | L | H |
|---|---|---|---|---|---|---|
| KPI Seuil | Carte | Seuil de rentabilité (km/an) | 268 | 130 | 180 | 45 |
| KPI Économie | Carte | Économie annuelle (DH) | 534 | 130 | 180 | 45 |
| KPI Diesel/100 km | Carte | Coût diesel / 100 km | 800 | 130 | 180 | 45 |
| KPI Élec/100 km | Carte | Coût électrique / 100 km | 1065 | 130 | 180 | 45 |
| Courbes TCO | **Graphique en courbes** | Axe X : `Axe km[km]` · Axe Y : `TCO selon km` · Légende : `v3_vehicules[vehicule]` | 215 | 235 | 585 | 435 |
| Décomposition | **Barres empilées** | Axe Y : `v3_vehicules[vehicule]` · Valeurs : les 4 mesures « Achat net », « Énergie », « Entretien », « Assurance et vignette » | 830 | 235 | 415 | 200 |
| Segment Comparaison | Liste déroulante, **sélection unique** | `v3_vehicules[paire]` | 16 | 312 | 148 | 56 |
| Curseur Km par an | Segment (curseur, valeur unique) | `Km par an` | 16 | 392 | 148 | 56 |
| Curseur Prix gasoil | Segment (curseur, valeur unique) | `Prix gasoil` | 16 | 472 | 148 | 56 |
| Curseur Prix kWh | Segment (curseur, valeur unique) | `Prix kWh` | 16 | 552 | 148 | 56 |

Le cadre « Hypothèses du modèle » est déjà écrit sur le fond : pas de visuel à ajouter.

### Réglages clés
- **Segment Comparaison** : Paramètres du segment → **Sélection unique** activée. Sans cela, le seuil de rentabilité mélange les deux paires.
- **Courbes TCO** : couleurs : diesel `#5B6B82` (gris), électrique `#22E3A0` (vert) ; épaisseur 3 ; Axe Y : unités **Milliers**.
- **Bonus** : volet **Analytique** (loupe) → **Ligne X** → valeur **fx** = `Seuil de rentabilité (km/an)`, couleur `#F4C430`, étiquette « Seuil ». La ligne verticale suit le croisement des courbes.
- **Décomposition** : couleurs : Achat net `#7C5CFF` · Énergie `#19C3FF` · Entretien `#22E3A0` · Assurance et vignette `#5B6B82`.

## 6. Valeurs attendues (réglages par défaut : 15 000 km/an, gasoil 15,8, kWh 1,17)

| Paire | Seuil | Économie annuelle | Diesel / 100 km | Électrique / 100 km |
|---|---|---|---|---|
| Kia Seltos vs Kia EV3 | **17 196 km/an** | −1 849 DH | 91,6 DH | 17,4 DH |
| Kia Sportage vs BYD Atto 3 | **8 973 km/an** | +5 121 DH | 93,2 DH | 18,3 DH |

Test du curseur **Prix kWh à 4,5** (borne rapide DC) : le seuil passe à **41 862 km/an** (Seltos/EV3) et **23 089 km/an** (Sportage/Atto 3).
