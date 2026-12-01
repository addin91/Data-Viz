import os
import unicodedata

import pandas as pd
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("CarburantsServer")

CSV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "carburants_clean.csv")
DATE_REF = "28/11/2026"
LIB = {"gazole": "Gazole", "sp95": "SP95", "e10": "E10", "sp98": "SP98", "e85": "E85", "gplc": "GPLc"}
ALIAS = {"diesel": "gazole", "gpl": "gplc", "sp95e10": "e10", "superethanol": "e85"}
_cache = {}


def sans_accents(texte):
    """'Île-de-France ' -> 'ile de france' : comparaison tolérante (accents, casse, tirets, apostrophes)."""
    t = unicodedata.normalize("NFD", str(texte))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn").lower()
    for sep in "-'’":
        t = t.replace(sep, " ")
    return " ".join(t.split())


def filtre_zone(df, zone):
    """Retourne (sous-tableau, nom officiel de la zone) ou (None, message d'erreur)."""
    if not zone or not zone.strip():
        return df, "France métropolitaine"
    z = sans_accents(zone)
    for col, nom in [("_dep", "departement"), ("_reg", "region")]:
        masque = df[col] == z
        if masque.any():
            return df[masque], df.loc[masque, nom].iloc[0]
    masque = df["code_departement"].fillna("").str.lower() == z
    if masque.any():
        return df[masque], df.loc[masque, "departement"].iloc[0]
    return None, (f"Zone « {zone} » introuvable. Donne un nom exact de département (ex. Finistère, Paris), "
                  f"de région (ex. Bretagne) ou un code de département (ex. 29, 2A).")


def charger():
    """Charge le CSV une seule fois (cache). Les types sont ceux de la section 4.7 du notebook."""
    if "df" not in _cache:
        df = pd.read_csv(CSV_PATH, dtype={"code_postal": str, "code_departement": str})
        df["_dep"] = df["departement"].fillna("").map(sans_accents)
        df["_reg"] = df["region"].fillna("").map(sans_accents)
        _cache["df"] = df
    return _cache["df"]


def normaliser_carburant(texte):
    t = sans_accents(texte).replace("-", "").replace(" ", "")
    t = ALIAS.get(t, t)
    return t if t in LIB else None


def erreur_carburant(texte):
    return f"Carburant « {texte} » inconnu. Valeurs possibles : gazole, sp95, e10, sp98, e85, gplc."


def filtre_zone(df, zone):
    """Retourne (sous-tableau, nom de la zone) ou (None, message d'erreur)."""
    if not zone or not zone.strip():
        return df, "France métropolitaine"
    z = sans_accents(zone)
    masque = (df["_dep"] == z) | (df["_reg"] == z) | (df["code_departement"].fillna("").str.lower() == z)
    if not masque.any():
        return None, (f"Zone « {zone} » introuvable. Donne un nom exact de département (ex. Finistère, Paris), "
                      f"de région (ex. Bretagne) ou un code de département (ex. 29, 2A).")
    return df[masque], zone.strip()


def filtre_route(df, type_route):
    t = sans_accents(type_route or "tous")
    if t in ("route", "autoroute"):
        return df[df["type_route"] == t], t
    return df, "route et autoroute"


def calcul_taux(sub, c):
    """Règle R2 : ruptures temporaires / (stations ayant eu un prix + ruptures temporaires)."""
    n_temp = int((sub[f"rupture_{c}"] == "temporaire").sum())
    n = int((sub[f"fraicheur_{c}"] != "sans_prix").sum()) + n_temp
    return n_temp, n


@mcp.tool()
def describe_dataset() -> str:
    """Décrit le jeu de données des stations-service : nombre de stations, prix exploitables par carburant,
    règles de fraîcheur et limites. À appeler pour répondre sur le contenu ou la fiabilité des données."""
    try:
        df = charger()
        lignes = [f"Prix des carburants en France métropolitaine, photo du {DATE_REF} (DGCCRF, data.gouv.fr, Licence Ouverte 2.0).",
                  f"{len(df)} stations. Prix exploitables par carburant :"]
        for c, nom in LIB.items():
            n = int(df[f"prix_{c}"].notna().sum())
            nv = int((df[f"fraicheur_{c}"] == "a_verifier").sum())
            lignes.append(f"- {nom} : {n} stations ({nv} avec un prix à vérifier, mis à jour il y a 7 à 30 jours)")
        lignes.append("Règles : prix de plus de 30 jours ou aberrants exclus ; les ruptures n'ont pas de prix. "
                      f"{int(df['sans_prix'].sum())} stations n'ont aucun prix. Photo à un instant donné, sans historique ; "
                      "prix déclarés par les stations. Pas de calcul d'itinéraire.")
        return "\n".join(lignes)
    except Exception as e:
        return f"Erreur dans describe_dataset : {e}"


