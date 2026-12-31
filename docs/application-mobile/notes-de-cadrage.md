# Application mobile « Programmes de culte » — notes de cadrage

> Notes prises au fil des échanges avec le mainteneur (KOUDAKPO Thoovi Marc Aurel).
> Rien n'est encore décidé tant que ce n'est pas marqué **[décidé]**.
> Les propositions de Claude sont marquées **[proposition]**.

## 1. Ce que le mainteneur a dit (échange du 14/11/2026)

### But
- Application mobile pour l'église (Armée du Salut).
- Fonction principale : **générer les programmes de culte**, vite (≈ 10 minutes max pour un
  programme ou un pamphlet).

### Types de culte
- Plusieurs types, chacun avec **son format propre** : veillées de prière, cultes dominicaux,
  cultes de fête, cultes de fête de l'Armée du Salut, etc. — **liste complète à établir**.

### Remplissage guidé
- On choisit un type de culte → l'application présente les **rubriques une à une, dans l'ordre**.
- Pour chaque rubrique : numéro du cantique, officiant (rémission des péchés, 1re lecture,
  2e lecture…), annonces, etc.

### Cantiques (« le plus grand travail »)
- Les cantiques sont **dans l'application** (et sur le site).
- Recherche **par numéro ou par titre** → « numéro + titre » s'inscrit directement dans le
  programme / pamphlet.
- Recueils : **cantiques Gun (Goun)** et **cantiques Yoruba** pour commencer ; français peut-être plus tard.

### Chants spéciaux
- Chants qui ne sont pas des cantiques du recueil.
- Ajout rapide **par photo ou capture d'écran** du texte, inséré dans le pamphlet.

### Quatre documents produits
| Document | Contenu |
|---|---|
| **Programme** | ordre complet, tous les officiants, cantiques, annonces… |
| **Mini-programme** | sans la liste des officiants à l'avance |
| **Pamphlet** | les textes des chants, avec le déroulé |
| **Mini-pamphlet** | uniquement les textes des chants, petit PDF téléchargeable |

### Méthode de travail
- Tout enregistrer au fur et à mesure ; travailler **dans l'ordre**, tout mettre en place avant
  de commencer à coder.

### Échange 2 (14/11/2026)
- Pour l'instant, **c'est l'application personnelle du mainteneur**. Elle n'a **aucun lien avec le site des membres**.
- Plus tard : **vente** de l'application, avec un **code par acheteur** pour empêcher le partage
  (modalités à décider ; pas prioritaire).
- **Textes des cantiques** (Goun et Yoruba) : le mainteneur les fournira lui-même **en version
  numérique**, le moment venu. Claude ne les saisit pas.

### Échange 3 (14/11/2026)
- **Droits sur les textes :** le mainteneur **a le droit** d'utiliser et d'inclure les textes des
  cantiques, y compris dans une version vendue.
- L'application est **pour l'Église en général, pas seulement pour l'Armée du Salut**. Elle est
  **complètement indépendante** du site des membres : on ne mélange pas.
- **Formats :** chaque culte a son format. Ces formats sont **intégrés et paramétrés** dans
  l'application. On pourra peut-être les **modifier ensuite**, ou exporter le programme en **Word**
  pour le retoucher. Ce point sera discuté plus tard.

### Échange 4 (14/11/2026) — gagner de l'argent
- Les modèles réels arrivent **la semaine prochaine** (rappel programmé le lundi 16/11/2026).
- Le mainteneur constate que les applications de cantiques existantes servent **seulement à lire**.
  Aucune ne **produit de programmes ni de pamphlets**. C'est la différence de son application.
- Les textes des cantiques sont publics.
- **Idée du mainteneur :** ouvrir un **centre d'impression**. Il produit le programme ou le pamphlet
  puis l'imprime : un prix pour la production, un prix pour l'impression.

