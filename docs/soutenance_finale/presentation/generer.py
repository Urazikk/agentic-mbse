# ruff: noqa
"""Support de la soutenance finale (modèle « Marine ») : python generer.py puis node rendre.js.

Écrit presentation.html (une section 1920 x 1080 par diapositive). Contenu repris de la V3 et des notes de
revue du 15/12 : moins de texte, aucun pictogramme, un schéma par idée, résultats en un tableau."""
import pathlib

ICI = pathlib.Path(__file__).resolve().parent
EQUIPE = ["Mathis Leitao", "Hugo Bassaget", "Simon Gallais", "Gautier Deplanque", "Oscar Schwartz", "Nicolas Cottez"]
PARTIES = ["Contexte", "Notre solution", "Démonstration", "Résultats", "Transmission"]


def logos(classe="logos"):
    thales = ICI / "images" / "logo_thales.png"
    t = ('<img src="images/logo_thales.png" alt="Thales" class="thales">' if thales.exists()
         else '<span class="manque">logo Thales</span>')
    return f'<div class="{classe}"><img src="images/logo_ece.svg" alt="ECE Paris" class="ece"><i></i>{t}</div>'


# ---------------------------------------------------------------- schéma de l'architecture
NOEUDS = [(["Lire", "l'entrée"], "texte ou modèle", ""),
          (["Proposer", "l'analyse"], "agent IA", "ia"),
          (["Proposer les", "exigences"], "agent IA", "ia"),
          (["Contrôler"], "24 règles", ""),
          (["Valider"], "l'ingénieur", "humain"),
          (["Écrire", "le modèle"], "sur une copie", ""),
          (["Rédiger", "le Word"], "agent IA", "ia")]


def schema_architecture() -> str:
    w, h, pas, y = 212, 132, 251.3, 170
    cx = lambda i: i * pas + w / 2
    s = ['<svg class="schema" viewBox="-4 0 1728 560" xmlns="http://www.w3.org/2000/svg">',
         '<defs><marker id="fl" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="9" markerHeight="9" orient="auto-start-reverse">'
         '<path d="M0,1 L9,5 L0,9 z" class="pointe"/></marker></defs>']
    x1, x2 = 1 * pas, 6 * pas + w
    s.append(f'<rect class="tiers" x="{x1}" y="20" width="{x2 - x1}" height="64"/>')
    s.append(f'<text class="t-tiers" x="{(x1 + x2) / 2}" y="60" text-anchor="middle"><tspan class="fort">L\'IA</tspan>  Gemini, ou une IA installée chez Thales</text>')
    for i in (1, 2, 6):
        s.append(f'<line class="lien" x1="{cx(i)}" y1="84" x2="{cx(i)}" y2="{y}"/>')
    for i, (lignes, sous, genre) in enumerate(NOEUDS):
        x = i * pas
        s.append(f'<g class="noeud {genre}"><rect x="{x}" y="{y}" width="{w}" height="{h}"/>')
        y0 = y + (54 if len(lignes) == 1 else 42)
        for k, l in enumerate(lignes):
            s.append(f'<text class="t-titre" x="{x + w / 2}" y="{y0 + k * 30}" text-anchor="middle">{l}</text>')
        s.append(f'<text class="t-sous" x="{x + w / 2}" y="{y + h - 20}" text-anchor="middle">{sous}</text></g>')
        if i < 6:
            s.append(f'<line class="fleche" x1="{x + w}" y1="{y + h / 2}" x2="{x + pas - 2}" y2="{y + h / 2}" marker-end="url(#fl)"/>')
    b = y + h
    s.append(f'<path class="boucle" d="M{cx(3)},{b} V{b + 52} H{cx(2)} V{b + 4}" marker-end="url(#fl)"/>')
    s.append(f'<text class="t-boucle" x="{(cx(2) + cx(3)) / 2}" y="{b + 84}" text-anchor="middle">erreur : retour à l\'IA</text>')
    s.append(f'<path class="boucle" d="M{cx(4)},{b} V{b + 130} H{cx(1)} V{b + 4}" marker-end="url(#fl)"/>')
    s.append(f'<text class="t-boucle" x="{(cx(1) + cx(4)) / 2}" y="{b + 162}" text-anchor="middle">refus commenté : nouvelle proposition</text>')
    s.append(f'<line class="lien" x1="{cx(5)}" y1="{b}" x2="{cx(5)}" y2="{b + 70}" marker-end="url(#fl)"/>')
    s.append(f'<rect class="tiers" x="{5 * pas}" y="{b + 72}" width="{w}" height="64"/>')
    s.append(f'<text class="t-tiers" x="{cx(5)}" y="{b + 112}" text-anchor="middle"><tspan class="fort">Capella</tspan> contrôle</text>')
    s.append('</svg>')
    return "\n".join(s)


def schema_question() -> str:
    """Opérateur et drone : des fonctions encore inconnues, reliées par des échanges."""
    s = ['<svg class="question" viewBox="0 0 900 470" xmlns="http://www.w3.org/2000/svg">',
         '<defs><marker id="fq" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto"><path d="M0,1 L9,5 L0,9 z" fill="#1B6FB3"/></marker></defs>',
         '<rect class="acteur" x="0" y="80" width="230" height="300"/><text class="nom" x="115" y="120" text-anchor="middle">Opérateur</text>',
         '<rect class="systeme" x="330" y="10" width="570" height="450"/><text class="nom" x="615" y="50" text-anchor="middle">Drone d\'inspection</text>']
    for (x, y) in [(30, 150), (30, 270)]:
        s.append(f'<rect class="inconnue" x="{x}" y="{y}" width="170" height="74"/><text class="qm" x="{x + 85}" y="{y + 50}" text-anchor="middle">?</text>')
    for (x, y) in [(370, 100), (650, 100), (370, 290), (650, 290)]:
        s.append(f'<rect class="inconnue" x="{x}" y="{y}" width="210" height="80"/><text class="qm" x="{x + 105}" y="{y + 53}" text-anchor="middle">?</text>')
    s += ['<path class="echange" d="M200,187 H285 V140 H366" marker-end="url(#fq)"/>',
          '<path class="echange" d="M580,140 H646" marker-end="url(#fq)"/>',
          '<path class="echange" d="M580,330 H646" marker-end="url(#fq)"/>',
          '<path class="echange" d="M370,330 H285 V307 H204" marker-end="url(#fq)"/>', '</svg>']
    return "\n".join(s)


