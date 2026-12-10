const {test} = require('node:test');
const assert = require('node:assert/strict');
const {awaitHeld} = require('./await-held.cjs');

test('awaitHeld resolves with the held value', {timeout: 2000}, async () => {
  assert.equal(await awaitHeld(Promise.resolve('ready'), 'a ready request', 1000), 'ready');
});

test('awaitHeld rejects with the missing request named instead of hanging', {timeout: 2000}, async () => {
  await assert.rejects(
    awaitHeld(new Promise(() => {}), 'the held reader-speech request to arrive', 50),
    /Timed out waiting for the held reader-speech request to arrive/,
  );
});
