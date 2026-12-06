#!/usr/bin/env python3
"""Builds src/assets.c + src/assets.h: text box tiles, font, player sprite.

The house itself is built by tools/house.js.

Usage: python3 tools/make_assets.py [unifont.hex]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', 'src')
UNIFONT = sys.argv[1] if len(sys.argv) > 1 else '/usr/share/unifont/unifont.hex'


UI_BASE = 824   # tiles 0..823 belong to the house; UI + font live above them


def rgb15(h):
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return (r >> 3) | ((g >> 3) << 5) | ((b >> 3) << 10)


UI = ['000000', 'f8f8f8', '404850', 'd0d0c8', '304060', '88a8d0']
pal_ui = []
for text, shadow in (('404850', 'd0d0c8'), ('2c8a48', 'c4e4c8'), ('9098a0', 'e4e4e4')):
    p = list(UI) + ['000000'] * 10
    p[2], p[3] = text, shadow
    pal_ui.append([rgb15(c) for c in p])

OBJ = ['000000', '202028', 'f0c8a0', 'c89870', '503828', '3868b0', '284880',
       '50a070', '387850', '404858', '282830', 'f8f8f8'] + ['000000'] * 4
obj_pal = [rgb15(c) for c in OBJ]

# ---------------------------------------------------------------- UI tiles
tiles = []
tiles.append([1] * 64)                                    # T_FILL
corner = [[0, 0, 4, 4, 4, 4, 4, 4],
          [0, 4, 5, 5, 5, 5, 5, 5],
          [4, 5, 5, 1, 1, 1, 1, 1]] + [[4, 5, 1, 1, 1, 1, 1, 1]] * 5
tiles.append(sum(corner, []))                             # T_CORNER
tiles.append([4] * 8 + [5] * 8 + [1] * 48)                # T_EDGE_T
tiles.append([4, 5, 1, 1, 1, 1, 1, 1] * 8)                # T_EDGE_L

# ---------------------------------------------------------------- font
glyphs = {}
with open(UNIFONT) as f:
    for line in f:
        code, hx = line.strip().split(':')
        code = int(code, 16)
        if 32 <= code < 127 and len(hx) == 32:
            glyphs[code] = [int(hx[i:i + 2], 16) for i in range(0, 32, 2)]
# 127 = right-pointing cursor, 128 = down arrow
glyphs[127] = [0, 0, 0, 0, 0x20, 0x30, 0x38, 0x3C, 0x38, 0x30, 0x20, 0, 0, 0, 0, 0]
glyphs[128] = [0, 0, 0, 0, 0, 0, 0, 0, 0xFE, 0x7C, 0x38, 0x10, 0, 0, 0, 0]
for code in range(32, 129):
    rows = glyphs.get(code, glyphs[ord('?')])
    on = [[(rows[y] >> (7 - x)) & 1 for x in range(8)] for y in range(16)]
    cell = [[1] * 8 for _ in range(16)]
    for y in range(16):
        for x in range(8):
            if on[y][x]:
                cell[y][x] = 2
            elif x > 0 and y > 0 and on[y - 1][x - 1]:
                cell[y][x] = 3
    for half in (0, 8):
        t = [cell[half + y][x] for y in range(8) for x in range(8)]
        tiles.append(tuple(t))   # no dedupe: index math relies on order


# ---------------------------------------------------------------- player sprite
KEY = {'.': 0, 'o': 1, 's': 2, 'S': 3, 'h': 4, 'c': 5, 'C': 6, 'j': 7, 'J': 8,
       'p': 9, 'b': 10, 'w': 11}
CAP = [".....oooooo.....",
       "...ooccccccoo...",
       "..occcccccccco..",
       "..oCCCCCCCCCCo..",
       ".oCCCCCCCCCCCCo."]
LEGS = ["...oppppppppo...",
        "...opppoopppo...",
        "...opppoopppo...",
        "...obbboobbbo...",
        "...obbboobbbo...",
        "....ooo..ooo...."]
LEGS_WALK = ["...oppppppppo...",
             "...opppoopppo...",
             "...opppoobbbo...",
             "...obbbo.ooo....",
             "...obbbo........",
             "....ooo........."]
DOWN = CAP + [
    ".ohssssssssssho.",
    ".ohssossssossho.",
    ".ohssossssossho.",
    ".ohssssssssssho.",
    "..oSssssssssSo..",
    "...ooSSSSSSoo...",
    "..ojjjjwwjjjjo..",
    ".ojjjjjwwjjjjjo.",
    "oJjjjjjwwjjjjjJo",
    "oJojjjjwwjjjjoJo",
    "osoJjjjwwjjjJoso",
    "osoJJJJJJJJJJoso",
    ".oooppppppppooo.",
]
UP = CAP + [
    ".ohhhhhhhhhhhho.",
    ".ohhhhhhhhhhhho.",
    ".ohhhhhhhhhhhho.",
    ".ohhhhhhhhhhhho.",
    "..ohhhhhhhhhho..",
    "...ooSSSSSSoo...",
    "..ojjjjjjjjjjo..",
    ".ojjjjjjjjjjjjo.",
    "oJjjjjjjjjjjjjJo",
    "oJojjjjjjjjjjoJo",
    "osoJjjjjjjjjJoso",
    "osoJJJJJJJJJJoso",
    ".oooppppppppooo.",
]
SIDE = [
    "......ooooo.....",
    "....oocccccoo...",
    "...occccccccco..",
    ".oCCCCCCccccco..",
    "oCCCCCCCCCCCCo..",
    ".osssssshhhhho..",
    ".osossssshhhho..",
    ".osossssshhhho..",
    "ossssssshhhhho..",
    ".oSsssssshhho...",
    "..ooSSSSSoo.....",
    "...ojjjjjjjo....",
    "..ojjjjjjjjjo...",
    "..ojjjjJJjjjo...",
    "..ojjjjJJjjjo...",
    "..ojjjjSSjjjo...",
    "..oJJJJooJJJo...",
    "...oppppppppo...",
]
SIDE_LEGS = ["...oppppppppo...",
             "....opppppo.....",
             "....opppppo.....",
             "...obbbbbbo.....",
             "...obbbbbbo.....",
             "....oooooo......"]
SIDE_WALK = ["...oppppppppo...",
             "...oppppppo.....",
             "..oppo..oppo....",
             ".obbbo..obbbo...",
             ".obbbo..obbbo...",
             "..ooo....ooo...."]


def frame(body, legs):
    rows = body + legs
    assert len(rows) == 24, len(rows)
    for r in rows:
        assert len(r) == 16, r
    return ["." * 16] * 8 + rows


def mirror(fr):
    return [r[::-1] for r in fr]


d0 = frame(DOWN, LEGS); d1 = frame(DOWN, LEGS_WALK); d2 = mirror(d1)
u0 = frame(UP, LEGS); u1 = frame(UP, LEGS_WALK); u2 = mirror(u1)
s0 = frame(SIDE, SIDE_LEGS); s1 = frame(SIDE, SIDE_WALK); s2 = s1
FRAMES = [d0, d1, d2, u0, u1, u2, s0, s1, s2]
obj_tiles = []
for fr in FRAMES:
    for ty in range(4):          # 16x32, 1D mapping: row-major 2 tiles wide
        for tx in range(2):
            obj_tiles.append([KEY[fr[ty * 8 + y][tx * 8 + x]] for y in range(8) for x in range(8)])



# ---------------------------------------------------------------- output
def tile_words(t):
    out = []
    for y in range(8):
        w = 0
        for x in range(8):
            w |= (t[y * 8 + x] & 15) << (4 * x)
        out.append(w)
    return out


def carr(name, ctype, vals, per=8):
    lines = ['  ' + ', '.join('0x%08X' % v for v in vals[i:i + per]) + ',' for i in range(0, len(vals), per)]
    return 'const %s %s[%d] = {\n%s\n};\n' % (ctype, name, len(vals), '\n'.join(lines))


ui_words = [w for t in tiles for w in tile_words(t)]
obj_words = [w for t in obj_tiles for w in tile_words(t)]
assert UI_BASE + len(tiles) <= 1024

h = """// Generated by tools/make_assets.py - do not edit.
#ifndef ASSETS_H
#define ASSETS_H
#include "gba.h"
#define UI_BASE %d
#define T_FILL (UI_BASE + 0)
#define T_CORNER (UI_BASE + 1)
#define T_EDGE_T (UI_BASE + 2)
#define T_EDGE_L (UI_BASE + 3)
#define FONT_BASE (UI_BASE + 4)
#define FONT_LAST 128
extern const u32 ui_tiles[%d];
extern const u16 pal_ui[3][16];
extern const u16 obj_pal[16];
extern const u32 obj_tiles[%d];
#endif
""" % (UI_BASE, len(ui_words), len(obj_words))
c = ['// Generated by tools/make_assets.py - do not edit.\n#include "assets.h"\n']
c.append(carr('ui_tiles', 'u32', ui_words))
c.append('const u16 pal_ui[3][16] = {\n' + ',\n'.join(
    '  {' + ', '.join('0x%04X' % v for v in p) + '}' for p in pal_ui) + '\n};\n')
c.append('const u16 obj_pal[16] = {' + ', '.join('0x%04X' % v for v in obj_pal) + '};\n')
c.append(carr('obj_tiles', 'u32', obj_words))
with open(os.path.join(SRC, 'assets.h'), 'w') as f:
    f.write(h)
with open(os.path.join(SRC, 'assets.c'), 'w') as f:
    f.write('\n'.join(c))
print('ui+font tiles: %d (tiles %d..%d)' % (len(tiles), UI_BASE, UI_BASE + len(tiles) - 1))
