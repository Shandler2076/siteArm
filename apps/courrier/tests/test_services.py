import datetime
from zoneinfo import ZoneInfo

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.bureaux.perimetre import Niveau, Unite
from apps.courrier import services as s
from apps.courrier.models import Courrier, Destinataire, Etat, MotClavier, SignatureDeposee
from apps.courrier.tests.conftest import image_signature
from apps.journal.models import EntreeJournal
from apps.notifications.models import Notification

NATIONAL = Unite(Niveau.NATIONAL, None)


def _p1(bn):
    return Unite(Niveau.PAROISSE, bn["P1"])


def _preparer(bn, **kw):
    params = dict(
        unite=NATIONAL,
        nature="lettre",
        objet="Préparatifs de la Nativité",
        texte="Chers frères,\nNous vous informons…",
        bureaux=[f"paroisse-{bn['P1'].pk}"],
        par=bn["sn"].compte,
    )
    params.update(kw)
    return s.preparer(**params)


def _signer(compte):
    """Dépose la signature si le compte n'en a pas (la changer demande le mot de passe)."""
    if s.signature_active(compte) is None:
        s.deposer_signature(compte, image_signature())


# --- Envoi différé ------------------------------------------------------------------------------
def test_planifier_envoi_hors_perimetre_refuse(bn):
    c = _preparer(bn)
    quand = timezone.make_aware(
        datetime.datetime(2026, 12, 20, 10),
        timezone=ZoneInfo("Africa/Porto-Novo"),
    )
    with pytest.raises(s.CourrierRefuse, match="préparer"):
        s.planifier_envoi(c, quand=quand, par=bn["chef_p1"].compte)


def test_planifier_envoi_rejette_passe_et_conserve_timezone(bn, monkeypatch):
    c = _preparer(bn)
    maintenant = timezone.make_aware(
        datetime.datetime(2026, 12, 12, 9),
        timezone=ZoneInfo("Africa/Porto-Novo"),
    )
    monkeypatch.setattr("django.utils.timezone.now", lambda: maintenant)
    quand = timezone.make_aware(
        datetime.datetime(2026, 12, 12, 8),
        timezone=ZoneInfo("Africa/Porto-Novo"),
    )
    with pytest.raises(s.CourrierRefuse, match="future"):
        s.planifier_envoi(c, quand=quand, par=bn["sn"].compte)

    quand = timezone.make_aware(
        datetime.datetime(2026, 12, 20, 10),
        timezone=ZoneInfo("Africa/Porto-Novo"),
    )
    c = s.planifier_envoi(c, quand=quand, par=bn["sn"].compte)
    c.refresh_from_db()
    local = timezone.localtime(c.date_envoi_programmee)
    assert local.strftime("%Y-%m-%d %H:%M") == "2026-12-20 10:00"
    assert c.programme_par_id == bn["sn"].compte.pk


def test_correction_avant_echeance_conserve_le_programme(bn):
    c = _preparer(bn)
    quand = timezone.now() + datetime.timedelta(days=2)
    c = s.planifier_envoi(c, quand=quand, par=bn["sn"].compte)
    s.mettre_en_correction(c, par=bn["sn"].compte)
    c = s.modifier(
        c,
        objet="Objet corrigé",
        texte="Texte corrigé",
        lieu="Cotonou",
        adresse="À\nMonsieur le destinataire",
        par=bn["sn"].compte,
    )
    c.refresh_from_db()
    assert c.objet == "Objet corrigé"
    assert c.texte == "Texte corrigé"
    assert c.date_envoi_programmee is not None


