"""Aokiji (아오키지): MUGEN sprites (Team One Piece OS) on Hitsugaya's moves (game/fighter/rifagu.swf, form 638).
Sprites: tools/mugen_fighter.py build aokiji (work/aokiji/map.json); UI: tools/mugen_ui.py aokiji.
万解 (J+K with 300 power: Hitsugaya's Bankai form, sprite 951) is disabled: its key check in the input sprite 14
always says no, so form 951's bitmaps never show."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mugen_fighter import build_swf, make_spec  # noqa: E402

SPEC = make_spec('aokiji', 'rifagu.swf', 638,
                 faces=[('日番谷1', '青雉1'), ('日番谷2', '青雉2'), ('日番谷3', '青雉3')],
                 script_edits={'DefineSprite_14/frame_1/DoAction.as': [
                     ('return _parent.ql >= 300 && _parent.kis(_parent.斩) && _parent.kis(_parent.跳);',
                      'return false;')]})


def build(out_swf, tmp):
    return build_swf(SPEC, out_swf, tmp)


if __name__ == '__main__':
    print(build(sys.argv[1], os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work/build')))