def schema_trois_mots() -> str:
    return """
<div class="mots">
  <div class="mot"><h3>Exigence</h3><div class="ex-exigence">« Le drone doit détecter un obstacle à plus de 20 m. »</div>
    <p>ce que le système doit faire, en une phrase</p></div>
  <div class="fl">→</div>
  <div class="mot"><h3>Fonction</h3><div class="ex-fonction">Détecter les obstacles</div>
    <p>une action du système</p></div>
  <div class="fl">→</div>
  <div class="mot"><h3>Modèle</h3>
    <div class="ex-modele"><div class="ex-fonction petit">Détecter les obstacles</div><div class="ex-echange">obstacle détecté</div><div class="ex-fonction petit">Éviter les obstacles</div></div>
    <p>les fonctions et ce qu'elles s'échangent</p></div>
</div>"""


def schema_services() -> str:
    """Les 8 services fonctionnels promis, placés sur le flux ; vert = livré, ambre = livré avec réserves."""
    flux = [("SF1", "Lire les entrées", "ok", ""), ("SF2", "Proposer", "ok", "agents IA"), ("SF3", "Contrôler", "ok", "24 règles"),
            ("SF4", "Faire valider", "ok", "l'ingénieur"), ("SF5", "Exporter", "reserve", "Capella et Word ; diagrammes natifs encore en essai")]
    cases = "".join(f'<div class="sf {e}"><b>{c}</b><span>{n}</span><em>{d}</em></div>' + ('<div class="sf-fl">→</div>' if i < 4 else "")
                    for i, (c, n, e, d) in enumerate(flux))
    return f"""
<div class="services">
  <div class="sf-ligne">{cases}</div>
  <div class="sf-sous"><div class="sf ok large"><b>SF6</b><span>Orchestrer et journaliser</span><em>enchaîne les étapes, garde un journal, reprend après une coupure</em></div>
    <div class="sf reserve"><b>SF7</b><span>Choisir l'IA, suivre le coût</span><em>suivi des quotas non vérifié chez tous les fournisseurs</em></div></div>
  <div class="sf ok socle"><b>SF8</b><span>Installer et utiliser hors de l'école</span><em>installé et utilisé seul par notre tuteur Thales, le 13/12</em></div>
</div>"""


def sommaire(actif=None, num=None):
    lignes = "".join(f'<li class="{"actif" if i == actif else ""}"><span class="num">0{i + 1}</span><span class="nom">{p}</span></li>'
                     for i, p in enumerate(PARTIES))
    titre = '<h2 class="discret">Sommaire</h2>' if actif is None else ""
    return f'<section class="s sommaire">{titre}<ol>{lignes}</ol>{pied(num)}</section>'


def pied(num):
    return f'<div class="pagination">{num}</div>' if num else ""


def diapo(num, partie, titre, corps, classe=""):
    tete = f'<div class="repere"><span>0{PARTIES.index(partie) + 1}</span>{partie}</div>'
    return f'<section class="s contenu {classe}">{tete}<h2>{titre}</h2><div class="corps">{corps}</div>{pied(num)}</section>'


def tableau(entetes, lignes, classe=""):
    th = "".join(f"<th>{e}</th>" for e in entetes)
    tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in l) + "</tr>" for l in lignes)
    return f'<table class="{classe}"><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table>'


