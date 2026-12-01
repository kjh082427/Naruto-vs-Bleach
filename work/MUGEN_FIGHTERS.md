# MUGEN-sprite fighters (아카이누, 아오키지, 키자루, 마르코, 검은 수염)

Hand-pixelled sprites of the MUGEN game "One Piece Fighting Adventure" (Team One Piece OS, open source, credit in
README) drawn over the moves of a BVN base fighter. The base keeps its timing, hit boxes and effects; every body bitmap
of its animation sprite becomes a MUGEN frame (feet on feet), effect bitmaps are recoloured. Akainu is the reference.

| name | id | base swf (form) | face labels to remap | theme |
|---|---|---|---|---|
| akainu | 赤犬 | chad.swf (607) | 茶渡 → 赤犬1 | magma (done) |
| aokiji | 青雉 | rifagu.swf (638; Bankai form 951 also has bitmaps + showFace) | 日番谷1/2/3 → 青雉1/2/3 | ice |
| kizaru | 黄猿 | yulong.swf (345) | 石田1/2/3 → 黄猿1/2/3 | light (yellow) |
| marco | 马尔科 | lee.swf (518, scaled 0.884 in the fighter) | 小李1/2 → 马尔科1/2 | blue phoenix flames |
| kurohige | 黑胡子 | pain.swf (573) | 佩恩1/2 → 黑胡子1/2 | darkness (black/purple) |

MUGEN sources (extracted from the downloaded game, outside the repo):
`/tmp/claude-1000/-home-kjh-wsl-home-work-Rea-project/6b300e79-9c72-43df-b628-a0cd0f5409f0/scratchpad/opfa/One Piece Fighting Adventure/chars/<Akainu|Aokiji|Kizaru|Marco|Kurohige>/`
(.sff sprites, .air actions, movelist.dat move names, *_Specials.cns / *_Supers.cns which anim each move uses).

## Steps (python3 = system python, it has Pillow/numpy; tools/venv is broken on this machine)

1. `python3 tools/mugen_fighter.py prep <name> game/fighter/<base>.swf <form>` → work/<name>/{label_map.json,
   shape_bitmaps.json, base/, anchors.json} (already done for all five).
2. `python3 tools/mugen_fighter.py extract <name> "<MUGEN char dir>"` → work/<name>/mugen_png (git-ignored) +
   mugen_air.json (already done in the main checkout; in a fresh worktree run it again).
3. `python3 tools/mugen_fighter.py sheets <name>` → work/<name>/sheets/: base_*.png (base bitmaps by label),
   mugen_*.png (all MUGEN frames), actions_*.png (one strip per MUGEN action). Look at them to choose the mapping.
4. work/<name>/map.json (see work/akainu/map.json): "src" base swf, "actions" {base label: MUGEN action | [actions] |
   {"action": a, "from": i, "to": j}} for the attack labels (stand / walk / jump / guard / hit / down / win use
   DEFAULT_ACTIONS in tools/mugen_fighter.py; override when a character lacks one), "bitmaps" {bid: ["g_i", ...]} for
   single frames that look wrong, "blank" [bids] for base pieces to hide, "recolor" [{"ids": "effects", "ramp": [...]}]
   (luminance ramp dark → light in the character's theme). "size" stays 1.0 (same pixel scale as Shanks).
   Body bitmaps = bitmaps at the body depth (depth of the stand bitmap in frame 1); a base whose body sits on other
   depths too (afterimages, a second form) needs those mapped through "bitmaps" or blanked.
5. `python3 tools/mugen_fighter.py build <name> --board /tmp/.../board.png` → work/<name>/sprites + sprites_pad.json;
   review the board (base | new, per bitmap).
6. tools/<name>.py (copy tools/akainu.py: make_spec(name, base swf, form, faces=[(old label, new label), ...])),
   work/<name>/fighter.json (copy work/akainu/fighter.json: id, swf "<name>.swf", Korean name, vs, music, faces
   {new label: "face1" | "face2"}, four Korean win quotes). UI: `python3 tools/mugen_ui.py <name> --portrait 9000_3
   --face-box ...` (already generated; keep unless broken).
7. `python3 tools/build.py` (≈40 s; builds dist/ with every fighter; tools/build.py already lists all five in
   CUSTOM_FIGHTERS, each joins once tools/<name>.py + work/<name>/fighter.json exist).
8. In-game check: dist served on a free port (`python3 -m http.server <port> --directory dist`), `cp
   tools/test/three_p.html dist/`, then
   `PW_MOD=$HOME/tools/pw/node_modules/playwright PLAYWRIGHT_BROWSERS_PATH=$HOME/tools/pw/browsers
   LD_LIBRARY_PATH=$HOME/tools/pw/libs/usr/lib/x86_64-linux-gnu node tools/test/shanks_moves.js
   http://127.0.0.1:<port>/three_p.html <outdir> <id>` (screenshots of stand, walk, J J J, S+J, W+J, U, S+U, W+U, I).
   Remove dist/three_p.html afterwards.

Known caveats: the base character's voice clips still play (silencing needs voices.json, like Shanks); hurt boxes and
reach are the base's.
