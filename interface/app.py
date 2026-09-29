"""SF4 : interface de validation en conversation (Streamlit). Lancement : streamlit run interface/app.py

L'ingénieur écrit son besoin (S1) ou colle ses exigences (S2), ou part d'un cas prêt ; l'assistant répond
avec la proposition (SA, exigences et leurs fonctions sources, anomalies SF3). Sous la dernière proposition,
« Valider et exporter » vaut accord et déclenche l'export ; « Demander une correction » ouvre un commentaire
transmis aux agents comme refus. Le chat reste possible : « ok » vaut accord, tout autre message est un refus.
Rien n'est écrit sans accord.
"""
from __future__ import annotations
import base64
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))   # lancé hors du paquet par streamlit

from contextlib import nullcontext
import streamlit as st
from dotenv import load_dotenv
from benchmark.fournisseurs import FOURNISSEURS, PAR_DEFAUT
from interface import session, voix

load_dotenv(override=True)   # une clé ajoutée à .env est prise en compte sans redémarrer
st.set_page_config(page_title="Agentic MBSE", page_icon=":material/account_tree:", layout="wide")
ACCUEIL = ("Bonjour. Décrivez le système à analyser (consigne seule, scénario S1) ou collez ses exigences, "
           "une par ligne (« - Le système doit ... », scénario S2). Vous pouvez aussi partir d'un cas prêt "
           "dans le panneau de gauche. Je propose l'analyse système (SA) et les exigences reliées à leurs "
           "fonctions ; rien n'est écrit sans votre accord.")
STYLE = pathlib.Path(__file__).with_name("style.css")
LOGO = ('<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32" fill="none" stroke="#7FC4EE" stroke-width="2">'
        '<rect x="3" y="3" width="10" height="8" rx="2"/><rect x="19" y="3" width="10" height="8" rx="2"/>'
        '<rect x="11" y="21" width="10" height="8" rx="2"/><path d="M8 11v5h16v-5M16 16v5"/></svg>')
SCENARIOS = [("S1", "Partir d'une consigne", "Une phrase de besoin suffit : je déduis la SA."),
             ("S2", "Partir des exigences", "Collez-les, une par ligne : « - Le système doit ... »."),
             ("S3", "Compléter un modèle", "Cas prêts aida_s3 et ife_s3 dans le panneau de gauche.")]
st.html(f"<style>{STYLE.read_text(encoding='utf-8')}</style>")

if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "assistant", "texte": ACCUEIL}]


def dire(role: str, texte: str = "", run_id: str | None = None, dicte: bool = False) -> None:
    """Ajoute un message ; avec run_id, la bulle affiche l'état du run à ce moment (proposition ou export).
    dicte : message transcrit depuis le micro (mention sous la bulle)."""
    etapes = st.session_state.pop("etapes", []) if role == "assistant" else []
    st.session_state.messages.append({"role": role, "texte": texte, "run_id": run_id, "etapes": etapes,
                                      "vue": session.lire(run_id) if run_id else None, "dicte": dicte})


def montrer_tout_de_suite(texte: str, dicte: bool = False) -> None:
    """Bulle de l'ingénieur affichée dès l'envoi, avant le travail des agents (1 à 3 min) : on voit ce qui a été
    tapé ou compris de la dictée. Au rechargement suivant, elle est redessinée depuis l'historique."""
    with st.chat_message("user"):
        st.markdown(texte)
        if dicte:
            st.caption(":material/mic: dicté au micro")


def afficher_schema(etat: dict, cle: str) -> None:
    """Schéma de la SA (Système, acteurs, échanges) ; une chaîne choisie est mise en évidence."""
    chaines = {f'{c["id"]} {c["nom"]}': c["id"] for c in etat.get("chaines", [])}
    gauche, droite = st.columns([3, 2])
    choix = gauche.selectbox("Mettre en évidence une chaîne fonctionnelle", ["aucune", *chaines], key=f"chaine-{cle}")
    detail = droite.toggle("Afficher les sous-fonctions", key=f"detail-{cle}",
                           value=len(etat.get("fonctions", [])) <= session.SEUIL_DETAIL)
    st.graphviz_chart(session.schema_dot(etat, chaines.get(choix), detail), width="stretch")
    st.caption("Cadres : Système et acteurs ; cadre pointillé : fonction décomposée ; flèches : échanges fonctionnels.")


