"""
Règles de référence, modèles et évaluation dans le temps.

Protocole : chaque année de test Y (2023 → dernière année) est prédite par un modèle
entraîné uniquement sur les DPE antérieurs au 1er janvier Y (ré-entraînement annuel,
comme en usage réel). Un modèle « figé » entraîné sur 2021-2022 mesure la dérive.

Entrée  : data/dpe_paris_clean.parquet
Sorties : artifacts/*.json, artifacts/*.csv, artifacts/modele_final.joblib
Usage   : python src/model/modele.py
"""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

SEED = 42
DONNEES = Path("data/dpe_paris_clean.parquet")
ART = Path("artifacts")

NUM = ["surface_habitable_logement", "numero_etage_appartement", "nombre_niveau_immeuble",
       "hauteur_sous_plafond", "annee_construction"]
CAT = ["periode_construction", "type_energie_principale_chauffage", "type_installation_chauffage",
       "type_installation_ecs", "logement_traversant", "classe_inertie_batiment", "arrondissement"]
FEATURES = NUM + CAT
ORDRE_PERIODES = ["avant 1948", "1948-1974", "1975-1977", "1978-1982", "1983-1988",
                  "1989-2000", "2001-2005", "2006-2012", "2013-2021", "après 2021"]
BUDGETS = np.arange(1, 101)          # part du parc diagnostiquée, en %
METHODES = {"petits": "Règle « plus petits d'abord »", "avant1975": "Règle « avant 1975 »",
            "logit": "Régression logistique", "outil": "Outil (gradient boosting)"}


# --------------------------------------------------------------------------- préparation
def preparer(df: pd.DataFrame) -> pd.DataFrame:
    X = df[FEATURES].copy()
    for c in CAT:
        X[c] = X[c].astype("string").fillna("inconnu").astype(str)
    X["arrondissement"] = X["arrondissement"].str.replace(r"\.0$", "", regex=True)
    return X


def modele_outil() -> Pipeline:
    prep = ColumnTransformer([
        ("num", "passthrough", NUM),
        ("cat", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=np.nan,
                               encoded_missing_value=np.nan, min_frequency=30), CAT),
    ])
    hgb = HistGradientBoostingClassifier(
        max_iter=400, learning_rate=0.06, max_leaf_nodes=48, min_samples_leaf=60,
        l2_regularization=1.0, categorical_features=list(range(len(NUM), len(FEATURES))),
        early_stopping=True, validation_fraction=0.1, n_iter_no_change=25, random_state=SEED)
    return Pipeline([("prep", prep), ("hgb", hgb)])


def modele_logit() -> Pipeline:
    prep = ColumnTransformer([
        ("num", Pipeline([("imp", SimpleImputer(strategy="median", add_indicator=True)),
                          ("std", StandardScaler())]), NUM),
        ("cat", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=50), CAT),
    ])
    return Pipeline([("prep", prep), ("lr", LogisticRegression(max_iter=500, C=0.5))])


# --------------------------------------------------------------------------- règles
def score_regle(df: pd.DataFrame, regle: str, rng: np.random.Generator) -> np.ndarray:
    """Score plus élevé = diagnostiqué en premier. Les ex æquo sont départagés au hasard."""
    bruit = rng.random(len(df)) * 1e-6
    if regle == "petits":
        return -df["surface_habitable_logement"].to_numpy() + bruit
    rang = df["periode_construction"].map({p: i for i, p in enumerate(ORDRE_PERIODES)})
    return -rang.fillna(len(ORDRE_PERIODES)).to_numpy() + bruit


# --------------------------------------------------------------------------- métriques
def courbe_rappel(y: np.ndarray, score: np.ndarray) -> np.ndarray:
    """Part des F/G trouvés en diagnostiquant les k % les mieux classés, k = 1..100."""
    ordre = np.argsort(-score, kind="stable")
    cumul = np.cumsum(y[ordre]) / y.sum()
    idx = np.ceil(BUDGETS / 100 * len(y)).astype(int) - 1
    return cumul[idx]


def precision_a(y, score, budget=20):
    k = int(np.ceil(budget / 100 * len(y)))
    return float(y[np.argsort(-score, kind="stable")[:k]].mean())