@mcp.tool()
def cheapest_stations(carburant: str = "gazole", zone: str = "", type_route: str = "tous", limit: int = 5) -> str:
    """Liste les stations les moins chères pour un carburant (Q1), avec ville, adresse, prix et fraîcheur du prix.
    Args:
        carburant: gazole, sp95, e10, sp98, e85 ou gplc.
        zone: nom d'un département ou d'une région, ou code de département (vide = toute la France).
        type_route: 'route', 'autoroute' ou 'tous'.
        limit: nombre de stations à retourner (1 à 20).
    """
    try:
        c = normaliser_carburant(carburant)
        if c is None:
            return erreur_carburant(carburant)
        sub, nom_zone = filtre_zone(charger(), zone)
        if sub is None:
            return nom_zone
        sub, nom_route = filtre_route(sub, type_route)
        limit = max(1, min(int(limit), 20))
        elig = sub[sub[f"prix_{c}"].notna()]
        if elig.empty:
            return f"Aucune station avec un prix {LIB[c]} exploitable dans {nom_zone} ({nom_route})."
        top = elig.sort_values([f"prix_{c}", f"maj_{c}"], ascending=[True, False]).head(limit)
        lignes = [f"{LIB[c]} : {len(top)} stations les moins chères, {nom_zone}, {nom_route} "
                  f"(parmi {len(elig)} stations avec un prix exploitable, photo du {DATE_REF}) :"]
        for rang, (_, r) in enumerate(top.iterrows(), 1):
            ville = r["ville"] if pd.notna(r["ville"]) else "ville non renseignée"
            adresse = r["adresse"] if pd.notna(r["adresse"]) else "adresse non renseignée"
            fraich = "prix à jour" if r[f"fraicheur_{c}"] == "a_jour" else "PRIX À VÉRIFIER (7 à 30 jours)"
            lignes.append(f"{rang}. {ville} ({r['code_postal']}), {adresse} : {r[f'prix_{c}']:.3f} €/L, {fraich}, "
                          f"mis à jour le {str(r[f'maj_{c}'])[:10]}, {r['type_route']}, station n°{r['id']}")
        return "\n".join(lignes)
    except Exception as e:
        return f"Erreur dans cheapest_stations : {e}"


@mcp.tool()
def rupture_rate(carburant: str = "tous", zone: str = "") -> str:
    """Taux de rupture temporaire d'UN carburant précis (Q2), dans une zone ou par région. Pour comparer les carburants entre eux, utiliser compare_fuel_ruptures.
    carburant précisé + zone : taux de ce carburant dans la zone.
    carburant précisé sans zone : classement des régions pour ce carburant.
    carburant 'tous' (défaut) : classement des carburants, dans la zone ou en France.
    Args:
        carburant: gazole, sp95, e10, sp98, e85, gplc, ou 'tous' pour comparer tous les carburants.
        zone: nom d'un département ou d'une région, ou code de département (vide = toute la France).
    """
    try:
        df = charger()
        note = ("Taux = ruptures temporaires / (stations ayant eu un prix + ruptures temporaires). "
                "Photo à un instant donné, pas une fréquence. Moins de 30 stations : taux peu fiable.")
        if not carburant or sans_accents(carburant) in ("tous", "tout"):
            sub, nom_zone = filtre_zone(df, zone)
            if sub is None:
                return nom_zone
            res = []
            for c, nom in LIB.items():
                nt, n = calcul_taux(sub, c)
                if n:
                    res.append((100 * nt / n, nom, nt, n))
            res.sort(reverse=True)
            lignes = [f"Taux de rupture temporaire par carburant, {nom_zone}, du plus élevé au plus faible :"]
            lignes += [f"- {nom} : {t:.1f} % ({nt} sur {n}){' (effectif faible)' if n < 30 else ''}"
                       for t, nom, nt, n in res]
            return "\n".join(lignes + [note])

        c = normaliser_carburant(carburant)
        if c is None:
            return erreur_carburant(carburant)
        if not zone or not zone.strip():
            nt, n = calcul_taux(df, c)
            res = []
            for reg, g in df.groupby("region"):
                nt_r, n_r = calcul_taux(g, c)
                if n_r:
                    res.append((100 * nt_r / n_r, reg, nt_r, n_r))
            res.sort(reverse=True)
            lignes = [f"{LIB[c]} : taux de rupture temporaire par région (France : {100 * nt / n:.1f} %, {nt} sur {n}) :"]
            lignes += [f"- {reg} : {t:.1f} % ({nt_r} sur {n_r}){' (effectif faible)' if n_r < 30 else ''}"
                       for t, reg, nt_r, n_r in res]
            return "\n".join(lignes + [note])
        sub, nom_zone = filtre_zone(df, zone)
        if sub is None:
            return nom_zone
        nt, n = calcul_taux(sub, c)
        if n == 0:
            return f"Aucune station {LIB[c]} dans {nom_zone}."
        return (f"{LIB[c]} dans {nom_zone} : {100 * nt / n:.1f} % de stations en rupture temporaire "
                f"({nt} sur {n}).{' Effectif faible.' if n < 30 else ''}\n{note}")
    except Exception as e:
        return f"Erreur dans rupture_rate : {e}"

