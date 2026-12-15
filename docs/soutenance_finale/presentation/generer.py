# ruff: noqa
"""Support de la soutenance finale (modèle « Marine ») : python generer.py puis node rendre.js.

Écrit presentation.html (une section 1920 x 1080 par diapositive). V5 d'après les revues des V3 et V4 (15/12) :
moins de texte, organigramme des agents, apparitions (une page par étape), gains estimés pour l'ingénieur."""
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
    """Architecture technique ; classes e2 et e3 : éléments montrés à la 2e et à la 3e apparition."""
    w, h, pas, y = 212, 132, 251.3, 170
    cx = lambda i: i * pas + w / 2
    etape = lambda i: "" if i <= 2 else ("e2" if i <= 4 else "e3")
    s = ['<svg class="schema" viewBox="-4 0 1728 560" xmlns="http://www.w3.org/2000/svg">',
         '<defs><marker id="fl" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="9" markerHeight="9" orient="auto-start-reverse">'
         '<path d="M0,1 L9,5 L0,9 z" class="pointe"/></marker></defs>']
    x1, x2 = 1 * pas, 6 * pas + w
    s.append(f'<rect class="tiers" x="{x1}" y="20" width="{x2 - x1}" height="64"/>')
    s.append(f'<text class="t-tiers" x="{(x1 + x2) / 2}" y="60" text-anchor="middle"><tspan class="fort">L\'IA</tspan>  Gemini, ou une IA installée chez Thales</text>')
    for i in (1, 2, 6):
        s.append(f'<line class="lien {etape(i)}" x1="{cx(i)}" y1="84" x2="{cx(i)}" y2="{y}"/>')
    for i, (lignes, sous, genre) in enumerate(NOEUDS):
        x = i * pas
        s.append(f'<g class="noeud {genre} {etape(i)}"><rect x="{x}" y="{y}" width="{w}" height="{h}"/>')
        y0 = y + (54 if len(lignes) == 1 else 42)
        for k, l in enumerate(lignes):
            s.append(f'<text class="t-titre" x="{x + w / 2}" y="{y0 + k * 30}" text-anchor="middle">{l}</text>')
        s.append(f'<text class="t-sous" x="{x + w / 2}" y="{y + h - 20}" text-anchor="middle">{sous}</text></g>')
        if i < 6:
            s.append(f'<line class="fleche {etape(i + 1)}" x1="{x + w}" y1="{y + h / 2}" x2="{x + pas - 2}" y2="{y + h / 2}" marker-end="url(#fl)"/>')
    b = y + h
    s.append(f'<g class="e2"><path class="boucle" d="M{cx(3)},{b} V{b + 52} H{cx(2)} V{b + 4}" marker-end="url(#fl)"/>')
    s.append(f'<text class="t-boucle" x="{(cx(2) + cx(3)) / 2}" y="{b + 84}" text-anchor="middle">erreur : retour à l\'IA</text>')
    s.append(f'<path class="boucle" d="M{cx(4)},{b} V{b + 130} H{cx(1)} V{b + 4}" marker-end="url(#fl)"/>')
    s.append(f'<text class="t-boucle" x="{(cx(1) + cx(4)) / 2}" y="{b + 162}" text-anchor="middle">refus commenté : nouvelle proposition</text></g>')
    s.append(f'<g class="e3"><line class="lien" x1="{cx(5)}" y1="{b}" x2="{cx(5)}" y2="{b + 70}" marker-end="url(#fl)"/>')
    s.append(f'<rect class="tiers" x="{5 * pas}" y="{b + 72}" width="{w}" height="64"/>')
    s.append(f'<text class="t-tiers" x="{cx(5)}" y="{b + 112}" text-anchor="middle"><tspan class="fort">Capella</tspan> contrôle</text></g>')
    s.append('</svg>')
    return "\n".join(s)


