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
  const toggle = trial.locator('button[data-omitted]'), preview = trial.locator('p[aria-live]');
  const prompt = trial.locator('[role="status"]');
  const label = key => page.evaluate(name => uiLabel(name), key);
  assert.ok(await trial.locator('option').count() >= 3);
  await toggle.click();
  const editable = await page.evaluate(() => Boolean(window.LixityManuscriptEditor));
  assert.equal(await trial.locator('[data-reader-action=preview-omission]').isVisible(), editable);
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
  const include = trial.getByRole('checkbox'), next = trial.locator('.reader-continuation');
  const following = await page.locator('#chapters .ptext').nth(1).locator('.ptext-inner > p').textContent();
  await include.press('Space');
  assert.equal(await next.innerText(), following);
  assert.equal(await prompt.textContent(), await label('reading_without_clue'));
  assert.ok(!(await preview.textContent()).includes(selected));
  await toggle.press('Enter');
  assert.equal(await preview.textContent(), original);
  assert.equal(await next.innerText(), following);
  await toggle.press('Enter');
  await include.press('Space');
  assert.equal(await next.isVisible(), false);
  assert.equal(await prompt.textContent(), await label('reading_without_middle'));
  assert.equal(await prose.textContent(), original);
  await toggle.click();
  assert.equal(await preview.textContent(), original);
  await page.keyboard.press('Escape');
  await trial.waitFor({state:'hidden'});
  if (wasOff) await analysis.click();
}

async function checkLedgerClue(page) {
  const panel = page.locator('#chapters .ptext').filter({hasText: /achtzehn Uhr vierzig|six forty in the evening/});
  const original = await panel.locator('.ptext-inner > p').textContent();
  await panel.locator('.reader-paragraph-actions').press('Enter');
  await page.locator('#manuscript-context-menu [data-reader-action="values"]').press('Enter');
  const trial = page.locator('.reader-sentence-trial'), toggle = trial.locator('button[data-omitted]');
  await trial.locator('..').locator('summary').click();
  await trial.locator('select').selectOption('1');
  await toggle.press('Enter');
  await trial.getByRole('checkbox').check();
  const remaining = await trial.locator('p[aria-live]').textContent();
  assert.match(remaining, /achtzehn Uhr vierzig|six forty/);
  assert.doesNotMatch(remaining, /zwanzig Uhr|at eight/);
  assert.ok(await trial.evaluate(node => node.querySelector('button').getBoundingClientRect().bottom
    <= node.querySelector('p[aria-live]').getBoundingClientRect().top), 'Sticky control clears the ledger entry');
  await toggle.press('Enter');
  assert.equal(await trial.locator('p[aria-live]').textContent(), original);
  assert.ok(await trial.locator('.reader-continuation').isVisible());
  await page.keyboard.press('Escape');
  await trial.waitFor({state:'hidden'});
  assert.ok(await panel.locator('.reader-paragraph-actions').evaluate(node => node === document.activeElement));
}

module.exports = {checkRevisionPreview, checkLedgerClue};
