// 3인 대전 select screens end to end on one page (not deployed): bvn3PSelect, then each player moves its cursor and
// confirms (fighter, then assist), 1P confirms the map, the match starts with the three picks. Screenshots in <outdir>.
//   cp tools/test/three_p.html dist/ && python3 -m http.server 8766 --directory dist &
//   PW_MOD=... PLAYWRIGHT_BROWSERS_PATH=... node tools/test/three_p_select.js http://127.0.0.1:8766/three_p.html <outdir>
// Keys: P1 WASD + J, P2 arrows + Numpad1 (sent like web/netplay.js: keyCode + location 3), P3 T F G H + Z.
const { chromium } = require(process.env.PW_MOD || 'playwright');
const fs = require('fs');
const [url, out] = process.argv.slice(2);
const sleep = ms => new Promise(r => setTimeout(r, ms));
const t0 = Date.now();
const L = s => console.log(((Date.now() - t0) / 1000).toFixed(1) + ' ' + s);
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch({ headless: true, args: ['--autoplay-policy=no-user-gesture-required'] });
  const page = await b.newPage({ viewport: { width: 900, height: 600 } });
  page.on('console', m => { if (/error|panic/i.test(m.text()) && !/XG_luodi/.test(m.text())) L('console: ' + m.text().slice(0, 160)); });
  await page.goto(url);
  const call = (f, ...a) => page.evaluate(([f, a]) => { try { return P[f](...a); } catch (e) { return 'ERR ' + e; } }, [f, a]);
  let ok = false;
  for (let i = 0; i < 60 && ok !== true; i++) { await sleep(500); ok = await call('bvn3PSelect'); }
  L('bvn3PSelect ' + ok);
  await page.mouse.click(450, 300);
  let n = 0;
  const shot = async tag => { await page.screenshot({ path: `${out}/${String(++n).padStart(2, '0')}_${tag}.png` }); L('shot ' + tag); };
  const KC = { KeyW: 87, KeyA: 65, KeyS: 83, KeyD: 68, KeyJ: 74, KeyT: 84, KeyF: 70, KeyG: 71, KeyH: 72, KeyZ: 90, KeyM: 77, KeyO: 79,
    ArrowUp: 38, ArrowDown: 40, ArrowLeft: 37, ArrowRight: 39, Numpad1: 97 };
  const tap = async (code, ms = 120) => {  // synthetic, like the remote page (P2 numpad needs keyCode + location)
    const loc = code.startsWith('Numpad') ? 3 : 0;
    for (const type of ['keydown', 'keyup']) {
      const key = code.startsWith('Key') ? code.slice(3).toLowerCase() : code.startsWith('Numpad') ? code.slice(6) : code;
      await page.evaluate(([type, code, kc, loc, key]) => P.dispatchEvent(new KeyboardEvent(type, { code, key, keyCode: kc,
        which: kc, location: loc, bubbles: true, composed: true })), [type, code, KC[code], loc, key]);
      await sleep(type === 'keydown' ? ms : 260);
    }
  };
  await sleep(2500); await shot('select'); L('select ' + await call('bvn3PState'));
  await tap('KeyD'); await tap('KeyD'); await tap('ArrowLeft'); await tap('KeyH'); await tap('KeyG');
  await sleep(500); await shot('moved');
  await tap('KeyJ'); await sleep(300); await tap('Numpad1'); await sleep(300); await shot('two_ok');
  await tap('KeyZ'); await sleep(3000); await shot('assist');
  await tap('KeyD'); await tap('ArrowRight'); await tap('KeyF');
  await sleep(500); await shot('assist_moved');
  await tap('KeyJ'); await tap('Numpad1'); await tap('KeyZ'); await sleep(3000); await shot('map');
  await tap('KeyD'); await sleep(400); await tap('KeyJ'); await sleep(2500); await shot('vs');
  for (let i = 0; i < 70; i++) { await sleep(500); const s = await call('bvn3PState'); if (/^true,false,false/.test(s)) { L('fight ' + s); break; } }
  await shot('fight');
  // P3 calls its assist (M = 1P's O), then the round runs out: the match must come back to the 3P select screen
  await call('bvn3PSetQl', 1, 300); await call('bvn3PSetQl', 3, 300);  // an assist call costs qi (needs 100)
  L('before assists ' + await call('bvn3PState'));
  await tap('KeyO'); await sleep(400); L('1P O ' + await call('bvn3PState'));
  await sleep(1500);
  await tap('KeyM'); await sleep(400); L('3P M ' + await call('bvn3PState')); await shot('p3_assist');
  for (let i = 0; i < 80; i++) { await sleep(1000); const s = await call('bvn3PState'); if (!/^true/.test(s)) { L('after match ' + s); break; } }
  await sleep(2500); await shot('rematch_select'); L('rematch ' + await call('bvn3PState'));
  L('end callback ' + await page.evaluate(() => window.__end));
  await b.close();
})();