def test_envoi_programme_envoie_la_derniere_version_sans_repetition(bn, monkeypatch):
    c = _preparer(bn)
    _signer(bn["president"].compte)
    echeance = timezone.now() + datetime.timedelta(minutes=1)
    c = s.planifier_envoi(c, quand=echeance, par=bn["sn"].compte)
    s.mettre_en_correction(c, par=bn["sn"].compte)
    c = s.modifier(
        c,
        objet="Dernier objet",
        texte="Dernier texte",
        lieu="Cotonou",
        adresse="À\nMonsieur le destinataire",
        par=bn["sn"].compte,
    )
    s.soumettre_a_la_signature(c, par=bn["sn"].compte)
    c.refresh_from_db()
    apres_echeance = echeance + datetime.timedelta(seconds=1)
    monkeypatch.setattr("django.utils.timezone.now", lambda: apres_echeance)
    n = s.executer_envois_programmes()
    c.refresh_from_db()
    assert n == 1
    assert c.etat == Etat.ENVOYE
    assert c.objet == "Dernier objet"
    assert c.date_envoi is not None
    assert s.executer_envois_programmes() == 0


def test_envoi_programme_bloque_si_courrier_en_correction(bn, monkeypatch):
    c = _preparer(bn)
    _signer(bn["president"].compte)
    echeance = timezone.now() + datetime.timedelta(minutes=1)
    c = s.planifier_envoi(c, quand=echeance, par=bn["sn"].compte)
    s.mettre_en_correction(c, par=bn["sn"].compte)
    c.refresh_from_db()
    apres_echeance = echeance + datetime.timedelta(seconds=1)
    monkeypatch.setattr("django.utils.timezone.now", lambda: apres_echeance)
    assert s.executer_envois_programmes() == 0
    c.refresh_from_db()
    assert c.etat == Etat.A_CORRIGER
    assert c.date_envoi is None


def test_envoi_programme_sans_signature_reste_en_attente(bn, monkeypatch):
    c = _preparer(bn)
    echeance = timezone.now() + datetime.timedelta(minutes=1)
    c = s.planifier_envoi(c, quand=echeance, par=bn["sn"].compte)
    apres_echeance = echeance + datetime.timedelta(seconds=1)
    monkeypatch.setattr("django.utils.timezone.now", lambda: apres_echeance)
    assert s.executer_envois_programmes() == 0
    c.refresh_from_db()
    assert c.etat == Etat.A_SIGNER
    assert c.date_envoi is None
    assert c.date_envoi_programmee == echeance


def test_annuler_programmation(bn):
    c = _preparer(bn)
    quand = timezone.now() + datetime.timedelta(days=2)
    c = s.planifier_envoi(c, quand=quand, par=bn["sn"].compte)
    c = s.annuler_programmation(c, par=bn["sn"].compte)
    assert c.date_envoi_programmee is None
    assert c.programme_par is None


# --- Numéro d'ordre ------------------------------------------------------------------------------
def test_numero_complet_national_et_local(bn):
    assert s.numero_complet(NATIONAL, 12, 2026) == "012-2026/CCOSECS-CNC/AS/BNC/SN"
    bn["P1"].nom = "Gboa"
    assert s.numero_complet(_p1(bn), 7, 2026) == "007-2026/CCOSECS-CNC/AS/UP-GBOA/S"
    circuit = Unite(Niveau.CIRCUIT, bn["Ekpe A"])
    assert s.numero_complet(circuit, 1, 2026) == "001-2026/CCOSECS-CNC/AS/SC-EKPE-A/S"
    region = Unite(Niveau.REGION, bn["WEME"])
    assert s.numero_complet(region, 3, 2026).endswith("/AS/BRC-WEME/S")


def test_numero_propose_suit_chaque_bureau_et_repart_chaque_annee(bn):
    assert s.proposer_numero(NATIONAL, 2026) == 1
    c = _preparer(bn)
    assert c.numero_ordre == 1
    _signer(bn["president"].compte)
    s.valider(c, par=bn["president"].compte)
    assert s.proposer_numero(NATIONAL, 2026) == 2
    assert s.proposer_numero(NATIONAL, 2027) == 1
    assert s.proposer_numero(_p1(bn), 2026) == 1  # suite propre au bureau


