# ruff: noqa
"""Modèles de diapositives (mêmes contenus, plusieurs styles) : python generer.py
Écrit <modèle>.html à côté de ce fichier (1920 x 1080 par diapositive)."""
import pathlib

ICI = pathlib.Path(__file__).resolve().parent
EQUIPE = ["Mathis Leitao", "Hugo Bassaget", "Simon Gallais", "Gautier Deplanque", "Oscar Schwartz", "Nicolas Cottez"]
PARTIES = ["Contexte", "Notre solution", "Démonstration", "Résultats", "Transmission"]
ETAPES = [("Besoin des utilisateurs", "que doivent-ils accomplir ?", "équipe précédente"),
          ("Analyse système", "que doit faire le système ?", "notre projet"),
          ("Architecture logique", "en quelles grandes briques ?", "suite possible"),
          ("Architecture physique", "avec quels composants ?", "suite possible")]
CHIFFRES = [("0,92", "Justesse des liens exigence → fonction", "objectif 0,90", "drone AIDA, 5 essais"),
            ("17/17", "Analyses arrivées jusqu'à la relecture", "aucune bloquée", "6 cas publics"),
            ("52 s", "D'une liste d'exigences aux fichiers", "objectif < 3 min", "drone, 5 exigences"),
            ("0 €", "Coût de l'IA pendant nos essais", "budget 200 €", "offre gratuite Gemini")]
NOEUDS = [(["Lire", "l'entrée"], "texte ou modèle", ""),
          (["Proposer", "l'analyse"], "agent IA", "ia"),
          (["Proposer les", "exigences"], "agent IA", "ia"),
          (["Contrôler"], "24 règles", ""),
          (["Valider"], "l'ingénieur", "humain"),
          (["Écrire", "le modèle"], "sur une copie", ""),
          (["Rédiger", "le Word"], "agent IA", "ia")]


def schema() -> str:
    w, h, pas, y = 212, 132, 251.3, 170
    cx = lambda i: i * pas + w / 2
    s = ['<svg class="schema" viewBox="-4 0 1728 560" xmlns="http://www.w3.org/2000/svg">',
         '<defs><marker id="fl" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="9" markerHeight="9" orient="auto-start-reverse">'
         '<path d="M0,1 L9,5 L0,9 z" class="pointe"/></marker></defs>']
    # IA en haut
    x1, x2 = 1 * pas, 6 * pas + w
    s.append(f'<rect class="tiers" x="{x1}" y="20" width="{x2 - x1}" height="64" rx="2"/>')
    s.append(f'<text class="t-tiers" x="{(x1 + x2) / 2}" y="60" text-anchor="middle"><tspan class="fort">L\'IA</tspan>  Gemini, ou une IA installée chez Thales</text>')
    for i in (1, 2, 6):
        s.append(f'<line class="lien" x1="{cx(i)}" y1="84" x2="{cx(i)}" y2="{y}"/>')
    # Noeuds et flèches
    for i, (lignes, sous, genre) in enumerate(NOEUDS):
        x = i * pas
        s.append(f'<g class="noeud {genre}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2"/>')
        y0 = y + (52 if len(lignes) == 1 else 40)
        for k, l in enumerate(lignes):
            s.append(f'<text class="t-titre" x="{x + w / 2}" y="{y0 + k * 30}" text-anchor="middle">{l}</text>')
        s.append(f'<text class="t-sous" x="{x + w / 2}" y="{y + h - 22}" text-anchor="middle">{sous}</text></g>')
        if i < 6:
            s.append(f'<line class="fleche" x1="{x + w}" y1="{y + h / 2}" x2="{x + pas - 2}" y2="{y + h / 2}" marker-end="url(#fl)"/>')
    b = y + h
    # Boucles
    s.append(f'<path class="boucle" d="M{cx(3)},{b} V{b + 52} H{cx(2)} V{b + 4}" marker-end="url(#fl)"/>')
    s.append(f'<text class="t-boucle" x="{(cx(2) + cx(3)) / 2}" y="{b + 84}" text-anchor="middle">anomalie : correction automatique</text>')
    s.append(f'<path class="boucle" d="M{cx(4)},{b} V{b + 130} H{cx(1)} V{b + 4}" marker-end="url(#fl)"/>')
    s.append(f'<text class="t-boucle" x="{(cx(1) + cx(4)) / 2}" y="{b + 162}" text-anchor="middle">refus commenté : nouvelle proposition</text>')
    # Capella
    s.append(f'<line class="lien" x1="{cx(5)}" y1="{b}" x2="{cx(5)}" y2="{b + 70}" marker-end="url(#fl)"/>')
    s.append(f'<rect class="tiers" x="{5 * pas}" y="{b + 72}" width="{w}" height="64" rx="2"/>')
    s.append(f'<text class="t-tiers" x="{cx(5)}" y="{b + 112}" text-anchor="middle"><tspan class="fort">Capella</tspan> contrôle</text>')
    s.append('</svg>')
    return "\n".join(s)


def diapos(n_total=26) -> str:
    equipe = "".join(f"<li>{p}</li>" for p in EQUIPE)
    som = "".join(f'<li class="{"actif" if i == 1 else ""}"><span class="num">0{i + 1}</span><span class="nom">{p}</span></li>'
                  for i, p in enumerate(PARTIES))
    etapes = "".join(f'<li class="{"actif" if i == 1 else ""}"><span class="num">{i + 1}</span><b>{t}</b><em>{q}</em>'
                     f'<span class="qui">{w}</span></li>' for i, (t, q, w) in enumerate(ETAPES))
    chiffres = "".join(f'<li><span class="valeur">{v}</span><b>{t}</b><span class="objectif">{o}</span><span class="source">{src}</span></li>'
                       for v, t, o, src in CHIFFRES)
    return f"""
<section class="s titre">
  <div class="repere">PFE Technique · ECE Paris · sujet proposé par Thales</div>
  <h1>Agentic <span>MBSE</span></h1>
  <p class="sous">Un assistant IA qui prépare l'analyse d'un système.<br>L'ingénieur garde le dernier mot.</p>
  <div class="cartouche">
    <div><i>Projet</i>Agentic MBSE</div><div><i>Client</i>Thales</div>
    <div><i>Document</i>Soutenance finale</div><div><i>Date</i>16.12.2026</div>
    <div class="large"><i>Équipe</i><ul>{equipe}</ul></div>
  </div>
  <div class="date">Soutenance finale · 16 décembre 2026</div>
  <ul class="equipe">{equipe}</ul>
</section>

<section class="s sommaire">
  <div class="repere">Sommaire</div>
  <ol>{som}</ol>
  <p class="note">La même diapositive sert d'intercalaire : la partie en cours est mise en avant.</p>
</section>

<section class="s contenu arcadia">
  <div class="repere"><span>01</span> Contexte</div>
  <h2>La méthode ARCADIA, en quatre étapes</h2>
  <p class="chapeau">Capella est l'outil des ingénieurs système de Thales ; ARCADIA est la méthode qu'il outille.</p>
  <ol class="etapes">{etapes}</ol>
  <div class="pagination">07 / {n_total}</div>
</section>

<section class="s contenu archi">
  <div class="repere"><span>02</span> Notre solution</div>
  <h2>Comment c'est construit</h2>
  {schema()}
  <ul class="legende"><li class="l-code">notre code</li><li class="l-ia">agent IA</li><li class="l-humain">l'ingénieur</li><li class="l-tiers">fourni par d'autres</li></ul>
  <div class="pagination">12 / {n_total}</div>
</section>

<section class="s contenu chiffres">
  <div class="repere"><span>04</span> Résultats</div>
  <h2>Nos chiffres clés</h2>
  <ul class="kpi">{chiffres}</ul>
  <div class="pagination">19 / {n_total}</div>
</section>
"""


