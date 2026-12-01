import os
import sys
import re

import requests
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import create_react_agent

from viz import make_dashboard

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SERVER_PATH = os.path.join(BASE_DIR, "mcp_carburants_server.py")
OLLAMA_URL = "http://localhost:11434/v1"
MODELE = "llama3.2"

SYSTEM_PROMPT = """Tu es un assistant qui aide un automobiliste à économiser sur ses pleins en France métropolitaine.
Tu réponds en français, en 6 lignes maximum. Ta seule source de données : les outils (photo du 28/11/2026).

ORDRE D'UTILISATION DES OUTILS :
1. Appelle d'abord l'outil de données adapté :
   - stations les moins chères, où faire le plein : cheapest_stations
   - « quel carburant a le plus (ou le moins) de ruptures » : compare_fuel_ruptures
   - taux de rupture d'un carburant précis : rupture_rate
   - départements ou régions les plus ou moins chers : median_price_by_zone
   - contenu, date, fiabilité ou limites des données : describe_dataset
2. N'appelle make_dashboard qu'en dernier, et seulement si l'utilisateur demande un dashboard ou des graphiques.
3. Question de suivi : si l'utilisateur ne change qu'un élément, garde l'outil, la zone et tous les autres paramètres de la question précédente.
   Exemple : après « Quel est le taux de rupture du sp98 en Bretagne ? », « Et pour le e85 ? » = rupture_rate avec carburant=e85 et zone=Bretagne.

RÈGLES ABSOLUES :
- N'invente aucun chiffre, prix, nom de station ou de lieu : tout ce que tu écris doit figurer dans le résultat d'un outil appelé dans cette conversation.
- Recopie les chiffres tels quels, sans arrondir ni recalculer. Garde les mentions « PRIX À VÉRIFIER » et les effectifs (« sur N stations »).
- Carburants possibles : gazole, sp95, e10, sp98, e85, gplc. Pour les zones, utilise le nom donné par l'utilisateur, sans rien ajouter.
- Si un outil renvoie une erreur ou une zone introuvable, répète-le simplement.
- Termine toujours par une réponse, jamais par une question.
- Si la question n'a aucun rapport avec les carburants, ou demande un itinéraire, dis que tu ne peux pas y répondre."""


memory = MemorySaver()   # partagée par tous les appels : c'est elle qui relie les questions d'un même thread_id
DERNIERS_MESSAGES = []   # trace de la dernière exécution, pour le diagnostic et la section 9 du notebook

class AgentIndisponible(Exception):
    """Ollama ou le serveur MCP ne répond pas (message affiché tel quel dans l'interface)."""


def _texte(contenu):
    if isinstance(contenu, str):
        return contenu
    if isinstance(contenu, list):
        return "\n".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in contenu)
    return str(contenu)


def _extraire_etapes(messages):
    """Outils appelés pendant la question en cours (on ignore l'historique des questions précédentes)."""
    dernier = max(i for i, m in enumerate(messages) if m.type == "human")
    etapes, appels = [], {}
    for m in messages[dernier + 1:]:
        if m.type == "ai":
            for tc in m.tool_calls:
                etape = {"outil": tc["name"], "args": tc["args"], "resultat": None}
                appels[tc["id"]] = etape
                etapes.append(etape)
        elif m.type == "tool" and m.tool_call_id in appels:
            appels[m.tool_call_id]["resultat"] = _texte(m.content)
    return etapes

def _nombres(texte):
    """Ensemble des nombres d'un texte ; la virgule décimale devient un point (1,909 = 1.909)."""
    return set(re.findall(r"\d+(?:\.\d+)?", texte.replace(",", ".")))


def _fiable(reponse, question, messages, etapes):
    """Vrai si la réponse n'est pas une question et ne contient que des nombres issus des outils ou de la question."""
    if not reponse or reponse.rstrip().endswith("?"):
        return False
    sources = question + " " + " ".join(_texte(m.content) for m in messages if m.type == "tool")
    vus = _nombres(reponse)
    if not vus <= _nombres(sources):
        return False
    res_tour = _nombres(" ".join(e["resultat"] or "" for e in etapes))
    return not (res_tour and not (vus & res_tour))     # les résultats du tour doivent être repris


async def run_agent(question, thread_id):
    """Pose une question à l'agent. Retourne (reponse, etapes)."""
    global DERNIERS_MESSAGES
    try:
        requests.get(OLLAMA_URL.replace("/v1", "/api/tags"), timeout=3).raise_for_status()
    except Exception as e:
        raise AgentIndisponible(f"Ollama ne répond pas sur {OLLAMA_URL}. Lance « ollama serve » puis réessaie. ({e})")

    try:
        client = MultiServerMCPClient({"carburants": {"command": sys.executable, "args": [SERVER_PATH],
                                                      "transport": "stdio"}})
        tools = await client.get_tools()
    except Exception as e:
        raise AgentIndisponible(f"Le serveur MCP n'a pas démarré : {e}")

    llm = ChatOpenAI(model=MODELE, base_url=OLLAMA_URL, api_key="ollama", temperature=0)
    agent = create_react_agent(llm, tools + [make_dashboard], prompt=SYSTEM_PROMPT, checkpointer=memory)
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 12}

    resultat = await agent.ainvoke({"messages": [("human", question)]}, config)
    messages = resultat["messages"]
    DERNIERS_MESSAGES = messages
    etapes = _extraire_etapes(messages)
    reponse = _texte(messages[-1].content).strip()

    if not _fiable(reponse, question, messages, etapes):
        bruts = [e["resultat"] for e in etapes if e["resultat"]]
        if bruts:
            reponse = "Résultat des outils (la reformulation du modèle n'était pas fiable) :\n\n" + "\n\n".join(bruts)
        else:
            reponse = "Je n'ai pas pu répondre de façon fiable. Reformule en citant un carburant et une zone."
    return reponse, etapes