"""SF4 : interface de validation en conversation (Streamlit). Lancement : streamlit run interface/app.py

L'ingénieur écrit son besoin (S1) ou colle ses exigences (S2), les dicte, dépose un document (PDF, Word) qui les
contient, dépose son projet Capella (zip du dossier, ou .aird, .capella et .afm : S3, l'export en écrit une
copie) ou part d'un cas prêt ; l'assistant répond
avec la proposition (SA, exigences et leurs fonctions sources, anomalies SF3). Sous la dernière proposition,
« Valider et exporter » vaut accord et déclenche l'export ; « Demander une correction » ouvre un commentaire
transmis aux agents comme refus. Le chat reste possible : « ok » vaut accord, tout autre message est un refus.
Rien n'est écrit sans accord.
Commandes « / » (/aide, /sa, /exigences, /documentaire) : contexte des agents et consignes personnalisées, réponse
en bulle sans lancer le graphe (session.commande).
Le run courant est noté dans l'adresse de la page (?run=...) : après un rechargement, la conversation reprend
sur lui ; un run interrompu (page rechargée, message envoyé pendant le travail des agents) est poursuivi.
Historique (barre latérale) : les analyses passées ; un clic en rouvre une par le même mécanisme (?run=...), avec
sa conversation enregistrée (sorties/reprise/<id>_conversation.json), sans rappeler les agents.
"""
from __future__ import annotations
import base64
import datetime
import json
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))   # lancé hors du paquet par streamlit

from contextlib import nullcontext
import streamlit as st
from dotenv import dotenv_values
from benchmark.fournisseurs import FOURNISSEURS, PAR_DEFAUT, resoudre
from interface import cle_api, document, session, voix
from sf8 import rapport_usage as rapport_usage_module

# Une clé ajoutée à .env est prise en compte sans redémarrer ; une valeur vide de .env (« MISTRAL_API_KEY= » du
# modèle .env.exemple) n'efface pas une clé exportée dans le terminal
for _cle, _valeur in dotenv_values(cle_api.ENV).items():
    if _valeur:
        os.environ[_cle] = _valeur
st.set_page_config(page_title="Agentic MBSE", page_icon=":material/account_tree:", layout="wide")
ACCUEIL = ("Bonjour. Décrivez le système à analyser (consigne seule, scénario S1) ou collez ses exigences, "
           "une par ligne (« - Le système doit ... », scénario S2), ou déposez un document (PDF, Word) qui les "
           "contient, ou votre projet Capella à compléter (son zip, scénario S3). Vous pouvez aussi partir d'un "
           "cas prêt dans le panneau de gauche. Je propose l'analyse système (SA) et les exigences reliées à leurs "
           "fonctions ; rien n'est écrit sans votre accord. "
           "`/aide` liste les commandes pour voir ou compléter les consignes des agents.")
STYLE = pathlib.Path(__file__).with_name("style.css")
LOGO = ('<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32" fill="none" '
        'stroke="#7FC4EE" stroke-width="2"><rect x="3" y="3" width="10" height="8" rx="2"/>'
        '<rect x="19" y="3" width="10" height="8" rx="2"/><rect x="11" y="21" width="10" height="8" rx="2"/>'
        '<path d="M8 11v5h16v-5M16 16v5"/></svg>')
SCENARIOS = [("S1", "Partir d'une consigne", "Une phrase de besoin suffit : je déduis la SA."),
             ("S2", "Partir des exigences", "Collez-les, une par ligne (« - Le système doit ... »), ou déposez "
                                                  "le PDF ou le Word qui les contient."),
             ("S3", "Compléter un modèle", "Déposez le zip de votre projet Capella (ou ses .aird, .capella et "
                                           ".afm) ; cas prêts aida_s3 et ife_s3 à gauche.")]
TERMINE = ("Ce run est terminé. Pour une nouvelle analyse, décrivez le système ou collez ses exigences ; "
           "« Nouvelle analyse » repart de zéro.")
EN_COURS = ("Les agents travaillent encore sur cette analyse : votre message n'est pas pris en compte. Renvoyez-le "
            "quand la proposition sera affichée.")
QUESTION_EN_PAUSE = ("La proposition attend votre décision : « ok » ou le bouton de validation pour l'accepter, ou "
                     "« Demander une correction » en disant ce qu'il faut changer. Rien n'a été relancé.")
st.html(f"<style>{STYLE.read_text(encoding='utf-8')}</style>")
# Textes anglais de la zone de saisie que Streamlit 1.64 ne permet pas de régler (info-bulle du trombone, zone de
# dépôt, libellés lus par les lecteurs d'écran) : traduits dans la page, sans appel réseau. Le script observe la page
# (la zone de saisie est redessinée à chaque interaction) et n'est installé qu'une fois.
TRADUCTIONS = {"Upload or drag and drop files": "Joindre un document ou un projet Capella (glisser-déposer possible)",
               "Upload or drag and drop a file": "Joindre un document (glisser-déposer possible)",
               "Drag and drop files here": "Déposez vos fichiers ici", "Upload files": "Joindre des fichiers",
               "Send message": "Envoyer", "Start recording": "Dicter au micro", "Stop recording": "Arrêter",
               "Cancel recording": "Annuler la dictée", "Submit recording": "Transcrire la dictée"}
FRANCISER = """<script>
(() => {
  if (window.agenticFrancise) return;
  window.agenticFrancise = true;
  const T = TRADUCTIONS;
  const traduire = (t) => {
    for (const [en, fr] of Object.entries(T)) if (t.startsWith(en)) return fr + t.slice(en.length);
    return null;
  };
  const parcourir = (racine) => {
    const it = document.createTreeWalker(racine, NodeFilter.SHOW_TEXT);
    for (let n = it.nextNode(); n; n = it.nextNode()) {
      const fr = traduire(n.nodeValue);
      if (fr !== null) n.nodeValue = fr;
    }
    racine.querySelectorAll && racine.querySelectorAll("[aria-label]").forEach((e) => {
      const fr = traduire(e.getAttribute("aria-label"));
      if (fr !== null) e.setAttribute("aria-label", fr);
    });
  };
  parcourir(document.body);
  new MutationObserver((ms) => ms.forEach((m) => m.addedNodes.forEach((n) => {
    if (n.nodeType === Node.TEXT_NODE) { const fr = traduire(n.nodeValue); if (fr !== null) n.nodeValue = fr; }
    else if (n.nodeType === Node.ELEMENT_NODE) parcourir(n);
  }))).observe(document.body, {childList: true, subtree: true});
})();
</script>""".replace("TRADUCTIONS", json.dumps(TRADUCTIONS, ensure_ascii=False))
st.html(FRANCISER, unsafe_allow_javascript=True)
ACCEPTEES = "à la validation, listée"   # ligne du journal de l'export (noeuds.export)


