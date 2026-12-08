# Guide Power BI : Dashboard « Bornes de recharge au Maroc »

## 1. Importer les données (attention à la langue régionale)

Les CSV utilisent le **point** comme séparateur décimal (`33.5731`). Si Power BI est en français, il lit `33.5731` comme un texte, voire comme 335731.

1. **Obtenir les données → Texte/CSV**, puis importer les 4 fichiers de `data/processed/` :
   `dim_bornes.csv`, `fact_connecteurs.csv`, `dim_villes.csv`, `couverture_villes.csv`
2. Cliquer **Transformer les données**. Pour chaque table, sélectionner les colonnes numériques (`latitude`, `longitude`, `puissance_max_kw`, `puissance_kw`, `dist_*`, `distance_ville_km`), puis clic droit → **Modifier le type → Utilisation des paramètres régionaux… → Nombre décimal / Anglais (États-Unis)**.
3. Les colonnes `date_*` : type **Date**, même méthode avec la langue Anglais (États-Unis).
4. Dans `dim_bornes`, le tri de `classe_vitesse` : sélectionner la colonne puis **Outils de colonne → Trier par colonne → ordre_vitesse**.

## 2. Modèle de données (vue Modèle)

```
dim_villes (ville) 1 ──── * dim_bornes (ville)
dim_villes (ville) 1 ──── 1 couverture_villes (ville)
dim_bornes (borne_id) 1 ──── * fact_connecteurs (borne_id)
```

- Les bornes « Hors agglomération » n'ont pas de ville correspondante dans `dim_villes`. C'est normal : elles apparaissent sous « (Vide) » si on filtre par ville.
- Catégorie de données : `latitude` → **Latitude**, `longitude` → **Longitude** (Outils de colonne → Catégorie de données).

## 3. Mesures DAX

Créer une table vide `_Mesures` (Accueil → Entrer des données → OK), puis :

```DAX
Nb sites = COUNTROWS ( dim_bornes )

Nb points de charge = SUM ( dim_bornes[nb_points_charge] )

Nb sites rapides =
CALCULATE ( [Nb sites], dim_bornes[est_rapide] = "Oui" )

% sites rapides = DIVIDE ( [Nb sites rapides], [Nb sites] )

Nb sites opérationnels =
CALCULATE ( [Nb sites], dim_bornes[est_operationnelle] <> "Non" )

Puissance moyenne (kW) = AVERAGE ( dim_bornes[puissance_max_kw] )

Distance moy. entre bornes rapides (km) =
CALCULATE (
    AVERAGE ( dim_bornes[dist_borne_rapide_voisine_km] ),
    dim_bornes[est_rapide] = "Oui"
)

Nb villes sans recharge rapide =
CALCULATE (
    COUNTROWS ( couverture_villes ),
    couverture_villes[dist_borne_rapide_km] > 25
)

Sites cumulés =
VAR _annee = MAX ( dim_bornes[annee_ajout_ocm] )
RETURN
    CALCULATE (
        [Nb sites],
        dim_bornes[annee_ajout_ocm] <= _annee,
        REMOVEFILTERS ( dim_bornes[annee_ajout_ocm] )
    )
```

Formats : `% sites rapides` en pourcentage avec 0 décimale, distances avec 0 décimale.

## 4. Pages du dashboard

### Page 1 : Vue d'ensemble
| Zone | Visuel | Champs |
|---|---|---|
| Haut | 4 cartes KPI | Nb sites · Nb points de charge · % sites rapides · Nb villes sans recharge rapide |
| Gauche (grand) | **Carte Azure Maps** (bulles) | Latitude/Longitude ; Taille = nb_points_charge ; Légende = classe_vitesse |
| Droite haut | Barres horizontales | Axe = ville, Valeur = Nb sites (Top 10, filtre « Hors agglomération » exclu) |
| Droite bas | Anneau | Légende = operateur, Valeur = Nb sites |
| Segments | Région · Opérateur · Classe de vitesse |

### Page 2 : Déserts de recharge (le message clé)
| Zone | Visuel | Champs |
|---|---|---|
| Gauche | Carte Azure Maps | Table `couverture_villes` : lat/long ; Légende = statut_couverture |
| Droite | Barres horizontales triées | Axe = ville, Valeur = dist_borne_rapide_km |
| Bas | Tableau | ville · region · nb_sites_25km · nb_sites_rapides_25km · dist_borne_rapide_km · statut_couverture, avec mise en forme conditionnelle (rouge > 100 km) |

Couleurs conseillées pour `statut_couverture` : vert `#2E7D32` · jaune `#F9A825` · orange `#EF6C00` · rouge `#C62828`.

### Page 3 : Technologie et croissance
- Barres empilées : Axe = classe_vitesse, Valeur = Nb sites, Légende = operateur
- Colonnes : `fact_connecteurs[type_connecteur]` × somme de `quantite`
- Courbe : Axe = annee_ajout_ocm, Valeur = Sites cumulés

> ⚠️ `annee_ajout_ocm` correspond à la date d'**ajout dans OpenChargeMap**, pas à la mise en service réelle. Indique-le en note de bas de page.

## 5. Si le visuel Carte est grisé
Fichier → Options → Paramètres globaux → Sécurité → cocher **« Utiliser les visuels Carte et Carte choroplèthe »** (ou Azure Maps). Dans une organisation, l'administrateur peut l'avoir désactivé.

## 6. Limites à mentionner (honnêteté = crédibilité sur LinkedIn)
- OpenChargeMap est **participatif** : certaines bornes manquent ou ne sont plus à jour. La colonne `date_derniere_verif` permet de le montrer.
- Les distances sont **à vol d'oiseau**, pas des distances routières.
- Une ville est « couverte » dès qu'une borne se trouve à moins de 25 km de son centre.