def bootstrap_ecart(y, s1, s2, budget=20, n=400, seed=SEED):
    """Écart de rappel à budget égal (s1 - s2), intervalle à 95 % par rééchantillonnage."""
    rng = np.random.default_rng(seed)
    ecarts = np.empty(n)
    for b in range(n):
        i = rng.integers(0, len(y), len(y))
        yb = y[i]
        k = int(np.ceil(budget / 100 * len(yb)))
        r1 = yb[np.argpartition(-s1[i], k)[:k]].sum() / yb.sum()
        r2 = yb[np.argpartition(-s2[i], k)[:k]].sum() / yb.sum()
        ecarts[b] = r1 - r2
    return float(np.percentile(ecarts, 2.5)), float(np.percentile(ecarts, 97.5)), float((ecarts > 0).mean())


# --------------------------------------------------------------------------- programme
def main():
    ART.mkdir(exist_ok=True)
    df = pd.read_parquet(DONNEES)
    X_all, y_all = preparer(df), df["cible_fg"].to_numpy()
    rng = np.random.default_rng(SEED)
    annees_test = [a for a in sorted(df["annee"].unique()) if a >= 2023 and (df["annee"] == a).sum() > 2000]

    gele = modele_outil().fit(X_all[df["annee"] < 2023], y_all[df["annee"] < 2023])

    resultats, courbes, groupes, arr_pred, demos = [], [], [], [], []
    for annee in annees_test:
        app, test = df["annee"] < annee, df["annee"] == annee
        Xa, ya, Xt, yt = X_all[app], y_all[app], X_all[test], y_all[test]
        dt = df[test]
        outil = modele_outil().fit(Xa, ya)
        logit = modele_logit().fit(Xa, ya)
        scores = {"outil": outil.predict_proba(Xt)[:, 1], "logit": logit.predict_proba(Xt)[:, 1],
                  "petits": score_regle(dt, "petits", rng), "avant1975": score_regle(dt, "avant1975", rng)}
        score_gele = gele.predict_proba(Xt)[:, 1]

        for m, s in scores.items():
            c = courbe_rappel(yt, s)
            courbes += [{"annee": int(annee), "methode": m, "budget": int(b), "rappel": float(r)}
                        for b, r in zip(BUDGETS, c)]
            resultats.append({
                "annee": int(annee), "methode": m, "n": int(len(yt)), "part_fg": float(yt.mean()),
                "rappel_20": float(c[19]), "precision_20": precision_a(yt, s),
                "auc_roc": float(roc_auc_score(yt, s)), "auc_pr": float(average_precision_score(yt, s)),
                "n_apprentissage": int(len(ya))})
        cg = courbe_rappel(yt, score_gele)
        resultats.append({"annee": int(annee), "methode": "outil_fige", "n": int(len(yt)),
                          "part_fg": float(yt.mean()), "rappel_20": float(cg[19]),
                          "precision_20": precision_a(yt, score_gele),
                          "auc_roc": float(roc_auc_score(yt, score_gele)),
                          "auc_pr": float(average_precision_score(yt, score_gele)),
                          "n_apprentissage": int((df["annee"] < 2023).sum())})

        bas, haut, p = bootstrap_ecart(yt, scores["outil"], scores["petits"])
        resultats.append({"annee": int(annee), "methode": "ecart_outil_petits", "ic_bas": bas,
                          "ic_haut": haut, "p_outil_meilleur": p})

        # Calibration par groupe : part prédite (outil) contre part réelle
        p_out = scores["outil"]
        for nom, masque in {
            "Moins de 40 m²": dt["petite_surface"] == 1, "40 m² et plus": dt["petite_surface"] == 0,
            "Chauffage électrique": dt["electricite"] == 1, "Autre énergie": dt["electricite"] == 0,
            "DPE d'immeuble": dt["dpe_immeuble"] == 1, "DPE individuel": dt["dpe_immeuble"] == 0,
        }.items():
            mm = masque.to_numpy()
            if mm.sum() >= 30:
                groupes.append({"annee": int(annee), "groupe": nom, "n": int(mm.sum()),
                                "reel": float(yt[mm].mean()), "predit": float(p_out[mm].mean()),
                                "predit_fige": float(score_gele[mm].mean())})

        tmp = pd.DataFrame({"arrondissement": dt["arrondissement"].to_numpy(), "reel": yt, "predit": p_out})
        agg = tmp.groupby("arrondissement").agg(n=("reel", "size"), reel=("reel", "mean"),
                                                 predit=("predit", "mean")).reset_index()
        agg["annee"] = int(annee)
        arr_pred.append(agg[agg["n"] >= 10])

        if annee == annees_test[-1]:
            dernier = dict(outil=outil, Xt=Xt, yt=yt, dt=dt, scores=scores)
        print(f"{annee} : n={len(yt):>7}  F/G={yt.mean():.1%}  "
              + "  ".join(f"{m}={courbe_rappel(yt, s)[19]:.1%}" for m, s in scores.items()))

    # ----- importance des variables (dernière année de test)
    d = dernier
    ech = np.random.default_rng(SEED).choice(len(d["yt"]), size=min(40_000, len(d["yt"])), replace=False)
    imp = permutation_importance(d["outil"], d["Xt"].iloc[ech], d["yt"][ech], scoring="average_precision",
                                 n_repeats=5, random_state=SEED, n_jobs=-1)
    importance = (pd.DataFrame({"variable": FEATURES, "importance": imp.importances_mean})
                  .sort_values("importance", ascending=False))
    importance["part"] = importance["importance"].clip(lower=0) / importance["importance"].clip(lower=0).sum()

    # ----- parc de démonstration : 1 000 vrais DPE de la dernière année (sans identifiant)
    demo_idx = np.random.default_rng(SEED + 1).choice(len(d["yt"]), size=1000, replace=False)
    demo = d["dt"].iloc[demo_idx][["surface_habitable_logement", "periode_construction",
                                   "type_energie_principale_chauffage", "numero_etage_appartement",
                                   "arrondissement", "etiquette_dpe"]].copy()
    demo["score_outil"] = d["scores"]["outil"][demo_idx]
    demo = demo.reset_index(drop=True)

    # ----- part F/G réelle par arrondissement et par année (carte animée)
    carte = (df.dropna(subset=["arrondissement"]).groupby(["annee", "arrondissement"])
             .agg(n=("cible_fg", "size"), part_fg=("cible_fg", "mean"),
                  surface_mediane=("surface_habitable_logement", "median")).reset_index())
    carte = carte[carte["n"] >= 10]

    # ----- statistiques descriptives
    derniere = df[df["annee"] == annees_test[-1]]
    stats = {
        "n_total": int(len(df)), "annees_test": [int(a) for a in annees_test],
        "annee_ref": int(annees_test[-1]),
        "part_fg_par_annee": df.groupby("annee")["cible_fg"].mean().round(4).to_dict(),
        "n_par_annee": df.groupby("annee").size().to_dict(),
        "part_fg_petites": float(derniere.loc[derniere["petite_surface"] == 1, "cible_fg"].mean()),
        "part_fg_grandes": float(derniere.loc[derniere["petite_surface"] == 0, "cible_fg"].mean()),
        "surface_moyenne_fg": float(derniere.loc[derniere["cible_fg"] == 1, "surface_habitable_logement"].mean()),
        "part_avant1975": float(derniere["periode_construction"].isin(ORDRE_PERIODES[:2]).mean()),
        "part_dpe_immeuble_par_annee": df.groupby("annee")["dpe_immeuble"].mean().round(4).to_dict(),
        "etiquettes_ref": derniere["etiquette_dpe"].value_counts(normalize=True).sort_index().round(4).to_dict(),
        "part_fg_par_regime": df.groupby("regime_calcul")["cible_fg"].mean().round(4).to_dict(),
    }
    stats = json.loads(json.dumps(stats, default=lambda o: int(o) if isinstance(o, np.integer) else float(o)))
    stats["part_fg_par_annee"] = {str(k): v for k, v in stats["part_fg_par_annee"].items()}

    # ----- modèle final (toutes les données) pour noter le parc d'un utilisateur
    final = modele_outil().fit(X_all, y_all)

    pd.DataFrame(resultats).to_csv(ART / "resultats.csv", index=False)
    pd.DataFrame(courbes).to_csv(ART / "courbes_rappel.csv", index=False)
    pd.DataFrame(groupes).to_csv(ART / "calibration_groupes.csv", index=False)
    pd.concat(arr_pred).to_csv(ART / "arrondissements_predits.csv", index=False)
    carte.to_csv(ART / "carte_arrondissements.csv", index=False)
    importance.to_csv(ART / "importance_variables.csv", index=False)
    demo.to_csv(ART / "parc_demo.csv", index=False)
    (ART / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2))
    joblib.dump({"modele": final, "features": FEATURES, "num": NUM, "cat": CAT,
                 "periodes": ORDRE_PERIODES}, ART / "modele_final.joblib", compress=3)
    print("Artefacts écrits dans", ART)


if __name__ == "__main__":
    main()