def dire(role: str, texte: str = "", run_id: str | None = None, dicte: bool = False,
         fichiers: list[str] | None = None, extrait: str = "", depliants: list | None = None) -> None:
    """Ajoute un message ; avec run_id, la bulle affiche l'état du run à ce moment (proposition ou export).
    dicte : message transcrit depuis le micro (mention sous la bulle). fichiers, extrait : documents déposés et
    texte qui en a été tiré (dépliant sous la bulle : on voit ce que les agents ont reçu). depliants : (titre, texte)
    affichés repliés sous la bulle (consignes d'un agent, commandes « / »)."""
    etapes = st.session_state.pop("etapes", []) if role == "assistant" else []
    st.session_state.messages.append({"role": role, "texte": texte, "run_id": run_id, "etapes": etapes,
                                      "vue": session.lire(run_id) if run_id else None, "dicte": dicte,
                                      "fichiers": fichiers or [], "extrait": extrait,
                                      "depliants": [list(d) for d in depliants or []]})
    if role == "assistant":   # une réponse clôt un échange : la conversation du run est enregistrée
        enregistrer()


def enregistrer() -> None:
    """Conversation du run courant (depuis le message qui l'a lancé), relue depuis l'historique."""
    if run_id := st.session_state.get("run_id"):
        debut = st.session_state.setdefault("debuts", {}).get(run_id, 1)
        session.enregistrer_conversation(run_id, st.session_state.messages[debut:])


def noter_run(run_id: str) -> None:
    """Run courant, gardé dans la session et dans l'adresse de la page (reprise après rechargement). Sa
    conversation commence au message de l'ingénieur qui vient de le lancer."""
    st.session_state.run_id = run_id
    st.query_params["run"] = run_id
    st.session_state.setdefault("debuts", {})[run_id] = len(st.session_state.messages) - 1
    enregistrer()


if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "assistant", "texte": ACCUEIL}]
    repris = st.query_params.get("run")
    try:
        etat_repris = session.etat_run(repris) if repris else "inconnu"
    except Exception:   # run aux fichiers corrompus dans l'adresse : nouvelle conversation
        etat_repris = "inconnu"
    if etat_repris != "inconnu":   # page rechargée ou analyse ouverte depuis l'historique : on retrouve le run
        st.session_state.run_id = repris
        st.session_state.debuts = {repris: 1}
        st.session_state.messages += session.conversation(repris)   # lecture seule : aucun agent rappelé
        # après un rechargement, un run interrompu est poursuivi plus bas ; ouvert depuis l'historique, il attend
        # le bouton « Réessayer » : ouvrir une analyse ne rappelle jamais le LLM
        if st.session_state.pop("depuis_historique", False) and etat_repris == "interrompu":
            st.session_state.run_en_echec = repris


def mentions(dicte: bool = False, fichiers: list[str] | None = None, extrait: str = "") -> None:
    """Sous une bulle de l'ingénieur : origine du message (micro, document déposé) et texte extrait du document."""
    if dicte:
        st.caption(":material/mic: dicté au micro, relu avant l'envoi")
    if fichiers:
        st.caption(":material/attach_file: " + ", ".join(fichiers))
    if extrait:
        with st.expander(f"Texte extrait ({len(extrait.splitlines())} paragraphes)"):
            st.text(extrait)


def montrer_tout_de_suite(texte: str, dicte: bool = False, fichiers: list[str] | None = None,
                          extrait: str = "") -> None:
    """Bulle de l'ingénieur affichée dès l'envoi, avant le travail des agents (1 à 3 min) : on voit ce qui a été
    tapé, compris de la dictée ou lu dans le document. Au rechargement suivant, elle est redessinée depuis
    l'historique."""
    with st.chat_message("user"):
        if texte:
            st.markdown(texte)
        mentions(dicte, fichiers, extrait)


@st.fragment
def afficher_schema(etat: dict, cle: str) -> None:
    """Schéma de la SA (Système, acteurs, échanges) ; une chaîne choisie est mise en évidence. Fragment : changer
    de chaîne ou de niveau de détail ne redessine que le schéma, pas toute la conversation."""
    chaines = {f'{c["id"]} {c["nom"]}': c["id"] for c in etat.get("chaines", [])}
    gauche, droite = st.columns([3, 2])
    choix = gauche.selectbox("Mettre en évidence une chaîne fonctionnelle", ["aucune", *chaines],
                             key=f"chaine-{cle}")
    detail = droite.toggle("Afficher les sous-fonctions", key=f"detail-{cle}",
                           value=len(etat.get("fonctions", [])) <= session.SEUIL_DETAIL)
    st.graphviz_chart(session.schema_dot(etat, chaines.get(choix), detail), width="stretch")
    st.caption("Cadres : Système et acteurs ; cadre pointillé : fonction décomposée ; "
               "flèches : échanges fonctionnels.")


def importe_dans_capella(v: dict) -> bool:
    """Le modèle est déjà dans le workspace Capella de l'ingénieur (import automatique ou import direct)."""
    return any(ligne.startswith(("SF5 : importé dans Capella", "SF5 : import direct ")) for ligne in v["journal"])


def import_direct(v: dict) -> bool:
    """Le projet de l'ingénieur lui-même a été modifié (pas une copie) : ligne du journal de noeuds.export."""
    return any(ligne.startswith("SF5 : import direct ") for ligne in v["journal"])


def afficher_telechargements(v: dict, cle_bulle: str) -> None:
    """Fichiers de l'export ; la copie Capella en zip (le .aird seul ne s'ouvre pas). Données lues seulement au
    clic (pas à chaque réaffichage) et clé propre à la bulle (deux exports d'un même projet ne se heurtent pas).
    En avant : la spécification Word, et le zip seulement si le modèle n'est pas déjà dans Capella ; le reste
    (JSON, Markdown, images, zip après import) dans « Autres fichiers » : utile à l'équipe, pas à l'ingénieur."""
    fichiers = [pathlib.Path(f) for f in v["fichiers"] if pathlib.Path(f).is_file()]
    importe = importe_dans_capella(v)

    def bouton(chemin: pathlib.Path) -> None:
        if chemin.suffix == ".aird":
            st.download_button("Télécharger la copie Capella (.zip)", data=lambda c=chemin: session.archive_copie(c),
                               file_name=f"{chemin.parent.name}.zip", on_click="ignore",
                               key=f"dl-{cle_bulle}-{chemin.parent.name}.zip")
        else:
            libelle = ("Télécharger la spécification (Word)" if chemin.suffix == ".docx"
                       else f"Télécharger {chemin.name}")
            st.download_button(libelle, data=lambda c=chemin: c.read_bytes(), file_name=chemin.name,
                               on_click="ignore", key=f"dl-{cle_bulle}-{chemin.name}")

    word = [f for f in fichiers if f.suffix == ".docx"]
    principaux = word or [f for f in fichiers if f.name == "specification.md"]
    if not importe:
        principaux = [f for f in fichiers if f.suffix == ".aird"] + principaux
    for f in fichiers:
        if f.suffix == ".aird" and import_direct(v):   # ni une copie, ni encore rechargé dans Capella
            st.markdown(f"Votre projet modifié : dossier **{f.parent.name}**")
        elif f.suffix == ".aird":
            st.markdown(f"Copie Capella : dossier **{f.parent.name}**"
                        + (" (importée dans votre workspace Capella)" if importe else ""))
    for f in principaux:
        bouton(f)
    autres = [f for f in fichiers if f not in principaux]
    if autres:
        with st.expander("Autres fichiers"):
            for f in autres:
                bouton(f)
    dossiers = sorted({str(f.parent) for f in fichiers})
    if dossiers:   # chemin complet à la demande : utile pour ouvrir la copie dans Capella, encombrant sinon
        with st.expander("Emplacement des fichiers sur ce poste"):
            for d in dossiers:
                st.code(d, language=None)


