/* Petits comportements de l'interface (aucune donnée n'est envoyée ailleurs). */
(function () {
  "use strict";

  /* Région → Circuit → Paroisse en cascade : seules les unités rattachées restent proposées. */
  function cascade(form) {
    var region = form.querySelector('select[name="region"]');
    var circuit = form.querySelector('select[name="circuit"]');
    var paroisse = form.querySelector('select[name="paroisse"]');
    function filtrer(select, garder) {
      if (!select) return;
      Array.prototype.forEach.call(select.options, function (o) {
        var visible = !o.value || garder(o);
        o.hidden = !visible;
        o.disabled = !visible;
        if (!visible && o.selected) select.value = "";
      });
    }
    function appliquer() {
      var r = region ? region.value : "";
      filtrer(circuit, function (o) { return !r || o.dataset.region === r; });
      var c = circuit ? circuit.value : "";
      filtrer(paroisse, function (o) {
        return (!r || o.dataset.region === r) && (!c || o.dataset.circuit === c);
      });
    }
    if (region) region.addEventListener("change", appliquer);
    if (circuit) circuit.addEventListener("change", appliquer);
    appliquer();
  }

  /* Listes déroulantes à cases : le titre résume les choix (« Grade : Capitaine, Major »). */
  function deroulant(d) {
    var resume = d.querySelector(".deroulant__choix");
    function maj() {
      var choix = Array.prototype.map.call(d.querySelectorAll("input:checked"), function (c) {
        return c.parentNode.textContent.trim();
      });
      resume.textContent = choix.length ? choix.join(", ") : "Tous";
    }
    d.addEventListener("change", maj);
    maj();
  }

  /* Recherche dans une longue liste à cocher. */
  function filtreListe(champ) {
    var cible = document.getElementById(champ.dataset.filtre);
    if (!cible) return;
    champ.addEventListener("input", function () {
      var t = champ.value.trim().toLowerCase();
      if (cible.tagName === "SELECT") {
        Array.prototype.forEach.call(cible.options, function (o) {
          if (!o.value || o.disabled) return;
          o.hidden = t && o.textContent.toLowerCase().indexOf(t) === -1;
        });
        return;
      }
      cible.querySelectorAll("label").forEach(function (l) {
        var ligne = l.closest("div") || l;
        ligne.hidden = t && l.textContent.toLowerCase().indexOf(t) === -1;
      });
    });
  }

  /* Liste déroulante avec recherche (demande du 20/11/2026) : on ne fouille jamais une longue
     liste (paroisses…) ; on tape quelques lettres, sans souci des accents. Toute liste marquée
     data-recherche, et en filet de sécurité toute liste de plus de SEUIL_RECHERCHE choix. La
     vraie liste reste dans la page (envoi du formulaire, cascade région → circuit → paroisse). */
  var SEUIL_RECHERCHE = 15;
  var MAX_PROPOSITIONS = 80;

  function sansAccents(t) {
    return t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
  }

  function listeAvecRecherche(select) {
    if (select.dataset.rechercheActive || select.multiple || select.size > 1) return;
    select.dataset.rechercheActive = "1";
    var bloc = document.createElement("span");
    bloc.className = "choix-recherche";
    select.parentNode.insertBefore(bloc, select);
    var saisie = document.createElement("input");
    saisie.type = "text";
    saisie.className = "choix-recherche__saisie";
    saisie.placeholder = "Tapez quelques lettres pour rechercher…";
    saisie.autocomplete = "off";
    saisie.setAttribute("role", "combobox");
    saisie.setAttribute("aria-expanded", "false");
    saisie.setAttribute("aria-autocomplete", "list");
    var etiquette = select.closest("label");
    var titre = etiquette && etiquette.querySelector("span");
    saisie.setAttribute("aria-label", "Rechercher " + (titre ? titre.textContent.trim().toLowerCase() : "dans la liste"));
    var resultats = document.createElement("ul");
    resultats.className = "choix-recherche__resultats";
    resultats.setAttribute("role", "listbox");
    resultats.hidden = true;
    bloc.appendChild(saisie);
    bloc.appendChild(resultats);
    bloc.appendChild(select);
    select.tabIndex = -1;
    select.setAttribute("aria-hidden", "true");
    var actif = -1;

    function texteChoisi() {
      var o = select.options[select.selectedIndex];
      return o && o.value ? o.textContent.trim() : "";
    }
    function majTexte() { saisie.value = texteChoisi(); }
    function fermer() {
      resultats.hidden = true;
      saisie.setAttribute("aria-expanded", "false");
      actif = -1;
    }
    function choisir(o) {
      select.value = o.value;
      saisie.value = o.value ? o.textContent.trim() : "";
      fermer();
      select.dispatchEvent(new Event("change", { bubbles: true }));
    }
    function surligner(i) {
      var lignes = resultats.querySelectorAll("li[data-i]");
      if (!lignes.length) return;
      actif = (i + lignes.length) % lignes.length;
      lignes.forEach(function (l, k) { l.classList.toggle("actif", k === actif); });
      lignes[actif].scrollIntoView({ block: "nearest" });
    }
    function proposer(texte) {
      var mots = sansAccents(texte.trim()).split(/\s+/).filter(Boolean);
      resultats.replaceChildren();
      var total = 0;
      Array.prototype.forEach.call(select.options, function (o, i) {
        if (o.disabled || o.hidden) return;
        if (!o.value && (select.required || mots.length)) return;
        var lib = sansAccents(o.textContent);
        if (!mots.every(function (m) { return lib.indexOf(m) !== -1; })) return;
        total += 1;
        if (total > MAX_PROPOSITIONS) return;
        var li = document.createElement("li");
        li.setAttribute("role", "option");
        li.dataset.i = i;
        li.textContent = o.value ? o.textContent.trim() : "— Aucun choix —";
        resultats.appendChild(li);
      });
      if (!total) {
        var rien = document.createElement("li");
        rien.className = "info";
        rien.textContent = "Aucun résultat : vérifiez l'orthographe.";
        resultats.appendChild(rien);
      } else if (total > MAX_PROPOSITIONS) {
        var info = document.createElement("li");
        info.className = "info";
        info.textContent = total + " résultats : tapez quelques lettres de plus pour affiner.";
        resultats.appendChild(info);
      }
      resultats.hidden = false;
      saisie.setAttribute("aria-expanded", "true");
      actif = -1;
    }

    saisie.addEventListener("focus", function () { saisie.select(); proposer(""); });
    saisie.addEventListener("input", function () { proposer(saisie.value); });
    saisie.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        if (resultats.hidden) proposer(saisie.value);
        surligner(actif + (e.key === "ArrowDown" ? 1 : -1));
      } else if (e.key === "Enter" && !resultats.hidden) {
        e.preventDefault();  // jamais d'envoi du formulaire par erreur
        var lignes = resultats.querySelectorAll("li[data-i]");
        var l = lignes[actif >= 0 ? actif : 0];
        if (l && (actif >= 0 || lignes.length === 1)) choisir(select.options[l.dataset.i]);
      } else if (e.key === "Escape") {
        fermer();
        majTexte();
      }
    });
    saisie.addEventListener("blur", function () {
      setTimeout(function () {
        if (document.activeElement === saisie) return;
        fermer();
        if (!saisie.value.trim() && !select.required && select.value) {
          choisir({ value: "", textContent: "" });
        } else {
          majTexte();
        }
      }, 150);
    });
    // mousedown : la saisie garde la main ; click : pas d'activation de l'étiquette.
    resultats.addEventListener("mousedown", function (e) { e.preventDefault(); });
    resultats.addEventListener("click", function (e) {
      e.preventDefault();
      var li = e.target.closest("li[data-i]");
      if (li) choisir(select.options[li.dataset.i]);
    });
    // La cascade (région → circuit → paroisse) peut vider le choix : on suit.
    if (select.form) select.form.addEventListener("change", function () {
      if (document.activeElement !== saisie) majTexte();
    });
    select.addEventListener("invalid", function () { saisie.focus(); });
    majTexte();
  }

  /* Œil dans la case de chaque mot de passe (16/12/2026, comme sur la plupart des sites). */
  var SVG = "http://www.w3.org/2000/svg";
  var OEIL = "M1.5 12S5.5 5 12 5s10.5 7 10.5 7-4 7-10.5 7S1.5 12 1.5 12Z M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6Z";
  var OEIL_BARRE = OEIL + " M3 3l18 18";
  function dessinOeil(barre) {
    var svg = document.createElementNS(SVG, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    var trait = document.createElementNS(SVG, "path");
    trait.setAttribute("d", barre ? OEIL_BARRE : OEIL);
    svg.appendChild(trait);
    return svg;
  }
  function voirMotDePasse(champ) {
    if (champ.dataset.voir) return;
    champ.dataset.voir = "1";
    var enveloppe = document.createElement("span");
    enveloppe.className = "mot-de-passe";
    champ.parentNode.insertBefore(enveloppe, champ);
    enveloppe.appendChild(champ);
    var bouton = document.createElement("button");
    bouton.type = "button";
    bouton.className = "voir-mdp";
    function maj(visible) {
      var texte = visible ? "Cacher le mot de passe" : "Afficher le mot de passe";
      while (bouton.firstChild) bouton.removeChild(bouton.firstChild);
      bouton.appendChild(dessinOeil(visible));
      bouton.setAttribute("aria-label", texte);
      bouton.title = texte;
      bouton.setAttribute("aria-pressed", visible ? "true" : "false");
    }
    maj(false);
    bouton.addEventListener("mousedown", function (e) { e.preventDefault(); });  // garde le curseur
    bouton.addEventListener("click", function () {
      var cache = champ.type === "password";
      champ.type = cache ? "text" : "password";
      maj(cache);
      champ.focus();
    });
    enveloppe.appendChild(bouton);
  }

  /* Matricule tapé au clavier (16/12/2026) : on tape les chiffres, le site ajoute les tirets et
     « AS » (2015 01 0157 → 2015-01AS-0157). Un identifiant avec d'autres lettres reste libre. */
  function formatMatricule(champ) {
    function mettreEnForme(effacement) {
      var sansSep = champ.value.toUpperCase().replace(/[\s-]/g, "");
      // Commence par un chiffre, avec seulement A et S comme lettres : c'est un matricule.
      if (!/^\d[\dAS]*$/.test(sansSep)) return;  // identifiant technique (ex. ADMIN) : libre
      var curseur = champ.selectionStart === null ? champ.value.length : champ.selectionStart;
      var auBout = curseur >= champ.value.length;
      var avant = champ.value.slice(0, curseur).replace(/\D/g, "").length;
      var c = sansSep.replace(/\D/g, "").slice(0, 10);
      var sortie = c.slice(0, 4);
      if (c.length > 4 || (c.length === 4 && !effacement)) sortie += "-";
      sortie += c.slice(4, 6);
      if (c.length > 6 || (c.length === 6 && !effacement)) sortie += "AS-";
      sortie += c.slice(6, 10);
      if (sortie === champ.value) return;
      champ.value = sortie;
      var pos = sortie.length;
      if (!auBout) {
        pos = 0;
        for (var i = 0, vus = 0; i < sortie.length && vus < avant; i++) {
          if (/\d/.test(sortie[i])) vus++;
          pos = i + 1;
        }
      }
      try { champ.setSelectionRange(pos, pos); } catch (err) { /* champ non sélectionnable */ }
    }
    champ.addEventListener("input", function (e) {
      mettreEnForme(!!(e.inputType && e.inputType.indexOf("delete") === 0));
    });
    if (champ.value) mettreEnForme(true);
  }

  /* « Entrée » dans un champ marqué data-entree="suivant" (identifiant de connexion) : on passe
     au champ suivant au lieu d'envoyer ; si tous les champs suivants sont remplis, on envoie. */
  document.addEventListener("keydown", function (e) {
    var champ = e.target;
    if (e.key !== "Enter" || e.isComposing || !champ.dataset || champ.dataset.entree !== "suivant" || !champ.form) return;
    var champs = Array.prototype.filter.call(champ.form.elements, function (el) {
      return el.tagName === "INPUT" && el.type !== "hidden" && !el.disabled;
    });
    var suivant = champs.slice(champs.indexOf(champ) + 1).filter(function (el) { return !el.value; })[0];
    if (suivant) { e.preventDefault(); suivant.focus(); }
  });

  /* Le mode choisi reste local au navigateur; le mode automatique est appliqué par le CSS
     selon les préférences système afin de suivre leurs changements sans recharger la page. */
  function initialiserTheme() {
    // Dans l'en-tête (visiteurs) ou dans la page « Paramètres » (membres connectés).
    var selecteur = document.getElementById("theme-selection");
    if (!selecteur) return;
    var conteneur = selecteur.closest(".selecteur-theme") || selecteur.parentNode;
    var themes = ["auto", "clair", "sombre", "contraste", "sepia"];
    function afficher() {
      var theme = document.documentElement.dataset.theme || "clair";
      selecteur.value = themes.indexOf(theme) !== -1 ? theme : "clair";
    }
    afficher();
    window.addEventListener("pageshow", afficher);
    conteneur.hidden = false;
    selecteur.addEventListener("change", function () {
      document.documentElement.dataset.theme = selecteur.value;
      try {
        window.localStorage.setItem("theme-site", selecteur.value);
      } catch (erreur) {
        console.error("La préférence de thème n’a pas pu être mémorisée.", erreur);
      }
      if ("retourApresChoix" in selecteur.dataset) retourApresChoix(selecteur);
    });
  }

  /* Gestes de l'interface sans JavaScript écrit dans les pages (exigé par la politique de
     sécurité des contenus, CSP) : chaque élément les déclare par un attribut data-… */
  document.addEventListener("submit", function (e) {
    var f = e.target;
    if (f.dataset && f.dataset.confirmer && !window.confirm(f.dataset.confirmer)) e.preventDefault();
  }, true);
  document.addEventListener("click", function (e) {
    var el = e.target.closest ? e.target.closest("[data-confirmer], [data-action]") : null;
    if (!el || el.tagName === "FORM") return;
    if (el.dataset.confirmer && !window.confirm(el.dataset.confirmer)) { e.preventDefault(); return; }
    switch (el.dataset.action) {
      case "menu":
        el.setAttribute("aria-expanded", document.body.classList.toggle("menu-ouvert"));
        break;
      case "fermer-menu":
        document.body.classList.remove("menu-ouvert");
        break;
      case "retour":
        retourner(e, el);
        break;
      case "retirer-ligne":
        el.parentNode.remove();
        break;
      case "copier":
        navigator.clipboard.writeText(el.dataset.texte).then(
          function () { el.textContent = "Clé copiée ✓"; },
          function () { el.textContent = "Copie impossible : recopiez la clé ci-dessous"; }
        );
        break;
      case "tout-cocher":
        document.querySelectorAll('input[name="' + el.dataset.cases + '"]').forEach(function (c) {
          c.checked = el.checked;
        });
        break;
    }
  });
  document.addEventListener("change", function (e) {
    if (e.target.dataset && "soumettreAuto" in e.target.dataset && e.target.form) soumettreAuto(e.target);
  });

  var calme = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* 2. Compteurs : le chiffre monte de 0 à sa valeur (environ 0,8 seconde). */
  function compter(el) {
    var texte = el.textContent.trim();
    if (!/^\d[\d\s\u202f\u00a0]*$/.test(texte)) return;
    var fin = parseInt(texte.replace(/\D/g, ""), 10);
    if (!fin || calme) return;
    var debut = null, duree = Math.min(1200, 500 + fin * 15);
    function format(n) { return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, "\u202f"); }
    function pas(t) {
      if (debut === null) debut = t;
      var p = Math.min(1, (t - debut) / duree), e = 1 - Math.pow(1 - p, 3);
      el.textContent = format(Math.round(fin * e));
      if (p < 1) requestAnimationFrame(pas); else el.textContent = texte;
    }
    el.textContent = "0";
    requestAnimationFrame(pas);
  }

  /* 4. Diaporama : une photo toutes les 5 secondes, points pour choisir. */
  function diaporama(bloc) {
    var images = bloc.querySelectorAll("img"), points = bloc.querySelector(".diaporama__points");
    if (images.length < 2) { if (images[0]) images[0].classList.add("visible"); return; }
    var i = 0, minuteur;
    var boutons = Array.prototype.map.call(images, function (img, n) {
      var b = document.createElement("button");
      b.type = "button";
      b.setAttribute("aria-label", "Photo " + (n + 1));
      b.addEventListener("click", function () { montrer(n); relancer(); });
      points.appendChild(b);
      return b;
    });
    var legende = bloc.closest("figure") && bloc.closest("figure").querySelector("figcaption");
    function montrer(n) {
      images[i].classList.remove("visible"); boutons[i].classList.remove("actif");
      i = n;
      images[i].classList.add("visible"); boutons[i].classList.add("actif");
      // La légende suit la photo affichée (photos publiées par le BNC, 15/12/2026).
      if (legende && images[i].dataset.legende) legende.textContent = images[i].dataset.legende;
    }
    function relancer() {
      clearInterval(minuteur);
      if (!calme) minuteur = setInterval(function () { montrer((i + 1) % images.length); }, 5000);
    }
    montrer(0);
    relancer();
  }

  /* 8. Attente visible : un petit bandeau pendant la préparation d'un PDF ou d'un envoi. */
  var bandeau = null;
  function attendre(message, fait) {
    if (!bandeau) {
      bandeau = document.createElement("div");
      bandeau.setAttribute("role", "status");
      document.body.appendChild(bandeau);
    }
    bandeau.className = fait ? "attente attente--fait" : "attente";
    bandeau.textContent = message;
    bandeau.hidden = false;
    clearTimeout(bandeau.minuteur);
    bandeau.minuteur = setTimeout(function () { bandeau.hidden = true; }, fait ? 2500 : 6000);
  }
  window.addEventListener("pageshow", function () { if (bandeau) bandeau.hidden = true; });
  document.addEventListener("click", function (e) {
    var a = e.target.closest ? e.target.closest("a[href]") : null;
    if (a && /\.pdf(\?|$)/.test(a.getAttribute("href"))) attendre("Préparation du PDF…");
  });
  document.addEventListener("submit", function (e) {
    if (!e.defaultPrevented && e.target.method && e.target.method.toLowerCase() === "post") {
      attendre(e.target.dataset.attente || "Envoi en cours…");
    }
  });

  /* ===================== Navigation fluide (16/12/2026) =====================
     Le site retient, pour l'onglet, le fil des pages visitées (sessionStorage, jamais envoyé
     au serveur) : « ← Retour » mène à la page précédente du fil, en sautant la page où l'on
     était déjà et les formulaires déjà envoyés ; sans fil, il mène à la page parente. */
  var FIL = "fil-pages", ENVOI = "envoi-depuis", REMPLACER = "remplacer-page", DEFIL = "defilement";
  function lire(cle, defaut) {
    try { var v = window.sessionStorage.getItem(cle); return v ? JSON.parse(v) : defaut; } catch (err) { return defaut; }
  }
  function ecrire(cle, valeur) {
    try {
      if (valeur === null) window.sessionStorage.removeItem(cle);
      else window.sessionStorage.setItem(cle, JSON.stringify(valeur));
    } catch (err) { /* stockage indisponible (navigation privée) : retour simple */ }
  }
  function titrePage() {
    var main = document.querySelector("main[data-titre-page]");
    if (main) return main.dataset.titrePage;
    var t = document.title.split(" — ")[0].trim();  // « Membres — Bureau… » → « Membres »
    if (!t || t === "Armée du Salut") {
      var h = document.querySelector("main h1") || document.querySelector("main h2");
      t = h ? h.textContent : t;
    }
    t = t.replace(/\s+/g, " ").trim();
    return t.length > 40 ? t.slice(0, 39) + "…" : t;
  }
  function noterPage() {
    var fil = lire(FIL, []);
    if (!Array.isArray(fil)) fil = [];
    var ici = { chemin: location.pathname, url: location.pathname + location.search, titre: titrePage(), y: 0 };
    var envoi = lire(ENVOI, null);
    ecrire(ENVOI, null);
    // Le formulaire qu'on vient d'envoyer ne fait plus partie du chemin (sauf s'il revient).
    if (envoi && envoi !== ici.chemin) fil = fil.filter(function (p) { return p.chemin !== envoi; });
    var deja = -1;
    fil.forEach(function (p, i) { if (p.chemin === ici.chemin) deja = i; });
    if (deja !== -1) { ici.y = fil[deja].y || 0; fil = fil.slice(0, deja); }  // page déjà vue : le fil reprend là
    else if (lire(REMPLACER, false) && fil.length) fil.pop();                 // onglet : remplace la page
    ecrire(REMPLACER, null);
    fil.push(ici);
    fil = fil.slice(-30);
    ecrire(FIL, fil);
    return fil;
  }
  function preparerRetour(fil) {
    var lien = document.querySelector('a.retour[data-action="retour"]');
    if (!lien) return;
    var cible = fil.length > 1 ? fil[fil.length - 2] : null;
    if (cible) { lien.href = cible.url; lien.dataset.fil = "1"; } else { delete lien.dataset.fil; }
    var nom = cible ? cible.titre : lien.dataset.parentTitre;
    if (nom) lien.textContent = "← Retour : " + nom;
  }
  /* 17/12/2026 : un réglage qui s'applique tout de suite (le thème) ramène seul à la page
     d'où l'on venait, déjà au nouveau thème ; plus besoin d'appuyer sur « Retour ». */
  function retourApresChoix(champ) {
    var texte = champ.options[champ.selectedIndex].text;
    attendre("Thème « " + texte + " » appliqué. Retour à la page précédente…", true);
    clearTimeout(champ.minuteurRetour);
    champ.minuteurRetour = setTimeout(function () {
      var lien = document.querySelector('a.retour[data-action="retour"]');
      if (lien) lien.click(); else window.location.assign("/");
    }, 900);
  }
  function retourner(e, lien) {
    if (!lien.dataset.fil) return;  // pas de fil : le lien mène à la page parente
    e.preventDefault();
    var fil = lire(FIL, []), cible = fil[fil.length - 2];
    if (!cible) { window.location.href = lien.href; return; }
    var precedente = "";
    try { var r = new URL(document.referrer); if (r.host === location.host) precedente = r.pathname + r.search; } catch (err) { precedente = ""; }
    if (precedente === cible.url && history.length > 1) { history.back(); return; }  // le navigateur garde la page telle quelle
    ecrire(DEFIL, { chemin: cible.chemin, y: cible.y || 0 });
    try { window.sessionStorage.setItem("sans-animation", "1"); } catch (err) { /* rien */ }
    window.location.assign(cible.url);
  }
  function retablirDefilement() {
    var d = lire(DEFIL, null);
    ecrire(DEFIL, null);
    if (d && d.chemin === location.pathname && d.y) window.scrollTo(0, d.y);
  }
  window.addEventListener("pagehide", function () {
    var fil = lire(FIL, []);
    if (Array.isArray(fil) && fil.length && fil[fil.length - 1].chemin === location.pathname) {
      fil[fil.length - 1].y = Math.round(window.scrollY);
      ecrire(FIL, fil);
    }
  });
  window.addEventListener("pageshow", function (e) { if (e.persisted) preparerRetour(noterPage()); });

  /* Après l'envoi d'un formulaire, on revient au même endroit de la page (même adresse). */
  document.addEventListener("submit", function (e) {
    var f = e.target;
    if (e.defaultPrevented || f.target) return;
    var methode = (f.getAttribute("method") || "get").toLowerCase();
    var action = new URL(f.action || location.href, location.href);
    if (methode === "post") {
      ecrire(ENVOI, location.pathname);
      ecrire(DEFIL, { chemin: location.pathname, y: Math.round(window.scrollY) });
    } else if (action.pathname === location.pathname && action.host === location.host) {
      // Filtres et recherches sur la même page : on remplace l'étape au lieu d'en ajouter une.
      e.preventDefault();
      var donnees;
      try { donnees = new FormData(f, e.submitter); } catch (err) { donnees = new FormData(f); }
      var params = new URLSearchParams();
      donnees.forEach(function (v, k) { if (typeof v === "string") params.append(k, v); });
      var q = params.toString();
      window.location.replace(action.pathname + (q ? "?" + q : ""));
    }
  });

  /* Onglets, pages suivantes, tris et filtres par lien : un seul « Précédent » quitte la page. */
  document.addEventListener("click", function (e) {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var a = e.target.closest ? e.target.closest("a[href]") : null;
    if (!a || a.target || a.hasAttribute("download") || a.dataset.action) return;
    var url;
    try { url = new URL(a.href, location.href); } catch (err) { return; }
    if (url.host !== location.host || /\.(pdf|xlsx|csv)$/.test(url.pathname)) return;
    var onglet = !!a.closest(".onglets");
    var memePage = url.pathname === location.pathname && url.search !== location.search;
    if (!onglet && !memePage) return;
    if (url.pathname === location.pathname && url.search === location.search) return;
    e.preventDefault();
    if (onglet) ecrire(REMPLACER, true);
    window.location.replace(url.pathname + url.search + url.hash);
  });

  /* Cases et choix enregistrés tout seuls (data-soumettre-auto) : en arrière-plan, sans
     recharger la page (ni remonter en haut, ni ajouter une étape à l'historique). */
  function soumettreAuto(champ) {
    var f = champ.form;
    var methode = (f.getAttribute("method") || "get").toLowerCase();
    if (methode !== "post" || !window.fetch || !window.DOMParser) {
      if (typeof f.requestSubmit === "function") f.requestSubmit(); else f.submit();
      return;
    }
    var avant = champ.type === "checkbox" ? !champ.checked : null;
    attendre("Enregistrement…");
    fetch(f.action || location.href, { method: "POST", body: new FormData(f), credentials: "same-origin" })
      .then(function (r) {
        if (new URL(r.url).pathname !== location.pathname) { window.location.href = r.url; return null; }
        if (!r.ok) throw new Error("HTTP " + r.status);
        return r.text();
      })
      .then(function (html) {
        if (html === null) return;
        var doc = new DOMParser().parseFromString(html, "text/html");
        // Les cases reprennent l'état enregistré (par exemple si une seconde clé est demandée).
        var nouveaux = doc.querySelectorAll("[data-soumettre-auto]");
        document.querySelectorAll("[data-soumettre-auto]").forEach(function (c, i) {
          var n = nouveaux[i];
          if (!n) return;
          if (c.type === "checkbox" || c.type === "radio") c.checked = n.hasAttribute("checked");
        });
        var message = doc.querySelector("main .message");
        var erreur = message && /message--error/.test(message.className);
        attendre(message ? message.textContent.trim() : "Enregistré ✓", !erreur);
      })
      .catch(function () {
        if (avant !== null) champ.checked = avant;
        attendre("L'enregistrement a échoué. Vérifiez la connexion et réessayez.", true);
      });
  }

  /* Menu (refonte du 15/12/2026) : une seule rubrique ouverte à la fois, et une recherche
     « Aller à… » qui ne garde que les pages dont le nom correspond (accents ignorés). */
  function menuFluide(menu) {
    var groupes = Array.prototype.slice.call(menu.querySelectorAll(".menu__groupe"));
    groupes.forEach(function (g) {
      g.addEventListener("toggle", function () {
        if (!g.open || menu.classList.contains("menu--recherche")) return;
        groupes.forEach(function (autre) { if (autre !== g) autre.open = false; });
      });
    });
    var champ = menu.querySelector("[data-recherche-menu]");
    var aucun = menu.querySelector(".menu__aucun");
    if (!champ) return;
    var ouverts = null;  // état des rubriques avant la recherche, rétabli quand on efface
    var liens = Array.prototype.slice.call(menu.querySelectorAll(".menu__groupe a, a.menu__direct"));
    function filtrer() {
      var mots = sansAccents(champ.value.trim()).split(/\s+/).filter(Boolean);
      var details = Array.prototype.slice.call(menu.querySelectorAll("details"));
      if (!mots.length) {
        menu.classList.remove("menu--recherche");
        liens.forEach(function (a) { (a.closest("li") || a).hidden = false; });
        details.forEach(function (d, i) { d.hidden = false; if (ouverts) d.open = ouverts[i]; });
        ouverts = null;
        if (aucun) aucun.hidden = true;
        return;
      }
      if (!ouverts) ouverts = details.map(function (d) { return d.open; });
      menu.classList.add("menu--recherche");
      var trouves = 0;
      liens.forEach(function (a) {
        var groupe = a.closest(".menu__groupe");
        var titre = groupe ? groupe.querySelector("summary").textContent : "";
        var texte = sansAccents(a.textContent + " " + titre);
        var garde = mots.every(function (m) { return texte.indexOf(m) !== -1; });
        (a.closest("li") || a).hidden = !garde;
        if (garde) trouves += 1;
      });
      details.forEach(function (d) {
        var visible = d.querySelector("li:not([hidden]) > a");
        d.hidden = !visible;
        d.open = !!visible;
      });
      if (aucun) aucun.hidden = trouves > 0;
    }
    champ.addEventListener("input", filtrer);
    champ.addEventListener("keydown", function (e) {
      if (e.key === "Enter") {
        e.preventDefault();
        var premier = liens.filter(function (a) { return !(a.closest("li") || a).hidden; })[0];
        if (premier && champ.value.trim()) window.location.href = premier.href;
      } else if (e.key === "Escape") {
        champ.value = "";
        filtrer();
      }
    });
  }

  /* Barre G, I, S des informations (15/12/2026) : mêmes marques que le courrier. */
  function barreMiseEnForme(barre) {
    var zone = barre.closest("form").querySelector('textarea[name="' + barre.dataset.cible + '"]');
    if (!zone) return;
    barre.querySelectorAll("[data-mise-en-forme]").forEach(function (b) {
      b.addEventListener("mousedown", function (e) { e.preventDefault(); });
      b.addEventListener("click", function () {
        var marque = { gras: "**", italique: "*", souligne: "__" }[b.dataset.miseEnForme];
        var d = zone.selectionStart, f = zone.selectionEnd;
        while (d < f && /\s/.test(zone.value[d])) d++;
        while (f > d && /\s/.test(zone.value[f - 1])) f--;
        if (d === f) { zone.focus(); return; }
        zone.setRangeText(marque + zone.value.slice(d, f) + marque, d, f, "select");
        zone.focus();
      });
    });
  }

  /* ---- Photo : cadrage sur le visage avant l'envoi (16/12/2026) ----
     Le membre fait glisser la photo dans un cadre 4:5 (ovale de guidage) et zoome ; on écrit
     « gauche,haut,largeur,hauteur » (fractions de l'image) dans le champ caché, et le serveur
     découpe (apps/membres/images.py). Sans JavaScript, la photo entière est gardée. */
  function cadreurPhoto(champ) {
    var cache = champ.form && champ.form.elements[champ.dataset.cadrage];
    if (!cache) return;
    var aide = champ.form.querySelector(".cadreur__aide");
    var boite = document.createElement("div");
    boite.className = "cadreur";
    boite.hidden = true;
    boite.innerHTML =
      '<div class="cadreur__cadre" tabindex="0" aria-label="Photo à cadrer : glissez pour déplacer">' +
      '<img alt="" draggable="false"><span class="cadreur__ovale" aria-hidden="true"></span></div>' +
      '<div class="cadreur__fleches" role="group" aria-label="Déplacer la photo">' +
      '<button type="button" data-pas="0,-30" aria-label="Photo vers le haut">▲</button>' +
      '<button type="button" data-pas="-30,0" aria-label="Photo vers la gauche">◀</button>' +
      '<button type="button" data-pas="30,0" aria-label="Photo vers la droite">▶</button>' +
      '<button type="button" data-pas="0,30" aria-label="Photo vers le bas">▼</button></div>' +
      '<label class="cadreur__zoom"><button type="button" data-zoom="-1" aria-label="Éloigner">−</button>' +
      '<input type="range" min="0.5" max="4" step="0.01" value="1" aria-label="Zoom">' +
      '<button type="button" data-zoom="1" aria-label="Rapprocher">+</button></label>' +
      '<button type="button" class="bouton bouton--secondaire" data-recentrer>Recentrer</button>';
    (aide || champ.closest("label")).after(boite);
    var cadre = boite.querySelector(".cadreur__cadre");
    var img = boite.querySelector("img");
    var curseur = boite.querySelector("input");
    var W = 0, H = 0, base = 1, zoom = 1, zoomMin = 1, x = 0, y = 0, url = null;

    function dims() { var r = cadre.getBoundingClientRect(); return { l: r.width, h: r.height }; }
    /* 17/12/2026 : on peut amener n'importe quel point de la photo au centre du cadre (même un
       visage près d'un bord) ; ce qui dépasse de la photo sera blanc. */
    function borner() {
      var d = dims(), e = base * zoom;
      x = Math.min(d.l / 2, Math.max(d.l / 2 - W * e, x));
      y = Math.min(d.h / 2, Math.max(d.h / 2 - H * e, y));
    }
    function dessiner() {
      borner();
      var d = dims(), e = base * zoom;
      img.style.width = W * e + "px";
      img.style.height = H * e + "px";
      img.style.transform = "translate(" + x + "px," + y + "px)";
      var f = function (n) { return n.toFixed(4); };
      cache.value = [f(-x / (W * e)), f(-y / (H * e)), f(d.l / (W * e)), f(d.h / (H * e))].join(",");
    }
    function recentrer() {
      var d = dims();
      base = Math.max(d.l / W, d.h / H);
      // Dézoom jusqu'à voir toute la photo (le cadre ne dépasse jamais deux fois la photo).
      zoomMin = Math.max(Math.min(d.l / W, d.h / H) / base, 0.5);
      curseur.min = zoomMin.toFixed(2);
      zoom = 1; curseur.value = 1;
      x = (d.l - W * base) / 2; y = (d.h - H * base) / 2;
      dessiner();
    }
    function zoomer(nouveau, cx, cy) {
      var d = dims();
      if (cx === undefined) { cx = d.l / 2; cy = d.h / 2; }
      nouveau = Math.max(zoomMin, Math.min(4, nouveau));
      var r = nouveau / zoom;
      x = cx - (cx - x) * r; y = cy - (cy - y) * r;
      zoom = nouveau; curseur.value = nouveau;
      dessiner();
    }
    champ.addEventListener("change", function () {
      cache.value = "";
      if (url) URL.revokeObjectURL(url);
      var f = champ.files && champ.files[0];
      if (!f || !/^image\/(jpeg|png)$/.test(f.type)) { boite.hidden = true; if (aide) aide.hidden = true; return; }
      url = URL.createObjectURL(f);
      img.onload = function () {
        W = img.naturalWidth; H = img.naturalHeight;
        boite.hidden = false; if (aide) aide.hidden = false;
        recentrer();
      };
      img.onerror = function () { boite.hidden = true; };
      img.src = url;
    });
    var tire = null;
    cadre.addEventListener("pointerdown", function (e) {
      tire = { px: e.clientX, py: e.clientY, x: x, y: y };
      cadre.setPointerCapture(e.pointerId);
      e.preventDefault();
    });
    cadre.addEventListener("pointermove", function (e) {
      if (!tire) return;
      x = tire.x + e.clientX - tire.px; y = tire.y + e.clientY - tire.py;
      dessiner();
    });
    ["pointerup", "pointercancel"].forEach(function (t) { cadre.addEventListener(t, function () { tire = null; }); });
    cadre.addEventListener("wheel", function (e) {
      e.preventDefault();
      var r = cadre.getBoundingClientRect();
      zoomer(zoom * (e.deltaY < 0 ? 1.1 : 1 / 1.1), e.clientX - r.left, e.clientY - r.top);
    }, { passive: false });
    cadre.addEventListener("keydown", function (e) {
      var pas = { ArrowLeft: [10, 0], ArrowRight: [-10, 0], ArrowUp: [0, 10], ArrowDown: [0, -10] }[e.key];
      if (pas) { e.preventDefault(); x += pas[0]; y += pas[1]; dessiner(); }
      else if (e.key === "+" || e.key === "-") { e.preventDefault(); zoomer(zoom * (e.key === "+" ? 1.1 : 1 / 1.1)); }
    });
    curseur.addEventListener("input", function () { zoomer(parseFloat(curseur.value)); });
    boite.querySelector("[data-recentrer]").addEventListener("click", recentrer);
    boite.querySelectorAll("[data-pas]").forEach(function (b) {
      b.addEventListener("click", function () {
        var p = b.dataset.pas.split(",");
        x += parseFloat(p[0]); y += parseFloat(p[1]); dessiner();
      });
    });
    boite.querySelectorAll("[data-zoom]").forEach(function (b) {
      b.addEventListener("click", function (e) {
        e.preventDefault();
        zoomer(zoom * (b.dataset.zoom === "1" ? 1.15 : 1 / 1.15));
      });
    });
    window.addEventListener("resize", function () { if (!boite.hidden) recentrer(); });
  }

  /* ---- Photo agrandie au clic (16/12/2026) : a[data-agrandir] ouvre une visionneuse.
     L'adresse est celle de la photo, déjà protégée par les droits (views_fichiers.photo). */
  var visionneuse = null;
  function ouvrirVisionneuse(adresse, texte) {
    if (!visionneuse) {
      visionneuse = document.createElement("dialog");
      visionneuse.className = "visionneuse";
      visionneuse.innerHTML = '<img alt=""><button type="button" class="visionneuse__fermer" aria-label="Fermer">×</button>';
      visionneuse.addEventListener("click", function (e) {
        if (e.target === visionneuse || e.target.closest(".visionneuse__fermer")) visionneuse.close();
      });
      visionneuse.addEventListener("close", function () { visionneuse.querySelector("img").removeAttribute("src"); });
      document.body.appendChild(visionneuse);
    }
    var img = visionneuse.querySelector("img");
    img.src = adresse;
    img.alt = texte || "Photo";
    visionneuse.showModal();
  }
  document.addEventListener("click", function (e) {
    var lien = e.target.closest && e.target.closest("a[data-agrandir]");
    if (!lien || e.ctrlKey || e.metaKey || e.shiftKey || typeof HTMLDialogElement === "undefined") return;
    e.preventDefault();
    var i = lien.querySelector("img");
    ouvrirVisionneuse(lien.getAttribute("href"), i && i.alt);
  });

  document.addEventListener("DOMContentLoaded", function () {
    preparerRetour(noterPage());
    retablirDefilement();
    initialiserTheme();
    document.querySelectorAll(".outils-texte[data-cible]").forEach(barreMiseEnForme);
    document.querySelectorAll("#menu").forEach(menuFluide);
    document.querySelectorAll(".tuile__valeur, .vitrine-chiffres strong, .stat .nombre, .resultat__nombre").forEach(compter);
    document.querySelectorAll(".diaporama").forEach(diaporama);
    document.querySelectorAll('input[type="password"]').forEach(voirMotDePasse);
    document.querySelectorAll('input[data-format="matricule"]').forEach(formatMatricule);
    document.querySelectorAll("input[type=file][data-cadrage]").forEach(cadreurPhoto);
    document.querySelectorAll("form").forEach(cascade);
    document.querySelectorAll(".deroulant").forEach(deroulant);
    document.querySelectorAll("input[data-filtre]").forEach(filtreListe);
    document.querySelectorAll("select[data-recherche]").forEach(listeAvecRecherche);
    document.querySelectorAll("select:not([multiple])").forEach(function (s) {
      if (s.options.length > SEUIL_RECHERCHE) listeAvecRecherche(s);
    });
  });
})();
