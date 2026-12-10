import plotly.express as px
import streamlit as st

from app import commun as c

s = c.stats()
carte = c.lire("carte_arrondissements.csv").astype({"arrondissement": int})
pred = c.lire("arrondissements_predits.csv").astype({"arrondissement": int})
geo = c.geojson()


def fond(fig):
    """Carte vectorielle sans fond de tuiles : nette partout, sans WebGL."""
    fig.update_geos(fitbounds="locations", visible=False, bgcolor="rgba(0,0,0,0)")
    fig.update_traces(marker_line_color="white", marker_line_width=1.5)


ECHELLE = [[0, c.DPE["B"]], [0.35, c.DPE["D"]], [0.65, c.DPE["F"]], [1, c.DPE["G"]]]

c.kicker("Carte de Paris · part des appartements F/G par arrondissement")
st.title("Où sont les passoires ?")

vue = st.segmented_control("Vue", ["Évolution dans le temps", "Réel contre prédit"], default="Évolution dans le temps")

if vue == "Évolution dans le temps":
    carte = carte.sort_values(["annee", "arrondissement"])
    fig = px.choropleth(
        carte, geojson=geo, locations="arrondissement", featureidkey="properties.arrondissement",
        color="part_fg", animation_frame="annee", color_continuous_scale=ECHELLE,
        range_color=(0.05, 0.40), hover_data={"n": ":,", "surface_mediane": ":.0f", "part_fg": ":.1%"},
        labels={"part_fg": "Part F/G", "n": "DPE", "surface_mediane": "Surface médiane (m²)",
                "annee": "Année", "arrondissement": "Arrondissement"})
    fond(fig)
    fig.update_layout(height=620, margin=dict(l=0, r=0, t=0, b=0), coloraxis_colorbar=dict(tickformat=".0%", title=""))
    st.plotly_chart(fig, use_container_width=True, config=c.CONFIG_GRAPHE)
    c.note("Appuyez sur ▶ pour voir l'évolution. Les variations mêlent rénovations réelles, changement des logements "
           "mis en vente ou en location, et réformes du calcul (petites surfaces en juillet 2024, électricité en "
           "janvier 2026), qui améliorent des étiquettes sans travaux. Seuls les arrondissements avec au moins 10 DPE dans l'année sont affichés.")
    der = carte[carte.annee == s["annee_ref"]].sort_values("part_fg", ascending=False)
    g, d = st.columns(2)
    with g:
        a = der.iloc[0]
        c.carte(f"{int(a.arrondissement)}ᵉ", f"le plus touché en {s['annee_ref']} : {c.pct(a.part_fg)} de F/G, "
                f"surface médiane {a.surface_mediane:.0f} m²", "accent")
    with d:
        a = der.iloc[-1]
        c.carte(f"{int(a.arrondissement)}ᵉ", f"le moins touché en {s['annee_ref']} : {c.pct(a.part_fg)} de F/G, "
                f"surface médiane {a.surface_mediane:.0f} m²", "vert")
else:
    an = st.select_slider("Année de test", options=sorted(pred.annee.unique()), value=pred.annee.max())
    x = pred[pred.annee == an].copy()
    x["ecart"] = x.predit - x.reel
    g, d = st.columns([1.2, 1])
    with g:
        fig = px.choropleth(
            x, geojson=geo, locations="arrondissement", featureidkey="properties.arrondissement", color="ecart",
            color_continuous_scale=[[0, "#2B6CB0"], [0.5, "#F7F3EC"], [1, c.ACCENT]], range_color=(-0.12, 0.12),
            hover_data={"reel": ":.1%", "predit": ":.1%", "n": ":,", "ecart": ":+.1%"},
            labels={"ecart": "Prédit − réel", "reel": "Réel", "predit": "Prédit", "n": "DPE"})
        fond(fig)
        fig.update_layout(height=520, margin=dict(l=0, r=0, t=0, b=0),
                          coloraxis_colorbar=dict(tickformat="+.0%", title=""))
        st.plotly_chart(fig, use_container_width=True, config=c.CONFIG_GRAPHE)
    with d:
        fig = px.scatter(x, x="reel", y="predit", size="n", text="arrondissement", size_max=34,
                         color_discrete_sequence=[c.ENCRE],
                         labels={"reel": "Part F/G réelle", "predit": "Part F/G prédite"})
        lim = [0, max(x.reel.max(), x.predit.max()) * 1.1]
        fig.add_shape(type="line", x0=0, y0=0, x1=lim[1], y1=lim[1], line=dict(color="#BBB", dash="dot"))
        fig.update_traces(textfont=dict(color="white", size=10), marker=dict(opacity=.85))
        fig.update_layout(height=520, xaxis_tickformat=".0%", yaxis_tickformat=".0%", xaxis_range=lim, yaxis_range=lim)
        st.plotly_chart(fig, use_container_width=True, config=c.CONFIG_GRAPHE)
    c.note("Au-dessus de la diagonale, l'outil surestime le risque. Prédictions publiées uniquement agrégées par "
           "arrondissement (au moins 10 DPE), jamais par logement. Contours des "
           "arrondissements : Ville de Paris (ODbL).")
