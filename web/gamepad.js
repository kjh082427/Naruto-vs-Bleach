// 게임패드 → 키보드 (Gamepad API). 첫 번째 패드는 1P 키, 두 번째 패드는 2P 키로 들어간다.
// netplay.js와 같은 방식으로 Ruffle 플레이어에 KeyboardEvent를 보낸다. 플레이어가 없으면(원격 대전 참가자)
// window로 보내서 netplay.js의 키 전송이 그대로 받는다.
(function () {
  'use strict';
  const K = (code, key, keyCode, location = 0) => [code, key, keyCode, location];
  const KEYS = [
    {up: K('KeyW', 'w', 87), down: K('KeyS', 's', 83), left: K('KeyA', 'a', 65), right: K('KeyD', 'd', 68),
     b1: K('KeyJ', 'j', 74), b2: K('KeyK', 'k', 75), b3: K('KeyL', 'l', 76),
     b4: K('KeyU', 'u', 85), b5: K('KeyI', 'i', 73), b6: K('KeyO', 'o', 79)},
    {up: K('ArrowUp', 'ArrowUp', 38), down: K('ArrowDown', 'ArrowDown', 40),
     left: K('ArrowLeft', 'ArrowLeft', 37), right: K('ArrowRight', 'ArrowRight', 39),
     b1: K('Numpad1', '1', 97, 3), b2: K('Numpad2', '2', 98, 3), b3: K('Numpad3', '3', 99, 3),
     b4: K('Numpad4', '4', 100, 3), b5: K('Numpad5', '5', 101, 3), b6: K('Numpad6', '6', 102, 3)},
  ];
  // 버튼 번호 순서대로의 동작: b1 공격, b2 점프, b3 대시, b4 기술, b5 필살, b6 보조 소환
  const STD = ['b1', 'b2', 'b3', 'b4', 'b5', 'b6'];  // Xbox 배열 패드: A B X Y LB RB
  const DIY = ['b5', 'b6', 'b1', 'b2', 'b3', 'b4'];  // ESP32 패드: 스틱 누르기 2개, 노란 버튼 4개
  const DEAD = 0.5;
  const held = new Set();  // 'slot+동작', 예: '0up', '1b1'

  function send(slot, k, down) {
    const id = slot + k;
    if (down === held.has(id)) return;
    down ? held.add(id) : held.delete(id);
    const p = window.BVN && BVN.player();
    // Ruffle은 플레이어에 포커스가 있을 때만 키를 받는다 (netplay.js와 같음).
    if (down && p && document.activeElement !== p) p.focus({preventScroll: true});
    const [code, key, keyCode, location] = KEYS[slot][k];
    (p || window).dispatchEvent(new KeyboardEvent(down ? 'keydown' : 'keyup',
      {code, key, keyCode, which: keyCode, location, bubbles: true, composed: true, cancelable: true}));
  }

  function poll() {
    let slot = 0;
    for (const g of navigator.getGamepads()) {
      if (!g || slot > 1) continue;
      const b = i => !!(g.buttons[i] && g.buttons[i].pressed);
      const x = g.axes[0] || 0, y = g.axes[1] || 0;
      send(slot, 'up', y < -DEAD || b(12));
      send(slot, 'down', y > DEAD || b(13));
      send(slot, 'left', x < -DEAD || b(14));
      send(slot, 'right', x > DEAD || b(15));
      (g.mapping === 'standard' ? STD : DIY).forEach((k, i) => send(slot, k, b(i)));
      slot++;
    }
    requestAnimationFrame(poll);
  }

  addEventListener('gamepadconnected', () => requestAnimationFrame(poll), {once: true});
  addEventListener('gamepaddisconnected', () => { for (const id of [...held]) send(+id[0], id.slice(1), false); });
})();
