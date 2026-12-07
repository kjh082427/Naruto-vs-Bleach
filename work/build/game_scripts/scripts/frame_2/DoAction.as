function menu_menu(obj, item)
{
   if(isload)
   {
      _root.gotoAndStop("MENU");
   }
}
function menu_reset(obj, item)
{
   _root.gotoAndPlay(55);
}
function menu_more(obj, item)
{
   _root.goLink();
}
function menu_website(obj, item)
{
   _root.goLink();
}
function menu_down(obj, item)
{
   _root.goLink("downbvn.html");
}
function menu_full(obj, item)
{
   if(Stage.displayState == "fullScreen")
   {
      Stage.displayState = "normal";
      Stage.scaleMode = "showAll";
   }
   else
   {
      Stage.displayState = "fullScreen";
   }
}
stop();
System.useCodepage = false;
Stage.displayState = "fullScreen";
// _root.cacheAsBitmap disabled (perf)
var isload = false;
var showNews = true;
myMenu = new ContextMenu();
myMenu.hideBuiltInItems();
myMenu.customItems.push(new ContextMenuItem("Menu - 타이틀 화면",menu_menu));
if(debuging)
{
   myMenu.customItems.push(new ContextMenuItem("Reset",menu_reset));
}
myMenu.customItems.push(new ContextMenuItem("MoreGames - 더 많은 게임",menu_more));
myMenu.customItems.push(new ContextMenuItem("5dplay.net - 제작사 사이트",menu_website));
myMenu.customItems.push(new ContextMenuItem("FullScreen - 전체 화면",menu_full));
if(adType == TYPE_4399)
{
   Stage.showMenu = false;
}
else
{
   _root.menu = myMenu;
}
_root.scrollRect = new flash.geom.Rectangle(0,0,600,400);

flash.external.ExternalInterface.addCallback("bvnVsHuman",null,function()
{
   if(!_root.isload)
   {
      return false;
   }
   _root.clearint();
   _root.p1cpu = false;
   _root.p2cpu = false;
   _root.modo = 3;
   _root.mp3sel = false;
   _root.gotoAndStop("选人画面");
   return true;
});

