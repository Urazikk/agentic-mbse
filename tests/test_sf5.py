import hashlib
import json
import pathlib
import pytest
from langgraph.types import Command
from orchestration.faux_llm import REPONSES, depuis_fichier
from orchestration.graphe import construire_graphe
from sf3.etat import EtatSRD, Fonction
from sf5.export_capella import copier_modele, exporter, exporter_en_place, relire

pytest.importorskip("capellambse")
VIDE = pathlib.Path("cas/modeles/vide/empty.aird")
DRONE = json.loads((REPONSES / "drone_s2.json").read_text(encoding="utf-8"))


def etat_drone() -> EtatSRD:
    return EtatSRD.model_validate({"scenario": "S2", "besoin": "drone", **DRONE["SA"][0], **DRONE["EXIGENCES"][1]})


def empreinte(dossier: pathlib.Path) -> str:
    h = hashlib.md5()
    for f in sorted(dossier.iterdir()):
        h.update(f.name.encode()); h.update(f.read_bytes())
    return h.hexdigest()


@pytest.fixture(scope="module")
def export_drone(tmp_path_factory):
    avant = empreinte(VIDE.parent)
    rap = exporter(etat_drone(), VIDE, tmp_path_factory.mktemp("export"))
    return rap, avant


def test_export_relu_sans_erreur(export_drone):
    rap, _ = export_drone
    assert rap.ok, rap.erreurs
    assert rap.crees == 9 + 7 + 2 + 2 + 5 and rap.repris == 0


def test_original_intact(export_drone):
    _, avant = export_drone
    assert empreinte(VIDE.parent) == avant


def test_xml_valide_et_viewpoint_exigences(export_drone):
    rap, _ = export_drone
    copie = pathlib.Path(rap.modele)
    capella = copie.with_suffix(".capella").read_text(encoding="utf-8")
    assert '"ns0:' not in capella   # xsi:type invalide produit par capellambse sur certains append
    assert capella.count('xsi:type="org.polarsys.capella.core.data.ctx:SystemFunction"') == 1 + 9
    assert "org.polarsys.capella.vp.requirements" in copie.with_suffix(".afm").read_text(encoding="utf-8")


def test_relire_detecte_mauvaise_couche(export_drone):
    import capellambse
    rap, _ = export_drone
    m = capellambse.MelodyModel(rap.modele)
    fonction_la = m.la.root_function.uuid
    erreurs = relire(EtatSRD(scenario="S2"), pathlib.Path(rap.modele), {"FCT-001": fonction_la})
    assert erreurs and "au lieu de la SA" in erreurs[0]


def test_reprise_s3_sans_doublon(export_drone, tmp_path):
    rap, _ = export_drone
    srd = etat_drone()
    for e in [*srd.capacites, *srd.fonctions, *srd.echanges, *srd.chaines, *srd.exigences]:
        e.uuid_capella = rap.uuids[e.id]
    rap2 = exporter(srd, rap.modele, tmp_path)
    assert rap2.ok and rap2.crees == 0 and rap2.repris == rap.crees
    capella = pathlib.Path(rap2.modele).with_suffix(".capella").read_text(encoding="utf-8")
    assert capella.count("CapellaIncomingRelation") == len(srd.liens)


def test_reprise_complete_capacite_et_chaine(export_drone, tmp_path):
    rap, _ = export_drone
    srd = etat_drone()
    for e in [*srd.capacites, *srd.fonctions, *srd.echanges, *srd.chaines, *srd.exigences]:
        e.uuid_capella = rap.uuids[e.id]
    srd.fonctions.append(Fonction(id="FCT-010", nom="Enregistrer la mission"))
    srd.capacites[0].fonctions.append("FCT-010")
    srd.chaines[0].fonctions.append("FCT-010")
    rap2 = exporter(srd, rap.modele, tmp_path)
    assert rap2.ok, rap2.erreurs
    assert rap2.crees == 1


def test_copie_refusee_dans_l_original(tmp_path):
    projet = tmp_path / "projet"
    projet.mkdir()
    (projet / "m.aird").write_text("", encoding="utf-8")
    with pytest.raises(ValueError):
        copier_modele(projet / "m.aird", projet)


