#  SantéMap – Melun Val de Seine

> Outil d'aide à l'orientation des patients et à l'accès aux soins sur le territoire de la Communauté d'Agglomération Melun Val de Seine.

Projet réalisé dans le cadre du **Challenge Open Data Étudiant** organisé par l'Agglomération Melun Val de Seine.

---

## Objectif

Permettre à chaque habitant du territoire de :
- Trouver rapidement un professionnel de santé près de chez lui
- Identifier les praticiens en **Secteur 1** (sans dépassement d'honoraires)
- Estimer le **coût réel** d'une consultation avant de prendre rendez-vous
- Visualiser les **zones sous-dotées** en médecins généralistes

## Fonctionnalités

-  Carte interactive avec tous les professionnels de santé du territoire
-  Filtres par commune, spécialité et secteur de conventionnement
-  Simulateur de reste à charge (Secteur 1 vs Secteur 2)
-  Statistiques territoriales et détection des zones sous-dotées

##  Technologies

| Outil | Rôle |
|---|---|
| Python | Langage principal |
| Streamlit | Interface web |
| Requests | Appels à l'API open data |
| Pandas | Traitement des données |
| Folium | Carte interactive |

##  Source des données

Données issues de l'API open data de la CA Melun Val de Seine :
[data.melunvaldeseine.fr](https://data.melunvaldeseine.fr/explore/dataset/annuaire-sante-liste-localisation-et-tarifs-des-professionnels-de-sante/)

Les données sont mises à jour automatiquement le 1er de chaque mois par l'Assurance Maladie.

##  Installation

```bash
# Cloner le dépôt
git clone https://github.com/TONPSEUDO/santemap-melun.git
cd santemap-melun

# Installer les dépendances
pip install streamlit pandas folium streamlit-folium requests

# Ou bien
pip install -r requirements.txt

# Lancer l'application
streamlit run app.py
```

> Sur Windows : `py -m streamlit run app.py`

##  Équipe

| Nom | Rôle |
|---|---|
| Sofian LAHLOU | Développement & intégration API |
| Aurèle CROS-GRISONI | Traitement des données & statistiques |
| Victor DE OLIVEIRA-GIBERT | Interface & cartographie |

Licence Informatique – Challenge Open Data Étudiant, Agglomération Melun Val de Seine

---

*Projet pédagogique – données fournies à titre indicatif.*