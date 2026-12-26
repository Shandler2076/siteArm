# Diagnostic du 26/12/2026 — territoire 2027

## Ce qui change
- Le territoire provisoire du 10/11/2026 (13 régions, 87 circuits, 427 paroisses) est remplacé par
  celui du *Répertoire des paroisses 2027* : **16 régions, 113 circuits, 388 paroisses**
  (`apps/organisation/data/territoire_2027.json`, détail dans `docs/donnees/regions-circuits-paroisses.md`).
- Togo et Côte d'Ivoire-Gabon : retirés, sur décision du mainteneur (26/12/2026).
- Codes 01 à 16 dans l'ordre des pages du répertoire (le livret numérote deux régions « V »).
- Plateau II : deux circuits « Tatonnonkon » dans le répertoire, enregistrés « TATONNONKON 1 » et
  « TATONNONKON 2 » en attendant leurs vrais noms.

## Données personnelles
- Le répertoire contient les noms, titres et téléphones des responsables de chaque paroisse : rien de
  cela n'est repris. Un test (`test_aucun_nom_ni_telephone_de_responsable`) vérifie que le fichier
  du territoire ne contient ni numéro de téléphone ni titre de responsable.
- Aucune nouvelle donnée ni finalité : le dossier APDP et la page « Protection des données » ne changent pas.

## Effets sur les sites
- Aucun vrai membre n'est encore enregistré : les codes de région peuvent encore être fixés.
- Site d'essai : `charger_territoire` refuse de renommer une région déjà enregistrée (« HOULENOU » →
  « HOULENOU A »). Pour passer au territoire 2027, il faut le remettre à zéro avec
  `reinitialiser_demo --oui --base <base>` (données fictives seulement), sur décision du mainteneur.
- Essai local : chargement (16 / 113 / 388), relance sans doublon, `peupler_demo` sur le nouveau
  territoire : tout fonctionne.

## Tests à retardement corrigés
- 11 tests des événements échouaient depuis le 25/12/2026 : ils créaient un événement daté en dur du
  24/12/2026, désormais passé (autorisation « plus valable »). Le site n'était pas en cause. Les dates
  de ces tests sont portées au 24/12/2099 ; de même pour un test daté du 10/01/2027
  (`test_avis_sans_blocage.py`), qui aurait échoué dans deux semaines.

## Contrôles
- Tests ciblés `apps/organisation` : verts ; suite complète PostgreSQL : voir la PR.
- `ruff check .` : sans remarque.

## Points ouverts
- Vrais noms des deux circuits « Tatonnonkon » (Église).
- Repris des diagnostics précédents : clé du BNC et ses détenteurs (N2), limite des 5 vérifications
  par jour (N5), essai sur l'ordinateur Windows du BNC (N7), hébergeur définitif, premier essai de restauration.