def test_graphe_avec_export_capella(tmp_path):
    g = construire_graphe(depuis_fichier(REPONSES / "drone_s2.json"), tmp_path / "sortie", modele=VIDE)
    config = {"configurable": {"thread_id": "t"}}
    g.invoke({"cas": {"scenario": "S2", "besoin": "drone", "exigences_fournies": ["x"]}}, config)
    res = g.invoke(Command(resume={"verdict": "accord"}), config)
    assert res["statut"] == "exporte"
    assert any(f.endswith("drone_sortie.aird") for f in res["fichiers"])   # nom tiré du besoin et du run
    etat = json.loads((tmp_path / "sortie" / "etat_approuve.json").read_text(encoding="utf-8"))
    assert all(f["uuid_capella"] for f in etat["fonctions"] + etat["exigences"])


def etat_avec_contraintes() -> EtatSRD:
    e = etat_drone()
    fct = next(f.id for f in e.fonctions if f.allouee_a == "Systeme")
    contraintes = [
        {"id": "CTR-001", "nom": "Fiabilité", "texte": "Taux de panne < 1e-5 par heure.", "origine": "REQ-001",
         "elements": ["Systeme"]},
        {"id": "CTR-002", "nom": "Délai", "texte": "Réponse en moins de 2 s.", "elements": [fct, e.capacites[0].id]}]
    return EtatSRD.model_validate({**e.model_dump(), "contraintes": contraintes})


def test_contraintes_ecrites_et_relues(tmp_path):
    import capellambse
    rap = exporter(etat_avec_contraintes(), VIDE, tmp_path)
    assert rap.ok, rap.erreurs
    m = capellambse.MelodyModel(rap.modele)
    ct = m.by_uuid(rap.uuids["CTR-001"])
    assert ct.name == "Fiabilité" and "1e-5" in ct.description
    assert [e.uuid for e in ct.constrained_elements] == [m.sa.root_component.uuid]
    assert len(m.by_uuid(rap.uuids["CTR-002"]).constrained_elements) == 2
    from sf5.verification import verifier
    assert verifier(rap.modele, VIDE) == []   # contraintes sans défaut de réouverture


def test_import_direct_sauvegarde_puis_ecrit(tmp_path):
    import shutil
    projet = tmp_path / "ingenieur" / "vide"
    shutil.copytree(VIDE.parent, projet)
    avant = empreinte(projet)
    rap = exporter_en_place(etat_avec_contraintes(), projet / VIDE.name, tmp_path / "sortie")
    assert rap.ok, rap.erreurs
    assert pathlib.Path(rap.modele) == (projet / VIDE.name).resolve()
    assert empreinte(projet) != avant and empreinte(pathlib.Path(rap.sauvegarde)) == avant


def test_import_direct_refuse_sur_modele_du_depot(tmp_path):
    with pytest.raises(ValueError, match="référence du dépôt"):
        exporter_en_place(etat_drone(), VIDE, tmp_path)


def test_graphe_import_direct(tmp_path):
    import shutil
    projet = tmp_path / "ingenieur" / "vide"
    shutil.copytree(VIDE.parent, projet)
    g = construire_graphe(depuis_fichier(REPONSES / "drone_s2.json"), tmp_path / "sortie",
                          modele=projet / VIDE.name, en_place=True)
    config = {"configurable": {"thread_id": "t"}}
    avant = empreinte(projet)
    g.invoke({"cas": {"scenario": "S2", "besoin": "drone", "exigences_fournies": ["x"]}}, config)
    assert empreinte(projet) == avant and not (tmp_path / "sortie").exists()   # rien sans accord
    res = g.invoke(Command(resume={"verdict": "accord"}), config)
    assert res["statut"] == "exporte"
    assert len(list((tmp_path / "sortie").glob("sauvegarde_vide_*"))) == 1
    assert any("import direct" in l for l in res["journal"])
    # marche à suivre dans Capella, aussi affichée par run.py (recette du 22/11 : rien ne la donnait)
    assert any("F5" in l and "sans enregistrer l'ancienne session" in l for l in res["journal"])


def test_import_direct_relecture_ko_sans_marche_a_suivre(tmp_path, monkeypatch):
    """Relecture KO après un import direct : pas de « F5 ... puis Validate Model » parmi les étapes ratées, mais le
    projet modifié et la sauvegarde à recopier."""
    from orchestration import noeuds
    from sf3.etat import Decision
    from sf5 import export_capella
    rap = export_capella.RapportExport(modele=str(tmp_path / "p.aird"), erreurs=["FCT-001 absente"],
                                       sauvegarde=str(tmp_path / "sauvegarde_p"))
    monkeypatch.setattr(export_capella, "exporter_en_place", lambda *a, **kw: rap)
    srd = etat_drone().model_copy(update={"decisions": [Decision(iteration=1, verdict="accord")]})
    res = noeuds.export({"etat": srd.model_dump(mode="json"), "journal": []}, tmp_path, modele=VIDE, en_place=True)
    assert res["statut"] == "export_incomplet"
    assert noeuds.APRES_IMPORT_DIRECT not in res["journal"]
    assert any("relecture KO" in l and str(tmp_path / "sauvegarde_p") in l for l in res["journal"])


