// Housewalk house builder: turns a layout (JSON) into GBA art + data and patches it into the ROM.
// Used by the editor page and from the command line:
//   node tools/house.js build <layout.json> <code.gba> <out.gba>
//   node tools/house.js png <layout.json> <out.png>
(function (global) {
  'use strict';
  const H = {};
  H.MAX_W = 32; H.MAX_H = 32; H.MIN_W = 4; H.MIN_H = 4;
  H.MAX_DEVICES = 16; H.MAX_ROOMS = 12; H.MAX_TILES = 824;
  H.BLOB_OFFSET = 0x40000;
  const ROOM_BANKS = [0, 1, 2, 3, 4, 8, 9, 10, 11, 12, 13, 14, 15];

  // palette: 0 backdrop, 1 outline, 2 green, 3 wall, 4 wall shade, 5 wood, 6 wood dark,
  // 7 blue, 8 blue dark, 9 red, 10 red dark, 11 grey, 12 dark grey, 13 white,
  // 14 lamp shade (glows), 15 screen (TV / gadget LED)
  const BASE = ['000000', '282028', '58904a', 'd8cfb8', 'b0a48c', 'c89868', '9a6c48',
    '5878a0', '3c5070', 'b04840', '7c3030', 'a8b0b8', '606878', 'f0f0e8', 'd8c8a0', '283038'];
  H.WALLPAPERS = {
    cream: ['d8cfb8', 'b0a48c'], sage: ['cfdcc8', 'a0b498'], sky: ['c8d0e0', '98a4c0'],
    tan: ['d8c4ac', 'ac947c'], rose: ['e0c8c8', 'b89c9c'], grey: ['d0d0d0', 'a0a0a8'],
    butter: ['e4d8a8', 'b8ac7c'], teal: ['b8d4d0', '88a8a4'],
  };
  H.FLOORS = { w: 'Wood', t: 'Tile', c: 'Carpet', s: 'Stone' };
  H.DEVICE_KINDS = { light: 'Ceiling light', lamp: 'Lamp', tv: 'TV', plug: 'Plug / gadget', outdoor: 'Outdoor light',
    pietato: 'Pietato' };
  const KIND_CODE = { light: 0, lamp: 1, tv: 2, plug: 3, outdoor: 4, pietato: 5 };
  // which of a room's lights a device is (a Pietato's screen lights by itself, as a sprite: the game's)
  const ROOM_MASK = { light: 'light', lamp: 'lamp', tv: 'tv', plug: 'plug' };
  H.PIETATO_SCREEN = [6, -6, 4, 4];   // where a Pietato's screen is in its cell (x, y, w, h): lit while it plays
  H.DIRS = { down: 0, up: 1, left: 2, right: 3 };

  function rgb15(h) {
    const r = parseInt(h.slice(0, 2), 16), g = parseInt(h.slice(2, 4), 16), b = parseInt(h.slice(4, 6), 16);
    return (r >> 3) | ((g >> 3) << 5) | ((b >> 3) << 10);
  }
  H.rgb15 = rgb15;

  function roomPalette(wallpaper) {
    const p = BASE.slice();
    const wp = H.WALLPAPERS[wallpaper] || H.WALLPAPERS.cream;
    p[3] = wp[0]; p[4] = wp[1];
    return p.map(rgb15);
  }

  // ------------------------------------------------------------ drawing
  function Canvas(w, h) { this.w = w; this.h = h; this.d = new Uint8Array(w * h); }
  Canvas.prototype.px = function (x, y, c) {
    x |= 0; y |= 0;
    if (x >= 0 && y >= 0 && x < this.w && y < this.h) this.d[y * this.w + x] = c;
  };
  Canvas.prototype.get = function (x, y) { return this.d[y * this.w + x]; };
  Canvas.prototype.rect = function (x0, y0, x1, y1, c) {
    for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) this.px(x, y, c);
  };
  Canvas.prototype.box = function (x0, y0, x1, y1, fill, line) {
    if (line === undefined) line = 1;
    this.rect(x0, y0, x1, y1, line);
    if (x1 - x0 >= 2 && y1 - y0 >= 2) this.rect(x0 + 1, y0 + 1, x1 - 1, y1 - 1, fill);
  };
  Canvas.prototype.blob = function (cx, cy, rx, ry, fill, line) {
    if (line === undefined) line = 1;
    const pts = new Set();
    for (let y = Math.floor(cy - ry) - 1; y <= Math.ceil(cy + ry) + 1; y++)
      for (let x = Math.floor(cx - rx) - 1; x <= Math.ceil(cx + rx) + 1; x++)
        if (((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1) pts.add(x + ',' + y);
    for (const k of pts) {
      const [x, y] = k.split(',').map(Number);
      const edge = [[1, 0], [-1, 0], [0, 1], [0, -1]].some(([dx, dy]) => !pts.has((x + dx) + ',' + (y + dy)));
      this.px(x, y, edge ? line : fill);
    }
  };

  H.Canvas = Canvas;

  function lampShade(g, x0, y0, h) {
    for (let r = 0; r < h; r++) {
      const half = 2 + Math.floor((r * 3) / Math.max(1, h - 1));
      for (let x = x0 - half; x <= x0 + half; x++) {
        const edge = r === 0 || r === h - 1 || x === x0 - half || x === x0 + half;
        g.px(x, y0 + r, edge ? 1 : 14);
      }
    }
  }

  function counterBase(g, ox, oy, top) {
    g.rect(ox, oy, ox + 15, oy + 6, top || 11);
    g.rect(ox, oy + 6, ox + 15, oy + 6, 12);
    g.rect(ox, oy + 7, ox + 15, oy + 15, 5);
    g.box(ox + 2, oy + 8, ox + 13, oy + 14, 5, 6);
    g.px(ox + 11, oy + 11, 1);
    g.rect(ox, oy + 15, ox + 15, oy + 15, 1);
  }

  // place: 'floor' (all cells floor), 'face' (wall face), 'wall' (any wall)
  // walk: player can walk over it; device: 'self' | 'left'
  H.ITEMS = {
    switch: { label: 'Light switch', w: 1, h: 1, place: 'face', device: 'self', kind: 'light', verb: 'You flip the switch.',
      draw(g, ox, oy) {
        g.box(ox + 5, oy + 2, ox + 10, oy + 9, 13, 12);
        g.rect(ox + 7, oy + 4, ox + 8, oy + 7, 11);
        g.rect(ox + 7, oy + 4, ox + 8, oy + 4, 12);
      } },
    floor_lamp: { label: 'Floor lamp', w: 1, h: 1, place: 'floor', device: 'self', kind: 'lamp', verb: 'Click!',
      draw(g, ox, oy) {
        g.box(ox + 4, oy + 13, ox + 11, oy + 15, 12);
        g.rect(ox + 7, oy + 4, ox + 8, oy + 13, 12);
        lampShade(g, ox + 7, oy - 6, 10);
      } },
    nightstand: { label: 'Nightstand lamp', w: 1, h: 1, place: 'floor', device: 'self', kind: 'lamp', verb: 'Click!',
      draw(g, ox, oy) {
        g.box(ox + 2, oy + 8, ox + 13, oy + 15, 5);
        g.rect(ox + 3, oy + 11, ox + 12, oy + 11, 6);
        g.px(ox + 8, oy + 13, 6);
        g.rect(ox + 7, oy + 5, ox + 8, oy + 7, 12);
        lampShade(g, ox + 7, oy - 2, 7);
      } },
    desk: { label: 'Desk + lamp', w: 2, h: 1, place: 'floor', device: 'left', kind: 'lamp', verb: 'Click!',
      text: "Emails can wait. It's the weekend.",
      draw(g, ox, oy) {
        g.rect(ox + 1, oy + 9, ox + 2, oy + 15, 6);
        g.rect(ox + 29, oy + 9, ox + 30, oy + 15, 6);
        g.px(ox + 1, oy + 15, 1); g.px(ox + 30, oy + 15, 1);
        g.box(ox, oy + 2, ox + 31, oy + 10, 5);
        g.rect(ox + 1, oy + 8, ox + 30, oy + 9, 6);
        g.box(ox + 3, oy + 1, ox + 9, oy + 3, 12);
        g.rect(ox + 6, oy - 5, ox + 6, oy + 1, 12);
        lampShade(g, ox + 6, oy - 11, 7);
        g.box(ox + 16, oy - 12, ox + 28, oy - 1, 7);
        g.rect(ox + 18, oy - 10, ox + 21, oy - 10, 13);
        g.rect(ox + 18, oy - 8, ox + 24, oy - 8, 13);
        g.rect(ox + 18, oy - 6, ox + 22, oy - 6, 13);
        g.rect(ox + 21, oy, ox + 23, oy + 2, 12);
        g.box(ox + 15, oy + 4, ox + 28, oy + 6, 11);
      } },
    tv: { label: 'TV', w: 2, h: 1, place: 'floor', device: 'self', kind: 'tv', verb: 'You press the power button.',
      draw(g, ox, oy) {
        g.box(ox, oy + 5, ox + 31, oy + 15, 5);
        g.rect(ox + 1, oy + 10, ox + 30, oy + 10, 6);
        g.rect(ox + 15, oy + 11, ox + 16, oy + 14, 6);
        g.rect(ox + 13, oy + 2, ox + 18, oy + 5, 12);
        g.box(ox + 1, oy - 14, ox + 30, oy + 3, 1);
        g.rect(ox + 3, oy - 12, ox + 28, oy + 1, 15);
      } },
    coffee: { label: 'Coffee maker', w: 1, h: 1, place: 'floor', device: 'self', kind: 'plug', verb: 'You press the button.',
      draw(g, ox, oy) {
        counterBase(g, ox, oy);
        g.box(ox + 4, oy - 9, ox + 12, oy + 4, 12);
        g.rect(ox + 5, oy - 8, ox + 11, oy - 5, 1);
        g.rect(ox + 9, oy - 7, ox + 10, oy - 6, 15);
        g.box(ox + 6, oy - 2, ox + 10, oy + 3, 6);
      } },
    pietato: { label: 'Pietato', w: 1, h: 1, place: 'floor', device: 'self', kind: 'pietato', verb: 'You tap its screen.',
      draw(g, ox, oy) {
        g.box(ox + 1, oy + 6, ox + 14, oy + 9, 5);
        g.rect(ox + 2, oy + 8, ox + 13, oy + 8, 6);
        g.rect(ox + 3, oy + 10, ox + 4, oy + 15, 6);
        g.rect(ox + 11, oy + 10, ox + 12, oy + 15, 6);
        g.px(ox + 3, oy + 15, 1); g.px(ox + 12, oy + 15, 1);
        g.box(ox + 4, oy - 9, ox + 11, oy + 6, 11);
        g.rect(ox + 5, oy - 8, ox + 10, oy - 8, 13);
        g.box(ox + 5, oy - 7, ox + 10, oy - 2, 12, 1);
        g.rect(ox + 5, oy + 1, ox + 7, oy + 1, 12);
        g.rect(ox + 6, oy, ox + 6, oy + 2, 12);
        g.px(ox + 9, oy + 1, 9); g.px(ox + 10, oy, 9);
        g.rect(ox + 7, oy + 4, ox + 8, oy + 4, 12);
      } },
    fan: { label: 'Fan', w: 1, h: 1, place: 'floor', device: 'self', kind: 'plug', verb: 'You press the button.',
      draw(g, ox, oy) {
        g.blob(ox + 7.5, oy + 14, 4.5, 1.8, 12);
        g.rect(ox + 7, oy + 6, ox + 8, oy + 13, 12);
        g.blob(ox + 7.5, oy + 2, 6, 6, 11);
        for (let a = 0; a < 4; a++) {
          const dx = [0, 4, 0, -4][a], dy = [-4, 0, 4, 0][a];
          g.rect(ox + 7 + Math.min(0, dx), oy + 2 + Math.min(0, dy), ox + 8 + Math.max(0, dx), oy + 2 + Math.max(0, dy), 13);
        }
        g.rect(ox + 7, oy + 1, ox + 8, oy + 2, 15);
      } },
    window: { label: 'Window', w: 1, h: 1, place: 'face', text: 'A quiet street outside.',
      draw(g, ox, oy) {
        g.box(ox + 2, oy + 1, ox + 13, oy + 12, 8, 1);
        g.rect(ox + 3, oy + 2, ox + 12, oy + 2, 13);
        g.rect(ox + 3, oy + 2, ox + 3, oy + 11, 13);
        g.rect(ox + 7, oy + 2, ox + 8, oy + 11, 13);
        g.rect(ox + 3, oy + 6, ox + 12, oy + 7, 13);
        g.px(ox + 5, oy + 4, 7); g.px(ox + 10, oy + 9, 7); g.px(ox + 11, oy + 4, 7);
        g.rect(ox + 1, oy + 13, ox + 14, oy + 14, 13);
        g.rect(ox + 1, oy + 15, ox + 14, oy + 15, 12);
      } },
    door: { label: 'Door', w: 1, h: 1, place: 'wall', text: "It's cold outside. Better stay in.",
      draw(g, ox, oy) {
        g.box(ox + 2, oy, ox + 13, oy + 15, 6);
        g.rect(ox + 4, oy + 2, ox + 11, oy + 13, 5);
        g.box(ox + 5, oy + 3, ox + 10, oy + 7, 14);
        g.px(ox + 11, oy + 9, 11);
      } },
    plant: { label: 'Plant', w: 1, h: 1, place: 'floor', text: 'A happy little plant.',
      draw(g, ox, oy) {
        g.blob(ox + 7.5, oy + 5.5, 6.5, 5.5, 2);
        [[5, 4], [9, 3], [7, 7], [11, 6], [4, 7]].forEach(([x, y]) => g.px(ox + x, oy + y, 1));
        g.rect(ox + 4, oy + 10, ox + 11, oy + 11, 6);
        g.box(ox + 5, oy + 11, ox + 10, oy + 15, 5);
        g.rect(ox + 4, oy + 10, ox + 11, oy + 10, 1);
      } },
    bed: { label: 'Bed', w: 2, h: 2, place: 'floor', text: 'A comfy bed. Not sleepy yet.',
      draw(g, ox, oy) {
        g.box(ox, oy - 4, ox + 31, oy + 7, 6);
        g.rect(ox + 1, oy - 3, ox + 30, oy - 3, 5);
        g.box(ox + 1, oy + 5, ox + 30, oy + 31, 13);
        g.box(ox + 5, oy + 7, ox + 26, oy + 13, 13, 11);
        g.box(ox + 1, oy + 15, ox + 30, oy + 31, 7);
        g.rect(ox + 2, oy + 16, ox + 29, oy + 17, 13);
        g.rect(ox + 2, oy + 18, ox + 29, oy + 18, 8);
        g.rect(ox + 2, oy + 24, ox + 29, oy + 24, 8);
        g.rect(ox + 2, oy + 19, ox + 3, oy + 30, 8);
        g.rect(ox + 28, oy + 19, ox + 29, oy + 30, 8);
      } },
    couch: { label: 'Couch', w: 2, h: 1, place: 'floor', text: 'The couch. Something remote-shaped is lost in the cushions.',
      draw(g, ox, oy) {
        g.box(ox, oy - 2, ox + 31, oy + 15, 9);
        g.rect(ox + 1, oy - 1, ox + 30, oy + 4, 9);
        g.rect(ox + 15, oy - 1, ox + 16, oy + 4, 10);
        g.box(ox, oy - 2, ox + 4, oy + 15, 10);
        g.box(ox + 27, oy - 2, ox + 31, oy + 15, 10);
        g.rect(ox + 1, oy + 5, ox + 30, oy + 5, 1);
        g.rect(ox + 5, oy + 6, ox + 26, oy + 14, 10);
        g.rect(ox + 5, oy + 6, ox + 26, oy + 6, 9);
      } },
    bookshelf: { label: 'Bookshelf', w: 2, h: 1, place: 'floor', text: 'Shelves full of manuals for old gadgets.',
      draw(g, ox, oy) {
        g.box(ox, oy - 16, ox + 31, oy + 15, 6);
        g.rect(ox + 2, oy - 14, ox + 29, oy + 13, 1);
        let seed = 7;
        const rnd = (n) => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed % n; };
        for (const [top, bot] of [[-14, -6], [-3, 5], [8, 13]]) {
          let x = ox + 2;
          while (x < ox + 29) {
            const w = [2, 2, 3][rnd(3)], hgt = rnd(3), col = [9, 7, 2, 13, 11, 8, 14][rnd(7)];
            g.rect(x, oy + top + hgt, Math.min(x + w - 1, ox + 29), oy + bot, col);
            x += w + [0, 0, 1][rnd(3)];
          }
          g.rect(ox + 1, oy + bot + 1, ox + 30, oy + bot + 2, 5);
        }
      } },
    fridge: { label: 'Fridge', w: 1, h: 1, place: 'floor', text: 'Leftovers. Maybe later.',
      draw(g, ox, oy) {
        g.box(ox + 1, oy - 14, ox + 14, oy + 15, 13);
        g.rect(ox + 2, oy - 2, ox + 13, oy - 2, 11);
        g.rect(ox + 11, oy - 10, ox + 11, oy - 5, 11);
        g.rect(ox + 11, oy + 1, ox + 11, oy + 8, 11);
        g.rect(ox + 13, oy - 13, ox + 13, oy + 14, 11);
      } },
    counter: { label: 'Counter', w: 1, h: 1, place: 'floor', text: 'A clean counter.',
      draw(g, ox, oy) { counterBase(g, ox, oy); } },
    stove: { label: 'Stove', w: 1, h: 1, place: 'floor', text: 'The stove is off. Good.',
      draw(g, ox, oy) {
        counterBase(g, ox, oy, 12);
        g.blob(ox + 4, oy + 3, 2.5, 2, 12);
        g.blob(ox + 11, oy + 3, 2.5, 2, 12);
        g.box(ox + 2, oy + 8, ox + 13, oy + 14, 12);
        g.rect(ox + 4, oy + 10, ox + 11, oy + 12, 1);
      } },
    table: { label: 'Table', w: 2, h: 1, place: 'floor', text: 'The kitchen table.',
      draw(g, ox, oy) {
        g.rect(ox + 2, oy + 10, ox + 3, oy + 15, 6);
        g.rect(ox + 28, oy + 10, ox + 29, oy + 15, 6);
        g.box(ox + 1, oy + 1, ox + 30, oy + 10, 5);
        g.rect(ox + 2, oy + 9, ox + 29, oy + 9, 6);
        g.blob(ox + 15.5, oy + 4.5, 5.5, 3, 13);
        [[13, 3, 9], [15, 4, 2], [17, 3, 9], [18, 5, 14]].forEach(([x, y, c]) => g.px(ox + x, oy + y, c));
      } },
    rug: { label: 'Rug', w: 2, h: 2, place: 'floor', walk: true, resizable: true,
      draw(g, ox, oy, it) {
        const x0 = ox + 1, y0 = oy + 1, x1 = ox + (it.w || 2) * 16 - 2, y1 = oy + (it.h || 2) * 16 - 2;
        g.box(x0, y0, x1, y1, 7, 8);
        g.rect(x0 + 1, y0 + 1, x1 - 1, y0 + 1, 8);
        for (let x = x0 + 4; x < x1 - 3; x += 2) { g.px(x, y0 + 4, 13); g.px(x, y1 - 3, 13); }
        for (let y = y0 + 4; y < y1 - 3; y += 2) { g.px(x0 + 4, y, 13); g.px(x1 - 4, y, 13); }
      } },
    mat: { label: 'Door mat', w: 1, h: 1, place: 'floor', walk: true,
      draw(g, ox, oy) {
        g.box(ox + 2, oy + 4, ox + 13, oy + 13, 9, 10);
        g.rect(ox + 3, oy + 8, ox + 12, oy + 9, 10);
      } },
  };

  function itemSize(it) {
    const def = H.ITEMS[it.type];
    return def.resizable ? [Math.max(1, it.w || def.w), Math.max(1, it.h || def.h)] : [def.w, def.h];
  }
  H.itemSize = itemSize;

  function parseRoom(ch) {
    if (ch >= '1' && ch <= '9') return ch.charCodeAt(0) - 48;
    if (ch >= 'A' && ch <= 'C') return ch.charCodeAt(0) - 55;
    return 0;
  }
  H.roomChar = (n) => (n <= 0 ? '.' : n <= 9 ? String(n) : String.fromCharCode(55 + n));
  H.parseRoom = parseRoom;

  function ascii(s, max) {
    s = String(s || '').replace(/[‘’]/g, "'").replace(/[“”]/g, '"').replace(/[–—]/g, '-')
      .replace(/[^\x20-\x7e\n]/g, '');
    return max ? s.slice(0, max) : s;
  }

  // ------------------------------------------------------------ analysis
  // cell kinds: 'out', 'top' (wall seen from above), 'face_u', 'face_l' (wall faces), 'floor'
  H.analyze = function (L) {
    const W = L.width, Hh = L.height;
    const errors = [], warnings = [];
    const grid = (y, x) => (L.grid[y] || '')[x] || ' ';
    const kind = [], room = [];
    for (let y = 0; y < Hh; y++) { kind.push(new Array(W).fill('out')); room.push(new Array(W).fill(0)); }
    for (let y = 0; y < Hh; y++) for (let x = 0; x < W; x++) {
      const c = grid(y, x);
      if ('wtcs'.includes(c)) { kind[y][x] = 'floor'; room[y][x] = parseRoom((L.rooms[y] || '')[x] || '.'); }
      else if (c === '#') kind[y][x] = 'top';
    }
    for (let y = Hh - 1; y >= 0; y--) for (let x = 0; x < W; x++) {
      if (kind[y][x] !== 'top' || y + 1 >= Hh) continue;
      const below = kind[y + 1][x];
      if (below === 'floor') { kind[y][x] = 'face_l'; room[y][x] = room[y + 1][x]; }
      else if (below === 'face_l') { kind[y][x] = 'face_u'; room[y][x] = room[y + 1][x]; }
    }
    const nRooms = (L.roomInfo || []).length;
    for (let y = 0; y < Hh; y++) for (let x = 0; x < W; x++)
      if (room[y][x] > nRooms) room[y][x] = 0;

    // items
    const solid = [], obj = [];
    for (let y = 0; y < Hh; y++) { solid.push(new Array(W).fill(false)); obj.push(new Array(W).fill(null)); }
    const devIndex = {};
    (L.devices || []).forEach((d, i) => { devIndex[d.id] = i; });
    (L.items || []).forEach((it, n) => {
      const def = H.ITEMS[it.type];
      if (!def) { errors.push('Unknown item type "' + it.type + '".'); return; }
      const [w, h] = itemSize(it);
      const name = def.label + ' at ' + it.x + ',' + it.y;
      for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
        const x = it.x + i, y = it.y + j;
        if (x < 0 || y < 0 || x >= W || y >= Hh) { errors.push(name + ' is outside the map.'); return; }
        const k = kind[y][x];
        if (def.place === 'floor' && k !== 'floor') { errors.push(name + ' has to stand on floor.'); return; }
        if (def.place === 'face' && k !== 'face_l' && k !== 'face_u') { errors.push(name + ' has to go on a wall face (the wall just above a floor).'); return; }
        if (def.place === 'wall' && k === 'floor' || def.place === 'wall' && k === 'out') { errors.push(name + ' has to go on a wall.'); return; }
      }
      if (def.walk) return;
      for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
        const x = it.x + i, y = it.y + j;
        if (obj[y][x]) { errors.push(name + ' overlaps another item.'); return; }
      }
      const dev = def.device && it.device != null && devIndex[it.device] !== undefined ? devIndex[it.device] : -1;
      if (def.device && it.device && dev < 0) warnings.push(name + ' points to a device that no longer exists.');
      for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
        const x = it.x + i, y = it.y + j;
        solid[y][x] = true;
        let o;
        const devCell = def.device === 'self' || (def.device === 'left' && i === 0);
        if (def.device && devCell) {
          o = dev >= 0 ? { kind: 1, dev, text: def.verb } : { kind: 2, text: "It isn't hooked up to anything yet." };
        } else {
          o = { kind: 2, text: ascii(it.text || def.text || '', 120) };
          if (!o.text) o = null;
        }
        obj[y][x] = o ? Object.assign(o, { item: n }) : { kind: 0, item: n };
      }
    });

    // devices
    const devs = L.devices || [];
    if (devs.length > H.MAX_DEVICES) errors.push('Too many devices (max ' + H.MAX_DEVICES + ').');
    const seen = {};
    devs.forEach((d) => {
      if (!d.name) errors.push('A device has no name.');
      else if (d.name.length > 18) errors.push('Device name "' + d.name + '" is longer than 18 characters.');
      if (!/^[a-z0-9_]{1,31}$/.test(d.id || '')) errors.push('Device "' + d.name + '" has a bad id.');
      if (seen[d.id]) errors.push('Two devices share the id "' + d.id + '".');
      seen[d.id] = 1;
      if ((d.entity || '').length > 47) errors.push('Entity id for "' + d.name + '" is too long.');
      if (!KIND_CODE.hasOwnProperty(d.kind)) errors.push('Device "' + d.name + '" has an unknown kind.');
    });
    if (nRooms > H.MAX_ROOMS) errors.push('Too many rooms (max ' + H.MAX_ROOMS + ').');

    // room lighting masks
    const rooms = [];
    for (let r = 0; r <= nRooms; r++) rooms.push({ light: 0, lamp: 0, tv: 0, plug: 0 });
    let outdoor = 0;
    (L.items || []).forEach((it) => {
      const def = H.ITEMS[it.type];
      if (!def || !def.device || devIndex[it.device] === undefined) return;
      const di = devIndex[it.device], d = devs[di];
      if (it.y < 0 || it.y >= Hh || it.x < 0 || it.x >= W) return;
      const r = room[it.y][it.x];
      const bit = 1 << di;
      if (d.kind === 'outdoor') outdoor |= bit;
      else if (r > 0 && ROOM_MASK[d.kind]) rooms[r][ROOM_MASK[d.kind]] |= bit;
    });

    // start
    const st = L.start || [1, 1];
    if (!(st[0] >= 0 && st[1] >= 0 && st[0] < W && st[1] < Hh) || kind[st[1]][st[0]] !== 'floor' || solid[st[1]][st[0]])
      errors.push('The start position has to be on free floor.');
    if (devs.length && !(L.items || []).some((it) => H.ITEMS[it.type] && H.ITEMS[it.type].device && it.device))
      warnings.push('No switch or lamp is linked to a device yet.');
    devs.forEach((d) => {
      if (!(L.items || []).some((it) => it.device === d.id))
        warnings.push('"' + d.name + '" has nothing in the house to use it (it still shows in the START menu).');
    });
    return { W, H: Hh, kind, room, solid, obj, rooms, outdoor, errors, warnings, nRooms };
  };

  // ------------------------------------------------------------ rendering
  H.render = function (L, A) {
    A = A || H.analyze(L);
    const W = A.W, Hh = A.H;
    const g = new Canvas(W * 16, Hh * 16);
    const grid = (y, x) => (L.grid[y] || '')[x] || ' ';
    for (let cy = 0; cy < Hh; cy++) for (let cx = 0; cx < W; cx++) {
      const k = A.kind[cy][cx], ox = cx * 16, oy = cy * 16, c = grid(cy, cx);
      if (k === 'top') {
        g.rect(ox, oy, ox + 15, oy + 15, 1);
        for (let y = 0; y < 16; y++) for (let x = 0; x < 16; x++)
          if ((x + 2 * y) % 8 === 0 && y % 4 === 1) g.px(ox + x, oy + y, 12);
      } else if (k === 'face_u') {
        g.rect(ox, oy, ox + 15, oy + 15, 3);
        g.rect(ox, oy, ox + 15, oy, 1);
        g.rect(ox, oy + 1, ox + 15, oy + 3, 4);
        g.rect(ox, oy + 4, ox + 15, oy + 4, 13);
        for (const x of [3, 11]) g.rect(ox + x, oy + 6, ox + x, oy + 15, 4);
      } else if (k === 'face_l') {
        const solo = cy === 0 || A.kind[cy - 1][cx] !== 'face_u';
        g.rect(ox, oy, ox + 15, oy + 15, 3);
        if (solo) { g.rect(ox, oy, ox + 15, oy, 1); g.rect(ox, oy + 1, ox + 15, oy + 1, 4); }
        for (const x of [3, 11]) g.rect(ox + x, oy + (solo ? 3 : 0), ox + x, oy + 10, 4);
        g.rect(ox, oy + 11, ox + 15, oy + 11, 4);
        g.rect(ox, oy + 12, ox + 15, oy + 12, 5);
        g.rect(ox, oy + 13, ox + 15, oy + 14, 6);
        g.rect(ox, oy + 15, ox + 15, oy + 15, 1);
      } else if (k === 'floor') {
        if (c === 'w') {
          g.rect(ox, oy, ox + 15, oy + 15, 5);
          for (const y of [3, 7, 11, 15]) g.rect(ox, oy + y, ox + 15, oy + y, 6);
          for (const [y0, jx] of [[0, 10], [4, 3], [8, 13], [12, 6]]) g.rect(ox + jx, oy + y0, ox + jx, oy + y0 + 2, 6);
        } else if (c === 't') {
          for (let y = 0; y < 16; y++) for (let x = 0; x < 16; x++)
            g.px(ox + x, oy + y, ((x >> 3) + (y >> 3)) % 2 === 0 ? 13 : 11);
          g.rect(ox, oy, ox + 15, oy, 11);
          g.rect(ox, oy, ox, oy + 15, 11);
        } else if (c === 'c') {
          g.rect(ox, oy, ox + 15, oy + 15, 7);
          for (let y = 0; y < 16; y++) for (let x = 0; x < 16; x++)
            if ((x % 4 === 1 && y % 4 === 1) || (x % 4 === 3 && y % 4 === 3)) g.px(ox + x, oy + y, 8);
        } else {
          g.rect(ox, oy, ox + 15, oy + 15, 11);
          g.rect(ox, oy, ox + 15, oy, 12);
          g.rect(ox, oy, ox, oy + 15, 12);
          g.rect(ox + 8, oy + 8, ox + 15, oy + 8, 12);
          [[4, 4], [11, 3], [5, 12], [13, 13]].forEach(([x, y]) => g.px(ox + x, oy + y, 13));
        }
        if (cy > 0 && A.kind[cy - 1][cx] !== 'floor' && A.kind[cy - 1][cx] !== 'out') {
          const map = { 5: 6, 13: 11, 11: 12, 7: 8 };
          for (let x = 0; x < 16; x++) { const v = g.get(ox + x, oy); if (map[v]) g.px(ox + x, oy, map[v]); }
        }
      }
    }
    // walk-over decor first, then everything else top to bottom
    const items = (L.items || []).filter((it) => H.ITEMS[it.type]);
    const order = items.slice().sort((a, b) => {
      const wa = H.ITEMS[a.type].walk ? 0 : 1, wb = H.ITEMS[b.type].walk ? 0 : 1;
      return wa - wb || a.y - b.y || a.x - b.x;
    });
    for (const it of order) H.ITEMS[it.type].draw(g, it.x * 16, it.y * 16, it);
    return { canvas: g, A };
  };

  function bankOfRoom(r) { return ROOM_BANKS[r] || 0; }

  // palettes for each room index (0 = walls/neutral)
  H.palettes = function (L) {
    const out = [roomPalette('cream')];
    (L.roomInfo || []).forEach((ri) => out.push(roomPalette(ri.wallpaper)));
    return out;
  };

  // RGBA preview with lighting. states: array of 0/1 per device (undefined = 1 for lights, 0 otherwise)
  H.preview = function (L, states, frame) {
    const R = H.render(L);
    const A = R.A, g = R.canvas;
    const pals = H.palettes(L);
    const devs = L.devices || [];
    const st = devs.map((d, i) => (states && states[i] !== undefined ? states[i] : d.kind === 'light' ? 1 : 0));
    const anyOn = (m) => devs.some((d, i) => (m >> i & 1) && st[i]);
    const mul = [[16, 16, 16], [13, 11, 8], [6, 7, 11], [5, 5, 8]];
    const shade = (c, l) => [((c & 31) * mul[l][0]) >> 4, (((c >> 5) & 31) * mul[l][1]) >> 4, (((c >> 10) & 31) * mul[l][2]) >> 4];
    const lut = pals.map((p, r) => {
      const rm = A.rooms[r] || { light: 0, lamp: 0, tv: 0, plug: 0 };
      let lvl;
      if (!rm.light && !rm.lamp) lvl = 0;
      else if (anyOn(rm.light)) lvl = 0;
      else if (anyOn(rm.lamp)) lvl = 1;
      else if (anyOn(rm.tv)) lvl = 2;
      else lvl = 3;
      const cols = p.map((c) => shade(c, lvl));
      if (anyOn(rm.lamp)) cols[14] = [31, 29, 18];
      if (r === 0) cols[14] = anyOn(A.outdoor) ? [31, 29, 18] : [14, 12, 9];
      if (anyOn(rm.tv)) cols[15] = [[10, 16, 26], [12, 19, 28], [9, 14, 24], [13, 21, 29]][((frame || 0) >> 4) & 3];
      else if (anyOn(rm.plug)) cols[15] = [31, 6, 4];
      return cols.map(([r5, g5, b5]) => [r5 << 3 | r5 >> 2, g5 << 3 | g5 >> 2, b5 << 3 | b5 >> 2]);
    });
    const rgba = new Uint8ClampedArray(g.w * g.h * 4);
    for (let y = 0; y < g.h; y++) for (let x = 0; x < g.w; x++) {
      const r = A.room[y >> 4][x >> 4];
      const c = lut[r][g.d[y * g.w + x]];
      const o = (y * g.w + x) * 4;
      rgba[o] = c[0]; rgba[o + 1] = c[1]; rgba[o + 2] = c[2]; rgba[o + 3] = 255;
    }
    // a Pietato that's on: its screen lit (the game draws it as a sprite over it)
    const devIndex = {};
    devs.forEach((d, i) => { devIndex[d.id] = i; });
    (L.items || []).forEach((it) => {
      const di = devIndex[it.device];
      if (it.type !== 'pietato' || di === undefined || !st[di]) return;
      const [sx, sy, sw, sh] = H.PIETATO_SCREEN;
      for (let y = 0; y < sh; y++) for (let x = 0; x < sw; x++) {
        const px = it.x * 16 + sx + x, py = it.y * 16 + sy + y;
        if (px < 0 || py < 0 || px >= g.w || py >= g.h) continue;
        const o = (py * g.w + px) * 4;
        rgba[o] = 112; rgba[o + 1] = 168; rgba[o + 2] = 232;
      }
    });
    return { w: g.w, h: g.h, rgba, A };
  };

  // ------------------------------------------------------------ compile to blob
  H.compile = function (L) {
    const R = H.render(L);
    const A = R.A, g = R.canvas;
    const errors = A.errors.slice(), warnings = A.warnings.slice();
    const W = A.W, Hh = A.H;
    if (W < H.MIN_W || Hh < H.MIN_H || W > H.MAX_W || Hh > H.MAX_H) errors.push('The house has to be between 4x4 and 32x32.');

    // tiles
    const tiles = [new Uint8Array(64)];
    const index = new Map([[tiles[0].join(','), 0]]);
    const se = new Uint16Array(4096);
    for (let ty = 0; ty < Hh * 2; ty++) for (let tx = 0; tx < W * 2; tx++) {
      const t = new Uint8Array(64);
      for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) t[y * 8 + x] = g.d[(ty * 8 + y) * g.w + tx * 8 + x];
      const key = t.join(',');
      let ti = index.get(key);
      if (ti === undefined) { ti = tiles.length; tiles.push(t); index.set(key, ti); }
      const bank = bankOfRoom(A.room[ty >> 1][tx >> 1]);
      const sb = (tx >> 5) + (ty >> 5) * 2;
      se[sb * 1024 + (ty & 31) * 32 + (tx & 31)] = (ti & 1023) | (bank << 12);
    }
    if (tiles.length > H.MAX_TILES) errors.push('Too much detail: ' + tiles.length + ' tiles (max ' + H.MAX_TILES + '). Use fewer kinds of furniture or a smaller house.');

    // strings
    const strBytes = [];
    const strIndex = {};
    const str = (s) => {
      s = ascii(s);
      if (strIndex[s] !== undefined) return strIndex[s];
      const off = strBytes.length;
      for (const ch of s) strBytes.push(ch.charCodeAt(0));
      strBytes.push(0);
      strIndex[s] = off;
      return off;
    };
    str('');

    // objects
    const objects = [];
    const objmap = new Uint8Array(W * Hh);
    const objKey = {};
    for (let y = 0; y < Hh; y++) for (let x = 0; x < W; x++) {
      const o = A.obj[y][x];
      if (!o || !o.kind) continue;
      const key = o.kind + ':' + (o.dev === undefined ? '' : o.dev) + ':' + o.text + ':' + o.item;
      if (objKey[key] === undefined) {
        objects.push({ kind: o.kind, dev: o.dev || 0, text: str(o.text) });
        objKey[key] = objects.length;
      }
      objmap[y * W + x] = objKey[key];
    }
    if (objects.length > 255) errors.push('Too many items.');

    const coll = new Uint8Array(W * Hh), roommap = new Uint8Array(W * Hh);
    for (let y = 0; y < Hh; y++) for (let x = 0; x < W; x++) {
      coll[y * W + x] = A.kind[y][x] !== 'floor' || A.solid[y][x] ? 1 : 0;
      roommap[y * W + x] = A.room[y][x];
    }
    const roomNames = [0].concat((L.roomInfo || []).map((ri) => str(ascii(ri.name, 24))));   // (room 0: outside)
    const devs = (L.devices || []).slice(0, 16).map((d) => ({
      kind: KIND_CODE[d.kind] || 0, name: str(ascii(d.name, 18)), id: str(d.id), entity: str(ascii(d.entity || '', 47).trim()),
    }));
    const pals = H.palettes(L);

    // layout of the blob
    let size = 0x40;
    const sec = {};
    const alloc = (name, bytes) => { size = (size + 3) & ~3; sec[name] = size; size += bytes; };
    alloc('tiles', tiles.length * 32);
    alloc('bgmap', 4096 * 2);
    alloc('coll', W * Hh);
    alloc('objmap', W * Hh);
    alloc('roommap', W * Hh);
    alloc('pal', pals.length * 32);
    alloc('objects', objects.length * 4);
    alloc('devices', devs.length * 8);
    alloc('rooms', pals.length * 12);
    alloc('strings', strBytes.length);
    size = (size + 3) & ~3;
    const blob = new Uint8Array(size);
    const dv = new DataView(blob.buffer);
    'HWHS'.split('').forEach((c, i) => { blob[i] = c.charCodeAt(0); });
    const st = L.start || [1, 1];
    blob.set([1, W, Hh, st[0], st[1], H.DIRS[L.startDir || 'up'] || 0, pals.length, devs.length], 4);
    dv.setUint16(0x0C, tiles.length, true);
    dv.setUint16(0x0E, objects.length, true);
    dv.setUint16(0x10, A.outdoor, true);
    ['tiles', 'bgmap', 'coll', 'objmap', 'roommap', 'pal', 'objects', 'devices', 'rooms', 'strings']
      .forEach((n, i) => dv.setUint32(0x14 + i * 4, sec[n], true));
    dv.setUint32(0x3C, size, true);
    tiles.forEach((t, i) => {
      for (let y = 0; y < 8; y++) {
        let w = 0;
        for (let x = 0; x < 8; x++) w |= (t[y * 8 + x] & 15) << (4 * x);
        dv.setUint32(sec.tiles + i * 32 + y * 4, w >>> 0, true);
      }
    });
    se.forEach((v, i) => dv.setUint16(sec.bgmap + i * 2, v, true));
    blob.set(coll, sec.coll);
    blob.set(objmap, sec.objmap);
    blob.set(roommap, sec.roommap);
    pals.forEach((p, r) => p.forEach((c, i) => dv.setUint16(sec.pal + r * 32 + i * 2, c, true)));
    objects.forEach((o, i) => { blob[sec.objects + i * 4] = o.kind; blob[sec.objects + i * 4 + 1] = o.dev; dv.setUint16(sec.objects + i * 4 + 2, o.text, true); });
    devs.forEach((d, i) => {
      const o = sec.devices + i * 8;
      blob[o] = d.kind;
      dv.setUint16(o + 2, d.name, true); dv.setUint16(o + 4, d.id, true); dv.setUint16(o + 6, d.entity, true);
    });
    pals.forEach((p, r) => {
      const rm = A.rooms[r] || { light: 0, lamp: 0, tv: 0, plug: 0 };
      const o = sec.rooms + r * 12;
      blob[o] = bankOfRoom(r);
      dv.setUint16(o + 2, rm.light, true); dv.setUint16(o + 4, rm.lamp, true);
      dv.setUint16(o + 6, rm.tv, true); dv.setUint16(o + 8, rm.plug, true);
      dv.setUint16(o + 10, roomNames[r], true);
    });
    blob.set(strBytes, sec.strings);
    return { blob, errors, warnings, stats: { tiles: tiles.length, objects: objects.length, bytes: size } };
  };

  // base: the game ROM (with or without a house). Returns a new ROM with this house.
  H.patchRom = function (base, blob) {
    const code = String.fromCharCode(base[0xAC], base[0xAD], base[0xAE], base[0xAF]);
    if (code !== 'HWLK') throw new Error('That file is not a Housewalk ROM.');
    const n = Math.min(base.length, H.BLOB_OFFSET);
    const out = new Uint8Array(H.BLOB_OFFSET + blob.length);
    out.fill(0xFF, n, H.BLOB_OFFSET);
    out.set(base.subarray(0, n), 0);
    out.set(blob, H.BLOB_OFFSET);
    return out;
  };

  H.newLayout = function (w, h) {
    w = w || 16; h = h || 12;
    const grid = [], rooms = [];
    for (let y = 0; y < h; y++) {
      let g = '', r = '';
      for (let x = 0; x < w; x++) {
        const edge = x === 0 || y === 0 || x === w - 1 || y === h - 1 || y === 1 || y === 2;
        g += edge ? '#' : 'w';
        r += edge ? '.' : '1';
      }
      grid.push(g); rooms.push(r);
    }
    return { version: 1, width: w, height: h, grid, rooms, start: [Math.floor(w / 2), h - 2], startDir: 'up',
      roomInfo: [{ name: 'Living room', wallpaper: 'cream' }], devices: [], items: [] };
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = H;
  else global.House = H;

  // ------------------------------------------------------------ CLI
  if (typeof require !== 'undefined' && typeof module !== 'undefined' && require.main === module) {
    const fs = require('fs');
    const [cmd, a, b, c] = process.argv.slice(2);
    const L = JSON.parse(fs.readFileSync(a, 'utf8'));
    if (cmd === 'build') {
      const res = H.compile(L);
      res.warnings.forEach((w) => console.log('warning: ' + w));
      if (res.errors.length) { res.errors.forEach((e) => console.error('error: ' + e)); process.exit(1); }
      fs.writeFileSync(c, H.patchRom(new Uint8Array(fs.readFileSync(b)), res.blob));
      console.log('house: %d tiles, %d objects, %d bytes', res.stats.tiles, res.stats.objects, res.stats.bytes);
    } else if (cmd === 'png') {
      const zlib = require('zlib');
      const p = H.preview(L, null, 0);
      const raw = Buffer.alloc((p.w * 4 + 1) * p.h);
      for (let y = 0; y < p.h; y++) {
        raw[y * (p.w * 4 + 1)] = 0;
        Buffer.from(p.rgba.buffer, y * p.w * 4, p.w * 4).copy(raw, y * (p.w * 4 + 1) + 1);
      }
      const crcT = []; for (let n = 0; n < 256; n++) { let k = n; for (let i = 0; i < 8; i++) k = k & 1 ? 0xedb88320 ^ (k >>> 1) : k >>> 1; crcT[n] = k >>> 0; }
      const crc = (buf) => { let x = 0xffffffff; for (const v of buf) x = crcT[(x ^ v) & 255] ^ (x >>> 8); return (x ^ 0xffffffff) >>> 0; };
      const chunk = (type, data) => {
        const len = Buffer.alloc(4); len.writeUInt32BE(data.length);
        const td = Buffer.concat([Buffer.from(type), data]);
        const cr = Buffer.alloc(4); cr.writeUInt32BE(crc(td));
        return Buffer.concat([len, td, cr]);
      };
      const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(p.w, 0); ihdr.writeUInt32BE(p.h, 4); ihdr[8] = 8; ihdr[9] = 6;
      fs.writeFileSync(b, Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ihdr),
        chunk('IDAT', zlib.deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]));
      p.A.errors.forEach((e) => console.error('error: ' + e));
      p.A.warnings.forEach((w) => console.log('warning: ' + w));
    }
  }
})(typeof window !== 'undefined' ? window : this);