def schema_contexte() -> str:
    """Un acteur, le système, leurs échanges : ce que l'analyse système doit décrire."""
    return """<svg class="contexte" viewBox="0 0 900 470" xmlns="http://www.w3.org/2000/svg">
<defs><marker id="fc" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,1 L9,5 L0,9 z" fill="#1B6FB3"/></marker></defs>
<rect class="acteur" x="0" y="140" width="240" height="190"/>
<text class="nom" x="120" y="232" text-anchor="middle">Opérateur</text><text class="role" x="120" y="270" text-anchor="middle">un acteur</text>
<rect class="systeme" x="520" y="40" width="380" height="390"/>
<text class="nom grand" x="710" y="210" text-anchor="middle">Drone</text><text class="nom grand" x="710" y="252" text-anchor="middle">d'inspection</text>
<text class="role" x="710" y="300" text-anchor="middle">le système</text>
<text class="quoi" x="710" y="395" text-anchor="middle">que doit-il faire ?</text>
<line class="echange" x1="244" y1="200" x2="512" y2="200" marker-end="url(#fc)"/>
<text class="t-echange" x="378" y="186" text-anchor="middle">plan de mission</text>
<line class="echange" x1="516" y1="280" x2="248" y2="280" marker-end="url(#fc)"/>
<text class="t-echange" x="378" y="316" text-anchor="middle">vidéo en direct</text>
<text class="role" x="378" y="248" text-anchor="middle">des échanges</text>
</svg>"""


def schema_trois_mots() -> str:
    """Exigence, fonction, modèle : la flèche arrive sur « Détecter les obstacles » dans le modèle."""
    return """<svg class="trois-mots" viewBox="0 0 1680 560" xmlns="http://www.w3.org/2000/svg">
<defs><marker id="fm" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="4.5" markerHeight="4.5" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#242A75"/></marker>
<marker id="fe" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,1 L9,5 L0,9 z" fill="#1B6FB3"/></marker></defs>
<text class="mot" x="0" y="44">Exigence</text>
<rect class="carte" x="0" y="110" width="450" height="260"/>
<text class="citation" x="36" y="200">« Le drone doit</text><text class="citation" x="36" y="246">détecter un obstacle</text><text class="citation" x="36" y="292">à plus de 20 m. »</text>
<text class="def" x="0" y="440">ce que le système doit faire</text>
<line class="grosse" x1="470" y1="240" x2="600" y2="240" marker-end="url(#fm)"/>
<text class="mot" x="630" y="44">Fonction</text>
<rect class="fonction" x="630" y="175" width="400" height="130"/>
<text class="t-fonction" x="830" y="232" text-anchor="middle">Détecter</text><text class="t-fonction" x="830" y="270" text-anchor="middle">les obstacles</text>
<text class="def" x="630" y="440">une action du système</text>
<line class="grosse" x1="1050" y1="240" x2="1180" y2="240" marker-end="url(#fm)"/>
<text class="mot" x="1210" y="44">Modèle</text>
<rect class="cadre" x="1210" y="110" width="470" height="380"/>
<rect class="fonction choisie" x="1250" y="175" width="390" height="130"/>
<text class="t-fonction blanc" x="1445" y="232" text-anchor="middle">Détecter</text><text class="t-fonction blanc" x="1445" y="270" text-anchor="middle">les obstacles</text>
<line class="echange" x1="1330" y1="309" x2="1330" y2="372" marker-end="url(#fe)"/>
<text class="t-echange" x="1350" y="348">obstacle détecté</text>
<rect class="fonction petite" x="1250" y="378" width="390" height="84"/>
<text class="t-fonction petit" x="1445" y="430" text-anchor="middle">Éviter les obstacles</text>
<text class="def" x="1210" y="540">les fonctions et leurs échanges</text>
</svg>"""


def schema_services(statut=False) -> str:
    """Architecture fonctionnelle : 8 services. statut=False : vue neutre, apparition en 3 temps ;
    statut=True : vert = livré, ambre = livré avec réserves."""
    flux = [("SF1", "Lire les entrées", "une idée, des exigences ou un modèle"),
            ("SF2", "Proposer", "l'analyse et les exigences"),
            ("SF3", "Contrôler", "24 règles automatiques"),
            ("SF4", "Faire valider", "par l'ingénieur"),
            ("SF5", "Exporter", "vers Capella et Word")]
    reserve = {"SF7": "limites de quota non lues chez tous les fournisseurs"}
    def case(code, nom, desc, classe=""):
        etat = ("reserve" if code in reserve else "ok") if statut else "neutre"
        d = desc
        return f'<div class="sf {etat} {classe}"><b>{code}</b><span>{nom}</span><em>{d}</em></div>'
    cases = "".join(case(*f) + ('<div class="sf-fl">→</div>' if i < 4 else "") for i, f in enumerate(flux))
    return f"""
<div class="services">
  <div class="sf-ligne">{cases}</div>
  <div class="e2">{case("SF6", "Orchestrer et journaliser", "enchaîne les étapes et garde un journal", "large")}</div>
  <div class="sf-sous e3">{case("SF7", "Suivre le coût de l'IA", "appels et texte consommé")}{case("SF8", "Installer hors de l'école", "installeur Windows ou Docker")}</div>
</div>"""


