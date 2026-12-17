// The same reading task must work in the published sample and the editable project.
const assert = require('node:assert/strict');

async function checkRevisionPreview(page) {
  const panel = page.locator('#chapters .ptext').first();
  const prose = panel.locator('.ptext-inner > p');
  await panel.locator('.reader-paragraph-actions').press('Enter');
  await page.locator('#manuscript-context-menu [data-reader-action="values"]').press('Enter');
  const original = await prose.textContent();
  const trial = page.locator('#reader-inspector-body .reader-sentence-trial');
  await trial.locator('..').locator('summary').click();
  const omitted = await trial.locator('mark').textContent();
  assert.ok(omitted && original.startsWith(omitted));
  const toggle = trial.locator('button'), preview = trial.locator('p[aria-live]');
  await toggle.click();
  assert.equal(await preview.textContent(), original.slice(omitted.length).trim());
  assert.equal(await prose.textContent(), original);
  await toggle.click();
  assert.equal(await preview.textContent(), original);
  await page.locator('#reader-inspector-close').click();
}

module.exports = {checkRevisionPreview};