BASE = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:#888}
.s{width:1920px;height:1080px;position:relative;overflow:hidden;break-after:page;page-break-after:always}
ul,ol{list-style:none}
.cartouche,.titre .equipe,.titre .date{display:none}
.schema{width:100%;height:auto;display:block}
.pagination{position:absolute;right:120px;bottom:56px}
"""

# ---------------------------------------------------------------- Modèle 1 : Revue (éditorial)
REVUE = """
:root{--papier:#F5F2EC;--encre:#17191C;--gris:#6E6B64;--filet:#D8D2C6;--accent:#A8402A}
body{font-family:'IBM Plex Sans',sans-serif;color:var(--encre)}
.s{background:var(--papier);padding:96px 128px}
.repere{font-family:'IBM Plex Mono',monospace;font-size:19px;letter-spacing:.14em;text-transform:uppercase;color:var(--gris)}
.repere span{color:var(--accent);margin-right:14px}
h2{font-family:'Newsreader',serif;font-weight:400;font-size:72px;letter-spacing:-.015em;line-height:1.05;margin-top:26px}
.pagination{font-family:'IBM Plex Mono',monospace;font-size:17px;color:var(--gris);letter-spacing:.08em}

.titre{display:flex;flex-direction:column;justify-content:flex-end;padding-bottom:110px}
.titre .repere{position:absolute;top:96px;left:128px;right:128px;border-bottom:1px solid var(--encre);padding-bottom:22px}
.titre h1{font-family:'Newsreader',serif;font-weight:300;font-size:220px;line-height:.9;letter-spacing:-.035em}
.titre h1 span{font-style:italic;font-weight:300}
.titre .sous{font-family:'Newsreader',serif;font-size:42px;line-height:1.3;color:#3A3B3D;margin-top:44px;max-width:1100px;font-weight:300}
.titre .date{display:block;position:absolute;top:96px;right:128px;font-family:'IBM Plex Mono',monospace;font-size:19px;letter-spacing:.14em;text-transform:uppercase;color:var(--encre)}
.titre .equipe{display:grid;position:absolute;right:128px;bottom:118px;grid-template-columns:auto auto;gap:10px 48px;font-size:22px;color:var(--gris);border-left:1px solid var(--filet);padding-left:40px}
.titre::after{content:"";position:absolute;left:128px;top:250px;width:14px;height:14px;background:var(--accent)}

.sommaire{display:grid;grid-template-columns:420px 1fr;padding-top:170px}
.sommaire .repere{padding-top:24px}
.sommaire ol{border-top:1px solid var(--encre)}
.sommaire li{display:flex;align-items:baseline;gap:56px;padding:30px 0;border-bottom:1px solid var(--filet);color:#A9A396}
.sommaire .num{font-family:'IBM Plex Mono',monospace;font-size:22px;width:40px}
.sommaire .nom{font-family:'Newsreader',serif;font-size:76px;letter-spacing:-.02em;line-height:1}
.sommaire li.actif{color:var(--encre)}
.sommaire li.actif .num{color:var(--accent)}
.sommaire li.actif .nom{font-style:italic}
.sommaire .note{position:absolute;left:128px;bottom:96px;width:300px;font-size:18px;line-height:1.5;color:var(--gris)}

.chapeau{font-family:'Newsreader',serif;font-size:32px;color:#47484A;margin-top:22px;max-width:1300px;font-weight:300;font-style:italic}
.etapes{display:grid;grid-template-columns:repeat(4,1fr);margin-top:110px;border-top:1px solid var(--encre)}
.etapes li{padding:34px 40px 0 0;display:flex;flex-direction:column;gap:14px;border-right:1px solid var(--filet);padding-left:32px;height:420px;position:relative}
.etapes li:first-child{padding-left:0}.etapes li:last-child{border-right:0}
.etapes .num{font-family:'Newsreader',serif;font-size:120px;line-height:1;font-weight:300;color:#B9B2A4}
.etapes b{font-family:'Newsreader',serif;font-weight:500;font-size:38px;line-height:1.1}
.etapes em{font-size:23px;color:var(--gris);font-style:normal}
.etapes .qui{position:absolute;bottom:0;font-family:'IBM Plex Mono',monospace;font-size:17px;letter-spacing:.12em;text-transform:uppercase;color:var(--gris)}
.etapes li.actif{border-top:6px solid var(--accent);margin-top:-3px}
.etapes li.actif .num{color:var(--accent);font-style:italic}
.etapes li.actif .qui{color:var(--accent)}

.archi .schema{margin-top:70px}
.schema .noeud rect{fill:none;stroke:var(--encre);stroke-width:1.6}
.schema .noeud.ia rect{fill:#ECE6DA}
.schema .noeud.humain rect{fill:var(--encre)}
.schema .noeud.humain text{fill:var(--papier)}
.schema .t-titre{font-family:'Newsreader',serif;font-size:29px;fill:var(--encre)}
.schema .t-sous{font-family:'IBM Plex Mono',monospace;font-size:16px;fill:var(--gris);letter-spacing:.04em}
.schema .noeud.humain .t-sous{fill:#C9C3B6}
.schema .tiers{fill:none;stroke:var(--gris);stroke-dasharray:6 6;stroke-width:1.3}
.schema .t-tiers{font-family:'IBM Plex Sans',sans-serif;font-size:22px;fill:var(--gris)}
.schema .fort{font-weight:600;fill:var(--encre)}
.schema .fleche,.schema .lien{stroke:var(--encre);stroke-width:1.4;fill:none}
.schema .lien{stroke:var(--gris)}
.schema .pointe{fill:var(--encre)}
.schema .boucle{stroke:var(--accent);stroke-width:1.6;fill:none}
.schema .t-boucle{font-family:'Newsreader',serif;font-style:italic;font-size:24px;fill:var(--accent)}
.legende{display:flex;gap:44px;position:absolute;left:128px;bottom:56px;font-size:19px;color:var(--gris)}
.legende li::before{content:"";display:inline-block;width:22px;height:14px;margin-right:12px;vertical-align:-1px;border:1.6px solid var(--encre)}
.legende .l-ia::before{background:#ECE6DA}.legende .l-humain::before{background:var(--encre)}
.legende .l-tiers::before{border:1.4px dashed var(--gris)}

.kpi{display:grid;grid-template-columns:repeat(4,1fr);margin-top:120px;border-top:1px solid var(--encre)}
.kpi li{padding:40px 36px 0 0;display:flex;flex-direction:column;border-right:1px solid var(--filet);padding-left:36px;height:500px;position:relative}
.kpi li:first-child{padding-left:0}.kpi li:last-child{border-right:0}
.kpi .valeur{font-family:'Newsreader',serif;font-weight:300;font-size:150px;line-height:1;letter-spacing:-.03em}
.kpi b{font-weight:500;font-size:25px;line-height:1.3;margin-top:34px;max-width:330px}
.kpi .objectif{position:absolute;bottom:44px;font-family:'IBM Plex Mono',monospace;font-size:18px;letter-spacing:.1em;text-transform:uppercase;color:var(--accent)}
.kpi .source{position:absolute;bottom:0;font-size:19px;color:var(--gris)}
"""

# ---------------------------------------------------------------- Modèle 2 : Plan (dessin technique)
PLAN = """
:root{--fond:#EDF0F2;--grille:#DDE3E7;--encre:#18222A;--acier:#5A6A75;--accent:#EE5A24;--blanc:#FBFCFC}
body{font-family:'Archivo',sans-serif;color:var(--encre)}
.s{background-color:var(--fond);background-image:linear-gradient(var(--grille) 1px,transparent 1px),linear-gradient(90deg,var(--grille) 1px,transparent 1px);background-size:48px 48px;background-position:-1px -1px;padding:96px 120px}
.s::before{content:"";position:absolute;inset:36px;border:1.5px solid var(--encre);pointer-events:none}
.repere{font-family:'JetBrains Mono',monospace;font-size:19px;letter-spacing:.08em;text-transform:uppercase;color:var(--acier);display:flex;align-items:center;gap:16px}
.repere span{background:var(--encre);color:var(--blanc);padding:5px 12px;font-weight:600}
h2{font-stretch:75%;font-weight:700;font-size:76px;text-transform:uppercase;letter-spacing:.005em;line-height:1;margin-top:28px}
.pagination{font-family:'JetBrains Mono',monospace;font-size:17px;color:var(--acier);right:72px;bottom:56px}

.titre{padding:150px 120px}
.titre .repere{color:var(--acier)}
.titre h1{font-stretch:62%;font-weight:800;font-size:250px;line-height:.86;text-transform:uppercase;letter-spacing:-.005em;margin-top:60px}
.titre h1 span{color:var(--accent)}
.titre .sous{font-size:36px;line-height:1.35;margin-top:44px;color:#2F3A42;max-width:1000px}
.titre .cartouche{display:grid;position:absolute;right:36px;bottom:36px;width:760px;grid-template-columns:1fr 1fr;border-top:1.5px solid var(--encre);border-left:1.5px solid var(--encre);background:var(--blanc)}
.titre .cartouche div{padding:14px 20px;border-right:1px solid var(--encre);border-bottom:1px solid var(--encre);font-size:24px;font-weight:600}
.titre .cartouche div:nth-child(2n){border-right:0}
.titre .cartouche i{display:block;font-style:normal;font-family:'JetBrains Mono',monospace;font-size:14px;font-weight:500;letter-spacing:.1em;text-transform:uppercase;color:var(--acier);margin-bottom:6px}
.titre .cartouche .large{grid-column:1/3;border-bottom:0;border-right:0}
.titre .cartouche ul{display:grid;grid-template-columns:repeat(3,auto);gap:4px 24px;font-size:20px;font-weight:500}

.sommaire .repere{margin-bottom:56px}
.sommaire ol{width:1260px;border-top:2px solid var(--encre);background:var(--blanc)}
.sommaire li{display:grid;grid-template-columns:150px 1fr 200px;align-items:center;height:118px;border-bottom:1px solid var(--encre);color:#7C8A93}
.sommaire .num{font-family:'JetBrains Mono',monospace;font-size:24px;padding-left:32px;border-right:1px solid var(--encre);height:100%;display:flex;align-items:center}
.sommaire .nom{font-stretch:75%;font-weight:700;font-size:58px;text-transform:uppercase;padding-left:40px}
.sommaire li.actif{color:var(--encre);box-shadow:inset 10px 0 0 var(--accent)}
.sommaire li.actif::after{content:"EN COURS";font-family:'JetBrains Mono',monospace;font-size:16px;letter-spacing:.12em;color:var(--accent)}
.sommaire .note{position:absolute;right:120px;top:300px;width:380px;font-size:20px;line-height:1.5;color:var(--acier)}

.chapeau{font-size:30px;color:#33404A;margin-top:24px}
.etapes{margin-top:64px;position:relative}
.etapes li{display:grid;grid-template-columns:90px 500px 1fr;align-items:center;width:1100px;height:104px;margin-bottom:22px;background:var(--blanc);border:1.5px solid var(--encre);position:relative}
.etapes li:nth-child(2){margin-left:120px}.etapes li:nth-child(3){margin-left:240px}.etapes li:nth-child(4){margin-left:360px}
.etapes .num{grid-column:1;grid-row:1;font-family:'JetBrains Mono',monospace;font-size:30px;font-weight:600;text-align:center;border-right:1.5px solid var(--encre);height:100%;display:flex;align-items:center;justify-content:center}
.etapes b{font-stretch:80%;font-size:38px;font-weight:700;text-transform:uppercase;padding-left:28px;grid-column:2;grid-row:1}
.etapes em{grid-column:3;grid-row:1;font-style:normal;font-size:24px;color:var(--acier)}
.etapes .qui{position:absolute;left:calc(100% + 36px);top:50%;transform:translateY(-50%);white-space:nowrap;font-family:'JetBrains Mono',monospace;font-size:17px;letter-spacing:.1em;text-transform:uppercase;color:var(--acier)}
.etapes .qui::before{content:"";display:inline-block;width:40px;border-top:1px solid var(--acier);vertical-align:middle;margin-right:12px}
.etapes li:nth-child(n+3){border-style:dashed;background:transparent}
.etapes li.actif{border:3px solid var(--accent)}
.etapes li.actif .num{background:var(--accent);color:var(--blanc);border-color:var(--accent)}
.etapes li.actif .qui{color:var(--accent);font-weight:600}
.etapes li.actif .qui::before{border-color:var(--accent)}

.archi .schema{margin-top:70px}
.schema .noeud rect{fill:var(--blanc);stroke:var(--encre);stroke-width:2}
.schema .noeud.ia rect{stroke-dasharray:none}
.schema .noeud.humain rect{stroke:var(--accent);stroke-width:4}
.schema .t-titre{font-family:'Archivo',sans-serif;font-stretch:80%;font-weight:700;font-size:28px;fill:var(--encre);text-transform:uppercase}
.schema .t-sous{font-family:'JetBrains Mono',monospace;font-size:16px;fill:var(--acier)}
.schema .noeud.ia .t-sous{fill:var(--encre);font-weight:600}
.schema .noeud.humain .t-sous{fill:var(--accent);font-weight:600}
.schema .tiers{fill:none;stroke:var(--acier);stroke-dasharray:10 6;stroke-width:1.5}
.schema .t-tiers{font-family:'Archivo',sans-serif;font-size:23px;fill:var(--acier)}
.schema .fort{font-weight:700;fill:var(--encre)}
.schema .fleche{stroke:var(--encre);stroke-width:2}.schema .lien{stroke:var(--acier);stroke-width:1.5}
.schema .pointe{fill:var(--encre)}
.schema .boucle{stroke:var(--accent);stroke-width:2.2;fill:none}
.schema .t-boucle{font-family:'JetBrains Mono',monospace;font-size:17px;fill:var(--accent);font-weight:500}
.legende{display:flex;gap:40px;position:absolute;left:120px;bottom:64px;font-family:'JetBrains Mono',monospace;font-size:16px;text-transform:uppercase;letter-spacing:.06em;color:var(--acier)}
.legende li::before{content:"";display:inline-block;width:26px;height:16px;margin-right:12px;vertical-align:-3px;border:2px solid var(--encre);background:var(--blanc)}
.legende .l-ia{display:none}
.legende .l-humain::before{border:3px solid var(--accent)}
.legende .l-tiers::before{border:1.5px dashed var(--acier);background:none}

.kpi{display:grid;grid-template-columns:1fr 1fr;gap:0;margin-top:64px;border-top:1.5px solid var(--encre);border-left:1.5px solid var(--encre);background:var(--blanc);width:1680px}
.kpi li{display:grid;grid-template-columns:330px 1fr;grid-template-rows:auto auto 1fr;column-gap:32px;padding:34px 40px;border-right:1.5px solid var(--encre);border-bottom:1.5px solid var(--encre);height:290px;position:relative}
.kpi .valeur{grid-row:1/4;font-stretch:62%;font-weight:800;font-size:170px;line-height:.95;letter-spacing:-.01em}
.kpi b{font-size:28px;font-weight:600;line-height:1.25;margin-top:16px}
.kpi .objectif{font-family:'JetBrains Mono',monospace;font-size:18px;color:var(--accent);margin-top:22px;text-transform:uppercase;letter-spacing:.08em;font-weight:600}
.kpi .objectif::before{content:"";display:inline-block;width:32px;border-top:2px solid var(--accent);vertical-align:middle;margin-right:12px}
.kpi .source{font-family:'JetBrains Mono',monospace;font-size:16px;color:var(--acier);align-self:end}
"""

# ---------------------------------------------------------------- Modèle 3 : Nuit (sombre)
NUIT = """
:root{--fond:#0D1116;--surface:#151B22;--texte:#ECE8E0;--gris:#8D949C;--ligne:#2A333D;--accent:#E8A33A}
body{font-family:'Schibsted Grotesk',sans-serif;color:var(--texte)}
.s{background:radial-gradient(1200px 700px at 88% -10%,#1C2631 0%,transparent 60%),var(--fond);padding:100px 128px}
.repere{font-family:'JetBrains Mono',monospace;font-size:18px;letter-spacing:.16em;text-transform:uppercase;color:var(--gris)}
.repere span{color:var(--accent);margin-right:14px}
h2{font-weight:600;font-size:74px;letter-spacing:-.03em;line-height:1.02;margin-top:26px}
.pagination{font-family:'JetBrains Mono',monospace;font-size:16px;color:#5D656E;letter-spacing:.1em}

.titre{display:flex;flex-direction:column;justify-content:center}
.titre .repere{position:absolute;top:100px}
.titre h1{font-weight:700;font-size:210px;letter-spacing:-.055em;line-height:.92}
.titre h1 span{color:var(--accent)}
.titre .sous{font-size:40px;line-height:1.35;color:#B4B8BD;margin-top:48px;max-width:1150px;font-weight:400;letter-spacing:-.01em}
.titre .equipe{display:flex;gap:36px;position:absolute;left:128px;bottom:100px;font-family:'JetBrains Mono',monospace;font-size:18px;color:var(--gris);border-top:1px solid var(--ligne);padding-top:28px;right:128px}
.titre .date{display:block;position:absolute;right:128px;top:100px;font-family:'JetBrains Mono',monospace;font-size:18px;letter-spacing:.16em;text-transform:uppercase;color:var(--texte)}

.sommaire{display:flex;flex-direction:column;justify-content:center}
.sommaire .repere{position:absolute;top:100px}
.sommaire li{display:flex;align-items:baseline;gap:48px;padding:14px 0;color:#3E4751}
.sommaire .num{font-family:'JetBrains Mono',monospace;font-size:24px;width:50px}
.sommaire .nom{font-weight:600;font-size:96px;letter-spacing:-.04em;line-height:1}
.sommaire li.actif{color:var(--texte)}
.sommaire li.actif .num{color:var(--accent)}
.sommaire .note{position:absolute;right:128px;bottom:100px;width:420px;font-size:19px;line-height:1.5;color:var(--gris);text-align:right}

.chapeau{font-size:30px;color:#A7ACB2;margin-top:22px;max-width:1300px}
.etapes{display:grid;grid-template-columns:repeat(4,1fr);gap:28px;margin-top:120px;position:relative}
.etapes::before{content:"";position:absolute;left:0;right:0;top:15px;border-top:1px solid var(--ligne)}
.etapes li{display:flex;flex-direction:column;gap:14px;position:relative;padding-top:66px}
.etapes .num{position:absolute;top:0;left:0;width:32px;height:32px;border-radius:50%;background:var(--fond);border:1.5px solid #4A545F;font-family:'JetBrains Mono',monospace;font-size:15px;display:flex;align-items:center;justify-content:center;color:var(--gris)}
.etapes b{font-weight:600;font-size:40px;letter-spacing:-.02em;line-height:1.1;color:#C9CCD0}
.etapes em{font-style:normal;font-size:24px;color:var(--gris)}
.etapes .qui{margin-top:40px;font-family:'JetBrains Mono',monospace;font-size:16px;letter-spacing:.14em;text-transform:uppercase;color:#5D656E}
.etapes li.actif .num{background:var(--accent);border-color:var(--accent);color:var(--fond);font-weight:600}
.etapes li.actif b{color:var(--texte)}
.etapes li.actif .qui{color:var(--accent)}
.etapes li.actif::after{content:"";position:absolute;left:16px;right:-14px;top:15px;border-top:2px solid var(--accent)}

.archi .schema{margin-top:76px}
.schema .noeud rect{fill:var(--surface);stroke:#3A4550;stroke-width:1.5}
.schema .noeud.ia rect{stroke:#6B7680}
.schema .noeud.humain rect{stroke:var(--accent);stroke-width:2.5;fill:#1E1A12}
.schema .t-titre{font-family:'Schibsted Grotesk',sans-serif;font-weight:600;font-size:28px;fill:var(--texte);letter-spacing:-.01em}
.schema .t-sous{font-family:'JetBrains Mono',monospace;font-size:15px;fill:var(--gris)}
.schema .noeud.humain .t-sous{fill:var(--accent)}
.schema .tiers{fill:none;stroke:#4A545F;stroke-dasharray:4 7;stroke-width:1.4}
.schema .t-tiers{font-size:22px;fill:var(--gris);font-family:'Schibsted Grotesk',sans-serif}
.schema .fort{fill:var(--texte);font-weight:600}
.schema .fleche{stroke:#6B7680;stroke-width:1.6}.schema .lien{stroke:#3A4550;stroke-width:1.4}
.schema .pointe{fill:#8D949C}
.schema .boucle{stroke:var(--accent);stroke-width:1.6;fill:none;stroke-dasharray:2 0}
.schema .t-boucle{font-family:'JetBrains Mono',monospace;font-size:16px;fill:var(--accent)}
.legende{display:flex;gap:40px;position:absolute;left:128px;bottom:60px;font-family:'JetBrains Mono',monospace;font-size:15px;color:var(--gris);text-transform:uppercase;letter-spacing:.08em}
.legende li::before{content:"";display:inline-block;width:22px;height:14px;margin-right:12px;vertical-align:-2px;border:1.5px solid #3A4550;background:var(--surface)}
.legende .l-ia::before{border-color:#6B7680}.legende .l-humain::before{border:2px solid var(--accent);background:#1E1A12}
.legende .l-tiers::before{border:1.4px dashed #4A545F;background:none}

.kpi{display:grid;grid-template-columns:repeat(4,1fr);gap:28px;margin-top:110px}
.kpi li{display:flex;flex-direction:column;border-top:1px solid var(--ligne);padding-top:36px;height:470px;position:relative}
.kpi .valeur{font-weight:600;font-size:150px;letter-spacing:-.06em;line-height:1}
.kpi b{font-weight:500;font-size:26px;line-height:1.3;margin-top:30px;color:#C4C8CC;max-width:340px}
.kpi .objectif{position:absolute;bottom:44px;font-family:'JetBrains Mono',monospace;font-size:17px;letter-spacing:.12em;text-transform:uppercase;color:var(--accent)}
.kpi .source{position:absolute;bottom:0;font-size:19px;color:var(--gris)}
.kpi li::before{content:"";position:absolute;top:-1px;left:0;width:56px;border-top:2px solid var(--accent)}
"""

# ---------------------------------------------------------------- Modèle 4 : Marine (couleurs inspirées de Thales, sans logo)
MARINE = """
:root{--marine:#242A75;--action:#1B6FB3;--ciel:#7FC4EE;--pale:#EEF1F8;--texte:#1C2140;--doux:#5A6088;--filet:#D6DBE8}
body{font-family:'Instrument Sans',sans-serif;color:var(--texte)}
.s{background:#FFFFFF;padding:96px 120px}
.repere{font-family:'IBM Plex Mono',monospace;font-size:18px;letter-spacing:.12em;text-transform:uppercase;color:var(--doux);display:flex;align-items:center;gap:14px}
.repere span{color:var(--marine);font-weight:500}
.repere span::before{content:"";display:inline-block;width:12px;height:12px;background:var(--action);margin-right:14px;vertical-align:0}
h2{font-weight:600;font-size:72px;letter-spacing:-.025em;line-height:1.05;margin-top:24px;color:var(--marine)}
.pagination{font-family:'IBM Plex Mono',monospace;font-size:16px;color:var(--doux)}
.s::after{content:"";position:absolute;left:0;right:0;bottom:0;height:10px;background:linear-gradient(90deg,var(--marine) 0 78%,var(--action) 78% 92%,var(--ciel) 92%)}

.titre{display:flex;flex-direction:column;justify-content:center}
.titre .repere{position:absolute;top:96px}
.titre h1{font-weight:600;font-size:200px;letter-spacing:-.045em;line-height:.95;color:var(--marine)}
.titre h1 span{color:var(--action);font-weight:500}
.titre .sous{font-size:38px;line-height:1.4;color:var(--doux);margin-top:44px;max-width:1100px}
.titre .date{display:block;position:absolute;top:96px;right:120px;font-family:'IBM Plex Mono',monospace;font-size:18px;letter-spacing:.12em;text-transform:uppercase;color:var(--marine);font-weight:500}
.titre .equipe{display:grid;grid-template-columns:repeat(6,auto);justify-content:space-between;position:absolute;left:120px;right:120px;bottom:90px;font-size:22px;color:var(--doux);border-top:1px solid var(--filet);padding-top:26px}

.sommaire{display:grid;grid-template-columns:400px 1fr;align-items:center}
.sommaire .repere{align-self:start;padding-top:10px}
.sommaire li{display:flex;align-items:center;gap:48px;height:128px;padding:0 48px;color:#A3A8C6;border-bottom:1px solid var(--filet)}
.sommaire li:first-child{border-top:1px solid var(--filet)}
.sommaire .num{font-family:'IBM Plex Mono',monospace;font-size:24px;width:40px}
.sommaire .nom{font-weight:500;font-size:68px;letter-spacing:-.03em}
.sommaire li.actif{background:var(--marine);color:#FFFFFF;border-color:var(--marine)}
.sommaire li.actif .num{color:var(--ciel)}
.sommaire .note{position:absolute;left:120px;bottom:96px;width:300px;font-size:18px;line-height:1.5;color:var(--doux)}

.chapeau{font-size:30px;color:var(--doux);margin-top:20px}
.etapes{display:grid;grid-template-columns:repeat(4,1fr);margin-top:96px;border-top:1px solid var(--filet)}
.etapes li{display:flex;flex-direction:column;gap:16px;padding:44px 40px;height:440px;position:relative;border-right:1px solid var(--filet)}
.etapes li:last-child{border-right:0}
.etapes .num{font-weight:600;font-size:110px;line-height:1;color:#D3D7EA;letter-spacing:-.04em}
.etapes b{font-weight:600;font-size:36px;line-height:1.1;color:var(--texte)}
.etapes em{font-style:normal;font-size:23px;color:var(--doux)}
.etapes .qui{position:absolute;bottom:40px;font-family:'IBM Plex Mono',monospace;font-size:16px;letter-spacing:.12em;text-transform:uppercase;color:var(--doux)}
.etapes li.actif{background:var(--pale);box-shadow:inset 0 8px 0 var(--marine)}
.etapes li.actif .num{color:var(--action)}
.etapes li.actif b{color:var(--marine)}
.etapes li.actif .qui{color:var(--marine);font-weight:500}

.archi .schema{margin-top:70px}
.schema .noeud rect{fill:#FFFFFF;stroke:var(--marine);stroke-width:1.6;rx:4px}
.schema .noeud.ia rect{fill:#E6E9F7;stroke:#9AA3DD}
.schema .noeud.humain rect{fill:var(--marine)}
.schema .noeud.humain text{fill:#FFFFFF}
.schema .t-titre{font-family:'Instrument Sans',sans-serif;font-weight:600;font-size:28px;fill:var(--marine)}
.schema .t-sous{font-family:'IBM Plex Mono',monospace;font-size:15px;fill:var(--doux)}
.schema .noeud.humain .t-sous{fill:var(--ciel)}
.schema .tiers{fill:none;stroke:#9AA3DD;stroke-dasharray:6 6;stroke-width:1.4}
.schema .t-tiers{font-family:'Instrument Sans',sans-serif;font-size:22px;fill:var(--doux)}
.schema .fort{font-weight:600;fill:var(--marine)}
.schema .fleche{stroke:var(--marine);stroke-width:1.6}.schema .lien{stroke:#9AA3DD;stroke-width:1.4}
.schema .pointe{fill:var(--marine)}
.schema .boucle{stroke:var(--action);stroke-width:2;fill:none}
.schema .t-boucle{font-family:'Instrument Sans',sans-serif;font-size:21px;font-weight:500;fill:var(--action)}
.legende{display:flex;gap:40px;position:absolute;left:120px;bottom:52px;font-size:18px;color:var(--doux)}
.legende li::before{content:"";display:inline-block;width:24px;height:15px;margin-right:12px;vertical-align:-2px;border:1.6px solid var(--marine);border-radius:3px}
.legende .l-ia::before{background:#E6E9F7;border-color:#9AA3DD}.legende .l-humain::before{background:var(--marine)}
.legende .l-tiers::before{border:1.4px dashed #9AA3DD}

.kpi{display:grid;grid-template-columns:repeat(4,1fr);margin-top:110px;border-top:1px solid var(--filet)}
.kpi li{display:flex;flex-direction:column;padding:44px 40px 0;height:480px;position:relative;border-right:1px solid var(--filet)}
.kpi li:first-child{padding-left:0}.kpi li:last-child{border-right:0}
.kpi .valeur{font-weight:600;font-size:140px;letter-spacing:-.05em;line-height:1;color:var(--marine)}
.kpi b{font-weight:500;font-size:26px;line-height:1.3;margin-top:30px;max-width:340px}
.kpi .objectif{position:absolute;bottom:40px;font-family:'IBM Plex Mono',monospace;font-size:17px;letter-spacing:.1em;text-transform:uppercase;color:var(--action);font-weight:500}
.kpi .source{position:absolute;bottom:0;font-size:19px;color:var(--doux)}
"""

# ---------------------------------------------------------------- Modèle 5 : Suisse (noir et blanc, un vert)
SUISSE = """
:root{--encre:#111111;--gris:#8C8C8C;--clair:#C9C9C9;--filet:#E2E2E2;--vert:#0B7A55}
body{font-family:'Geist',sans-serif;color:var(--encre)}
.s{background:#FFFFFF;padding:88px 112px}
.repere{font-family:'Geist Mono',monospace;font-size:18px;letter-spacing:.04em;color:var(--gris);border-top:3px solid var(--encre);padding-top:18px;display:flex;gap:24px}
.repere span{color:var(--encre);font-weight:600}
h2{font-weight:600;font-size:80px;letter-spacing:-.045em;line-height:1;margin-top:40px}
.pagination{font-family:'Geist Mono',monospace;font-size:16px;color:var(--gris);right:112px;bottom:52px}

.titre .repere{position:absolute;left:112px;right:112px;top:88px}
.titre h1{position:absolute;left:104px;bottom:150px;font-weight:700;font-size:270px;letter-spacing:-.06em;line-height:.92}
.titre h1 span{display:block}
.titre h1 span::after{content:"";display:inline-block;width:46px;height:46px;background:var(--vert);margin-left:22px;vertical-align:baseline}
.titre .sous{position:absolute;left:1180px;top:300px;width:640px;font-size:29px;line-height:1.35;letter-spacing:-.01em}
.titre .date{display:block;position:absolute;left:1180px;top:110px;font-family:'Geist Mono',monospace;font-size:18px;color:var(--encre);background:#FFFFFF;padding-left:4px}
.titre .equipe{display:grid;grid-template-columns:1fr 1fr;gap:8px 30px;position:absolute;left:1180px;bottom:150px;width:620px;font-size:21px;color:var(--gris)}

.sommaire .repere{margin-bottom:300px}
.sommaire ol{display:grid;grid-template-columns:repeat(5,1fr);gap:0 28px}
.sommaire li{display:flex;flex-direction:column;gap:30px;color:var(--clair);border-top:3px solid var(--filet);padding-top:28px}
.sommaire .num{font-weight:700;font-size:180px;letter-spacing:-.06em;line-height:.85}
.sommaire .nom{font-weight:600;font-size:38px;letter-spacing:-.02em}
.sommaire li.actif{color:var(--encre);border-top-color:var(--vert)}
.sommaire li.actif .num{color:var(--vert)}
.sommaire .note{position:absolute;left:112px;bottom:88px;width:520px;font-size:19px;line-height:1.5;color:var(--gris)}

.chapeau{font-size:30px;color:#4A4A4A;margin-top:22px;letter-spacing:-.01em}
.etapes{display:grid;grid-template-columns:repeat(4,1fr);gap:0 28px;margin-top:100px}
.etapes li{display:flex;flex-direction:column;gap:14px;border-top:3px solid var(--filet);padding-top:28px;position:relative;height:460px}
.etapes .num{font-weight:700;font-size:160px;letter-spacing:-.06em;line-height:.85;color:var(--filet)}
.etapes b{font-weight:600;font-size:36px;letter-spacing:-.02em;line-height:1.1;margin-top:18px}
.etapes em{font-style:normal;font-size:23px;color:var(--gris)}
.etapes .qui{position:absolute;bottom:0;font-family:'Geist Mono',monospace;font-size:17px;color:var(--gris)}
.etapes li.actif{border-top-color:var(--encre)}
.etapes li.actif .num{color:var(--encre)}
.etapes li.actif .qui{color:var(--vert);font-weight:600}
.etapes li.actif .qui::before{content:"";display:inline-block;width:14px;height:14px;background:var(--vert);margin-right:12px}

.archi .schema{margin-top:64px}
.schema .noeud rect{fill:#FFFFFF;stroke:var(--encre);stroke-width:2}
.schema .noeud.ia rect{fill:#F1F1F1;stroke:#F1F1F1}
.schema .noeud.humain rect{fill:var(--vert);stroke:var(--vert)}
.schema .noeud.humain text{fill:#FFFFFF}
.schema .t-titre{font-family:'Geist',sans-serif;font-weight:600;font-size:28px;fill:var(--encre);letter-spacing:-.02em}
.schema .t-sous{font-family:'Geist Mono',monospace;font-size:15px;fill:var(--gris)}
.schema .noeud.humain .t-sous{fill:#CDEBDF}
.schema .tiers{fill:none;stroke:var(--clair);stroke-dasharray:3 6;stroke-width:2}
.schema .t-tiers{font-family:'Geist',sans-serif;font-size:22px;fill:var(--gris)}
.schema .fort{font-weight:600;fill:var(--encre)}
.schema .fleche{stroke:var(--encre);stroke-width:2}.schema .lien{stroke:var(--clair);stroke-width:2}
.schema .pointe{fill:var(--encre)}
.schema .boucle{stroke:var(--encre);stroke-width:1.6;fill:none;stroke-dasharray:8 6}
.schema .t-boucle{font-family:'Geist Mono',monospace;font-size:16px;fill:var(--encre)}
.legende{display:flex;gap:40px;position:absolute;left:112px;bottom:52px;font-family:'Geist Mono',monospace;font-size:16px;color:var(--gris)}
.legende li::before{content:"";display:inline-block;width:24px;height:15px;margin-right:12px;vertical-align:-2px;border:2px solid var(--encre)}
.legende .l-ia::before{background:#F1F1F1;border-color:#F1F1F1}.legende .l-humain::before{background:var(--vert);border-color:var(--vert)}
.legende .l-tiers::before{border:2px dotted var(--clair)}

.kpi{display:grid;grid-template-columns:repeat(4,1fr);gap:0 28px;margin-top:110px}
.kpi li{display:flex;flex-direction:column;border-top:3px solid var(--encre);padding-top:30px;height:480px;position:relative}
.kpi .valeur{font-weight:700;font-size:156px;letter-spacing:-.065em;line-height:.9}
.kpi b{font-weight:500;font-size:26px;line-height:1.3;margin-top:36px;max-width:360px;letter-spacing:-.01em}
.kpi .objectif{position:absolute;bottom:40px;font-family:'Geist Mono',monospace;font-size:17px;color:var(--vert);font-weight:600}
.kpi .objectif::before{content:"";display:inline-block;width:12px;height:12px;background:var(--vert);margin-right:12px}
.kpi .source{position:absolute;bottom:0;font-size:19px;color:var(--gris)}
"""

# ---------------------------------------------------------------- Modèle 6 : Sapin (blanc, vert sapin, titres à empattements)
SAPIN = """
:root{--encre:#16302D;--sapin:#0F5C5A;--menthe:#E7F1EF;--menthe2:#CFE3DF;--doux:#5E7471;--filet:#DCE6E4}
body{font-family:'Figtree',sans-serif;color:var(--encre)}
.s{background:#FFFFFF;padding:96px 120px}
.repere{font-family:'IBM Plex Mono',monospace;font-size:18px;letter-spacing:.12em;text-transform:uppercase;color:var(--doux)}
.repere span{color:var(--sapin);margin-right:14px}
h2{font-family:'Instrument Serif',serif;font-weight:400;font-size:92px;letter-spacing:-.01em;line-height:1;margin-top:22px}
.pagination{font-family:'IBM Plex Mono',monospace;font-size:16px;color:var(--doux)}

.titre{display:grid;grid-template-columns:1fr 600px;gap:0}
.titre .repere{position:absolute;top:96px;left:120px}
.titre h1{position:absolute;left:112px;bottom:300px;font-family:'Instrument Serif',serif;font-weight:400;font-size:250px;line-height:.86;letter-spacing:-.02em}
.titre h1 span{display:block;font-style:italic;color:var(--sapin)}
.titre .sous{position:absolute;left:120px;bottom:96px;width:1000px;font-size:34px;line-height:1.4;color:var(--doux)}
.titre::before{content:"";position:absolute;right:0;top:0;bottom:0;width:560px;background:var(--menthe)}
.titre .date{display:block;position:absolute;right:60px;top:96px;width:440px;font-family:'IBM Plex Mono',monospace;font-size:16px;letter-spacing:.12em;text-transform:uppercase;color:var(--sapin)}
.titre .equipe{display:flex;flex-direction:column;gap:14px;position:absolute;right:80px;bottom:96px;width:400px;font-size:25px;color:var(--encre)}
.titre .equipe::before{content:"Équipe";font-family:'IBM Plex Mono',monospace;font-size:16px;letter-spacing:.12em;text-transform:uppercase;color:var(--doux);margin-bottom:12px}

.sommaire{display:grid;grid-template-columns:1fr 1fr;align-items:center}
.sommaire .repere{position:absolute;top:96px;left:120px}
.sommaire ol{grid-column:2}
.sommaire li{display:flex;align-items:baseline;gap:36px;padding:18px 0;color:#A9BBB8}
.sommaire .num{font-family:'IBM Plex Mono',monospace;font-size:22px;width:40px}
.sommaire .nom{font-family:'Instrument Serif',serif;font-size:96px;line-height:1}
.sommaire li.actif{color:var(--encre)}
.sommaire li.actif .num{color:var(--sapin)}
.sommaire li.actif .nom{font-style:italic;color:var(--sapin)}
.sommaire::before{content:"02";position:absolute;left:100px;bottom:20px;font-family:'Instrument Serif',serif;font-size:620px;line-height:.8;color:var(--menthe)}
.sommaire .note{position:absolute;right:120px;bottom:96px;width:420px;font-size:18px;line-height:1.5;color:var(--doux)}

.chapeau{font-size:30px;color:var(--doux);margin-top:20px}
.etapes{display:grid;grid-template-columns:repeat(4,1fr);margin-top:90px;position:relative}
.etapes li{display:flex;flex-direction:column;gap:14px;padding:48px 40px;height:460px;position:relative;border-left:1px solid var(--filet)}
.etapes li:first-child{border-left:0;padding-left:0}
.etapes .num{font-family:'Instrument Serif',serif;font-size:130px;line-height:.9;color:var(--menthe2)}
.etapes b{font-family:'Instrument Serif',serif;font-weight:400;font-size:46px;line-height:1.05}
.etapes em{font-style:normal;font-size:23px;color:var(--doux)}
.etapes .qui{position:absolute;bottom:48px;font-family:'IBM Plex Mono',monospace;font-size:16px;letter-spacing:.12em;text-transform:uppercase;color:var(--doux)}
.etapes li.actif{background:var(--menthe);border-radius:18px;border-left-color:transparent}
.etapes li.actif + li{border-left-color:transparent}
.etapes li.actif .num{color:var(--sapin);font-style:italic}
.etapes li.actif .qui{color:var(--sapin);font-weight:500}

.archi .schema{margin-top:64px}
.schema .noeud rect{fill:#FFFFFF;stroke:var(--encre);stroke-width:1.4;rx:14px}
.schema .noeud.ia rect{fill:var(--menthe);stroke:var(--menthe2)}
.schema .noeud.humain rect{fill:var(--sapin);stroke:var(--sapin)}
.schema .noeud.humain text{fill:#FFFFFF}
.schema .t-titre{font-family:'Figtree',sans-serif;font-weight:600;font-size:27px;fill:var(--encre)}
.schema .t-sous{font-family:'IBM Plex Mono',monospace;font-size:15px;fill:var(--doux)}
.schema .noeud.humain .t-sous{fill:var(--menthe2)}
.schema .tiers{fill:none;stroke:var(--menthe2);stroke-dasharray:6 6;stroke-width:1.6;rx:14px}
.schema .t-tiers{font-family:'Figtree',sans-serif;font-size:22px;fill:var(--doux)}
.schema .fort{font-weight:600;fill:var(--encre)}
.schema .fleche{stroke:var(--encre);stroke-width:1.4}.schema .lien{stroke:var(--menthe2);stroke-width:1.6}
.schema .pointe{fill:var(--encre)}
.schema .boucle{stroke:var(--sapin);stroke-width:1.8;fill:none}
.schema .t-boucle{font-family:'Instrument Serif',serif;font-style:italic;font-size:27px;fill:var(--sapin)}
.legende{display:flex;gap:40px;position:absolute;left:120px;bottom:52px;font-size:18px;color:var(--doux)}
.legende li::before{content:"";display:inline-block;width:24px;height:15px;margin-right:12px;vertical-align:-2px;border:1.4px solid var(--encre);border-radius:4px}
.legende .l-ia::before{background:var(--menthe);border-color:var(--menthe2)}.legende .l-humain::before{background:var(--sapin);border-color:var(--sapin)}
.legende .l-tiers::before{border:1.6px dashed var(--menthe2)}

.kpi{display:grid;grid-template-columns:780px 1fr;grid-template-rows:repeat(3,1fr);column-gap:80px;margin-top:70px;height:660px}
.kpi li{display:grid;grid-template-columns:280px 1fr;grid-template-rows:auto auto;column-gap:36px;align-content:center;border-top:1px solid var(--filet)}
.kpi li:first-child{grid-row:1/4;display:flex;flex-direction:column;justify-content:center;background:var(--menthe);border-radius:22px;border:0;padding:56px 64px}
.kpi .valeur{grid-row:1/3;font-family:'Instrument Serif',serif;font-size:130px;line-height:1;color:var(--encre)}
.kpi li:first-child .valeur{font-size:300px;line-height:.85;color:var(--sapin)}
.kpi b{font-weight:600;font-size:25px;line-height:1.3;align-self:end}
.kpi li:first-child b{font-size:34px;margin-top:30px;font-weight:500;max-width:560px;align-self:start}
.kpi .objectif{font-family:'IBM Plex Mono',monospace;font-size:16px;letter-spacing:.1em;text-transform:uppercase;color:var(--sapin);font-weight:500;margin-top:10px}
.kpi li:first-child .objectif{font-size:19px;margin-top:40px}
.kpi .source{display:none}
.kpi li:first-child .source{display:block;font-size:20px;color:var(--doux);margin-top:8px}
"""

MODELES = {"revue": (["editorial"], REVUE), "plan": (["plan"], PLAN), "nuit": (["nuit"], NUIT),
           "marine": (["thales"], MARINE), "suisse": (["suisse"], SUISSE), "sapin": (["sauge"], SAPIN)}

for nom, (polices, css) in MODELES.items():
    liens = "".join(f"<link rel='stylesheet' href='polices/{p}.css'>" for p in polices)
    html = (f"<!doctype html><html lang='fr'><meta charset='utf-8'><title>Modèle {nom}</title>"
            f"{liens}<style>{BASE}{css}"
            "@page{size:1920px 1080px;margin:0}</style><body>" + diapos() + "</body></html>")
    (ICI / f"{nom}.html").write_text(html, encoding="utf-8")
    print(f"{nom}.html")
