"""Sauvegarde en deux parties (18/12/2026) : les fichiers privés sont chiffrés UN PAR UN avec la
clé publique du BNC, sous un nom opaque, et seulement quand ils sont nouveaux ou ont changé
(deploiement/serveur/fichiers_chiffres.py). L'inventaire qui relie nom opaque et vrai chemin
voyage dans l'archive chiffrée des données ; la liste publique ne contient que des empreintes."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "deploiement" / "serveur" / "fichiers_chiffres.py"
pytestmark = pytest.mark.skipif(shutil.which("gpg") is None, reason="gpg absent")


@pytest.fixture(scope="module")
def cles(tmp_path_factory):
    """Paire de clés d'essai : clé publique exportée + trousseau qui garde la clé privée."""
    trousseau = tmp_path_factory.mktemp("gnupg")
    os.chmod(trousseau, 0o700)
    env = {**os.environ, "GNUPGHOME": str(trousseau)}
    subprocess.run(
        ["gpg", "--batch", "--passphrase", "", "--quick-gen-key", "essai@bnc", "ed25519", "cert"],
        env=env,
        check=True,
        capture_output=True,
    )
    empreinte = (
        subprocess.run(
            ["gpg", "--batch", "--with-colons", "--list-keys", "essai@bnc"],
            env=env,
            check=True,
            capture_output=True,
            text=True,
        )
        .stdout.split("fpr:::::::::")[1]
        .split(":")[0]
    )
    subprocess.run(
        ["gpg", "--batch", "--passphrase", "", "--quick-add-key", empreinte, "cv25519", "encr"],
        env=env,
        check=True,
        capture_output=True,
    )
    publique = trousseau / "cle.asc"
    publique.write_bytes(
        subprocess.run(
            ["gpg", "--armor", "--export", "essai@bnc"], env=env, check=True, capture_output=True
        ).stdout
    )
    return publique, env


def _lancer(*args, env=None):
    return subprocess.run(
        [sys.executable, "-I", str(SCRIPT), *map(str, args)],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )


def _chiffrer(source, dest, inventaire, publique):
    return _lancer(
        "chiffrer",
        "--source",
        source,
        "--destination",
        dest,
        "--cle",
        publique,
        "--inventaire",
        inventaire,
    )


def test_chiffre_une_seule_fois_puis_seulement_ce_qui_change(tmp_path, cles):
    publique, env = cles
    source, dest = tmp_path / "prive", tmp_path / "fichiers"
    (source / "photos").mkdir(parents=True)
    (source / "photos" / "dupont-jean.jpg").write_bytes(b"photo 1")
    (source / "lots").mkdir()
    (source / "lots" / "lot-1-0.xlsx").write_bytes(b"lot")
    inv = tmp_path / "inventaire.txt"

    sortie = _chiffrer(source, dest, inv, publique).stdout
    assert "2 nouveau(x)" in sortie
    chiffres = sorted(p.name for p in dest.glob("*.gpg"))
    assert len(chiffres) == 2
    assert not any("dupont" in n for n in os.listdir(dest))  # aucun vrai nom côté serveur
    assert "photos/dupont-jean.jpg" in inv.read_text()  # le lien est dans l'archive chiffrée
    liste = (dest / "inventaire.sha256").read_text().splitlines()
    assert len(liste) == 2 and all(len(ligne.split()[0]) == 64 for ligne in liste)
    avant = {p.name: p.stat().st_mtime_ns for p in dest.glob("*.gpg")}

    # rien n'a changé : rien n'est rechiffré
    assert "0 nouveau(x)" in _chiffrer(source, dest, inv, publique).stdout
    assert {p.name: p.stat().st_mtime_ns for p in dest.glob("*.gpg")} == avant

    # une photo remplacée, un fichier effacé
    os.utime(source / "photos" / "dupont-jean.jpg", (1, 1))
    (source / "photos" / "dupont-jean.jpg").write_bytes(b"photo 2")
    (source / "lots" / "lot-1-0.xlsx").unlink()
    sortie = _chiffrer(source, dest, inv, publique).stdout
    assert "1 changé(s)" in sortie and "1 retiré(s)" in sortie
    assert len(list(dest.glob("*.gpg"))) == 1
    assert len((dest / "inventaire.sha256").read_text().splitlines()) == 1


def test_restauration_redonne_les_fichiers(tmp_path, cles):
    publique, env = cles
    source, dest, retour = tmp_path / "prive", tmp_path / "fichiers", tmp_path / "retour"
    (source / "photos").mkdir(parents=True)
    (source / "photos" / "a.jpg").write_bytes(b"contenu A")
    (source / "signatures").mkdir()
    (source / "signatures" / "s.png").write_bytes(b"contenu S")
    inv = tmp_path / "inventaire.txt"
    _chiffrer(source, dest, inv, publique)
    _lancer("restaurer", "--source", dest, "--inventaire", inv, "--destination", retour, env=env)
    assert (retour / "photos" / "a.jpg").read_bytes() == b"contenu A"
    assert (retour / "signatures" / "s.png").read_bytes() == b"contenu S"


def test_inventaire_malveillant_ne_sort_pas_du_dossier(tmp_path, cles):
    publique, env = cles
    dest, retour = tmp_path / "fichiers", tmp_path / "retour"
    dest.mkdir()
    inv = tmp_path / "inventaire.txt"
    inv.write_text(f"{'a' * 64}\t../../etc/passwd\n")
    r = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT),
            "restaurer",
            "--source",
            str(dest),
            "--inventaire",
            str(inv),
            "--destination",
            str(retour),
        ],
        capture_output=True,
        text=True,
        env=env,
    )
    assert r.returncode != 0 and "chemin refusé" in r.stderr
