"""
Télécharge tous les DPE d'appartements de Paris (75) depuis l'API de l'ADEME.

Source  : ADEME, « DPE Logements existants (depuis juillet 2021) », jeu dpe03existant
          https://data.ademe.fr/datasets/dpe03existant
Licence : Licence Ouverte / Open Licence 2.0 (Etalab)
Usage   : python src/collect/telecharger_dpe.py
Sortie  : data/raw/dpe_75_appartements.parquet (non versionné, ~850 000 lignes)

Seules les colonnes utiles sont demandées à l'API : aucune adresse, aucune coordonnée,
aucun résultat du calcul du DPE (consommations, émissions), qui donnerait la réponse au modèle.
"""
from __future__ import annotations

import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

try:  # utilise le magasin de certificats du système quand il est disponible
    import truststore

    truststore.inject_into_ssl()
except ImportError:
    pass

API = "https://data.ademe.fr/data-fair/api/v1/datasets/dpe03existant/lines"
COLONNES = [
    "numero_dpe", "numero_dpe_remplace", "date_etablissement_dpe", "etiquette_dpe",
    "periode_construction", "annee_construction", "surface_habitable_logement",
    "type_energie_principale_chauffage", "type_installation_chauffage",
    "type_installation_ecs", "numero_etage_appartement", "nombre_niveau_immeuble",
    "hauteur_sous_plafond", "logement_traversant", "classe_inertie_batiment",
    "code_postal_ban", "methode_application_dpe", "version_dpe",
]
SORTIE = Path("data/raw/dpe_75_appartements.parquet")


def telecharger(taille_page: int = 10_000) -> pd.DataFrame:
    params = {
        "size": taille_page,
        "qs": "code_departement_ban:75 AND type_batiment:appartement",
        "select": ",".join(COLONNES),
    }
    url = f"{API}?{urllib.parse.urlencode(params)}"
    pages, total = [], None
    while url:
        for essai in range(5):
            try:
                with urllib.request.urlopen(url, timeout=120) as r:
                    corps = json.load(r)
                break
            except Exception as exc:  # réseau capricieux : on réessaie
                if essai == 4:
                    raise
                print(f"  nouvelle tentative ({exc})", file=sys.stderr)
                time.sleep(5 * (essai + 1))
        total = corps.get("total", total)
        pages.append(pd.DataFrame(corps["results"]))
        n = sum(len(p) for p in pages)
        print(f"{n:>8} / {total} lignes", flush=True)
        url = corps.get("next") if corps["results"] else None
    df = pd.concat(pages, ignore_index=True)
    return df.drop(columns=[c for c in df.columns if c.startswith("_")])


if __name__ == "__main__":
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    df = telecharger()
    df.to_parquet(SORTIE, index=False)
    print(f"Écrit : {SORTIE} ({len(df)} lignes, extrait du {pd.Timestamp.today():%d/%m/%Y})")