# Étape 3 : la copie exportée peut-elle se rouvrir dans Capella ? (sf5/verification.py)
def _copie_a_abimer(export_drone, tmp_path) -> pathlib.Path:
    import shutil
    rap, _ = export_drone
    src = pathlib.Path(rap.modele).parent
    shutil.copytree(src, tmp_path / "copie")
    return tmp_path / "copie" / pathlib.Path(rap.modele).name


def test_copie_exportee_verifiee(export_drone):
    from sf5.verification import verifier
    rap, _ = export_drone
    assert verifier(rap.modele, VIDE) == []


@pytest.mark.parametrize("abimer, attendu", [
    (lambda c: c.replace(' target="#', ' target="#inconnu #', 1), "élément inexistant #inconnu"),
    (lambda c: c.replace('xmlns:CapellaRequirements=', 'xmlns:AutrePrefixe=', 1), "préfixe « CapellaRequirements »"),
    (lambda c: c[:-40], "XML mal formé"),
])
def test_defauts_de_copie_detectes(export_drone, tmp_path, abimer, attendu):
    """Chaque défaut qui empêcherait Capella de rouvrir la copie est signalé."""
    from sf5.verification import verifier
    aird = _copie_a_abimer(export_drone, tmp_path)
    capella = aird.with_suffix(".capella")
    capella.write_text(abimer(capella.read_text(encoding="utf-8")), encoding="utf-8")
    assert any(attendu in p for p in verifier(aird)), verifier(aird)


def test_viewpoint_exigences_manquant_et_couche_la_ajoutee(export_drone, tmp_path):
    from sf5.verification import verifier
    aird = _copie_a_abimer(export_drone, tmp_path)
    afm = aird.with_suffix(".afm")
    afm.write_text(afm.read_text(encoding="utf-8").replace("org.polarsys.capella.vp.requirements", "autre"),
                   encoding="utf-8")
    capella = aird.with_suffix(".capella")
    texte = capella.read_text(encoding="utf-8")
    capella.write_text(texte.replace('xsi:type="org.polarsys.capella.core.data.la:',
                                     'xsi:type="org.polarsys.capella.core.data.la:', 1).replace(
        "</ownedFunctions>", '<ownedFunctions xsi:type="org.polarsys.capella.core.data.la:LogicalFunction" '
        'id="ajout-la" name="Intrus"/></ownedFunctions>', 1), encoding="utf-8")
    problemes = verifier(aird, VIDE)
    assert any("viewpoint org.polarsys.capella.vp.requirements" in p for p in problemes)
    assert any("éléments OA, LA ou PA" in p for p in problemes)


def test_copie_nom_de_projet_unique(export_drone):
    """Chaque copie porte un nom de projet distinct pour pouvoir être importée dans Capella à côté des autres."""
    rap, _ = export_drone
    projet = (pathlib.Path(rap.modele).parent / ".project").read_text(encoding="utf-8")
    assert "<name>empty</name>" not in projet and "<name>vide_" in projet
    assert "<name>empty</name>" in (VIDE.parent / ".project").read_text(encoding="utf-8")   # original intact


def test_projet_absent_detecte(export_drone, tmp_path):
    from sf5.verification import verifier
    aird = _copie_a_abimer(export_drone, tmp_path)
    (aird.parent / ".project").unlink()
    assert any("pas de fichier .project" in p for p in verifier(aird))


def test_vue_hors_capella_public_retiree(export_drone):
    """Le modèle vide référence le plugin Thales « Diagram Styler », absent du Capella public : Capella refuse
    alors d'ouvrir le modèle (« Some extensions are missing »). La copie ne doit plus le référencer."""
    from sf5.verification import verifier
    rap, _ = export_drone
    aird = pathlib.Path(rap.modele).read_text(encoding="utf-8")
    assert "diagramstyler" not in aird
    assert "_1ripwEhgEe2YzOKfCD79vw" not in aird   # uid de la vue retirée, aussi ôté de selectedViews
    assert "diagramstyler" in VIDE.read_text(encoding="utf-8")   # original intact
    assert any("com.thalesgroup.mde.capella.diagramstyler" in p for p in verifier(VIDE))


