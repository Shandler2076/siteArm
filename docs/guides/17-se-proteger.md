# Guide 17 — Se protéger : intrusion, piratage, mauvaise action

*Pour : le mainteneur, le Bureau National de Commandement (BNC) et tous les responsables qui ont
des droits sur le site. Établi le 21 décembre 2026 par KOUDAKPO Thoovi Marc Aurel.*

Ce guide explique **comment empêcher** qu'on entre sur le site sans droit, qu'on le pirate ou
qu'on en abuse, et **quoi faire** si cela arrive quand même (fiche incident, § 11). Il complète le
guide 16 (clé des sauvegardes) et le guide de maintenance (§ 26 à 28).

---

## 1. D'où vient le danger ?

| Menace | Exemple | Ce qui protège surtout |
|---|---|---|
| **Vol d'un compte** | Quelqu'un obtient le mot de passe d'un responsable (message piège, mot de passe trop simple, cybercafé). | Double vérification, mots de passe uniques, vigilance (§ 2 à 4). |
| **Vol des accès du mainteneur** | Prise de la boîte e-mail, du compte GitHub ou de l'hébergeur : on peut alors changer le code ou le serveur. | Double vérification partout, branche `main` protégée (§ 2, 6). |
| **Attaque du site lui-même** | Robot qui essaie des milliers de mots de passe, injection de code, faille d'une bibliothèque. | Protections déjà intégrées au site (§ 5), mises à jour. |
| **Mauvaise action de l'intérieur** | Un responsable regarde des membres sans raison, modifie des données, abuse de ses droits. | Périmètres, deux clés, journal infalsifiable, contrôle par le BNC (§ 7). |
| **Perte ou destruction** | Serveur effacé, hébergeur en panne, rançongiciel, ordinateur volé. | Sauvegardes chiffrées au Bénin, clé du BNC (§ 9 et guide 16). |

> **À retenir.** La plupart des piratages ne « cassent » pas un site : ils **volent un mot de
> passe**. Votre première défense, ce sont vos comptes et vos habitudes.

---

## 2. Les trois choses à faire en premier

À faire **cette semaine**, par le mainteneur :

1. ☐ **Double vérification** sur votre **e-mail**, votre **compte GitHub** et votre compte chez
   **l'hébergeur** (alwaysdata aujourd'hui, le vrai hébergeur demain).
2. ☐ **Un gestionnaire de mots de passe** (§ 3.4), et un mot de passe **différent** pour chaque
   compte.
3. ☐ Demander au BNC de **désigner les deux détenteurs** de la clé des sauvegardes et de la
   **créer** (guide 16). Tant qu'elle n'existe pas, une sauvegarde ne peut pas être restaurée.

Puis, dans le mois : protéger la branche `main` sur GitHub (§ 6.1), et vérifier que **tous les
responsables nationaux** ont activé la double vérification sur le site (§ 7.3).

---

## 3. Vos comptes personnels (mainteneur et responsables)

### 3.1 La boîte e-mail : la clé de tout
Avec votre e-mail, un pirate peut demander « mot de passe oublié » sur GitHub, chez l'hébergeur,
etc. C'est **le compte le plus important**.

- Activez la **validation en deux étapes** (Gmail : *Compte Google → Sécurité → Validation en
  deux étapes*). Préférez une **application d'authentification** (Google Authenticator, Microsoft
  Authenticator, Aegis) ou une **clé de sécurité**, plutôt que le SMS.
- Imprimez ou recopiez les **codes de secours** et rangez-les chez vous, hors de l'ordinateur.
- Ajoutez une **adresse et un numéro de récupération** à jour.
- Une fois par trimestre, ouvrez *Sécurité → Vos appareils* et retirez ceux que vous ne
  reconnaissez pas.

### 3.2 GitHub
- *Settings → Password and authentication → Two-factor authentication* : activez-la avec une
  application d'authentification ; gardez les **codes de secours** sur papier.
- *Settings → Sessions* : fermez les sessions inconnues.
- *Settings → SSH and GPG keys* et *Developer settings → Personal access tokens* : supprimez
  toute clé ou jeton que vous n'utilisez plus.
- *Settings → Applications* : retirez les applications que vous ne connaissez pas.
- Le dépôt reste **privé**. Personne d'autre que vous n'a besoin d'en être administrateur.

### 3.3 L'hébergeur
- Double vérification sur le compte de l'hébergeur.
- Connexion au serveur par **clé SSH** (protégée par une phrase secrète), pas par mot de passe
  (§ 5.2).
