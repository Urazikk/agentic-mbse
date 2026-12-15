"""Ajoute à la version PowerPoint les apparitions au clic (fondu) des images « apparition k » : python animer_ppt.py"""
import pathlib
import re
import shutil
import tempfile
import zipfile

ICI = pathlib.Path(__file__).resolve().parent
PPTX = ICI / "Agentic_MBSE_Soutenance_finale.pptx"


def clic(n, spid):
    """Un clic : l'image spid devient visible en fondu (0,3 s). n = premier identifiant libre."""
    cible = f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>'
    return (f'<p:par><p:cTn id="{n}" fill="hold"><p:stCondLst><p:cond delay="indefinite"/></p:stCondLst><p:childTnLst>'
            f'<p:par><p:cTn id="{n + 1}" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>'
            f'<p:par><p:cTn id="{n + 2}" presetID="10" presetClass="entr" presetSubtype="0" fill="hold" nodeType="clickEffect">'
            f'<p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>'
            f'<p:set><p:cBhvr><p:cTn id="{n + 3}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>'
            f'{cible}<p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr>'
            f'<p:to><p:strVal val="visible"/></p:to></p:set>'
            f'<p:animEffect transition="in" filter="fade"><p:cBhvr><p:cTn id="{n + 4}" dur="300"/>{cible}</p:cBhvr></p:animEffect>'
            f'</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par>')


def timing(spids):
    clics = "".join(clic(3 + 5 * i, s) for i, s in enumerate(spids))
    return ('<p:timing><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>'
            '<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>'
            f'{clics}</p:childTnLst></p:cTn>'
            '<p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>'
            '<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst>'
            '</p:seq></p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>')


def animer():
    with tempfile.TemporaryDirectory() as tmp:
        sortie = pathlib.Path(tmp) / "anime.pptx"
        animees = 0
        with zipfile.ZipFile(PPTX) as zin, zipfile.ZipFile(sortie, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                if item.filename.endswith("/"):  # dossiers : refusés par certains services en ligne
                    continue
                donnees = zin.read(item.filename)
                if re.fullmatch(r"ppt/slides/slide\d+\.xml", item.filename):
                    xml = donnees.decode("utf-8")
                    # ordre du document = ordre d'ajout = ordre des apparitions
                    spids = re.findall(r'<p:cNvPr id="(\d+)" name="apparition \d+"', xml)
                    if spids:
                        assert "<p:timing>" not in xml
                        xml = xml.replace("</p:sld>", timing(spids) + "</p:sld>")
                        donnees = xml.encode("utf-8")
                        animees += 1
                zout.writestr(item, donnees)
        shutil.move(sortie, PPTX)
    print(f"{animees} diapositives animées")


animer()