def schema_organigramme() -> str:
    agents = [("Agent analyse système", "fonctions et échanges"), ("Agent exigences", "exigences reliées"),
              ("Agent documentaire", "spécification Word")]
    s = ['<svg class="organigramme" viewBox="0 0 1680 560" xmlns="http://www.w3.org/2000/svg">',
         '<rect class="chef" x="540" y="10" width="600" height="160"/>',
         '<text class="t-chef" x="840" y="82" text-anchor="middle">Orchestrateur</text>',
         '<text class="t-chef-sous" x="840" y="130" text-anchor="middle">pas une IA : du code</text>',
         '<path class="branche" d="M840,170 V260 M240,260 H1440 M240,260 V340 M840,260 V340 M1440,260 V340"/>']
    for i, (nom, sortie) in enumerate(agents):
        x = 30 + i * 600
        s.append(f'<rect class="agent-ia" x="{x}" y="340" width="420" height="190"/>')
        s.append(f'<text class="t-agent" x="{x + 210}" y="420" text-anchor="middle">{nom}</text>')
        s.append(f'<text class="t-sortie" x="{x + 210}" y="474" text-anchor="middle">{sortie}</text>')
    s.append('</svg>')
    return "\n".join(s)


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


def apparitions(num, partie, titre, corps, n, classe=""):
    """Une page par apparition (le PDF n'anime rien) : la page k cache les éléments e(k+1) à e(n)."""
    return "\n".join(diapo(num, partie, titre, corps, f"{classe} voir{k}") for k in range(1, n + 1))


def tableau(entetes, lignes, classe="", apparition=False):
    th = "".join(f"<th>{e}</th>" for e in entetes)
    tr = "".join(f'<tr class="{f"e{i + 1}" if apparition else ""}">' + "".join(f"<td>{c}</td>" for c in l) + "</tr>"
                 for i, l in enumerate(lignes))
    return f'<table class="{classe}"><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table>'


# Gain estimé (hypothèses de l'équipe, non mesurées chez Thales) : écrit sur la diapositive.
HEURES_MAIN, HEURES_OUTIL, EUROS_HEURE, ANALYSES_AN = 7, 1, 55, 45
GAIN_H = HEURES_MAIN - HEURES_OUTIL
GAIN_EUR = GAIN_H * EUROS_HEURE
GAIN_AN = GAIN_EUR * ANALYSES_AN
GAIN_AN_TXT = format(round(GAIN_AN, -3), ",").replace(",", "&#8239;")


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
  <p class="sous">Un assistant IA qui prépare l'analyse d'un système.</p>
  <ul class="equipe">{equipe}</ul></section>""")
    d.append(sommaire(num=suivant()))

    # ---------------- 01 Contexte
    d.append(sommaire(0, suivant()))
    d.append(diapo(suivant(), "Contexte", "Avant de construire un système, on le décrit", f"""
<div class="deux question-l">
  <div><p class="grande">Que doit faire le système, et avec qui échange-t-il&nbsp;?</p>
  <p class="texte">Répondre à cette question, c'est <b>l'analyse système</b>.</p>
  <p class="fil-rouge">Notre exemple, tout au long de la présentation : <b>un drone d'inspection</b>.</p></div>
  <div>{schema_contexte()}</div>
</div>"""))
    d.append(diapo(suivant(), "Contexte", "Capella, l'atelier des ingénieurs système", """
