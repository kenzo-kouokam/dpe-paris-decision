"""Socle commun de l'application : chargement des artefacts, palette, styles, composants."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

RACINE = Path(__file__).resolve().parents[1]
ART = RACINE / "artifacts"
ASSETS = RACINE / "app" / "assets"

# ------------------------------------------------------------------ palette
ENCRE = "#14213D"        # bleu nuit : texte, titres
PAPIER = "#FBF8F3"       # fond chaud
CARTE = "#FFFFFF"
DOUX = "#6B7280"
LIGNE = "#E7E1D7"
ACCENT = "#E4572E"       # vermillon : l'urgence, la recommandation
VERT = "#1F9D74"
DPE = {"A": "#009C6D", "B": "#52B153", "C": "#A5CC74", "D": "#F4E70F",
       "E": "#F0B50F", "F": "#EB8235", "G": "#D7221F"}
METHODES = {
    "outil": ("Outil de repérage", ENCRE),
    "logit": ("Régression logistique", "#7C8BA1"),
    "petits": ("Les plus petits d'abord", ACCENT),
    "avant1975": ("« Construit avant 1975 »", "#B8B0A2"),
    "outil_fige": ("Outil figé (appris sur 2021-2022)", "#9C6ADE"),
}
INTERDICTION_F = date(2028, 1, 1)

pio.templates["dpe"] = go.layout.Template(layout=go.Layout(
    font=dict(family="Inter, system-ui, sans-serif", color=ENCRE, size=13),
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    colorway=[ENCRE, ACCENT, "#B8B0A2", VERT, "#9C6ADE", DPE["F"]],
    xaxis=dict(gridcolor=LIGNE, zerolinecolor=LIGNE, linecolor=LIGNE, ticks=""),
    yaxis=dict(gridcolor=LIGNE, zerolinecolor="#CFC7B9", linecolor=LIGNE, ticks=""),
    hoverlabel=dict(bgcolor="white", bordercolor=LIGNE, font=dict(family="Inter", color=ENCRE)),
    legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, bgcolor="rgba(0,0,0,0)"),
    margin=dict(l=10, r=10, t=40, b=10),
))
pio.templates.default = "plotly_white+dpe"
CONFIG_GRAPHE = {"displayModeBar": False, "locale": "fr"}

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,700&family=Inter:wght@400;500;600;700&display=swap');
html, body, [class*="css"], .stMarkdown, .stText, p, li, label {{ font-family: 'Inter', system-ui, sans-serif; }}
h1, h2, h3 {{ font-family: 'Fraunces', Georgia, serif !important; color: {ENCRE}; letter-spacing: -0.01em; }}
h1 {{ font-weight: 700 !important; }}
.block-container {{ padding-top: 3.6rem; max-width: 1180px; }}
[data-testid="stSidebar"] {{ background: #F3EEE6; border-right: 1px solid {LIGNE}; }}
.kicker {{ text-transform: uppercase; letter-spacing: .14em; font-size: .74rem; font-weight: 700; color: {ACCENT}; margin-bottom: .2rem; }}
.hero-titre {{ font-family: 'Fraunces', Georgia, serif; font-size: clamp(2rem, 4.2vw, 3.4rem); line-height: 1.05; color: {ENCRE}; font-weight: 700; margin: .2rem 0 .8rem; }}
.hero-sous {{ font-size: 1.08rem; color: #3F4A5E; max-width: 760px; line-height: 1.55; }}
.carte {{ background: {CARTE}; border: 1px solid {LIGNE}; border-radius: 14px; padding: 18px 20px; height: 100%; box-shadow: 0 1px 0 rgba(20,33,61,.03); }}
.carte .val {{ font-family: 'Fraunces', Georgia, serif; font-size: 2.1rem; font-weight: 700; color: {ENCRE}; line-height: 1.05; }}
.carte .lab {{ font-size: .86rem; color: {DOUX}; margin-top: 6px; line-height: 1.4; }}
.carte .fourchette {{ font-size: .78rem; color: {DOUX}; margin-top: 2px; }}
.carte.accent {{ border-top: 4px solid {ACCENT}; }}
.carte.encre {{ border-top: 4px solid {ENCRE}; }}
.carte.vert {{ border-top: 4px solid {VERT}; }}
.verdict {{ border-radius: 16px; padding: 22px 26px; color: white; margin: 6px 0 18px; }}
.verdict .t {{ font-family: 'Fraunces', Georgia, serif; font-size: 1.55rem; font-weight: 700; line-height: 1.2; }}
.verdict .d {{ font-size: 1rem; opacity: .93; margin-top: 6px; line-height: 1.5; }}
.verdict.prudence {{ background: linear-gradient(120deg, {ACCENT}, #C2410C); }}
.verdict.succes {{ background: linear-gradient(120deg, {VERT}, #116149); }}
.verdict.info {{ background: linear-gradient(120deg, {ENCRE}, #2B3F6B); }}
.echelle {{ display: flex; flex-direction: column; gap: 5px; margin: 8px 0; }}
.echelle .l {{ display: flex; align-items: center; gap: 10px; font-size: .85rem; }}
.echelle .b {{ height: 26px; border-radius: 0 6px 6px 0; display: flex; align-items: center; padding-left: 10px; color: white; font-weight: 700; font-size: .9rem; clip-path: polygon(0 0, calc(100% - 13px) 0, 100% 50%, calc(100% - 13px) 100%, 0 100%); min-width: 46px; }}
.echelle .p {{ color: {DOUX}; font-variant-numeric: tabular-nums; }}
.compte {{ white-space: nowrap; display: inline-flex; align-items: baseline; gap: 8px; background: {ENCRE}; color: white; border-radius: 999px; padding: 6px 16px; font-size: .9rem; }}
.compte b {{ font-family: 'Fraunces', Georgia, serif; font-size: 1.3rem; }}
.note {{ font-size: .82rem; color: {DOUX}; line-height: 1.5; }}
.pastille {{ display:inline-block; font-size:.72rem; font-weight:700; padding:2px 8px; border-radius:999px; background:#FDE8E1; color:#B23A15; }}
.pastille.src {{ background:#E7EEF8; color:{ENCRE}; }}
.etape {{ background:{CARTE}; border:1px solid {LIGNE}; border-radius:12px; padding:12px 14px; font-size:.88rem; height:100%; }}
.etape b {{ font-family:'Fraunces', Georgia, serif; font-size:1rem; color:{ENCRE}; }}
.stTabs [data-baseweb="tab-list"] {{ gap: 6px; }}
.stTabs [data-baseweb="tab"] {{ background: #F1ECE4; border-radius: 10px 10px 0 0; padding: 8px 14px; }}
footer {{ visibility: hidden; }}
</style>
"""


