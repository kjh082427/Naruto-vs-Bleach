"""Blackbeard (검은 수염): MUGEN sprites (Team One Piece OS) on Pain's moves (game/fighter/pain.swf, form 573).
Sprites: tools/mugen_fighter.py build kurohige (work/kurohige/map.json); UI: tools/mugen_ui.py kurohige."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mugen_fighter import build_swf, make_spec  # noqa: E402

SPEC = make_spec('kurohige', 'pain.swf', 573, faces=[('佩恩1', '黑胡子1'), ('佩恩2', '黑胡子2')])


def build(out_swf, tmp):
    return build_swf(SPEC, out_swf, tmp)


if __name__ == '__main__':
    print(build(sys.argv[1], os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work/build')))
