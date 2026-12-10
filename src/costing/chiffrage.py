"""
Du repérage aux euros : coût des options sur 2027-2031 pour un parc d'appartements parisiens.

Le même code sert au script (artifacts/chiffrage.json) et à l'application Streamlit.
Chaque valeur est soit sourcée, soit marquée « hypothèse » (voir HYPOTHESES).

Usage : python src/costing/chiffrage.py
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd

ART = Path(__file__).resolve().parents[2] / "artifacts"


@dataclass(frozen=True)
class Hypotheses:
    n_appartements: int = 1000        # hypothèse : taille du parc
    part_fg: float = 0.18             # DPE ADEME, dernière année (remplacée par la valeur mesurée)
    capacite: float = 0.20            # hypothèse : part du parc diagnosticable et rénovable en 2027
    surface: float = 37.6             # DPE ADEME : surface moyenne des F/G (remplacée par la valeur mesurée)
    loyer: float = 24.2               # €/m²/mois, OLAP (observatoire des loyers), Paris
    renovation: float = 450.0         # €/m² pour atteindre D, entre Optimmo (230) et Ithaque (742)
    surcout_urgence: float = 0.15     # hypothèse : surcoût des travaux non planifiés
    vacance_tard: float = 6.0         # hypothèse : mois sans locataire si découverte à l'échéance
    vacance_temps: float = 1.0        # hypothèse : mois entre deux locataires si anticipé
    decote: float = 0.15              # études de marché : 10 à 22 %
    prix_m2: float = 9600.0           # Notaires du Grand Paris, T1 2026
    prix_dpe: float = 190.0           # Kiwidiag 2026 : 188 € pour un T3
    outil_ponctuel: float = 15000.0   # hypothèse : mise en place de l'outil
    conformite_ponctuel: float = 5000.0  # hypothèse : registre RGPD, documentation, revue juridique
    outil_annuel: float = 4000.0      # hypothèse : maintenance (3 k€) + suivi conformité (1 k€)
    cout_locataire: float = 2000.0    # hypothèse : coût subi par un locataire resté en logement non conforme
    horizon: int = 5


# Plages des tirages (Monte Carlo) : (bas, mode, haut) triangulaires
PLAGES = {
    "loyer": (20.0, 24.2, 28.0),
    "renovation": (230.0, 450.0, 742.0),
    "surcout_urgence": (0.0, 0.15, 0.30),
    "vacance_tard": (3.0, 6.0, 12.0),
    "decote": (0.10, 0.15, 0.22),
    "prix_m2": (8800.0, 9600.0, 10400.0),
    "prix_dpe": (150.0, 190.0, 250.0),
}

OPTIONS = {
    "inaction": "Ne rien faire",
    "petits": "Les plus petits d'abord",
    "outil": "Cibler avec l'outil",
    "avant1975": "Cibler « avant 1975 »",
    "vendre": "Vendre les passoires",
    "tout": "Tout diagnostiquer (capacité illimitée)",
}


def charger_courbes() -> pd.DataFrame:
    return pd.read_csv(ART / "courbes_rappel.csv")


def rappel(courbes: pd.DataFrame, methode: str, capacite: float, annee: int | None = None) -> np.ndarray:
    """Rappel à la capacité donnée, pour une année de test ou toutes (une valeur par année)."""
    c = courbes[courbes["methode"] == methode]
    if annee is not None:
        c = c[c["annee"] == annee]
    out = []
    for _, g in c.groupby("annee"):
        g = g.sort_values("budget")
        out.append(np.interp(capacite * 100, np.r_[0, g["budget"]], np.r_[0, g["rappel"]]))
    return np.array(out)


def couts(h: Hypotheses, r: dict[str, np.ndarray | float]) -> dict:
    """Coûts sur l'horizon. Les entrées peuvent être des scalaires ou des vecteurs de tirages."""
    n_fg = h.n_appartements * h.part_fg
    tard = h.surface * (h.renovation * (1 + h.surcout_urgence) + h.vacance_tard * h.loyer)
    a_temps = h.surface * (h.renovation + h.vacance_temps * h.loyer)
    diag = h.n_appartements * h.capacite * h.prix_dpe
    outil = h.outil_ponctuel + h.conformite_ponctuel + h.outil_annuel * h.horizon

    res = {"inaction": {"cout": n_fg * tard, "a_temps": 0 * n_fg, "ponctuel": 0.0, "recurrent": 0.0}}
    for m in ("petits", "outil", "avant1975"):
        trouves = r[m] * n_fg
        extra = outil if m == "outil" else 0.0
        res[m] = {"cout": trouves * a_temps + (n_fg - trouves) * tard + diag + extra,
                  "a_temps": trouves,
                  "ponctuel": diag + (h.outil_ponctuel + h.conformite_ponctuel if m == "outil" else 0.0),
                  "recurrent": h.outil_annuel * h.horizon if m == "outil" else 0.0}
    res["vendre"] = {"cout": n_fg * h.surface * h.prix_m2 * h.decote, "a_temps": 0 * n_fg,
                     "ponctuel": 0.0, "recurrent": 0.0}
    res["tout"] = {"cout": n_fg * a_temps + h.n_appartements * h.prix_dpe, "a_temps": n_fg,
                   "ponctuel": h.n_appartements * h.prix_dpe, "recurrent": 0.0}
    for k, v in res.items():
        non_conformes = n_fg - v["a_temps"]
        v["locataires_non_conformes"] = non_conformes
        v["cout_locataires"] = non_conformes * h.cout_locataire
        v["mois_vacance"] = non_conformes * h.vacance_tard + v["a_temps"] * h.vacance_temps
    res["_ecart_unitaire"] = tard - a_temps
    res["_n_fg"] = n_fg
    res["_cout_outil"] = outil
    return res


