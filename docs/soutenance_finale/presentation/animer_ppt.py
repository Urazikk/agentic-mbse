"""Ajoute à la version PowerPoint les apparitions au clic : python animer_ppt.py

Les formes nommées « apparition k ... » (fond et textes d'une même étape) apparaissent ensemble, en fondu, au
clic k - 1. Les dossiers du zip sont retirés (refusés par certains services en ligne)."""
import pathlib
import re
import shutil
import tempfile
import zipfile

ICI = pathlib.Path(__file__).resolve().parent
PPTX = ICI / "Agentic_MBSE_Soutenance_finale.pptx"


def effet(n, spid, type_noeud):
    cible = f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>'
    return (f'<p:par><p:cTn id="{n}" presetID="10" presetClass="entr" presetSubtype="0" fill="hold" nodeType="{type_noeud}">'
            f'<p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>'
            f'<p:set><p:cBhvr><p:cTn id="{n + 1}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>'
            f'{cible}<p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr>'
            f'<p:to><p:strVal val="visible"/></p:to></p:set>'
            f'<p:animEffect transition="in" filter="fade"><p:cBhvr><p:cTn id="{n + 2}" dur="300"/>{cible}</p:cBhvr></p:animEffect>'
            f'</p:childTnLst></p:cTn></p:par>')


def timing(clics):
    """clics : liste de listes d'identifiants de formes, une liste par clic."""
    n, corps = 3, []
    for formes in clics:
        effets = []
        tete = n
        n += 2
        for j, spid in enumerate(formes):
            effets.append(effet(n, spid, "clickEffect" if j == 0 else "withEffect"))
            n += 3
        corps.append(f'<p:par><p:cTn id="{tete}" fill="hold"><p:stCondLst><p:cond delay="indefinite"/></p:stCondLst><p:childTnLst>'
                     f'<p:par><p:cTn id="{tete + 1}" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>'
                     f'{"".join(effets)}</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par>')
    return ('<p:timing><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>'
            '<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>'
            f'{"".join(corps)}</p:childTnLst></p:cTn>'
            '<p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>'
            '<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst>'
            '</p:seq></p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>')


def animer():
    with tempfile.TemporaryDirectory() as tmp:
        sortie = pathlib.Path(tmp) / "anime.pptx"
        animees = 0
        with zipfile.ZipFile(PPTX) as zin, zipfile.ZipFile(sortie, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                if item.filename.endswith("/"):
                    continue
                donnees = zin.read(item.filename)
                if re.fullmatch(r"ppt/slides/slide\d+\.xml", item.filename):
                    xml = donnees.decode("utf-8")
                    etapes = {}
                    for spid, k in re.findall(r'<p:cNvPr id="(\d+)" name="apparition (\d+) [^"]*"', xml):
                        etapes.setdefault(int(k), []).append(spid)
                    if etapes:
                        assert "<p:timing>" not in xml
                        xml = xml.replace("</p:sld>", timing([etapes[k] for k in sorted(etapes)]) + "</p:sld>")
                        donnees = xml.encode("utf-8")
                        animees += 1
                zout.writestr(item, donnees)
        shutil.move(sortie, PPTX)
    print(f"{animees} diapositives animées")


animer()
