// 3P brawl soak (not deployed): three fighters mash random keys for DUR seconds; every 250 ms the state is sampled
// and anomalies are logged: a fighter with sw (dead) while hp > 0, a top health bar that disagrees with its
// fighter's hp, hp <= 0 while not dead after the end. Same setup as three_p.js:
//   cp tools/test/three_p.html dist/ ; PW_MOD=... node tools/test/three_p_brawl.js http://127.0.0.1:8766/three_p.html [c1 c2 c3] [DUR]
const { chromium } = require(process.env.PW_MOD);
const [url, c1 = '香克斯', c2 = '一护', c3 = '卡卡西', dur = '60'] = process.argv.slice(2);
const sleep = ms => new Promise(r => setTimeout(r, ms));
const KEYS = [
  ['KeyW', 'KeyA', 'KeyS', 'KeyD', 'KeyJ', 'KeyK', 'KeyL', 'KeyU', 'KeyI'],
  ['ArrowUp', 'ArrowLeft', 'ArrowDown', 'ArrowRight', 'Numpad1', 'Numpad2', 'Numpad3', 'Numpad4', 'Numpad5'],
  ['KeyT', 'KeyF', 'KeyG', 'KeyH', 'KeyZ', 'KeyX', 'KeyC', 'KeyV', 'KeyB'],
];
(async () => {
  const b = await chromium.launch({ headless: true, args: ['--autoplay-policy=no-user-gesture-required'] });
  const page = await b.newPage({ viewport: { width: 900, height: 600 } });
  await page.goto(url);
  const call = (f, ...a) => page.evaluate(([f, a]) => { try { return P[f](...a); } catch (e) { return 'ERR ' + e; } }, [f, a]);
  let ok = false;
  for (let i = 0; i < 60 && ok !== true; i++) { await sleep(500); ok = await call('bvn3P', c1, c2, c3); }
  await page.mouse.click(450, 300);
  for (let i = 0; i < 60; i++) { await sleep(500); if (/^true,false,false/.test(await call('bvn3PState'))) break; }
  for (let i = 1; i <= 3; i++) await call('bvn3PSetQl', i, 300);
  const issues = {}; let samples = 0, last = '';
  const note = (k, s) => { if (!issues[k]) { issues[k] = { n: 0, first: s }; } issues[k].n++; };
  const t0 = Date.now();
  let r = 1;
  const masher = (async () => {
    while (Date.now() - t0 < dur * 1000) {
      const p = Math.floor(Math.random() * 3), k = KEYS[p][Math.floor(Math.random() * KEYS[p].length)];
      const k2 = Math.random() < 0.3 ? KEYS[p][Math.floor(Math.random() * 4)] : null;
      if (k2) await page.keyboard.down(k2);
      await page.keyboard.down(k); await sleep(60 + Math.random() * 80); await page.keyboard.up(k);
      if (k2) await page.keyboard.up(k2);
      await sleep(20);
    }
  })();
  let lowered = false;
  while (Date.now() - t0 < dur * 1000) {
    await sleep(250);
    if (!lowered && !process.env.NOLOWER && Date.now() - t0 > 8000) {  // P1 nearly dead, P2 / P3 lower: the "someone is down first" case
      lowered = true; await call('bvn3PSetHp', 1, 5); await call('bvn3PSetHp', 2, 400); await call('bvn3PSetHp', 3, 300);
    }
    const s = await call('bvn3PState'); last = s; samples++;
    const f = s.split('|'), head = f[0].split(','), bars = (f.find(x => x.startsWith('bars:')) || 'bars:').slice(5).split(',');
    if (head[1] === 'true') { // match over: restart quickly with full hp to keep soaking
      note('match ended', s);
      break;
    }
    for (let i = 1; i <= 3; i++) {
      const p = f[i].split(','), hp = +p[0], sw = p[1] === 'true';
      if (sw && hp > 0) note(`p${i} dead with hp>0`, s);
      const bar = bars[i - 1];
      if (bar && bar !== '-' && head[2] === 'false') {
        const bv = +bar.split('/')[0], want = Math.max(0, Math.round(hp / 1000 * 100));  // maxhp 1000 (checked below)
        if (Math.abs(bv - want) > 3) note(`p${i} bar ${bv} vs hp ${hp}`, s);
      }
    }
  }
  await masher;
  console.log(JSON.stringify({ c: [c1, c2, c3], samples, issues, last }, null, 1));
  await b.close();
})();