def construire() -> str:
    d = []
    n = 0

    def suivant():
        nonlocal n
        n += 1
        return n

    # 1 Titre
    equipe = "".join(f"<li>{p}</li>" for p in EQUIPE)
    suivant()
    d.append(f"""<section class="s titre">{logos()}
  <h1>Agentic <span>MBSE</span></h1>
  <p class="sous">Un assistant IA qui prépare l'analyse d'un système.<br>L'ingénieur garde le dernier mot.</p>
  <ul class="equipe">{equipe}</ul></section>""")
    # 2 Sommaire
    d.append(sommaire(num=suivant()))

    # ---------------- 01 Contexte
    d.append(sommaire(0, suivant()))
    d.append(diapo(suivant(), "Contexte", "Avant de construire un système, on le décrit", f"""
<div class="deux question-l">
  <div><p class="grande">Que doit faire le système, et avec qui échange-t-il&nbsp;?</p>
  <p class="texte">Chez Thales, cette étape s'appelle <b>l'analyse système</b>. Elle vient avant tout plan, toute pièce, toute ligne de code.</p>
  <ul class="legende-q"><li class="l-acteur">ceux qui entourent le système</li><li class="l-fonction">ce que fait le système</li><li class="l-echange">ce qu'ils s'échangent</li></ul></div>
  <div>{schema_question()}</div>
</div>"""))
    d.append(diapo(suivant(), "Contexte", "Capella, l'atelier des ingénieurs système", """
<div class="capella">
  <ul class="points">
    <li><b>Un logiciel libre, créé par Thales</b><span>et utilisé par ses ingénieurs système</span></li>
    <li><b>On y dessine le système au lieu de l'écrire</b><span>ses fonctions, ses acteurs, leurs échanges</span></li>
    <li><b>Pour les systèmes complexes</b><span>avions, satellites, trains, défense</span></li>
  </ul>
  <figure class="capture arbo"><img src="images/capella_projet.png" alt=""><figcaption>Un projet ouvert dans Capella</figcaption></figure>
  <figure class="capture diag"><img src="images/drone_architecture.svg" alt=""><figcaption>Un diagramme : les fonctions du drone (en vert), celles de l'opérateur (en bleu) et leurs échanges</figcaption></figure>
</div>"""))
    d.append(diapo(suivant(), "Contexte", "La méthode ARCADIA, en quatre étapes", """
<p class="chapeau">La méthode que Capella outille. Thales nous a confié l'étape 2, et elle seule.</p>
<ol class="etapes">
  <li><span class="num">1</span><b>Besoin des utilisateurs</b><em>que doivent-ils accomplir&nbsp;?</em><span class="qui">équipe précédente</span></li>
  <li class="actif"><span class="num">2</span><b>Analyse système</b><em>que doit faire le système&nbsp;?</em><span class="qui">notre projet</span></li>
  <li><span class="num">3</span><b>Architecture logique</b><em>en quelles grandes briques&nbsp;?</em><span class="qui">suite possible</span></li>
  <li><span class="num">4</span><b>Architecture physique</b><em>avec quels composants&nbsp;?</em><span class="qui">suite possible</span></li>
</ol>"""))
    d.append(diapo(suivant(), "Contexte", "Trois mots pour suivre la présentation", schema_trois_mots() +
                   '<p class="bas">Le <b>lien exigence → fonction</b> dit quelle fonction répond à quelle exigence.</p>'))
    d.append(diapo(suivant(), "Contexte", "Aujourd'hui, trois documents écrits à la main", """
<div class="docs">
  <div class="doc"><div class="feuille"><i></i><i></i><i></i><i></i></div><b>Les exigences</b><span>ce que le système doit faire</span></div>
  <div class="fl">→</div>
  <div class="doc"><div class="feuille carte"><i></i><i></i><i></i></div><b>Le modèle Capella</b><span>la carte des fonctions</span></div>
  <div class="fl">→</div>
  <div class="doc"><div class="feuille"><i></i><i></i><i></i><i></i><i></i></div><b>La spécification</b><span>le document Word à partager</span></div>
</div>
<div class="constats">
  <div><b>Long</b><span>chaque document est réécrit à la main, l'un après l'autre</span></div>
  <div><b>Incohérent</b><span>une exigence change, la spécification ne suit pas</span></div>
</div>"""))
    d.append(diapo(suivant(), "Contexte", "Le cahier des charges", tableau(
        ["Demandé par Thales au départ", "Rendu mesurable par l'équipe"],
        [["Produire l'analyse système d'ARCADIA, et elle seule", "aucun élément des étapes 3 et 4 écrit"],
         ["Un modèle que Capella ouvre sans erreur", "Capella valide le modèle avec ses propres règles"],
         ["Chaque exigence reliée à la fonction qui y répond", "liens justes : note d'au moins 0,90 sur 1"],
         ["Rien d'écrit dans le modèle sans l'accord de l'ingénieur", "aucun chemin vers l'écriture sans accord"],
         ["Installable hors de l'école par une autre personne", "installé seul par un tiers, sur son poste"],
         ["Un budget de 200 €", "dépense en IA suivie à chaque analyse"],
         ["Tenir dans le temps d'une démonstration", "une analyse en moins de 3 minutes"]], "cdc")))

    # ---------------- 02 Notre solution
    d.append(sommaire(1, suivant()))
    d.append(diapo(suivant(), "Notre solution", "L'IA prépare, l'ingénieur décide", """
<ol class="temps">
  <li><span class="num">1</span><b>L'IA propose</b><em>un premier jet des fonctions, des exigences et des liens</em></li>
  <li><span class="num">2</span><b>Le code vérifie</b><em>24 règles automatiques ; l'IA corrige ses erreurs</em></li>
  <li class="actif"><span class="num">3</span><b>L'ingénieur décide</b><em>il accepte, ou refuse avec un commentaire</em></li>
  <li><span class="num">4</span><b>Capella valide</b><em>le modèle est écrit, puis contrôlé par Capella</em></li>
</ol>
<p class="bandeau">L'IA n'écrit jamais elle-même dans Capella.</p>"""))
    d.append(diapo(suivant(), "Notre solution", "Comment c'est construit", schema_architecture() + """
<p class="note-archi"><b>Chef d'orchestre :</b> notre code enchaîne les étapes, garde un journal et reprend après une coupure.</p>
<ul class="legende"><li class="l-code">notre code</li><li class="l-ia">agent IA</li><li class="l-humain">l'ingénieur</li><li class="l-tiers">fourni par d'autres</li></ul>""", "archi"))
    d.append(diapo(suivant(), "Notre solution", "Trois agents IA, un chef d'orchestre", """
<p class="chapeau">Un système agentique : plusieurs IA, chacune avec un seul rôle, enchaînées par un programme.</p>
<div class="agents">
  <div class="agent"><span class="num">1</span><b>Agent analyse système</b><p>propose les fonctions du système et des acteurs, leurs échanges et les chaînes qui décrivent chaque capacité</p></div>
  <div class="agent"><span class="num">2</span><b>Agent exigences</b><p>reprend les exigences fournies, complète ce qui manque et relie chaque exigence à sa fonction</p></div>
  <div class="agent"><span class="num">3</span><b>Agent documentaire</b><p>rédige la spécification Word à partir du modèle approuvé par l'ingénieur</p></div>
</div>
<p class="bandeau clair">Le chef d'orchestre n'est pas une IA : un programme fixe, pour qu'aucun agent ne puisse contourner la validation de l'ingénieur.</p>"""))
    d.append(diapo(suivant(), "Notre solution", "Quelle IA, et pourquoi Gemini", """
<div class="ia">
  <ol class="frise">
    <li><b>Mistral</b><em>notre premier choix : une IA française, conseillée par Thales</em><span>septembre à novembre</span></li>
    <li><b>Fin de l'accès gratuit</b><em>Mistral devient payant, le budget école ne le couvre pas</em><span>fin novembre</span></li>
    <li class="actif"><b>Gemini Flash-Lite (Google)</b><em>gratuit, répond en une seconde environ</em><span>depuis le 29/11</span></li>
  </ol>
  <div class="ia-bas">
    <div><h3>Comment nous avons choisi</h3><p>Plusieurs IA passées sur les mêmes cas publics : Mistral, Gemini, Groq et une IA installée sur le poste. Chaque proposition est comparée au corrigé. Gemini fait au moins aussi bien que Mistral, pour beaucoup moins de texte consommé.</p></div>
    <div><h3>Pour les données de Thales</h3><p>Une IA installée chez Thales se branche sans changer le code : sept plateformes d'IA sont déjà possibles. Rien d'autre ne dépend du choix de l'IA.</p></div>
  </div>
</div>"""))
    d.append(diapo(suivant(), "Notre solution", "Ce que l'ingénieur obtient", """
<figure class="obtenu"><img src="images/drone_architecture.svg" alt=""></figure>
<p class="legende-img">Vue produite par l'outil pour le drone d'inspection : fonctions du drone en vert, de l'opérateur en bleu, et leurs échanges.</p>
<ul class="livrables">
  <li><b>Le modèle Capella</b><span>à ouvrir et modifier dans Capella</span></li>
  <li><b>La spécification Word</b><span>prête à relire et à partager</span></li>
  <li><b>Les exigences reliées</b><span>chacune pointe vers sa fonction</span></li>
</ul>"""))

    # ---------------- 03 Démonstration
    d.append(sommaire(2, suivant()))
    d.append(diapo(suivant(), "Démonstration", "Trois points de départ", """
<ol class="demo">
  <li><span class="code">S1</span><b>Une idée</b><p>Démarrer un projet à partir d'une simple phrase.</p><em>« Un système de divertissement à bord d'un avion »</em></li>
  <li><span class="code">S2</span><b>Des exigences</b><p>Transformer les exigences d'un client en modèle.</p><em>les 5 exigences du drone ; un refus commenté, puis l'accord</em></li>
  <li><span class="code">S3</span><b>Un modèle commencé</b><p>Terminer le travail d'un ingénieur, sans rien effacer.</p><em>un projet Capella complété, puis rouvert dans Capella</em></li>
</ol>"""))

    # ---------------- 04 Résultats
    d.append(sommaire(3, suivant()))
    atteint = '<span class="etat">Atteint</span>'
    d.append(diapo(suivant(), "Résultats", "Les objectifs fixés au départ", tableau(
        ["Objectif", "Comment nous l'avons vérifié", ""],
        [["Le modèle produit s'ouvre dans Capella sans erreur", "Capella relit le modèle avec ses propres règles ; une anomalie est renvoyée à l'IA pour correction", atteint],
         ["Chaque exigence est reliée à la fonction qui y répond", "notre contrôle renvoie à l'IA toute exigence sans fonction", atteint],
         ["Rien n'est écrit sans l'accord de l'ingénieur", "aucun chemin vers l'écriture sans accord : vérifié par nos tests et visible en démonstration", atteint],
         ["Installé hors de l'école par une autre personne", "notre tuteur Thales l'a installé et utilisé seul, sur son poste, le 13/12", atteint]], "objectifs")))
    d.append(diapo(suivant(), "Résultats", "Les huit services que nous avions promis", schema_services() +
                   '<ul class="legende etats"><li class="l-ok">livré</li><li class="l-reserve">livré avec réserves</li></ul>'))
    d.append(diapo(suivant(), "Résultats", "Comment nous avons mesuré", """
<ol class="mesure">
  <li><span class="num">1</span><b>Des cas publics</b><p>dont on connaît la bonne réponse : un drone de recherche (AIDA), un système d'avion, notre drone</p></li>
  <li><span class="num">2</span><b>On compare</b><p>la proposition de l'IA au corrigé, comme une copie d'examen</p></li>
  <li><span class="num">3</span><b>Une note de 0 à 1</b><p>1 = identique au corrigé ; elle baisse avec les oublis et les erreurs</p></li>
</ol>
<p class="bandeau clair">Jusqu'à 5 essais par mesure : l'IA ne répond jamais deux fois pareil, nous donnons la moyenne.</p>"""))
    d.append(diapo(suivant(), "Résultats", "Nos résultats", tableau(
        ["Ce que nous avons mesuré", "Résultat", "Objectif", "Sur quoi"],
        [["Justesse des liens exigence → fonction", "<b>0,92</b>", "0,90 au moins", "21 liens du drone AIDA, moyenne de 5 essais"],
         ["Analyses arrivées jusqu'à la relecture", "<b>17 sur 17</b>", "toutes", "6 cas publics, aucune bloquée en route"],
         ["Temps d'une analyse", "<b>52 s</b>", "moins de 3 min", "les 5 exigences du drone, hors relecture"],
         ["Coût de l'IA pendant nos essais", "<b>0 €</b>", "200 € au plus", "offre gratuite de Gemini"],
         ["Exigences du projet prouvées", "<b>19 sur 24</b>", "", "par un test ou une mesure datée : cahier de recette remis au jury"]], "resultats")))
    d.append(diapo(suivant(), "Résultats", "Les limites que nous assumons", """
<p class="bandeau"><b>L'ingénieur relit toujours la proposition.</b> L'IA peut se tromper sur le sens métier : c'est voulu, l'outil prépare, il ne décide pas.</p>
<div class="limites">
  <div><b>Données confidentielles de Thales</b><span>à traiter avec une IA installée chez Thales</span></div>
  <div><b>Une seule étape de la méthode</b><span>l'analyse système, périmètre fixé par Thales</span></div>
  <div><b>Installateur non signé</b><span>Windows affiche un avertissement ; la version web via Docker l'évite</span></div>
  <div><b>Séries d'essais à compléter</b><span>5 essais Capella avec Gemini</span></div>
</div>"""))

    # ---------------- 05 Transmission
    d.append(sommaire(4, suivant()))
    d.append(diapo(suivant(), "Transmission", "Ce que nous livrons", """
<div class="trois-col">
  <div><h3>Le logiciel</h3><ul><li>Atelier MBSE 2.4, installeur Windows</li><li>version serveur pour Thales (Docker)</li><li>code source et 693 tests automatiques</li></ul></div>
  <div><h3>Les documents</h3><ul><li>architecture et choix techniques</li><li>cahier de recette et indicateurs</li><li>journal des risques</li><li>kit de transmission</li></ul></div>
  <div><h3>La prise en main</h3><ul><li>guide d'utilisation de 10 pages</li><li>README pas à pas</li></ul></div>
</div>
<p class="bas">Déposés le 11/12 : les 15 documents du projet. Remis au tuteur : la version 2.4 et son guide.</p>"""))
    d.append(diapo(suivant(), "Transmission", "Pour reprendre le projet", """
<div class="deux reprise">
  <div><h3>Tout est prêt pour un repreneur</h3><ul class="simple"><li>kit de transmission et README</li><li>guide de prise en main</li><li>code commenté en français</li><li>journal de toutes nos décisions</li></ul></div>
  <div><h3>Ses trois priorités</h3><ol class="priorites"><li>Refaire 5 essais Capella avec l'IA actuelle</li><li>Fixer avec Thales la note minimale pour les fonctions</li><li>Brancher une IA installée chez Thales</li></ol></div>
</div>"""))
    d.append(diapo(suivant(), "Transmission", "Ce que nous retenons", """
<p class="conclusion">À partir d'une idée, d'exigences ou d'un modèle commencé, l'outil prépare l'analyse système, les exigences reliées et la spécification. <b>L'ingénieur relit, corrige et décide.</b></p>
<ol class="lecons">
  <li><b>L'IA se remplace,</b><span>les contrôles restent.</span></li>
  <li><b>Capella juge :</b><span>nos contrôles ne suffisent pas seuls.</span></li>
  <li><b>L'utilisateur réel</b><span>voit ce que l'équipe ne voit pas.</span></li>
</ol>"""))
    # Fin
    suivant()
    d.append(f"""<section class="s fin">{logos()}<h1>Merci</h1><p class="sous">Vos questions&nbsp;?</p>
  <ul class="equipe">{equipe}</ul></section>""")
    return "\n".join(d)