def proposer_reimport(run_id: str, cle_bulle: str) -> None:
    """Après un import dans Capella qui n'a pas abouti : le relancer sur la copie déjà écrite, sans refaire
    l'analyse (les agents ne sont pas rappelés)."""
    if st.button("Réessayer l'import dans Capella", key=f"reimport-{cle_bulle}", icon=":material/refresh:"):
        with st.spinner("Import, migration et validation par Capella (environ 1 min)..."):
            try:
                lignes, ok = session.reimporter(run_id)
            except Exception as e:
                lignes, ok = [f"SF5 : import Capella impossible : {e}"], False
        titre = "Importé dans Capella." if ok else "L'import dans Capella n'a pas abouti."
        dire("assistant", titre + "\n\n" + "\n".join(f"- {ligne.removeprefix('SF5 : ')}" for ligne in lignes))
        st.rerun()


def afficher_modifications(pause: dict) -> None:
    """Modification d'une analyse exportée : demande de l'ingénieur et écarts avec la version approuvée."""
    m = pause.get("modifications")
    if not m:
        return
    from sf3.ecarts import resume
    st.info(f"Modification de l'analyse exportée : {pause.get('demande_revision', '')}  \n"
            f"Par rapport à la version approuvée : {resume(m)}. Vérifiez qu'aucun élément n'a changé sans que vous "
            "l'ayez demandé.")
    lignes = [f"- {mot} : {x['type']} {x['id']} {x['nom']}" for cle, mot in
              (("ajoutes", "ajouté"), ("modifies", "modifié"), ("supprimes", "supprimé")) for x in m.get(cle, [])]
    if lignes:
        with st.expander("Éléments changés"):
            st.markdown("\n".join(lignes))


def formulaire_modification(run_id: str, cle_bulle: str) -> None:
    """Après l'export : faire évoluer l'analyse (aller-retour). Nouvelle analyse qui repart de la version
    approuvée ; celle-ci et ses fichiers ne changent pas."""
    with st.expander("Faire évoluer cette analyse", icon=":material/edit_note:"):
        st.caption("Le modèle Capella, les exigences ou la spécification ne vous conviennent pas, ou vous voulez les "
                   "mettre à jour ? Décrivez la modification : les agents repartent de la version approuvée et ne "
                   "changent que ce que vous demandez. Vous relirez la nouvelle proposition, avec la liste des "
                   "changements, avant tout nouveau fichier.")
        texte = st.text_area("Que faut-il changer ?", key=f"modif-{cle_bulle}",
                             placeholder="Par exemple : ajouter une fonction « Enregistrer la vidéo » reliée à REQ-004")
        if st.button("Préparer la modification", key=f"modifier-{cle_bulle}", icon=":material/edit:"):
            if len(texte.strip()) < 10:
                st.warning("Précisez ce qui doit changer (quelques mots au moins).")
            else:
                st.session_state.modification_a_lancer = (run_id, texte.strip())
                st.rerun()


def afficher_run(v: dict, cle_bulle: str = "", detail: bool = True, run_id: str | None = None) -> None:
    """detail=False (propositions précédentes) : chiffres seulement, le détail à la demande ; on ne renvoie pas
    au navigateur un schéma et six tableaux par bulle à chaque interaction."""
    if v["en_pause"]:
        etat, anomalies = v["pause"]["etat"], v["pause"]["anomalies"]
        auto, refus = session.corrections_automatiques(v["journal"]), v.get("refus", 0)
        sa = v.get("etape") == "sa"   # génération pas à pas : analyse système seule, avant l'agent Exigences
        st.markdown(f"**{'Analyse système à valider' if sa else 'Proposition à valider'}** "
                    f"({session.accord(auto, 'correction')} {'automatique' if auto < 2 else 'automatiques'}"
                    + (f", {refus} à votre demande)" if refus else ")"))
        afficher_modifications(v["pause"])
        if sa:
            st.caption("Génération pas à pas, étape 1 sur 2 : fonctions, échanges, capacités et chaînes. Votre accord "
                       "lance l'agent Exigences sur cette analyse système ; rien n'est écrit avant la validation "
                       "finale.")
        compteurs = [("Capacités", "capacites"), ("Fonctions", "fonctions"), ("Échanges", "echanges"),
                     ("Chaînes", "chaines")] + ([] if sa else [("Exigences", "exigences"),
                                                               ("Contraintes", "contraintes")])
        with st.container(key=f"chiffres-{cle_bulle}"):   # clé : mise en page téléphone (style.css)
            cols = st.columns(len(compteurs))
            for col, (titre, cle) in zip(cols, compteurs):
                col.metric(titre, len(etat.get(cle, [])))
        if not detail and not st.toggle("Afficher le détail de cette proposition", key=f"voir-{cle_bulle}"):
            return
        nouvelles = [a for a in anomalies if not a.get("preexistante")]
        if anomalies:
            st.warning(f"{session.accord(len(nouvelles), 'anomalie')} à arbitrer"
                       + (f", plus {len(anomalies) - len(nouvelles)} déjà dans le modèle d'entrée"
                          if len(nouvelles) < len(anomalies) else ""))
            st.caption("Chaque anomalie : son code, le message complet des contrôles SF3 et les éléments concernés, "
                       "à retrouver dans les onglets ci-dessous (EXC : Échanges, FCT : Fonctions, REQ : Exigences...). "
                       "Valider quand même les accepte : elles seront listées dans la spécification exportée.")
            for g in session.anomalies_groupees(anomalies, etat):
                with st.container(border=True):
                    st.markdown(f"**{g['code']}**" + (" · déjà dans le modèle d'entrée" if g["preexistante"] else "")
                                + f"  \n{g['message']}")
                    st.caption(f"Élément{'s' if len(g['elements']) > 1 else ''} concerné"
                               f"{'s' if len(g['elements']) > 1 else ''} : " + " ; ".join(g["elements"]))
        else:
            st.success("Aucune anomalie SF3")
        tables = session.tableaux(etat)
        if sa:   # exigences pas encore produites (S3 : celles du modèle d'entrée restent montrées)
            tables = {nom: lignes for nom, lignes in tables.items() if lignes}
        onglets = st.tabs(["Schéma", *tables])
        with onglets[0]:
            afficher_schema(etat, cle_bulle)
        for onglet, lignes in zip(onglets[1:], tables.values()):
            with onglet:
                st.dataframe(lignes, hide_index=True)
    elif v["statut"] == "exporte":
        copie = any(f.endswith(".aird") for f in v["fichiers"]) and not importe_dans_capella(v)
        if import_direct(v):
            st.success("Modèle validé et écrit directement dans votre projet. Téléchargez la spécification "
                       "ci-dessous.")
        else:
            st.success("Modèle validé et exporté. Téléchargez " + ("la copie Capella et la spécification" if copie
                                                                  else "la spécification") + " ci-dessous.")
        for ligne in v["journal"]:   # import automatique dans Capella (sf5.import_capella), si configuré
            if ligne.startswith(("SF5 : importé dans Capella", "SF5 : Capella ouvert", "SF5 : Capella non ouvert",
                                 "SF5 : sauvegarde du projet avant import direct", "SF5 : import direct : ")) \
                    or ACCEPTEES in ligne:
                st.info(ligne.removeprefix("SF5 : "))
            elif ligne.startswith("SF5 : spécification Word non écrite"):   # noeuds.agent_documentaire
                st.warning(ligne.removeprefix("SF5 : "))
        afficher_telechargements(v, cle_bulle)
        if detail and run_id:
            formulaire_modification(run_id, cle_bulle)
    elif v["statut"] == "export_incomplet":
        # l'état approuvé, la spécification et, le plus souvent, la copie Capella sont écrits : seule une étape de
        # SF5 (copie, relecture ou import dans Capella) n'a pas abouti
        st.warning("Validé et exporté, mais une étape de l'export n'a pas abouti :")
        etapes_sf5 = [ligne.removeprefix("SF5 : ") for ligne in v["journal"]
                      if ligne.startswith("SF5 : ") and ligne != "SF5 : export" and ACCEPTEES not in ligne]
        st.markdown("\n".join(f"- {ligne}" for ligne in etapes_sf5))
        for ligne in v["journal"]:   # pas une étape ratée : la trace de l'arbitrage de l'ingénieur
            if ACCEPTEES in ligne:
                st.info(ligne.removeprefix("SF5 : "))
        afficher_telechargements(v, cle_bulle)
        import_rate = any(ligne.startswith("import Capella") for ligne in etapes_sf5)
        if detail and run_id and import_rate and any(f.endswith(".aird") for f in v["fichiers"]):
            proposer_reimport(run_id, cle_bulle)
        if detail and run_id:
            formulaire_modification(run_id, cle_bulle)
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
        # run arrêté sur une erreur (quota, réseau) : pas de reprise automatique à chaque réaffichage
        st.session_state.run_en_echec = st.session_state.get("run_id")
        conseil = (" ; pour essayer sans clé, choisissez le LLM « faux » dans le panneau de gauche"
                   if "absente" in str(e) else "")
        from orchestration.llm import erreur_api
        dire("assistant", f"Je n'ai pas pu aller au bout : {erreur_api(e) or e}{conseil}")


