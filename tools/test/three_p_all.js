// Every fighter in a 3P match (not deployed): each id goes into the P3 slot against 鸣人 (P1) and 一护 (P2).
// Checks: P3 loads and the match starts, the 3P hit check is installed on its hurtbox, P3's J (Z key) hurts P1,
// P1's J hurts P3. Needs dist/three_p.html (copy of tools/test/three_p.html) served:
//   cp tools/test/three_p.html dist/ && python3 -m http.server 8766 --directory dist &
//   PW_MOD=$HOME/tools/pw/node_modules/playwright PLAYWRIGHT_BROWSERS_PATH=$HOME/tools/pw/browsers \
//   node tools/test/three_p_all.js http://127.0.0.1:8766/three_p.html <out.json> [id,id,...] [parallel=3]
// Without ids it reads selectableIds from work/build/game_scripts (the last build). Prints one line per fighter
// and writes all results to out.json.
const { chromium } = require(process.env.PW_MOD || 'playwright');
const fs = require('fs');
const [url, outFile, idArg, par = '3'] = process.argv.slice(2);
const ids = idArg ? idArg.split(',') : JSON.parse(fs.readFileSync('work/build/game_scripts/scripts/frame_6/DoAction.as', 'utf8')
  .match(/var selectableIds = (\[[^\]]*\])/)[1]);
const SIDE = +(process.env.SIDE || 1);
const sleep = ms => new Promise(r => setTimeout(r, ms));
const parse = s => {  // "on,done,zh,root|hp,sw,pn,x,frame,inst|..." -> {zh, p: [null, {hp, sw, pn, x, f, inst}, ...]}
  const [g, ...rest] = String(s).split("|");
  const ps = rest.slice(0, 3);  // p1..p3 (fz: and bst: debug fields follow)
  const zh = g.split(',')[2] === 'true';
  return { raw: s, zh, p: [null, ...ps.map(t => {
    if (t === '-' || !t) return null;
    const [hp, sw, pn, x, f, inst] = t.split(',');
    return { hp: +hp, sw: sw === 'true', pn: +pn, x: +x, f: +f, inst: inst === '1' };
  })] };
};
async function one(browser, id) {
  const ctx = await browser.newContext({ viewport: { width: 900, height: 600 } });
  const page = await ctx.newPage();
  const errors = [];
  page.on('console', m => { const t = m.text(); if (/error|panic/i.test(t) && !/XG_luodi/.test(t)) errors.push(t.slice(0, 160)); });
  page.on('pageerror', e => errors.push('pageerror ' + String(e).slice(0, 160)));
  const r = { id, started: false, loaded: false, installed: false, p3Hits: 0, p3Hurt: 0, errors };
  try {
    await page.goto(url);
    const call = (f, ...a) => page.evaluate(([f, a]) => { try { return P[f](...a); } catch (e) { return 'ERR ' + e; } }, [f, a]);
    for (let i = 0; i < 60 && r.started !== true; i++) { await sleep(500); r.started = await call('bvn3P', '鸣人', '一护', id); }
    if (r.started !== true) return r;
    await page.mouse.click(450, 300);
    const st = async () => parse(await call('bvn3PState'));
    let s;
    for (let i = 0; i < 90; i++) {  // load + intro, up to 45 s
      await sleep(500);
      s = await st();
      if (s.p[3] && s.p[3].hp === 1000 && !s.zh) break;
    }
    r.loaded = !!(s.p[3] && s.p[3].hp === 1000 && !s.zh);
    r.state0 = s.raw;
    if (!r.loaded) return r;
    await sleep(600);
    s = await st();
    r.installed = s.p.slice(1).every(p => p && p.inst);
    const hold = async (k, ms = 140) => { await page.keyboard.down(k); await sleep(ms); await page.keyboard.up(k); await sleep(200); };
    // P3 walks to P1; side = +1 / -1 puts it right / left of P1 (20-70 px away), 0 = either side within 70
    const approach = async (side = 0) => {
      for (let i = 0; i < 25; i++) {
        s = await st();
        const d = s.p[3].x - s.p[1].x;
        if (side === 0 ? Math.abs(d) < 70 : d * side >= 20 && d * side < 70) return;
        const goRight = side === 0 ? d < 0 : d * side < 20 ? side > 0 : side < 0;
        await hold(goRight ? 'KeyH' : 'KeyF', side && Math.abs(d) < 40 ? 90 : 180);
      }
    };
    await approach();
    const hp1 = (await st()).p[1].hp;
    for (let i = 0; i < 6; i++) { await hold('KeyZ'); if (i === 2) await approach(); }
    await sleep(500);
    s = await st();
    r.p3Hits = hp1 - s.p[1].hp;
    await sleep(2000);  // let P1 get up from P3's combo
    await approach(SIDE);  // P3 on P1's right (SIDE=+1, the side P1 faces at the start) or left (env SIDE=-1: P1 must turn)
    const hp3 = (await st()).p[3].hp;
    for (let i = 0; i < 6; i++) { await hold('KeyJ'); if (i === 2) { await sleep(800); await approach(SIDE); } }
    await sleep(500);
    s = await st();
    r.p3Hurt = hp3 - s.p[3].hp;
    r.state1 = s.raw;
  } catch (e) {
    errors.push('test ' + String(e).slice(0, 160));
  } finally {
    await ctx.close();
  }
  return r;
}
(async () => {
  const browser = await chromium.launch({ headless: true, args: ['--autoplay-policy=no-user-gesture-required'] });
  const queue = [...ids], results = [];
  await Promise.all(Array.from({ length: +par }, async () => {
    while (queue.length) {
      const id = queue.shift();
      const r = await one(browser, id);
      results.push(r);
      const ok = r.loaded && r.installed && r.p3Hits > 0 && r.p3Hurt > 0;
      console.log((ok ? 'OK  ' : 'FAIL') + ` ${id} started=${r.started} loaded=${r.loaded} installed=${r.installed}` +
        ` p3Hits=${r.p3Hits} p3Hurt=${r.p3Hurt}${r.errors.length ? ' errors=' + r.errors.length : ''}`);
      fs.writeFileSync(outFile, JSON.stringify(results, null, 1));
    }
  }));
  await browser.close();
})();
