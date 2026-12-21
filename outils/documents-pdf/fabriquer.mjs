// Fabrique les PDF des documents du projet à partir des fichiers Markdown (21/12/2026).
//
// Usage (depuis la racine du dépôt) :
//   cd outils/documents-pdf && npm install      (une fois)
//   node outils/documents-pdf/fabriquer.mjs     (tous les documents)
//   node outils/documents-pdf/fabriquer.mjs recapitulatif   (un seul, par sa clé)
//
// Il faut Chromium avec Playwright (`npm install -g playwright` puis `npx playwright install chromium`).
// Page de garde aux couleurs du site, sommaire, pied de page numéroté. Polices et logos du site
// (static/), rien n'est chargé depuis Internet.

import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";
import { marked } from "marked";

const require = createRequire(import.meta.url);
let chromium;
try {
  ({ chromium } = require("playwright"));
} catch {
  ({ chromium } = require("/opt/node22/lib/node_modules/playwright"));
}

const ICI = path.dirname(fileURLToPath(import.meta.url));
const RACINE = path.resolve(ICI, "..", "..");
const STATIQUE = pathToFileURL(path.join(RACINE, "static")).href;

// Documents : clé → source, PDF, page de garde.
const DOCUMENTS = {
  recapitulatif: {
    source: "docs/recapitulatif-du-projet.md",
    pdf: "docs/recapitulatif-du-projet.pdf",
    titre: "Récapitulatif du projet",
    sousTitre: ["Site de gestion des membres", "Tout ce qu'il faut savoir"],
    court: "Récapitulatif du projet",
  },
  apdp: {
    source: "docs/apdp/dossier-apdp.md",
    pdf: "docs/apdp/dossier-apdp.pdf",
    titre: "Dossier APDP",
    sousTitre: [
      "Traitement « Gestion des membres de l'Armée du Salut du Bénin »",
      "Demande d'autorisation et de transfert hors du Bénin (art. 391)",
    ],
    court: "Dossier APDP",
  },
  "cahier-des-charges": {
    source: "docs/cahier-des-charges.md",
    pdf: "docs/cahier-des-charges.pdf",
    titre: "Cahier des charges",
    sousTitre: ["Site de gestion des membres", "Modules 1 à 5"],
    court: "Cahier des charges",
  },
  "cahier-module1": {
    source: "docs/superpowers/specs/2026-11-09-module1-fondations-design.md",
    pdf: "docs/cahier-des-charges-module1.pdf",
    titre: "Cahier des charges — Module 1",
    sousTitre: ["Fondations : membres, matricules, bureaux, mouvements"],
    court: "Cahier des charges — Module 1",
  },
  alwaysdata: {
    source: "docs/guide-alwaysdata.md",
    pdf: "docs/guide-alwaysdata.pdf",
    titre: "Guide du site d'essai",
    sousTitre: ["Mettre le site d'essai en ligne chez alwaysdata", "Pas à pas"],
    court: "Guide du site d'essai",
  },
};

const MOIS = [
  "janvier", "février", "mars", "avril", "mai", "juin",
  "juillet", "août", "septembre", "octobre", "novembre", "décembre",
];

function dateDuJour() {
  const d = new Date();
  return `${d.getDate()} ${MOIS[d.getMonth()]} ${d.getFullYear()}`;
}

function echapper(texte) {
  return texte.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
}

function ancre(texte, vus) {
  let base = texte
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/<[^>]+>/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "") || "section";
  let a = base;
  for (let i = 2; vus.has(a); i++) a = `${base}-${i}`;
  vus.add(a);
  return a;
}

function corps(markdown) {
  // Le titre « # … » et la ligne « --- » qui le suit sont remplacés par la page de garde.
  const lignes = markdown.split("\n");
  if (lignes[0].startsWith("# ")) lignes.shift();
  while (lignes.length && (lignes[0].trim() === "" || lignes[0].trim() === "---")) lignes.shift();
  const html = marked.parse(lignes.join("\n"), { gfm: true });
  const sommaire = [];
  const vus = new Set();
  const avecAncres = html.replace(/<h([23])>([\s\S]*?)<\/h\1>/g, (_, n, contenu) => {
    const id = ancre(contenu, vus);
    // texte déjà en HTML sûr (produit par marked) : gardé tel quel, sans liens ni balises
    if (n === "2") sommaire.push({ id, texte: contenu.replace(/<[^>]+>/g, "") });
    return `<h${n} id="${id}">${contenu}</h${n}>`;
  });
  return { html: avecAncres, sommaire };
}