def test_preparer_exige_un_destinataire_et_un_texte(bn):
    with pytest.raises(s.CourrierRefuse, match="destinataire"):
        _preparer(bn, bureaux=[])
    with pytest.raises(s.CourrierRefuse, match="texte"):
        _preparer(bn, texte="  ")


def test_niveaux_entiers_et_tous_les_bureaux(bn):
    c = _preparer(bn, nature="communique", bureaux=[], niveaux=["region", "circuit", "paroisse"])
    assert c.destinataires.count() == 2 + 3 + 4
    assert c.etat == Etat.A_SIGNER


def test_bureau_local_ecrit_au_bn_et_plus_bas_seulement(bn):
    chef = bn["chef"].compte  # Chef de Section de Circuit Ekpe A
    circuit = Unite(Niveau.CIRCUIT, bn["Ekpe A"])
    c = s.preparer(
        unite=circuit,
        nature="lettre",
        objet="Rapport",
        texte="Texte",
        bureaux=["national", f"paroisse-{bn['P1'].pk}"],
        par=chef,
    )
    assert {d.unite_cle for d in c.destinataires.all()} == {"national", f"paroisse-{bn['P1'].pk}"}
    for interdit in (f"paroisse-{bn['P3'].pk}", f"region-{bn['HOULENOU'].pk}"):
        with pytest.raises(s.CourrierRefuse):
            s.preparer(
                unite=circuit, nature="lettre", objet="o", texte="t", bureaux=[interdit], par=chef
            )
    # Membres : seulement ceux du périmètre du bureau.
    with pytest.raises(s.CourrierRefuse):
        s.preparer(
            unite=circuit, nature="lettre", objet="o", texte="t", membres=[bn["m4"]], par=chef
        )


def test_preparer_reserve_aux_bureaux_du_compte(bn):
    with pytest.raises(s.CourrierRefuse):
        _preparer(bn, par=bn["m1"].compte)
    with pytest.raises(s.CourrierRefuse):
        _preparer(bn, unite=_p1(bn), par=bn["chef"].compte)


def test_import_exige_un_fichier_valide(bn):
    with pytest.raises(s.CourrierRefuse, match="fichier"):
        _preparer(bn, mode="importe", texte="")
    faux = SimpleUploadedFile("lettre.pdf", b"pas un pdf", content_type="application/pdf")
    with pytest.raises(s.CourrierRefuse, match="Format"):
        _preparer(bn, mode="importe", texte="", fichier=faux)
    from apps.courrier.tests.test_vues import _un_pdf

    vrai = SimpleUploadedFile("lettre.pdf", _un_pdf(), content_type="application/pdf")
    c = _preparer(bn, mode="importe", texte="", fichier=vrai)
    assert c.fichier.name.endswith(".pdf")


# --- Signature et validation ---------------------------------------------------------------------
def test_signature_deposee_par_un_signataire_seulement(bn):
    with pytest.raises(s.CourrierRefuse):
        s.deposer_signature(bn["m1"].compte, image_signature())
    pres = bn["president"].compte
    pres.set_password("MotDePasse!2026")
    pres.save()
    s.deposer_signature(pres, image_signature())
    s.deposer_signature(pres, image_signature(), mot_de_passe="MotDePasse!2026")  # remplacement
    sigs = SignatureDeposee.objects.filter(compte=pres)
    assert sigs.count() == 2 and sigs.filter(active=True).count() == 1
    assert EntreeJournal.objects.filter(action="signature_deposee").count() == 2


