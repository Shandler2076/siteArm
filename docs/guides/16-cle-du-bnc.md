# Guide 16 — La clé du Bureau National de Commandement (sauvegardes)

*Pour : le mainteneur et les deux personnes désignées par le Bureau National de Commandement
(BNC). Établi le 21 décembre 2026 (point N2 du diagnostic).*

## À quoi sert cette clé ?

Chaque nuit, le site fait une sauvegarde **chiffrée**. Elle part ensuite chez l'hébergeur, puis
sur le disque du BNC au Bénin. Le chiffrement utilise une paire de clés :

| Partie | Où elle se trouve | Ce qu'elle permet |
|---|---|---|
| **Clé publique** (`cle-sauvegarde-bnc.asc`) | Sur le serveur. On peut la montrer sans danger. | **Fermer** les sauvegardes. |
| **Clé privée** + sa **phrase secrète** | **Seulement** sur deux clés USB et dans la mémoire de deux personnes. | **Ouvrir** les sauvegardes. |

> **Règle d'or.** Sans la clé privée **et** sa phrase secrète, aucune sauvegarde ne peut être
> ouverte, même par le mainteneur. Si les deux copies sont perdues, toutes les sauvegardes sont
> perdues. À l'inverse, la clé privée ne doit **jamais** rester sur le serveur, sur l'ordinateur
> qui récupère les copies, ni sur le disque des sauvegardes : un voleur aurait alors tout.

## Qui la garde ? (décision du BNC)

- **Deux personnes au moins**, désignées par le BNC (par exemple le Président et le Secrétaire
  national, ou le mainteneur). Chacune connaît la phrase secrète.
- **Deux clés USB**, rangées dans deux lieux différents (un coffre au siège, un autre lieu sûr).
- La phrase secrète est aussi écrite sur papier, **sous enveloppe scellée**, rangée **à part**
  des clés USB.
- Noter dans le registre du BNC : qui détient quoi, depuis quand. Revoir à chaque changement de
  bureau.

## Créer la paire de clés (une seule fois, environ 20 minutes)

Il faut un ordinateur Windows de confiance (de préférence sans Internet pendant l'opération),
deux clés USB neuves et le programme gratuit **Gpg4win** (site officiel gpg4win.org ;
il installe **Kleopatra**).

1. Ouvrez **Kleopatra** → **Fichier** → **Nouvelle paire de clés** → **Créer une paire de clés
   OpenPGP personnelle**.
2. Nom : `Sauvegardes siteArm — BNC` ; adresse : l'adresse e-mail officielle du BNC.
3. **Paramètres avancés** : choisissez **ECC (ed25519 + cv25519)** ou **RSA 4096 bits** ;
   décochez la date d'expiration (ou mettez 5 ans et notez la date de renouvellement).
4. Saisissez une **phrase secrète longue** : au moins 6 mots sans lien entre eux (par exemple
   tirés au dé), jamais une phrase connue, jamais un mot de passe déjà utilisé ailleurs.
5. **Exportez la clé publique** : clic droit sur la clé → **Exporter…** → enregistrez
   `cle-sauvegarde-bnc.asc`. Ce fichier est remis au mainteneur, qui le pose sur le serveur.
6. **Sauvegardez la clé privée** : clic droit → **Sauvegarder les clés secrètes…** → enregistrez
   `cle-privee-bnc.asc` **sur la première clé USB**, puis copiez-le **sur la seconde**.
7. Notez **l'empreinte** de la clé (40 caractères, onglet « Détails ») sur la feuille du registre
   et sur l'enveloppe : elle permet de vérifier plus tard qu'on a la bonne clé.
8. **Retirez la clé privée de l'ordinateur** : clic droit → **Supprimer** → confirmez. Videz la
   corbeille. Vérifiez qu'aucune copie de `cle-privee-bnc.asc` ne reste sur l'ordinateur.

Ne jamais envoyer la clé privée ni la phrase secrète par e-mail, WhatsApp, SMS ou dans une
conversation, même avec le mainteneur.

## Vérifier que tout fonctionne (le jour même, puis chaque mois)

1. Le mainteneur pose la clé publique sur le serveur (`CLE_PUBLIQUE_SAUVEGARDE`, guide de
   maintenance § 26) et lance une sauvegarde à la main.
2. Sur un ordinateur de confiance, une personne désignée importe **temporairement** la clé privée
   depuis une clé USB (Kleopatra → **Importer…**), puis ouvre la dernière sauvegarde (double clic
   sur le fichier `.gpg`, phrase secrète demandée). L'essai complet de restauration
   (`deploiement/serveur/essai_restauration.sh`) se fait sur un ordinateur Linux, chaque mois.
3. **Après l'essai, supprimez de nouveau la clé privée** de l'ordinateur (étape 8 ci-dessus).

Chaque année : brancher chaque clé USB et vérifier qu'elle se lit encore (une clé USB peut
s'abîmer avec le temps). Remplacer celle qui donne une erreur par une nouvelle copie.

## En cas de problème

| Situation | Que faire |
|---|---|
| Une clé USB est perdue ou volée | Prévenir le mainteneur. Créer une **nouvelle** paire de clés, poser la nouvelle clé publique sur le serveur. Les anciennes sauvegardes restent fermées par l'ancienne clé : garder l'ancienne clé privée (deuxième clé USB) jusqu'à ce qu'elles soient effacées (au plus 12 mois). |
| La phrase secrète est oubliée par tous | Les sauvegardes déjà faites ne peuvent plus être ouvertes. Créer tout de suite une nouvelle paire de clés et refaire une sauvegarde. |
| Une personne détentrice quitte sa fonction | Changer la phrase secrète (Kleopatra → **Changer la phrase secrète**, sur un ordinateur de confiance, à partir d'une clé USB), refaire les deux copies, mettre à jour le registre. |
| La clé expire | La prolonger dans Kleopatra (**Modifier la date d'expiration**), réexporter la clé publique et la remettre au mainteneur. |