- Le mot de passe du compte hébergeur n'est utilisé **nulle part ailleurs**.

### 3.4 Les mots de passe
- **Un gestionnaire de mots de passe** retient tout à votre place : **Bitwarden** (gratuit, sur
  téléphone et ordinateur) ou **KeePassXC** (gratuit, fichier sur l'ordinateur). Vous ne retenez
  plus qu'**un seul** mot de passe : celui du gestionnaire.
- Un bon mot de passe est **long** plutôt que compliqué : une **phrase de 4 ou 5 mots** sans
  rapport entre eux, par exemple `piment-velo-lagune-cahier-sept` (n'utilisez pas cet exemple).
- **Jamais** le même mot de passe sur deux sites : si l'un fuit, les autres restent sûrs.
- Jamais de date de naissance, de matricule, de nom d'enfant ou de « 123456 ».
- Sur le site, le mot de passe donné lors d'une réinitialisation par le bureau est **provisoire** :
  changez-le tout de suite dans *Paramètres*.

### 3.5 La puce du téléphone
Un escroc peut demander un duplicata de votre carte SIM pour recevoir vos codes par SMS.
- Mettez un **code PIN** sur la carte SIM.
- Préférez une **application d'authentification** aux SMS partout où c'est possible.
- Si votre téléphone n'a soudain **plus de réseau** sans raison, appelez votre opérateur
  aussitôt.

---

## 4. Vos appareils et vos habitudes

### 4.1 Ordinateur et téléphone
- **Mises à jour automatiques** de Windows, Android ou iPhone, et du navigateur.
- L'**antivirus intégré** (Microsoft Defender) suffit s'il est actif et à jour. N'installez pas
  d'« optimiseur » ou de logiciel piraté : c'est la première source de virus.
- **Verrouillage** par code ou empreinte, et mise en veille automatique après quelques minutes.
- Sur l'ordinateur, un **compte utilisateur sans droits d'administrateur** pour le travail de tous
  les jours.
- Chiffrement du disque si possible (BitLocker sur Windows Pro ; activé d'office sur la plupart
  des téléphones récents).

### 4.2 Où se connecter
- **Pas de connexion au site en tant que responsable depuis un cybercafé** ou l'ordinateur d'un
  autre. Si c'est inévitable : fenêtre de navigation privée, **Se déconnecter** à la fin, et
  changer le mot de passe le lendemain depuis votre appareil.
- Ne laissez jamais le navigateur **enregistrer** le mot de passe sur un ordinateur partagé.
- Wi-Fi public : le site est en HTTPS (cadenas), mais évitez quand même les opérations
  sensibles.

### 4.3 Les clés USB
- Ne branchez pas une clé USB **trouvée** ou donnée par un inconnu.
- Les clés de la sauvegarde (guide 16) ne servent **à rien d'autre**.

### 4.4 Reconnaître un message piège (hameçonnage)
Les pirates se font passer pour quelqu'un de confiance. Méfiez-vous de tout message qui :
- vous **presse** (« votre compte sera supprimé dans 24 h ») ;
- vous demande un **mot de passe**, un **code reçu par SMS**, un **code de double
  vérification**, ou le contenu du fichier `.env` ;
- contient un **lien** vers une page de connexion (« reconnectez-vous ici ») ;
- vient d'une adresse ou d'un numéro **inhabituel**, même avec le logo de GitHub, de Google, de
  l'hébergeur ou de l'Armée du Salut ;
- arrive par **WhatsApp** au nom d'un responsable qui « a besoin d'un code tout de suite ».

> **Règle.** Personne — ni GitHub, ni Google, ni l'hébergeur, ni le BNC, ni le mainteneur, ni
> l'assistant qui aide à écrire le code — n'a besoin de votre mot de passe ou de vos codes.
> **Le site ne demande jamais un mot de passe par message.** En cas de doute, ne cliquez pas :
> tapez vous-même l'adresse du site dans le navigateur, ou appelez la personne sur un numéro que
> vous connaissez.

---

## 5. Le serveur (au moment du vrai hébergement)

### 5.1 Ce que le site fait déjà tout seul
- **Blocage des connexions** : après 5 échecs pour un même identifiant, le compte est bloqué
  15 minutes ; après 30 échecs en 15 minutes depuis une même adresse, cette adresse est bloquée (seuil large,
  car beaucoup d'abonnés mobiles partagent une adresse).
- **HTTPS obligatoire**, cookies protégés (`Secure`, `HttpOnly`), HSTS pendant 1 an,
  interdiction d'afficher le site dans un cadre, déconnexion après **2 heures** d'inactivité.
- **Politique de contenus (CSP)** : un script injecté dans une page ne s'exécute pas.
- **Fichiers sensibles** (photos, signatures, lots) hors de l'espace public, servis seulement à
  qui a le droit ; sinon « page introuvable ».
- **Envois** trop gros refusés tôt ; images JPEG ou PNG seulement, nettoyées.
- **Recherches par matricule** limitées et notées au journal.
- **Administration technique** (`/gestion/`) en **lecture seule** hors du site d'essai.
- **Refus de démarrer** en production sans clé secrète, adresse du site, etc.

### 5.2 Ce que le mainteneur règle à l'installation
1. **Fichier `.env`** : il contient tous les secrets. Droits `600` (lisible par le seul compte
   `siteArm`) : `chmod 600 /srv/siteArm/.env`. Il n'est **jamais** mis dans git, envoyé par
   e-mail ou WhatsApp, ni copié dans une conversation.
2. **Secrets solides** : `DJANGO_SECRET_KEY` et `DJANGO_CLE_DOUBLE_VERIFICATION` générés au
   hasard (par exemple `python -c "import secrets; print(secrets.token_urlsafe(60))"`), différents
   de ceux du site d'essai. **Renseignez `DJANGO_CLE_DOUBLE_VERIFICATION`** : sinon, changer la clé
   secrète obligerait chaque titulaire à refaire sa double vérification.
3. **Réglages de production** : `DJANGO_DEBUG=False`, `DJANGO_SITE_DEMO=False` (le paiement
   simulé est alors refusé), `DJANGO_ADMIN_LECTURE_SEULE` laissé par défaut,
   `DJANGO_DERRIERE_RELAIS=True` seulement si nginx est devant le site (sinon le blocage par
   adresse serait trompé).
4. **SSH** : connexion par clé seulement. Dans `/etc/ssh/sshd_config` :
   `PasswordAuthentication no` et `PermitRootLogin no`, puis `systemctl reload ssh`. Testez une
   nouvelle connexion **avant** de fermer la session en cours.
5. **Pare-feu** : n'ouvrir que les ports **22** (SSH), **80** (redirection) et **443** (site). Par
   exemple : `ufw allow 22/tcp && ufw allow 80/tcp && ufw allow 443/tcp && ufw enable`.
   PostgreSQL n'écoute **que** sur la machine elle-même.
6. **Mises à jour du système** : `apt install unattended-upgrades` (mises à jour de sécurité
   automatiques), ou vérifier que l'hébergeur s'en charge.
7. **Contrôle final** : `python manage.py check --deploy` doit répondre « no issues ».
8. **Alertes** : `DJANGO_ADMINS` renseigné (les erreurs graves arrivent par e-mail), crontab
   installée (`deploiement/serveur/crontab.exemple` : tâches du jour, sauvegarde de nuit, résumé
   du lundi).

---

## 6. Le code du site

### 6.1 Protéger la branche `main` sur GitHub
*Dépôt → Settings → Branches → Add branch protection rule* (ou *Rulesets*), pour `main` :
- ☐ **Require a pull request before merging** (toute modification passe par une PR) ;
- ☐ **Require status checks to pass** et cochez **tests** (rien n'entre si les tests sont
  rouges) ;
- ☐ **Block force pushes** et **Restrict deletions**.

Ainsi, même si quelqu'un obtenait un accès d'écriture, il ne pourrait pas remplacer le code en
production sans passer par une PR visible.

### 6.2 Règles de travail
- **Vous seul fusionnez** les PR, après relecture. Ne fusionnez pas une PR que vous ne comprenez
  pas ou venue d'un inconnu.
- Chaque PR fait tourner **les tests** et **`pip-audit`** (failles connues des bibliothèques).
  Une PR rouge ne se fusionne pas.
- Les versions des bibliothèques sont **figées** (`requirements.txt`) : rien ne change sans PR.
- Une fois par mois, relancez le contrôle de sécurité (`check --deploy`, `pip-audit`, `bandit`)
  ou demandez-le ; le résultat va dans `docs/diagnostics/`.
- La mise en production se fait **par vous**, avec le script de mise à jour, jamais en modifiant
  des fichiers directement sur le serveur.

---

## 7. Les mauvaises actions de l'intérieur

### 7.1 Ce que le site empêche ou trace
- **Périmètres** : chaque responsable ne voit que les membres de son unité. Un membre simple ne
  voit **aucun** autre membre.
- **Vérifier un membre hors périmètre** : Chef et Secrétaire seulement, matricule exact, motif
  obligatoire, **5 matricules par jour** au plus ; au-delà, refus et alerte au BNC.
- **Deux clés** : installer un bureau, donner un droit, inscrire une sanction… passe par une
  **seconde personne** (ou une délégation) : un seul responsable ne peut pas tout faire seul.
- **Journal infalsifiable** : chaque action sensible est notée (qui, quoi, quand). Personne, même
  le mainteneur depuis le site, ne peut modifier ou effacer une entrée de moins de 5 ans.
- **Double vérification** obligatoire pour le Bureau National et le Trésorier national.
- **Fin de mandat** : à la date de fin, les droits disparaissent tout seuls.

### 7.2 Ce que le BNC fait régulièrement
| Quand | Quoi | Où |
|---|---|---|
| **Chaque lundi** | Lire le **résumé de sécurité** (échecs de connexion, comptes bloqués, vérifications refusées, dernière sauvegarde, copie au Bénin). | Notification du lundi → « Santé du site » |
| **Chaque mois** | Parcourir le **journal** : vérifications de membres (motifs), droits donnés, sanctions, corrections exceptionnelles. | `/journal/` |
| **Chaque mois** | Regarder les **bureaux en place** et les **mandats qui arrivent à échéance**. | « Bureaux en place », alertes d'échéance |
| **À chaque départ** | Mettre fin au mandat **le jour même** (démission, mutation, exclusion, décès). | Bureaux et droits (guide 14) |
| **Chaque trimestre** | Revoir **qui a des droits nationaux** (`droit_gerer`, `droit_journal`, `droit_grades`, `droit_evenements`, Publications) : les retirer à qui n'en a plus besoin. | Bureaux et droits |

> **Principe du moindre droit.** On donne à chacun **seulement** les droits dont il a besoin pour
> sa fonction, et pour la durée de son mandat.

### 7.3 Ce que chaque responsable fait
- Activer la **double vérification** dans *Paramètres* (obligatoire au niveau national,
  conseillée partout).
- Ne **jamais prêter** son compte ni donner son mot de passe, même à un collègue : chacun a le
  sien, et le journal note le nom de celui qui agit.
- **Se déconnecter** sur un appareil partagé.
- Ne pas imprimer, photographier ou transférer des listes de membres sans nécessité ; ne jamais
  les publier sur un groupe WhatsApp.
- Signaler au BNC toute action qu'il n'a pas faite et qui apparaît en son nom.

### 7.4 Ce qu'on dit aux membres
- Le site ne demande **jamais** le mot de passe par message, WhatsApp ou téléphone.
- Après une réinitialisation par la paroisse, **changer** le mot de passe provisoire.
- En cas de doute (connexion inconnue, données changées), prévenir sa paroisse.

---

## 8. Ce que l'assistant de programmation peut et ne peut pas faire

L'assistant qui aide à écrire le code travaille **sur une copie du dépôt**, sur une branche à
part. Il ne fusionne rien, ne met rien en ligne et ne touche pas au site d'essai sans votre
accord explicite.
- Ne lui donnez **jamais** de mot de passe, de contenu de `.env`, de clé privée ou de code de
  double vérification. Il n'en a pas besoin.
- Relisez chaque PR avant de la fusionner, comme pour n'importe quel contributeur.

---

## 9. Pouvoir tout récupérer

Même bien protégé, un site peut être détruit (panne, erreur, rançongiciel). La parade est une
**sauvegarde qu'un pirate ne peut ni lire ni effacer** :
- **chaque nuit**, sauvegarde **chiffrée avec la clé publique du BNC** : le serveur peut fermer
  la sauvegarde mais **pas l'ouvrir** ;
- **copie au Bénin** sur le disque du BNC (programme Windows, accès en **lecture seule**) :
  30 dernières nuits + 1 copie par mois pendant 12 mois ; un pirate du serveur ne peut pas
  effacer ces copies ;
- **essai de restauration** chaque mois (guide de maintenance § 26) ;
- la **clé privée** reste **hors de tout ordinateur**, sur deux clés USB (guide 16).

Si « Santé du site » affiche « AUCUNE sauvegarde » ou « TROP ANCIENNE », c'est un **incident** :
le traiter dans la journée.

---

## 10. Calendrier de sécurité (résumé)

| Fréquence | Mainteneur | BNC |
|---|---|---|
| **Chaque semaine** | Vérifier que la sauvegarde de nuit et la copie au Bénin sont récentes. | Lire le résumé du lundi. Allumer l'ordinateur des copies (avec Internet). |
| **Chaque mois** | Contrôle de sécurité (`pip-audit`, `check --deploy`, `bandit`) ; mises à jour par PR ; essai de restauration. | Parcourir le journal ; tester la clé USB (guide 16). |
| **Chaque trimestre** | Revoir appareils et sessions sur e-mail, GitHub, hébergeur ; supprimer clés et jetons inutiles. | Revoir les droits nationaux. |
| **Chaque année** | Changer les mots de passe des comptes techniques (hébergeur, base de données) ; relire ce guide. | Revoir les détenteurs de la clé ; vérifier sa date d'expiration. |
| **À chaque changement de bureau** | — | Fin des anciens mandats le jour même ; nouveaux titulaires : double vérification. |

---

## 11. Fiche incident : que faire si…

> **D'abord, garder son calme et noter.** Notez l'heure, ce que vous avez vu, et chaque action
> faite (modèle au § 12). Ne supprimez rien : les traces servent à comprendre.

### 11.1 Les signes qui doivent alerter
- Un responsable voit dans le journal une action qu'il **n'a pas faite**.
- Le résumé du lundi montre **beaucoup d'échecs de connexion** ou de **comptes bloqués**.
- Des **données changées** sans explication (statut, bureau, cotisations).
- Un e-mail « nouvelle connexion » de Google, GitHub ou l'hébergeur que vous n'avez pas faite.
- Le site affiche une page **inconnue**, ou n'est plus joignable.
- « Santé du site » : sauvegarde absente ou trop ancienne.

### 11.2 Le compte d'un membre est utilisé par quelqu'un d'autre
1. La paroisse (ou le bureau compétent) **réinitialise le mot de passe** du membre depuis sa
   fiche : un nouveau mot de passe provisoire est remis **en main propre**.
2. Le membre se connecte et le **change** tout de suite.
3. Le bureau regarde dans le journal ce qui a été fait au nom du membre et prévient le BNC si
   c'est sérieux.

### 11.3 Le compte d'un responsable est volé
1. **Immédiatement** : le BNC **réinitialise le mot de passe** (titulaire d'un mandat :
   réinitialisation par le **Bureau National seul**).
2. Si le doute est sérieux, **suspendre les droits** : mettre fin au mandat (guide 14), ou
   demander au mainteneur de **désactiver le compte** (§ 11.9).
3. Faire **réinitialiser la double vérification** si le téléphone est en cause (§ 11.6).
4. Lire le **journal** : qu'a-t-on fait avec ce compte depuis quand ? Corriger les données
   touchées par les voies normales (mutation, correction exceptionnelle…).
5. Si des données de membres ont été consultées ou copiées : voir § 11.8 (APDP).

### 11.4 Votre e-mail, GitHub ou compte hébergeur est volé (mainteneur)
1. Depuis un **autre appareil sûr**, changez le mot de passe de l'**e-mail** d'abord, puis de
   **GitHub** et de l'**hébergeur**. Utilisez les **codes de secours** si besoin, ou la procédure
   de récupération officielle du service.
2. **Fermez toutes les sessions** (Google : *Sécurité → Vos appareils* ; GitHub :
   *Settings → Sessions*).
3. GitHub : supprimez les **clés SSH**, **jetons** et **applications** inconnus ; regardez les
   dernières **PR fusionnées** et les **commits** sur `main`. Si du code étranger est entré, ne
   mettez **pas** le site à jour et revenez à la dernière version sûre.
4. Hébergeur : supprimez les clés SSH inconnues (`~/.ssh/authorized_keys`), changez le mot de
   passe de la base de données, puis traitez le serveur comme **compromis** (§ 11.5) si
   quelqu'un a pu y entrer.
5. Prévenez le BNC.

### 11.5 Le serveur est piraté (ou on le soupçonne)
1. **Couper l'accès** : arrêter le site (`systemctl stop siteArm`) ou demander à l'hébergeur de
   l'isoler. Afficher, si possible, une page « maintenance ».
2. **Conserver les traces** : copier les journaux (nginx, `DJANGO_DOSSIER_JOURNAUX`) avant toute
   réinstallation.
3. **Changer tous les secrets** du `.env` : `DJANGO_SECRET_KEY` (déconnecte tout le monde et
   annule les liens envoyés), mot de passe de la base, `DJANGO_JETON_COPIE_BNC`, mots de passe
   e-mail. **Ne changer `DJANGO_CLE_DOUBLE_VERIFICATION` que si elle a fuité** : sinon chaque
   titulaire devrait refaire sa double vérification.
4. **Réinstaller** sur un serveur propre (guide de maintenance § 26), à partir du **code de
   GitHub** (vérifié) et de la **dernière sauvegarde saine**, ouverte avec la clé du BNC
   (guide 16). Ne jamais réutiliser les fichiers du serveur piraté.
5. Faire changer leurs mots de passe à **tous les responsables** ; vérifier les droits.
6. Si des données personnelles ont pu fuir : § 11.8.

### 11.6 Un responsable a perdu le téléphone de la double vérification
1. Le mainteneur, sur le serveur :
   `python manage.py reinitialiser_double_verification <matricule>`
   (l'action est notée au journal).
2. Le responsable se reconnecte et **réactive** la double vérification avec son nouveau
   téléphone (*Paramètres*).
3. Si le téléphone a été **volé** : réinitialiser aussi son mot de passe (§ 11.3).

### 11.7 Un compte est bloqué après trop d'essais
- Le blocage se lève **seul après 15 minutes**. Si c'est le vrai titulaire qui a oublié son mot
  de passe : réinitialisation par son bureau.
- En cas d'urgence, le mainteneur peut lever le blocage :
  `python manage.py axes_reset_username <matricule>`.
- **Beaucoup** de comptes bloqués d'un coup = attaque probable : ne rien lever, regarder « Santé
  du site » et prévenir le BNC.

### 11.8 Des données de membres ont fui
1. Arrêter la fuite (compte coupé, serveur isolé, liste retirée du groupe WhatsApp…).
2. Évaluer : **quelles données**, **combien de membres**, **depuis quand**, **vers qui**.
3. **Prévenir l'APDP** sans tarder (obligation du Code du numérique ; contact du dossier
   `docs/apdp/dossier-apdp.md`), avec ce qui est connu et les mesures prises.
4. Prévenir les **membres concernés** si le risque pour eux est sérieux (escroquerie, usurpation).
5. Noter l'incident et les décisions dans le registre (§ 12).

### 11.9 Désactiver un compte en urgence (mainteneur)
Quand il faut couper un compte **tout de suite**, avant les démarches normales :
```
python manage.py shell -c "from apps.comptes.models import Compte; Compte.objects.filter(identifiant='AAAA-RRAS-NNNN').update(is_active=False)"
```
Le compte ne peut plus se connecter, et une session déjà ouverte avec ce compte cesse de fonctionner à la page suivante. Pour le rétablir, même commande avec `is_active=True`.
Pour **déconnecter tout le monde** (par exemple après un vol de session) :
```
python manage.py shell -c "from django.contrib.sessions.models import Session; Session.objects.all().delete()"
```
> Ces commandes passent **hors du journal du site** : notez-les dans le registre (§ 12) et
> régularisez ensuite par les voies normales (fin de mandat, réinitialisation).

### 11.10 L'ordinateur des copies ou une clé USB est volé(e) ou perdu(e)
- **Ordinateur des copies** : les sauvegardes y sont **chiffrées** ; sans la clé privée, elles
  sont illisibles. Changer le mot de passe du compte SFTP de copie chez l'hébergeur, installer le
  programme sur un nouvel ordinateur (guide de maintenance § 27).
- **Clé USB de la clé privée** : suivre le tableau « en cas de perte » du **guide 16** (nouvelle
  paire de clés si la phrase secrète a pu être vue).

---

## 12. Registre des incidents (modèle)

À tenir par le BNC (cahier ou fichier), une ligne par incident :

| Date et heure | Qui l'a vu | Ce qui s'est passé | Actions faites (par qui, à quelle heure) | Données touchées | APDP prévenue ? | Clos le |
|---|---|---|---|---|---|---|
| | | | | | | |

---

## 13. En résumé

1. **Double vérification** partout (e-mail, GitHub, hébergeur, site).
2. **Un mot de passe différent par compte**, rangé dans un gestionnaire.
3. **Ne jamais donner** un mot de passe ou un code, à personne.
4. **Le moindre droit**, et la fin des mandats le jour du départ.
5. **Lire le résumé du lundi** et le journal chaque mois.
6. **Une sauvegarde chiffrée au Bénin** et une clé du BNC bien gardée.
7. En cas d'incident : **noter, couper, changer les secrets, restaurer, prévenir.**
