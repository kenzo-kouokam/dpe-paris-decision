import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app import commun as c

s = c.stats()
ORDRE = ["avant 1948", "1948-1974", "1975-1977", "1978-1982", "1983-1988", "1989-2000",
         "2001-2005", "2006-2012", "2013-2021", "après 2021"]

c.kicker("Votre parc · quels appartements diagnostiquer en premier ?")
st.title("Classer un parc d'appartements")

mode = st.segmented_control("Parc", ["Rejouer sur 1 000 vrais DPE", "Charger mon parc (CSV)"],
                            default="Rejouer sur 1 000 vrais DPE")


def classer(df: pd.DataFrame, scores_outil: np.ndarray) -> pd.DataFrame:
    rng = np.random.default_rng(0)
    df = df.copy()
    df["rang_petits"] = (df["surface_habitable_logement"] + rng.random(len(df)) * 1e-6).rank(method="first").astype(int)
    rang_p = df["periode_construction"].map({p: i for i, p in enumerate(ORDRE)}).fillna(len(ORDRE))
    df["rang_avant1975"] = (rang_p + rng.random(len(df)) * 1e-3).rank(method="first").astype(int)
    df["score_outil"] = scores_outil
    df["rang_outil"] = (-df["score_outil"]).rank(method="first").astype(int)
    return df


if mode == "Rejouer sur 1 000 vrais DPE":
    demo = c.lire("parc_demo.csv")
    st.markdown(
        f"Voici **1 000 appartements parisiens réellement diagnostiqués en {s['annee_ref']}**, tirés au hasard. "
        "Leurs étiquettes sont connues, mais aucune méthode ne les a vues : on peut donc compter, pour un même "
        "nombre de diagnostics, combien de passoires chaque méthode aurait trouvées.")
    cap = st.slider("Diagnostics possibles en 2027", 50, 1000, 200, 50)
    df = classer(demo, demo["score_outil"].to_numpy())
    df["fg"] = df["etiquette_dpe"].isin(["F", "G"])
    total = int(df["fg"].sum())
    res = {m: int(df.loc[df[f"rang_{m}"] <= cap, "fg"].sum()) for m in ("outil", "petits", "avant1975")}
    hasard = round(total * cap / len(df))

    cols = st.columns(4)
    for col, (m, style) in zip(cols, [("outil", "encre"), ("petits", "accent"), ("avant1975", "encre")]):
        with col:
            c.carte(f"{res[m]} / {total}", f"passoires trouvées · {c.METHODES[m][0]}", style)
    with cols[3]:
        c.carte(f"≈ {hasard} / {total}", "passoires trouvées en tirant au hasard", "vert")

    st.write("")
    grille = st.columns([1, 1, 1])
    for col, m in zip(grille, ["outil", "petits", "avant1975"]):
        ordre = df.sort_values(f"rang_{m}")
        couleurs = [c.DPE[e] if r < cap else "#ECE6DC" for r, e in zip(range(len(ordre)), ordre["etiquette_dpe"])]
        xs, ys = np.arange(len(ordre)) % 40, -(np.arange(len(ordre)) // 40)
        fig = go.Figure(go.Scatter(x=xs, y=ys, mode="markers", marker=dict(color=couleurs, size=8, symbol="square"),
                                   text=[f"{e} · {sf:.0f} m² · {p}" for e, sf, p in zip(ordre.etiquette_dpe,
                                         ordre.surface_habitable_logement, ordre.periode_construction)],
                                   hovertemplate="%{text}<extra></extra>"))
        fig.update_layout(height=300, title=dict(text=c.METHODES[m][0], font=dict(size=15)),
                          xaxis=dict(visible=False), yaxis=dict(visible=False), margin=dict(l=0, r=0, t=36, b=0))
        with col:
            st.plotly_chart(fig, use_container_width=True, config=c.CONFIG_GRAPHE)
    c.note("Chaque carré est un appartement, dans l'ordre où la méthode le ferait diagnostiquer (de gauche à droite, "
           "de haut en bas). En couleur : les appartements diagnostiqués en 2027, avec leur vraie étiquette. "
           "Les carrés orange et rouges sont les passoires trouvées à temps.")
else:
    st.markdown("Chargez la liste de vos appartements. **Seules la surface et la période de construction sont "
                "obligatoires** ; les autres colonnes améliorent le classement de l'outil. Le fichier reste dans "
                "votre session : rien n'est enregistré.")
    modele = c.modele_final()
    modele_csv = pd.DataFrame({
        "reference": ["APT-001", "APT-002", "APT-003"],
        "surface_habitable_logement": [24, 58, 31],
        "periode_construction": ["avant 1948", "1948-1974", "1989-2000"],
        "type_energie_principale_chauffage": ["Électricité", "Gaz naturel", "Électricité"],
        "numero_etage_appartement": [5, 2, 0], "arrondissement": [11, 15, 18],
    })
    st.download_button("Télécharger le modèle de fichier", modele_csv.to_csv(index=False).encode("utf-8"),
                       "modele_parc.csv", "text/csv")
    fichier = st.file_uploader("Votre parc (CSV, séparateur virgule ou point-virgule)", type="csv")
    if fichier:
        parc = pd.read_csv(fichier, sep=None, engine="python")
        manquantes = {"surface_habitable_logement", "periode_construction"} - set(parc.columns)
        if manquantes:
            st.error(f"Colonnes obligatoires absentes : {', '.join(sorted(manquantes))}.")
            st.stop()
        X = pd.DataFrame({col: parc[col] if col in parc else np.nan for col in modele["features"]})
        for col in modele["num"]:
            X[col] = pd.to_numeric(X[col], errors="coerce")
        for col in modele["cat"]:
            X[col] = X[col].astype("string").fillna("inconnu").astype(str).str.replace(r"\.0$", "", regex=True)
        df = classer(parc, modele["modele"].predict_proba(X)[:, 1])
        cap = st.slider("Diagnostics possibles en 2027", 1, len(df), max(1, len(df) // 5))
        methode = st.radio("Ordre de passage", ["Les plus petits d'abord (recommandé)", "Outil de repérage",
                                                 "« Construit avant 1975 »"], horizontal=True)
        col = {"Les": "rang_petits", "Out": "rang_outil", "« C": "rang_avant1975"}[methode[:3]]
        liste = df.sort_values(col).head(cap)
        st.markdown(f"**Les {cap} appartements à diagnostiquer en premier**")
        st.dataframe(liste.drop(columns=[k for k in df.columns if k.startswith("rang_")])
                     .assign(score_outil=lambda d: d.score_outil.round(3)), use_container_width=True, hide_index=True)
        st.download_button("Télécharger la liste priorisée", liste.to_csv(index=False).encode("utf-8"),
                           "liste_diagnostics_2027.csv", "text/csv")
        c.note("Le score de l'outil sert à classer les appartements entre eux, pas à prédire une probabilité "
               "exacte. À rang égal, commencez par les baux qui expirent le plus tôt.")

st.info("Usage prévu : prioriser les **travaux**. Ce classement ne doit jamais servir à décider quels logements vendre "
        "ni à sélectionner des locataires : les petits logements, souvent occupés par des étudiants et des personnes "
        "seules, seraient les premiers pénalisés.", icon=":material/balance:")
