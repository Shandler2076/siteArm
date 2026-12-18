# Récupérer les sauvegardes sur le disque du Bureau National de Commandement

Chaque nuit, le serveur fait une sauvegarde complète du site, **chiffrée avec la clé publique du
BNC** : sans la clé privée gardée par le BNC, personne ne peut l'ouvrir, même s'il vole le disque.
Ce programme vient chercher ces sauvegardes sur l'ordinateur Windows du BNC et les range sur son
disque de sauvegarde. Il suffit que l'ordinateur soit allumé, avec Internet, **au moins une fois
par semaine**.

Ainsi, une copie complète reste **au Bénin, chez le BNC**, même si l'hébergeur tombe en panne,
ferme ou perd les données.

## Ce que fait le programme
1. Il vérifie que le disque est branché et qu'il reste de la place.
2. Il demande au serveur la liste des sauvegardes. Il passe par un compte **en lecture seule** : ce
   compte ne peut rien effacer ni modifier sur le serveur, et il ne voit que les sauvegardes.
3. Il télécharge les sauvegardes qui manquent sur le disque. Il compare ensuite **l'empreinte**
   (SHA-256) de chaque copie à celle calculée par le serveur. Une copie abîmée est effacée et le
   programme le signale.
4. Il prévient le site : « copie reçue ». La page **Santé du site** montre la date de la dernière
   copie. Si le BNC n'est pas venu depuis **plus de 8 jours**, la page et le résumé du lundi
   l'indiquent en rouge.
5. Il range le disque. Il garde toutes les copies des **30 derniers jours**, puis la **première
   copie de chaque mois pendant 12 mois**. Il efface le reste. Ces durées se règlent dans
   `reglages.txt` (`JOURS_GARDER`, `MOIS_GARDER`) et doivent rester celles déclarées à l'APDP.