def afficher_run(v: dict, cle_bulle: str = "") -> None:
    if v["en_pause"]:
        etat, anomalies = v["pause"]["etat"], v["pause"]["anomalies"]
        st.markdown(f"**Proposition à valider** ({v['corrections']} tour(s) de correction automatique)")
        cols = st.columns(6)
        for col, (titre, cle) in zip(cols, [("Capacités", "capacites"), ("Fonctions", "fonctions"),
                                             ("Échanges", "echanges"), ("Chaînes", "chaines"),
                                             ("Exigences", "exigences"), ("Contraintes", "contraintes")]):
            col.metric(titre, len(etat.get(cle, [])))
        if anomalies:
            st.warning(f"{len(anomalies)} anomalie(s) à arbitrer")
            st.dataframe([{"code": a["code"], "élément": a["element"], "message": a["message"],
                           "déjà dans le modèle d'entrée": "oui" if a.get("preexistante") else ""}
                          for a in anomalies], hide_index=True)
        else:
            st.success("Aucune anomalie SF3")
        tables = session.tableaux(etat)
        onglets = st.tabs(["Schéma", *tables])
        with onglets[0]:
            afficher_schema(etat, cle_bulle)
        for onglet, lignes in zip(onglets[1:], tables.values()):
            with onglet:
                st.dataframe(lignes, hide_index=True)
    elif v["statut"] == "exporte":
        st.success("Validé et exporté.")
        for ligne in v["journal"]:   # import automatique dans Capella (sf5.import_capella), si configuré
            if ligne.startswith(("SF5 : importé dans Capella", "SF5 : Capella ouvert", "SF5 : Capella non ouvert")):
                st.info(ligne.removeprefix("SF5 : "))
        for f in v["fichiers"]:
            chemin = pathlib.Path(f)
            if chemin.is_file():
                st.download_button(f"Télécharger {chemin.name}", chemin.read_bytes(), file_name=chemin.name,
                                   key=f"dl-{chemin.parent.name}-{chemin.name}")
            else:
                st.write(f"Copie Capella écrite dans : `{chemin}`")
    else:
        st.error(f"La chaîne s'est arrêtée (statut : {v['statut']}).")
        with st.expander("Journal"):
            st.code("\n".join(v["journal"]))


def executer(action, attente: str) -> None:
    """Appel long (agents LLM) : chaque étape du graphe s'affiche dès qu'elle est terminée, puis le déroulé
    est rangé sous la réponse suivante. Message lisible en cas d'erreur (clé absente, quota épuisé)."""
    st.session_state.etapes = []

    def suivi(ligne: str) -> None:
        st.session_state.etapes.append(ligne)
        statut.write(ligne)

    try:
        with st.status(attente, expanded=True) as statut:
            action(suivi)
            statut.update(label="Terminé", state="complete", expanded=False)
    except Exception as e:
        dire("assistant", f"Je n'ai pas pu aller au bout : {e}")


with st.sidebar:
    logo = base64.b64encode(LOGO.encode()).decode()
    st.html(f'<div class="marque"><img src="data:image/svg+xml;base64,{logo}" alt="" width="32"><div><b>Agentic MBSE</b><small>Analyse système ARCADIA</small></div></div>')
    st.header("Réglages")
    choix_llm = ["faux", *FOURNISSEURS]
    llm = st.selectbox("LLM", choix_llm, index=choix_llm.index(PAR_DEFAUT), key="llm",
                       help="faux : réponses enregistrées, sans réseau ni clé")
    modele = st.selectbox("Modèle Capella", list(session.MODELES), key="modele",
                          help="Si un modèle est choisi, l'état approuvé est écrit dans une copie")
    projet = st.text_input("Ou votre projet Capella (.aird)", key="projet",
                           help="Chemin du .aird de votre projet ; remplace le modèle choisi ci-dessus")
    en_place = st.checkbox("Import direct dans ce projet", key="en_place", disabled=not projet,
                           help="Après votre accord, le projet est sauvegardé puis modifié directement ; "
                                "dans Capella, rafraîchir (F5) ou rouvrir le projet")
    chemin_modele = projet.strip() or session.MODELES[modele]
    max_corr = int(st.number_input("Tours de correction automatique", 0, 5, 3, key="max_corr"))
    st.header("Cas prêts")
    cas_pret = st.selectbox("Partir d'un cas prêt", session.lister_cas(), key="cas_pret")
    if st.button("Lancer ce cas", key="lancer_cas"):
        dire("user", f"Cas prêt : {cas_pret}")
        executer(lambda suivi: st.session_state.update(run_id=session.lancer(cas_pret, llm, chemin_modele,
                                                                        max_corr, en_place=en_place, suivi=suivi)),
                 "Agents SA et Exigences, contrôles SF3...")
        if st.session_state.get("run_id"):
            dire("assistant", run_id=st.session_state.run_id)
    if st.button("Nouvelle conversation", key="nouvelle"):
        st.session_state.clear()
        st.rerun()
    if st.session_state.get("run_id"):
        st.caption(f"Run {st.session_state.run_id} ; reprise en ligne de commande : "
                   f"`python -m orchestration.run --reprendre {st.session_state.run_id}`")

accueil = len(st.session_state.messages) == 1   # rien n'a encore été demandé : écran d'accueil
if accueil:
    st.html('<div class="accueil"><h1>Quel système analysons-nous ?</h1><p>Décrivez le besoin ou collez vos '
            'exigences. Je propose les capacités, les fonctions et leurs échanges, et je relie chaque exigence '
            'à sa fonction source. Rien n\'est écrit dans le modèle sans votre accord.</p></div>'
            '<div class="scenarios">' + "".join(f'<div class="scenario"><code>{c}</code><b>{t}</b><span>{d}</span></div>'
                                                for c, t, d in SCENARIOS) + '</div>')


