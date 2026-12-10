"""
Nettoie l'extrait DPE des appartements parisiens.

Entrée  : data/raw/dpe_75_appartements.parquet (src/collect/telecharger_dpe.py)
Sortie  : data/dpe_paris_clean.parquet  +  artifacts/journal_nettoyage.json
Usage   : python src/clean/nettoyer.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ENTREE = Path("data/raw/dpe_75_appartements.parquet")
SORTIE = Path("data/dpe_paris_clean.parquet")
JOURNAL = Path("artifacts/journal_nettoyage.json")

ETIQUETTES = list("ABCDEFG")
NUMERIQUES = ["surface_habitable_logement", "annee_construction", "numero_etage_appartement",
              "nombre_niveau_immeuble", "hauteur_sous_plafond"]
# Réformes du calcul qui déplacent les étiquettes sans travaux
REFORME_PETITES_SURFACES = pd.Timestamp("2024-07-01")
REFORME_ELECTRICITE = pd.Timestamp("2026-01-01")


def arrondissement(cp: pd.Series) -> pd.Series:
    """75001 -> 1, 75116 -> 16 ; autre -> NaN."""
    cp = cp.astype(str).str.extract(r"(75\d{3})")[0]
    n = pd.to_numeric(cp.str[-2:], errors="coerce")
    return n.where(n.between(1, 20))


def nettoyer(brut: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    journal = {"lignes brutes": len(brut)}

    df = brut.drop_duplicates("numero_dpe").copy()
    journal["après doublons"] = len(df)

    # Un DPE remplacé par un DPE plus récent présent dans l'extrait : on garde le plus récent
    remplaces = set(df["numero_dpe_remplace"].dropna())
    df = df[~df["numero_dpe"].isin(remplaces)]
    journal["après DPE remplacés"] = len(df)

    df["date_etablissement_dpe"] = pd.to_datetime(df["date_etablissement_dpe"], errors="coerce")
    for c in NUMERIQUES:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    df = df[df["etiquette_dpe"].isin(ETIQUETTES)
            & df["date_etablissement_dpe"].between("2021-07-01", pd.Timestamp.today())
            & df["surface_habitable_logement"].between(8, 400)]
    df.loc[~df["hauteur_sous_plafond"].between(1.8, 6), "hauteur_sous_plafond"] = np.nan
    df.loc[~df["numero_etage_appartement"].between(-1, 50), "numero_etage_appartement"] = np.nan
    journal["après contrôles"] = len(df)

    d = df["date_etablissement_dpe"]
    df["annee"] = d.dt.year
    df["cible_fg"] = df["etiquette_dpe"].isin(["F", "G"]).astype("int8")
    df["petite_surface"] = (df["surface_habitable_logement"] < 40).astype("int8")
    df["dpe_immeuble"] = df["methode_application_dpe"].str.contains(
        "immeuble", case=False, na=False).astype("int8")
    df["electricite"] = df["type_energie_principale_chauffage"].str.contains(
        "lectricit", case=False, na=False).astype("int8")
    df["arrondissement"] = arrondissement(df["code_postal_ban"])
    df["regime_calcul"] = np.select(
        [d < REFORME_PETITES_SURFACES, d < REFORME_ELECTRICITE],
        ["avant juillet 2024", "juillet 2024 – 2025"], "depuis 2026")

    # Minimisation : les numéros de DPE renvoient à une fiche publique localisée, on les retire
    df = df.drop(columns=["numero_dpe", "numero_dpe_remplace"])
    journal["lignes finales"] = len(df)
    journal["periode"] = [f"{d.min():%d/%m/%Y}", f"{d.max():%d/%m/%Y}"]
    journal["valeurs manquantes (%)"] = (df.isna().mean() * 100).round(1)[lambda s: s > 0].to_dict()
    return df.sort_values("date_etablissement_dpe").reset_index(drop=True), journal


if __name__ == "__main__":
    df, journal = nettoyer(pd.read_parquet(ENTREE))
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(SORTIE, index=False)
    JOURNAL.write_text(json.dumps(journal, ensure_ascii=False, indent=2))
    for k, v in journal.items():
        print(f"{k:>24} : {v}")
    print(df.groupby("annee")["cible_fg"].agg(["size", "mean"]).round(3))