@st.fragment(run_every=3)
def attendre_les_agents(run_id: str) -> None:
    """Agents encore au travail ailleurs : la page se met à jour toute seule dès qu'ils ont fini leur étape."""
    if session.etat_run(run_id) != "en_cours":
        st.rerun(scope="app")
    st.info(":material/hourglass_top: Les agents terminent leur étape en cours (page rechargée pendant leur travail, "
            "ou analyse ouverte dans un autre onglet). La page se met à jour toute seule.")


def lancer(cas, texte: str, modele: str | None = None) -> None:
    """Nouveau run ; son identifiant est noté dès le départ (reprise possible si la page est rechargée).
    modele : projet Capella déposé, qui remplace le modèle du panneau de gauche ; jamais d'import direct (le projet
    déposé est déjà une copie de travail dans sorties/, l'export en écrit une autre copie)."""
    avant = st.session_state.get("run_id")
    executer(lambda suivi: session.lancer(cas, llm, modele or chemin_modele, max_corr,
                                          en_place=en_place and not modele, suivi=suivi, au_depart=noter_run,
                                          pas_a_pas=pas_a_pas),
             "Agent SA, contrôles SF3..." if pas_a_pas else "Agents SA et Exigences, contrôles SF3...")
    if st.session_state.get("run_id") != avant and session.etat_run(st.session_state.run_id) != "interrompu":
        # faux LLM qui rejoue un autre sujet (IFE pour un projet déposé...) : dit clairement, avec la proposition
        if avis := session.avis_demonstration(st.session_state.run_id):
            texte = "\n\n".join(t for t in (texte, f":material/info: {avis}") if t)
        dire("assistant", texte, st.session_state.run_id)


def ouvrir(run_id: str | None) -> None:
    """Ouvre une analyse de l'historique (None : nouvelle analyse) par le même chemin qu'un rechargement de la
    page sur ?run= ; les réglages (LLM, modèle...) sont gardés."""
    for cle in ("messages", "run_id", "etapes", "debuts", "run_en_echec", "suppression"):
        st.session_state.pop(cle, None)
    st.query_params.clear()
    if run_id:
        st.query_params["run"] = run_id
        st.session_state.depuis_historique = True
    st.rerun()


def historique() -> None:
    """Barre latérale : nouvelle analyse, les 20 analyses les plus récentes regroupées par jour, et pour
    l'analyse ouverte, renommer ou supprimer (après confirmation)."""
    st.header("Historique")
    if st.button("Nouvelle analyse", key="nouvelle", icon=":material/add:", width="stretch"):
        ouvrir(None)
    runs = session.lister_runs(limite=20)
    courant = st.session_state.get("run_id")
    if not runs:
        st.caption("Aucune analyse pour l'instant.")
    with st.container(height=320 if len(runs) > 6 else "content", border=False):
        jour = None
        for r in runs:
            if session.jour_lisible(r["date"]) != jour:
                jour = session.jour_lisible(r["date"])
                st.caption(jour)
            # pas d'info-bulle (elle restait affichée après le clic, sur le bouton du dessus) : le détail est dans
            # « Cette analyse » ; statut insécable (« en pause » jamais coupé) ; analyse ouverte en évidence
            # (bouton primary, style.css) avec une icône
            ouverte = r["id"] == courant
            statut = r["libelle"].replace(" ", " ")
            # ligne de l'historique : bouton pleine largeur, corbeille posée à droite et visible au survol
            # seulement (style.css, st-key-ligne- / st-key-corbeille-)
            with st.container(key=f"ligne-{r['id']}"):
                if st.button(f"{r['titre']}\u00a0· {statut}", key=f"historique-{r['id']}", width="stretch",
                             type="primary" if ouverte else "secondary",
                             icon=":material/chevron_right:" if ouverte else None):
                    ouvrir(r["id"])
                if st.button("", key=f"corbeille-{r['id']}", icon=":material/delete:", type="tertiary"):
                    if session.preference("suppression_sans_confirmation"):
                        supprimer_analyse(r["id"], ouverte)
                    st.session_state.suppression = r["id"]
                    st.rerun()
            if st.session_state.get("suppression") == r["id"]:
                confirmer_suppression(r["id"], ouverte)
    ouvert = next((r for r in runs if r["id"] == courant), None)
    if not ouvert:
        return
    with st.expander("Cette analyse"):
        st.caption(f"Scénario {ouvert['scenario']} · {ouvert['libelle']} · {ouvert['date']:%d/%m/%Y %H:%M} · "
                   f"run {ouvert['id']}")
        titre = st.text_input("Titre", value=ouvert["titre"], key=f"titre-{courant}")
        if st.button("Renommer", key=f"renommer-{courant}", icon=":material/edit:"):
            session.renommer(courant, titre)
            st.rerun()
        if st.button("Supprimer", key=f"supprimer-{courant}", icon=":material/delete:"):
            st.session_state.suppression = courant
            st.rerun()