function page(doc, markdown) {
  const { html, sommaire } = corps(markdown);
  const date = dateDuJour();
  const sommaireHtml = sommaire.length
    ? `<section class="sommaire"><h2>Sommaire</h2><ol>${sommaire
        .map((s) => `<li><a href="#${s.id}">${s.texte}</a></li>`)
        .join("")}</ol></section>`
    : "";
  return `<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><title>${echapper(doc.titre)}</title>
<style>
@font-face { font-family: Inter; font-weight: 400; src: url(${STATIQUE}/fonts/site/inter-latin-ext-400-normal.woff2); }
@font-face { font-family: Inter; font-weight: 400; src: url(${STATIQUE}/fonts/site/inter-latin-400-normal.woff2); }
@font-face { font-family: Inter; font-weight: 600; src: url(${STATIQUE}/fonts/site/inter-latin-ext-600-normal.woff2); }
@font-face { font-family: Inter; font-weight: 600; src: url(${STATIQUE}/fonts/site/inter-latin-600-normal.woff2); }
@font-face { font-family: Inter; font-weight: 700; src: url(${STATIQUE}/fonts/site/inter-latin-ext-700-normal.woff2); }
@font-face { font-family: Inter; font-weight: 700; src: url(${STATIQUE}/fonts/site/inter-latin-700-normal.woff2); }
@font-face { font-family: Poppins; font-weight: 700; src: url(${STATIQUE}/fonts/site/poppins-latin-ext-700-normal.woff2); }
@font-face { font-family: Poppins; font-weight: 700; src: url(${STATIQUE}/fonts/site/poppins-latin-700-normal.woff2); }
@font-face { font-family: Poppins; font-weight: 600; src: url(${STATIQUE}/fonts/site/poppins-latin-ext-600-normal.woff2); }
@font-face { font-family: Poppins; font-weight: 600; src: url(${STATIQUE}/fonts/site/poppins-latin-600-normal.woff2); }
:root { --marine: #14284B; --bordeaux: #8E1F35; --or: #F2C230; --creme: #FBF6EA; --texte: #1d2433; }
@page { size: A4; margin: 18mm 16mm 20mm 16mm; }
* { box-sizing: border-box; }
body { font-family: Inter, sans-serif; font-size: 10pt; line-height: 1.5; color: var(--texte); margin: 0; }
.garde { height: 255mm; border-radius: 6px; padding: 26mm 18mm; color: #fff; page-break-after: always;
  background: linear-gradient(160deg, var(--marine) 0%, #1f3463 55%, var(--bordeaux) 130%);
  display: flex; flex-direction: column; }
.garde .logos { display: flex; gap: 8mm; align-items: center; }
.garde .logos img { height: 26mm; width: 26mm; object-fit: contain; background: #fff; border-radius: 50%; padding: 2mm; }
.garde .trait { width: 18mm; height: 2.5mm; background: var(--or); border-radius: 2px; margin: 12mm 0 5mm; }
.garde .surtitre { font-family: Poppins, sans-serif; font-weight: 600; letter-spacing: .12em; font-size: 8.5pt; color: var(--or); text-transform: uppercase; }
.garde h1 { font-family: Poppins, sans-serif; font-weight: 700; font-size: 28pt; line-height: 1.15; margin: 4mm 0 3mm; }
.garde .sous { font-size: 13pt; opacity: .92; margin: 0; }
.garde .date { margin-top: 6mm; background: var(--or); color: var(--marine); font-weight: 700; border-radius: 4px; padding: 2mm 4mm; font-size: 9.5pt; align-self: stretch; }
.garde .mentions { margin-top: auto; border-top: 1px solid rgba(255,255,255,.35); padding-top: 6mm; font-size: 9pt; }
.garde .mentions p { margin: 0 0 2mm; }
.sommaire { page-break-after: always; }
.sommaire ol { list-style: none; padding: 0; }
.sommaire li { margin: 0 0 2.5mm; font-weight: 600; }
.sommaire a { color: var(--marine); text-decoration: none; }
h2 { font-family: Poppins, sans-serif; font-weight: 600; font-size: 13pt; color: #fff; background: var(--marine);
  border-left: 2mm solid var(--bordeaux); border-radius: 4px; padding: 2.5mm 4mm; margin: 9mm 0 4mm; page-break-after: avoid; }
h3 { font-family: Poppins, sans-serif; font-weight: 600; font-size: 11.5pt; color: var(--bordeaux); margin: 6mm 0 2mm; page-break-after: avoid; }
h4 { font-size: 10.5pt; color: var(--marine); margin: 5mm 0 2mm; page-break-after: avoid; }
p, li { orphans: 3; widows: 3; }
a { color: var(--bordeaux); }
table { width: 100%; border-collapse: collapse; margin: 3mm 0 4mm; font-size: 9pt; page-break-inside: auto; }
tr { page-break-inside: avoid; }
th { background: var(--creme); color: var(--marine); text-align: left; }
th, td { border: 1px solid #d9d2c0; padding: 1.6mm 2.2mm; vertical-align: top; }
code { font-family: "DejaVu Sans Mono", monospace; font-size: 8.5pt; background: #f2efe6; padding: 0 1mm; border-radius: 2px; overflow-wrap: anywhere; }
pre { background: #f2efe6; padding: 3mm; border-radius: 4px; white-space: pre-wrap; font-size: 8.5pt; }
pre code { background: none; padding: 0; }
blockquote { margin: 3mm 0; padding: 2mm 4mm; border-left: 1.5mm solid var(--or); background: var(--creme); }
hr { border: none; border-top: 1px solid #d9d2c0; margin: 5mm 0; }
</style></head><body>
<section class="garde">
  <div class="logos">
    <img src="${STATIQUE}/img/logo-congregation.png" alt="">
    <img src="${STATIQUE}/img/logo-armee-du-salut.png" alt="">
  </div>
  <div class="trait"></div>
  <div class="surtitre">Armée du Salut du Bénin — Bureau National de Commandement</div>
  <h1>${echapper(doc.titre)}</h1>
  ${doc.sousTitre.map((s) => `<p class="sous">${echapper(s)}</p>`).join("")}
  <div class="date">PDF établi le ${date}</div>
  <div class="mentions">
    <p><strong>Mouvement :</strong> Armée du Salut — Congrégation Chrétienne de l'Ordre Sacré Éternel des Chérubins et Séraphins « Mont Sion » du Bénin</p>
    <p><strong>Devise :</strong> Foi – Amour – Justice</p>
    <p><strong>Établi par :</strong> KOUDAKPO Thoovi Marc Aurel, mainteneur du site, pour le Bureau National de Commandement</p>
  </div>
</section>
${sommaireHtml}
<main>${html}</main>
</body></html>`;
}