@mcp.tool()
def compare_fuel_ruptures(zone: str = "") -> str:
    """Classe les 6 carburants du plus au moins touché par les ruptures temporaires (Q2).
    À utiliser pour « quel carburant a le plus (ou le moins) de ruptures ? », en France ou dans une zone.
    Args:
        zone: nom d'un département ou d'une région, ou code de département (vide = toute la France).
    """
    return rupture_rate("tous", zone)

@mcp.tool()
def median_price_by_zone(carburant: str = "gazole", niveau: str = "departement", type_route: str = "route",
                         limit: int = 5, min_stations: int = 10, zone: str = "") -> str:
    """Compare les zones : prix médian d'un carburant par département ou région, les plus chères et les moins chères (Q3).
    Args:
        carburant: gazole, sp95, e10, sp98, e85 ou gplc.
        niveau: 'departement' ou 'region'.
        type_route: 'route' (défaut), 'autoroute' ou 'tous'.
        limit: nombre de zones dans chaque classement (1 à 20).
        min_stations: effectif minimal pour retenir une zone.
        zone: restreint la comparaison à une région ou un département (ex. les départements d'Île-de-France). Vide = toute la France.
    """
    try:
        c = normaliser_carburant(carburant)
        if c is None:
            return erreur_carburant(carburant)
        niveau = sans_accents(niveau)
        if niveau not in ("departement", "region"):
            return "Niveau inconnu : utilise 'departement' ou 'region'."
        limit = max(1, min(int(limit), 20))
        sub, nom_route = filtre_route(charger(), type_route)
        nom_zone = "France métropolitaine"
        if zone and zone.strip():
            sub, nom_zone = filtre_zone(sub, zone)
            if sub is None:
                return nom_zone
        sub = sub[sub[f"prix_{c}"].notna()]
        agg = sub.groupby(niveau)[f"prix_{c}"].agg(mediane="median", n="size").reset_index()
        agg = agg[agg["n"] >= int(min_stations)]
        if agg.empty:
            return f"Aucune zone n'a au moins {min_stations} stations pour {LIB[c]} ({nom_zone}, {nom_route})."
        nat = sub[f"prix_{c}"].median()
        lignes = [f"{LIB[c]}, médiane par {niveau}, {nom_zone}, stations {nom_route} (médiane de la zone : {nat:.3f} €/L, "
                  f"{len(agg)} zones avec au moins {min_stations} stations) :", "Moins chers :"]
        lignes += [f"- {r[niveau]} : {r['mediane']:.3f} €/L ({r['n']} stations)" for _, r in agg.nsmallest(limit, "mediane").iterrows()]
        lignes.append("Plus chers :")
        lignes += [f"- {r[niveau]} : {r['mediane']:.3f} €/L ({r['n']} stations)" for _, r in agg.nlargest(limit, "mediane").iterrows()]
        return "\n".join(lignes)
    except Exception as e:
        return f"Erreur dans median_price_by_zone : {e}"


if __name__ == "__main__":
    mcp.run()