def test_validation_par_le_president_avec_sa_signature(bn):
    c = _preparer(bn)
    pres = bn["president"].compte
    with pytest.raises(s.CourrierRefuse, match="signature"):
        s.valider(c, par=pres)  # pas encore de signature déposée
    _signer(pres)
    s.valider(c, par=pres)
    c.refresh_from_db()
    assert c.etat == Etat.ENVOYE
    assert c.numero == "001-2026/CCOSECS-CNC/AS/BNC/SN" or c.numero.startswith("001-")
    assert c.qualite == "titulaire" and c.fonction_signataire == "Président"
    assert c.signature.compte == pres and c.nom_signataire
    # Le responsable du bureau destinataire (Chef et Secrétaire de P1) est prévenu.
    assert Notification.objects.filter(destinataire=bn["sec_p1"].compte).exists()
    assert Notification.objects.filter(destinataire=bn["chef_p1"].compte).exists()
    assert not Notification.objects.filter(
        destinataire=bn["m1"].compte, message__startswith="Courrier"
    ).exists()
    assert EntreeJournal.objects.filter(action="courrier_envoye").exists()


def test_secretaire_national_signe_pour_ordre(bn):
    c = _preparer(bn)
    _signer(bn["sn"].compte)
    s.valider(c, par=bn["sn"].compte)
    c.refresh_from_db()
    assert c.qualite == "po" and c.fonction_signataire == "Secrétaire national"


def test_personne_d_autre_ne_signe(bn, compte_technique):
    c = _preparer(bn)
    for compte in (compte_technique, bn["chef_p1"].compte, bn["m1"].compte):
        with pytest.raises(s.CourrierRefuse):
            s.valider(c, par=compte)


def test_signature_inutilisable_apres_le_mandat(bn):
    import datetime

    from apps.bureaux.models import Mandat

    pres = bn["president"].compte
    _signer(pres)
    Mandat.objects.filter(membre=bn["president"]).update(date_fin=datetime.date(2025, 6, 1))
    with pytest.raises(s.CourrierRefuse):
        s.valider(_preparer(bn), par=pres)


def test_courrier_local_signe_par_le_chef(bn):
    c = s.preparer(
        unite=_p1(bn),
        nature="lettre",
        objet="Rapport",
        texte="T",
        bureaux=["national"],
        par=bn["sec_p1"].compte,
    )
    _signer(bn["chef_p1"].compte)
    s.valider(c, par=bn["chef_p1"].compte)
    c.refresh_from_db()
    assert c.qualite == "titulaire" and c.numero.endswith("/S")
    assert Notification.objects.filter(destinataire=bn["president"].compte).exists()


def test_renvoi_pour_correction_puis_modification(bn):
    c = _preparer(bn)
    _signer(bn["president"].compte)
    s.renvoyer(c, motif="Corriger la date", par=bn["president"].compte)
    c.refresh_from_db()
    assert c.etat == Etat.A_CORRIGER
    with pytest.raises(s.CourrierRefuse):
        s.valider(c, par=bn["president"].compte)
    s.modifier(c, objet="Nouvel objet", texte="Nouveau texte", soumettre=True, par=bn["sn"].compte)
    c.refresh_from_db()
    assert c.etat == Etat.A_SIGNER and c.objet == "Nouvel objet"


def test_courrier_envoye_ne_se_modifie_plus(bn):
    c = _preparer(bn)
    _signer(bn["president"].compte)
    s.valider(c, par=bn["president"].compte)
    with pytest.raises(s.CourrierRefuse):
        s.modifier(c, objet="x", texte="y", par=bn["sn"].compte)
    with pytest.raises(s.CourrierRefuse):
        s.annuler(c, par=bn["sn"].compte)
    from django.core.exceptions import PermissionDenied

    with pytest.raises(PermissionDenied):
        c.delete()