async function fabriquer(navigateur, cle) {
  const doc = DOCUMENTS[cle];
  const markdown = fs.readFileSync(path.join(RACINE, doc.source), "utf8");
  const fichierHtml = path.join(ICI, `.${cle}.html`);
  fs.writeFileSync(fichierHtml, page(doc, markdown));
  const onglet = await navigateur.newPage();
  await onglet.goto(pathToFileURL(fichierHtml).href, { waitUntil: "load" });
  await onglet.evaluate(() => document.fonts.ready);
  const pied = `<div style="font-family: sans-serif; font-size: 7pt; color: #666; width: 100%; padding: 0 16mm; display: flex; justify-content: space-between;">
    <span>Armée du Salut du Bénin · ${echapper(doc.court)} · ${dateDuJour()}</span>
    <span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>`;
  await onglet.pdf({
    path: path.join(RACINE, doc.pdf),
    format: "A4",
    printBackground: true,
    displayHeaderFooter: true,
    headerTemplate: "<span></span>",
    footerTemplate: pied,
    margin: { top: "18mm", bottom: "20mm", left: "16mm", right: "16mm" },
    tagged: true,
    outline: true,
  });
  await onglet.close();
  fs.unlinkSync(fichierHtml);
  console.log(`${doc.pdf} : fait.`);
}

const demandes = process.argv.slice(2);
const cles = demandes.length ? demandes : Object.keys(DOCUMENTS);
for (const c of cles) {
  if (!DOCUMENTS[c]) {
    console.error(`Document inconnu : ${c}. Connus : ${Object.keys(DOCUMENTS).join(", ")}`);
    process.exit(1);
  }
}
const navigateur = await chromium.launch();
try {
  for (const c of cles) await fabriquer(navigateur, c);
} finally {
  await navigateur.close();
}