CSS = """
:root{--marine:#242A75;--action:#1B6FB3;--ciel:#7FC4EE;--pale:#EEF1F8;--pale2:#E3E7F4;--texte:#1C2140;--doux:#5A6088;--filet:#D6DBE8;--vert:#1E7F4F;--vert-pale:#E4F3EA;--ambre:#B7791F;--ambre-pale:#FBF0DC}
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:#888}
body{font-family:'Instrument Sans',sans-serif;color:var(--texte);font-variant-numeric:lining-nums}
ul,ol{list-style:none}
b{font-weight:600}
.s{width:1920px;height:1080px;position:relative;overflow:hidden;background:#FFFFFF;padding:92px 120px;break-after:page}
.contenu{display:flex;flex-direction:column;padding-bottom:110px}
.corps{flex:1;display:flex;flex-direction:column;justify-content:center}
.corps > :first-child{margin-top:0 !important}
.corps > .chapeau:first-child{margin-bottom:10px}
.s::after{content:"";position:absolute;left:0;right:0;bottom:0;height:10px;background:linear-gradient(90deg,var(--marine) 0 78%,var(--action) 78% 92%,var(--ciel) 92%)}
.pagination{position:absolute;right:120px;bottom:46px;font-size:19px;color:var(--doux)}
.repere{font-size:22px;font-weight:600;color:var(--action);display:flex;gap:14px;align-items:baseline}
.repere span{color:#A3A8C6;font-weight:500}
h2{font-weight:600;font-size:66px;letter-spacing:-.025em;line-height:1.05;margin-top:14px;color:var(--marine)}
h3{font-size:30px;font-weight:600;color:var(--marine);letter-spacing:-.01em}
.chapeau{font-size:30px;color:var(--doux);margin-top:18px;max-width:1500px}
.bas{margin-top:80px;font-size:27px;color:var(--doux);border-top:1px solid var(--filet);padding-top:26px}
.bas b{color:var(--texte)}
.bandeau{margin-top:64px;background:var(--marine);color:#FFFFFF;font-size:32px;padding:34px 48px;letter-spacing:-.01em}
.bandeau.clair{background:var(--pale);color:var(--texte);font-size:28px;box-shadow:inset 8px 0 0 var(--action)}
.fl{font-size:48px;color:#9AA3DD;align-self:center}

/* logos */
.logos{display:flex;align-items:center;gap:40px}
.logos img.ece{height:62px}
.logos img.thales{height:40px}
.logos i{width:1px;height:58px;background:var(--filet)}
.logos .manque{display:inline-flex;align-items:center;justify-content:center;width:240px;height:62px;border:2px dashed #C0362C;color:#C0362C;font-size:20px}

/* titre et fin */
.titre,.fin{display:flex;flex-direction:column;justify-content:center}
.titre .logos,.fin .logos{position:absolute;top:92px;left:120px}
.titre h1,.fin h1{font-weight:600;font-size:200px;letter-spacing:-.045em;line-height:.95;color:var(--marine)}
.titre h1 span{color:var(--action);font-weight:500}
.titre .sous,.fin .sous{font-size:40px;line-height:1.4;color:var(--doux);margin-top:44px}
.titre .equipe,.fin .equipe{display:grid;grid-template-columns:repeat(6,auto);justify-content:space-between;position:absolute;left:120px;right:120px;bottom:86px;font-size:23px;color:var(--doux);border-top:1px solid var(--filet);padding-top:26px}

/* sommaire et intercalaires */
.sommaire{display:grid;grid-template-columns:400px 1fr;align-items:center}
.sommaire h2.discret{align-self:start;font-size:44px;margin-top:6px}
.sommaire ol{grid-column:2}
.sommaire li{display:flex;align-items:center;gap:48px;height:128px;padding:0 48px;color:var(--texte);border-bottom:1px solid var(--filet)}
.sommaire li:first-child{border-top:1px solid var(--filet)}
.sommaire .num{font-size:26px;width:40px;color:var(--action);font-weight:500}
.sommaire .nom{font-weight:500;font-size:68px;letter-spacing:-.03em}
.sommaire:has(li.actif) li{color:#A3A8C6}
.sommaire:has(li.actif) li .num{color:#C3C7DC}
.sommaire li.actif{background:var(--marine);color:#FFFFFF !important;border-color:var(--marine)}
.sommaire li.actif .num{color:var(--ciel) !important}

/* schéma question */
.deux{display:grid;grid-template-columns:1fr 1fr;gap:100px;margin-top:70px;align-items:start}
.question-l{grid-template-columns:640px 1fr;align-items:center;margin-top:50px}
.grande{font-size:50px;font-weight:600;line-height:1.15;color:var(--marine);letter-spacing:-.02em}
.texte{font-size:28px;line-height:1.45;color:var(--doux);margin-top:36px}
.texte b{color:var(--texte)}
.question{width:100%}
.question .acteur{fill:#EEF1F8;stroke:var(--marine);stroke-width:2}
.question .systeme{fill:#F4F9FD;stroke:var(--marine);stroke-width:2.5}
.question .nom{font-family:'Instrument Sans';font-size:24px;font-weight:600;fill:var(--marine)}
.question .inconnue{fill:#FFFFFF;stroke:#7FA9C9;stroke-width:2;stroke-dasharray:8 6}
.question .qm{font-family:'Instrument Sans';font-size:38px;font-weight:600;fill:#9AA3DD}
.question .echange{fill:none;stroke:var(--action);stroke-width:2.5;stroke-dasharray:8 6}
.legende-q{margin-top:44px;display:flex;flex-direction:column;gap:14px;font-size:22px;color:var(--doux)}
.legende-q li::before{content:"";display:inline-block;width:28px;height:16px;margin-right:16px;vertical-align:-2px}
.legende-q .l-acteur::before{background:#EEF1F8;border:2px solid var(--marine)}
.legende-q .l-fonction::before{border:2px dashed #7FA9C9}
.legende-q .l-echange::before{height:0;border-top:3px dashed var(--action);vertical-align:5px}

/* capella */
.capella{display:grid;grid-template-columns:560px 1fr 480px;grid-template-rows:auto auto;gap:40px 56px;margin-top:40px}
.capella .points{grid-row:1;display:flex;flex-direction:column;gap:34px}
.points li{display:flex;flex-direction:column;gap:6px;border-left:4px solid var(--action);padding-left:24px}
.points b{font-size:30px;color:var(--marine)}
.points span{font-size:24px;color:var(--doux)}
.capture{margin:0}
.capture img{display:block;width:100%;border:1px solid var(--filet)}
.capture figcaption{font-size:19px;color:var(--doux);margin-top:12px}
.capture.arbo{grid-column:3;grid-row:1 / 3}
.capture.diag{grid-column:1 / 3;grid-row:2;align-self:end}

/* ARCADIA */
.etapes{display:grid;grid-template-columns:repeat(4,1fr);margin-top:90px;border-top:1px solid var(--filet)}
.etapes li{display:flex;flex-direction:column;gap:16px;padding:44px 40px;height:440px;position:relative;border-right:1px solid var(--filet)}
.etapes li:last-child{border-right:0}
.etapes .num{font-weight:600;font-size:110px;line-height:1;color:#D3D7EA;letter-spacing:-.04em}
.etapes b{font-size:36px;line-height:1.1}
.etapes em{font-style:normal;font-size:24px;color:var(--doux)}
.etapes .qui{position:absolute;bottom:40px;font-size:22px;color:var(--doux)}
.etapes li.actif{background:var(--pale);box-shadow:inset 0 8px 0 var(--marine)}
.etapes li.actif .num{color:var(--action)}
.etapes li.actif b{color:var(--marine)}
.etapes li.actif .qui{color:var(--marine);font-weight:600}

/* trois mots */
.mots{display:grid;grid-template-columns:1fr 70px 1fr 70px 1fr;margin-top:90px;align-items:start}
.mot h3{font-size:44px;margin-bottom:34px}
.mot p{font-size:27px;color:var(--doux);margin-top:30px}
.ex-exigence{border:2px solid var(--marine);padding:30px 34px;font-size:30px;line-height:1.35;height:240px;display:flex;align-items:center}
.ex-fonction{background:#E6E9F7;border:2px solid var(--marine);padding:0 24px;font-size:32px;font-weight:600;color:var(--marine);height:240px;display:flex;align-items:center;justify-content:center;text-align:center}
.ex-fonction.petit{height:76px;font-size:25px}
.ex-modele{height:240px;display:flex;flex-direction:column;justify-content:space-between;align-items:stretch}
.ex-echange{align-self:center;font-size:20px;color:var(--action);border-left:3px solid var(--action);padding:6px 0 6px 14px;margin-left:120px}
.mots .fl{margin-top:170px;text-align:center}

/* documents à la main */
.docs{display:grid;grid-template-columns:1fr 90px 1fr 90px 1fr;margin-top:80px}
.doc{display:flex;flex-direction:column;align-items:center;text-align:center;gap:10px}
.doc b{font-size:32px;color:var(--marine);margin-top:26px}
.doc span{font-size:24px;color:var(--doux)}
.feuille{width:170px;height:220px;border:2px solid var(--marine);padding:34px 26px;display:flex;flex-direction:column;gap:20px;background:#FFFFFF;box-shadow:10px 10px 0 var(--pale2)}
.feuille i{display:block;height:4px;background:var(--filet)}
.feuille i:nth-child(odd){width:80%}
.feuille.carte{display:grid;grid-template-columns:1fr 1fr;gap:26px 18px;align-content:center}
.feuille.carte i{height:44px;width:auto;background:#E6E9F7;border:1.5px solid var(--marine)}
.feuille.carte i:last-child{grid-column:1 / 3}
.docs .fl{text-align:center;align-self:start;margin-top:84px}
.constats{display:grid;grid-template-columns:1fr 1fr;gap:56px;margin-top:84px}
.constats div{border-top:4px solid var(--marine);padding-top:22px;display:flex;flex-direction:column;gap:8px}
.constats b{font-size:34px;color:var(--marine)}
.constats span{font-size:25px;color:var(--doux)}

/* tableaux */
table{width:100%;border-collapse:collapse;margin-top:56px;font-size:26px}
th{text-align:left;font-weight:600;font-size:22px;color:var(--doux);padding:0 24px 16px 0;border-bottom:2px solid var(--marine)}
td{padding:21px 24px 21px 0;border-bottom:1px solid var(--filet);vertical-align:middle;line-height:1.3}
.cdc td:first-child{width:52%;font-weight:500}
.cdc td:last-child{color:var(--marine)}
.cdc td:last-child::before{content:"→";color:var(--action);margin-right:18px}
.objectifs td{padding:30px 24px 30px 0}
.objectifs td:first-child{width:40%;font-weight:600;color:var(--marine);font-size:28px}
.objectifs td:nth-child(2){color:var(--doux);font-size:24px}
.objectifs td:last-child{width:150px;text-align:right;padding-right:0}
.etat{display:inline-block;background:var(--vert-pale);color:var(--vert);font-weight:600;font-size:21px;padding:8px 18px}
.resultats td{padding:26px 24px 26px 0}
.resultats td:first-child{font-weight:500;width:34%}
.resultats td:nth-child(2){font-size:44px;color:var(--marine);letter-spacing:-.02em;width:17%}
.resultats td:nth-child(3){color:var(--action);font-weight:500;width:16%}
.resultats td:last-child{color:var(--doux);font-size:22px}

/* quatre temps */
.temps{display:grid;grid-template-columns:repeat(4,1fr);margin-top:90px;border-top:1px solid var(--filet)}
.temps li{display:flex;flex-direction:column;gap:18px;padding:40px 36px 0;border-right:1px solid var(--filet);height:330px}
.temps li:first-child{padding-left:0}.temps li:last-child{border-right:0}
.temps .num{font-size:90px;font-weight:600;line-height:1;color:#D3D7EA;letter-spacing:-.04em}
.temps b{font-size:38px;color:var(--marine)}
.temps em{font-style:normal;font-size:25px;line-height:1.35;color:var(--doux)}
.temps li.actif{background:var(--pale);box-shadow:inset 0 8px 0 var(--marine)}
.temps li.actif .num{color:var(--action)}

/* architecture */
.archi .schema{margin-top:40px;width:100%;display:block}
.schema .noeud rect{fill:#FFFFFF;stroke:var(--marine);stroke-width:1.6;rx:4px}
.schema .noeud.ia rect{fill:#E6E9F7;stroke:#9AA3DD}
.schema .noeud.humain rect{fill:var(--marine)}
.schema .noeud.humain text{fill:#FFFFFF}
.schema .t-titre{font-family:'Instrument Sans',sans-serif;font-weight:600;font-size:28px;fill:var(--marine)}
.schema .t-sous{font-family:'Instrument Sans',sans-serif;font-size:17px;fill:var(--doux)}
.schema .noeud.humain .t-sous{fill:var(--ciel)}
.schema .tiers{fill:none;stroke:#9AA3DD;stroke-dasharray:6 6;stroke-width:1.4;rx:4px}
.schema .t-tiers{font-family:'Instrument Sans',sans-serif;font-size:22px;fill:var(--doux)}
.schema .fort{font-weight:600;fill:var(--marine)}
.schema .fleche{stroke:var(--marine);stroke-width:1.6}.schema .lien{stroke:#9AA3DD;stroke-width:1.4}
.schema .pointe{fill:var(--marine)}
.schema .boucle{stroke:var(--action);stroke-width:2;fill:none}
.schema .t-boucle{font-family:'Instrument Sans',sans-serif;font-size:22px;font-weight:500;fill:var(--action)}
.note-archi{font-size:25px;color:var(--doux);margin-top:6px}
.note-archi b{color:var(--marine)}
.legende{display:flex;gap:40px;position:absolute;left:120px;bottom:46px;font-size:19px;color:var(--doux)}
.legende li::before{content:"";display:inline-block;width:24px;height:15px;margin-right:12px;vertical-align:-2px;border:1.6px solid var(--marine);border-radius:3px}
.legende .l-ia::before{background:#E6E9F7;border-color:#9AA3DD}.legende .l-humain::before{background:var(--marine)}
.legende .l-tiers::before{border:1.4px dashed #9AA3DD}
.legende.etats .l-ok::before{background:var(--vert);border-color:var(--vert)}
.legende.etats .l-reserve::before{background:var(--ambre);border-color:var(--ambre)}

/* agents */
.agents{display:grid;grid-template-columns:repeat(3,1fr);gap:56px;margin-top:64px}
.agent{border-top:6px solid #9AA3DD;padding-top:28px;display:flex;flex-direction:column;gap:16px}
.agent .num{font-size:22px;font-weight:600;color:var(--action)}
.agent b{font-size:36px;color:var(--marine);letter-spacing:-.01em}
.agent p{font-size:27px;line-height:1.4;color:var(--doux)}

/* IA */
.frise{display:grid;grid-template-columns:repeat(3,1fr);margin-top:64px;position:relative}
.frise::before{content:"";position:absolute;left:0;right:0;top:11px;border-top:2px solid var(--filet)}
.frise li{position:relative;padding:50px 48px 0 0;display:flex;flex-direction:column;gap:12px}
.frise li::before{content:"";position:absolute;top:0;left:0;width:24px;height:24px;border-radius:50%;background:#FFFFFF;border:2px solid #9AA3DD}
.frise b{font-size:34px;color:var(--texte)}
.frise em{font-style:normal;font-size:24px;color:var(--doux);line-height:1.35}
.frise span{font-size:21px;color:var(--action);font-weight:500}
.frise li.actif::before{background:var(--marine);border-color:var(--marine)}
.frise li.actif b{color:var(--marine)}
.ia-bas{display:grid;grid-template-columns:1fr 1fr;gap:72px;margin-top:70px;border-top:1px solid var(--filet);padding-top:40px}
.ia-bas p{font-size:26px;line-height:1.45;color:var(--doux);margin-top:14px}

/* ce que l'ingénieur obtient */
.obtenu{margin:40px 0 0}
.obtenu img{width:100%;display:block}
.legende-img{font-size:20px;color:var(--doux);margin-top:6px}
.livrables{display:grid;grid-template-columns:repeat(3,1fr);gap:56px;margin-top:56px}
.livrables li{border-top:4px solid var(--marine);padding-top:20px;display:flex;flex-direction:column;gap:6px}
.livrables b{font-size:30px;color:var(--marine)}
.livrables span{font-size:23px;color:var(--doux)}

/* démo */
.demo{display:grid;grid-template-columns:repeat(3,1fr);gap:0;margin-top:80px;border-top:1px solid var(--filet)}
.demo li{padding:44px 44px 0 44px;border-right:1px solid var(--filet);height:520px;display:flex;flex-direction:column;gap:18px}
.demo li:first-child{padding-left:0}.demo li:last-child{border-right:0}
.demo .code{font-size:100px;font-weight:600;color:var(--action);letter-spacing:-.04em;line-height:1}
.demo b{font-size:40px;color:var(--marine)}
.demo p{font-size:26px;line-height:1.4}
.demo em{font-style:normal;font-size:23px;color:var(--doux);line-height:1.4;margin-top:auto;padding-bottom:40px;border-top:1px solid var(--filet);padding-top:20px}

/* services */
.services{margin-top:64px;display:flex;flex-direction:column;gap:30px}
.sf-ligne{display:grid;grid-template-columns:1fr 50px 1fr 50px 1fr 50px 1fr 50px 1fr}
.sf-fl{font-size:36px;color:#9AA3DD;align-self:center;text-align:center}
.sf{border:2px solid var(--vert);background:var(--vert-pale);padding:26px 28px;display:flex;flex-direction:column;gap:8px;min-height:200px}
.sf b{font-size:24px;color:var(--vert)}
.sf span{font-size:31px;font-weight:600;color:var(--texte);line-height:1.15}
.sf em{font-style:normal;font-size:21px;color:var(--doux);line-height:1.35}
.sf.reserve{border-color:var(--ambre);background:var(--ambre-pale)}
.sf.reserve b{color:var(--ambre)}
.sf-sous{display:grid;grid-template-columns:1fr 600px;gap:50px}
.sf.large,.sf.socle{min-height:0}
.sf.socle{flex-direction:row;align-items:baseline;gap:22px}

/* mesure */
.mesure{display:grid;grid-template-columns:repeat(3,1fr);gap:56px;margin-top:80px}
.mesure li{border-top:6px solid #9AA3DD;padding-top:28px;display:flex;flex-direction:column;gap:14px}
.mesure .num{font-size:22px;font-weight:600;color:var(--action)}
.mesure b{font-size:38px;color:var(--marine)}
.mesure p{font-size:28px;line-height:1.4;color:var(--doux)}

/* limites */
.limites{display:grid;grid-template-columns:1fr 1fr;gap:0 72px;margin-top:50px}
.limites div{display:flex;flex-direction:column;gap:8px;border-bottom:1px solid var(--filet);padding:30px 0}
.limites b{font-size:34px;color:var(--marine)}
.limites span{font-size:26px;color:var(--doux)}

/* transmission */
.trois-col{display:grid;grid-template-columns:repeat(3,1fr);gap:64px;margin-top:70px}
.trois-col > div{border-top:6px solid var(--marine);padding-top:28px}
.trois-col ul,.simple{margin-top:22px;display:flex;flex-direction:column}
.trois-col li,.simple li{font-size:29px;padding:20px 0;border-bottom:1px solid var(--filet)}
.reprise{margin-top:70px}
.priorites{margin-top:22px;counter-reset:p}
.priorites li{counter-increment:p;display:flex;gap:30px;align-items:baseline;font-size:30px;padding:24px 0;border-bottom:1px solid var(--filet)}
.priorites li::before{content:counter(p);font-size:52px;font-weight:600;color:var(--action);width:40px}

/* conclusion */
.conclusion{font-size:38px;line-height:1.4;color:var(--doux);margin-top:50px;max-width:1550px}
.conclusion b{color:var(--marine)}
.lecons{display:grid;grid-template-columns:repeat(3,1fr);gap:56px;margin-top:80px}
.lecons li{border-top:6px solid var(--marine);padding-top:28px;display:flex;flex-direction:column;gap:8px}
.lecons b{font-size:42px;color:var(--marine);letter-spacing:-.02em}
.lecons span{font-size:30px;color:var(--doux)}
.fin h1{font-size:180px}
"""

html = ("<!doctype html><html lang='fr'><meta charset='utf-8'><title>Agentic MBSE</title>"
        "<link rel='stylesheet' href='polices/thales.css'><style>" + CSS +
        "@page{size:1920px 1080px;margin:0}</style><body>" + construire() + "</body></html>")
(ICI / "presentation.html").write_text(html, encoding="utf-8")
print("presentation.html")
