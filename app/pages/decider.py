from dataclasses import asdict, replace

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app import commun as c
from src.costing.chiffrage import OPTIONS, Hypotheses, central, charger_courbes, resume, sensibilite, simuler

s = c.stats()
courbes = c.lire("courbes_rappel.csv")
annees = s["annees_test"]

# ------------------------------------------------------------------ hypothèses (barre latérale)
with st.sidebar:
    st.markdown("### Vos hypothèses")
    st.caption("Chaque curseur démarre sur notre scénario central.")
    n = st.slider("Appartements loués à Paris", 100, 10_000, 1000, 100)
    part = st.slider("Part de passoires F/G (%)", 5.0, 40.0, round(s["part_fg_par_annee"][str(s["annee_ref"])] * 100, 1), 0.5,
                     help=f"Mesurée sur les DPE parisiens de {s['annee_ref']}.")
    cap = st.slider("Part du parc diagnosticable et rénovable en 2027 (%)", 5, 100, 20, 5,
                    help="L'hypothèse dont tout dépend : diagnostiqueurs, entreprises, votes de copropriété.")
    st.markdown("##### Marché et travaux")
    loyer = st.slider("Loyer (€/m²/mois)", 15.0, 40.0, 24.2, 0.1)
    reno = st.slider("Rénovation jusqu'à la classe D (€/m²)", 200, 1000, 450, 10)
    surcout = st.slider("Surcoût des travaux en urgence (%)", 0, 40, 15, 1)
    vac = st.slider("Mois sans locataire si on attend l'échéance du bail", 1, 18, 6, 1)
    decote = st.slider("Décote à la vente d'une passoire (%)", 5, 30, 15, 1)
    st.markdown("##### Taux de repérage")
    annee = st.selectbox("Année de test de référence", annees[::-1],
                         help="Les tirages utilisent toutes les années de test ; l'année choisie fixe le scénario central.")

h = Hypotheses(n_appartements=n, part_fg=part / 100, capacite=cap / 100, loyer=loyer, renovation=reno,
               surcout_urgence=surcout / 100, vacance_tard=vac, decote=decote / 100,
               surface=round(s["surface_moyenne_fg"], 1))


@st.cache_data(show_spinner="Calcul de 10 000 scénarios…")
def calculer(hd: dict, annee: int):
    h = Hypotheses(**hd)
    cb = charger_courbes()
    r = resume(h, cb, annee, n=10_000)
    sim = simuler(h, cb, n=10_000)
    gain = (sim["petits"]["cout"] - sim["outil"]["cout"])
    return r, gain


r, gain_outil = calculer(asdict(h), annee)
opt = r["options"]
reco = r["recommandation"]

# ------------------------------------------------------------------ verdict
c.kicker("Simulateur de décision · horizon 2027-2031")
st.title("Que coûte d'attendre, et que faire ?")
titres = {"petits": "Diagnostiquez d'abord les plus petits appartements.",
          "outil": "Ciblez les diagnostics avec l'outil de repérage.",
          "tout": "Diagnostiquez tout le parc en 2027."}
c.verdict(titres[reco["option"]], reco["texte"], reco["ton"])

k1, k2, k3, k4 = st.columns(4)
with k1:
    c.carte(c.eur(opt["inaction"]["cout"]), "coût de l'inaction sur 5 ans", "encre",
            f"8 cas sur 10 : {c.eur(opt['inaction']['p10'])} – {c.eur(opt['inaction']['p90'])}")
with k2:
    o = opt[reco["option"]]
    c.carte(c.eur(o["economie"]), "économisés par la recommandation", "vert",
            f"8 cas sur 10 : {c.eur(o['economie_p10'])} – {c.eur(o['economie_p90'])}")
with k3:
    c.carte(f"{o['a_temps']:.0f} / {r['n_fg']:.0f}", "passoires traitées avant leur échéance de bail", "accent")