def supprimer_analyse(run_id: str, ouverte: bool) -> None:
    session.supprimer(run_id)
    st.session_state.pop("suppression", None)
    if ouverte:
        ouvrir(None)
    st.rerun()


def confirmer_suppression(run_id: str, ouverte: bool) -> None:
    """Confirmation sous l'analyse de l'historique ; « Ne plus afficher ce message » : la corbeille supprime
    ensuite directement (préférence gardée dans sorties/preferences_interface.json)."""
    with st.container(border=True, key=f"confirmation-{run_id}"):
        st.markdown("Voulez-vous supprimer cette analyse ?")
        st.caption("Sa conversation et ses fichiers dans sorties/ seront effacés (une sauvegarde d'import direct "
                   "est gardée).")
        plus = st.checkbox("Ne plus afficher ce message", key=f"plus-afficher-{run_id}")
        gauche, droite = st.columns(2)
        if gauche.button("Supprimer", key=f"confirmer-{run_id}", type="primary"):
            if plus:
                session.regler_preference("suppression_sans_confirmation", True)
            supprimer_analyse(run_id, ouverte)
        if droite.button("Annuler", key=f"annuler-{run_id}"):
            st.session_state.pop("suppression", None)
            st.rerun()


def cle_disponible(nom: str) -> bool:
    cle = resoudre(nom).get("cle")
    return cle is None or bool(os.getenv(cle))


def configurer_acces() -> None:
    """Encart « Configurer l'accès au LLM » : au premier lancement sans clé, ou à la demande (« Changer de clé »).
    Gemini (gratuit, recommandé depuis le 29/11), Mistral (payant à l'usage depuis la fin de l'offre « Experiment »)
    ou Groq (gratuit, non mesuré). La clé collée est testée par un petit appel, puis écrite dans .env ; elle n'est
    jamais réaffichée. « Continuer sans clé » garde le faux LLM (réponses enregistrées)."""
    with st.container(border=True, key="config_llm"):
        st.markdown("#### :material/key: Configurer l'accès au LLM")
        st.markdown("Une clé API suffit, à créer une fois. **Gemini** est gratuit et mesuré sur nos cas au niveau "
                    "de Mistral : c'est le choix recommandé. Mistral est désormais payant à l'usage (son offre "
                    "gratuite « Experiment » n'existe plus). Groq est gratuit, mais pas encore mesuré.")
        acces = st.radio("Fournisseur", list(cle_api.ACCES), key="acces", horizontal=True,
                         format_func=lambda k: cle_api.ACCES[k]["libelle"])
        f = cle_api.ACCES[acces]
        st.markdown("\n".join(f"{n}. {session.insecables(e)}" for n, e in enumerate(f["etapes"], 1)))
        st.link_button(f"Ouvrir la console {f['nom']}", f["console"], icon=":material/open_in_new:")
        st.text_input(f"Clé API {f['nom']}", type="password", key="cle_api", autocomplete="off",
                      placeholder="Collez la clé ici", help="Enregistrée dans le fichier .env de ce poste, "
                      f"jamais affichée ni envoyée ailleurs qu'à {f['nom']}")
        gauche, droite = st.columns(2)
        tester = gauche.button("Tester et enregistrer", key="tester_cle", type="primary",
                               icon=":material/check:", width="stretch")
        libelle = "Annuler" if cle_api.configuree() else "Continuer sans clé (faux LLM)"
        if droite.button(libelle, key="sans_cle", width="stretch"):
            st.session_state.config_fermee = True
            st.session_state.pop("config_ouverte", None)
            st.rerun()
        if tester:
            with st.spinner(f"Appel de test à {f['nom']}..."):
                ok, message = cle_api.enregistrer(st.session_state.get("cle_api", ""), acces)
            if ok:
                st.session_state.update(config_fermee=True, cle_enregistree=message, llm_par_defaut=f["modele"],
                                        effacer_cle=True)
                st.session_state.pop("config_ouverte", None)
                st.rerun()
            st.error(f"Clé non enregistrée : {message}.")
        st.caption("Sans clé, le LLM « faux » rejoue des réponses enregistrées : utile pour découvrir l'outil. "
                   "La clé peut être changée plus tard depuis le panneau de gauche.")


def rapport_usage() -> None:
    """Livraison au tuteur : rapport d'usage à renvoyer à l'équipe, préparé à la demande (il relit toutes les
    analyses). Mesures seulement : aucun besoin, nom, texte ou chemin ; commentaires des refus sur option."""
    with st.expander("Rapport d'usage pour l'équipe", icon=":material/analytics:"):
        st.caption("Durées, corrections, anomalies et validation Capella de vos analyses, sans leur contenu : "
                   "ni besoin, ni noms, ni textes. À renvoyer à l'équipe Agentic MBSE.")
        commentaires = st.checkbox("Inclure mes demandes de correction", key="rapport_commentaires",
                                   help="Le texte de vos refus aide à améliorer les agents, mais peut citer le "
                                        "système étudié : à cocher seulement s'il ne contient rien de confidentiel")
        if st.button("Préparer le rapport", key="rapport_preparer"):
            r = rapport_usage_module.rapport(commentaires=commentaires)
            st.session_state.rapport_usage = json.dumps(r, indent=2, ensure_ascii=False)
            st.session_state.rapport_usage_resume = rapport_usage_module.en_markdown(r)
            st.session_state.rapport_usage_date = datetime.datetime.now()
        if st.session_state.get("rapport_usage"):
            prepare = st.session_state.get("rapport_usage_date") or datetime.datetime.now()
            st.caption(f"Préparé le {prepare:%d/%m à %H:%M} ; « Préparer le rapport » de nouveau après d'autres "
                       "analyses.")
            # recette du 24/11 : téléchargement non confirmé. Clic sans réexécution de la page (comme les autres
            # téléchargements : sinon un run interrompu pouvait repartir), nom daté (pas de « (1) » sous Windows)
            st.download_button("Télécharger le rapport (JSON)", st.session_state.rapport_usage.encode("utf-8"),
                               file_name=f"rapport_usage_agentic_mbse_{prepare:%Y%m%d_%H%M}.json",
                               mime="application/json", on_click="ignore", key="rapport_telecharger",
                               icon=":material/download:")
            with st.popover("Voir ce qui sera envoyé"):
                st.markdown(st.session_state.rapport_usage_resume)