<div class="capella">
  <ul class="points">
    <li><b>Un logiciel libre de Thales</b><span>il décrit un système en couches liées entre elles</span></li>
    <li><b>Notre projet : une couche</b><span>l'analyse système, ici pour le drone</span></li>
  </ul>
  <figure class="capture diag"><img src="images/drone_architecture.svg" alt=""><figcaption>Le drone, le système (en vert), et son opérateur (à gauche)</figcaption></figure>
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
    d.append(diapo(suivant(), "Contexte", "La demande de Thales, nos critères", """
<div class="demande-criteres">
  <div><h3>Thales demande</h3><ol class="demande">
    <li><b>L'analyse système</b>, depuis une idée, des exigences ou un modèle commencé</li>
    <li><b>Des exigences</b>, chacune reliée à une fonction</li>
    <li><b>La spécification</b> système</li>
    <li><b>L'import</b> dans Capella</li>
    <li><b>Le dernier mot</b> à l'ingénieur</li></ol></div>
  <div><h3>Nous vérifions</h3><ol class="criteres">
    <li>Capella ouvre le modèle sans erreur</li>
    <li>Chaque exigence est reliée à sa fonction</li>
    <li>Rien n'est écrit sans l'accord de l'ingénieur</li>
    <li>Une autre personne l'installe hors de l'école</li></ol></div>
</div>"""))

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
    d.append(diapo(suivant(), "Notre solution", "Agent IA, système agentique : de quoi parle-t-on&nbsp;?", """
<div class="equations">
  <div class="eq"><div class="terme"><b>Un LLM</b><span>l'IA qui écrit le texte : Gemini, Mistral</span></div><i>+</i>
    <div class="terme"><b>Un rôle et des consignes</b><span>une seule tâche</span></div><i>=</i>
    <div class="terme resultat"><b>Un agent IA</b></div></div>
  <div class="eq"><div class="terme"><b>Plusieurs agents IA</b><span>chacun son rôle</span></div><i>+</i>
    <div class="terme"><b>Un orchestrateur</b><span>qui les enchaîne</span></div><i>=</i>
    <div class="terme resultat"><b>Un système agentique</b></div></div>
</div>"""))
    d.append(apparitions(suivant(), "Notre solution", "Comment c'est construit", schema_architecture() + """
<p class="note-archi"><b>Orchestrateur :</b> notre code enchaîne les étapes, garde un journal et reprend après une coupure.</p>
<ul class="legende"><li class="l-code">notre code</li><li class="l-ia">agent IA</li><li class="l-humain">l'ingénieur</li><li class="l-tiers">fourni par d'autres</li></ul>""", 3, "archi"))
    d.append(apparitions(suivant(), "Notre solution", "Les huit services de l'outil", schema_services(), 3))
    d.append(diapo(suivant(), "Notre solution", "Trois agents IA, un orchestrateur", schema_organigramme()))
    d.append(diapo(suivant(), "Notre solution", "Quelle IA&nbsp;?", """
<div class="choix-ia">
  <div class="ia-bloc"><span class="quand">septembre à novembre</span><b>Mistral</b><em>premier choix, conseillé par Thales</em></div>
  <div class="ia-pas"><span>fin de la gratuité</span></div>
  <div class="ia-bloc actif"><span class="quand">depuis fin novembre</span><b>Gemini Flash-Lite</b><em>gratuit et rapide</em></div>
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
    d.append(diapo(suivant(), "Résultats", "Nos quatre critères de réussite", tableau(
        ["Critère", "Ce qui le prouve", ""],
        [["Un modèle que Capella ouvre sans erreur", "Capella le valide avec ses propres règles", atteint],
         ["Chaque exigence reliée à sa fonction", "notre contrôle renvoie à l'IA toute exigence sans fonction", atteint],
         ["Rien d'écrit sans l'accord de l'ingénieur", "aucun chemin vers l'écriture sans accord", atteint],
         ["Installé hors de l'école par une autre personne", "notre tuteur Thales, seul, sur son poste", atteint]], "objectifs")))
    d.append(diapo(suivant(), "Résultats", "Les huit services, livrés", schema_services(statut=True) +
                   '<ul class="legende etats"><li class="l-ok">livré</li><li class="l-reserve">livré avec une réserve : limites de quota non lues chez tous les fournisseurs</li></ul>'))
    d.append(diapo(suivant(), "Résultats", "Comment nous avons mesuré", """
<div class="mesure-ex">
  <div class="colonne"><h3>Le corrigé</h3><ul class="liens">
    <li><b>Exigence 1</b><span>Détecter les obstacles</span></li>
    <li><b>Exigence 2</b><span>Transmettre la vidéo</span></li>
    <li><b>Exigence 3</b><span>Surveiller la batterie</span></li>
    <li><b>Exigence 4</b><span>Planifier la mission</span></li></ul></div>
  <div class="colonne"><h3>La proposition de l'IA</h3><ul class="liens">
    <li class="juste"><b>Exigence 1</b><span>Détecter les obstacles</span></li>
    <li class="juste"><b>Exigence 2</b><span>Transmettre la vidéo</span></li>
    <li class="faux"><b>Exigence 3</b><span>Revenir au point de départ</span></li>
    <li class="juste"><b>Exigence 4</b><span>Planifier la mission</span></li></ul></div>
  <div class="note"><b>0,75</b><span>3 liens justes sur 4</span></div>
</div>
<p class="bas">Sur des cas publics dont on connaît le corrigé ; la note retenue est la moyenne de 5 essais.</p>"""))
    d.append(apparitions(suivant(), "Résultats", "Nos résultats chiffrés", tableau(
        ["Ce que nous avons mesuré", "Résultat", "Cible", "Sur quoi"],
        [["Justesse des liens exigence → fonction", "<b>0,92</b>", "0,90 au moins", "21 liens du drone AIDA, moyenne de 5 essais"],
         ["Analyses arrivées jusqu'à la relecture", "<b>17 sur 17</b>", "toutes", "6 cas publics, aucune bloquée en route"],
         ["Temps d'une analyse", "<b>52 s</b>", "moins de 3 min", "les 5 exigences du drone, jusqu'à l'export"],
         ["Coût de l'IA pendant nos essais", "<b>0 €</b>", "aucun abonnement", "offre gratuite de Gemini"],
         ["Exigences du projet prouvées", "<b>19 sur 24</b>", "", "cahier de recette (document 310)"]], "resultats", apparition=True), 5))
    d.append(diapo(suivant(), "Résultats", "Ce que l'ingénieur y gagne", f"""
<div class="gain">
  <div class="barres">
    <div class="barre"><span class="lib">À la main</span><div class="b main"></div><span class="val">environ {HEURES_MAIN} h, une journée</span></div>
    <div class="barre"><span class="lib">Avec l'outil</span><div class="b outil"><i></i></div><span class="val">52 s, puis environ {HEURES_OUTIL} h de relecture</span></div>
  </div>
  <ul class="benefices">
    <li><b>Plus rapide</b><span>un premier jet en une minute</span></li>
    <li><b>Cohérent</b><span>exigences, modèle et Word issus de la même analyse</span></li>
    <li><b>Traçable</b><span>chaque exigence reliée à sa fonction, et contrôlée</span></li>
  </ul>
</div>
<p class="hypothese">Estimation de l'équipe pour un système de la taille du drone (une vingtaine de fonctions) : non mesurée chez Thales.</p>"""))
    d.append(diapo(suivant(), "Résultats", "Les limites que nous assumons", """
<div class="limites mots-cles">
  <div><b>Relecture indispensable</b><span>l'IA peut se tromper sur le sens métier</span></div>
  <div><b>Données confidentielles</b><span>avec une IA installée chez Thales</span></div>
  <div><b>Une seule étape d'ARCADIA</b><span>périmètre fixé par Thales</span></div>
  <div><b>Mesures Gemini à compléter</b><span>5 essais dans Capella</span></div>
</div>"""))

    # ---------------- 05 Transmission
    d.append(sommaire(4, suivant()))
    d.append(diapo(suivant(), "Transmission", "Ce que nous livrons", """
<div class="deux-col">
  <div><h3>Atelier MBSE 2.4</h3><ul><li>application Windows</li><li>version web, sous Docker</li><li>code source</li></ul></div>
  <div><h3>Les documents</h3><ul><li>les 15 documents du projet</li><li>guide d'utilisation</li><li>kit de transmission</li></ul></div>
</div>"""))
    d.append(diapo(suivant(), "Transmission", "Ce que l'outil apporte à Thales", f"""
<p class="conclusion">L'ingénieur système ne part plus d'une page blanche : <b>il relit et décide, au lieu de tout saisir.</b></p>
<ul class="chiffres-gain">
  <li><b>≈&nbsp;{GAIN_H}&nbsp;h</b><span>gagnées par analyse</span></li>
  <li><b>≈&nbsp;{GAIN_EUR}&nbsp;€</b><span>économisés par analyse</span></li>
  <li><b>≈&nbsp;{GAIN_AN_TXT}&nbsp;€</b><span>par ingénieur et par an, à une analyse par semaine</span></li>
</ul>
<p class="hypothese">Gains théoriques. Hypothèses de l'équipe : {HEURES_MAIN} h à la main contre {HEURES_OUTIL} h avec l'outil ; coût complet d'un ingénieur système
d'environ {EUROS_HEURE} € de l'heure (60 000 € brut par an, charges comprises, 1 600 h travaillées) ; {ANALYSES_AN} analyses par an.</p>"""))
    # Fin
    suivant()
    d.append(f"""<section class="s fin">{logos()}
  <div class="fin-texte"><h1>Merci</h1><p class="sous">Vos questions&nbsp;?</p></div>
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

/* ---- V4 ---- */
/* apparitions : la page voirK cache les éléments eK+1 et suivants */
.voir1 .e2,.voir1 .e3,.voir1 .e4,.voir1 .e5,.voir2 .e3,.voir2 .e4,.voir2 .e5,.voir3 .e4,.voir3 .e5,.voir4 .e5{visibility:hidden}
.voir1 tr.e2 td,.voir1 tr.e3 td,.voir1 tr.e4 td,.voir1 tr.e5 td,.voir2 tr.e3 td,.voir2 tr.e4 td,.voir2 tr.e5 td,.voir3 tr.e4 td,.voir3 tr.e5 td,.voir4 tr.e5 td{border-bottom-color:transparent}

/* contexte */
.contexte{width:100%}
.contexte .acteur{fill:#EEF1F8;stroke:var(--marine);stroke-width:2.5}
.contexte .systeme{fill:#F4F9FD;stroke:var(--marine);stroke-width:3.5}
.contexte .nom{font-family:'Instrument Sans';font-size:32px;font-weight:600;fill:var(--marine)}
.contexte .nom.grand{font-size:38px}
.contexte .role{font-family:'Instrument Sans';font-size:22px;fill:var(--doux)}
.contexte .quoi{font-family:'Instrument Sans';font-size:26px;font-style:italic;fill:var(--action)}
.contexte .echange{stroke:var(--action);stroke-width:4}
.contexte .t-echange{font-family:'Instrument Sans';font-size:24px;font-weight:600;fill:var(--action)}
.question-l .texte{font-size:34px}

/* capella : diagramme agrandi */
.capella{display:flex;flex-direction:column;gap:50px;margin-top:30px}
.capella .points{flex-direction:row;gap:56px}
.capella .points li{flex:1}
.capella .capture.diag img{border:0}
.capella .capture{flex-shrink:0;width:100%}
.capella{gap:36px}
.capella .points span{font-size:23px}

/* trois mots */
.trois-mots{width:100%;margin-top:30px}
.trois-mots .mot{font-family:'Instrument Sans';font-size:46px;font-weight:600;fill:var(--marine)}
.trois-mots .carte{fill:#FFFFFF;stroke:var(--marine);stroke-width:3}
.trois-mots .citation{font-family:'Instrument Sans';font-size:32px;fill:var(--texte)}
.trois-mots .fonction{fill:#E6E9F7;stroke:var(--marine);stroke-width:3}
.trois-mots .fonction.choisie{fill:var(--marine)}
.trois-mots .fonction.petite{fill:#FFFFFF;stroke-width:2}
.trois-mots .cadre{fill:var(--pale);stroke:#9AA3DD;stroke-width:2;stroke-dasharray:10 8}
.trois-mots .t-fonction{font-family:'Instrument Sans';font-size:32px;font-weight:600;fill:var(--marine)}
.trois-mots .t-fonction.blanc{fill:#FFFFFF}
.trois-mots .t-fonction.petit{font-size:26px;font-weight:500}
.trois-mots .grosse{stroke:var(--marine);stroke-width:9}
.trois-mots .echange{stroke:var(--action);stroke-width:3.5}
.trois-mots .t-echange{font-family:'Instrument Sans';font-size:21px;font-weight:500;fill:var(--action)}
.trois-mots .def{font-family:'Instrument Sans';font-size:27px;fill:var(--doux)}
.contenu .trois-mots + .bas{margin-top:40px}

/* demande de Thales */
.demande{counter-reset:d;margin-top:20px;border-top:2px solid var(--marine)}
.demande li{counter-increment:d;position:relative;font-size:34px;padding:22px 0 22px 66px;border-bottom:1px solid var(--filet);color:var(--doux)}
.demande li::before{content:counter(d);position:absolute;left:0;top:26px;font-size:28px;font-weight:600;color:var(--action)}
.demande b{color:var(--marine)}
.evolution{display:grid;grid-template-columns:0.7fr 1.6fr 1.2fr;gap:56px;margin-top:64px}
.evolution li{border-top:4px solid #9AA3DD;padding-top:16px;font-size:23px;line-height:1.35;color:var(--doux);display:flex;flex-direction:column;gap:6px}
.evolution li:last-child{border-color:var(--marine)}
.evolution span{font-weight:600;color:var(--marine);font-size:24px}

/* objectifs de départ */
.objectifs-dep{display:grid;grid-template-columns:1.15fr 1fr;gap:110px;margin-top:60px}
.objectifs-dep h3{padding-bottom:18px;border-bottom:2px solid var(--marine)}
.criteres{counter-reset:c}
.criteres li{counter-increment:c;display:flex;gap:28px;align-items:baseline;font-size:31px;padding:24px 0;border-bottom:1px solid var(--filet)}
.criteres li::before{content:counter(c);font-weight:600;color:var(--action);font-size:28px;width:24px}
.cibles li{display:flex;align-items:baseline;gap:34px;padding:14px 0;border-bottom:1px solid var(--filet)}
.cibles b{font-size:72px;letter-spacing:-.03em;color:var(--marine);width:240px;font-weight:600}
.cibles span{font-size:26px;color:var(--doux)}

/* équations agent / système agentique */
.equations{display:flex;flex-direction:column;gap:70px;margin-top:60px}
.eq{display:grid;grid-template-columns:1fr 80px 1fr 80px 1fr;align-items:stretch}
.eq i{font-style:normal;font-size:64px;color:#9AA3DD;align-self:center;text-align:center;font-weight:500}
.terme{border:2.5px solid var(--marine);padding:30px 34px;display:flex;flex-direction:column;justify-content:center;gap:10px;min-height:170px}
.terme b{font-size:36px;color:var(--marine);letter-spacing:-.01em}
.terme span{font-size:24px;color:var(--doux)}
.terme.resultat{background:var(--marine);border-color:var(--marine)}
.terme.resultat b{color:#FFFFFF;font-size:42px}
.eq:first-child .terme:not(.resultat){background:#E6E9F7;border-color:#9AA3DD}

/* services neutres */
.sf.neutre{border-color:var(--marine);background:#FFFFFF}
.sf.neutre b{color:var(--action)}
.sf.large{min-height:0}
.services .e2 .sf{flex-direction:row;align-items:baseline;gap:26px}
.sf-sous{grid-template-columns:1fr 1fr}
.sf-sous .sf{min-height:0;flex-direction:row;align-items:baseline;gap:26px}

/* organigramme */
.organigramme{width:100%;margin-top:30px}
.organigramme .chef{fill:var(--marine)}
.organigramme .t-chef{font-family:'Instrument Sans';font-size:48px;font-weight:600;fill:#FFFFFF}
.organigramme .t-chef-sous{font-family:'Instrument Sans';font-size:28px;fill:var(--ciel)}
.organigramme .branche{fill:none;stroke:var(--marine);stroke-width:3}
.organigramme .agent-ia{fill:#E6E9F7;stroke:#9AA3DD;stroke-width:2.5}
.organigramme .t-agent{font-family:'Instrument Sans';font-size:34px;font-weight:600;fill:var(--marine)}
.organigramme .t-sortie{font-family:'Instrument Sans';font-size:25px;fill:var(--doux)}

/* choix de l'IA */
.choix-ia{display:grid;grid-template-columns:1fr 260px 1fr;align-items:stretch;margin-top:0}
.choix-ia .ia-pas{align-self:center}
.ia-bloc b{white-space:nowrap;font-size:72px !important}
.ia-bloc{border:3px solid #9AA3DD;padding:56px 40px;display:flex;flex-direction:column;align-items:center;text-align:center;gap:18px}
.ia-bloc .quand{font-size:24px;color:var(--action);font-weight:500}
.ia-bloc b{font-size:84px;letter-spacing:-.035em;line-height:1;color:var(--texte);font-weight:600}
.ia-bloc em{font-style:normal;font-size:30px;color:var(--doux)}
.ia-bloc.actif{border-color:var(--marine)}
.ia-bloc.actif b{color:var(--marine)}
.ia-pas{text-align:center;position:relative;height:60px}
.ia-pas::before{content:"";position:absolute;left:40px;right:40px;top:50%;border-top:3px solid #9AA3DD}
.ia-pas::after{content:"";position:absolute;right:34px;top:calc(50% - 10px);border:10px solid transparent;border-left:16px solid #9AA3DD;border-right:0}
.ia-pas span{position:relative;top:-34px;font-size:22px;color:var(--doux);background:#FFF;padding:0 10px}

/* mesure : titres seuls */
.mesure{grid-template-columns:1fr 70px 1fr 70px 1fr;gap:0;align-items:stretch}
.mesure li{border-top:8px solid var(--marine);padding-top:34px}
.mesure li.fl{border:0;padding:0;align-self:center;text-align:center;font-size:48px;color:#9AA3DD}
.mesure .num{font-size:28px}
.mesure b{font-size:44px;line-height:1.15;letter-spacing:-.015em}

/* gain pour l'ingénieur */
.gain{display:flex;flex-direction:column;gap:80px;margin-top:40px}
.barres{display:flex;flex-direction:column;gap:34px}
.barre{display:grid;grid-template-columns:240px 1fr;align-items:center;row-gap:10px}
.barre .lib{font-size:30px;font-weight:600;color:var(--marine)}
.barre .b{height:56px}
.barre .b.main{background:#9AA3DD;width:100%}
.barre .b.outil{width:calc(100% / 7);background:var(--marine);position:relative}
.barre .b.outil i{position:absolute;left:0;top:0;bottom:0;width:6px;background:var(--ciel)}
.barre .val{grid-column:2;font-size:25px;color:var(--doux)}
.benefices{display:grid;grid-template-columns:repeat(3,1fr);gap:56px}
.benefices li{border-top:6px solid var(--marine);padding-top:24px;display:flex;flex-direction:column;gap:10px}
.benefices b{font-size:40px;color:var(--marine);letter-spacing:-.015em}
.benefices span{font-size:26px;color:var(--doux);line-height:1.35}
.hypothese{position:absolute;left:120px;bottom:44px;right:260px;font-size:18px;color:var(--doux);line-height:1.4}

/* limites en mots-clés */
.limites.mots-cles{margin-top:30px;gap:0 90px}
.limites.mots-cles div{padding:44px 0}
.limites.mots-cles b{font-size:44px;letter-spacing:-.015em}
.limites.mots-cles span{font-size:27px}

/* livrables */
.deux-col{display:grid;grid-template-columns:1fr 1fr;gap:110px;margin-top:40px}
.deux-col > div{border-top:6px solid var(--marine);padding-top:28px}
.deux-col h3{font-size:40px}
.deux-col ul{margin-top:18px}
.deux-col li{font-size:34px;padding:24px 0;border-bottom:1px solid var(--filet)}

/* conclusion chiffrée */
.chiffres-gain{display:grid;grid-template-columns:repeat(3,1fr);gap:56px;margin-top:80px}
.chiffres-gain li{border-top:6px solid var(--marine);padding-top:26px;display:flex;flex-direction:column;gap:10px}
.chiffres-gain b{font-size:92px;letter-spacing:-.04em;color:var(--marine);font-weight:600;line-height:1}
.chiffres-gain span{font-size:27px;color:var(--doux)}

/* fin */
.fin-image{grid-column:2;margin:0;background:var(--pale);padding:40px 40px 30px}
.fin-image img{width:100%;display:block;mix-blend-mode:multiply}
.fin-image figcaption{font-size:21px;color:var(--doux);margin-top:18px}

/* ---- V5 ---- */
.temps li{height:330px}
.fil-rouge{margin-top:48px;font-size:28px;color:var(--doux);background:var(--pale);padding:24px 30px;box-shadow:inset 6px 0 0 var(--action)}
.fil-rouge b{color:var(--marine)}
.capella .points li{flex:none;width:640px}
.demande-criteres{display:grid;grid-template-columns:1.25fr 1fr;gap:100px;margin-top:30px}
.demande-criteres h3{font-size:36px;padding-bottom:18px;border-bottom:2px solid var(--marine)}
.demande-criteres .demande{margin-top:0;border-top:0}
.demande-criteres .demande li{font-size:29px;padding:20px 0 20px 56px}
.demande-criteres .demande li::before{top:23px}
.demande-criteres .criteres li{font-size:29px;padding:20px 0}
.mesure-ex{display:grid;grid-template-columns:1fr 1fr 360px;gap:70px;align-items:center;margin-top:20px}
.mesure-ex h3{font-size:32px;padding-bottom:14px;border-bottom:2px solid var(--marine)}
.liens li{display:flex;gap:24px;align-items:baseline;padding:16px 16px;border-bottom:1px solid var(--filet);font-size:26px}
.liens b{width:150px;color:var(--doux);font-weight:500;font-size:23px}
.liens li.juste{background:var(--vert-pale)}
.liens li.juste span{color:var(--vert);font-weight:600}
.liens li.faux{background:var(--ambre-pale)}
.liens li.faux span{color:var(--ambre);font-weight:600}
.mesure-ex .note{display:flex;flex-direction:column;align-items:center;gap:12px;border:3px solid var(--marine);padding:50px 20px}
.mesure-ex .note b{font-size:120px;letter-spacing:-.04em;color:var(--marine);line-height:1}
.mesure-ex .note span{font-size:26px;color:var(--doux)}
.mesure-ex + .bas{margin-top:50px}
"""

html = ("<!doctype html><html lang='fr'><meta charset='utf-8'><title>Agentic MBSE</title>"
        "<link rel='stylesheet' href='polices/thales.css'><style>" + CSS +
        "@page{size:1920px 1080px;margin:0}</style><body>" + construire() + "</body></html>")
(ICI / "presentation.html").write_text(html, encoding="utf-8")
print("presentation.html")