def test_correction_ajoute_et_retire_des_destinataires_sans_effacer_l_historique(bn):
    c = _preparer(bn, membres=[bn["m1"]])
    s.mettre_en_correction(c, par=bn["sn"].compte)

    s.modifier(c, objet=c.objet, texte=c.texte, membres=[bn["m2"]], par=bn["sn"].compte)

    anciennes = Destinataire.objects.filter(courrier=c, type="membre", membre=bn["m1"])
    assert anciennes.count() == 1
    ancienne = anciennes.get()
    assert not ancienne.actif and ancienne.retire_le and ancienne.retire_par == bn["sn"].compte
    assert Destinataire.objects.filter(
        courrier=c, type="membre", membre=bn["m2"], actif=True, retire_le__isnull=True
    ).exists()
    assert s.destinataires_directs(c).filter(type="membre").count() == 1
    assert EntreeJournal.objects.filter(action="courrier_destinataires_modifies").exists()

    _signer(bn["president"].compte)
    s.soumettre_a_la_signature(c, par=bn["sn"].compte)
    c = s.valider(c, par=bn["president"].compte)
    assert not s.peut_voir(bn["m1"].compte, c)
    assert s.peut_voir(bn["m2"].compte, c)


def test_destinataires_ne_peuvent_plus_etre_changes_apres_l_envoi(bn):
    c = _envoye(bn, membres=[bn["m1"]])
    with pytest.raises(s.CourrierRefuse):
        s.modifier(c, objet=c.objet, membres=[bn["m2"]], par=bn["sn"].compte)
    assert Destinataire.objects.filter(courrier=c, membre=bn["m1"], actif=True).exists()


# --- Accusés et transmission ---------------------------------------------------------------------
def _envoye(bn, **kw):
    c = _preparer(bn, **kw)
    _signer(bn["president"].compte)
    return s.valider(c, par=bn["president"].compte)


def test_accuses_reception_lecture_et_courrier_recu(bn):
    c = _envoye(bn)
    d = c.destinataires.get()
    sec = bn["sec_p1"].compte
    s.marquer_recus([d], sec)
    s.ouvrir(d, sec)
    s.accuser(d, par=sec)
    d.refresh_from_db()
    assert d.recu_le and d.lu_le and d.lu_par == sec and d.accuse_par == sec
    premier = d.lu_le
    s.ouvrir(d, bn["chef_p1"].compte)  # la première lecture reste
    d.refresh_from_db()
    assert d.lu_le == premier


def test_transmission_d_un_communique_aux_membres_de_la_paroisse(bn):
    c = _envoye(bn, nature="communique")
    s.transmettre_aux_membres(c, _p1(bn), par=bn["sec_p1"].compte)
    membres = Destinataire.objects.filter(courrier=c, type="membre")
    assert bn["m1"] in [d.membre for d in membres]
    assert all(d.transmis_par == f"paroisse-{bn['P1'].pk}" for d in membres)
    assert bn["m2"] not in [d.membre for d in membres]
    assert Notification.objects.filter(
        destinataire=bn["m1"].compte, message__startswith="Communiqué"
    ).exists()
    s.transmettre_aux_membres(c, _p1(bn), par=bn["sec_p1"].compte)  # sans doublon
    assert Destinataire.objects.filter(courrier=c, type="membre").count() == membres.count()


def test_transmission_refusee_hors_communique_ou_hors_destinataires(bn):
    lettre = _envoye(bn)
    with pytest.raises(s.CourrierRefuse):
        s.transmettre_aux_membres(lettre, _p1(bn), par=bn["sec_p1"].compte)
    communique = _envoye(bn, nature="communique", bureaux=[f"paroisse-{bn['P2'].pk}"])
    with pytest.raises(s.CourrierRefuse):
        s.transmettre_aux_membres(communique, _p1(bn), par=bn["sec_p1"].compte)


