// 원격 3인 대전 end-to-end (not deployed): host + two guests through the real PeerJS broker (needs internet).
// Same setup as remote2p.js (dist/ served on 8766, PW_MOD, PLAYWRIGHT_BROWSERS_PATH):
//   node tools/test/remote3p.js http://127.0.0.1:8766/ <outdir>   (ABORT=1: guest #1 leaves mid-match instead)
// When the third person joins, the host's game goes to its 3P select screen (bvn3PSelect). Then, with real keyboards
// (guests' keys travel over the data channel): J on all three pages confirms the fighter, again for the assist, the host's J
// picks the map and the match starts. Guest #2's WASD/J moves P3 (checked with bvn3PState), then P1/P2 hp are set
// to 0-ish so P3 wins, every page shows the result and the host game is back on the 3P select screen.
const { chromium } = require(process.env.PW_MOD);
const fs = require('fs');
const [url, out] = process.argv.slice(2);
const sleep = ms => new Promise(r => setTimeout(r, ms));
const t0 = Date.now();
const L = s => console.log(((Date.now() - t0) / 1000).toFixed(1) + ' ' + s);
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ headless: true, args: ['--autoplay-policy=no-user-gesture-required'] });
  const page = async () => (await browser.newContext({ viewport: { width: 1280, height: 720 } })).newPage();
  const host = await page();
  await host.goto(url); await sleep(2500);
  await host.click('#rp-host3');
  await host.waitForFunction(() => /보내 주세요/.test(document.getElementById('rp-status').textContent), null, { timeout: 20000 });
  const code = await host.textContent('#rp-room-code');
  L('room ' + code);
  const guests = [];
  for (let i = 0; i < 2; i++) {
    const g = await page();
    await g.goto(url + '#join=' + code); await sleep(500);
    await g.click('#rp-join button');
    await g.waitForFunction(() => document.getElementById('remote').dataset.state === 'guest-live', null, { timeout: 30000 });
    guests.push(g);
    L('guest ' + (i + 1) + ' live');
  }
  const st = pg => pg.evaluate(() => { try { return BVN.player().bvn3PState(); } catch (e) { return 'ERR ' + e; } });
  const root = async () => +(await st(host)).split('|')[0].split(',')[3];
  const g1 = guests[0], g2 = guests[1];
  for (let i = 0; i < 60 && (await root()) !== 46; i++) await sleep(500);
  L('host on 3P select: root=' + await root() + ' ' + (await st(host)).split('|')[0] + ' phase=' + await host.evaluate(() => window.__rp.phase));
  L('host panel: ' + await host.textContent('#tr-status'));
  L('g2 panel: ' + await g2.textContent('#tr-status') + ' | hint: ' + await g2.textContent('#hint'));
  await host.mouse.click(900, 360);
  await g1.click('.rp-video').catch(() => {});
  await g2.click('.rp-video').catch(() => {});
  const tap = async pg => { await pg.keyboard.down('KeyJ'); await sleep(160); await pg.keyboard.up('KeyJ'); await sleep(300); };
  for (const what of ['fighter', 'assist']) {
    for (const pg of [host, g1, g2]) await tap(pg);
    await sleep(3000);
    L('after ' + what + ' confirms: ' + (await st(host)).split('|')[0]);
    await host.screenshot({ path: out + '/host_' + what + '.png' });
  }
  await tap(host);  // map (1P)
  for (let i = 0; i < 60 && !(await st(host)).startsWith('true,false,false'); i++) await sleep(500);
  L('match started: ' + await st(host));
  for (let i = 0; i < 24; i++) { await sleep(500); if (i % 8 === 7) L('host game: ' + await st(host)); }
  await host.screenshot({ path: out + '/host_start.png' });
  // guest #2 (= P3) walks left with its own WASD and slashes with J
  const before = await st(host);
  await g2.keyboard.down('KeyA'); await sleep(800); await g2.keyboard.up('KeyA'); await sleep(300);
  for (let i = 0; i < 3; i++) { await g2.keyboard.down('KeyJ'); await sleep(140); await g2.keyboard.up('KeyJ'); await sleep(200); }
  L('before P3 keys: ' + before);
  L('after  P3 keys: ' + await st(host));
  await g2.screenshot({ path: out + '/guest2_video.png' });
  if (process.env.ABORT) {  // guest #1 leaves mid-match: the host aborts the match (bvn3PAbort) and the room waits
    await guests[0].close();
    for (let i = 0; i < 60; i++) { await sleep(500); if (i % 12 === 11) L("host game after g1 left: " + await st(host)); }  // 30 s: a closed tab is noticed after SILENT_MS (20 s)
    for (const [n, pg] of [['host', host], ['g2', g2]]) {
      L(n + ': ' + await pg.evaluate(() => JSON.stringify({ phase: window.__rp.phase, n: window.__rp.n })) + ' | ' + await pg.textContent('#tr-status'));
    }
    L('host game root after abort: ' + (await st(host)).split('|')[0]);
    await browser.close();
    return;
  }
  await host.evaluate(() => { const p = BVN.player(); p.bvn3PSetHp(1, 0); p.bvn3PSetHp(2, 5); });
  // P3 walks right to P2 and slashes: the hit KOs P2 (P1 is already down from hp 0 at its next hit check) -> P3 wins
  // close in on P2 by its x position (from bvn3PState) and keep slashing until the match is over
  for (let r = 0; r < 20 && (await host.evaluate(() => window.__rp.last)) == null; r++) {
    const f = (await st(host)).split('|').map(x => x.split(',')), x2 = +f[2][3], x3 = +f[3][3];
    const k = x3 > x2 + 90 ? 'KeyA' : x3 < x2 - 90 ? 'KeyD' : null;
    if (k) { await g2.keyboard.down(k); await sleep(Math.min(1500, Math.abs(x3 - x2) * 3)); await g2.keyboard.up(k); await sleep(150); }
    for (let i = 0; i < 3; i++) { await g2.keyboard.down('KeyJ'); await sleep(140); await g2.keyboard.up('KeyJ'); await sleep(250); }
  }
  for (let i = 0; i < 16; i++) { await sleep(500); if (i % 4 === 3) L('host game: ' + await st(host)); }
  L('host game root after the match: ' + (await st(host)).split('|')[0]);
  for (const [n, pg] of [['host', host], ['g1', g1], ['g2', g2]]) {
    L(n + ': ' + await pg.evaluate(() => JSON.stringify({ phase: window.__rp.phase, last: window.__rp.last })) + ' | ' + await pg.textContent('#tr-status'));
  }
  await browser.close();
})();
