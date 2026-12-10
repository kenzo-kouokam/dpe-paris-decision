import streamlit as st

from app import commun as c
from src.costing.chiffrage import Hypotheses, charger_courbes, resume

s = c.stats()
ref = str(s["annee_ref"])
part_ref = s["part_fg_par_annee"][ref]


@st.cache_data
def scenario_central():
    h = Hypotheses(part_fg=round(part_ref, 3), surface=round(s["surface_moyenne_fg"], 1))
    return resume(h, charger_courbes(), s["annee_ref"], n=4000)


r = scenario_central()
reco = r["options"][r["recommandation"]["option"]]

gauche, droite = st.columns([1.55, 1], gap="large")
with gauche:
    c.kicker("Paris · Diagnostic de performance énergétique · Loi Climat et résilience")
    un_sur = round(1 / part_ref)
    quanti = "Plus d\'un" if part_ref > 1 / un_sur else "Près d\'un"
    st.markdown(f'<div class="hero-titre">{quanti} appartement parisien sur {un_sur} sera bientôt interdit '
                f'à la location.</div>',
                unsafe_allow_html=True)
    st.markdown(
        f'<div class="hero-sous">Depuis 2025, un logement classé <b>G</b> ne peut plus être loué. Le '
        f'<b>1<sup>er</sup> janvier 2028</b>, ce sera le tour des <b>F</b>. Cette application aide un bailleur '
        f'à chiffrer ce que lui coûterait d\'attendre, à choisir quels appartements diagnostiquer en premier, '
        f'et à savoir jusqu\'où faire confiance aux chiffres.</div>', unsafe_allow_html=True)
    st.write("")
    st.markdown(f'<span class="compte"><b>J-{c.entier(c.jours_avant_interdiction())}</b> avant l\'interdiction '
                f'des logements F</span>', unsafe_allow_html=True)
with droite:
    st.markdown(f"**Étiquettes des appartements diagnostiqués en {ref}**")
    c.echelle_dpe(s["etiquettes_ref"])
    c.note(f"{c.entier(s['n_par_annee'][ref])} DPE parisiens de {ref}. Source : ADEME, nos calculs.")

st.write("")
k1, k2, k3, k4 = st.columns(4)
with k1:
    c.carte(c.entier(s["n_total"]), "DPE d'appartements parisiens analysés, de juillet 2021 à aujourd'hui")
with k2:
    c.carte(c.pct(s["part_fg_petites"], 0), f"de passoires sous 40 m², contre {c.pct(s['part_fg_grandes'], 0)} "
            "au-dessus : la surface est le premier signal", "accent")
with k3:
    o = r["options"]["inaction"]
    c.carte(c.eur(o["cout"]), "coût de l'inaction pour un parc de 1 000 appartements, 2027-2031", "encre",
            f"fourchette {c.eur(o['p10'])} – {c.eur(o['p90'])}")
with k4:
    c.carte(c.eur(reco["economie"]), "économisés en agissant dès 2027 selon notre recommandation", "vert",
            f"fourchette {c.eur(reco['economie_p10'])} – {c.eur(reco['economie_p90'])}")

st.write("")
st.subheader("Trois questions, trois pages")
a, b, d = st.columns(3)
with a:
    with st.container(border=True):
        st.markdown("**Combien coûte d'attendre, et que faire ?**")
        st.caption("Réglez vos propres hypothèses et comparez six options, fourchettes comprises.")
        st.page_link("app/pages/decider.py", label="Ouvrir le simulateur", icon=":material/tune:")
with b:
    with st.container(border=True):
        st.markdown("**Quels appartements diagnostiquer d'abord ?**")
        st.caption("Rejouez le ciblage sur 1 000 vrais DPE, ou chargez la liste de votre parc.")
        st.page_link("app/pages/parc.py", label="Classer un parc", icon=":material/apartment:")
with d:
    with st.container(border=True):
        st.markdown("**Peut-on faire confiance à l'outil ?**")
        st.caption("L'outil face aux règles simples, année par année, avec ses marges d'erreur.")
        st.page_link("app/pages/preuve.py", label="Voir la preuve", icon=":material/query_stats:")

st.write("")
c.note("Projet Epitech MBA 2 · module D-DAT-904 « Data to Decision ». Reconstruction complète et "
       "élargie à l'ensemble de la base ADEME par Cedric Enzo Kouokam. Données : ADEME (Licence Ouverte 2.0), "
       "Ville de Paris (ODbL). Outil d'aide à la décision : les montants reposent sur des hypothèses affichées "
       "et réglables, ce ne sont pas des prévisions.")
