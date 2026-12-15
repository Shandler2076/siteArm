/* Écran d'accueil 3D : affiché UNE SEULE FOIS par visite (session du navigateur).
   À charger dans le <head>, SANS defer ni async, pour qu'aucune page ne s'affiche
   avant l'écran d'accueil. Fichier volontairement minuscule. */
(function () {
  "use strict";
  var racine = document.documentElement;
  var DUREE = 2900;               // durée totale avant la sortie, en millisecondes
  var debut = Date.now();

  // Pas d'écran d'accueil si la personne demande de réduire les animations.
  if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) { return; }

  // Déjà vu pendant cette visite ? (ou stockage indisponible : on évite de le rejouer à chaque page)
  try {
    if (window.sessionStorage.getItem("splash-vu") === "1") { return; }
    window.sessionStorage.setItem("splash-vu", "1");
  } catch (erreur) {
    return;
  }

  racine.classList.add("avec-splash");

  function quandPret(fonction) {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", fonction);
    } else {
      fonction();
    }
  }

  quandPret(function () {
    var ecran = document.getElementById("splash");
    if (!ecran) { racine.classList.remove("avec-splash"); return; }

    var termine = false;
    function sortir() {
      if (termine) { return; }
      termine = true;
      ecran.classList.add("splash--sortie");
      window.setTimeout(function () {
        racine.classList.remove("avec-splash");
        if (ecran.parentNode) { ecran.parentNode.removeChild(ecran); }
      }, 450);
    }

    // Un clic, un toucher ou une touche du clavier permet de passer l'animation.
    ecran.addEventListener("click", sortir);
    document.addEventListener("keydown", sortir, { once: true });

    // Sortie automatique, en comptant le temps déjà écoulé depuis le début du chargement.
    window.setTimeout(sortir, Math.max(0, DUREE - (Date.now() - debut)));
  });
}());
