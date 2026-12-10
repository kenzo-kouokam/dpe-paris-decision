"""Point d'entrée de l'application : streamlit run streamlit_app.py"""
import sys
from pathlib import Path

import streamlit as st

RACINE = Path(__file__).resolve().parent
sys.path.insert(0, str(RACINE))

st.set_page_config(page_title="Passoires thermiques · Paris", page_icon="🏠", layout="wide",
                   initial_sidebar_state="expanded")

from app.commun import styles  # noqa: E402

styles()

pages = st.navigation({
    "": [st.Page("app/pages/accueil.py", title="Accueil", icon=":material/home:", default=True)],
    "Pour décider": [
        st.Page("app/pages/decider.py", title="Simulateur de décision", icon=":material/tune:"),
        st.Page("app/pages/parc.py", title="Votre parc", icon=":material/apartment:"),
        st.Page("app/pages/carte.py", title="Carte de Paris", icon=":material/map:"),
    ],
    "Pour vérifier": [
        st.Page("app/pages/preuve.py", title="La preuve", icon=":material/query_stats:"),
        st.Page("app/pages/methode.py", title="Méthode, limites, conformité", icon=":material/menu_book:"),
    ],
})
pages.run()