def test_bureau_transmet_a_un_membre_choisi_dans_son_perimetre(bn):
    from apps.bureaux.perimetre import Unite

    circuit = Unite(Niveau.CIRCUIT, bn["Ekpe A"])
    c = s.preparer(
        unite=NATIONAL,
        nature="lettre",
        objet="Information à transmettre",
        texte="Texte confidentiel",
        bureaux=[circuit.cle],
        par=bn["sn"].compte,
    )
    _signer(bn["president"].compte)
    c = s.valider(c, par=bn["president"].compte)

    assert s.transmettre_aux_membres(
        c, circuit, membres=[bn["m1"]], par=bn["chef"].compte
    ) == 1
    assert Destinataire.objects.filter(
        courrier=c, membre=bn["m1"], transmis_par=circuit.cle, actif=True
    ).exists()
    assert s.peut_voir(bn["m1"].compte, c)
    assert not s.peut_voir(bn["m2"].compte, c)

    with pytest.raises(s.CourrierRefuse):
        s.transmettre_aux_membres(c, circuit, membres=[bn["m3"]], par=bn["chef"].compte)
    with pytest.raises(s.CourrierRefuse):
        s.transmettre_aux_membres(c, _p1(bn), membres=[bn["m1"]], par=bn["sec_p1"].compte)


def test_membre_destinataire_direct(bn):
    c = _envoye(bn, bureaux=[], membres=[bn["m1"]])
    assert Notification.objects.filter(
        destinataire=bn["m1"].compte, message__startswith="Courrier"
    ).exists()
    assert list(s.courriers_du_membre(bn["m1"])) == [c]
    assert list(s.courriers_du_membre(bn["m2"])) == []


# --- Accès ---------------------------------------------------------------------------------------
def test_qui_peut_voir_un_courrier(bn, compte_technique):
    c = _preparer(bn)
    assert s.peut_voir(bn["sn"].compte, c)
    assert s.peut_voir(bn["president"].compte, c)
    assert not s.peut_voir(bn["sec_p1"].compte, c)  # pas encore envoyé
    _signer(bn["president"].compte)
    c = s.valider(c, par=bn["president"].compte)
    assert s.peut_voir(bn["sec_p1"].compte, c)
    assert not s.peut_voir(bn["m1"].compte, c)  # membre : seulement s'il est destinataire
    assert not s.peut_voir(bn["chef"].compte, c)  # le circuit n'est pas destinataire


# --- Clavier -------------------------------------------------------------------------------------
def test_lexique_gun_charge(db):
    """Lexique du mainteneur (gun de la Bible de 1923) : 6 481 mots, du plus fréquent au moins."""
    lexique = MotClavier.objects.filter(origine="lexique")
    assert lexique.count() == 6481
    assert lexique.get(mot="sọ").nombre == 4246
    assert lexique.get(mot="sọ").cle == "so"


def test_mots_proposes_sans_tenir_compte_des_points_ni_des_tons(db):
    proposes = s.proposer_mots("so")
    assert proposes[0] == "sọ"  # le plus fréquent d'abord
    assert len(proposes) == 8 and all(s._cle(m).startswith("so") for m in proposes)
    assert s.proposer_mots("tọ")[0] == "tọn"
    assert s.proposer_mots("") == []  # rien avant la première lettre
    assert "sọ" not in s.proposer_mots("sọ")  # le mot déjà entier n'est pas reproposé


def test_mots_appris_seulement_goun_et_apres_deux_courriers(bn):
    assert not MotClavier.objects.filter(mot__in=["kplọ́zẹ", "xwẹ̀dọ"]).exists()
    texte = "Kplọ́zẹ kplọ́zẹ xwẹ̀dọ. Mawu sanction kplọ́zẹ."
    _envoye(bn, texte=texte, langue="gun", adresse="Hlan agun")
    mots = {m.mot: m for m in MotClavier.objects.filter(origine="appris")}
    assert mots["xwẹ̀dọ"].nombre == 1  # une fois par courrier
    assert "mawu" not in mots and "sanction" not in mots  # français ou sans lettre goun
    assert "kplọ́zẹ" in mots  # écrit en minuscule au moins une fois
    assert "xwẹ̀dọ" not in s.proposer_mots("xwe")  # un seul courrier : pas encore proposé
    _envoye(bn, texte="xwẹ̀dọ", langue="gun", adresse="Hlan agun")
    assert "xwẹ̀dọ" in s.proposer_mots("xwe")


