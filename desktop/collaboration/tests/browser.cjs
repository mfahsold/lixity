const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const {spawn} = require('node:child_process');
const {once} = require('node:events');
const {launchChromium} = require('../../../scripts/browser_tools.cjs');
const executable = path.resolve(process.argv[2] || 'desktop/collaboration/target/debug/lixity-collaboration');
(async () => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'lixity-review-browser-'));
  let service, browser;
  try {
    const tokens = {};
    const members = ['owner', 'reviewer'].map(role => {
      tokens[role] = crypto.randomBytes(32).toString('hex');
      return {id:role, role, token_sha256:crypto.createHash('sha256').update(tokens[role]).digest('hex')};
    });
    const share = path.join(root, 'share.json'), config = path.join(root, 'members.json'), inbox = path.join(root, 'inbox');
    await fs.mkdir(inbox);
    await fs.writeFile(share, JSON.stringify({schema_version:'lixity-collaboration-share/1',
      chapters:[{number:1,title:'Arrival',text:'The lantern is lit.'},{number:3,title:'Return',text:'The harbour is quiet.'}]}));
    await fs.writeFile(config, JSON.stringify(members));
    service = spawn(executable, ['serve',share,config,inbox,'0']);
    const [address] = await once(service.stdout, 'data', {signal:AbortSignal.timeout(10000)});
    browser = await launchChromium();
    const reviewer = await browser.newPage({viewport:{width:320,height:900}});
    const owner = await browser.newPage();
    for (const [page, role] of [[reviewer,'reviewer'],[owner,'owner']]) {
      await page.goto('http://' + address.toString().trim());
      await page.getByLabel('Invitation token').fill(tokens[role]);
      await page.getByRole('button',{name:'Open shared chapters'}).click();
      await page.getByText('Shared chapters opened.').waitFor();
    }
    await reviewer.getByLabel('Chapter',{exact:true}).selectOption('3');
    await reviewer.getByText('The harbour is quiet.', {exact:true}).waitFor();
    await reviewer.getByLabel('Passage').fill('The harbour is quiet.');
    await reviewer.getByLabel('Suggestion or comment').fill('The harbour has fallen quiet.');
    const port = address.toString().trim().split(':').at(-1);
    service.kill();
    await once(service,'exit');
    await fs.writeFile(share, JSON.stringify({schema_version:'lixity-collaboration-share/1',
      chapters:[{number:1,title:'Arrival',text:'The lantern is lit.'},{number:3,title:'Return',text:'É. The harbour is silent. Again: The harbour is silent.'}]}));
    service = spawn(executable, ['serve',share,config,inbox,port]);
    await once(service.stdout, 'data', {signal:AbortSignal.timeout(10000)});
    let posts = 0;
    reviewer.on('request', request => { if (request.method() === 'POST') posts++; });
    await reviewer.getByRole('button',{name:'Send proposal'}).click();
    await reviewer.getByText('The share changed.',{exact:false}).waitFor();
    assert.equal(await reviewer.getByLabel('Suggestion or comment').inputValue(), 'The harbour has fallen quiet.');
    const downloadReady = reviewer.waitForEvent('download');
    await reviewer.getByRole('button',{name:'Save draft copy'}).click();
    const draftDownload = await downloadReady;
    const draft = JSON.parse(await fs.readFile(await draftDownload.path(),'utf8'));
    assert.equal(draft.chapter, 3);
    assert.equal(draft.suggestion, 'The harbour has fallen quiet.');
    assert.equal(draft.passage, 'The harbour is quiet.');
    assert.deepEqual(draft.anchor, {start_byte:0, end_byte:Buffer.byteLength(draft.passage)});
    assert.match(draft.revision, /^[a-f0-9]{64}$/);
    assert(!JSON.stringify(draft).includes(tokens.reviewer));
    await reviewer.getByRole('button',{name:'Load current shared chapter'}).click();
    await reviewer.locator('#chapter-text').getByText(/É. The harbour is silent/).waitFor();
    const confirm = reviewer.getByRole('button',{name:'Confirm passage against current chapter'});
    await confirm.click();
    await reviewer.getByText('Copy the exact passage from the current chapter and choose an occurrence if it repeats.').waitFor();
    await reviewer.getByLabel('Passage').fill('The harbour is silent.');
    await confirm.click();
    await reviewer.getByText('Copy the exact passage from the current chapter and choose an occurrence if it repeats.').waitFor();
    await reviewer.locator('#occurrence').selectOption('1');
    await confirm.click();
    await reviewer.getByText('Passage confirmed against the current review copy.', {exact:false}).waitFor();
    assert.equal(posts, 1, 'Loading and confirming must not send a proposal');
    await reviewer.getByRole('button',{name:'Send proposal'}).click();
    await reviewer.getByText('Proposal saved for the owner.').waitFor();
    await owner.getByRole('button',{name:'Refresh inbox'}).click();
    await owner.getByText(/The harbour has fallen quiet/).waitFor();
    const start = Buffer.byteLength('É. The harbour is silent. Again: ');
    await owner.getByText(new RegExp('UTF-8 bytes ' + start + '–' + (start + Buffer.byteLength('The harbour is silent.')))).waitFor();
    assert(await reviewer.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    assert.equal(posts, 2);
    console.log('Chromium: real revision conflict, draft download, recheck, explicit send and owner inbox passed.');
  } finally {
    if (browser) await browser.close();
    if (service?.exitCode === null) {
      service.kill();
      await once(service,'exit');
    }
    await fs.rm(root,{recursive:true});
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
