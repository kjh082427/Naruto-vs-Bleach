// Headless check of the 3P prototype (not deployed). Needs dist/three_p.html (copy of tools/test/three_p.html) served:
//   python3 -m http.server 8766 --directory dist &
//   PW_MOD=$HOME/tools/pw/node_modules/playwright PLAYWRIGHT_BROWSERS_PATH=$HOME/tools/pw/browsers \
//   node tools/test/three_p.js http://127.0.0.1:8766/three_p.html <outdir> "<seq>" [c1,c2,c3]
// Starts a 3P match (bvn3P), waits for the intro, then runs seq (comma list):
//   wN = wait N ms; shot; ev:Numpad1:97[*n] = synthetic key on the player (how the remote page sends P2 keys); log; hpI=V = set player I's hp (bvn3PSetHp); key[+key][:ms][*n] = hold Playwright key codes
//   (KeyF, ArrowRight, Numpad1 ...). bvn3PState is printed after every step and every 500 ms during waits.
// Keys: P1 WASD + J K L U I, P2 arrows + Numpad1-5, P3 T G F H + Z X C V B.
const { chromium } = require(process.env.PW_MOD || 'playwright');
const fs = require('fs');
const [url, out, seq = '', ids = '鸣人,一护,卡卡西'] = process.argv.slice(2);
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ headless: true, args: ['--autoplay-policy=no-user-gesture-required'] });
  const page = await browser.newPage({ viewport: { width: 900, height: 600 } });
  page.on('console', m => { if (/error|panic/i.test(m.text())) console.log('console:', m.text()); });
  await page.goto(url);
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const call = (f, ...a) => page.evaluate(([f, a]) => { try { return P[f](...a); } catch (e) { return 'ERR ' + e; } }, [f, a]);
  let ok = false;
  for (let i = 0; i < 60 && ok !== true; i++) { await sleep(500); ok = await call('bvn3P', ...ids.split(',')); }
  console.log('bvn3P:', ok);
  await page.mouse.click(450, 300);
  const t0 = Date.now();
  const log = async tag => console.log(((Date.now() - t0) / 1000).toFixed(1), tag, await call('bvn3PState'),
    'end=' + await page.evaluate(() => window.__end));
  for (let i = 0; i < 26; i++) {  // VS loading screen + intro; screenshots load_*.png along the way
    await sleep(500);
    if (i % 4 === 3) await log('intro');
    if (i % 3 === 1) await page.screenshot({ path: `${out}/load_${String(i).padStart(2, '0')}.png` });
  }
  let shot = 0;
  for (const s of seq.split(',').filter(Boolean)) {
    if (/^w\d+$/.test(s)) { for (let t = +s.slice(1); t > 0; t -= 500) { await sleep(Math.min(500, t)); await log(s); } continue; }
    if (s === 'shot') { await page.screenshot({ path: `${out}/${String(++shot).padStart(2, '0')}.png` }); continue; }
    if (s === 'log') { await log(s); continue; }
    let m = s.match(/^ev:(\w+):(\d+)(?:\*(\d+))?$/);  // synthetic key like web/netplay.js (P2 numpad: keyCode, location 3)
    if (m) {
      for (let n = 0; n < (+m[3] || 1); n++) {
        for (const type of ['keydown', 'keyup']) {
          await page.evaluate(([type, code, kc]) => P.dispatchEvent(new KeyboardEvent(type, {code, key: String(kc - 96),
            keyCode: kc, which: kc, location: 3, bubbles: true, composed: true, cancelable: true})), [type, m[1], +m[2]]);
          await sleep(type === 'keydown' ? 140 : 150);
        }
      }
      await log(s); continue;
    }
    m = s.match(/^hp(\d)=(\d+)$/);
    if (m) { await call('bvn3PSetHp', +m[1], +m[2]); await log(s); continue; }
    m = s.match(/^([A-Za-z0-9+]+)(?::(\d+))?(?:\*(\d+))?$/);
    if (!m) continue;
    const keys = m[1].split('+');
    for (let n = 0; n < (+m[3] || 1); n++) {
      for (const k of keys) await page.keyboard.down(k);
      await sleep(+m[2] || 140);
      for (const k of [...keys].reverse()) await page.keyboard.up(k);
      await sleep(150);
    }
    await log(s);
  }
  await browser.close();
})();