def central(h: Hypotheses, courbes: pd.DataFrame, annee: int) -> dict:
    r = {m: float(rappel(courbes, m, h.capacite, annee)[0]) for m in ("petits", "outil", "avant1975")}
    res = couts(h, r)
    res["_rappels"] = r
    return res


def simuler(h: Hypotheses, courbes: pd.DataFrame, n: int = 10_000, seed: int = 42) -> dict:
    """Tirages des hypothèses incertaines et des taux de repérage (une année de test au hasard)."""
    rng = np.random.default_rng(seed)
    tir = {k: rng.triangular(lo, mode, hi, n) for k, (lo, mode, hi) in PLAGES.items()}
    # on recentre chaque plage sur la valeur choisie par l'utilisateur
    for k, (lo, mode, hi) in PLAGES.items():
        tir[k] = tir[k] * getattr(h, k) / mode
    hv = replace(h, **tir)
    par_annee = {m: rappel(courbes, m, h.capacite) for m in ("petits", "outil", "avant1975")}
    i = rng.integers(0, len(par_annee["outil"]), n)
    r = {m: v[i] for m, v in par_annee.items()}
    res = couts(hv, r)
    return {k: v for k, v in res.items()}


def p(x, q):
    return float(np.percentile(x, q))


def resume(h: Hypotheses, courbes: pd.DataFrame, annee: int, n: int = 10_000) -> dict:
    c = central(h, courbes, annee)
    s = simuler(h, courbes, n)
    out = {"hypotheses": asdict(h), "annee_ref": annee, "rappels": c["_rappels"],
           "ecart_unitaire": c["_ecart_unitaire"], "n_fg": c["_n_fg"], "options": {}}
    for k in OPTIONS:
        out["options"][k] = {
            "cout": c[k]["cout"], "p10": p(s[k]["cout"], 10), "p90": p(s[k]["cout"], 90),
            "a_temps": float(c[k]["a_temps"]), "ponctuel": float(c[k]["ponctuel"]),
            "recurrent": float(c[k]["recurrent"]),
            "locataires_non_conformes": float(c[k]["locataires_non_conformes"]),
            "cout_locataires": float(c[k]["cout_locataires"]), "mois_vacance": float(c[k]["mois_vacance"]),
            "economie": c["inaction"]["cout"] - c[k]["cout"],
            "economie_p10": p(s["inaction"]["cout"] - s[k]["cout"], 10),
            "economie_p90": p(s["inaction"]["cout"] - s[k]["cout"], 90),
        }
    gain = s["petits"]["cout"] - s["outil"]["cout"]
    out["valeur_outil"] = {
        "central": c["petits"]["cout"] - c["outil"]["cout"], "p10": p(gain, 10), "p90": p(gain, 90),
        "part_negative": float((gain < 0).mean()),
        "vs_avant1975": c["avant1975"]["cout"] - c["outil"]["cout"],
    }
    d_r = (c["_rappels"]["outil"] - c["_rappels"]["petits"]) * c["_n_fg"]
    out["seuil_outil"] = c["_cout_outil"] / d_r if d_r > 0 else None
    d_p = c["_rappels"]["petits"] * c["_n_fg"]
    out["seuil_recommandation"] = (h.n_appartements * h.capacite * h.prix_dpe) / d_p if d_p > 0 else None
    out["recommandation"] = recommander(h, out)
    return out


