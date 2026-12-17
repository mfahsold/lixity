const assert = require('node:assert/strict');

async function checkSelectInset(fields) {
  const checks = await fields.evaluateAll(nodes => nodes.map(field => {
    const style = getComputedStyle(field);
    const inset = parseFloat(style.paddingInlineStart);
    const reserve = parseFloat(style.paddingInlineEnd);
    const offsets = Array.from(style.backgroundPositionX.matchAll(/100% - ([\d.]+)px/g), match => Number(match[1]));
    return style.appearance === 'none' && style.backgroundImage !== 'none' &&
      offsets.length === 2 && offsets.every(x => x >= inset && x < reserve);
  }));
  assert.ok(checks.length && checks.every(Boolean), 'Each dropdown arrow must sit inside the reserved end padding');
}
module.exports = {checkSelectInset};