def utilisation_llm(llm: str) -> None:
    """SF7 : encart « Utilisation du LLM » (barre latérale) : tokens du mois sur ce poste et, si une limite est connue
    (donnée par le fournisseur à un appel, ou LIMITE_TOKENS_MOIS de .env), jauge, restant et source ; alerte à 80 %
    et à 95 %. Rien avec le LLM « faux »."""
    u = session.utilisation(llm)
    if u is None:
        return
    with st.container(border=True, key="utilisation_llm"):
        st.markdown("**:material/data_usage: Utilisation du LLM**")
        st.markdown(u["compteur"])
        if u["taux"] is not None:
            st.progress(u["taux"], text=u["jauge"])
        elif u["jauge"]:
            st.markdown(u["jauge"])
        if u["alerte"]:
            (st.error if u["alerte"] == "critique" else st.warning)(u["message_alerte"], icon=":material/warning:")
        st.caption(u["source"])
        for ligne in u["debits"]:
            st.caption(ligne)


# Accès au LLM : clé enregistrée au tour précédent, champ vidé avant sa création ; LLM par défaut sélectionné
if st.session_state.pop("effacer_cle", False):
    st.session_state["cle_api"] = ""
if choisi := st.session_state.pop("llm_par_defaut", None):   # LLM de la clé tout juste enregistrée
    st.session_state["llm"] = choisi

with st.sidebar:
    logo = base64.b64encode(LOGO.encode()).decode()
    st.html(f'<div class="marque"><img src="data:image/svg+xml;base64,{logo}" alt="" width="32"><div>'
            '<b>Agentic MBSE</b><small>Analyse système ARCADIA</small></div></div>')
    historique()
    rapport_usage()
    st.header("Réglages")
    choix_llm = ["faux", *FOURNISSEURS]
    # gemini-lite avec une clé Gemini, sinon Mistral ou Groq si leur clé est là, sinon réponses enregistrées
    defaut = PAR_DEFAUT if cle_disponible(PAR_DEFAUT) else cle_api.llm_par_defaut()
    llm = st.selectbox("LLM", choix_llm, index=choix_llm.index(defaut), key="llm",
                       help="faux : réponses enregistrées, sans réseau ni clé")
    if llm != "faux" and not cle_disponible(llm):
        st.caption(f"Clé {resoudre(llm)['cle']} absente de .env : choisir « faux » pour essayer sans clé.")
    if llm != "faux" and resoudre(llm).get("type") != "ollama":   # livraison au tuteur Thales : données sortantes
        st.caption(":material/public: Ce que vous saisissez ou déposez est envoyé à l'API du fournisseur, hors de ce "
                   "poste : aucune donnée confidentielle. Pour des données internes, LLM local `ollama-qwen`.",
                   help="Ollama tourne sur votre poste : le texte saisi ne sort pas (qualité des propositions non "
                        "mesurée ; README, « Modèles locaux »). La dictée, elle, passe toujours par Mistral.")
    if voix.disponible() and (llm == "faux" or resoudre(llm).get("cle") != voix.CLE):   # recette du 28/11, point 12
        # la transcription (Voxtral) part chez Mistral quel que soit le LLM choisi : à dire avec un LLM local
        st.caption(":material/mic: La dictée est transcrite par Mistral (Voxtral) : le son quitte ce poste, même "
                   "avec ce LLM. Pour des données internes, tapez plutôt que de dicter.")
    elif not voix.disponible() and llm != "faux":   # recette du 30/11 : avec Gemini seul, le micro disparaissait
        st.caption(":material/mic_off: Pas de micro : la dictée passe par Mistral et demande une clé Mistral facturée "
                   "(MISTRAL_API_KEY), en plus de celle de ce LLM.")
    utilisation_llm(llm)
    modele = st.selectbox("Modèle Capella", list(session.MODELES), key="modele",
                          help="Si un modèle est choisi, l'état approuvé est écrit dans une copie")
    projet = st.text_input("Ou votre projet Capella (.aird)", key="projet",
                           help="Chemin du .aird de votre projet ; remplace le modèle choisi ci-dessus")
    # case ignorée si le chemin est vidé : sinon l'import direct visait le modèle vide du dépôt
    en_place = bool(projet.strip()) and st.checkbox(
        "Import direct dans ce projet", key="en_place",
        help="Après votre accord, le projet est sauvegardé puis modifié directement ; dans Capella, rafraîchir (F5) "
             "ou rouvrir le projet")
    if en_place:   # Capella garde sa session en mémoire : l'enregistrer après l'import écraserait l'import
        st.caption(":material/warning: Avant de valider : enregistrez et fermez ce projet dans Capella.")
    chemin_modele = projet.strip() or session.MODELES[modele]
    max_corr = int(st.number_input("Tours de correction automatique", 0, 5, 3, key="max_corr"))
    pas_a_pas = st.toggle(
        "Génération pas à pas", value=session.preference("pas_a_pas"), key="pas_a_pas",
        help="L'IA s'arrête après l'analyse système (fonctions, échanges, capacités, chaînes) : vous la validez ou la "
             "corrigez avant que l'agent Exigences ne travaille dessus. La validation finale reste obligatoire "
             "avant l'export. Vaut pour les prochaines analyses.")
    if pas_a_pas != session.preference("pas_a_pas"):   # gardé d'un lancement à l'autre
        session.regler_preference("pas_a_pas", pas_a_pas)
    if session.preference("suppression_sans_confirmation") and st.button(
            "Redemander confirmation avant de supprimer", key="reactiver_confirmation", icon=":material/undo:",
            help="Vous aviez coché « Ne plus afficher ce message » : la corbeille de l'historique supprime "
                 "directement une analyse et ses fichiers"):
        session.regler_preference("suppression_sans_confirmation", False)
        st.rerun()
    if st.button("Changer de clé" if cle_api.configuree() else "Configurer la clé API", key="changer_cle",
                 icon=":material/key:"):
        st.session_state.config_ouverte = True
    st.header("Cas prêts")
    cas_pret = st.selectbox("Partir d'un cas prêt", session.lister_cas(), key="cas_pret")
    if st.button("Lancer ce cas", key="lancer_cas"):
        st.session_state.cas_a_lancer = cas_pret   # lancé dans la zone principale, où le suivi est lisible
    run_affiche = st.session_state.get("run_id")
    if run_affiche and session.etat_run(run_affiche) == "en_pause":
        st.caption(f"Run {run_affiche} ; reprise en ligne de commande : "
                   f"`python -m orchestration.run --reprendre {run_affiche}`")


