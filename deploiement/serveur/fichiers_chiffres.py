#!/usr/bin/env python3
"""Sauvegarde en deux parties (18/12/2026) — partie « fichiers ».

Les fichiers privés du site (photos d'identité, signatures, photos de l'accueil, pièces jointes,
fichiers des lots) changent rarement. Au lieu de les remettre dans chaque sauvegarde de la nuit,
on les chiffre UN PAR UN avec la clé PUBLIQUE du BNC, une seule fois, puis seulement quand ils
sont nouveaux ou ont changé. Le programme Windows du BNC ne télécharge donc que la différence.

- Nom opaque : <sha256 du chemin>.gpg ; aucun vrai nom (ni nom de membre) côté copie.
- inventaire.sha256 (dans le dossier des copies) : « empreinte  nom.gpg » pour chaque fichier,
  lue par le programme du BNC pour savoir quoi télécharger et vérifier chaque copie.
- --inventaire (fichier placé DANS l'archive chiffrée des données) : « nom opaque<TAB>vrai
  chemin », indispensable pour restaurer, illisible sans la clé privée du BNC.

Usage (le script de sauvegarde l'appelle ; Python 3 seul, sans dépendance) :
  fichiers_chiffres.py chiffrer --source PRIVE --destination DOSSIER --cle CLE.asc \
      --inventaire ARCHIVE/fichiers/inventaire.txt [--groupe GROUPE]
  fichiers_chiffres.py restaurer --source DOSSIER --inventaire inventaire.txt --destination PRIVE
      (gpg avec la clé privée du BNC)
"""

import argparse
import grp
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ETAT = ".etat-serveur.json"
LISTE = "inventaire.sha256"


def _empreinte(chemin: Path) -> str:
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def _opaque(relatif: str) -> str:
    return hashlib.sha256(relatif.encode("utf-8")).hexdigest()


def _droits(chemin: Path, gid: int | None, mode: int) -> None:
    if gid is not None:
        os.chown(chemin, -1, gid)
    os.chmod(chemin, mode)


def chiffrer(source: Path, destination: Path, cle: Path, inventaire: Path, groupe: str) -> None:
    if not cle.is_file():
        sys.exit(f"Erreur : clé publique introuvable : {cle}")
    gid = grp.getgrnam(groupe).gr_gid if groupe else None
    destination.mkdir(parents=True, exist_ok=True)
    _droits(destination, gid, 0o750)
    etat_chemin = destination / ETAT
    etat = json.loads(etat_chemin.read_text()) if etat_chemin.is_file() else {}
    nouveaux = changes = 0
    present: dict[str, str] = {}
    with tempfile.TemporaryDirectory() as trousseau:  # trousseau jetable : rien n'est importé
        os.chmod(trousseau, 0o700)
        env = {**os.environ, "GNUPGHOME": trousseau}
        for f in sorted(p for p in source.rglob("*") if p.is_file()) if source.is_dir() else []:
            relatif = f.relative_to(source).as_posix()
            nom = _opaque(relatif)
            present[nom] = relatif
            st = f.stat()
            signature = [st.st_size, st.st_mtime_ns]
            cible = destination / f"{nom}.gpg"
            if etat.get(nom) == signature and cible.is_file():
                continue
            provisoire = destination / f".{nom}.gpg.part"
            subprocess.run(
                [
                    "gpg",
                    "--batch",
                    "--yes",
                    "--quiet",
                    "--trust-model",
                    "always",
                    "--recipient-file",
                    str(cle),
                    "--encrypt",
                    "--output",
                    str(provisoire),
                    str(f),
                ],
                env=env,
                check=True,
            )
            os.replace(provisoire, cible)
            (destination / f"{nom}.gpg.sha256").write_text(f"{_empreinte(cible)}  {nom}.gpg\n")
            for p in (cible, destination / f"{nom}.gpg.sha256"):
                _droits(p, gid, 0o640)
            if nom in etat:
                changes += 1
            else:
                nouveaux += 1
            etat[nom] = signature
    retires = 0
    for nom in [n for n in etat if n not in present]:
        for p in (destination / f"{nom}.gpg", destination / f"{nom}.gpg.sha256"):
            p.unlink(missing_ok=True)
        del etat[nom]
        retires += 1
    liste = "".join((destination / f"{nom}.gpg.sha256").read_text() for nom in sorted(present))
    provisoire = destination / f".{LISTE}.part"
    provisoire.write_text(liste)
    os.replace(provisoire, destination / LISTE)
    _droits(destination / LISTE, gid, 0o640)
    etat_chemin.write_text(json.dumps(etat))
    os.chmod(etat_chemin, 0o600)
    inventaire.parent.mkdir(parents=True, exist_ok=True)
    inventaire.write_text("".join(f"{n}\t{r}\n" for n, r in sorted(present.items())))
    print(
        f"   fichiers : {nouveaux} nouveau(x), {changes} changé(s), {retires} retiré(s), "
        f"{len(present)} au total."
    )


def restaurer(source: Path, inventaire: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    racine = destination.resolve()
    attendues = {}
    if (source / LISTE).is_file():
        for ligne in (source / LISTE).read_text().splitlines():
            if ligne.strip():
                empreinte, nom = ligne.split(None, 1)
                attendues[nom.strip()] = empreinte.lower()
    nombre = 0
    for ligne in inventaire.read_text(encoding="utf-8").splitlines():
        if not ligne.strip():
            continue
        nom, relatif = ligne.split("\t", 1)
        cible = (destination / relatif).resolve()
        if racine not in cible.parents:
            sys.exit(f"Erreur : chemin refusé dans l'inventaire : {relatif}")
        chiffre = source / f"{nom}.gpg"
        if not chiffre.is_file():
            sys.exit(f"Erreur : copie manquante pour {relatif} ({nom}.gpg)")
        if nom + ".gpg" in attendues and _empreinte(chiffre) != attendues[nom + ".gpg"]:
            sys.exit(f"Erreur : copie abîmée pour {relatif}")
        cible.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "gpg",
                "--batch",
                "--yes",
                "--quiet",
                "--decrypt",
                "--output",
                str(cible),
                str(chiffre),
            ],
            check=True,
        )
        nombre += 1
    print(f"   {nombre} fichier(s) restauré(s) dans {destination}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sous = p.add_subparsers(dest="action", required=True)
    c = sous.add_parser("chiffrer")
    c.add_argument("--source", type=Path, required=True)
    c.add_argument("--destination", type=Path, required=True)
    c.add_argument("--cle", type=Path, required=True)
    c.add_argument("--inventaire", type=Path, required=True)
    c.add_argument("--groupe", default="")
    r = sous.add_parser("restaurer")
    r.add_argument("--source", type=Path, required=True)
    r.add_argument("--inventaire", type=Path, required=True)
    r.add_argument("--destination", type=Path, required=True)
    a = p.parse_args()
    if a.action == "chiffrer":
        chiffrer(a.source, a.destination, a.cle, a.inventaire, a.groupe)
    else:
        restaurer(a.source, a.inventaire, a.destination)


if __name__ == "__main__":
    main()
