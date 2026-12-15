// Rend presentation.html en PDF (Agentic_MBSE_Soutenance_finale.pdf) et en PNG par diapositive (apercus/) : node rendre.js
const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');
(async () => {
  const navigateur = await chromium.launch();
  const page = await navigateur.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  await page.goto('file://' + path.join(__dirname, 'presentation.html'));
  await page.evaluate(() => document.fonts.ready);
  fs.mkdirSync(path.join(__dirname, 'apercus'), { recursive: true });
  const diapos = await page.$$('section.s');
  for (let i = 0; i < diapos.length; i++) {
    await diapos[i].screenshot({ path: path.join(__dirname, 'apercus', `${String(i + 1).padStart(2, '0')}.png`) });
  }
  await page.pdf({ path: path.join(__dirname, 'Agentic_MBSE_Soutenance_finale.pdf'), width: '1920px', height: '1080px', printBackground: true });
  console.log(diapos.length + ' diapositives');
  await navigateur.close();
})();
