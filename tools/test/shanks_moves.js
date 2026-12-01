// Shanks move tour (not deployed): Shanks as P1 in a 3P match (via bvn3P), then stand, walk and J / S+J / W+J / U /
// S+U / W+U / I, three screenshots each into <outdir>. Same setup as three_p.js:
//   cp tools/test/three_p.html dist/ && python3 -m http.server 8766 --directory dist &
//   PW_MOD=... PLAYWRIGHT_BROWSERS_PATH=... node tools/test/shanks_moves.js http://127.0.0.1:8766/three_p.html <outdir>
const { chromium } = require(process.env.PW_MOD);
const fs = require('fs');
const [url, out, fid = '香克斯'] = process.argv.slice(2);
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch({ headless: true, args: ['--autoplay-policy=no-user-gesture-required'] });
  const page = await b.newPage({ viewport: { width: 900, height: 600 } });
  await page.goto(url);
  const call = (f, ...a) => page.evaluate(([f, a]) => { try { return P[f](...a); } catch (e) { return 'ERR ' + e; } }, [f, a]);
  let ok = false;
  for (let i = 0; i < 60 && ok !== true; i++) { await sleep(500); ok = await call('bvn3P', fid, '一护', '卡卡西'); }
  await page.mouse.click(450, 300);
  for (let i = 0; i < 60; i++) { await sleep(500); if (/^true,false,false/.test(await call('bvn3PState'))) break; }
  await call('bvn3PSetQl', 1, 300);
  let n = 0;
  const shot = async tag => page.screenshot({ path: `${out}/${String(++n).padStart(2, '0')}_${tag}.png` });
  const hold = async (keys, ms = 140) => { for (const k of keys) await page.keyboard.down(k); await sleep(ms); for (const k of [...keys].reverse()) await page.keyboard.up(k); };
  await sleep(500); await shot('stand');
  await page.keyboard.down('KeyD'); await sleep(250); await shot('walk'); await sleep(250); await shot('walk2'); await page.keyboard.up('KeyD');
  await sleep(600);
  const seq = [['J', ['KeyJ']], ['J2', ['KeyJ']], ['J3', ['KeyJ']], ['SJ', ['KeyS', 'KeyJ']], ['WJ', ['KeyW', 'KeyJ']], ['U', ['KeyU']], ['SU', ['KeyS', 'KeyU']], ['WU', ['KeyW', 'KeyU']], ['I', ['KeyI']]];
  for (const [tag, keys] of seq) {
    await hold(keys);
    for (const d of [120, 200, 260]) { await sleep(d); await shot(tag); }
    await sleep(900);
    await call('bvn3PSetQl', 1, 300);
  }
  await b.close();
})();
