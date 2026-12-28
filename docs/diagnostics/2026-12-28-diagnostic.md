# Diagnostic du 28/12/2026 — accueil et liste publique du territoire

## Ce qui change
- Accueil : « Notre organisation » reçoit le texte du mainteneur (chiffres tirés du territoire
  chargé) ; « Notre organisation », « L'espace des membres » et « Informations » sont centrés.
- Les trois chiffres (régions, circuits, paroisses) ouvrent la nouvelle page publique
  `/territoire/?vue=regions|circuits|paroisses` (`apps/organisation/views.py::territoire`).

## Sécurité et données
- Page publique, sans connexion : **noms d'unités seulement** (code et nom de région, noms de circuits
  et de paroisses), aucune donnée de personne ; unités fermées jamais affichées. Le dossier APDP et la
  page « Protection des données » ne changent pas.
- Paramètre `vue` limité à trois valeurs ; toute autre valeur revient aux régions (test).

## Lenteur
- Territoire 2027 complet : 1 requête et 7 ko (régions), 2 requêtes et 15 ko (circuits),
  3 requêtes et 35 ko (paroisses). Test : au plus 8 requêtes par vue.

## Contrôles
- Tests ciblés (`apps/organisation`, accueil) : verts ; suite complète PostgreSQL : voir la PR.
- `ruff check .` : sans remarque.

## Points ouverts
- Vrais noms des deux circuits « Tatonnonkon » (Église).
- Clé du BNC et ses détenteurs (N2), limite des 5 vérifications par jour (N5), essai sur
  l'ordinateur Windows du BNC (N7), hébergeur définitif, premier essai de restauration.
- Exception `pip-audit` pour Pillow (GHSA-rr9w-vmjp-9cg9) à retirer dès qu'une version corrigée paraît.