def repondre(run_id: str, verdict: str, commentaire: str) -> None:
    """Décision de l'ingénieur, qu'elle vienne du chat ou des boutons : accord (export) ou refus commenté.
    Génération pas à pas : un accord sur l'analyse système lance l'agent Exigences, il n'exporte rien."""
    sa = session.lire(run_id).get("etape") == "sa"
    if verdict == "accord" and sa:
        executer(lambda suivi: session.decider(run_id, "accord", commentaire, suivi=suivi),
                 "Agent Exigences, contrôles SF3...")
        v = session.lire(run_id)
        dire("assistant", "Analyse système validée ; voici la proposition complète, exigences comprises. Elle "
             "attend votre validation finale avant tout export." if v["en_pause"] else "", run_id)
        return
    if verdict == "accord":
        executer(lambda suivi: session.decider(run_id, "accord", commentaire, suivi=suivi), "Export...")
        dire("assistant", run_id=run_id)
        return
    executer(lambda suivi: session.decider(run_id, "refus", commentaire, suivi=suivi),
             "Correction par l'agent SA..." if sa else "Correction par les agents...")
    v = session.lire(run_id)
    if v["en_pause"]:
        reste = v["max_corrections"] - v["refus"]
        avis = {0: " C'était la dernière demande de correction possible : un nouveau refus arrêtera le run.",
                1: " Il reste une demande de correction possible."}.get(reste, "")
        suite = ("la nouvelle analyse système" if v.get("etape") == "sa" else "la nouvelle proposition")
        dire("assistant", f"Correction prise en compte ; voici {suite}." + avis, run_id)
    else:
        dire("assistant", "Le nombre maximal de demandes de correction est atteint : rien n'a été écrit. "
             "Relancez une analyse avec vos précisions." if v["statut"] == "refuse" else "", run_id)


def boutons_decision(run_id: str, i: int, etape: str | None = "finale") -> tuple[str, str] | None:
    """Boutons sous la proposition en pause ; renvoie (verdict, commentaire) si l'ingénieur a décidé.
    Les clés portent le run et la position de la bulle : uniques et stables d'une exécution à l'autre.
    etape « sa » (génération pas à pas) : l'accord lance l'agent Exigences au lieu d'exporter."""
    suffixe = f"{run_id}-{i}"
    ouvert = f"corriger-ouvert-{suffixe}"
    sa = etape == "sa"
    libelle = "Valider l'analyse système" if sa else "Valider et exporter"
    with st.container(key=f"decision-{suffixe}"):
        gauche, droite = st.columns(2)
        valider = gauche.button(libelle, key=f"valider-{suffixe}", type="primary",
                                icon=":material/check:", width="stretch")
        droite.button("Demander une correction", key=f"corriger-{suffixe}", icon=":material/edit:",
                      width="stretch", on_click=lambda: st.session_state.update({ouvert: True}))
        st.caption(("Votre accord lance l'agent Exigences sur cette analyse système. " if sa else "")
                   + "Rien n'est écrit dans le modèle sans votre accord. Le chat reste possible : **ok**, "
                   "ou ce qu'il faut corriger.")
        if valider:
            return "accord", libelle
        if st.session_state.get(ouvert):
            commentaire = st.text_area("Ce qu'il faut corriger", key=f"commentaire-{suffixe}",
                                       placeholder="Par exemple : ajouter une fonction de retour au point de départ.")
            if st.button("Envoyer la correction", key=f"envoyer-{suffixe}", icon=":material/send:"):
                if commentaire.strip():
                    return "refus", commentaire.strip()
                st.warning("Décrivez la correction attendue avant de l'envoyer.")
    return None


def lire_saisie(saisie) -> tuple[str | None, bool, dict | None]:
    """Message à traiter, s'il vient d'une dictée, et document déposé (voir document.lire). Une dictée n'est pas
    envoyée : sa transcription est remise dans la zone de saisie (réaffichage), l'ingénieur la relit, la corrige ou
    la complète, puis l'envoie par Entrée. Un document lisible lance l'analyse aussitôt ; illisible, rien n'est
    lancé et le texte tapé avec lui revient dans la zone de saisie. Les erreurs sont gardées pour être affichées
    après le réaffichage."""
    audio = getattr(saisie, "audio", None) is not None
    fichiers = bool(getattr(saisie, "files", None))
    if fichiers and audio:   # dictée prioritaire : le fichier est à redéposer
        st.session_state.erreur_document = "Fichier non pris en compte avec une dictée : redéposez-le seul."
    else:
        projet = document.est_projet(saisie)
        attente = "Lecture du projet Capella..." if projet else "Lecture du document..."
        with st.spinner(attente) if fichiers else nullcontext():
            doc, erreur = (document.lire_projet(saisie, session.dossier_projet()) if projet
                           else document.lire(saisie))
        if erreur:
            st.session_state.erreur_document = f"{'Projet' if projet else 'Document'} non lu : {erreur}."
            if texte := (getattr(saisie, "text", "") or "").strip():
                st.session_state.a_remplir = texte
            st.rerun()
        if doc:
            return None, False, doc
    with st.spinner("Transcription de la dictée...") if audio else nullcontext():
        message, a_remplir, erreur = voix.depouiller(saisie)
    if a_remplir or erreur:   # dictée : rien n'est envoyé, le texte revient dans la zone de saisie
        if erreur:
            st.session_state.erreur_dictee = erreur
        if a_remplir:
            st.session_state.a_remplir = a_remplir
            st.session_state.dictee_a_relire = not erreur
        st.rerun()
    return message, bool(message) and st.session_state.pop("dictee_a_relire", False), None


# Dictée transcrite au tour précédent : remise dans la zone de saisie, avant la création du widget (Streamlit
# refuse de changer la valeur d'un widget déjà affiché)
if "a_remplir" in st.session_state:
    st.session_state["saisie"] = st.session_state.pop("a_remplir")
    if st.session_state.get("dictee_a_relire"):
        st.toast("Dictée transcrite : relisez ou complétez, puis Entrée pour l'envoyer.", icon=":material/mic:")
# Saisie lue avant l'affichage (la barre reste en bas de page) : l'écran d'accueil disparaît dès l'envoi
saisie = st.chat_input("Votre besoin, vos exigences, ou votre réponse à la proposition (clavier, micro ou document)",
                       key="saisie", accept_audio=voix.disponible(), accept_file="multiple",
                       file_type=document.FORMATS + document.FORMATS_PROJET,
                       max_upload_size=document.TAILLE_MAX_MO)
message, dicte, doc = lire_saisie(saisie)
accueil = (len(st.session_state.messages) == 1 and not message and not doc and not st.session_state.get("cas_a_lancer")
           and not st.session_state.get("run_id"))
if accueil:
    st.html('<div class="accueil"><h1>Quel système analysons-nous ?</h1><p>Décrivez le besoin ou collez vos '
            'exigences. Je propose les capacités, les fonctions et leurs échanges, et je relie chaque exigence '
            'à sa fonction source. Rien n\'est écrit dans le modèle sans votre accord.</p></div>'
            '<div class="scenarios">' + "".join(f'<div class="scenario"><code>{c}</code><b>{t}</b><span>{d}</span>'
                                                '</div>' for c, t, d in SCENARIOS) + '</div>')
if st.session_state.get("config_ouverte") or not (cle_api.configuree() or st.session_state.get("config_fermee")):
    configurer_acces()
if enregistree := st.session_state.pop("cle_enregistree", None):
    st.success(enregistree)
for cle_erreur in ("erreur_dictee", "erreur_document"):
    if erreur := st.session_state.pop(cle_erreur, None):
        st.error(erreur)