def repondre(run_id: str, verdict: str, commentaire: str) -> None:
    """Décision de l'ingénieur, qu'elle vienne du chat ou des boutons : accord (export) ou refus commenté."""
    if verdict == "accord":
        executer(lambda suivi: session.decider(run_id, "accord", commentaire, suivi=suivi), "Export...")
        dire("assistant", run_id=run_id)
    else:
        executer(lambda suivi: session.decider(run_id, "refus", commentaire, suivi=suivi),
                 "Correction par les agents...")
        dire("assistant", "Correction prise en compte ; voici la nouvelle proposition.", run_id)


def boutons_decision(run_id: str, i: int) -> tuple[str, str] | None:
    """Boutons sous la proposition en pause ; renvoie (verdict, commentaire) si l'ingénieur a décidé.
    Les clés portent le run et la position de la bulle : uniques et stables d'une exécution à l'autre."""
    suffixe = f"{run_id}-{i}"
    ouvert = f"corriger-ouvert-{suffixe}"
    with st.container(key=f"decision-{suffixe}"):
        gauche, droite = st.columns(2)
        valider = gauche.button("Valider et exporter", key=f"valider-{suffixe}", type="primary",
                                icon=":material/check:", width="stretch")
        droite.button("Demander une correction", key=f"corriger-{suffixe}", icon=":material/edit:",
                      width="stretch", on_click=lambda: st.session_state.update({ouvert: True}))
        st.caption("Rien n'est écrit dans le modèle sans votre accord. Le chat reste possible : **ok**, "
                   "ou ce qu'il faut corriger.")
        if valider:
            return "accord", "Valider et exporter"
        if st.session_state.get(ouvert):
            commentaire = st.text_area("Ce qu'il faut corriger", key=f"commentaire-{suffixe}",
                                       placeholder="Par exemple : ajouter une fonction de retour au point de départ.")
            if st.button("Envoyer la correction", key=f"envoyer-{suffixe}", icon=":material/send:"):
                if commentaire.strip():
                    return "refus", commentaire.strip()
                st.warning("Décrivez la correction attendue avant de l'envoyer.")
    return None


messages = [] if accueil else st.session_state.messages
run_courant = st.session_state.get("run_id")
# Boutons seulement sous la bulle la plus récente du run courant, et si elle montre une pause
dernier = max((i for i, m in enumerate(messages) if m.get("vue") and m.get("run_id") == run_courant), default=None)
decision = None
for i, m in enumerate(messages):
    with st.chat_message(m["role"]):
        if m["texte"]:
            st.markdown(m["texte"])
        if m.get("dicte"):
            st.caption(":material/mic: dicté au micro")
        if m.get("etapes"):
            with st.expander(f"Déroulé ({len(m['etapes'])} étapes)"):
                st.markdown("\n".join(f"{n}. {e}" for n, e in enumerate(m["etapes"], 1)))
        if m.get("vue"):
            afficher_run(m["vue"], f"{m['run_id']}-{i}")
            if i == dernier and m["vue"]["en_pause"]:
                decision = boutons_decision(run_courant, i)

if decision:   # raccourci équivalent au chat : « ok » ou refus commenté
    verdict, commentaire = decision
    dire("user", commentaire)
    montrer_tout_de_suite(commentaire)
    repondre(run_courant, verdict, commentaire)
    st.rerun()

def lire_saisie(saisie) -> str | None:
    """Texte du chat : écrit, ou dicté au micro (transcrit par interface.voix) et ajouté au texte écrit."""
    with st.spinner("Transcription de la dictée...") if getattr(saisie, "audio", None) is not None else nullcontext():
        texte, erreur = voix.lire(saisie)
    if erreur:
        st.error(erreur)
    return texte


saisie = st.chat_input("Votre besoin, vos exigences, ou votre réponse à la proposition (clavier ou micro)",
                       accept_audio=True)
if message := lire_saisie(saisie):
    dicte = getattr(saisie, "audio", None) is not None
    dire("user", message, dicte=dicte)
    montrer_tout_de_suite(message, dicte)
    run_id = st.session_state.get("run_id")
    en_pause = run_id and session.lire(run_id)["en_pause"]
    if not en_pause:   # nouveau run à partir du message
        cas = session.cas_depuis_message(message)
        resume = (f"{len(cas['exigences_fournies'])} exigence(s) : scénario S2" if cas["scenario"] == "S2"
                  else "consigne seule : scénario S1")
        executer(lambda suivi: st.session_state.update(run_id=session.lancer(cas, llm, chemin_modele,
                                                                        max_corr, en_place=en_place, suivi=suivi)),
                 f"{resume}. Agents SA et Exigences, contrôles SF3...")
        if st.session_state.get("run_id") != run_id:
            dire("assistant", f"J'ai compris : {resume}.", st.session_state.run_id)
    else:
        repondre(run_id, "accord" if session.est_accord(message) else "refus", message)
    st.rerun()