with k4:
    ecart = r["ecart_unitaire"]
    c.carte(c.eur(ecart), "évités par passoire repérée à temps (travaux planifiés, vacance courte)", "encre")

st.write("")
onglets = st.tabs(["Les options", "Une passoire, deux destins", "Selon votre capacité",
                   "Ce qui fait basculer", "L'outil vaut-il son coût ?"])

# ------------------------------------------------------------------ 1. options
with onglets[0]:
    ordre = ["vendre", "inaction", "avant1975", "outil", "petits", "tout"]
    couleurs = {k: "#C9C1B4" for k in ordre}
    couleurs["vendre"] = c.DPE["G"]
    couleurs["tout"] = c.VERT
    couleurs[reco["option"]] = c.ACCENT
    fig = go.Figure()
    for k in ordre:
        v = opt[k]
        fig.add_trace(go.Bar(
            y=[OPTIONS[k] + ("  ★" if k == reco["option"] else "")], x=[v["cout"]], orientation="h",
            marker_color=couleurs[k], showlegend=False,
            error_x=dict(type="data", symmetric=False, array=[v["p90"] - v["cout"]],
                         arrayminus=[v["cout"] - v["p10"]], color="#55607A", thickness=1.3, width=6),
            hovertemplate=f"<b>{OPTIONS[k]}</b><br>central : {c.eur(v['cout'])}<br>"
                          f"8 cas sur 10 : {c.eur(v['p10'])} – {c.eur(v['p90'])}<extra></extra>"))
        fig.add_annotation(x=v["p90"], y=OPTIONS[k] + ("  ★" if k == reco["option"] else ""),
                           text=f"<b>{c.eur(v['cout'])}</b>", showarrow=False, xanchor="left", xshift=8,
                           font=dict(size=13, color=c.ENCRE))
    fig.update_layout(height=380, xaxis_title="Coût total 2027-2031 · barre : scénario central · trait : 8 cas sur 10",
                      xaxis_tickformat="~s", xaxis_ticksuffix=" €",
                      xaxis_range=[0, max(v["p90"] for v in opt.values()) * 1.16])
    st.plotly_chart(fig, use_container_width=True, config=c.CONFIG_GRAPHE)

    tab = pd.DataFrame([{
        "Option": OPTIONS[k], "Coût central": c.eur(v["cout"]), "8 cas sur 10": f"{c.eur(v['p10'])} – {c.eur(v['p90'])}",
        "Économie vs inaction": c.eur(v["economie"]) if k != "inaction" else "—",
        "Ponctuel": c.eur(v["ponctuel"]), "Récurrent (5 ans)": c.eur(v["recurrent"]),
        "Traitées à temps": f"{v['a_temps']:.0f}", "Locataires en logement non conforme": f"{v['locataires_non_conformes']:.0f}",
        "Mois de vacance": f"{v['mois_vacance']:.0f}",
    } for k, v in opt.items()])
    st.dataframe(tab, hide_index=True, use_container_width=True)
    c.note("Vendre compare une perte patrimoniale ponctuelle (la décote) à des coûts sur cinq ans : c'est un ordre "
           "de grandeur. Montants non actualisés, sans aide publique (MaPrimeRénov' bailleurs est réservée aux "
           "particuliers très modestes). Coûts de l'outil : 15 k€ de mise en place, 5 k€ de conformité, 4 k€ par an.")
    st.download_button("Télécharger ce scénario (CSV)", tab.to_csv(index=False).encode("utf-8"),
                       "scenario_passoires.csv", "text/csv")

