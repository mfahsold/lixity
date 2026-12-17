const assert = require('node:assert/strict');

async function checkSelectInset(fields, {allLabels = false} = {}) {
  const checks = await fields.evaluateAll(async (nodes, measureLabels) => {
    await document.fonts.ready;
    return nodes.map(field => {
      const style = getComputedStyle(field);
      const inset = parseFloat(style.paddingInlineStart);
      const reserve = parseFloat(style.paddingInlineEnd);
      const offsets = Array.from(style.backgroundPositionX.matchAll(/100% - ([\d.]+)px/g), match => Number(match[1]));
      const half = parseFloat(style.backgroundSize);
      const arrow = style.appearance === 'none' && style.backgroundImage !== 'none' &&
        offsets.length === 2 && half > 0 && Math.abs(offsets[0] - offsets[1] - half) < 0.1 &&
        offsets[1] >= inset && offsets[0] + half <= reserve;
      const available = field.clientWidth - inset - reserve;
      const context = document.createElement('canvas').getContext('2d');
      context.font = [style.fontStyle, style.fontWeight, style.fontSize, style.fontFamily].join(' ');
      const fits = !measureLabels || Array.from(field.options).every(option =>
        Math.floor(context.measureText(option.label).width) <= available);
      return {id: field.id || field.className, arrow, available, fits};
    });
  }, allLabels);
  assert.ok(checks.length, 'Expected a dropdown');
  for (const check of checks) {
    assert.ok(check.arrow && check.available > 0 && check.fits, JSON.stringify(check));
  }
}
module.exports = {checkSelectInset};
