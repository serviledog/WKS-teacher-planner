// Screenshots for the user guide. Usage: node capture.js <planner log> <images folder> [welcome log]
// The planner must be filled with demo.py and started with run_fixed.py (Tuesday 2 February 2027, 09:05).
const {chromium} = require('playwright');
const fs = require('fs');
const [log, out, welcomeLog] = process.argv.slice(2);
const link = file => fs.readFileSync(file, 'utf8').match(/http\S+/)[0];

(async () => {
  const browser = await chromium.launch();
  const context = await browser.newContext({viewport: {width: 1440, height: 900}, deviceScaleFactor: 1,
                                            timezoneId: 'Africa/Johannesburg', acceptDownloads: true});
  const page = await context.newPage();
  page.setDefaultTimeout(8000);
  await page.clock.setFixedTime(new Date('2027-02-02T09:05:00+02:00'));
  const problems = [];
  page.on('pageerror', e => problems.push(e.message));
  const shot = async name => { await page.waitForTimeout(900); await page.screenshot({path: `${out}/${name}.png`}); };
  const step = async (name, action) => {
    try { await action(); await shot(name); } catch (e) { problems.push(`${name}: ${e.message.split('\n')[0]}`); }
  };

  if (welcomeLog) {
    await page.goto(link(welcomeLog));
    await step('welcome', async () => page.waitForSelector('#first-run'));
    await step('setup-look', async () => { await page.fill('#first-run [name=teacher]', 'Ms T. Example'); await page.evaluate(() => setupShow(2)); });
    await context.clearCookies();
  }
  const url = link(log), base = url.replace(/\/open\/.*/, '');
  await page.goto(url);
  const go = async hash => { await page.goto(`${base}/#${hash}`); await page.reload(); await page.waitForTimeout(1300); };
  const scroll = async y => page.evaluate(y => (document.querySelector('main, #app')?.closest('[style*=overflow], .workspace') || document.scrollingElement).scrollBy(0, y), y);

  for (const [name, hash] of [['today', 'today'], ['week', 'week'], ['daily', 'daily'], ['weekly', 'weekly'], ['timetable', 'timetable'],
      ['subject-planner', 'subject-planner'], ['checklist', 'checklist'], ['atp', 'curriculum'],
      ['assessments', 'assessments'], ['year', 'report-year'], ['learners', 'learners'], ['print-centre', 'reports'],
      ['import-export', 'data'], ['settings', 'settings'], ['libraries', 'settings/libraries'],
      ['your-data', 'settings/data'], ['backups', 'settings/backup'], ['activities', 'settings/activities'],
      ['subjects', 'settings/catalogue'], ['theme', 'settings/theme'], ['weeks', 'settings/weeks'], ['sidebar', 'settings/sidebar']])
    await step(name, () => go(hash));

  await step('lesson-library', async () => {
    await go('library'); await page.selectOption('#lib-subject', {index: 4}); await page.waitForTimeout(900);
    for (const d of ['.lib-term', '.lib-module']) { const box = page.locator(`details${d}:not([open]) > summary`).first(); if (await box.count()) await box.click(); }
    await page.locator('[data-lib-open]').nth(2).click();
  });
  await step('lesson-library-add', async () => {
    await go('library'); await page.locator('details.lib-module > summary .lib-tick').nth(5).click(); await page.waitForTimeout(600);
    await page.getByRole('button', {name: /^Add 2/}).click();
  });
  await step('lesson-editor', async () => { await go('week'); await page.locator('button.lesson-card.tone-SP-MAT').nth(1).click(); });
  await step('fill', async () => {
    await go('week'); await page.fill('input[type=date]', '2027-02-15'); await page.waitForTimeout(900);
    await page.getByRole('button', {name: 'Fill week from library'}).click();
    await page.waitForTimeout(1200);
    const choose = page.locator('dialog select').filter({has: page.locator('option[value=Add]')});
    if (await choose.count()) {} // the suggested actions are shown as they come
  });
  await step('history', async () => { await go('week'); await page.getByRole('button', {name: 'History / undo'}).click(); });
  await step('timetable-edit', async () => { await go('timetable'); await page.getByRole('button', {name: 'Edit timetable'}).click(); });
  await step('calendar', async () => { await go('calendar'); });
  await step('event', async () => { await go('calendar'); await page.getByRole('button', {name: 'Add event'}).click(); });
  await step('assessment', async () => { await go('assessments'); await page.getByText('Assignment: Midmar Mile').first().click(); });
  await step('print-weekly', async () => { await go('reports'); await page.getByText('Weekly lesson plan').click(); });
  await step('print-dialog', async () => {
    await go('weekly'); await page.getByRole('button', {name: 'Print / Save as PDF'}).click(); await page.waitForTimeout(800);
    await page.check('#editor [name=scope][value=range]'); await page.selectOption('#editor [name=weekTo]', {index: 5});
  });
  await step('library-lesson', async () => {
    await go('week'); await page.locator('button.lesson-card.tone-SP-MAT').nth(1).click();
    await page.getByRole('button', {name: 'Choose library lesson'}).click();
  });
  await step('converter', async () => {
    await go('settings/convert');
    const files = fs.readdirSync(out + '/../samples').map(f => `${out}/../samples/${f}`);
    if (files.length) { await page.setInputFiles('#convert-file', files); await page.waitForTimeout(2500); }
  });
  await step('import-preview', async () => {
    await go('data/calendar');
    await page.getByRole('button', {name: 'Import workbook'}).click();
    await page.setInputFiles('#import-workbook', out + '/../samples-import/calendar.xlsx');
    await page.getByRole('button', {name: 'Preview import'}).click();
    await page.waitForTimeout(1500);
  });
  console.log(problems.join('\n') || 'All screenshots taken.');
  await browser.close();
})();
