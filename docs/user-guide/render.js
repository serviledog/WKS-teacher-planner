// Print guide.html to an A4 PDF with page numbers. Usage: node render.js guide.html out.pdf
const {chromium} = require('playwright');
const path = require('path');
(async () => {
  const [source, out] = process.argv.slice(2);
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.goto('file://' + path.resolve(source));
  await page.waitForLoadState('networkidle');
  await page.pdf({path: out, format: 'A4', printBackground: true, displayHeaderFooter: true,
    margin: {top: '16mm', bottom: '18mm', left: '16mm', right: '16mm'},
    headerTemplate: '<span></span>',
    footerTemplate: '<div style="width:100%;font:8px Arial,sans-serif;color:#667;padding:0 16mm;display:flex;justify-content:space-between"><span>WKS Staff Planner · User guide</span><span><span class="pageNumber"></span></span></div>'});
  await browser.close();
})();