def styles():
    st.markdown(CSS, unsafe_allow_html=True)


# ------------------------------------------------------------------ données
@st.cache_data
def stats() -> dict:
    return json.loads((ART / "stats.json").read_text())


@st.cache_data
def lire(nom: str) -> pd.DataFrame:
    return pd.read_csv(ART / nom)


@st.cache_data
def geojson() -> dict:
    return json.loads((ASSETS / "arrondissements_paris.geojson").read_text())


@st.cache_resource
def modele_final():
    import joblib
    return joblib.load(ART / "modele_final.joblib")


# ------------------------------------------------------------------ formats
def eur(x: float, k: bool = False) -> str:
    if abs(x) >= 1e6 and not k:
        return f"{x/1e6:,.2f} M€".replace(",", " ").replace(".", ",")
    if abs(x) >= 1e5 or (k and abs(x) >= 1e3):
        return f"{x/1e3:,.0f} k€".replace(",", " ")
    return f"{x:,.0f} €".replace(",", " ")


def pct(x: float, d: int = 1) -> str:
    return f"{x*100:.{d}f} %".replace(".", ",")


def entier(x: float) -> str:
    return f"{x:,.0f}".replace(",", " ")


def jours_avant_interdiction() -> int:
    return (INTERDICTION_F - date.today()).days


# ------------------------------------------------------------------ composants
def carte(valeur: str, libelle: str, style: str = "encre", fourchette: str | None = None):
    f = f'<div class="fourchette">{fourchette}</div>' if fourchette else ""
    st.markdown(f'<div class="carte {style}"><div class="val">{valeur}</div>{f}'
                f'<div class="lab">{libelle}</div></div>', unsafe_allow_html=True)


def verdict(titre: str, texte: str, ton: str = "prudence"):
    st.markdown(f'<div class="verdict {ton}"><div class="t">{titre}</div><div class="d">{texte}</div></div>',
                unsafe_allow_html=True)


def echelle_dpe(parts: dict[str, float]):
    m = max(parts.values())
    lignes = "".join(
        f'<div class="l"><div class="b" style="width:{max(parts.get(k,0)/m*78,6):.1f}%;background:{c};'
        f'color:{"#14213D" if k in "D" else "white"}">{k}</div><span class="p">{pct(parts.get(k,0))}</span></div>'
        for k, c in DPE.items())
    st.markdown(f'<div class="echelle">{lignes}</div>', unsafe_allow_html=True)


def kicker(texte: str):
    st.markdown(f'<div class="kicker">{texte}</div>', unsafe_allow_html=True)


def note(texte: str):
    st.markdown(f'<div class="note">{texte}</div>', unsafe_allow_html=True)