def test_vue_selectionnee_inexistante_detectee(export_drone, tmp_path):
    """Une vue listée dans selectedViews sans ownedViews correspondante fait échouer la migration Capella
    (IllegalValueException: Value 'null' is not legal)."""
    from sf5.verification import verifier
    aird = _copie_a_abimer(export_drone, tmp_path)
    texte = aird.read_text(encoding="utf-8")
    aird.write_text(texte.replace('selectedViews="', 'selectedViews="_vue_absente ', 1), encoding="utf-8")
    assert any("_vue_absente" in p for p in verifier(aird))


def test_aller_retour_export_extraction(tmp_path):
    """S3 sur une copie exportée : l'extracteur rend le texte brut (Capella stocke du HTML : « < » devient « &lt; »)
    et les contraintes, avec leur exigence d'origine et leurs éléments contraints."""
    from cas.extracteur import extraire
    e = etat_avec_contraintes()
    e.exigences[0].texte = 'Le système doit répondre en < 2 s & sans "erreur".'
    rap = exporter(e, VIDE, tmp_path)
    assert rap.ok, rap.erreurs
    x = extraire(rap.modele)
    assert {r.texte for r in x.exigences} == {r.texte for r in e.exigences}
    def liens(s):   # par texte d'exigence et nom de fonction : l'extracteur renumérote les identifiants
        req, fonctions = {r.id: r.texte for r in s.exigences}, {f.id: f.nom for f in s.fonctions}
        return {(req[l.exigence], fonctions[l.fonction]) for l in s.liens}
    assert liens(x) == liens(e)
    fct = {f.id: f.nom for f in x.fonctions}
    ct = {c.uuid_capella: c for c in x.contraintes}
    ct1, ct2 = ct[rap.uuids["CTR-001"]], ct[rap.uuids["CTR-002"]]
    assert (ct1.nom, ct1.texte, ct1.origine, ct1.elements) == ("Fiabilité", "Taux de panne < 1e-5 par heure.",
                                                               "REQ-001", ["Systeme"])
    assert ct2.origine is None and len(ct2.elements) == 2
    assert {fct.get(el) for el in ct2.elements} >= {next(f.nom for f in e.fonctions if f.allouee_a == "Systeme")}


def test_import_direct_interrompu_restaure_le_projet(tmp_path, monkeypatch):
    """Échec pendant l'écriture (fichier verrouillé, erreur capellambse) : projet remis à l'identique, état approuvé
    tout de même enregistré par le nœud d'export."""
    import shutil
    import sf5.export_capella as ec
    projet = tmp_path / "ingenieur" / "vide"
    shutil.copytree(VIDE.parent, projet)
    avant = empreinte(projet)

    def ecrire_puis_echouer(srd, aird, titre=None):
        ec.activer_viewpoints_exigences(aird)   # le .afm est déjà modifié quand l'erreur survient
        raise PermissionError("fichier verrouillé")
    monkeypatch.setattr(ec, "ecrire", ecrire_puis_echouer)
    with pytest.raises(PermissionError):
        exporter_en_place(etat_drone(), projet / VIDE.name, tmp_path / "sortie")
    assert empreinte(projet) == avant

    g = construire_graphe(depuis_fichier(REPONSES / "drone_s2.json"), tmp_path / "sortie2",
                          modele=projet / VIDE.name, en_place=True)
    config = {"configurable": {"thread_id": "t"}}
    g.invoke({"cas": {"scenario": "S2", "besoin": "drone", "exigences_fournies": ["x"]}}, config)
    res = g.invoke(Command(resume={"verdict": "accord"}), config)
    assert res["statut"] == "export_incomplet" and empreinte(projet) == avant
    assert any("PermissionError : fichier verrouillé" in l for l in res["journal"])
    assert (tmp_path / "sortie2" / "etat_approuve.json").is_file()


def modele_nom_accentue(tmp_path) -> pathlib.Path:
    """Modèle vide renommé « Modèle de vol » : Capella référence alors ses fichiers encodés en URL dans le .aird
    (« Mod%C3%A8le%20de%20vol.capella »), comme le modèle IFE (« In-Flight%20Entertainment%20System »)."""
    from urllib.parse import quote
    import shutil
    dossier = tmp_path / "projet accentué"
    shutil.copytree(VIDE.parent, dossier)
    for f in list(dossier.iterdir()):
        if f.name.startswith("empty."):
            f.rename(dossier / ("Modèle de vol" + f.name[len("empty"):]))
    aird = dossier / "Modèle de vol.aird"
    texte = aird.read_text(encoding="utf-8")
    for ext in (".capella", ".afm"):
        texte = texte.replace("empty" + ext, quote("Modèle de vol" + ext))
    aird.write_text(texte, encoding="utf-8")
    return aird


