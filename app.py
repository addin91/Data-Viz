import asyncio
import os
import uuid

import streamlit as st
import streamlit.components.v1 as components

from agent import AgentIndisponible, run_agent
from viz import ASSETS_DIR, make_dashboard

CARBURANTS = ["gazole", "sp95", "e10", "sp98", "e85", "gplc"]
DASH_PATH = os.path.join(ASSETS_DIR, "dashboard.html")

st.set_page_config(page_title="Assistant carburants", layout="wide")

if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())   # identifiant de la mémoire de l'agent
    st.session_state.historique = []
    st.session_state.dash_html = None


def lire_dashboard():
    try:
        with open(DASH_PATH, encoding="utf-8") as f:
            st.session_state.dash_html = f.read()
    except FileNotFoundError:
        st.warning("Le fichier assets/dashboard.html est introuvable.")


def afficher_etapes(etapes):
    for e in etapes:
        with st.expander(f"Outil appelé : {e['outil']}"):
            st.json(e["args"])
            st.code(e["resultat"] or "(pas de résultat)", language=None)


with st.sidebar:
    st.header("Session")
    if st.button("Nouvelle conversation"):
        st.session_state.thread_id = str(uuid.uuid4())
        st.session_state.historique = []
        st.rerun()
    st.caption("Chaque conversation a sa propre mémoire. Les questions de suivi s'appuient sur la précédente.")
    st.caption("Limite : pas de calcul d'itinéraire.")

st.title("Assistant carburants")
st.caption("Prix et ruptures en France métropolitaine, photo du 28/11/2026 (DGCCRF, data.gouv.fr, Licence Ouverte 2.0)")

question = st.chat_input("Pose ta question (ex. : Où trouver le gazole le moins cher en Essonne ?)")
onglet_chat, onglet_dash = st.tabs(["Chat", "Dashboard"])

with onglet_chat:
    for msg in st.session_state.historique:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            afficher_etapes(msg.get("etapes", []))

    if question:
        st.session_state.historique.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            with st.spinner("L'agent interroge les données..."):
                etapes = []
                try:
                    reponse, etapes = asyncio.run(run_agent(question, st.session_state.thread_id))
                    st.markdown(reponse)
                    afficher_etapes(etapes)
                    if any(e["outil"] == "make_dashboard" for e in etapes):
                        lire_dashboard()
                        st.info("Dashboard généré : voir l'onglet « Dashboard ».")
                except AgentIndisponible as e:
                    reponse = f"Service indisponible : {e}"
                    st.error(reponse)
                except Exception as e:
                    reponse = f"Erreur inattendue : {e}"
                    st.error(reponse)
        st.session_state.historique.append({"role": "assistant", "content": reponse, "etapes": etapes})

with onglet_dash:
    col1, col2 = st.columns([1, 4])
    carburant = col1.selectbox("Carburant", CARBURANTS)
    if col1.button("Générer le dashboard"):
        with st.spinner("Génération..."):
            st.session_state.dash_resume = make_dashboard.invoke({"carburant": carburant})
            lire_dashboard()
    if st.session_state.get("dash_resume"):
        col2.caption(st.session_state.dash_resume)
    if st.session_state.dash_html:
        components.html(st.session_state.dash_html, height=680, scrolling=True)
    else:
        col2.info("Choisis un carburant et clique sur « Générer le dashboard », ou demande un dashboard dans le chat.")