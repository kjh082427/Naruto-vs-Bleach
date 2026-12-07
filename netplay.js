// 원격 2P: two browsers play one match over WebRTC, with nothing running on our side but GitHub Pages.
//
// The host runs the game. Its screen (Ruffle canvas.captureStream) and sound (window.__bvnAudioTaps, see the
// audio tap in index.html) go to the guest as two one-way PeerJS media calls. The guest runs no game; it shows
// the video and sends its keys back over a data channel. The host turns them into the game's 2P keys
// (arrows + numpad 1-6) and dispatches them on its Ruffle player.
//
// Matchmaking: PeerJS's free public broker (0.peerjs.com) finds the host by room code (peer id PREFIX + code).
// NAT: Google + Cloudflare STUN (ICE below). No TURN relay: PeerJS's free TURN hosts are gone from DNS (checked
// 2026-11-18) and no free relay works without an account, so two strict NATs (symmetric) cannot connect.
// Once connected, traffic is browser to browser.
//
// On join, the host's game jumps straight to VS 사람 character select (player.bvnVsHuman(), an ExternalInterface
// callback that tools/build.py adds to game.swf), so both people see the same select screen at once.
//
// Two kinds of room, chosen by the host's button and never mixed:
//   2P room (2P 방 만들기): one guest, whose keys are the host's 2P keys; the game jumps to VS 사람 (above).
//   3P room (3P 방 만들기, 3인 대전 시험판 = 1 vs 1 vs 1): two guests, #1 = host's 2P keys and #2 = 3P keys (each keeps
//     its slot while the other leaves; a newcomer takes the free one). Both keep pressing their own WASD/JKLUIO.
//     Until three people are in it only waits. With the third the host page calls player.bvn3PSelect(): the game shows
//     its 3-player select screen (fighter, assist, map; cursors 1P blue, 2P red, 3P green) and every guest's keys are
//     forwarded to its slot from then on. The game starts the match by itself, calls window.bvn3PEnd(winner) when it
//     ends and returns to the select screen (rematch). If someone leaves the host page calls player.bvn3PAbort()
//     and everybody waits again. bvnVsHuman is never used in a 3P room.
//
// Host <-> guest data messages (besides keys {k,d}, {up}, ping {p}/{q}, {need}, {vs}, {fail}, {hidden}):
//   host -> guest  {full: 2|3}             room is full (the number is the room's kind, for the wording)
//                  {room: 3, slot: 2|3}    3P room only: sent on connect, tells the guest which P it is
//                  {s3: {phase: 'wait'|'play', present: [bool x3], n, last, note}}
//                                          3P room: who is in (play = the three are in and the game is on its select/match),
//                                          last winner (null|0|1|2|3), a short note
//
// Page contract (index.html): window.BVN = {player(), dropPlayer(), stage, setHint(text), clearHint()};
// #remote section with data-state idle|hosting|host-live|joining|guest-live and the rp-* elements below;
// #trio section (data-mode remote|off, shown in 3P rooms) with the tr-* elements.
(function () {
  'use strict';
  const PREFIX = 'bvnvs-rea-2p-';
  const ALPHA = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';  // no 0/O/1/I
  const CODE_RE = /^[A-Z2-9]{6}$/;
  const OPTS = {config: {iceServers: [{urls: 'stun:stun.l.google.com:19302'}, {urls: 'stun:stun.cloudflare.com:3478'}]}};
  // host-side 2P keys: [code, key, keyCode, location]
  const P2 = {
    up: ['ArrowUp', 'ArrowUp', 38, 0], down: ['ArrowDown', 'ArrowDown', 40, 0],
    left: ['ArrowLeft', 'ArrowLeft', 37, 0], right: ['ArrowRight', 'ArrowRight', 39, 0],
    b1: ['Numpad1', '1', 97, 3], b2: ['Numpad2', '2', 98, 3], b3: ['Numpad3', '3', 99, 3],
    b4: ['Numpad4', '4', 100, 3], b5: ['Numpad5', '5', 101, 3], b6: ['Numpad6', '6', 102, 3],
  };
  // host-side 3P keys: T F G H + Z X C V B M (same b1..b6 meaning as P2's J K L U I O)
  const P3 = {
    up: ['KeyT', 't', 84, 0], down: ['KeyG', 'g', 71, 0], left: ['KeyF', 'f', 70, 0], right: ['KeyH', 'h', 72, 0],
    b1: ['KeyZ', 'z', 90, 0], b2: ['KeyX', 'x', 88, 0], b3: ['KeyC', 'c', 67, 0],
    b4: ['KeyV', 'v', 86, 0], b5: ['KeyB', 'b', 66, 0], b6: ['KeyM', 'm', 77, 0],
  };
  const PKEYS = {2: P2, 3: P3};
  const GUEST2_HINT = '키보드는 방장 게임의 2P로 들어가요. 1P 키(WASD, J K L U I O) 그대로 누르면 돼요.';
  // guest keyboard -> 2P key: the usual 1P keys, or the 2P keys themselves
  const GUEST = {
    KeyW: 'up', KeyS: 'down', KeyA: 'left', KeyD: 'right',
    KeyJ: 'b1', KeyK: 'b2', KeyL: 'b3', KeyU: 'b4', KeyI: 'b5', KeyO: 'b6',
    ArrowUp: 'up', ArrowDown: 'down', ArrowLeft: 'left', ArrowRight: 'right',
    Numpad1: 'b1', Numpad2: 'b2', Numpad3: 'b3', Numpad4: 'b4', Numpad5: 'b5', Numpad6: 'b6',
  };

  const $ = id => document.getElementById(id);
  window.bvn3PEnd = function () {};  // the game calls this when a 3인 대전 ends (real handler below)
  const box = $('remote');
  if (!box || !window.BVN) return;
  const ui = {
    host: $('rp-host'), form: $('rp-join'), input: $('rp-code'), code: $('rp-room-code'),
    copy: $('rp-copy'), leave: $('rp-leave'), status: $('rp-status'), ping: $('rp-ping'), keyDot: $('rp-key'), cover: $('rp-cover'),
    host3: $('rp-host3'),
    trio: $('trio'), t3stat: $('tr-status'), t3list: $('tr-list'),
  };
  // message over the empty game screen of a guest page (invite link, connecting, disconnected); null hides it
  const cover = (title, line) => {
    ui.cover.hidden = !title;
    ui.cover.replaceChildren(...(title ? [Object.assign(document.createElement('b'), {textContent: title}), line] : []));
  };
  let dotTimer = 0;
  const blink = () => {  // shows on both sides that a key went through (guest: sent, host: received)
    ui.keyDot.hidden = false; ui.keyDot.classList.add('on');
    clearTimeout(dotTimer); dotTimer = setTimeout(() => ui.keyDot.classList.remove('on'), 300);
  };
  const state = s => { box.dataset.state = s; updateTrio(); };
  const say = (text, bad) => { ui.status.textContent = text; ui.status.classList.toggle('bad', !!bad); };
  const showPing = ms => { ui.ping.textContent = ms == null ? '' : '핑 ' + Math.round(ms) + 'ms'; };
  window.__rp = {log: []};  // test hook: connection events, last RTT
  const log = s => { window.__rp.log.push(Math.round(performance.now()) + ' ' + s); };

  // peer: our PeerJS peer. Host: guests = [{c, ok, calls, slot}], slot = the P number whose keys the guest types (2, or 2/3).
  // Guest: conn = the data channel to the host, calls = its incoming media calls.
  let shot = null;  // host: the shared screen capture {canvas, stream}
  let peer = null, conn = null, guests = [], calls = [], pingTimer = 0, vsTimer = 0, t3Timer = 0, role = null;
  let mode3 = false, mySlot = 1, s3 = null;  // this page is in a 3P room; which P I am; {phase, present, ...} from the host
  const live = () => guests.filter(g => g.ok);

  function makeCode() {
    const r = crypto.getRandomValues(new Uint8Array(6));
    return Array.from(r, b => ALPHA[b % ALPHA.length]).join('');
  }
  function linkFor(code) { return location.href.split('#')[0] + '#join=' + code; }
  function errText(e) {
    switch (e && e.type) {
      case 'peer-unavailable': return '그 코드의 방이 없어요. 코드를 다시 확인해 주세요.';
      case 'network': case 'server-error': case 'socket-error': case 'socket-closed':
        return '연결 중개 서버에 닿지 못했어요. 인터넷 연결을 확인하고 다시 시도해 주세요.';
      case 'browser-incompatible': return '이 브라우저는 원격 대전을 지원하지 않아요. 크롬이나 엣지를 써 주세요.';
      default: return '연결에 실패했어요' + (e && e.type ? ' (' + e.type + ')' : '') + '. 다시 시도해 주세요.';
    }
  }
  // pings every open data channel (host: all guests, guest: the host). A side that has heard nothing for
  // SILENT_MS (a closed tab without pagehide, a frozen browser, lost network) is closed, so its 'close' handler
  // runs: the host frees the slot (3P: aborts the match), the guest shows the disconnect.
  // 20 s: with two guests the host encodes two streams while the game loads fighters; a busy host answered pings
  // late and 8 s dropped live players (3P test, 2026-12-02)
  const SILENT_MS = 20000;
  const OPEN_MS = 15000;  // a data connection not open by then never will be
  const seen = c => { c._seen = performance.now(); };
  function startPing() {
    clearInterval(pingTimer);
    pingTimer = setInterval(() => {
      const now = performance.now();
      for (const c of conn ? [conn] : guests.map(g => g.c)) {
        if (c.open) c.send({p: now});
        if (c._seen && now - c._seen > SILENT_MS) { log('silent ' + Math.round(now - c._seen) + 'ms: closing'); c._seen = 0; c.close(); }
      }
    }, 2000);
  }
  function onPingMsg(c, m) {
    if ('p' in m) c.send({q: m.p});
    else if ('q' in m) { window.__rp.rtt = performance.now() - m.q; showPing(window.__rp.rtt); }
  }
  function hangUp(list) {
    for (const c of list) { try { c.close(); } catch (e) {} }
    list.length = 0;
  }
  // Clear the variables before closing: close/disconnect handlers fire synchronously and must see that the
  // object is no longer current (else e.g. the host's 'disconnected' handler re-registers a room being closed).
  function reset() {
    reset3();
    if (shot) { for (const t of shot.stream.getTracks()) t.stop(); shot = null; }
    clearInterval(pingTimer);
    clearInterval(vsTimer);
    hangUp(calls);
    const c = conn, p = peer, gs = guests;
    conn = peer = null; guests = []; role = null;
    for (const g of gs) { hangUp(g.calls); try { g.c.close(); } catch (e) {} }
    if (c) { try { c.close(); } catch (e) {} }
    if (p) { try { p.destroy(); } catch (e) {} }
    showPing(null);
  }

  // ---- host --------------------------------------------------------------------------------------------------

  const held = new Set();  // 'slot+key', e.g. '2up', '3b1'
  function press(slot, k, down) {
    const p = BVN.player(), tbl = PKEYS[slot], id = slot + k;
    if (!p || !tbl || !Object.hasOwn(tbl, k)) return;
    const def = tbl[k];
    if (down ? held.has(id) : !held.has(id)) return;
    down ? held.add(id) : held.delete(id);
    // Ruffle only takes keys while the player has focus (same as a real keyboard).
    if (down && document.activeElement !== p) p.focus({preventScroll: true});
    const [code, key, keyCode, location] = def;
    p.dispatchEvent(new KeyboardEvent(down ? 'keydown' : 'keyup',
      {code, key, keyCode, which: keyCode, location, bubbles: true, composed: true, cancelable: true}));
  }
  function releaseAll(slot) { for (const id of [...held]) if (!slot || id[0] == slot) press(+id[0], id.slice(1), false); }

  function tuneSender(pc) {
    for (const s of pc.getSenders()) {
      if (!s.track || s.track.kind !== 'video') continue;
      const prm = s.getParameters();
      if (!prm.encodings || !prm.encodings.length) continue;
      const w = s.track.getSettings().width || 900;
      prm.encodings[0].maxBitrate = mode3 ? 1500000 : 3000000;  // 3P: two streams share the host's upload
      prm.encodings[0].maxFramerate = 30;
      if (w > 960) prm.encodings[0].scaleResolutionDownBy = w / 900;  // hi-DPI canvas: send ~900 px wide
      prm.degradationPreference = 'maintain-framerate';               // drop resolution, not frames
      s.setParameters(prm).catch(err => log('setParameters ' + err));
    }
  }
  function sendScreen(g) {
    const p = BVN.player(), guestId = g.c.peer;
    const canvas = p && p.shadowRoot && p.shadowRoot.querySelector('canvas');
    if (!canvas || !canvas.captureStream) { say('게임 화면을 찾지 못했어요. 게임이 뜬 뒤 다시 시도해 주세요.', true); return; }
    // one capture for every guest (a second captureStream doubles the host's capture work)
    if (!shot || shot.canvas !== canvas || !shot.stream.getVideoTracks().some(t => t.readyState === 'live')) {
      shot = {canvas, stream: canvas.captureStream(30)};  // the game runs at 30 fps
      const v = shot.stream.getVideoTracks()[0];
      if (v && 'contentHint' in v) v.contentHint = 'motion';
    }
    const screen = shot.stream;
    const vc = peer.call(guestId, screen, {metadata: {kind: 'video'}});
    g.calls.push(vc);
    const pc = window.__rp.pc = vc.peerConnection;
    if (pc) pc.addEventListener('connectionstatechange', () => {
      log('host pc ' + pc.connectionState);
      if (pc.connectionState === 'connected') tuneSender(pc);
      if (pc.connectionState === 'failed') {
        say('상대와 화면 연결에 실패했어요(네트워크가 막혀 있을 수 있어요). 나가기 후 새 방으로 다시 시도하거나 다른 네트워크(예: 휴대폰 핫스팟)를 써 보세요.', true);
        if (g.c.open) g.c.send({fail: 1});
      }
    });
    // Sound goes in a call of its own: sent in the same stream, the receiver holds the video back to keep it
    // in sync with the (slower) audio, which measured +250 ms of picture delay.
    const sound = new MediaStream();
    for (const tap of window.__bvnAudioTaps || []) for (const t of tap.stream.getAudioTracks()) sound.addTrack(t);
    if (sound.getAudioTracks().length) g.calls.push(peer.call(guestId, sound, {metadata: {kind: 'audio'}}));
  }

  // Put the host's game on VS 사람 character select. The callback answers false while the game is still loading,
  // so retry until it says yes; then tell the guest.
  const LIVE_MSG = '연결됐어요! 둘 다 캐릭터 선택 화면이에요. 내 키보드가 1P, 상대가 2P예요. 이 창을 내리거나 탭을 바꾸면 상대 화면도 멈춰요.';
  function startVs(g) {
    clearInterval(vsTimer);
    let tries = 0;
    const go = () => {
      if (mode3 || !guests.includes(g)) return clearInterval(vsTimer);
      const p = BVN.player();
      let ok = false;
      try { ok = !!(p && typeof p.bvnVsHuman === 'function' && p.bvnVsHuman()); } catch (e) { log('vs ' + e); }
      if (ok) {
        clearInterval(vsTimer);
        log('host vs select');
        say(LIVE_MSG);
        if (document.activeElement !== p) p.focus({preventScroll: true});
        g.c.send({vs: 1});
      } else if (++tries === 60) {  // ~30 s: old cached game.swf without the callback, or it never finished loading
        clearInterval(vsTimer);
        say('연결됐어요! 메뉴에서 ‘VS 사람’을 고르세요(자동으로 넘어가지 못했어요).', true);
      }
    };
    vsTimer = setInterval(go, 500);
    go();
  }

  // ---- 3P room -----------------------------------------------------------------------------------------------

  const resText = w => w ? '승자: ' + w + 'P' : '무승부';
  const CURSOR = ['파랑', '빨강', '초록'];  // cursor colour of 1P / 2P / 3P on the game's 3P select screen
  const room3 = () => role === 'host' && mode3;
  const present = () => [true, live().some(g => g.slot === 2), live().some(g => g.slot === 3)];
  function fresh3(last, note) {  // 'play' (game on its select screen / in a match) once all three are in the room, else 'wait'
    const pr = present(), n = pr.filter(Boolean).length;
    return {phase: n === 3 ? 'play' : 'wait', present: pr, n, last, note: note || null};
  }
  const tstat = (text, bad) => { ui.t3stat.textContent = text; ui.t3stat.classList.toggle('bad', !!bad); };
  function syncRp() {
    Object.assign(window.__rp, {mode: mode3 ? 3 : 2, role, slot: mySlot, phase: s3 && s3.phase,
      last: s3 && s3.last, n: s3 && s3.n, guests: role === 'host' ? live().length : undefined});
  }
  // trio panel: only in a 3P room
  function updateTrio() {
    const st = box.dataset.state;
    const on = mode3 && (st === 'hosting' || st === 'host-live' || st === 'guest-live');
    ui.trio.dataset.mode = on ? 'remote' : 'off';
    document.body.classList.toggle('t3', on);
    render3();
    syncRp();
  }
  function render3() {
    if (ui.trio.dataset.mode !== 'remote') return;
    const t = s3 || fresh3(null, null);
    ui.t3list.replaceChildren(...t.present.map((here, i) => {
      const li = document.createElement('li');
      li.className = (here ? 'done ' : '') + (i + 1 === mySlot ? 'me' : '');
      li.append(Object.assign(document.createElement('b'), {textContent: (i + 1) + 'P' + (i ? '' : ' 방장') + (i + 1 === mySlot ? ' (나)' : '')}),
        Object.assign(document.createElement('span'), {textContent: !here ? '기다리는 중…' : t.phase === 'play' ? CURSOR[i] + ' 커서' : '들어옴'}));
      return li;
    }));
    const msg = t.phase === 'wait' ? t.n + '/3명 — ' + (t.n === 2 ? '한' : '두') + ' 명 더 기다리는 중이에요. 세 명이 모이면 게임 화면에서 캐릭터를 골라요.'
      : (t.last != null ? '지난 판 결과 · ' + resText(t.last) + '. 다시 ' : '세 명이 모였어요! ') +
        '게임 화면에서 각자 캐릭터와 조력자를 고르세요. 1P 파랑 · 2P 빨강 · 3P 초록 커서. 맵은 1P(방장)가 골라요.';
    tstat((t.note ? t.note + ' ' : '') + msg);
  }
  // Put the host's game on its 3P select screen (fighter -> assist -> map; the game then starts the match itself).
  // The callback answers false while the game is still loading: retry ~20 s.
  function startSelect() {
    clearInterval(t3Timer);
    let tries = 0;
    const go = () => {
      const p = BVN.player();
      let ok = false;
      try { ok = !!(p && typeof p.bvn3PSelect === 'function' && p.bvn3PSelect()); } catch (e) { log('3p ' + e); }
      if (ok) {
        clearInterval(t3Timer);
        log('3p select');
        if (document.activeElement !== p) p.focus({preventScroll: true});
      } else if (++tries === 40) {
        clearInterval(t3Timer);
        say('3인 대전 선택 화면으로 넘어가지 못했어요. 게임이 아직 안 떴거나 예전 게임 파일일 수 있어요. 새로고침 후 다시 해 보세요.', true);
      }
    };
    t3Timer = setInterval(go, 500);
    go();
  }
  function abort3() {  // leave the 3P select / match silently (game goes to its menu, no bvn3PEnd)
    try { const p = BVN.player(); if (p && typeof p.bvn3PAbort === 'function') p.bvn3PAbort(); } catch (e) { log('3p abort ' + e); }
  }
  function hint3() {  // who am I (cursor colour), and that the 1P keys are mine (a 2P host keeps the normal hint)
    if (role === 'host') { if (mode3) BVN.setHint('3인 대전 방이에요. 내가 1P(파랑 커서)예요: WASD, J K L U I O로 조작해요.'); }
    else if (role === 'guest') BVN.setHint(mode3
      ? '3인 대전 방이에요. 내가 ' + mySlot + 'P(' + CURSOR[mySlot - 1] + ' 커서)예요. 1P 키(WASD, J K L U I O) 그대로 누르면 돼요.' : GUEST2_HINT);
  }
  function reset3() {
    clearInterval(t3Timer);
    releaseAll();
    if (room3()) BVN.clearHint();
    mode3 = false; s3 = null; mySlot = 1;
    updateTrio();
  }
  function bcast3() {
    for (const g of live()) if (g.c.open) g.c.send({s3});
    render3();
    syncRp();
  }
  // The room's head count changed: wait again (the caller aborts a running select/match first), or, with
  // the third person in, send the host's game to its 3P select screen.
  function sync3(last, note) {
    clearInterval(t3Timer);
    releaseAll();
    s3 = fresh3(last, note);
    bcast3();
    if (s3.phase === 'play') startSelect();
  }
  // The game calls this when a 3인 대전 ends (then returns to its 3P select by itself): show the result everywhere.
  window.bvn3PEnd = w => {
    w = +w || 0;
    log('3p end ' + w);
    if (!room3() || !s3) return;
    releaseAll();
    s3.last = w;
    s3.note = null;
    bcast3();
  };

  // ---- host: room --------------------------------------------------------------------------------------------

  function onJoin(g) {
    state('host-live');
    sendScreen(g);
    startPing();
    if (mode3) {
      g.c.send({room: 3, slot: g.slot});
      sync3(null, g.slot + 'P가 들어왔어요.');
      say(s3.n === 3 ? '세 명이 모였어요! 게임 화면에서 각자 캐릭터와 조력자를 고르세요. 내 키보드가 1P(파랑 커서)예요.' : s3.n + '/3명 — 한 명 더 기다리는 중이에요.');
    } else { say('연결됐어요! 캐릭터 선택 화면으로 넘어가는 중…'); startVs(g); }
  }
  function onLeave(g) {
    if (!mode3) {
      clearInterval(pingTimer);
      clearInterval(vsTimer);
      showPing(null);
      state('hosting');
      say('상대가 나갔어요. 같은 코드로 다시 들어올 수 있어요.');
      return;
    }
    const wasPlay = s3 && s3.phase === 'play';
    if (wasPlay) abort3();
    sync3(null, g.slot + 'P가 나갔어요.' + (wasPlay ? ' 대전을 멈췄어요.' : ''));
    if (!live().length) { clearInterval(pingTimer); showPing(null); state('hosting'); }
    say(g.slot + 'P가 나갔어요. ' + s3.n + '/3명 — 다시 기다리는 중이에요. 같은 코드로 들어올 수 있어요.');
  }

  function host(kind) {
    reset();
    role = 'host';
    mode3 = kind === 3;
    const cap = mode3 ? 2 : 1;
    const code = makeCode();
    state('hosting');
    ui.code.textContent = code;
    say('방을 만드는 중…');
    if (mode3) { s3 = fresh3(null, null); hint3(); updateTrio(); }
    const me = peer = new Peer(PREFIX + code, OPTS);
    peer.on('open', () => {
      log('host open ' + code + (mode3 ? ' 3P' : ''));
      say(mode3 ? '코드나 링크를 두 명에게 보내 주세요. 세 명이 모이면 게임 화면에서 캐릭터를 골라요.' : '코드나 링크를 상대에게 보내 주세요. 상대가 들어오면 바로 연결돼요.');
    });
    peer.on('error', e => {
      log('host error ' + e.type);
      if (e.type === 'unavailable-id') return host(kind);  // code clash: draw another
      if (e.type === 'peer-unavailable') return;           // guest vanished before the call
      say(errText(e), true);
    });
    peer.on('disconnected', () => {  // lost the broker (not the guest): re-register so the room stays findable
      setTimeout(() => { if (peer === me && me.disconnected && !me.destroyed) me.reconnect(); }, 1000);
    });
    peer.on('connection', c => {
      if (guests.length >= cap) {
        c.on('open', () => { c.send({full: mode3 ? 3 : 2}); setTimeout(() => c.close(), 500); });
        return;
      }
      const g = {c, ok: false, calls: [], slot: [2, 3].find(s => !guests.some(o => o.slot === s))};
      guests.push(g);
      c.on('open', () => {
        if (!guests.includes(g)) return;
        seen(c);
        log('host conn open ' + c.peer + ' slot ' + g.slot);
        g.ok = true;
        onJoin(g);
      });
      c.on('data', m => {
        seen(c);
        if (!m || typeof m !== 'object' || !g.ok) return;
        if ('k' in m) {
          blink();
          if (!mode3 || s3.phase === 'play') press(g.slot, m.k, !!m.d);  // 3P: keys count once all three are in
        }
        else if ('up' in m) releaseAll(g.slot);
        else if ('need' in m) { log('host resend screen'); hangUp(g.calls); sendScreen(g); }  // guest got no picture: call again
        else onPingMsg(c, m);
      });
      const gone = () => {
        if (!guests.includes(g)) return;
        log('host conn closed');
        releaseAll();
        hangUp(g.calls);
        guests.splice(guests.indexOf(g), 1);
        if (g.ok) onLeave(g);
      };
      c.on('close', gone);
      c.on('error', gone);
      // a connection whose WebRTC never opens (NAT failure, guest gave up) emits no close: free its slot,
      // or the room stays at 2/3 and turns every newcomer away as full
      setTimeout(() => { if (!g.ok && guests.includes(g)) { log('host conn never opened: slot ' + g.slot + ' freed'); gone(); try { c.close(); } catch (e) {} } }, OPEN_MS);
    });
  }

  // ---- guest -------------------------------------------------------------------------------------------------

  const down = new Set();
  let video = null, sound = null, vsOn = false;
  const GUEST_MSG = () => mode3
    ? '연결됐어요! 3인 대전 방이에요. 내가 ' + mySlot + 'P(' + CURSOR[mySlot - 1] + ' 커서)예요(WASD 이동, J K L U I O 기술). 키를 누르면 위 ‘● 입력’이 깜박여요.'
    : vsOn
    ? '연결됐어요! 둘 다 캐릭터 선택 화면이에요. 내 키보드가 2P예요(WASD 이동, J K L U I O 기술). 키를 누르면 위 ‘● 입력’이 깜박여요.'
    : '연결됐어요! 내 키보드가 2P예요. 방장 게임이 캐릭터 선택 화면으로 넘어가는 중이에요.';
  function send(m) { if (conn && conn.open) conn.send(m); }
  function key(e, isDown) {
    if (box.dataset.state !== 'guest-live') return;  // (the code box is hidden while live, so typing there is not an issue)
    const k = GUEST[e.code];
    if (!k) return;
    // 3P wait phase: keys go nowhere (the host ignores them); releases still go out
    if (isDown && mode3 && !(s3 && s3.phase === 'play')) return;
    e.preventDefault();
    if (e.repeat || (isDown ? down.has(k) : !down.has(k))) return;
    isDown ? down.add(k) : down.delete(k);
    send({k, d: isDown ? 1 : 0});
    blink();
  }
  addEventListener('keydown', e => key(e, true), true);
  addEventListener('keyup', e => key(e, false), true);
  addEventListener('blur', () => { if (down.size) { down.clear(); send({up: 1}); } });

  function showVideo(stream) {
    BVN.dropPlayer();  // from now on the guest only watches the host's game
    if (!video) {
      video = document.createElement('video');
      video.className = 'rp-video';
      video.playsInline = video.autoplay = video.muted = true;  // picture only; the sound has its own element
      BVN.stage.appendChild(video);
    }
    video.srcObject = stream;
    video.play().catch(() => {});
  }
  function playSound(stream) {
    if (!sound) sound = new Audio();
    sound.srcObject = stream;
    sound.play().catch(err => {  // autoplay with sound refused: start it on the next click
      if (err.name !== 'NotAllowedError') return;
      say('소리가 막혀 있어요. 화면을 한 번 클릭하면 켜져요.');
      BVN.stage.addEventListener('pointerdown', () => sound.play().catch(() => {}), {once: true});
    });
  }
  function dropMedia() {
    if (video) { video.remove(); video = null; }
    if (sound) { sound.pause(); sound.srcObject = null; sound = null; }
  }
  function tuneReceiver(pc) {
    for (const r of pc.getReceivers()) {
      if ('playoutDelayHint' in r) r.playoutDelayHint = 0;  // Chrome: render as soon as decoded
      if ('jitterBufferTarget' in r) r.jitterBufferTarget = 0;
    }
  }

  function join(raw) {
    const code = String(raw || '').trim().toUpperCase();
    if (!CODE_RE.test(code)) { say('방 코드는 영문·숫자 6자예요.', true); ui.input.focus(); return; }
    reset();
    role = 'guest';
    vsOn = false;
    state('joining');
    ui.code.textContent = code;
    say('방에 연결하는 중…');
    if (!BVN.player()) cover(code, '방에 연결하는 중…');
    peer = new Peer(OPTS);
    peer.on('open', () => {
      const c = peer.connect(PREFIX + code, {reliable: true});
      conn = c;
      setTimeout(() => {  // never opened (the host drops it at the same time): say so instead of waiting forever
        if (conn !== c || c.open) return;
        log('guest conn never opened');
        reset();
        state('idle');
        const why = '방장과 연결하지 못했어요(네트워크 문제일 수 있어요). ‘참가’를 다시 눌러 주세요.';
        say(why, true);
        if (!BVN.player()) cover(code, why);
      }, OPEN_MS);
      c.on('open', () => {
        log('guest conn open');
        seen(c);
        say('방장 화면을 받는 중…');
        startPing();
        let tries = 0;
        const wait = setInterval(() => {  // no picture yet: ask the host to call again, then explain
          if (conn !== c || video) return clearInterval(wait);
          if (++tries >= 2 && tries <= 4) c.send({need: 1});  // first wait 16 s: a slow ICE check is not a lost call
          const why = '방장 화면이 아직 안 와요. 방장이 게임 탭을 앞에 띄워 두었는지, 같은 PC의 다른 탭이 아닌지 확인해 주세요. 계속 안 되면 나가기 후 새 방으로 다시 시도하세요.';
          say(why, true);
          if (!BVN.player()) cover(code, why);
        }, 8000);
      });
      c.on('data', m => {
        seen(c);
        if (!m || typeof m !== 'object') return;
        if (m.fail) {
          const why = '방장과 화면 연결에 실패했어요(네트워크 문제). 다른 네트워크(예: 휴대폰 핫스팟)로 다시 시도해 보세요.';
          say(why, true);
          if (!BVN.player()) cover(code, why);
          return;
        }
        if ('room' in m) {  // 3P room: which P I am
          mode3 = m.room === 3;
          mySlot = m.slot || 2;
          updateTrio();
          if (box.dataset.state === 'guest-live') { hint3(); say(GUEST_MSG()); }
          return;
        }
        if ('s3' in m) { s3 = m.s3; updateTrio(); return; }
        if (m.vs) {
          vsOn = true;
          if (box.dataset.state === 'guest-live') say(GUEST_MSG());
          return;
        }
        if ('hidden' in m) {
          say(m.hidden ? '방장 창이 가려져 있어서 화면이 멈춰요. 방장이 게임 탭을 앞으로 가져오면 다시 나와요.' : GUEST_MSG(), !!m.hidden);
          return;
        }
        if (m.full) {
          reset();
          state('idle');
          const why = m.full === 3 ? '이미 세 명이 들어와 있는 방이에요.' : '이미 두 명이 대전 중인 방이에요.';
          say(why, true);
          if (!BVN.player()) cover(code, why);
          return;
        }
        onPingMsg(c, m);
      });
      c.on('close', () => {
        if (conn !== c) return;
        log('guest conn closed');
        state('idle');
        reset();
        dropMedia();
        say('방장과의 연결이 끊겼어요. 코드를 다시 넣으면 재참가, 새로고침하면 혼자 하기예요.', true);
        cover('연결 끊김', '코드를 다시 넣으면 재참가, 새로고침하면 혼자 하기예요.');
      });
    });
    peer.on('call', mc => {
      calls.push(mc);
      mc.answer();  // receive only
      const kind = mc.metadata && mc.metadata.kind;
      mc.on('stream', s => {  // PeerJS fires this once per track with the same stream
        tuneReceiver(mc.peerConnection);
        if (kind === 'audio') { if (!sound || sound.srcObject !== s) playSound(s); return; }
        if (video && video.srcObject === s) return;
        log('guest stream v' + s.getVideoTracks().length + ' a' + s.getAudioTracks().length);
        window.__rp.pc = mc.peerConnection;
        cover(null);
        showVideo(s);
        state('guest-live');
        hint3();
        say(GUEST_MSG());
      });
    });
    peer.on('error', e => {
      log('guest error ' + e.type);
      state('idle');
      reset();
      dropMedia();
      say(errText(e), true);
      if (!BVN.player()) cover(code, errText(e));
    });
  }

  // ---- wiring ------------------------------------------------------------------------------------------------

  ui.host.addEventListener('click', () => host(2));
  ui.host3.addEventListener('click', () => host(3));
  ui.form.addEventListener('submit', e => { e.preventDefault(); join(ui.input.value); });
  ui.input.addEventListener('input', () => { ui.input.value = ui.input.value.toUpperCase().replace(/[^A-Z0-9]/g, ''); });
  ui.copy.addEventListener('click', () => {
    const link = linkFor(ui.code.textContent);
    const done = () => { ui.copy.textContent = '복사됨'; setTimeout(() => { ui.copy.textContent = '링크 복사'; }, 1500); };
    if (navigator.clipboard) navigator.clipboard.writeText(link).then(done, () => prompt('이 링크를 보내 주세요', link));
    else prompt('이 링크를 보내 주세요', link);
  });
  ui.leave.addEventListener('click', () => {
    const guest = box.dataset.state === 'joining' || box.dataset.state === 'guest-live';
    releaseAll();
    reset();
    if (guest) { location.href = location.href.split('#')[0]; return; }  // reload the page with its own game
    state('idle');
    say('');
  });
  document.addEventListener('visibilitychange', () => {  // a hidden host tab stops drawing, so the guest's picture freezes
    if (box.dataset.state === 'host-live') for (const g of live()) if (g.c.open) g.c.send({hidden: document.hidden ? 1 : 0});
    if (document.hidden && box.dataset.state === 'host-live') log('host tab hidden');
  });
  addEventListener('pagehide', reset);

  updateTrio();
  if (typeof Peer !== 'function') { ui.host.disabled = ui.host3.disabled = true; say('연결 모듈을 불러오지 못했어요.', true); return; }
  const m = location.hash.match(/join=([A-Za-z0-9]{6})/);
  if (m) {  // opened from a shared link: index.html did not start the game; wait for a click (autoplay needs it)
    ui.input.value = m[1].toUpperCase();
    state('idle');
    say('방 코드가 입력돼 있어요. ‘참가’를 누르세요.');
    cover(ui.input.value, '원격 대전 초대예요. ‘참가’를 누르면 방장 화면이 여기 나와요.');
    ui.input.focus();
  }
  window.__rp.pcs = () => [...calls, ...guests.flatMap(g => g.calls)].map(c => c.peerConnection);  // test hook
})();