# ------------------------------------------------------------------ 2. une passoire
with onglets[1]:
    surf = h.surface
    temps = dict(Travaux=surf * h.renovation, Surcoût=0, Vacance=surf * h.vacance_temps * h.loyer)
    tard = dict(Travaux=surf * h.renovation, Surcoût=surf * h.renovation * h.surcout_urgence,
                Vacance=surf * h.vacance_tard * h.loyer)
    fig = go.Figure()
    for poste, coul in [("Travaux", c.ENCRE), ("Surcoût", c.DPE["F"]), ("Vacance", c.ACCENT)]:
        fig.add_trace(go.Bar(name={"Vacance": "Loyers perdus", "Surcoût": "Surcoût d'urgence"}.get(poste, poste),
                             x=["Traitée à temps", "Découverte à l'échéance du bail"],
                             y=[temps[poste], tard[poste]], marker_color=coul,
                             hovertemplate="%{y:,.0f} €<extra>" + poste + "</extra>"))
    t1, t2 = sum(temps.values()), sum(tard.values())
    fig.add_annotation(x=0, y=t1, text=f"<b>{c.eur(t1)}</b>", showarrow=False, yshift=14)
    fig.add_annotation(x=1, y=t2, text=f"<b>{c.eur(t2)}</b>", showarrow=False, yshift=14)
    fig.update_layout(barmode="stack", height=380, yaxis_title=f"€ pour une passoire de {surf:.0f} m²", bargap=.45)
    g, d = st.columns([1.4, 1])
    with g:
        st.plotly_chart(fig, use_container_width=True, config=c.CONFIG_GRAPHE)
    with d:
        st.markdown(f"#### {c.eur(t2 - t1)} d'écart par appartement")
        st.markdown(f"Une passoire découverte à la fin de son bail ne peut pas être relouée : les travaux se font "
                    f"dans l'urgence (+{h.surcout_urgence:.0%}) et le logement reste vide environ "
                    f"**{h.vacance_tard:.0f} mois**. Traitée à temps, elle est rénovée entre deux locataires.")
        st.markdown(f"Sur **{r['n_fg']:.0f} passoires**, la part du coût de l'inaction due au seul fait d'attendre "
                    f"est de **{c.eur(r['n_fg'] * (t2 - t1))}** ; le reste, ce sont des travaux à faire de toute façon.")

# ------------------------------------------------------------------ 3. capacité
with onglets[2]:
    caps = np.arange(5, 101, 5)
    lignes = []
    for cp in caps:
        cc = central(replace(h, capacite=cp / 100), courbes, annee)
        for m in ("petits", "outil", "avant1975"):
            lignes.append({"cap": cp, "m": m, "eco": cc["inaction"]["cout"] - cc[m]["cout"]})
        lignes.append({"cap": cp, "m": "tout", "eco": cc["inaction"]["cout"] - cc["tout"]["cout"]})
    dd = pd.DataFrame(lignes)
    fig = go.Figure()
    for m, (nom, coul) in {"outil": c.METHODES["outil"], "petits": c.METHODES["petits"],
                           "avant1975": c.METHODES["avant1975"], "tout": ("Tout diagnostiquer", c.VERT)}.items():
        x = dd[dd.m == m]
        fig.add_trace(go.Scatter(x=x.cap, y=x.eco, name=nom, mode="lines", line=dict(color=coul, width=3,
                                 dash="dot" if m == "tout" else "solid"),
                                 hovertemplate="%{x} % du parc : %{y:,.0f} €<extra>" + nom + "</extra>"))
    fig.add_vline(x=cap, line_color=c.ACCENT, line_dash="dash", annotation_text=f"votre capacité : {cap} %",
                  annotation_position="top left")
    fig.update_layout(height=400, xaxis_title="Part du parc diagnostiquée et rénovée en 2027 (%)",
                      yaxis_title="Économie par rapport à l'inaction (€)", yaxis_tickformat="~s")
    st.plotly_chart(fig, use_container_width=True, config=c.CONFIG_GRAPHE)
    c.note(f"Taux de repérage mesurés sur les DPE de {annee}, jamais vus par l'outil. Quand la capacité "
           "approche 100 %, l'ordre de passage ne compte plus : tout diagnostiquer devient la meilleure option.")

