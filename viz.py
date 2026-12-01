import os

import pandas as pd
import plotly.graph_objects as go
from langchain_core.tools import tool
from plotly.subplots import make_subplots

from mcp_carburants_server import DATE_REF, LIB, calcul_taux, charger, erreur_carburant, normaliser_carburant

ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
MIN_DEP, MIN_REG = 10, 30   # effectifs minimaux (départements, régions)


@tool
def make_dashboard(carburant: str = "gazole") -> str:
    """Génère un dashboard HTML à 2 graphiques pour un carburant : les 10 départements les moins chers
    (prix médian, stations route) et le taux de rupture temporaire par région.
    Sauvegarde le fichier dans assets/ et retourne son chemin avec un résumé chiffré.
    Args:
        carburant: gazole, sp95, e10, sp98, e85 ou gplc.
    """
    try:
        c = normaliser_carburant(carburant)
        if c is None:
            return erreur_carburant(carburant)
        df = charger()

        # Graphique 1 : médiane par département, stations route (règle R6)
        route = df[(df["type_route"] == "route") & df[f"prix_{c}"].notna()]
        dep = route.groupby("departement")[f"prix_{c}"].agg(mediane="median", n="size").reset_index()
        dep = dep[dep["n"] >= MIN_DEP]
        if dep.empty:
            return f"Pas assez de stations {LIB[c]} pour construire le dashboard."
        moins = dep.nsmallest(10, "mediane").sort_values("mediane", ascending=False)  # le moins cher sera en haut
        nat = route[f"prix_{c}"].median()

        # Graphique 2 : taux de rupture par région (règle R2, via calcul_taux)
        lignes = []
        for reg, g in df.groupby("region"):
            nt, n = calcul_taux(g, c)
            if n >= MIN_REG:
                lignes.append({"region": reg, "taux": 100 * nt / n, "n_temp": nt, "n": n})
        taux = pd.DataFrame(lignes).sort_values("taux")                              # le plus élevé sera en haut

        fig = make_subplots(rows=1, cols=2, horizontal_spacing=0.22,
                                    subplot_titles=("10 départements les moins chers<br>(médiane, stations route)",
                                    "Stations en rupture temporaire<br>par région (%)"))
        fig.add_trace(go.Scatter(x=moins["mediane"], y=moins["departement"], mode="markers+text",
                                 marker=dict(size=11, color="#2a9d8f"), text=moins["mediane"].map(lambda v: f"{v:.3f} €"),
                                 textposition="middle right", customdata=moins["n"],
                                 hovertemplate="%{y}<br>%{x:.3f} €/L<br>%{customdata} stations<extra></extra>"), row=1, col=1)
        fig.add_vline(x=nat, line_dash="dash", row=1, col=1)
        fig.update_yaxes(categoryorder="array", categoryarray=list(moins["departement"]), row=1, col=1)
        bas = min(moins["mediane"].min(), nat) - 0.02
        haut = max(moins["mediane"].max(), nat) + 0.05
        fig.update_xaxes(range=[bas, haut], title_text=f"€/L (axe tronqué ; pointillé : médiane France {nat:.3f} €)", row=1, col=1)

        fig.add_trace(go.Bar(x=taux["taux"], y=taux["region"], orientation="h", marker_color="#e76f51",
                             text=taux.apply(lambda r: f"{r['taux']:.1f} % (n={int(r['n'])})", axis=1),
                             textposition="outside", cliponaxis=False,
                             hovertemplate="%{y}<br>%{x:.1f} %<extra></extra>"), row=1, col=2)
        fig.update_xaxes(range=[0, max(taux["taux"].max() * 1.6, 5)], title_text="% de stations", row=1, col=2)

        fig.update_layout(title=f"Dashboard carburants : {LIB[c]} (photo du {DATE_REF})", showlegend=False,
                          height=620, margin=dict(l=40, r=40, t=130, b=60))
        fig.update_annotations(font_size=14)

        os.makedirs(ASSETS_DIR, exist_ok=True)
        fig.write_html(os.path.join(ASSETS_DIR, "dashboard.html"), include_plotlyjs=True)

        top = moins.iloc[-1]
        pire = taux.iloc[-1]
        return (f"Dashboard sauvegardé : assets/dashboard.html ({LIB[c]}). "
                f"Graphique 1 : département le moins cher {top['departement']} ({top['mediane']:.3f} €/L, {int(top['n'])} stations), "
                f"médiane France {nat:.3f} €/L. "
                f"Graphique 2 : région avec le plus de ruptures {pire['region']} ({pire['taux']:.1f} %, {int(pire['n_temp'])} sur {int(pire['n'])}).")
    except Exception as e:
        return f"Erreur dans make_dashboard : {e}"