def test_copie_d_un_modele_au_nom_encode(tmp_path):
    """Bloquant relevé par l'audit : les fichiers étaient renommés mais le .aird gardait les anciens noms encodés,
    la copie devenait illisible (FileNotFoundError) pour tout modèle au nom avec espace ou accent."""
    import capellambse
    from sf5.verification import verifier
    aird = modele_nom_accentue(tmp_path)
    capellambse.MelodyModel(str(aird))   # le modèle de test lui-même est lisible
    rap = exporter(etat_drone(), aird, tmp_path / "sortie", nom="drone_test")
    assert rap.ok, rap.erreurs
    assert pathlib.Path(rap.modele).name == "drone_test.aird"
    assert verifier(rap.modele, aird) == []   # ressources sémantiques décodées avant comparaison


def test_reprise_s3_decomposition_rebranchement_et_chaine(tmp_path):
    """S3 sur une copie exportée : l'agent décompose une fonction feuille importée, rebranche un de ses échanges
    sur une sous-fonction (correction ECHANGE_FONCTION_MERE) et rattache une chaîne importée à une autre capacité.
    Avant, rien de cela n'était écrit : fonction mère encore allouée (DWF_DC_09), échange sur la mère."""
    import capellambse
    from cas.extracteur import extraire
    premier = exporter(etat_drone(), VIDE, tmp_path / "1")
    x = extraire(premier.modele)
    systeme = {f.id for f in x.fonctions if f.allouee_a == "Systeme"}
    echange = next(e for e in x.echanges if e.cible_fct in systeme)
    mere = echange.cible_fct
    x.fonctions += [Fonction(id="FCT-101", nom="Recevoir la consigne", parent=mere),
                    Fonction(id="FCT-102", nom="Appliquer la consigne", parent=mere)]
    echange.cible_fct = "FCT-101"
    chaine = x.chaines[0]
    autre = next(c for c in x.capacites if c.id != chaine.capacite)
    chaine.capacite = autre.id
    rap = exporter(x, premier.modele, tmp_path / "2")
    assert rap.ok, rap.erreurs
    m = capellambse.MelodyModel(rap.modele)
    alloues = {f.uuid for f in m.sa.root_component.allocated_functions}
    uid = {f.id: f.uuid_capella for f in x.fonctions} | rap.uuids
    assert uid[mere] not in alloues and {rap.uuids["FCT-101"], rap.uuids["FCT-102"]} <= alloues
    assert m.by_uuid(echange.uuid_capella).target.parent.uuid == rap.uuids["FCT-101"]
    assert chaine.uuid_capella in {c.uuid for c in m.by_uuid(autre.uuid_capella).involved_chains}
    from sf5.verification import verifier
    assert verifier(rap.modele, VIDE) == []


def test_reprise_sans_nouvelle_exigence_n_ajoute_pas_de_module(export_drone, tmp_path):
    """S3 où toutes les exigences et tous les liens viennent du modèle : aucun module ni dossier de types vide
    n'est ajouté au modèle de l'ingénieur."""
    import capellambse
    from cas.extracteur import extraire
    rap, _ = export_drone
    source = copier_modele(pathlib.Path(rap.modele), tmp_path / "source")
    avant = capellambse.MelodyModel(str(source))
    avant.sa.requirement_modules[0].long_name = "Exigences de l'ingénieur"   # module qui n'est pas le nôtre
    avant.save()
    modules, types = len(avant.sa.requirement_modules), len(avant.sa.requirement_types_folders)
    x = extraire(str(source))
    rap2 = exporter(x, source, tmp_path / "sortie")
    assert rap2.ok, rap2.erreurs
    apres = capellambse.MelodyModel(rap2.modele)
    assert (len(apres.sa.requirement_modules), len(apres.sa.requirement_types_folders)) == (modules, types)