messages = [] if len(st.session_state.messages) == 1 and accueil else st.session_state.messages
run_courant = st.session_state.get("run_id")
# Boutons seulement sous la bulle la plus récente du run courant, et si elle montre une pause ; les propositions
# précédentes sont affichées en résumé
dernier = max((i for i, m in enumerate(messages) if m.get("vue") and m.get("run_id") == run_courant), default=None)
# agents au travail sur ce run ailleurs (autre onglet, page d'avant un rechargement) : aucune décision possible ici
agents_ailleurs = bool(run_courant) and session.etat_run(run_courant) == "en_cours"
decision = None
for i, m in enumerate(messages):
    with st.chat_message(m["role"]):
        if m["texte"]:
            st.markdown(m["texte"])
        mentions(m.get("dicte", False), m.get("fichiers"), m.get("extrait", ""))
        for titre, contenu in m.get("depliants", []):
            with st.expander(titre):
                st.text(contenu)
        if m.get("etapes"):
            with st.expander(f"Déroulé ({len(m['etapes'])} étapes)"):
                st.markdown("\n".join(f"{n}. {e}" for n, e in enumerate(m["etapes"], 1)))
        if m.get("vue"):
            afficher_run(m["vue"], f"{m['run_id']}-{i}", detail=i == dernier, run_id=m["run_id"])
            if conso := session.ligne_consommation(m["vue"]):
                st.caption(conso)
            if i == dernier and m["vue"]["en_pause"] and not agents_ailleurs:
                decision = boutons_decision(run_courant, i, m["vue"].get("etape"))

# Commande « / » (/aide, /sa, /exigences, /documentaire) : traitée avant tout le reste, sans lancer le graphe ; jamais
# une analyse ni une décision, même pendant une pause (la proposition attend toujours la réponse de l'ingénieur)
if message and session.est_commande(message):
    dire("user", message, dicte=dicte)
    reponse = session.commande(message, llm, max_corr)
    dire("assistant", reponse["texte"], depliants=reponse["depliants"])
    st.rerun()

# Agents encore au travail sur ce run, dans l'exécution d'avant le rechargement de la page ou dans un autre onglet :
# on attend la fin de leur étape au lieu de le relancer une seconde fois (audit du 25/11 : deux exécutions du même
# run). Ensuite, s'il s'est arrêté entre deux étapes, il est poursuivi ci-dessous, une seule fois.
if agents_ailleurs:
    if message or doc:   # jamais une décision : l'ingénieur n'a pas encore vu la proposition
        dire("user", message or doc["tape"], dicte=dicte, fichiers=doc["noms"] if doc else None)
        dire("assistant", EN_COURS)
        st.rerun()
    attendre_les_agents(run_courant)
    st.stop()

# Run interrompu (page rechargée ou message envoyé pendant le travail des agents) : il est poursuivi. Un message
# arrivé pendant ce travail n'est jamais pris pour une décision : l'ingénieur n'a pas encore vu la proposition.
if run_courant and session.etat_run(run_courant) == "interrompu":
    en_echec = st.session_state.get("run_en_echec") == run_courant
    if not en_echec or st.button("Réessayer : reprendre le travail des agents", key=f"reessayer-{run_courant}",
                                 icon=":material/refresh:"):
        if message:
            dire("user", message, dicte=dicte)
            montrer_tout_de_suite(message, dicte)
        if doc:
            dire("user", doc["tape"], fichiers=doc["noms"])
            montrer_tout_de_suite(doc["tape"], fichiers=doc["noms"])
        st.session_state.pop("run_en_echec", None)
        executer(lambda suivi: session.poursuivre(run_courant, suivi=suivi), "Reprise du travail des agents...")
        if session.etat_run(run_courant) != "interrompu":
            dire("assistant", "Travail des agents repris après une interruption"
                 + (" ; votre message, arrivé pendant ce travail, n'est pas pris comme décision : répondez après "
                    "avoir lu la proposition" if message else "")
                 + (" ; votre document, arrivé pendant ce travail, n'a pas été analysé : redéposez-le pour une "
                    "nouvelle analyse" if doc else "") + ".", run_courant)
        st.rerun()

if decision:   # raccourci équivalent au chat : « ok » ou refus commenté
    verdict, commentaire = decision
    dire("user", commentaire)
    montrer_tout_de_suite(commentaire)
    repondre(run_courant, verdict, commentaire)
    st.rerun()

if cas_a_lancer := st.session_state.pop("cas_a_lancer", None):
    dire("user", f"Cas prêt : {cas_a_lancer}")
    montrer_tout_de_suite(f"Cas prêt : {cas_a_lancer}")
    lancer(cas_a_lancer, "")
    st.rerun()

if modification := st.session_state.pop("modification_a_lancer", None):
    origine, demande = modification
    dire("user", f"Modification demandée : {demande}")
    montrer_tout_de_suite(f"Modification demandée : {demande}")
    avant = st.session_state.get("run_id")
    executer(lambda suivi: session.reviser(origine, demande, llm=llm, suivi=suivi, au_depart=noter_run,
                                           pas_a_pas=pas_a_pas),
             "Agents repartis de la version approuvée, contrôles SF3...")
    if st.session_state.get("run_id") != avant and session.etat_run(st.session_state.run_id) != "interrompu":
        dire("assistant", "J'ai repris la version approuvée avec votre demande. Voici la nouvelle proposition et ce "
                          "qui change ; l'analyse précédente et ses fichiers restent dans l'historique.",
             st.session_state.run_id)
    st.rerun()

if doc and doc.get("aird"):   # projet Capella déposé : S3 sur ce modèle, l'export en écrit une copie
    dire("user", doc["tape"], fichiers=doc["noms"])
    montrer_tout_de_suite(doc["tape"], fichiers=doc["noms"])
    cas = session.cas_depuis_projet(doc["aird"], doc["projet"], doc["tape"])
    lancer(cas, f"J'ai reçu le projet Capella « {doc['projet']} » : {session.resumer(cas)}. Après votre accord, "
                "l'export en écrira une copie dans sorties/ ; votre projet n'est pas modifié.", modele=doc["aird"])
    st.rerun()

if doc:   # document déposé : toujours une nouvelle analyse (même si une proposition attend une réponse)
    dire("user", doc["tape"], fichiers=doc["noms"], extrait=doc["texte"])
    montrer_tout_de_suite(doc["tape"], fichiers=doc["noms"], extrait=doc["texte"])
    cas = session.cas_depuis_document(doc["texte"])
    lancer(cas, f"J'ai lu {', '.join(doc['noms'])} : {session.resumer(cas)}. Le texte extrait est sous votre "
                "message.")
    st.rerun()

if message:
    dire("user", message, dicte=dicte)
    montrer_tout_de_suite(message, dicte)
    etat = session.etat_run(run_courant) if run_courant else "inconnu"
    if etat == "en_pause" and session.question_d_accord(message):   # « oui ? » : ni accord, ni refus
        dire("assistant", QUESTION_EN_PAUSE)
    elif etat == "en_pause":
        repondre(run_courant, "accord" if session.est_accord(message) else "refus", message)
    elif etat == "termine" and session.est_politesse(message):   # « merci » : pas de nouvelle analyse
        dire("assistant", TERMINE)
    else:   # nouveau run à partir du message
        cas = session.cas_depuis_message(message)
        lancer(cas, f"J'ai compris : {session.resumer(cas)}.")
    st.rerun()