### Deux parties (depuis le 18/12/2026)
- `copies\` : l'**archive des données** de chaque nuit (fiches, journal, code), quelques Mo à
  quelques centaines de Mo. C'est elle qui suit la règle des 30 jours + 12 mois.
- `fichiers\` : les **photos et fichiers**, chiffrés **un par un** sous un nom sans signification.
  Le programme ne télécharge que les fichiers **nouveaux ou changés** (il compare les empreintes
  de `inventaire.sha256`). Après le premier passage, chaque semaine ne coûte que quelques
  centaines de Mo, au lieu de plusieurs Go.
- `fichiers-supprimes\AAAA-MM-JJ\` : l'ancienne version d'un fichier changé ou un fichier retiré du
  site. Elle y reste **1 an** (`FICHIERS_SUPPRIMES_JOURS`), puis elle est effacée.

Le lien entre un nom de fichier chiffré et la photo qu'il contient n'est que dans l'archive des
données, elle-même chiffrée. **Un disque de 1 To suffit** pour 20 000 membres.

Le programme n'ouvre jamais les sauvegardes. Pour restaurer, voir le guide de maintenance (§ 20 et
§ 26), avec la clé privée du BNC.

## Installation sur l'ordinateur du BNC (une fois)
Il faut Windows 10 ou 11 avec le **client OpenSSH**. Il est déjà présent en général. Sinon :
Paramètres → Applications → Fonctionnalités facultatives → « Client OpenSSH ».

1. Copiez le dossier `bnc-windows` sur l'ordinateur, par exemple dans
   `C:\siteArm-sauvegardes\`. Ne le mettez pas sur le disque de sauvegarde lui-même.
2. Copiez `reglages.exemple.txt` en `reglages.txt`. Complétez-le avec les informations données
   par le mainteneur, et indiquez la lettre du disque de sauvegarde (par exemple
   `DOSSIER_LOCAL=E:\Sauvegardes-siteArm`). Créez ce dossier sur le disque.
3. Faites un clic droit sur `installer.ps1`, puis « Exécuter avec PowerShell ». Le programme :
   - crée la **clé de connexion** de cet ordinateur et affiche une ligne qui commence par
     `ssh-ed25519`. Envoyez cette ligne au mainteneur : c'est la partie publique, sans danger ;
   - affiche **l'empreinte du serveur**. Comparez-la avec celle que le mainteneur vous a donnée
     de vive voix ou sur papier, et répondez « oui » seulement si elles sont identiques ;
   - demande le **jeton** « copie reçue » donné par le mainteneur. Collez-le : rien ne s'affiche,
     c'est normal. Il est chiffré par Windows et lisible par ce compte seulement ;
   - crée la **tâche planifiée** « siteArm - Recuperer les sauvegardes ». Elle part chaque lundi à
     10 h et à chaque ouverture de session. Si l'ordinateur était éteint, elle part dès qu'il est
     rallumé.
4. Quand le mainteneur a installé la clé sur le serveur, faites un premier essai : double clic
   sur **`Recuperer les sauvegardes.cmd`**. La fenêtre affiche chaque étape et se termine par
   « Terminé ».

Ne copiez jamais les fichiers `cle-copie-bnc` et `jeton.secret` sur un autre ordinateur, ni dans
un message.

## Chaque semaine
- Laissez le disque **branché** et l'ordinateur allumé avec Internet un moment. La tâche fait le
  reste.
- Le journal des copies est sur le disque : `journal-des-copies.txt`.
- Messages possibles :
  - « Le disque de sauvegarde n'est pas branché » : branchez-le, puis relancez avec le double clic.
  - « Copie abîmée » : relancez. Si le message revient, prévenez le mainteneur.
  - « le site a refusé le jeton » : le mainteneur doit vous donner un nouveau jeton. Relancez
    ensuite `installer.ps1`.
  - « Plus assez de place sur le disque » : il faut un disque plus grand. Les copies déjà
    présentes restent bonnes.

## Si l'ordinateur ou le disque est perdu ou volé
**Important** : la clé PRIVÉE du BNC, celle qui ouvre les sauvegardes, ne doit **jamais** être
sur cet ordinateur ni sur ce disque. Gardez-la à part, par exemple sur une clé USB dans un coffre,
avec sa phrase secrète sur papier dans un autre lieu. Sinon, qui vole l'ordinateur a tout.

Les copies sont chiffrées et restent illisibles sans la clé privée du BNC. Prévenez tout de même
le mainteneur. Il doit :
- retirer la clé de cet ordinateur sur le serveur (fichier des clés du compte `bnc-copie`) ;
- changer `DJANGO_JETON_COPIE_BNC`.

Ensuite, refaites l'installation sur le nouvel ordinateur.

---

## Pour le mainteneur : préparer le serveur (une fois)
À faire en administrateur (root) sur le vrai serveur Linux.

1. **Groupe et compte de copie**, sans mot de passe et sans shell :
   ```
   groupadd bnc-copie
   useradd -M -d /siteArm -s /usr/sbin/nologin -g bnc-copie bnc-copie
   usermod -p '*' bnc-copie     # compte sans mot de passe, mais pas « verrouillé » pour SSH
   ```
2. **Dossier des sauvegardes** dans une prison (chroot) qui appartient à root :
   ```
   mkdir -p /srv/sauvegardes/siteArm
   chown root:root /srv/sauvegardes && chmod 755 /srv/sauvegardes
   chown siteArm:bnc-copie /srv/sauvegardes/siteArm && chmod 750 /srv/sauvegardes/siteArm
   ```
   Dans le `.env` du site, mettez `DESTINATION_SAUVEGARDES=/srv/sauvegardes/siteArm`,
   `GROUPE_COPIE_BNC=bnc-copie` et
   `DJANGO_ETAT_SAUVEGARDE=/srv/sauvegardes/siteArm/derniere-sauvegarde.txt`. Le compte du site
   (`siteArm`) doit faire partie du groupe `bnc-copie` (`usermod -aG bnc-copie siteArm`).
3. **SSH en lecture seule** : ajoutez à la fin de `/etc/ssh/sshd_config`, puis lancez `sshd -t` et
   `systemctl reload ssh` :
   ```
   Match User bnc-copie
       ChrootDirectory /srv/sauvegardes
       ForceCommand internal-sftp -R
       AuthorizedKeysFile /etc/ssh/cles/%u
       AuthenticationMethods publickey
       AllowTcpForwarding no
       X11Forwarding no
       PermitTTY no
   ```
   `-R` = lecture seule : ce compte ne peut rien effacer ni déposer.
4. **Clé de l'ordinateur du BNC** : collez la ligne `ssh-ed25519 …` reçue dans
   `/etc/ssh/cles/bnc-copie` (`mkdir -p /etc/ssh/cles`, fichier à root, droits 644 : le compte
   de copie ne peut pas ajouter de clé). Donnez au BNC l'empreinte du serveur
   (`ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`) de vive voix ou sur papier.
5. **Jeton « copie reçue »** : créez-le avec
   `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Mettez-le dans
   `DJANGO_JETON_COPIE_BNC` (`.env`), redémarrez le site et donnez-le au BNC sans passer par
   e-mail. Ce jeton ne permet QUE de signaler une copie : il n'ouvre aucune donnée.
6. Vérifiez : depuis l'ordinateur du BNC, faites le double clic, puis ouvrez **Santé du site** →
   « Copie sur le disque du BNC ».

Essai fait le 18/12/2026 sur un serveur d'essai : compte enfermé et en lecture seule (effacement
refusé, pas de shell, `/etc` invisible) ; téléchargement et vérification de 4 copies ; règle de
conservation (copie d'octobre 2025 et 2ᵉ copie de novembre jamais téléchargées) ; copie abîmée
effacée et signalée ; jeton faux refusé ; disque absent signalé. La tâche planifiée Windows n'a pas
pu être essayée hors de Windows : le premier essai se fera sur l'ordinateur du BNC.
