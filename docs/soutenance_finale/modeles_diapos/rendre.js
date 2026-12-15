// Rend chaque modèle en PNG (une image par diapositive) et en PDF : node rendre.js
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const navigateur = await chromium.launch();
  const page = await navigateur.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  for (const nom of ['revue', 'plan', 'nuit']) {
    await page.goto('file://' + path.join(__dirname, nom + '.html'));
    await page.evaluate(() => document.fonts.ready);
    const diapos = await page.$$('section.s');
    for (let i = 0; i < diapos.length; i++) {
      await diapos[i].screenshot({ path: path.join(__dirname, 'apercus', `${nom}-${i + 1}.png`) });
    }
    await page.pdf({ path: path.join(__dirname, `modele_${nom}.pdf`), width: '1920px', height: '1080px', printBackground: true });
  }
  await navigateur.close();
})();