# ------------------------------------------------------------------ 4. sensibilité
with onglets[3]:
    opt_sens = reco["option"] if reco["option"] != "tout" else "petits"
    sens = sensibilite(h, courbes, annee, opt_sens)
    ref = sens["reference"].iloc[0]
    fig = go.Figure()
    fig.add_trace(go.Bar(y=sens.hypothese, x=sens.eco_bas - ref, base=ref, orientation="h", name="Borne basse",
                         marker_color="#B8B0A2", customdata=sens.bas,
                         hovertemplate="%{y} à sa borne basse (%{customdata}) : %{x:,.0f} €<extra></extra>"))
    fig.add_trace(go.Bar(y=sens.hypothese, x=sens.eco_haut - ref, base=ref, orientation="h", name="Borne haute",
                         marker_color=c.ENCRE, customdata=sens.haut,
                         hovertemplate="%{y} à sa borne haute (%{customdata}) : %{x:,.0f} €<extra></extra>"))
    fig.add_vline(x=ref, line_color=c.ACCENT, annotation_text=f"scénario : {c.eur(ref)}")
    fig.add_vline(x=0, line_color="#999", line_dash="dot")
    fig.update_layout(barmode="overlay", height=360, xaxis_title=f"Économie de « {OPTIONS[opt_sens]} » vs inaction (€)",
                      xaxis_tickformat="~s")
    st.plotly_chart(fig, use_container_width=True, config=c.CONFIG_GRAPHE)
    g, d = st.columns(2)
    with g:
        c.carte(c.eur(r["seuil_recommandation"] or 0), "seuil de bascule : sous cet écart par appartement entre "
                "« attendre » et « agir à temps », la recommandation ne rapporte plus rien", "accent",
                f"votre scénario : {c.eur(r['ecart_unitaire'])}")
    with d:
        c.carte("80 %", "de capacité : au-delà, le choix des appartements ne compte presque plus, "
                "diagnostiquez tout", "encre")

# ------------------------------------------------------------------ 5. valeur de l'outil
with onglets[4]:
    v = r["valeur_outil"]
    g, d = st.columns([1.5, 1])
    with g:
        bins = np.linspace(np.percentile(gain_outil, 0.5), np.percentile(gain_outil, 99.5), 50)
        hist, bords = np.histogram(gain_outil, bins=bins)
        centres = (bords[:-1] + bords[1:]) / 2
        fig = go.Figure(go.Bar(x=centres, y=hist / len(gain_outil), marker_color=np.where(centres < 0, c.ACCENT, c.ENCRE),
                               hovertemplate="%{x:,.0f} € : %{y:.1%} des scénarios<extra></extra>"))
        fig.add_vline(x=0, line_color="#333")
        fig.update_layout(height=340, bargap=.05, xaxis_title="Gain de l'outil par rapport aux « plus petits d'abord » (€)",
                          yaxis_title="Part des scénarios", yaxis_tickformat=".0%", xaxis_tickformat="~s")
        st.plotly_chart(fig, use_container_width=True, config=c.CONFIG_GRAPHE)
    with d:
        c.carte(c.eur(v["central"]), f"apportés par l'outil en plus de la règle simple (DPE {annee}), "
                "coûts de l'outil déduits", "encre", f"8 cas sur 10 : {c.eur(v['p10'])} – {c.eur(v['p90'])}")
        st.write("")
        c.carte(c.pct(v["part_negative"], 0), "des 10 000 scénarios où l'outil rapporte moins que la règle gratuite",
                "accent")
        st.write("")
        c.note(f"Contre l'intuition « construit avant 1975 », l'outil apporterait {c.eur(v['vs_avant1975'])}. "
               "Mais c'est la meilleure règle simple qu'il faut battre. Les tirages mélangent les taux de repérage "
               "de toutes les années de test : un outil dont l'avance varie d'une année à l'autre est pénalisé.")
