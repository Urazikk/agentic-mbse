// Version PowerPoint modifiable : node rendre_ppt.js puis python animer_ppt.py (playwright et pptxgenjs requis).
// Chaque diapositive = une image de fond (cadres, traits, schémas, logos ; textes HTML masqués) et, par-dessus,
// chaque texte en vraie zone de texte PowerPoint (police Calibri, position et couleurs du HTML). Les textes des
// schémas SVG restent dans l'image. Pages d'apparition (voir2, voir3...) : leur fond et leurs textes sont posés
// sur la diapositive de base sous le nom « apparition k » ; animer_ppt.py les fait apparaître au clic.
const { chromium } = require('playwright');
const pptxgen = require('pptxgenjs');
const path = require('path');
const fs = require('fs');

// Notes du présentateur : sections « ## N. Titre · Orateur » de texte_oral.md
function notes() {
  const md = fs.readFileSync(path.join(__dirname, 'texte_oral.md'), 'utf-8');
  const res = {};
  for (const bloc of md.split(/^## /m).slice(1)) {
    const m = bloc.match(/^(\d+)\. .*· (.+)\n([\s\S]*)$/);
    if (m) res[+m[1]] = `Orateur : ${m[2].trim()}\n\n` + m[3].trim().replace(/(?<!\n)\n(?!\n|\d\. )/g, ' ');
  }
  return res;
}

const PX = 1 / 144;           // 1920 px = 13,333 pouces
const PT = 0.5;               // 1 px = 0,5 point
const POLICE = 'Calibri';

// Exécuté dans la page : blocs de texte d'une diapositive (index i), avec leurs fragments mis en forme.
function extraire(i) {
  const section = document.querySelectorAll('section.s')[i];
  const base = section.getBoundingClientRect();
  const enLigne = el => getComputedStyle(el).display === 'inline';
  const hex = c => {
    const m = c.match(/\d+(\.\d+)?/g); if (!m) return '000000';
    return m.slice(0, 3).map(v => (+v).toString(16).padStart(2, '0')).join('').toUpperCase();
  };
  const anime = /\bvoir\d\b/.test(section.className);
  const etape = el => {
    if (!anime) return 1;
    for (let e = el; e && e !== section; e = e.parentElement) {
      const k = [...e.classList].map(c => c.match(/^e([2-5])$/)).find(Boolean);
      if (k) return +k[1];
    }
    return 1;
  };
  function fragments(el) {
    const out = [];
    for (const n of el.childNodes) {
      if (n.nodeType === 3) out.push({ noeud: n, el: n.parentElement });
      else if (n.nodeType === 1 && n.tagName === 'BR') out.push({ saut: true });
      else if (n.nodeType === 1 && enLigne(n) && n.tagName.toLowerCase() !== 'svg') out.push(...fragments(n));
    }
    return out;
  }
  const blocs = [];
  section.querySelectorAll('*').forEach(el => {
    if (el.closest('svg') || enLigne(el) || ['IMG', 'svg'].includes(el.tagName)) return;
    const st = getComputedStyle(el);
    if (st.visibility === 'hidden') return;
    const frag = fragments(el);
    const textes = frag.filter(f => f.noeud);
    if (!textes.map(f => f.noeud.textContent).join('').trim()) return;
    let g = 1e9, h = 1e9, d = -1e9, b = -1e9;
    for (const f of textes) {
      const r = document.createRange(); r.selectNodeContents(f.noeud);
      for (const q of r.getClientRects()) {
        if (q.width === 0) continue;
        g = Math.min(g, q.left); h = Math.min(h, q.top); d = Math.max(d, q.right); b = Math.max(b, q.bottom);
      }
    }
    if (d < 0) return;
    // runs : espaces repliés comme en HTML, insécables gardées
    let runs = [], prec = ' ';
    for (const f of frag) {
      if (f.saut) { runs.push({ saut: true }); prec = ' '; continue; }
      let t = f.noeud.textContent.replace(/[ \t\n\r]+/g, ' ');
      if (prec.endsWith(' ') && t.startsWith(' ')) t = t.slice(1);
      if (!t) continue;
      const s = getComputedStyle(f.el);
      runs.push({ t, taille: parseFloat(s.fontSize), gras: +s.fontWeight >= 600, italique: s.fontStyle === 'italic',
                  couleur: hex(s.color) });
      prec = t;
    }
    while (runs.length && !runs[runs.length - 1].saut && runs[runs.length - 1].t.endsWith(' ')) {
      const r = runs[runs.length - 1]; r.t = r.t.trimEnd(); if (!r.t) runs.pop(); else break;
    }
    const lh = parseFloat(st.lineHeight);
    blocs.push({ x: g - base.left, y: h - base.top, w: d - g, h: b - h, runs, aligne: st.textAlign,
                 interligne: isNaN(lh) ? null : lh, etape: etape(el), nowrap: st.whiteSpace === 'nowrap' });
  });
  return blocs;
}

(async () => {
  const navigateur = await chromium.launch();
  const page = await navigateur.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 2 });
  await page.goto('file://' + path.join(__dirname, 'presentation.html'));
  await page.evaluate(() => document.fonts.ready);
  await page.addStyleTag({ content: 'html.sans-texte *, html.sans-texte .sommaire li.actif, html.sans-texte .sommaire li.actif .num' +
    '{color:transparent !important}' });
  const n = await page.$$eval('section.s', s => s.length);
  const suites = await page.$$eval('section.s', s => s.map(e => /\bvoir[2-9]\b/.test(e.className)));
  const titres = await page.$$eval('section.s', s => s.map(e => ((e.querySelector('h2, h1') || {}).textContent || 'Sommaire').trim()));
  // groupes : une diapositive de base et ses pages d'apparition
  const groupes = [];
  for (let i = 0; i < n; i++) (suites[i] ? groupes[groupes.length - 1] : (groupes[groupes.length] = [])).push(i);

  const pres = new pptxgen();
  pres.layout = 'LAYOUT_WIDE';
  pres.title = 'Agentic MBSE : soutenance finale';
  pres.theme = { headFontFace: POLICE, bodyFontFace: POLICE };
  const diapos = await page.$$('section.s');
  const texteOral = notes();
  for (const [g, groupe] of groupes.entries()) {
    const diapo = pres.addSlide();
    if (texteOral[g + 1]) diapo.addNotes(texteOral[g + 1]);
    await page.evaluate(() => document.documentElement.classList.add('sans-texte'));
    for (let k = 0; k < groupe.length; k++) {
      const fond = await diapos[groupe[k]].screenshot({ type: 'png' });
      diapo.addImage({ data: 'image/png;base64,' + fond.toString('base64'), x: 0, y: 0, w: 13.333, h: 7.5,
                       altText: titres[groupe[k]], objectName: k ? `apparition ${k + 1} fond` : 'fond' });
    }
    await page.evaluate(() => document.documentElement.classList.remove('sans-texte'));
    const derniere = groupe[groupe.length - 1];
    const blocs = await page.evaluate(extraire, derniere);
    for (const bl of blocs) {
      const texte = [];
      bl.runs.forEach((r, j) => {
        if (r.saut) { if (texte.length) texte[texte.length - 1].options.breakLine = true; return; }
        texte.push({ text: r.t, options: { fontFace: POLICE, fontSize: Math.round(r.taille * PT * 2) / 2,
                                            bold: r.gras, italic: r.italique, color: r.couleur } });
      });
      if (!texte.length) continue;
      // Calibri est plus étroite : un peu de jeu suffit ; une ligne seule (numéro de page...) en reçoit davantage
      const uneLigne = bl.h < (bl.interligne || bl.runs.reduce((m, r) => Math.max(m, r.taille || 0), 0) * 1.3) * 1.5;
      const marge = bl.nowrap || uneLigne ? 0.35 : 0.06;
      let x = bl.x, w = bl.w * (1 + marge) + (uneLigne ? 12 : 0);
      if (bl.aligne === 'center') x -= (w - bl.w) / 2;
      else if (bl.aligne === 'right' || bl.aligne === 'end') x -= w - bl.w;
      const opt = { x: x * PX, y: bl.y * PX, w: w * PX, h: Math.max(bl.h, 10) * PX, margin: 0, valign: 'top',
                    align: bl.aligne === 'center' ? 'center' : (['right', 'end'].includes(bl.aligne) ? 'right' : 'left'),
                    isTextBox: true, fit: 'none', wrap: true,
                    objectName: bl.etape > 1 ? `apparition ${bl.etape} texte` : 'texte' };
      if (bl.interligne) opt.lineSpacing = Math.round(bl.interligne * PT * 10) / 10;
      diapo.addText(texte, opt);
    }
  }
  await pres.writeFile({ fileName: path.join(__dirname, 'Agentic_MBSE_Soutenance_finale.pptx') });
  console.log(groupes.length + ' diapositives');
  await navigateur.close();
})();