### Pistes de revenus **[propositions de Claude, à discuter]**
1. **Imprimerie (idée du mainteneur)** : commencer par un **partenariat avec des imprimeurs
   existants** (commission) avant d'acheter du matériel. Cela permet de tester la demande sans
   risque.
2. **Cérémonies familiales** : obsèques, mariages, baptêmes, actions de grâce. Les familles paient
   déjà pour des programmes imprimés, souvent avec photo. C'est sans doute le marché le plus
   rentable, à l'unité.
3. **Formule gratuite + formule payante** : lecture des cantiques et mini-pamphlet gratuits (avec la
   mention de l'application). Programme complet, logo de la paroisse, sans mention et export Word
   payants. Paiement **mobile money**.
4. **Abonnement par paroisse** (mois ou année) pour le secrétariat ou la chorale.
5. **Plusieurs Églises et plusieurs recueils** : les Églises qui chantent en Goun et en Yoruba sont
   nombreuses. Chaque nouveau recueil élargit le marché.
6. **Revendeurs** : secrétaires de paroisse ou imprimeurs qui vendent des codes contre commission.
7. **Projection** : afficher les chants sur un écran ou un vidéoprojecteur pendant le culte.

### Échange 5 (14/11/2026) — comment on fait aujourd'hui
- Dans la paroisse du mainteneur, le programme se fait **sur papier, dans un cahier**.
- C'est souvent le **maître de chœur** qui le prépare. Il passe du temps à **fouiller** dans les
  applications de cantiques ou dans les recueils papier, puis à **choisir, aligner et changer** les
  chants. Il réfléchit aussi aux officiants si besoin.
- C'est pareil pour les cérémonies (obsèques, mariages…).
- **Conclusion [proposition] :** l'utilisateur principal est le **maître de chœur**. La difficulté
  principale, c'est de **trouver et d'arranger les chants**. C'est sur ce point que l'application
  doit être la meilleure (recherche instantanée, changement et déplacement d'un chant en un
  geste), avant même les officiants.

### Échange 6 (14/11/2026) — ce qui guide le choix des chants
- Le choix dépend :
  - du **type de culte** (dominical, fête…) ;
  - des **textes** (lectures bibliques) ;
  - de la **place dans le culte** : certains chants ne servent qu'à ouvrir le culte, d'autres vont
    avant la 1re lecture, après la 2e lecture, etc.
- Le mainteneur fournira **beaucoup d'exemplaires** de programmes réels.
- **Deux modes [décidé] :**
  1. **Automatique** : l'application génère seule un programme complet.
  2. **Manuel** : le maître de chœur choisit lui-même chaque chant à chaque place.
- **[proposition]** Le mode automatique produit une *proposition* que le maître de chœur ajuste
  ensuite sur le même écran (remplacer, déplacer). Les deux modes n'en font qu'un en pratique.
- **[proposition]** Les exemplaires servent à apprendre **quels chants vont à quelle place** et
  pour quel culte. Chaque cantique reçoit des étiquettes (places possibles, thèmes, fêtes).

### Échange 7 (14/11/2026) — calendrier des lectures ; PC ou mobile
- L'Église du mainteneur a un **calendrier des lectures** couvrant toute l'année, du 1er janvier au
  31 décembre. Il est donné par le **pamphlet du 25 décembre**, qui fixe les lectures de l'année
  suivante.
  - **[proposition]** Chaque année, on saisit ou on importe ce calendrier dans l'application. Le mode
    automatique part alors de la date pour connaître les lectures. Les autres Églises auront
    leur propre calendrier, ou pas de calendrier du tout (saisie manuelle des lectures).
- **Nouvelle idée du mainteneur :** une application **installée sur son PC**. C'est lui qui produit
  les programmes et les pamphlets pour les clients, en association avec un imprimeur.
- Il garde aussi l'option d'une **application mobile à vendre**. → Analyse des deux possibilités
  demandée (voir réponse de Claude, échange 7).

### Échange 8 (14/11/2026) — option A retenue
- **[décidé] Option A d'abord** : application **sur le PC du mainteneur**. Il produit lui-même
  les programmes et les pamphlets pour ses clients. La version mobile à vendre (option B) viendra
  plus tard, sur le même cœur.
- **[proposition]** Technique : un même code pour Windows maintenant et Android plus tard
  (par exemple Flutter).
- **Déroulement d'une commande :**
  1. Le client, qui peut être n'importe qui, en ligne, envoie sa demande **par WhatsApp**.
  2. Le mainteneur conçoit le programme ou le pamphlet en **5 minutes environ**.
  3. Il envoie le **PDF** au client.
  4. Ensuite, au choix : le client **imprime lui-même**, ou le mainteneur **imprime** (avec
     l'imprimeur partenaire) **et livre**.
- **[proposition]** Deux sorties PDF par document : une **légère pour WhatsApp** (lecture sur
  téléphone) et une **prête à imprimer** (format et pliage à préciser avec les exemplaires).

### Échange 9 (14/11/2026) — ce que le client envoie
- Le client peut préparer son programme sur une feuille. Ce qu'il envoie se résume à :
  - les **numéros des cantiques**, en précisant **Goun ou Yoruba** ;
  - la **liste des officiants**.
- **Concurrence actuelle :** les **centres de saisie**, où quelqu'un tape tout un par un. L'avantage
  du mainteneur est la **rapidité** : l'application sort le document en très peu de temps.
- **[proposition] Saisie rapide :** coller ou taper d'un coup une liste du genre
  `G12, G45, Y230, G7`. L'application retrouve chaque cantique, l'affiche avec son titre et
  son texte, et le place dans l'ordre des rubriques du culte. Les officiants se collent de la
  même façon, un par ligne.
- **[proposition]** La lecture automatique d'une **photo écrite à la main** n'est pas
  prévue au départ : elle n'est pas assez fiable. Elle reste prévue pour les **textes
  imprimés** (chants spéciaux).

### Échange 10 (14/11/2026) — photos, mélange des recueils, lectures
- Si le client envoie une **photo**, le mainteneur la transforme lui-même en texte avec une
  **application externe**, ou relit simplement les informations. **[décidé]** Pas de lecture
  de photo dans notre application pour les demandes des clients.
- Le mainteneur n'a besoin **que des numéros**. L'application a tous les cantiques en mémoire :
  on tape un numéro et elle sort **le titre et le texte complet**.
- **Mélange des recueils dans un même culte : Goun, Yoruba et français.** → Le recueil **français**
  entre aussi dans le projet (texte à fournir).
  - **[proposition]** Une lettre devant le numéro pour éviter toute confusion : `G` = Goun,
    `Y` = Yoruba, `F` = français (ex. `G12`, `Y45`, `F230`), avec un recueil par défaut quand
    on tape le numéro seul.
- Les **noms des officiants** sont tapés rapidement par le mainteneur.
- **Lectures :** le calendrier sert **uniquement aux cultes dominicaux**. Pour les **fêtes**, les
  lectures sont choisies par les devanciers ou les chargés de paroisse, et elles figurent
  **rarement** dans le pamphlet. **[proposition]** Pour les fêtes, le champ « lectures » est
  facultatif et saisi à la main.

### Échange 11 (14/11/2026) — obsèques et pages de couverture
- Mariages : rare. **Obsèques : fréquent** (cultes d'enterrement).
- Les pamphlets ont souvent besoin d'une **page de couverture en couleur, soignée**, avec :
  - des **photos** : défunt, chargé de paroisse, chorale… ;
  - des **logos** sur la première page.
- **[décidé]** L'application génère **plusieurs modèles de couverture**. Le mainteneur les
  **soumet au client**, qui choisit rapidement.
- Le client envoie les **photos à insérer** (chorale, etc.).
- **[proposition]** Les modèles de couverture sont produits automatiquement à partir des mêmes
  photos et textes (plusieurs mises en page et couleurs). On les envoie au client sur WhatsApp
  sous forme d'**images d'aperçu côte à côte**, et il répond « le 2 ».

### Échange 12 (14/11/2026) — clients ponctuels
- Les clients sont surtout des **demandes ponctuelles** : des familles et des parents, à
  l'occasion de **fêtes ou de cérémonies**.
- **[décidé]** **Pas de fiche client.** Les photos ne sont **pas gardées** après la commande.
- Les photos, la couverture et les logos sont nécessaires pour les **obsèques** et pour les
  **pamphlets de fêtes**.
- **[proposition]** On garde seulement une petite **bibliothèque de logos** (logos d'Églises
  et de paroisses qui reviennent). Les photos des clients sont effacées une fois la commande
  livrée.

### Échange 13 (14/11/2026) — recueil français
- **[décidé]** Le recueil **français n'est pas disponible** pour l'instant. On se concentre sur
  les recueils **Goun et Yoruba**, disponibles partout (applications, papier).
- Si un chant en français est nécessaire, il est inséré comme un **chant spécial** (photo ou
  texte), comme les autres chants hors recueil.
- ~~Notation `G12` / `Y45`~~ → remplacée à l'échange 17 (affichage `CANT. GUN` / `CANT. YOR`).

### Échange 14 (18/11/2026) — liste des types de culte
Document reçu : `documents-recus/01-liste-types-de-culte.jpg` (liste manuscrite).
Corrigé par le mainteneur (orthographe Goun : le point sous la lettre change le son —
ọ = « o ouvert », ẹ = « è », ṣ = « ch ») :

| | Type de culte | Sens / précisions |
|---|---|---|
| a | **Culte dominical** | Lectures tirées du calendrier annuel. |
| b | **Aïsun** | **Veillée de prière**, deux sortes : **veillée d'enterrement** (souvent du jeudi soir au vendredi matin) et **veillée simple**. |
| c | **Isọji** | **Séances de prière intenses**, avec un programme particulier. Elles se font en série (**3, 7, 21 fois**…). Parfois intégrées en plein culte. |
| d | **Sọdodovi** | **Fête d'adoption**. |
| e | **Fêtes ordinaires** | Actions de grâce, Pâques, fêtes de groupement (femmes…), etc. Tout est regroupé ici. **L'intitulé et les dates sont saisis librement.** Pas de Noël ni d'anniversaire dans la liste. |
| f | **Sinsẹn Ọṣio didi tọn** | **Culte d'enterrement** : le culte qui précède l'inhumation, le samedi matin. |
| g | **Gbigbọ de jẹte** (point sous le premier e seulement) | **Sortie de transe**. |

- **[décidé] Isọji :** pas de notion de série. On génère **un programme à chaque séance**, au besoin, comme pour les autres cultes.
- **Obsèques** = type **f** (culte d'enterrement) + type **b** (veillée d'enterrement).
- **[proposition] Conséquence technique :** l'application, ses écrans et ses PDF doivent afficher
  correctement les lettres Goun et Yoruba à point souscrit (ẹ, ọ, ṣ…) et les accents. La recherche
  doit trouver « Sọdodovi » même si l'on tape « sododovi ».

### Échange 15 (18/11/2026) — premier exemplaire
- Reçu : programme réel présenté comme **fête d'adoption** → analyse détaillée dans
  `format-02-programme-fete-adoption.md`.
- L'Église du mainteneur est la **Congrégation Chrétienne de l'Ordre Sacré Éternel des Chérubins et
  Séraphins (Mont-Sion)**.

### Échange 16 (18/11/2026) — précisions sur l'exemplaire
- **[décidé]** C'est bien une **fête d'adoption**, cumulée ici avec une action de grâce. **Toutes les
  fêtes** (adoption, action de grâce, fêtes ordinaires) ont **le même format de programme**.
- **[décidé]** L'**en-tête et l'intitulé** sont **proposés** par l'application mais **toujours modifiables**
  par celui qui remplit (ex. « culte d'Action de grâce et de reconnaissance à Dieu »).
- `CGN` = **Cantique Goun** (code utilisé dans l'exemplaire, mais de façon incohérente : CGN, CN…).
- `(PM)` : particularité du recueil, à comprendre quand le recueil sera fourni.
- **[décidé]** Un même numéro peut avoir **plusieurs versions : A, B, C** (ex. `596(A)`). Un cantique
  s'identifie donc par **numéro + lettre facultative**.
- Le dépôt `siteArm` **n'est pas public** : les exemplaires peuvent y rester.
- **[décidé]** Les **noms et titres (grades)** des officiants sont **saisis à la main**.

### Échange 17 (18/11/2026) — rubriques et codes des recueils
- **[décidé]** Pour une fête, la liste est **toujours (presque) la même** : les **24 rubriques classiques**.
  L'application les propose d'office. Celui qui remplit **peut modifier, ajouter, retirer ou déplacer**
  une rubrique si nécessaire. La numérotation se refait automatiquement.
- **[décidé] Codes des recueils affichés dans les documents :**
  - **`CANT. GUN`** = Cantique Goun ;
  - **`CANT. YOR`** = Cantique Yoruba.
  (On n'imite pas les codes incohérents des programmes actuels : CGN, CN…)
- **[décidé]** Pour taper vite, des raccourcis de saisie : `G596A` → affiché
  « CANT. GUN N° 596(A) », `Y45` → « CANT. YOR N° 45 ».

### Échange 18 (18/11/2026) — culte dominical
- Le **culte dominical** reprend le format des fêtes, **sauf** (numéros tels qu'imprimés sur l'exemplaire) :
  - **[décidé] retirés :** n° 16 *Ouverture de Rideau*, n° 17 *Antienne*, n° 18 *Allaga lè yiylo*
    (les *Quêtes*, n° 15, restent) ;
  - **facultatif :** n° 19 *Oflin mehe sio oylo le ton* : proposé d'office, on peut le retirer selon
    le jour.
- **[décidé]** Les lectures viennent **directement du calendrier annuel**.

### Échange 19 (18/11/2026) — langue des rubriques et clavier Goun
- L'exemplaire **mélange les langues** dans les libellés (Sanctus, Procession en français ; Ohan tintan
  en Goun). **[décidé] Pas de mélange :** au début du programme, on choisit la **langue des
  rubriques**, **français** ou **Goun**, et **toutes** les rubriques (et sous-rubriques) suivent.
- Les libellés sont proposés dans la langue choisie, mais **toujours modifiables** (ex. les
  sous-rubriques de la prière n° 11).
- **[décidé] Clavier Goun à l'écran :** des boutons pour les lettres absentes du clavier AZERTY :
  ẹ, ọ, ṣ (point souscrit), voyelles avec accent grave, aigu, circonflexe (ì, í, î…), etc.
- Il faut donc **chaque rubrique en deux versions** (Goun et français) → tableau à compléter :
  `rubriques-fetes-goun-francais.md`.

### Échange 20 — exigences de design des pamphlets
- **[décidé]** On se concentre sur le **Goun et le français** (pas de Yoruba pour les rubriques
  pour l'instant).
- Rappel du vocabulaire : **pamphlet** = programme + **textes des chants**.
- Le mainteneur fournira bientôt les **textes des cantiques** et les **applications de cantiques
  qu'il a lui-même réalisées**.
- **Programme** (1 page) : pas de difficulté particulière.
- **Pamphlet : jusqu'à 100 modèles par type de culte.** Designs **raffinés, élégants**, en harmonie
  avec les réalités et les couleurs de l'Église.
  - **Page de garde** : plusieurs modèles. Quand toutes les informations sont saisies, l'application
    **propose tous les modèles** et le client choisit.
  - **Intérieur** : rompre avec la présentation traditionnelle des textes de chant. Même **sans
    couleur**, la mise en page doit **attirer le lecteur**. Une version en couleur sera aussi proposée.
  - Claude doit chercher largement l'inspiration (web) et travailler en **expert du design**.
    Il doit demander toutes les ressources nécessaires.
- **[proposition] Comment obtenir 100 modèles de qualité :** pas 100 dessins faits un par un, mais
  un **système de design combinable**, par exemple :
  ~10 mises en page de couverture × ~6 palettes de couleurs × 2 jeux de polices × options
  (ornements, cadre, photo ronde ou pleine page) = plus de 100 modèles cohérents. Chaque
  combinaison est vérifiée pour rester belle. L'intérieur suit le même principe : quelques
  styles de présentation des chants (strophes numérotées, refrain mis en valeur, lettrines,
  filets, deux colonnes…) qui s'accordent avec la couverture choisie.
- **[proposition]** Les modèles se montrent au client sous forme d'**aperçus en vignettes**
  (une image WhatsApp).

### Échange 21 — logos, règle de vocabulaire, innovation, format
- **[décidé]** Pas de couleur ni de symbole obligatoire ou interdit, **mais** le **logo de l'Église** et
  le **logo de chaque groupement** sont **indispensables**. On ne les modifie pas, on ne les
  déforme pas, on ne les banalise pas (pas de recoloration, pas d'étirement, pas de logo
  minuscule perdu dans un coin).
- **[décidé] RÈGLE ABSOLUE :** l'expression **« Comité directeur » ne doit jamais apparaître**. Elle est
  toujours remplacée par **« Comité national de coordination »**. **[proposition]** L'application
  la corrige automatiquement partout (saisie, en-têtes, modèles, textes collés).
- **[décidé]** Aucun design actuel ne plaît au mainteneur. Il veut **innover**, par exemple :
  - une **page de notes** à la fin du pamphlet ;
  - juste après la page de garde, une **page où le lecteur inscrit son nom** ;
  - « beaucoup d'innovation » en général.
- **[décidé] Format :** le plus souvent **A5**. Le choix **couleur / noir et blanc** se fait dans
  l'application. **Toutes les options sont disponibles pour n'importe quel modèle.**

### Pistes d'innovation **[propositions de Claude, à trier]**
1. Page « Ce pamphlet appartient à : … » (décidé ci-dessus), avec un verset en exergue.
2. Page « Mes notes de la prédication » en fin de pamphlet (décidé), avec des lignes guidées : texte
   du jour, ce que je retiens, ma prière.
3. **Sommaire des chants** : la liste des cantiques avec leur page, pour s'y retrouver d'un coup d'œil.
4. **Repères de déroulé** dans la marge (« Avant la 1re lecture », « Offrande »…) au-dessus de chaque
   chant, pour suivre le culte sans programme à part.
5. Refrain **mis en valeur** (encadré ou trame légère) et numéros de strophes en grand.
6. Pour les obsèques : une **page souvenir** (photo, dates, courte biographie ou verset).
7. Pour les fêtes : un **verset ou un thème de la fête** en double page centrale.
8. Dos du pamphlet : contacts de la paroisse, et un **code QR** (vers une page, une vidéo, le
   paiement des quêtes ?), à discuter.

### Échange 22 — applications de cantiques existantes du mainteneur
- Réalisées par le mainteneur **avec Claude Code**, disponibles sur Windows, iPhone, Android et Ubuntu.
- Constat de Claude (dépôt GitHub `Shandler2076/cantique-goun`, lu sans rien modifier) :
  - **application web installable (PWA)** qui fonctionne **hors ligne** (service worker), d'où une
    seule base pour toutes les plateformes ;
  - recueils **Goun** et **Yoruba** **chiffrés** (AES-256-GCM, `recueil.bin`), ouverts par un **code
    d'accès personnel** (une clé par personne dans `acces.json`). C'est **déjà le système
    anti-partage** voulu pour la vente ;
  - polices adaptées aux lettres Goun et Yoruba : **Andika, Gentium Plus** (et Literata,
    Commissioner pour le Yoruba) ;
  - structure des données : `chants` (numéro, titre, strophes, refrain, versions, image…),
    `sections`, **`metres`**, `prieres`. → **« PM » = sans doute « mètre particulier »**
    (*Particular Metre*, indication de mètre musical des recueils de cantiques).
- **[proposition]** **Réutiliser** ces données, ces polices et ce système de codes dans la nouvelle
  application, au lieu de tout ressaisir. Il faut pour cela le **fichier source non chiffré** des
  recueils (ou le script qui fabrique `recueil.bin`).
- ⚠️ **Le dépôt `siteArm` est PUBLIC** sur GitHub (vérifié le 31/12/2026), contrairement à ce que
  nous pensions. Les exemplaires reçus (noms réels, numéro de téléphone) y sont visibles.
  → Le mainteneur doit décider : passer le dépôt en privé, et/ou retirer ces images.

## 2. Questions ouvertes
- Liste des types de culte, avec un **modèle réel** de programme et de pamphlet pour chacun
  (photo ou PDF).
- Modification des formats dans l'application ou export Word (à discuter).
- Compléter le tableau `rubriques-fetes-goun-francais.md` (libellés Goun et français).
- Liste des **groupements** de l'Église et leurs **logos** (bibliothèque de logos).
- Fichier source **non chiffré** des recueils Goun et Yoruba (ou script de fabrication).
- **Visibilité du dépôt `siteArm`** (public !) et sort des exemplaires avec données personnelles.
- Ressources design à fournir (voir réponse de Claude, échange 20).
- Nombre de pages habituel d'un pamphlet A5 (livret plié, agrafé ?).
- Hors ligne ? Android seulement ? Partage (WhatsApp, impression) ?
- **Dépôt GitHub séparé** à créer par le mainteneur (Claude ne peut pas créer de dépôt). Ces notes
  y seront déplacées.
- Liste et format exact de chaque type de culte (modèles papier existants ?)
- Compléter le tableau `rubriques-fetes-goun-francais.md` (libellés Goun et français).
- Liste des **groupements** de l'Église et leurs **logos** (bibliothèque de logos).
- Fichier source **non chiffré** des recueils Goun et Yoruba (ou script de fabrication).
- **Visibilité du dépôt `siteArm`** (public !) et sort des exemplaires avec données personnelles.
- Ressources design à fournir (voir réponse de Claude, échange 20).
- Nombre de pages habituel d'un pamphlet A5 (livret plié, agrafé ?).
- Hors ligne ? Android seulement ? Partage (WhatsApp, impression) ?

## 3. Décisions
- **[décidé]** Application indépendante du site des membres, propriété du mainteneur.
- **[décidé]** Textes des cantiques fournis par le mainteneur sous forme numérique ; droits acquis.
- **[décidé]** Application pour l'Église en général ; code dans un dépôt séparé.
- **[décidé]** Formats de culte intégrés et paramétrés par type de culte (modification
  ultérieure ou export Word : à discuter).

## 4. À apporter lundi 16/11/2026
1. La **liste des types de culte** (dominical, veillée, fêtes, obsèques…).
2. Pour chacun, un ou plusieurs **exemplaires réels** de programme et de pamphlet (photo ou PDF),
   avec un **mini-programme** et un **mini-pamphlet** si possible.
3. Pour les obsèques et les fêtes, des **couvertures** que vous trouvez réussies (et d'autres que vous
   trouvez ratées).
4. Le **format imprimé** habituel : feuille simple, livret plié A4 → A5, nombre de pages.
5. Le **calendrier des lectures 2026** (pamphlet du 25 décembre 2025), pour voir sa forme.
6. Si déjà disponible : un **échantillon** des textes des cantiques (quelques chants Goun et Yoruba) dans leur forme numérique, pour voir comment ils sont écrits (strophes, refrain,
   accents).
