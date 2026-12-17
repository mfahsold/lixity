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
  const prompt = trial.locator('[role="status"]');
  const label = key => page.evaluate(name => uiLabel(name), key);
  assert.ok(await trial.locator('option').count() >= 3);
  await toggle.click();
  assert.equal(await prompt.textContent(), await label('reading_without_first'));
  assert.equal(await preview.textContent(), original.slice(omitted.length).trim());
  assert.equal(await prose.textContent(), original);
  await toggle.click();
  assert.equal(await preview.textContent(), original);
  assert.equal(await prompt.textContent(), await label('reading_omit_question'));
  await trial.locator('select').selectOption({index: await trial.locator('option').count() - 1});
  await toggle.press('Enter');
  assert.equal(await prompt.textContent(), await label('reading_without_last'));
  await trial.locator('select').selectOption('1');
  assert.equal(await preview.textContent(), original);
  assert.equal(await prompt.textContent(), await label('reading_omit_question'));
  await page.locator('#reader-inspector-close').click();

  const analysis = page.locator('#manuscript-analysis-toggle');
  const wasOff = await analysis.getAttribute('aria-pressed') === 'false';
  assert.ok(await panel.evaluate(node => LixityAnalysisEvidence.inspectSpan(node, 'asl', 1)));
  const selected = await page.locator('#analysis-evidence-card blockquote').textContent();
  await page.locator('#analysis-evidence-trial').click();
  assert.equal(await trial.locator('mark').textContent(), selected);
  assert.equal(await trial.locator('select').inputValue(), '1');
  await toggle.click();
  assert.equal(await prompt.textContent(), await label('reading_without_middle'));
  assert.equal(await prose.textContent(), original);
  await toggle.click();
  assert.equal(await preview.textContent(), original);
  await page.keyboard.press('Escape');
  await trial.waitFor({state:'hidden'});
  if (wasOff) await analysis.click();
}

module.exports = {checkRevisionPreview};
