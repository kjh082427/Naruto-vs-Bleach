"""Kizaru (키자루): MUGEN sprites (Team One Piece OS) on Ishida's moves (game/fighter/yulong.swf, form 345).
Sprites: tools/mugen_fighter.py build kizaru (work/kizaru/map.json); UI: tools/mugen_ui.py kizaru."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mugen_fighter import build_swf, make_spec  # noqa: E402

SPEC = make_spec('kizaru', 'yulong.swf', 345, faces=[('石田1', '黄猿1'), ('石田2', '黄猿2'), ('石田3', '黄猿3')],
                 # Ishida tints his (recoloured, now gold) aura bursts and pillar cyan: neutral keeps them gold
                 tints={((0, 256, 256), (-255, 30, 255)): ((256, 256, 256), (0, 0, 0)),     # 必杀 / 超必杀 bursts
                        ((256, 256, 256), (86, 255, 255)): ((256, 256, 256), (40, 20, 0))},  # 超必杀 pillar
                 shape_recolor={269: (b'\x69\xf0\xfa', b'\xff\xd8\x40')})  # the only cyan vector shape -> gold


def build(out_swf, tmp):
    return build_swf(SPEC, out_swf, tmp)


if __name__ == '__main__':
    print(build(sys.argv[1], os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work/build')))
