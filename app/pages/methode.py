import json

import streamlit as st

from app import commun as c

s = c.stats()
journal = json.loads((c.ART / "journal_nettoyage.json").read_text())

c.kicker("Méthode · limites · conformité")
st.title("Comment c'est construit, et jusqu'où y croire")

etapes = [
    ("1. Collecter", f"{c.entier(journal['lignes brutes'])} DPE d'appartements parisiens via l'API de l'ADEME, "
                     "sans adresse ni résultat du calcul."),
    ("2. Nettoyer", f"Doublons, DPE remplacés, étiquettes et surfaces aberrantes retirés : "
                    f"{c.entier(journal['lignes finales'])} DPE gardés."),
    ("3. Apprendre", "Un modèle par année de test, entraîné seulement sur les années d'avant."),
    ("4. Comparer", "À budget égal, contre deux règles sans modèle, avec intervalles de confiance."),
    ("5. Chiffrer", "Taux de repérage × coûts unitaires sourcés, 10 000 tirages des hypothèses."),
]
for col, (t, d) in zip(st.columns(5), etapes):
    with col:
        st.markdown(f'<div class="etape"><b>{t}</b><br>{d}</div>', unsafe_allow_html=True)

st.write("")
t1, t2, t3, t4 = st.tabs(["Hypothèse et protocole", "Limites", "Conformité et éthique", "Sources et reproduction"])

with t1:
    st.markdown(f"""
**Décideur.** Le directeur du patrimoine d'une société (foncière, bailleur institutionnel) qui loue des appartements à Paris.

**Risque d'inaction.** Loi Climat et résilience : un logement G ne peut plus être loué depuis le 1<sup>er</sup> janvier 2025,
un F à partir du 1<sup>er</sup> janvier 2028, un E en 2034, à chaque nouveau bail, renouvellement ou reconduction.
Les loyers des F et G sont gelés depuis août 2022.

**Hypothèse testée.** Au moins 15 % des appartements parisiens sont F ou G, et un outil de repérage les trouve mieux
que les règles simples, à budget de diagnostics égal, sur plusieurs années de test.
**Critère de rejet :** moins de 15 % de F/G, ou un outil qui ne bat pas la meilleure règle de façon stable.

**Variables.** Uniquement ce qu'un propriétaire sait sans nouveau diagnostic : surface, étage, hauteur sous plafond,
période et année de construction, énergie et installation de chauffage, eau chaude, logement traversant, inertie,
arrondissement. Aucune consommation ni émission (elles donneraient la réponse : fuite de données).

**Protocole.** Pour chaque année de test ({", ".join(map(str, s["annees_test"]))}), l'outil (gradient boosting) et une
régression logistique sont entraînés sur toutes les années précédentes. Mesure : part des F/G trouvés en diagnostiquant
une part donnée du parc (rappel à budget égal). L'accuracy n'est pas utilisée : avec 18 % de F/G, ne signaler personne
donnerait 82 %.

**Références sans modèle.** « Construit avant 1975 » (du plus ancien au plus récent, ex æquo tirés au hasard)
et « les plus petits d'abord » (surface croissante).
""", unsafe_allow_html=True)

with t2:
    st.markdown(f"""
- **Prédictible n'est pas causal.** L'outil repère des appartements probablement F/G ; il ne dit pas ce qu'une rénovation
  changerait. Les coûts de travaux viennent d'études externes.
- **Une cible qui bouge.** Les réformes de juillet 2024 (petites surfaces) et de janvier 2026 (coefficient de l'électricité
  de 2,3 à 1,9) améliorent des étiquettes sans travaux. Part de F/G selon le régime de calcul :
  {", ".join(f"{k} : {c.pct(v)}" for k, v in s["part_fg_par_regime"].items())}.
  Un outil figé se décale de la réalité (voir « La preuve », onglet calibration) ; il faut le ré-entraîner chaque année.
- **Population couverte.** Les DPE sont faits à la vente ou à la location : le parc d'une société peut être plus récent ou déjà rénové.
- **DPE générés à partir de l'immeuble.** Ils ne décrivent pas l'appartement lui-même et sont les plus mal prédits.
- **Données saisies telles quelles** par les diagnostiqueurs, publiées sans correction par l'ADEME.
- **Un modèle simple de la vacance.** Un locataire peut rester et exiger les travaux : le coût prend alors la forme d'une
  baisse de loyer et d'un risque juridique plutôt que d'une vacance.
- **Valeurs manquantes** (après nettoyage) : {", ".join(f"{k} {v} %" for k, v in list(journal["valeurs manquantes (%)"].items())[:6])}.
""")