def test_import_direct_refuse_quelle_que_soit_la_casse(tmp_path, monkeypatch):
    """Sur un système insensible à la casse, « CAS/modeles/... » désigne un modèle du dépôt : refusé aussi."""
    import sf5.export_capella as ec
    monkeypatch.setattr(ec.os.path, "samefile", lambda a, b: pathlib.Path(a).name.lower() == "cas")
    projet = tmp_path / "CAS" / "vide"
    import shutil
    shutil.copytree(VIDE.parent, projet)
    with pytest.raises(ValueError, match="référence du dépôt"):
        exporter_en_place(etat_drone(), projet / VIDE.name, tmp_path / "sortie")


def test_extraction_garde_les_identifiants_d_exigence_et_de_contrainte(tmp_path):
    """Les ID écrits par SF5 (identifier d'une exigence, résumé d'une contrainte) sont repris à l'extraction, même
    non consécutifs : l'état approuvé d'un run précédent reste lisible face au modèle en S3."""
    from cas.extracteur import extraire
    texte = etat_avec_contraintes().model_dump_json().replace('"REQ-00', '"REQ-01').replace('"CTR-002"', '"CTR-007"')
    e = EtatSRD.model_validate_json(texte)
    rap = exporter(e, VIDE, tmp_path)
    assert rap.ok, rap.erreurs
    x = extraire(rap.modele)
    assert {r.id for r in x.exigences} == {r.id for r in e.exigences}
    assert {c.id for c in x.contraintes} == {"CTR-001", "CTR-007"}
    assert {l.exigence for l in x.liens} == {l.exigence for l in e.liens}


def test_projet_nomme_d_apres_le_titre_de_l_agent_sa(tmp_path):
    """Demande dictée (« Je souhaite qu'on fasse... ») : le projet prend le titre proposé par l'agent SA."""
    import capellambse
    reponses = json.loads(json.dumps(DRONE))
    reponses["SA"][0]["titre"] = "Drone d'inspection de lignes"
    fichier = tmp_path / "reponses.json"
    fichier.write_text(json.dumps(reponses, ensure_ascii=False), encoding="utf-8")
    g = construire_graphe(depuis_fichier(fichier), tmp_path / "run1", modele=VIDE)
    config = {"configurable": {"thread_id": "t"}}
    g.invoke({"cas": {"scenario": "S2", "besoin": "Je souhaite qu'on fasse un truc pour les lignes",
                      "exigences_fournies": ["x"]}}, config)
    res = g.invoke(Command(resume={"verdict": "accord"}), config)
    aird = next(f for f in res["fichiers"] if f.endswith(".aird"))
    assert pathlib.Path(aird).name == "drone_inspection_lignes_run1.aird"
    assert capellambse.MelodyModel(aird).project.model_root.name == "Drone d'inspection de lignes"


def test_chaines_construites_par_leurs_echanges_et_capacites_impliquant_acteurs(export_drone):
    """Cadrage du tuteur : une chaîne appelle fonctions et échanges (DWF_DF_03) ; le Système et les acteurs qui
    réalisent une capacité y sont impliqués (DCOV_07, DWF_CA_08)."""
    import capellambse
    rap, _ = export_drone
    m = capellambse.MelodyModel(rap.modele)
    inspection = m.by_uuid(rap.uuids["CHN-001"])
    assert [x.uuid for x in inspection.involved_links] == [rap.uuids[x] for x in ("EXC-001", "EXC-007", "EXC-004")]
    impliques = {c.id: {x.name for x in m.by_uuid(rap.uuids[c.id]).involved_components}
                 for c in etat_drone().capacites}
    assert impliques == {"CAP-001": {"System", "Opérateur"}, "CAP-002": {"System"}}


def test_relire_detecte_echange_de_chaine_et_acteur_absents(export_drone):
    rap, _ = export_drone
    e = etat_drone()
    e.chaines[1].echanges.append("EXC-006")             # non écrit dans la chaîne de la copie
    e.fonctions[7].allouee_a = "Opérateur"              # FCT-008 : l'Opérateur n'est pas impliqué dans CAP-002
    erreurs = relire(e, pathlib.Path(rap.modele), rap.uuids)
    assert "CHN-002 n'implique pas l'échange EXC-006" in erreurs and "CAP-002 n'implique pas Opérateur" in erreurs


def test_aller_retour_des_echanges_de_chaine(export_drone):
    from cas.extracteur import extraire
    rap, _ = export_drone
    x = extraire(rap.modele)
    nom = {e.id: e.nom for e in x.echanges}
    assert {ch.nom: [nom[i] for i in ch.echanges] for ch in x.chaines} == {
        "Inspection": ["Plan de mission", "Point d'inspection atteint", "Flux vidéo"],
        "Retour de sécurité": ["Niveau batterie"]}
