// Bounded waits for test choreography promises.
//
// Suites hold real requests behind gates and later release them; the held
// promise resolves only when the page issues the expected request. Awaiting
// it without a bound once hung a whole suite forever when the request never
// arrived. This helper fails fast and names the missing request instead.
async function awaitHeld(promise, label, timeoutMs = 10000) {
  let timer;
  try {
    return await Promise.race([promise, new Promise((_, reject) => {
      timer = setTimeout(() => reject(new Error(`Timed out waiting for ${label}`)), timeoutMs);
    })]);
  } finally { clearTimeout(timer); }
}

module.exports = {awaitHeld};