// ---- 3인 대전 (1 vs 1 vs 1) prototype: tools/three_player.as, appended to frame_2 by tools/build.py ----
// Every fighter SWF assumes one opponent: its mc.pn is "the other player's number" and everything (hit checks,
// facing, grabs, qi, KO) goes through _root.game["p" + pn]. Instead of patching each fighter, 3P mode
// (_root.mp3on) keeps p3 in a third slot and, every frame:
//   - replaces each fighter's hurtbox checkHit (template sprite "bdmn") with mp3CheckHit, which tests the attacks
//     of both other players (and their assists / stage hits) and points pn at whoever hit;
//   - points pn of idle fighters at the nearest living opponent (facing, approach, grabs);
// and swaps the engine functions that derive "self" from pn (bsd, bsw, cbsd, cbsw, addStgHit, KOplay, pause)
// for 3-player versions. The loader loads p3 (sprite 1900 step), the camera frames all living fighters (sprite
// 1991), the round timer is counted here (mp3Tick), and the last one standing (or the most hp at time up) wins. P3 has no assist. Entry: player.bvn3P(c1, c2, c3)
// from the page (web/netplay.js); the end calls window.bvn3PEnd(winner) and returns to the menu.
_root.mp3on = false;
_root.mp3Keys = {上:84,下:71,左:70,右:72,斩:90,跳:88,冲:67,招:86,必杀:66,换:77};  // T G F H, Z X C V B M
_root.mp3Orig = {};
_root.mp3Fns = ["bsd","bsw","cbsd","cbsw","addStgHit","KOplay","pauseGame","resumeGame","chushi","yfgj"];
_root.mp3P = function(i)
{
   return _root.game["p" + i];
};
_root.mp3Alive = function(i)
{
   var p = _root.mp3P(i);
   return p != undefined && p.mc != undefined && p.mc.sw != true && p.mc.hp > 0;
};
_root.mp3AliveList = function()
{
   var a = [];
   for(var i = 1; i <= 3; i++)
   {
      if(_root.mp3Alive(i))
      {
         a.push(i);
      }
   }
   return a;
};
_root.mp3Nearest = function(v)
{
   var me = _root.mp3P(v);
   var best = 0;
   var bd = 1e9;
   for(var i = 1; i <= 3; i++)
   {
      if(i != v && _root.mp3Alive(i))
      {
         var d = Math.abs(_root.mp3P(i)._x - me._x);
         if(d < bd)
         {
            bd = d;
            best = i;
         }
      }
   }
   return best;
};
// pn of each living fighter: kept while it is busy (attacking, hit), else the nearest living opponent
_root.mp3Retarget = function(force)
{
   for(var v = 1; v <= 3; v++)
   {
      if(!_root.mp3Alive(v))
      {
         continue;
      }
      var m = _root.mp3P(v).mc;
      var cur = m.pn;
      var bad = cur == v || !_root.mp3Alive(cur);
      if(bad || force || (m["动作"] == 0 && m.hited == 0))
      {
         var n = _root.mp3Nearest(v);
         if(n > 0)
         {
            m.pn = n;
         }
      }
   }
};
// who called an engine function with pn (= the caller's opponent): the fighter whose pn it is
_root.mp3Caller = function(pn)
{
   var c = [];
   for(var i = 1; i <= 3; i++)
   {
      var p = _root.mp3P(i);
      if(i != pn && p.mc != undefined && p.mc.pn == pn)
      {
         c.push(i);
      }
   }
   if(c.length > 1)
   {
      for(var k = 0; k < c.length; k++)
      {
         var m = _root.mp3P(c[k]).mc;
         if(m["动作"] > 0 && m.hited == 0)
         {
            return c[k];
         }
      }
   }
   if(c.length > 0)
   {
      return c[0];
   }
   return pn != 1 ? 1 : 2;
};
_root.mp3CheckHit = function(v)
{
   if(_root.zhanting != false)
   {
      return null;
   }
   var V = _root.mp3P(v);
   var m = V.mc;
   var b = m.bdmn;
   if(!m.canhit || m.sw == true)
   {
      return null;
   }
   var order = [m.pn];
   for(var i = 1; i <= 3; i++)
   {
      if(i != m.pn)
      {
         order.push(i);
      }
   }
   for(var k = 0; k < order.length; k++)
   {
      var o = order[k];
      var O = _root.mp3P(o);
      if(o == v || O.mc == undefined || O.mc.sw == true)
      {
         continue;
      }
      var r = b.getHitObj(b._fsArray,O.mc,"atm",O["gjl" + O._currentframe]);
      var fz = _root.game["p" + o + "fz"];
      if(!r && fz != undefined)
      {
         r = b.getHitObj(b._fzfsArray,fz,"",fz.gjl);
      }
      if(!r)
      {
         for(var s in b.stgks)
         {
            var e = _root.game.layer_effect[b.stgks[s] + "_P" + o];
            if(e && b.hitTest(e.mian))
            {
               r = e.hitObj;
               break;
            }
         }
      }
      if(r)
      {
         m.pn = o;
         return r;
      }
   }
   return null;
};
_root.mp3MakeCheck = function(v)
{
   return function()
   {
      return _root.mp3CheckHit(v);
   };
};
_root.mp3InstallChecks = function()
{
   for(var v = 1; v <= 3; v++)
   {
      var b = _root.mp3P(v).mc.bdmn;
      if(b != undefined && typeof b.getHitObj == "function" && b.checkHit != _root.mp3Chk[v])
      {
         b.checkHit = _root.mp3Chk[v];
      }
   }
};
// ---- engine functions, 3-player versions ----
_root.mp3Engine = {};
_root.mp3Engine.bsd = function(pn, xg, fz)
{
   _root.zhanting = true;
   _root.shine();
   _root.blackStg();
   var c = _root.mp3Caller(pn);
   _root.mp3BsCaller = c;
   var self = _root.mp3P(c);
   var sfz = _root.game["p" + c + "fz"];
   if(xg == undefined)
   {
      xg = "XG_bs";
   }
   if(fz)
   {
      sfz.bs = 1;
      _root.stopMc(self.mc);
      _root.addChildXG(sfz,xg);
   }
   else
   {
      self.mc.bs = 1;
      _root.stopMc(sfz);
      _root.addChildXG(self,xg);
   }
   for(var i = 1; i <= 3; i++)
   {
      if(i != c)
      {
         _root.stopMc(_root.mp3P(i).mc);
         _root.stopMc(_root.game["p" + i + "fz"]);
      }
   }
};
_root.mp3Engine.bsw = function(pn, fz)
{
   var c = _root.mp3BsCaller;
   if(c == undefined || _root.mp3P(c).mc.pn != pn)
   {
      c = _root.mp3Caller(pn);
   }
   var self = _root.mp3P(c);
   var sfz = _root.game["p" + c + "fz"];
   var i;
   if(fz)
   {
      sfz.bs = 0;
      _root.playMc(self.mc);
   }
   else
   {
      self.mc.bs = 0;
      var busy = _root.gamePaused;
      for(i = 1; i <= 3; i++)
      {
         if(i != c && _root.mp3P(i).mc.bs == 1)
         {
            busy = true;
         }
      }
      if(busy)
      {
         _root.stopMc(self.mc);
         return undefined;
      }
      _root.playMc(sfz);
   }
   for(i = 1; i <= 3; i++)
   {
      if(i != c)
      {
         _root.playMc(_root.mp3P(i).mc);
         _root.playMc(_root.game["p" + i + "fz"]);
      }
   }
   _root.hideFace(pn);
   _root.resumeBlackStg();
   _root.zhanting = false;
};
_root.mp3Engine.cbsd = function(pn)
{
   _root.bsd(pn,"XG_cbs");
   _root.焦点 = "p" + _root.mp3BsCaller;
};
_root.mp3Engine.cbsw = function(pn)
{
   _root.焦点 = "all";
   _root.bsw(pn);
};
_root.mp3Engine.addStgHit = function(pn, xgmc, hitObj)
{
   _root.stgi++;
   var c = _root.mp3Caller(pn);
   var d = _root.game.layer_effect.getNextHighestDepth();
   var self = _root.mp3P(c);
   var e = _root.game.layer_effect.attachMovie(xgmc,"stgk" + _root.stgi + "_P" + c,d);
   e.hitObj = hitObj;
   e._x = self._x;
   e._y = self._y;
   e._xscale = self._xscale;
   if(_root.stgi > 10)
   {
      _root.stgi = 1;
   }
};
_root.mp3Engine.KOplay = function(pn)
{
   _root.shine();
   _root.shake(8,6);
   _root.mp3Retarget(true);
   var a = _root.mp3AliveList();
   if(a.length <= 1)
   {
      _root.mp3Finish(a.length == 1 ? a[0] : 0);
   }
};
_root.mp3Engine.pauseGame = function()
{
   var paused = _root.gamePaused;
   _root.mp3Orig.pauseGame();
   if(!paused)
   {
      _root.stopMc(_root.game.p3.mc);
      _root.stopMc(_root.game.p3fz);
   }
};
_root.mp3Engine.resumeGame = function()
{
   _root.mp3Orig.resumeGame();
   if(_root.zhanting == false)
   {
      _root.playMc(_root.game.p3.mc);
      _root.playMc(_root.game.p3fz);
   }
};
// assist call: place the assist beside its caller, facing the caller's current opponent (pn) instead of "the
// other of p1 / p2"
_root.mp3Engine.yfgj = function(nam)
{
   var fz = _root.game[nam + "fz"];
   var me = _root.game[nam];
   var foe = _root.game["p" + me.mc.pn];
   if(foe == undefined || foe == me)
   {
      foe = nam != "p1" ? _root.game.p1 : _root.game.p2;
   }
   fz.attacking = true;
   fz._x = me._x - 20 * (me._xscale <= 0 ? -1 : 1);
   fz._y = me._y;
   fz._xscale = (me._x >= foe._x ? -1 : 1) * 100;
   fz.gotoAndPlay(2);
};
_root.mp3Engine.chushi = function()
{
   _root.mp3Orig.chushi();
   var p3 = _root.game.p3;
   var m = p3.mc;
   for(var k in _root.mp3Keys)
   {
      m[k] = _root.mp3Keys[k];
   }
   _root.game.p1._x = 300;
   _root.game.p2._x = 700;
   p3._x = 500;
   p3._y = _root.p1oy;
   p3._xscale = 100;
   m.hp = _root.maxhp;
   p3.isNaruto = _root.getFighterData(_root.p3selt).isNaruto;
   _root.mp3Retarget(true);
};
// ---- flow ----
_root.mp3Swap = function(on)
{
   for(var k = 0; k < _root.mp3Fns.length; k++)
   {
      var f = _root.mp3Fns[k];
      if(on)
      {
         if(_root.mp3Orig[f] == undefined)
         {
            _root.mp3Orig[f] = _root[f];
         }
         _root[f] = _root.mp3Engine[f];
      }
      else if(_root.mp3Orig[f] != undefined)
      {
         _root[f] = _root.mp3Orig[f];
         delete _root.mp3Orig[f];
      }
   }
};
// loader step (sprite 1900), before loading p3: an empty slot between the fighters and the effect layer
_root.mp3Prep = function()
{
   var g = _root.game;
   if(g.p3 != undefined)
   {
      g.p3.removeMovieClip();
   }
   var d = g.layer_effect.getDepth() - 1;
   while(d > g.p1.getDepth() && g.getInstanceAtDepth(d) != undefined)
   {
      d--;
   }
   if(g.getInstanceAtDepth(d) != undefined)
   {
      d = g.getNextHighestDepth();
   }
   g.createEmptyMovieClip("p3",d);
   g.p3._x = 500;
   g.p3._y = g.p1._y;
   if(g.p3fz != undefined)
   {
      g.p3fz.removeMovieClip();
   }
   var d2 = d - 1;
   while(d2 > 0 && g.getInstanceAtDepth(d2) != undefined)
   {
      d2--;
   }
   g.createEmptyMovieClip("p3fz",d2 > 0 ? d2 : g.getNextHighestDepth());
   g.p3fz._x = g.p1fz._x;
   g.p3fz._y = g.p1fz._y;
   if(_root.getFighterData(_root.p3sf).fzurl == undefined)
   {
      _root.p3sf = _root.randomAssist();
   }
   _root.mp3Swap(true);
};
// loader frame 5 (after p1 / p2 got their forms and controllers)
_root.mp3Init = function()
{
   var p3 = _root.game.p3;
   var wk = _root.getFighterData(_root.p3selt).WKframe;
   if(!isNaN(wk) && wk > 1)
   {
      p3.gotoAndStop(wk);
   }
   p3.initCtrl(false);
   _root.mp3Chk = [null,_root.mp3MakeCheck(1),_root.mp3MakeCheck(2),_root.mp3MakeCheck(3)];
   _root.gamePlayers.push(p3);
   _root.gamePlayers.push(_root.game.p3fz);
   _root.mp3Hud();
   var drv = _root.createEmptyMovieClip("mp3Drv",99971);
   drv.onEnterFrame = function()
   {
      if(!_root.mp3on || _root.game.p3 == undefined)
      {
         return undefined;
      }
      _root.mp3InstallChecks();
      _root.mp3HpGuard();
      if(!_root.mp3Done)
      {
         _root.mp3Retarget(false);
      }
      _root.mp3HudUpdate();
      _root.mp3Tick();
      if(_root.mp3Done && getTimer() > _root.mp3EndAt)
      {
         _root.mp3Leave();
      }
   };
};
// hp can turn NaN (a hit whose power is undefined: hp -= undefined), and a NaN hp never reaches <= 0, so that
// fighter could not die and its bar showed nonsense (2026-12-05 report). Put back the last valid hp and remember
// the first case for the test hook (bvn3PState "nan:").
_root.mp3HpOk = [];
_root.mp3HpGuard = function()
{
   for(var i = 1; i <= 3; i++)
   {
      var m = _root.game["p" + i].mc;
      if(m == undefined)
      {
         continue;
      }
      if(m.mp3w != m)  // catch the write itself: refuse a NaN and note who was doing what
      {
         m.mp3w = m;
         m.watch("hp",function(k, ov, nv)
         {
            if(typeof nv == "number" && isNaN(nv))
            {
               if(_root.mp3NaN == undefined)
               {
                  var w = [];
                  for(var j = 1; j <= 3; j++)
                  {
                     var q = _root.game["p" + j];
                     w.push("p" + j + ":" + q.mc._currentframe + "/" + q._currentframe + "/pn" + q.mc.pn + "/hp" + Math.round(q.mc.hp));
                  }
                  _root.mp3NaN = "write " + this._parent._name + " old " + ov + " new " + nv + " | " + w.join(" ");
               }
               return isNaN(ov) ? 0 : ov;
            }
            return nv;
         });
      }
      if(typeof m.hp != "number")  // not set yet (intro): leave it alone
      {
         continue;
      }
      if(isNaN(m.hp))
      {
         if(_root.mp3NaN == undefined)
         {
            var a = _root.game["p" + m.pn];
            _root.mp3NaN = ["p" + i,"f" + m._currentframe,"jhp" + m.jhp,"by p" + m.pn,a == undefined ? "-" : "f" + a.mc._currentframe,
               "form" + a._currentframe].join(" ");
         }
         m.hp = _root.mp3HpOk[i] != undefined ? _root.mp3HpOk[i] : 0;
      }
      else
      {
         _root.mp3HpOk[i] = m.hp;
      }
   }
};
// child of clip c that has property k (the HUD clips we need are unnamed instances)
_root.mp3Child = function(c, k)
{
   for(var n in c)
   {
      if(typeof c[n] == "movieclip" && c[n][k] != undefined && c[n]._parent == c)
      {
         return c[n];
      }
   }
   return undefined;
};
// 3P HUD from the game's own parts (xuetiao = sprite 1815): the top group (1814) gets the 1P / 2P health bars
// shortened toward their faces and, in the middle where the (unused) timer was, a copy of the 1P face + bar for
// 3P; the bottom row gets a copy of the 1P qi bar (sprite 1782, reads _root.game["p" + nn]) with nn = 3, centred.
_root.mp3ScaleX = function(c, a)
{
   var m = c.transform.matrix;
   m.a = a;
   c.transform.matrix = m;
};
_root.mp3Hud = function()
{
   var xt = _root.xuetiao;
   var top = _root.mp3Child(xt,"p1xt");
   if(top == undefined)
   {
      return undefined;
   }
   // three equal units [face][bar] across the original span (1P face left edge .. 2P bar right end = p2xt origin),
   // the same gap between units; faces at full size, each glued to its bar as in the 1P / 2P originals
   var full = top.p1xt._width;
   var lead = top.p1xt._x - top.p1head._x;  // face origin -> bar origin (the face overlaps the bar's start)
   var gap = 6;
   var w = (top.p2xt._x - top.p1xt._x - lead - 2 * gap) / 3;
   var k = w / full;
   _root.mp3ScaleX(top.p1xt,k);
   _root.mp3ScaleX(top.p2xt,- k);  // mirrored: _xscale on a flipped clip loses the flip in Ruffle, set the matrix
   var step = lead + w + gap;
   var h = top.p1head.duplicateMovieClip("p3head",top.getNextHighestDepth());
   h.namemc.gotoAndStop(_root.p3selt);
   h._x = top.p1head._x + step;
   var bar = top.p1xt.duplicateMovieClip("p3xt",top.getNextHighestDepth());
   _root.mp3ScaleX(bar,k);
   bar._x = top.p1xt._x + step;
   bar.bar._xscale = bar.bar2._xscale = 100;
   bar.kk.gotoAndStop(1);
   h.swapDepths(top.getNextHighestDepth());  // face over its bar, like p1head over p1xt
   // the group's own bar script (sprite 1814) returns as soon as p1 or p2 is at 0 hp (in 1 vs 1 the round is over
   // then): in 3P the match goes on, so the bars of the others froze (2026-12-05 report). mp3HudUpdate drives all three.
   top.onEnterFrame = undefined;
   // round timer (sprite 1813) small under the middle of the bars; the 3P driver counts it (mp3Tick)
   var timer = _root.mp3Child(top,"time");
   if(timer != undefined)
   {
      clearInterval(_root.timeset);
      timer._xscale = timer._yscale = 55;
      var tb = timer.getBounds(top);
      var bb = top.p1xt.getBounds(top);
      timer._x += (top.p1head._x + top.p2xt._x + lead) / 2 - (tb.xMin + tb.xMax) / 2;
      timer._y += bb.yMax + 2 - tb.yMin;
      _root.mp3Timer = timer;
      _root.mp3TimeAt = 0;
      _root.mp3ShowTime();
   }
   var q1 = _root.mp3Child(xt,"qitiao");
   if(q1.nn != 1)
   {
      q1 = undefined;
      for(var n in xt)
      {
         if(xt[n].qitiao != undefined && xt[n].nn == 1)
         {
            q1 = xt[n];
         }
      }
   }
   if(q1 != undefined)
   {
      var q = q1.duplicateMovieClip("p3qi",xt.getNextHighestDepth());
      q.nn = 3;
      q.tx.namemc.gotoAndStop(_root.p3sf);
      _root.mp3Q1 = q1;
   }
};
_root.mp3ShowTime = function()
{
   var t = _root.mp3Timer;
   var tm = Math.max(0,_root.gametime);
   if(t == undefined || _root.maxtime == 100)
   {
      return undefined;
   }
   t["十"].gotoAndStop(Math.floor(tm / 10) + 1);
   t["个"].gotoAndStop(tm % 10 + 1);
};
// one second of round time per second of play (not during intro, super freezes, pause or the end); at 0 the
// living fighter with the most hp wins (equal = draw)
_root.mp3Tick = function()
{
   if(_root.maxtime == 100 || _root.mp3Done || _root.mp3Timer == undefined)
   {
      return undefined;
   }
   var now = getTimer();
   if(_root.zhanting != false || _root.gamePaused)
   {
      _root.mp3TimeAt = now;
      return undefined;
   }
   if(_root.mp3TimeAt == 0)
   {
      _root.mp3TimeAt = now;
   }
   if(now - _root.mp3TimeAt >= 1000)
   {
      _root.mp3TimeAt += 1000;
      _root.gametime -= 1;
      _root.mp3ShowTime();
      if(_root.gametime <= 0)
      {
         var a = _root.mp3AliveList();
         var best = 0;
         var hp = -1;
         var tie = false;
         for(var i = 0; i < a.length; i++)
         {
            var v = _root.mp3P(a[i]).mc.hp;
            if(v > hp)
            {
               hp = v;
               best = a[i];
               tie = false;
            }
            else if(v == hp)
            {
               tie = true;
            }
         }
         _root.zhanting = true;  // time up: everyone stops
         _root.mp3Finish(tie ? 0 : best);
      }
   }
};
_root.mp3HudUpdate = function()
{
   var top = _root.mp3Child(_root.xuetiao,"p3xt");
   var q = _root.xuetiao.p3qi;
   if(q != undefined && _root.mp3Q1 != undefined)
   {
      q.nn = 3;
      q.tx.namemc.gotoAndStop(_root.p3sf);  // the copied bar's own frame script shows p1sf: keep 3P's assist
      q._y = _root.mp3Q1._y;
      var qb = q.getBounds(_root.xuetiao);
      q._x += 300 - (qb.xMin + qb.xMax) / 2;
   }
   if(top == undefined)
   {
      return undefined;
   }
   // every bar from its own fighter (the 1814 group script is off, see mp3Hud): bar = hp, bar2 (the red trail)
   // catches up once that fighter's combo ends, low-hp flash and qi bonus as in the original
   for(var i = 1; i <= 3; i++)
   {
      var m = _root.game["p" + i].mc;
      var bar = top["p" + i + "xt"];
      if(m == undefined || bar == undefined)
      {
         continue;
      }
      var hp = Math.max(0,m.hp / _root.maxhp * 100);
      bar.bar._xscale = hp;
      if(m.hits == 0 || hp <= 0)
      {
         if(bar.bar2._xscale > hp)
         {
            bar.bar2._xscale = Math.max(hp,bar.bar2._xscale - _root.maxhp / 500);
         }
         else
         {
            bar.bar2._xscale = hp;
         }
      }
      if(hp < 20 && hp > 0)
      {
         bar.kk.gotoAndStop(2);
         if(!_root.mp3Done && _root.zhanting == false)
         {
            m.ql += 0.2;
         }
      }
   }
};
// VS loading screen (sprite 1989 frame 11): a third banner (copy of the 1P one) in the band between the 1P and 2P
// banners, scaled to fit, sliding in with the 1P banner
_root.mp3Banner = function(L)
{
   var b = L.p1xg.duplicateMovieClip("p3xg",8);
   var top = L.p1xg.getBounds(L);
   var bot = L.p2xg.getBounds(L);
   var gap = bot.yMin - top.yMax;
   var s = Math.min(1,(gap - 6) / (top.yMax - top.yMin));
   b._xscale = b._yscale = s * 100;
   b._y = L.p1xg._y;
   var bb = b.getBounds(L);
   b._y += (top.yMax + bot.yMin) / 2 - (bb.yMin + bb.yMax) / 2;
   b.dx = (L.p1xg._width - b._width) / 2;
   b.onEnterFrame = function()
   {
      this.dt.gotoAndStop(_root.p3selt);
      this._x = this._parent.p1xg._x + this.dx;
   };
};
_root.mp3Finish = function(w)
{
   if(_root.mp3Done)
   {
      return undefined;
   }
   _root.mp3Done = true;
   _root.mp3Winner = w;
   _root.mp3EndAt = getTimer() + 4500;
   _root.焦点 = w > 0 ? "p" + w : "all";
   _root.setMenuEnable(false);
};
_root.mp3Cleanup = function()
{
   _root.mp3on = false;
   _root.mp3Done = false;
   _root.mp3HpOk = [];
   _root.mp3Swap(false);
   _root.mp3Drv.removeMovieClip();
};
_root.mp3Exit = function(callEnd)
{
   var w = _root.mp3Winner;
   _root.mp3Cleanup();
   _root.clearint();
   _root.stageSound.stop();
   _root.resumeBlackStg();
   _root.gamePaused = false;
   _root.zhanting = false;
   if(callEnd && _root.mp3sel)
   {
      _root.p1cpu = _root.p2cpu = false;
      _root.modo = 3;
      _root.gotoAndStop("选人画面");  // rematch: the three pick again
   }
   else
   {
      _root.mp3sel = false;
      _root.gotoAndStop("MENU");
   }
   if(callEnd)
   {
      flash.external.ExternalInterface.call("bvn3PEnd",w);
   }
};
_root.mp3Leave = function()
{
   _root.mp3Exit(true);
};
// the page ends a 3P match when someone leaves the room: back to the menu, no bvn3PEnd
flash.external.ExternalInterface.addCallback("bvn3PAbort",null,function()
{
   if(_root.mp3on)
   {
      _root.mp3Exit(false);
      return true;
   }
   if(_root.mp3sel)  // still on the select screens
   {
      _root.mp3sel = false;
      _root.mp3SelClear();
      _root.gotoAndStop("MENU");
      return true;
   }
   return false;
});
// ---- 3P select screens (fighter / assist / map; the select script is patched by tools/build.py SELECT_3P_FIXES)
// The page calls player.bvn3PSelect() when the third person joins a 3P room: VS-human select with a third, green
// cursor (keys T G F H + Z). Fighter and assist picks go to p3selt / p3sf; 1P picks the map; then mp3Begin starts
// the 3P match. A finished match comes back here (mp3Exit), an abort goes to the menu.
flash.external.ExternalInterface.addCallback("bvn3PSelect",null,function()
{
   if(!_root.isload)
   {
      return false;
   }
   if(_root.mp3on)
   {
      _root.mp3Cleanup();
   }
   _root.clearint();
   _root.p1cpu = false;
   _root.p2cpu = false;
   _root.modo = 3;
   _root.mp3sel = true;
   _root.gotoAndStop("选人画面");
   return true;
});
// select script init (each of the three screens): the 3P portrait (a copy of the 1P one, small, top centre) and
// the 3P name line (bottom centre); a watcher removes both when the select screens are left
_root.mp3SelSetup = function(sel, isFighter)
{
   if(_root.p3bst == undefined && _root.p1bst != undefined)
   {
      var b = _root.p1bst.duplicateMovieClip("p3bst",99950);
      b._xscale = b._yscale = 55;  // small, top centre (above the grid, between the 1P and 2P portraits)
      b._visible = false;
      b._x = 300 - 0.55 * 75;
      b._y = 2;
   }
   _root.mp3BstOn = isFighter;  // the assist / map screens hide the big portraits
   // 3P name: a third field in the bottom text bar (downtxts, sprite 672: txt left / txt2 right), centred, with
   // txt's own font, size, colour and filters, so it looks like the 1P / 2P names
   var dt = _root.downtxts;
   if(dt != undefined && dt.txt3 == undefined)
   {
      var src = dt.txt;
      dt.createTextField("txt3",dt.getNextHighestDepth(),150,src._y,300,src._height);
      var t3 = dt.txt3;
      t3.embedFonts = src.embedFonts;
      t3.selectable = false;
      var f = src.getTextFormat();
      f.align = "center";
      f.color = src.textColor > 0 ? src.textColor : 16777215;  // an empty field's format has no colour: take txt's
      t3.setNewTextFormat(f);
      t3.filters = src.filters;
   }
   var d = _root.createEmptyMovieClip("mp3SelDrv",99952);
   d.onEnterFrame = function()
   {
      if(_root._currentframe < 46 || _root._currentframe > 55 || !_root.mp3sel)  // root 46-55 = the select screens
      {
         _root.mp3SelClear();
         return undefined;
      }
      _root.p3bst._visible = _root.mp3BstOn;  // the copy's own frame script hides it after creation
   };
};
_root.mp3SelName = function(str)
{
   _root.downtxts.txt3.text = "3P  " + str;
};
_root.mp3SelClear = function()
{
   _root.p3bst.removeMovieClip();
   _root.downtxts.txt3.removeTextField();
   _root.mp3SelDrv.removeMovieClip();
};
// map confirmed in 3P select (startgame): the match uses the three picks
_root.mp3Begin = function()
{
   _root.mp3SelClear();
   _root.gametime = _root.maxtime;
   _root.mp3Done = false;
   _root.mp3HpOk = [];
   _root.mp3on = true;
};
// camera (sprite 1991 onEnterFrame calls this in 3P mode): all living fighters in view, or the focused one
_root.mp3Camera = function(c)
{
   c.renderSkip();
   if(_root.loop > 100)
   {
      _root.loop = 10;
   }
   var lo = 20;
   var hi = _root.mapSizeX - 30;
   var i;
   var p;
   for(i = 0; i < _root.gamePlayers.length; i++)
   {
      p = _root.gamePlayers[i];
      if(p._x < lo)
      {
         p._x = lo;
      }
      if(p._x > hi)
      {
         p._x = hi;
      }
      p.hitWall = !(p._x > lo && p._x < hi);
   }
   var ids = _root.mp3AliveList();
   if(ids.length == 0)
   {
      ids = [1,2,3];
   }
   var f = _root.焦点;
   var cx;
   var cy;
   var s;
   if(f != "all" && _root.game[f] != undefined)
   {
      cx = _root.game[f]._x;
      cy = _root.game[f]._y;
      s = 2;
   }
   else
   {
      var x0 = 1e9;
      var x1 = -1e9;
      var y0 = 1e9;
      var y1 = -1e9;
      for(i = 0; i < ids.length; i++)
      {
         p = _root.mp3P(ids[i]);
         x0 = Math.min(x0,p._x);
         x1 = Math.max(x1,p._x);
         y0 = Math.min(y0,p._y);
         y1 = Math.max(y1,p._y);
      }
      cx = (x0 + x1) / 2;
      cy = (y0 + y1) / 2;
      var spread = Math.max(x1 - x0,y1 - y0);
      s = spread >= 1000 ? 0.5 : 2 * (1000 - spread) / 1000;
   }
   if(s < 0.8)
   {
      s = 0.8;
   }
   var gx = 300 - cx * s;
   var gy = 300 - cy * s;
   var minx = 620 - _root.mapSizeX * s;
   if(gx > 0)
   {
      gx = 0;
   }
   if(gx < minx)
   {
      gx = minx;
   }
   if(gy < 400)
   {
      gy = 400;
   }
   _root.Arw_1P._visible = _root.Arw_2P._visible = false;
   var g = _root.game;
   g._x += (gx - g._x) * 0.5;
   g._y += (gy - g._y) * 0.5;
   g._xscale += (s * 100 - g._xscale) * 0.5;
   g._yscale += (s * 100 - g._yscale) * 0.5;
};
flash.external.ExternalInterface.addCallback("bvn3P",null,function(c1, c2, c3)
{
   if(!_root.isload)
   {
      return false;
   }
   var ids = [c1,c2,c3];
   for(var i = 0; i < 3; i++)
   {
      if(_root.getFighterData(ids[i]).url == undefined)
      {
         return false;
      }
   }
   if(_root.mp3on)
   {
      _root.mp3Cleanup();
   }
   _root.clearint();
   _root.p1cpu = false;
   _root.p2cpu = false;
   _root.modo = 3;
   _root.p1selt = c1;
   _root.p2selt = c2;
   _root.p3selt = c3;
   _root.p1sf = _root.randomAssist();
   _root.p2sf = _root.randomAssist();
   _root.p3sf = _root.randomAssist();
   _root.mp3sel = false;
   var maps = _root.narutoStageMaps.concat(_root.bleachStageMaps);
   _root.curStage = maps[Math.floor(Math.random() * maps.length)];
   _root.gametime = _root.maxtime;
   _root.mp3Done = false;
   _root.mp3HpOk = [];
   _root.mp3on = true;
   _root.gotoAndStop("游戏场景");
   return true;
});
// test hook (tools/test/three_p.js): "on,done,zhanting,rootFrame|hp,sw,pn,x,frame,3P-check-installed|..." for p1..p3
flash.external.ExternalInterface.addCallback("bvn3PState",null,function()
{
   var s = [_root.mp3on,_root.mp3Done,_root.zhanting,_root._currentframe].join(",");
   for(var i = 1; i <= 3; i++)
   {
      var p = _root.game["p" + i];
      s += "|" + (p.mc == undefined ? "-" : [Math.round(p.mc.hp),p.mc.sw,p.mc.pn,Math.round(p._x),p.mc._currentframe,
         p.mc.bdmn.checkHit == _root.mp3Chk[i] ? 1 : 0].join(","));
   }
   var fz = [];
   for(i = 1; i <= 3; i++)
   {
      var f = _root.game["p" + i + "fz"];
      fz.push(f == undefined ? "-" : f._currentframe + (f.attacking ? "a" : ""));
   }
   var top = _root.mp3Child(_root.xuetiao,"p3xt");
   var bars = [];
   for(i = 1; i <= 3; i++)
   {
      var xb = top["p" + i + "xt"];
      bars.push(xb == undefined ? "-" : Math.round(xb.bar._xscale) + "/" + Math.round(xb.bar2._xscale));
   }
   s += "|bars:" + bars.join(",") + "|nan:" + _root.mp3NaN;
   var b = _root.p3bst;
   var b1 = _root.p1bst;
   return s + "|fz:" + fz.join(",") + "|bst:" + (b == undefined ? "-" : [b._visible,Math.round(b._x),Math.round(b._y),b._xscale].join(","))
      + "/p1bst:" + (b1 == undefined ? "-" : [b1._visible,b1.getDepth()].join(",")) + "/sel:" + _root.mp3sel;
});
flash.external.ExternalInterface.addCallback("bvn3PSetQl",null,function(i, ql)
{
   _root.game["p" + i].mc.ql = ql;
   return true;
});
flash.external.ExternalInterface.addCallback("bvn3PSetHp",null,function(i, hp)
{
   _root.game["p" + i].mc.hp = hp;
   return true;
});
// fighters a 3P match can use (the page's pick list): "id\tname" lines, in select-screen order (selectableIds)
flash.external.ExternalInterface.addCallback("bvn3PRoster",null,function()
{
   var out = [];
   for(var i = 0; i < _root.selectableIds.length; i++)
   {
      var id = _root.selectableIds[i];
      out.push(id + "\t" + _root.getFighterData(id).name);
   }
   return out.join("\n");
});
