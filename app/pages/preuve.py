import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app import commun as c

s = c.stats()
res = c.lire("resultats.csv")
courbes = c.lire("courbes_rappel.csv")
calib = c.lire("calibration_groupes.csv")
imp = c.lire("importance_variables.csv")
annees = s["annees_test"]

c.kicker("Pour le jury technique · évaluation dans le temps")
st.title("L'outil bat-il les règles simples ?")
st.markdown(
    "Chaque année de test est prédite par un outil entraîné **uniquement sur les années précédentes**, "
    "comme il le serait en usage réel. On compare, **à budget de diagnostics égal**, la part des passoires "
    "trouvées par l'outil, par une régression logistique et par deux règles sans modèle.")

perf = res[res.methode.isin(c.METHODES)].copy()
ecart = res[res.methode == "ecart_outil_petits"].set_index("annee")

# ------------------------------------------------------------------ verdict automatique
r20 = perf.pivot(index="annee", columns="methode", values="rappel_20")
gagne = (r20["outil"] > r20["petits"]).sum()
sur = ecart[ecart.ic_bas > 0].index.tolist()
if gagne == len(r20) and len(sur) == len(r20):
    c.verdict(f"L'outil bat la meilleure règle les {len(r20)} années de test.",
              "Son avance reste positive dans l'intervalle de confiance à 95 % chaque année : elle n'est pas due au hasard.",
              "succes")
elif gagne > 0:
    c.verdict(f"L'outil bat la meilleure règle {gagne} année(s) sur {len(r20)}.",
              f"Avance statistiquement sûre en : {', '.join(map(str, sur)) or 'aucune année'}. "
              "Une avance qui ne tient pas d'une année à l'autre ne suffit pas à fonder une décision.", "prudence")
else:
    c.verdict("La règle « les plus petits d'abord » fait au moins aussi bien que l'outil.",
              "Un modèle qui ne bat pas sa référence n'est pas un échec : c'est un résultat.", "info")

t1, t2, t3, t4 = st.tabs(["Année par année", "Courbes de repérage", "Hasard ou pas ?", "Erreurs et calibration"])

with t1:
    fig = go.Figure()
    for m in ["outil", "logit", "petits", "avant1975", "outil_fige"]:
        nom, coul = c.METHODES[m]
        x = perf[perf.methode == m]
        fig.add_trace(go.Scatter(x=x.annee, y=x.rappel_20, name=nom, mode="lines+markers",
                                 line=dict(color=coul, width=3.5 if m in ("outil", "petits") else 2,
                                           dash="dot" if m == "outil_fige" else "solid"),
                                 marker=dict(size=9), hovertemplate="%{x} : %{y:.1%}<extra>" + nom + "</extra>"))
    fig.update_layout(height=400, yaxis_tickformat=".0%", yaxis_title="Passoires trouvées avec 20 % du parc",
                      xaxis=dict(tickmode="array", tickvals=annees))
    st.plotly_chart(fig, use_container_width=True, config=c.CONFIG_GRAPHE)
    tab = perf.assign(Méthode=perf.methode.map(lambda m: c.METHODES[m][0]))
    tab = tab[["annee", "Méthode", "n", "part_fg", "rappel_20", "precision_20", "auc_pr", "auc_roc"]].rename(columns={
        "annee": "Année de test", "n": "DPE testés", "part_fg": "Part F/G", "rappel_20": "Rappel à 20 %",
        "precision_20": "Précision à 20 %", "auc_pr": "AUC PR", "auc_roc": "AUC ROC"})
    st.dataframe(tab.style.format({"Part F/G": "{:.1%}", "Rappel à 20 %": "{:.1%}", "Précision à 20 %": "{:.1%}",
                                   "AUC PR": "{:.3f}", "AUC ROC": "{:.3f}", "DPE testés": "{:,.0f}"}),
                 hide_index=True, use_container_width=True, height=330)
    c.note("La courbe violette en pointillés est l'outil figé, appris une fois pour toutes sur 2021-2022 : "
           "l'écart avec l'outil ré-entraîné chaque année mesure ce que coûtent les réformes du DPE.")

