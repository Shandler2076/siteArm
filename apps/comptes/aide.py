"""Fiches « Comment faire… » (16/12/2026, inspirées de service-public.bj).

Une fiche courte par démarche, toujours dans le même ordre : pour qui, qui fait la démarche, ce
qu'il faut, les étapes, qui décide, le délai. Le texte suit les règles du site (règlement
intérieur, décisions du Bureau National de Commandement) : toute règle qui change se reporte ici.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Fiche:
    slug: str
    titre: str
    resume: str
    pour_qui: str
    qui_fait: str
    etapes: tuple[str, ...]
    decide: str
    delai: str
    a_fournir: tuple[str, ...] = ()
    bon_a_savoir: tuple[str, ...] = ()
    liens: tuple[tuple[str, str], ...] = field(default=())


FICHES: tuple[Fiche, ...] = (
    Fiche(
        slug="demander-une-mutation",
        titre="Demander une mutation (changer de paroisse)",
        resume="Vous vous installez dans une autre paroisse.",
        pour_qui="Tout membre actif ou sanctionné qui change de paroisse.",
        qui_fait=(
            "Le bureau de la paroisse d'arrivée, sur le site (ou le Bureau National de "
            "Commandement)."
        ),
        a_fournir=("Votre matricule.", "Le motif de la mutation (travail, déménagement…)."),
        etapes=(
            "Présentez-vous au bureau de la paroisse où vous arrivez.",
            "Le bureau dépose la demande de mutation sur le site.",
            "Le circuit et la région que vous quittez donnent leur avis.",
            "Le Bureau National de Commandement décide.",
            "Vous êtes prévenu ; votre nouvelle paroisse apparaît sur votre fiche.",
        ),
        decide="Le Bureau National de Commandement.",
        delai=(
            "Aucun délai n'est fixé : suivez l'avancement, étape par étape, dans « Mes demandes »."
        ),
        bon_a_savoir=(
            "Une seule demande de mutation peut être en cours à la fois.",
            "Si vous teniez une fonction dans un bureau que vous quittez, ce mandat prend fin "
            "quand la mutation est validée.",
        ),
        liens=(("Mes demandes", "/membres/ma-fiche/demandes/"),),
    ),
    Fiche(
        slug="signaler-un-deces",
        titre="Signaler le décès d'un membre",
        resume="La famille ou les proches d'un membre décédé préviennent l'Armée du Salut.",
        pour_qui="La famille, les proches, la paroisse du membre décédé.",
        qui_fait="Le bureau de la paroisse du membre, sur le site (ou le Bureau National de "
        "Commandement).",
        a_fournir=("Le matricule ou le nom complet du membre.", "La date du décès."),
        etapes=(
            "Prévenez le bureau de la paroisse du membre.",
            "Le bureau signale le décès sur le site, avec sa date.",
            "Le Bureau National de Commandement valide le signalement.",
            "Le statut du membre devient « Décédé » ; son matricule n'est jamais réattribué.",
        ),
        decide="Le Bureau National de Commandement.",
        delai="Aucun délai n'est fixé.",
    ),
    Fiche(
        slug="demissionner",
        titre="Démissionner",
        resume="Vous souhaitez quitter l'Armée du Salut.",
        pour_qui="Tout membre actif ou sanctionné.",
        qui_fait="Le bureau de votre paroisse, sur le site (ou le Bureau National de "
        "Commandement).",
        a_fournir=(
            "La date de votre démission.",
            "La référence de votre lettre de démission, si vous en avez écrit une (facultatif).",
        ),
        etapes=(
            "Faites part de votre décision au bureau de votre paroisse.",
            "Le bureau signale la démission sur le site.",
            "Le Bureau National de Commandement valide le signalement.",
            "Votre statut devient « Démissionnaire ».",
        ),
        decide="Le Bureau National de Commandement.",
        delai="Aucun délai n'est fixé.",
        bon_a_savoir=(
            "Vous pourrez plus tard demander votre réhabilitation, par le bureau de votre "
            "paroisse ; le Bureau National de Commandement décide.",
        ),
    ),
    Fiche(
        slug="ma-fiche-d-identification",
        titre="Obtenir ma fiche d'identification",
        resume="Votre fiche avec votre matricule, votre photo et un code d'authenticité.",
        pour_qui="Tout membre qui a un compte sur le site.",
        qui_fait="Vous-même, une fois connecté.",
        etapes=(
            "Connectez-vous avec votre matricule et votre mot de passe.",
            "Ouvrez « Ma fiche et mon parcours ».",
            "Touchez « Télécharger ma fiche (PDF) », puis imprimez-la.",
        ),
        decide="Personne : la fiche est délivrée aussitôt.",
        delai="Immédiat.",
        bon_a_savoir=(
            "Chaque nouvelle impression remplace les précédentes : les anciennes fiches "
            "deviennent non valables.",
            "Le code QR et le code de vérification permettent à chacun de vérifier que la fiche "
            "est authentique.",
            "Vous n'avez pas encore de mot de passe ? Votre paroisse vous remet la fiche avec "
            "votre mot de passe provisoire.",
        ),
        liens=(("Ma fiche", "/membres/ma-fiche/"),),
    ),
    Fiche(
        slug="payer-ma-cotisation",
        titre="Payer ma cotisation",
        resume="Payer vos cotisations mensuelles, par mobile money ou en espèces.",
        pour_qui="Tout membre.",
        qui_fait=(
            "Vous-même (mobile money, depuis le site), un autre membre pour vous, ou le trésorier "
            "de votre paroisse si vous lui remettez des espèces."
        ),
        a_fournir=("Votre téléphone mobile money, ou les espèces pour le trésorier.",),
        etapes=(
            "Ouvrez « Mes cotisations » pour voir les mois dus.",
            "Touchez « Payer (mobile money) » et choisissez le nombre de mois.",
            "Confirmez sur votre téléphone avec votre code secret (le site ne le voit jamais).",
            "Vos mois sont payés aussitôt et votre reçu est disponible.",
        ),
        decide="Personne pour un paiement mobile money ; un paiement en espèces saisi par la "
        "paroisse est validé par le circuit.",
        delai="Immédiat par mobile money.",
        bon_a_savoir=(
            "Les mois sont dus depuis janvier de votre année d'intégration ; les plus anciens "
            "sont payés en premier.",
            "Le paiement part toujours du site, vers le numéro unique du Bureau national.",
        ),
        liens=(("Mes cotisations", "/cotisations/moi/"),),
    ),
    Fiche(
        slug="authentifier-un-document",
        titre="Authentifier un document",
        resume="Vérifier qu'une fiche, une autorisation ou un courrier vient bien du site.",
        pour_qui="Tout le monde, sans compte.",
        qui_fait="Vous-même.",
        a_fournir=("Le document : son code QR, ou le code de vérification écrit dessous.",),
        etapes=(
            "Scannez le code QR du document avec un téléphone ;",
            "ou ouvrez la page « Authentifier un document » et saisissez le code de "
            "vérification (12 caractères, par exemple AB12-CD34-EF56).",
            "Comparez ce que le site affiche avec ce qui est écrit sur le papier.",
        ),
        decide="Le site répond aussitôt : authentique ou non valable.",
        delai="Immédiat.",
        bon_a_savoir=(
            "Le site n'affiche que le strict nécessaire : jamais le nom ni la photo pour une "
            "fiche, jamais le texte d'un courrier.",
        ),
        liens=(("Authentifier un document", "/authentifier/"),),
    ),
    Fiche(
        slug="confirmer-mon-adresse-e-mail",
        titre="Confirmer mon adresse e-mail",
        resume="Recevoir les notifications du site par e-mail.",
        pour_qui="Tout membre qui a donné une adresse e-mail.",
        qui_fait="Vous-même.",
        etapes=(
            "Ouvrez le lien de confirmation reçu par e-mail (pensez aux courriers indésirables).",
            "Pas de lien, ou lien de plus de 7 jours ? Ouvrez « Mes coordonnées » et touchez "
            "« Recevoir le lien de confirmation ».",
        ),
        decide="Personne : l'adresse est confirmée dès l'ouverture du lien.",
        delai="Le lien est valable 7 jours.",
        bon_a_savoir=(
            "Tant que l'adresse n'est pas confirmée, les notifications restent sur le site "
            "(cloche) et ne partent pas par e-mail.",
            "Si vous changez d'adresse, il faut la confirmer de nouveau.",
        ),
        liens=(("Mes coordonnées", "/membres/ma-fiche/coordonnees/"),),
    ),
    Fiche(
        slug="corriger-mes-informations",
        titre="Mettre à jour mes coordonnées ou ma photo",
        resume="Téléphone, e-mail, adresse, photo d'identité, ou une erreur sur votre fiche.",
        pour_qui="Tout membre.",
        qui_fait=(
            "Vous-même pour vos coordonnées et votre photo ; le bureau de votre paroisse pour "
            "votre nom, votre date de naissance ou votre intégration."
        ),
        etapes=(
            "Coordonnées : ouvrez « Mes coordonnées », corrigez, puis enregistrez.",
            "Photo : ouvrez « Ma photo », choisissez une photo d'identité récente (JPEG ou PNG), "
            "faites-la glisser pour placer votre visage dans l'ovale, puis envoyez.",
            "Nom, date de naissance, intégration : adressez-vous au bureau de votre paroisse.",
        ),
        decide=(
            "Personne pour les coordonnées ; le Bureau National de Commandement valide la photo."
        ),
        delai="Immédiat pour les coordonnées ; la photo est visible après sa validation.",
        liens=(
            ("Mes coordonnées", "/membres/ma-fiche/coordonnees/"),
            ("Ma photo", "/membres/ma-fiche/photo/"),
        ),
    ),
)


def fiche_par_slug(slug: str) -> Fiche | None:
    return next((f for f in FICHES if f.slug == slug), None)
