# Diagnostic du 21/12/2026 — contrôle de sécurité complet

Contrôle demandé par le mainteneur le 21/12/2026, sur la version de la PR #42 (bfeac99).

## Résultat en bref
**Aucune faille trouvée.** Aucun correctif de code n'est nécessaire. Les points ouverts sont
organisationnels (clé du BNC, essai Windows, vrai hébergeur).

## Contrôles automatiques
| Outil | Ce qu'il vérifie | Résultat |
|---|---|---|
| `manage.py check --deploy` (réglages de production : DEBUG faux, vraie clé, HTTPS) | Réglages de sécurité de Django | **Aucune remarque** (2 avertissements volontairement écartés : `axes.W006`, et la liste HSTS « preload », engagement difficile à annuler) |
| `pip-audit -r requirements.txt` | Failles connues des bibliothèques Python | **Aucune** |
| `npm audit` (outil des PDF, hors site) | Failles connues de l'outil Node | **Aucune** |
| `bandit` (23 401 lignes, hors tests et migrations) | Erreurs de sécurité classiques dans le code | 0 grave, 4 moyennes, 7 faibles : **toutes examinées, aucune réelle** (détail ci-dessous) |
| Démarrage sans réglage obligatoire | Le site refuse de démarrer en production sans `DJANGO_SECRET_KEY`, `DJANGO_SITE_URL`… | Conforme |

Django 5.2.20 est la dernière version de la branche 5.2 (suivie jusqu'en avril 2028).

## Remarques de bandit examinées une à une
- **`mark_safe` dans `courrier/views.py` (aperçu et détail d'un courrier), 4 remarques « moyennes »** :
  le texte passe d'abord par `services.mise_en_forme`, qui échappe tout (`<`, `>`, `&`) avant
  d'ajouter les seules balises `<b>`, `<i>`, `<u>`, toujours bien imbriquées. Un test le vérifie
  (`courrier/tests/test_lot_18_11_b.py` : `<script>` devient `&lt;script&gt;`). En plus, la
  politique de contenus (CSP avec jeton) bloquerait tout script injecté. **Pas de faille.**
- **`|safe` dans `publications/information.html`** : même fonction (`texte_html`), donc même
  protection. **`|safe` du QR de la double vérification** : image SVG fabriquée par le site
  (segno), sans texte saisi. **Pas de faille.**
- **`escape` de `xml.sax.saxutils`** (2 faibles) : sert à échapper le texte, pas à lire du XML.
  **Fausse alerte.**
- **« Mot de passe écrit dans le code »** (4 faibles) : noms de clés de session, valeur vide par
  défaut, et clé de développement utilisée seulement en mode DEBUG ou en test (refusée en
  production). **Fausses alertes.**
- **Hasard non cryptographique dans `peupler_demo`** : données fictives du site d'essai seulement.
  **Sans effet.**

## Relecture ciblée
- **Seule vue sans protection CSRF** : `securite/views.py::copie_recue` (accusé du programme
  Windows du BNC). Elle exige le jeton `DJANGO_JETON_COPIE_BNC` (comparaison à temps constant),
  n'accepte que des noms de fichiers et empreintes au bon format, n'ouvre aucune donnée et répond
  « introuvable » si le jeton n'est pas réglé. **Conforme.**
- **Aucune requête SQL écrite à la main** (`raw`, `extra`, `cursor`) dans le code du site.
- Cookies `Secure` et `HttpOnly`, HSTS 1 an, redirection HTTPS, `X-Frame-Options: DENY`,
  `nosniff`, déconnexion après 2 h d'inactivité : en place.

## Points ouverts (hors code)
- **N2** : le BNC doit désigner les deux détenteurs de la clé de sauvegarde et la créer (guide 16).
  Sans elle, pas de sauvegarde chiffrée ni d'essai de restauration.
- **N7** : premier essai du programme de copie sur l'ordinateur Windows du BNC.
- **Vrai hébergeur** : certificat HTTPS, secrets dans `.env`, `DJANGO_SITE_DEMO` désactivé, puis
  refaire `check --deploy` sur place.
- **N5** : limite de 5 vérifications par jour, à revoir à l'usage.
- **Comptes** : rappeler aux responsables des mots de passe solides et la double vérification.

## Guide 17 « Se protéger »
Écrit le même jour à la demande du mainteneur (`docs/guides/17-se-proteger.md`) : comptes
personnels (e-mail, GitHub, hébergeur, mots de passe, SIM), appareils, hameçonnage, réglages du
serveur (SSH par clé, pare-feu, `.env` en 600), protection de `main`, contrôle de l'intérieur par
le BNC, calendrier de sécurité et **fiche incident** (compte volé, serveur piraté, téléphone perdu,
fuite de données → APDP, désactivation d'urgence d'un compte) avec registre des incidents.

## Commandes utilisées
```
DJANGO_DEBUG=False DJANGO_SECRET_KEY=<aléatoire> DJANGO_ALLOWED_HOSTS=exemple.bj \
  DJANGO_SITE_URL=https://exemple.bj DJANGO_CLE_DOUBLE_VERIFICATION=<aléatoire> \
  python manage.py check --deploy
pip-audit -r requirements.txt
bandit -q -r apps config -x '*/tests/*,*/migrations/*'
(cd outils/documents-pdf && npm audit --omit=dev)
```
