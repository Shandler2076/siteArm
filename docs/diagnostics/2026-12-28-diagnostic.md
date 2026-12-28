# Diagnostic du 28/12/2026 — accueil et liste publique du territoire

## Ce qui change
- Accueil : « Notre organisation » reçoit le texte du mainteneur (chiffres tirés du territoire
  chargé) ; « Notre organisation », « L'espace des membres » et « Informations » sont centrés.
- Les trois chiffres (régions, circuits, paroisses) ouvrent la nouvelle page publique
  `/territoire/?vue=regions|circuits|paroisses` (`apps/organisation/views.py::territoire`).

- Empreinte du concepteur (choix du mainteneur : A + B + C + F, pseudo « Shandler2076 ») : mention en
  bas de chaque page, page publique `/a-propos/`, créateur inscrit dans les propriétés de tout PDF et
  classeur Excel (`apps/comptes/conception.py::nouveau_pdf` / `nouveau_classeur`, courrier compris),
  fichier `AUTEURS.md`. Un test refuse toute création de PDF ou de classeur qui ne passe pas par là.

- Territoire : le territoire Ifesowopo du Nigeria est retiré (décision du mainteneur) : **15 régions,
  109 circuits, 374 paroisses**, Bénin seulement. Migration `organisation/0002_fermer_ifesowopo` : là
  où la région 16 était déjà chargée (site d'essai), elle est **fermée** avec ses 4 circuits et
  14 paroisses, jamais effacée ; le code 16 reste pris. Le texte « territoire national béninois » de
  l'accueil devient exact.

## Sécurité et données
- Page publique, sans connexion : **noms d'unités seulement** (code et nom de région, noms de circuits
  et de paroisses), aucune donnée de personne ; unités fermées jamais affichées. Le dossier APDP et la
  page « Protection des données » ne changent pas.
- L'auteur officiel des documents reste « Armée du Salut du Bénin » (courrier : le bureau expéditeur) ;
  seul le champ « Créateur » porte le pseudo. Aucune donnée personnelle nouvelle.
- Paramètre `vue` limité à trois valeurs ; toute autre valeur revient aux régions (test).

## Lenteur
- Territoire 2027 complet (avant le retrait de la région 16) : 1 requête et 7 ko (régions), 2 requêtes et 15 ko (circuits),
  3 requêtes et 35 ko (paroisses). Test : au plus 8 requêtes par vue.

## Contrôles
- Tests ciblés (`apps/organisation`, accueil) : verts ; suite complète PostgreSQL : voir la PR.
- `ruff check .` : sans remarque.

## Points ouverts
- Vrais noms des deux circuits « Tatonnonkon » (Église).
- Clé du BNC et ses détenteurs (N2), limite des 5 vérifications par jour (N5), essai sur
  l'ordinateur Windows du BNC (N7), hébergeur définitif, premier essai de restauration.
- Exception `pip-audit` pour Pillow (GHSA-rr9w-vmjp-9cg9) à retirer dès qu'une version corrigée paraît.
