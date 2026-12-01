"""Marco (마르코): MUGEN sprites (Team One Piece OS) on Rock Lee's moves (game/fighter/lee.swf, form 518).
Sprites: tools/mugen_fighter.py build marco (work/marco/map.json); UI: tools/mugen_ui.py marco."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mugen_fighter import build_swf, make_spec  # noqa: E402

SPEC = make_spec('marco', 'lee.swf', 518, faces=[('小李1', '马尔科1'), ('小李2', '马尔科2')])


def build(out_swf, tmp):
    return build_swf(SPEC, out_swf, tmp)


if __name__ == '__main__':
    print(build(sys.argv[1], os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work/build')))
