"""Akainu (아카이누): MUGEN sprites (Team One Piece OS) on Chad's moves (game/fighter/chad.swf, form 607).
Sprites: tools/mugen_fighter.py build akainu (work/akainu/map.json); UI: tools/mugen_ui.py akainu."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mugen_fighter import build_swf, make_spec  # noqa: E402

SPEC = make_spec('akainu', 'chad.swf', 607, faces=[('茶渡', '赤犬1')])


def build(out_swf, tmp):
    return build_swf(SPEC, out_swf, tmp)


if __name__ == '__main__':
    print(build(sys.argv[1], os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work/build')))
