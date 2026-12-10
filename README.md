# Passoires thermiques à Paris — de la donnée à la décision

**Application en ligne : https://kenzo-kouokam-dpe-paris-decision-streamlit-app-sgmurd.streamlit.app**

Depuis le 1ᵉʳ janvier 2025, un logement classé **G** au diagnostic de performance énergétique (DPE) ne peut plus être loué ; les **F** suivront le 1ᵉʳ janvier 2028, les **E** en 2034. Ce projet aide une société qui loue des appartements à Paris à répondre à trois questions :

1. **Combien coûte d'attendre**, et quelle option choisir (ne rien faire, cibler, vendre, tout diagnostiquer) ?
2. **Quels appartements diagnostiquer en premier** quand on ne peut pas tout diagnostiquer en 2027 ?
3. **Jusqu'où faire confiance** à un outil de repérage par apprentissage automatique face à des règles simples et gratuites ?

## Résultats (base complète : 847 298 DPE, juillet 2021 → décembre 2026)

**Part des passoires trouvées en diagnostiquant 20 % du parc** (chaque année prédite par un modèle entraîné sur les années précédentes) :

| Année de test | DPE testés | Part F/G | Outil (gradient boosting) | Régression logistique | « Les plus petits d'abord » | « Avant 1975 » | Écart outil − petits (IC 95 %) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2023 | 179 040 | 18,3 % | **43,7 %** | 42,5 % | 28,3 % | 29,1 % | +14,9 à +15,9 pts |
| 2024 | 237 817 | 12,9 % | **48,5 %** | 50,8 % | 36,6 % | 32,8 % | +11,4 à +12,6 pts |
| 2025 | 179 626 | 16,5 % | **44,0 %** | 42,9 % | 29,5 % | 29,9 % | +13,9 à +15,0 pts |
| 2026 | 125 804 | 20,7 % | **41,7 %** | 38,5 % | 29,9 % | 26,3 % | +11,2 à +12,5 pts |

- L'outil bat la meilleure règle simple **les 4 années**, avec un intervalle de confiance toujours positif.
- Un outil figé (appris une fois sur 2021-2022) perd jusqu'à 3 points en 2026 : **il faut le ré-entraîner chaque année**.
- Variables les plus utiles : surface, période de construction, énergie de chauffage, hauteur sous plafond.

**Chiffrage** (parc de 1 000 appartements, 20,7 % de F/G, capacité de 20 % en 2027, horizon 2027-2031) :

| Option | Coût central | Économie vs inaction | Passoires traitées à temps |
|---|---:|---:|---:|
| Ne rien faire | 5,23 M€ | — | 0 |
| Cibler « avant 1975 » | 4,87 M€ | 353 k€ | 54 |
| Les plus petits d'abord | 4,82 M€ | 406 k€ | 62 |
| **Cibler avec l'outil** | **4,68 M€** | **542 k€** | **86** |
| Vendre les passoires | 11,36 M€ | −6,13 M€ | 0 |

L'outil apporte **+136 k€** par rapport à la règle gratuite (fourchette 107 – 280 k€, négatif dans 0 % des 10 000 tirages) ; il est rentable dès environ 1 640 € d'écart de coût par passoire. **Recommandation : cibler les diagnostics avec l'outil, ré-entraîné chaque année.**

> Dans la version d'origine (export de 50 000 lignes, seulement 1 055 DPE pour 2023-2025), l'avance de l'outil sur la règle des plus petits n'était pas démontrable et l'équipe recommandait la règle gratuite. Sur la base complète, l'avance est nette et stable.


## L'application

| Page | Ce qu'elle fait |
|---|---|
| **Accueil** | Le problème en un écran : répartition des étiquettes, compte à rebours, chiffres clés |
| **Simulateur de décision** | Vos hypothèses (taille du parc, loyer, travaux, capacité…) → coût des 6 options avec fourchettes (10 000 tirages Monte-Carlo), recommandation automatique, sensibilité, valeur de l'outil |
| **Votre parc** | Rejoue le ciblage sur 1 000 vrais DPE ; ou chargez votre propre parc (CSV) et téléchargez la liste priorisée |
| **Carte de Paris** | Part des F/G par arrondissement, animée année par année ; prédit contre réel |
| **La preuve** | Évaluation dans le temps : rappel à budget égal, courbes, intervalles de confiance par bootstrap, calibration, importance des variables |
| **Méthode** | Protocole, limites, conformité (RGPD, AI Act, loi Climat), sources, reproduction |

## Données

- **ADEME — DPE Logements existants (depuis juillet 2021)**, jeu `dpe03existant`, Licence Ouverte 2.0. Tous les DPE d'appartements de Paris (département 75) récupérés par l'API data-fair, sans adresse ni consommation (qui donneraient la réponse).
- **Ville de Paris — Arrondissements**, ODbL.

Les données brutes ne sont pas versionnées (`data/` est ignoré) : le script de collecte les régénère. Les artefacts agrégés utilisés par l'application sont dans `artifacts/`.

## Méthode en bref

- **Cible** : étiquette F ou G. **Variables** : uniquement ce qu'un propriétaire connaît sans nouveau diagnostic (surface, étage, hauteur sous plafond, période et année de construction, énergie et installation de chauffage, eau chaude, logement traversant, inertie, arrondissement).
- **Protocole temporel** : chaque année de test est prédite par un modèle entraîné uniquement sur les années précédentes (ré-entraînement annuel). Un modèle figé sur 2021-2022 mesure la dérive due aux réformes du calcul (2024, 2026).
- **Comparaison à budget égal** : part des passoires trouvées en diagnostiquant 20 % du parc, contre deux règles sans modèle (« les plus petits d'abord », « construit avant 1975 »), avec intervalle de confiance à 95 % par bootstrap.
- **Chiffrage** : taux de repérage × coûts unitaires sourcés (loyers OLAP, travaux, vacance, prix des DPE), 10 000 tirages triangulaires des hypothèses.
- **Modèles** : `HistGradientBoostingClassifier` (catégories natives) et régression logistique (scikit-learn).

## Reproduire

```bash
pip install -r requirements.txt
python src/collect/telecharger_dpe.py   # ~850 000 DPE via l'API ADEME (≈ 30 min)
python src/clean/nettoyer.py
python src/model/modele.py              # règles, modèles, évaluation, artefacts
python src/costing/chiffrage.py         # options, fourchettes, sensibilité
streamlit run streamlit_app.py
```

## Structure

```
src/collect/   collecte par l'API ADEME
src/clean/     nettoyage, variables dérivées, minimisation
src/model/     règles, modèles, évaluation temporelle, artefacts
src/costing/   chiffrage des options, Monte-Carlo, recommandation
app/           application Streamlit (pages, thème, composants)
artifacts/     résultats agrégés lus par l'application
```

## Usage responsable

Le classement sert à **prioriser des travaux**. Il ne doit pas servir à choisir les logements à vendre ni à sélectionner des locataires. Les résultats publiés sont agrégés par arrondissement ; aucun numéro de DPE ni aucune adresse n'est conservé.

## Contexte

Projet réalisé à l'origine en groupe dans le cadre du MBA 2 d'Epitech (module D-DAT-904 « Data to Decision »), puis entièrement reconstruit et élargi à toute la base ADEME parisienne par **Cedric Enzo Kouokam**.

Code sous licence MIT. Données : ADEME (Licence Ouverte 2.0), Ville de Paris (ODbL).
