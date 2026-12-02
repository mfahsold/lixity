const assert = require('node:assert/strict');

async function assertControlSpacing(controls, name) {
  const result = await controls.evaluateAll(elements => {
    const boxes = elements.filter(el => el.getClientRects().length).map(el => el.getBoundingClientRect());
    const distances = boxes.flatMap((a, i) => boxes.slice(i + 1).map(b =>
      Math.max(b.left - a.right, a.left - b.right, b.top - a.bottom, a.top - b.bottom)));
    return {count: boxes.length, gap: Math.min(...distances), overflow: document.documentElement.scrollWidth > innerWidth};
  });
  assert.ok(result.count >= 2, name + ": expected at least two visible controls");
  assert.ok(result.gap >= 4, name + ': control separation ' + result.gap + 'px');
  assert.equal(result.overflow, false);
}

module.exports = {assertControlSpacing};