with t2:
    an = st.segmented_control("Année de test", annees, default=annees[-1])
    budget = st.slider("Part du parc que vous pouvez diagnostiquer (%)", 1, 100, 20)
    fig = go.Figure()
    for m in ["outil", "logit", "petits", "avant1975"]:
        nom, coul = c.METHODES[m]
        x = courbes[(courbes.annee == an) & (courbes.methode == m)]
        fig.add_trace(go.Scatter(x=[0, *x.budget], y=[0, *x.rappel], name=nom, mode="lines",
                                 line=dict(color=coul, width=3 if m in ("outil", "petits") else 2),
                                 hovertemplate="%{x} % du parc : %{y:.1%} des F/G<extra>" + nom + "</extra>"))
    fig.add_trace(go.Scatter(x=[0, 100], y=[0, 1], name="Tirage au hasard", mode="lines",
                             line=dict(color="#CCC", dash="dot")))
    fig.add_vline(x=budget, line_color=c.ACCENT, line_dash="dash")
    fig.update_layout(height=430, xaxis_title="Part du parc diagnostiquée (%)", yaxis_title="Part des F/G trouvés",
                      yaxis_tickformat=".0%")
    st.plotly_chart(fig, use_container_width=True, config=c.CONFIG_GRAPHE)
    cols = st.columns(4)
    for col, m in zip(cols, ["outil", "logit", "petits", "avant1975"]):
        x = courbes[(courbes.annee == an) & (courbes.methode == m) & (courbes.budget == budget)]
        with col:
            c.carte(c.pct(x.rappel.iloc[0]), f"{c.METHODES[m][0]} — passoires trouvées",
                    "accent" if m == "petits" else "encre")

with t3:
    e = ecart.reset_index()
    fig = go.Figure(go.Scatter(
        x=e.annee, y=(e.ic_bas + e.ic_haut) / 2, mode="markers",
        error_y=dict(type="data", symmetric=False, array=e.ic_haut - (e.ic_bas + e.ic_haut) / 2,
                     arrayminus=(e.ic_bas + e.ic_haut) / 2 - e.ic_bas, color=c.ENCRE, thickness=2, width=10),
        marker=dict(size=12, color=[c.VERT if b > 0 else c.ACCENT for b in e.ic_bas]),
        hovertemplate="%{x} : écart de %{y:.1%}<extra></extra>"))
    fig.add_hline(y=0, line_color="#333", line_dash="dot", annotation_text="aucune différence")
    fig.update_layout(height=380, yaxis_tickformat="+.0%", xaxis=dict(tickmode="array", tickvals=annees),
                      yaxis_title="Outil − « plus petits d'abord » (points de rappel à 20 %)")
    st.plotly_chart(fig, use_container_width=True, config=c.CONFIG_GRAPHE)
    c.note("Intervalle à 95 % obtenu en rééchantillonnant 400 fois les DPE de chaque année de test. "
           "Vert : l'intervalle reste au-dessus de zéro, l'avance de l'outil n'est pas due au hasard cette année-là.")

with t4:
    g, d = st.columns([1.3, 1])
    with g:
        an2 = st.segmented_control("Année", annees, default=annees[-1], key="an_calib")
        x = calib[calib.annee == an2]
        fig = go.Figure()
        fig.add_trace(go.Bar(name="Part réelle", x=x.groupe, y=x.reel, marker_color=c.ENCRE))
        fig.add_trace(go.Bar(name="Prédite (outil ré-entraîné)", x=x.groupe, y=x.predit, marker_color=c.ACCENT))
        fig.add_trace(go.Bar(name="Prédite (outil figé 2021-22)", x=x.groupe, y=x.predit_fige, marker_color="#C9B6EE"))
        fig.update_layout(barmode="group", height=400, yaxis_tickformat=".0%", yaxis_title="Part F/G")
        st.plotly_chart(fig, use_container_width=True, config=c.CONFIG_GRAPHE)
    with d:
        top = imp.head(8).iloc[::-1]
        noms = {"surface_habitable_logement": "Surface", "periode_construction": "Période de construction",
                "annee_construction": "Année de construction", "type_energie_principale_chauffage": "Énergie de chauffage",
                "type_installation_chauffage": "Installation de chauffage", "type_installation_ecs": "Eau chaude",
                "hauteur_sous_plafond": "Hauteur sous plafond", "arrondissement": "Arrondissement",
                "numero_etage_appartement": "Étage", "nombre_niveau_immeuble": "Niveaux de l'immeuble",
                "logement_traversant": "Logement traversant", "classe_inertie_batiment": "Inertie du bâtiment"}
        fig = go.Figure(go.Bar(x=top.part, y=top.variable.map(noms), orientation="h", marker_color=c.ENCRE,
                               hovertemplate="%{y} : %{x:.0%}<extra></extra>"))
        fig.update_layout(height=400, title="Ce qui aide l'outil à prédire", xaxis_tickformat=".0%")
        st.plotly_chart(fig, use_container_width=True, config=c.CONFIG_GRAPHE)
    c.note("Importance par permutation sur la dernière année de test. Elle dit ce qui aide à prédire, pas ce qui "
           "cause une mauvaise étiquette : un logement ancien est mal classé parce qu'il est rarement isolé, et "
           "le calcul du DPE pénalise lui-même les petites surfaces.")