def test_nom_propre_jamais_appris(bn):
    _envoye(bn, texte="Hounkpẹ̀ a écrit.", langue="gun", adresse="Hlan agun")
    _envoye(bn, texte="Hounkpẹ̀ a écrit.", langue="gun", adresse="Hlan agun")
    assert not MotClavier.objects.filter(mot="hounkpẹ̀").exists()


def test_mots_du_bn_en_tete_et_mots_masques(bn):
    s.enregistrer_mots_bn("Sọgbe\nMawu\n", par=bn["sn"].compte)
    assert s.proposer_mots("so")[0] == "sọgbe"  # liste du BN avant le lexique
    assert s.proposer_mots("maw")[0] == "mawu"
    s.masquer_mot("sọ", par=bn["sn"].compte)  # un mot du lexique se retire aussi
    assert "sọ" not in s.proposer_mots("so")


def test_signature_refusee_si_le_courrier_a_change(bn):
    c = _preparer(bn)
    _signer(bn["president"].compte)
    lu = c.version
    s.mettre_en_correction(c, par=bn["sn"].compte)
    s.modifier(c, objet="Autre objet", texte="Autre texte", soumettre=True, par=bn["sn"].compte)
    with pytest.raises(s.CourrierRefuse, match="modifié"):
        s.valider(c, par=bn["president"].compte, version=lu)
    c.refresh_from_db()
    s.valider(c, par=bn["president"].compte, version=c.version)


def test_changement_d_annee_entre_preparation_et_signature(bn):
    c = _preparer(bn)
    Courrier.objects.filter(pk=c.pk).update(annee=2025, numero_ordre=45)
    _signer(bn["president"].compte)
    c = s.valider(c, par=bn["president"].compte)
    assert c.annee == 2026 and c.numero.startswith("001-2026/")


def test_noms_des_membres_destinataires_caches_aux_autres(bn):
    c = _envoye(bn, bureaux=[f"paroisse-{bn['P1'].pk}"], membres=[bn["m1"], bn["m4"]])
    complet = s.libelle_destinataires(c)
    assert bn["m4"].nom_complet in complet
    pour_m1 = s.libelle_destinataires(c, avec_membres=False, membre=bn["m1"])
    assert bn["m1"].nom_complet in pour_m1 and bn["m4"].nom_complet not in pour_m1
    assert "1 autre(s) membre(s)" in pour_m1
    pour_bureau = s.libelle_destinataires(c, avec_membres=False)
    assert bn["m1"].nom_complet not in pour_bureau and "2 membre(s)" in pour_bureau


def test_pdf_illisible_refuse_a_l_import(bn):
    faux = SimpleUploadedFile("x.pdf", b"%PDF-1.4\n garbage", content_type="application/pdf")
    with pytest.raises(s.CourrierRefuse, match="illisible"):
        _preparer(bn, mode="importe", texte="", fichier=faux)


def test_lettres_du_clavier_modifiables(bn):
    s.enregistrer_lettres("ẹ ọ ṣ ẹ", par=bn["sn"].compte)
    from apps.courrier.models import ReglagesClavier

    assert ReglagesClavier.courant().liste() == ["ẹ", "ọ", "ṣ"]
    assert Courrier.objects.count() == 0


def test_clavier_par_defaut_selon_la_liste_du_mainteneur(db):
    from apps.courrier.models import ReglagesClavier

    lettres = ReglagesClavier.courant().liste()
    assert lettres[:3] == ["ẹ", "ọ", "ṣ"]
    assert "◌́" in lettres and "◌̀" in lettres and "◌̃" in lettres


def test_ton_seul_enregistre_comme_touche_de_ton(bn):
    from apps.courrier.models import ReglagesClavier

    s.enregistrer_lettres("ẹ ́ ◌̀", par=bn["sn"].compte)
    assert ReglagesClavier.courant().liste() == ["ẹ", "◌́", "◌̀"]