with t3:
    st.markdown("""
| Cadre | Ce qui s'applique | Conséquence |
|---|---|---|
| Loi Climat et résilience | Interdiction de louer G (2025), F (2028), E (2034) ; gel des loyers F/G ; le locataire peut exiger les travaux | Le risque juridique s'ajoute à la vacance |
| Encadrement des loyers (Paris) | Loyers plafonnés après travaux | La rénovation se justifie par les loyers préservés, pas par une hausse |
| Copropriété | Travaux sur parties communes votés en assemblée générale | Délais à anticiper dès le printemps 2027 |
| RGPD | Le classement croise logements et dates de bail, liés à des locataires | Registre des traitements, minimisation, information des locataires ; 5 k€ puis 1 k€/an si l'outil est adopté |
| AI Act (UE 2024/1689) | L'outil évalue des bâtiments, pas des personnes : hors annexe III | Risque minimal, formation des utilisateurs (art. 4) ; à revoir s'il servait à choisir des locataires |
| Données | ADEME sous Licence Ouverte 2.0 ; contours Ville de Paris sous ODbL | Réutilisation autorisée avec mention des sources |

**Qui est affecté.** Les locataires des petits logements (étudiants, jeunes actifs, personnes seules) sont en tête de
liste : c'est favorable s'ils obtiennent des travaux, défavorable si le classement sert à vendre. Le classement est
réservé à la priorisation des travaux. La collectivité gagne des logements remis plus vite sur un marché très tendu.

**Données personnelles dans ce projet.** Adresses, coordonnées et numéros de DPE (qui renvoient à une fiche publique
localisée) sont retirés dès la collecte ou le nettoyage. Les résultats ne sont publiés qu'agrégés par arrondissement,
avec au moins 10 DPE. Un fichier chargé dans « Votre parc » reste dans la session et n'est jamais enregistré.
""")

with t4:
    st.markdown(f"""
**Sources**
- ADEME, *DPE Logements existants (depuis juillet 2021)*, jeu `dpe03existant`, Licence Ouverte 2.0 — extraction par API ({journal["periode"][0]} → {journal["periode"][1]}).
- Ville de Paris, *Arrondissements*, ODbL.
- OLAP / ANIL, loyers du parc privé (24,2 €/m² à Paris) · Notaires du Grand Paris (9 600 €/m²) · Optimmo (230 €/m²) et Ithaque (742 €/m²) pour la rénovation vers D · Kiwidiag (188 € le DPE) · Service-Public.fr et Caf (calendrier, gel des loyers) · Commission européenne, AI Act.

**Reproduire**
```bash
pip install -r requirements.txt
python src/collect/telecharger_dpe.py   # ~850 000 DPE via l'API ADEME
python src/clean/nettoyer.py
python src/model/modele.py              # règles, modèles, évaluation, artefacts
python src/costing/chiffrage.py         # options, fourchettes, sensibilité
streamlit run streamlit_app.py
```

**Ce qui a changé depuis la version de l'école.** L'export de l'interface ADEME plafonnait à 50 000 lignes non tirées
au hasard, avec seulement 1 055 DPE pour 2023-2025 : impossible de trancher entre l'outil et la règle des plus petits.
Cette version télécharge toute la base parisienne par l'API, teste chaque année séparément, ajoute des intervalles de
confiance, un outil ré-entraîné chaque année, une carte et le classement d'un parc réel.
""")