def recommander(h: Hypotheses, r: dict) -> dict:
    if h.capacite >= 0.8:
        return {"option": "tout", "ton": "info",
                "texte": "Votre capacité couvre presque tout le parc : diagnostiquez tout en 2027. "
                         "Le choix de l'ordre ne change presque plus rien."}
    v = r["valeur_outil"]
    if v["central"] > 0 and v["part_negative"] <= 0.2:
        return {"option": "outil", "ton": "succes",
                "texte": "L'outil trouve nettement plus de passoires que la règle simple, et son avance "
                         "tient dans au moins 80 % des scénarios : il vaut son coût."}
    return {"option": "petits", "ton": "prudence",
            "texte": "Commencez par les plus petits appartements : règle gratuite, sans conformité à gérer. "
                     "L'avance de l'outil n'est pas assez sûre pour justifier son coût."}


def sensibilite(h: Hypotheses, courbes: pd.DataFrame, annee: int, option: str = "petits") -> pd.DataFrame:
    """Économie de l'option par rapport à l'inaction quand une hypothèse passe à ses bornes."""
    base = central(h, courbes, annee)
    ref = base["inaction"]["cout"] - base[option]["cout"]
    lignes = []
    noms = {"vacance_tard": "Mois sans locataire", "renovation": "Coût de rénovation",
            "surcout_urgence": "Surcoût en urgence", "loyer": "Loyer", "prix_dpe": "Prix d'un DPE"}
    for k, nom in noms.items():
        lo, _, hi = PLAGES[k]
        vals = []
        for v in (lo, hi):
            c = central(replace(h, **{k: v}), courbes, annee)
            vals.append(c["inaction"]["cout"] - c[option]["cout"])
        lignes.append({"hypothese": nom, "bas": lo, "haut": hi, "eco_bas": vals[0], "eco_haut": vals[1],
                       "reference": ref})
    return pd.DataFrame(lignes).assign(amplitude=lambda d: (d.eco_haut - d.eco_bas).abs()) \
        .sort_values("amplitude")


if __name__ == "__main__":
    stats = json.loads((ART / "stats.json").read_text())
    courbes = charger_courbes()
    h = Hypotheses(part_fg=round(stats["part_fg_par_annee"][str(stats["annee_ref"])], 3),
                   surface=round(stats["surface_moyenne_fg"], 1))
    r = resume(h, courbes, stats["annee_ref"])
    (ART / "chiffrage.json").write_text(json.dumps(r, ensure_ascii=False, indent=2, default=float))
    sensibilite(h, courbes, stats["annee_ref"], r["recommandation"]["option"]
                if r["recommandation"]["option"] != "tout" else "petits").to_csv(ART / "sensibilite.csv", index=False)
    for k, v in r["options"].items():
        print(f"{OPTIONS[k]:<28} {v['cout']/1e6:5.2f} M€  [{v['p10']/1e6:.2f} – {v['p90']/1e6:.2f}]"
              f"  économie {v['economie']/1e3:7.0f} k€  à temps {v['a_temps']:.0f}")
    print("Valeur de l'outil vs petits :", {k: round(v) if isinstance(v, float) and abs(v) > 1 else v
                                             for k, v in r["valeur_outil"].items()})
    print("Recommandation :", r["recommandation"]["option"])
