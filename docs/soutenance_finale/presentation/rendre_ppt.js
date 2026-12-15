// Version PowerPoint à projeter : node rendre_ppt.js puis python animer_ppt.py (playwright et pptxgenjs requis)
// Chaque diapositive est une image 3840 x 2160 (rendu identique au PDF, polices comprises). Les pages
// d'apparition (classes voir2, voir3...) sont posées sur la diapositive précédente ; animer_ppt.py les fait
// apparaître au clic.
const { chromium } = require('playwright');
const pptxgen = require('pptxgenjs');
const path = require('path');
(async () => {
  const navigateur = await chromium.launch();
  const page = await navigateur.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 2 });
  await page.goto('file://' + path.join(__dirname, 'presentation.html'));
  await page.evaluate(() => document.fonts.ready);
  const infos = await page.$$eval('section.s', s => s.map(e => ({
    suite: /\bvoir[2-9]\b/.test(e.className),
    titre: (e.querySelector('h2, h1') || {}).textContent || 'Sommaire',
  })));
  const diapos = await page.$$('section.s');
  const pres = new pptxgen();
  pres.layout = 'LAYOUT_WIDE';
  pres.title = 'Agentic MBSE : soutenance finale';
  let diapo = null, k = 0;
  for (let i = 0; i < diapos.length; i++) {
    const image = await diapos[i].screenshot({ type: 'png' });
    const donnees = 'image/png;base64,' + image.toString('base64');
    if (!infos[i].suite) { diapo = pres.addSlide(); k = 0; } else { k += 1; }
    diapo.addImage({ data: donnees, x: 0, y: 0, w: 13.333, h: 7.5,
                     altText: infos[i].titre.trim(), objectName: k ? `apparition ${k}` : 'diapositive' });
  }
  await pres.writeFile({ fileName: path.join(__dirname, 'Agentic_MBSE_Soutenance_finale.pptx') });
  console.log(diapos.length + ' pages');
  await navigateur.close();
})();
