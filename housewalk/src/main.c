// Housewalk - walk around the house and flip real switches through Home Assistant.
//
// The house (map, art, rooms, devices) is a data blob at ROM offset 0x40000, written
// by tools/house.js or the editor. The game shares a small block of memory with
// whatever links it to the house: Pietato itself, when it's playing there, or
// bridge/housewalk_bridge.py, which reads and writes it through RetroArch.
#include "gba.h"
#include "assets.h"

void *memcpy(void *d, const void *s, unsigned n) { u8 *a = d; const u8 *b = s; while (n--) *a++ = *b++; return d; }
void *memset(void *d, int c, unsigned n) { u8 *a = d; while (n--) *a++ = (u8)c; return d; }

// ------------------------------------------------------------ house data (ROM)
typedef struct {
    char magic[4];               // "HWHS"
    u8 version, w, h, start_x;
    u8 start_y, start_dir, n_rooms, n_devices;
    u16 n_tiles, n_objects;
    u16 outdoor_mask, pad;
    u32 off_tiles, off_bgmap, off_coll, off_objmap, off_roommap, off_pal;
    u32 off_objects, off_devices, off_rooms, off_strings, size;
} HouseHeader;
typedef struct { u8 kind, dev; u16 text; } HObject;
typedef struct { u8 kind, pad; u16 name, id, entity; } HDevice;
typedef struct { u8 bank, pad; u16 light, lamp, tv, plug, name; } HRoom;   // name: a string (0: none)

#define HOUSE ((const HouseHeader *)0x08040000)
#define HB ((const u8 *)0x08040000)
#define H_COLL ((const u8 *)(HB + HOUSE->off_coll))
#define H_OBJMAP ((const u8 *)(HB + HOUSE->off_objmap))
#define H_ROOMMAP ((const u8 *)(HB + HOUSE->off_roommap))
#define H_PAL ((const u16 *)(HB + HOUSE->off_pal))
#define H_OBJ ((const HObject *)(HB + HOUSE->off_objects))
#define H_DEV ((const HDevice *)(HB + HOUSE->off_devices))
#define H_ROOM ((const HRoom *)(HB + HOUSE->off_rooms))
#define H_STR(o) ((const char *)(HB + HOUSE->off_strings + (o)))

enum { OBJ_DEVICE = 1, OBJ_TEXT = 2 };
enum { K_LIGHT, K_LAMP, K_TV, K_PLUG, K_OUTDOOR, K_PIETATO };

static int MAP_W, MAP_H, NDEV;

// ------------------------------------------------------------ link block
// (version 2 had the first 32 bytes only; a bridge that knows only those still works)
typedef struct {
    u8 magic[4];      // "HWLK"                       (game)
    u8 version;       // 4                            (game)
    u8 req_seq;       // bumped for each request      (game)
    u8 req_slot;      // device index, 0xF0 = all off (game)
    u8 req_action;    // 0 toggle, 1 on, 2 off        (game)
    u8 ack_seq;       // = req_seq when done          (bridge)
    u8 ack_result;    // 0 ok, 1 error, 2 not set up  (bridge)
    u8 heartbeat;     // changes every bridge poll    (bridge)
    u8 flags;         // bit0: Home Assistant reachable (bridge)
    u8 n_devices;     //                              (game)
    u8 here;          // the Pietato this game plays on (its device), 0xFF none (bridge)
    u8 reserved[2];
    u8 state[16];     // 0 off, 1 on, 0xFE not set up, 0xFF unknown (bridge)
    u8 kind[16];      // each device's kind, K_LIGHT... (game)
    u16 me_x, me_y;   // where you are: your pixels on the map (version 4)   (game)
    u8 me_dir;        // the way you face: 0 down, 1 up, 2 left, 3 right     (game)
    u8 me_moving;     // 1 while you're taking a step                        (game)
    u8 me_mode;       // 0 walking, 1 text up, 2 waiting, 3 the home menu    (game)
    u8 me_room;       // the room you're in (0: none)                        (game)
    u8 reserved2[8];
    char note[64];    // a few words about the last answer, or "" (bridge)
} Link;
#define LINK ((volatile Link *)0x0203FF00)
#define DEVTABLE ((volatile u8 *)0x0203FA00)   // 16 x (id[32] + entity[48]) for the bridge

// who else is in this house, on your other Pietatos, and where (version 4; the link writes it)
#define OTHER_MAX 4
typedef struct { u16 x, y; u8 dir, moving, pad[2]; char name[16]; } Other;   // x, y: their pixels
typedef struct { u8 n, pad[3]; Other p[OTHER_MAX]; } Others;
#define OTHERS ((volatile Others *)0x0203F900)

enum { R_OK = 0, R_ERROR = 1, R_NOT_SET_UP = 2, R_TIMEOUT = 3 };
enum { A_TOGGLE = 0, A_ON = 1, A_OFF = 2 };
#define SLOT_ALL_OFF 0xF0

// ------------------------------------------------------------ small helpers
static int s_len(const char *s) { int n = 0; while (s[n]) n++; return n; }
static void s_cpy(char *d, const char *s) { while ((*d++ = *s++)) ; }
static void s_cat(char *d, const char *s) { s_cpy(d + s_len(d), s); }

static u16 keys, pressed;
static u32 frame;
static int steps, moving;

static void key_poll(void) {
    u16 prev = keys;
    keys = ~REG_KEYINPUT & 0x03FF;
    pressed = keys & ~prev;
}

static void vsync(void) {
    while (REG_VCOUNT >= 160) ;
    while (REG_VCOUNT < 160) ;
}

static void beep(u16 rate, u16 env) {
    REG_SOUND1CNT_L = 0;
    REG_SOUND1CNT_H = env;
    REG_SOUND1CNT_X = rate | 0x8000;
}
#define SND_BLIP() beep(1923, 0x7180)
#define SND_BUMP() beep(1200, 0x8280)
#define SND_MOVE() beep(1985, 0x4180)

// ------------------------------------------------------------ device state
static u8 st[16];
static int on(int d) { return st[d] == 1; }
static int light_on(int d) { return st[d] == 1 || st[d] >= 0xFE; }  // unknown lights count as on
static int dev_kind(int d) { return H_DEV[d].kind; }
static const char *dev_name(int d) { return H_STR(H_DEV[d].name); }
static int is_on_for_toggle(int d) { return dev_kind(d) == K_LIGHT ? light_on(d) : on(d); }
static int any_on(u16 mask) { for (int i = 0; i < NDEV; i++) if ((mask >> i & 1) && on(i)) return 1; return 0; }
static int any_light(u16 mask) { for (int i = 0; i < NDEV; i++) if ((mask >> i & 1) && light_on(i)) return 1; return 0; }

// ------------------------------------------------------------ palettes / lighting
#define RGB(r, g, b) ((r) | ((g) << 5) | ((b) << 10))
static const u8 lvl_mul[4][3] = { {16, 16, 16}, {13, 11, 8}, {6, 7, 11}, {5, 5, 8} };
static u8 room_lvl[16];
static int px, py, dir;

static u16 shade(u16 c, int lvl) {
    int r = c & 31, g = (c >> 5) & 31, b = (c >> 10) & 31;
    r = (r * lvl_mul[lvl][0]) >> 4;
    g = (g * lvl_mul[lvl][1]) >> 4;
    b = (b * lvl_mul[lvl][2]) >> 4;
    return RGB(r, g, b);
}

static const u16 tvc[4] = { RGB(10, 16, 26), RGB(12, 19, 28), RGB(9, 14, 24), RGB(13, 21, 29) };

static void update_palettes(void) {
    const u16 warm = RGB(31, 29, 18);
    for (int r = 0; r < HOUSE->n_rooms; r++) {
        const HRoom *rm = &H_ROOM[r];
        int lvl;
        if (!rm->light && !rm->lamp) lvl = 0;
        else if (any_light(rm->light)) lvl = 0;
        else if (!rm->light && any_light(rm->lamp) && !any_on(rm->lamp)) lvl = 0;  // lamp-only room, lamp unknown
        else if (any_on(rm->lamp)) lvl = 1;
        else if (any_on(rm->tv)) lvl = 2;
        else lvl = 3;
        room_lvl[r] = lvl;
        volatile u16 *p = PAL_BG + rm->bank * 16;
        const u16 *src = H_PAL + r * 16;
        for (int i = 0; i < 16; i++) p[i] = shade(src[i], lvl);
        if (any_on(rm->lamp)) p[14] = warm;
        if (r == 0) p[14] = any_on(HOUSE->outdoor_mask) ? warm : RGB(14, 12, 9);
        if (any_on(rm->tv)) p[15] = tvc[(frame >> 4) & 3];
        else if (any_on(rm->plug)) p[15] = RGB(31, 6, 4);
    }
    // the player is lit like the room they stand in (a little brighter)
    int lvl = room_lvl[H_ROOMMAP[py * MAP_W + px]];
    if (lvl == 3) lvl = 2;
    for (int i = 0; i < 16; i++) PAL_OBJ[i] = shade(obj_pal[i], lvl);
    PAL_OBJ[16 + 1] = tvc[(frame >> 4) & 3];           // a Pietato's lit screen, flickering as a TV's does
    PAL_OBJ[16 + 2] = RGB(24, 28, 31);
}

// ------------------------------------------------------------ Pietatos' screens
// A Pietato that's playing something has its screen lit: a small sprite over its furniture
// (the room's palette can't light one screen and not the TV beside it).
#define PIE_TILE 72                     // after the player's 72 tiles
#define PIE_MAX 16
static const u32 pie_tile[8] = { 0x00001221, 0x00001111, 0x00001111, 0x00001111, 0, 0, 0, 0 };
static u8 pie_x[PIE_MAX], pie_y[PIE_MAX], pie_dev[PIE_MAX];
static int n_pie;

static void find_pietatos(void) {
    for (int i = 0; i < 8; i++) OBJ_VRAM[PIE_TILE * 8 + i] = pie_tile[i];
    for (int y = 0; y < MAP_H; y++)
        for (int x = 0; x < MAP_W && n_pie < PIE_MAX; x++) {
            int id = H_OBJMAP[y * MAP_W + x];
            if (!id || H_OBJ[id - 1].kind != OBJ_DEVICE || dev_kind(H_OBJ[id - 1].dev) != K_PIETATO) continue;
            pie_x[n_pie] = x; pie_y[n_pie] = y; pie_dev[n_pie] = H_OBJ[id - 1].dev;
            n_pie++;
        }
}

static void draw_pietatos(int camx, int camy) {
    for (int k = 0; k < n_pie; k++) {
        volatile u16 *o = OAM + (1 + OTHER_MAX + k) * 4;   // (after you and the others)
        int sx = pie_x[k] * 16 + 6 - camx, sy = pie_y[k] * 16 - 6 - camy;
        if (!on(pie_dev[k]) || sx <= -8 || sy <= -8 || sx >= 240 || sy >= 160) { o[0] = 0x0200; continue; }
        o[0] = sy & 0xFF;
        o[1] = sx & 0x1FF;
        o[2] = PIE_TILE | (1 << 10) | (1 << 12);
    }
}

// ------------------------------------------------------------ text layer (BG0)
#define SB_MAP 24
#define SB_TEXT 31
#define TXT ((volatile u16 *)(0x06000000 + SB_TEXT * 0x800))
#define HF (1 << 10)
#define VF (1 << 11)

static void put_char(int x, int y, char c, int bank) {
    int i = (u8)c;
    if (i < 32 || i > FONT_LAST) i = '?';
    u16 t = FONT_BASE + (i - 32) * 2;
    TXT[y * 32 + x] = t | (bank << 12);
    TXT[(y + 1) * 32 + x] = (t + 1) | (bank << 12);
}

static void put_str(int x, int y, const char *s, int bank) {
    while (*s) put_char(x++, y, *s++, bank);
}

static void draw_box(int x0, int y0, int x1, int y1) {
    for (int y = y0; y <= y1; y++)
        for (int x = x0; x <= x1; x++) {
            u16 t;
            int top = y == y0, bot = y == y1, lef = x == x0, rig = x == x1;
            if (top && lef) t = T_CORNER;
            else if (top && rig) t = T_CORNER | HF;
            else if (bot && lef) t = T_CORNER | VF;
            else if (bot && rig) t = T_CORNER | HF | VF;
            else if (top) t = T_EDGE_T;
            else if (bot) t = T_EDGE_T | VF;
            else if (lef) t = T_EDGE_L;
            else if (rig) t = T_EDGE_L | HF;
            else t = T_FILL;
            TXT[y * 32 + x] = t | (5 << 12);
        }
}

static void clear_text(void) {
    for (int i = 0; i < 32 * 20; i++) TXT[i] = 0;
}

// a room's name at the top for a moment (where you've been put, by the Pietato you play on)
static int popup_t;

static void show_popup(const char *s) {
    int n = s_len(s);
    if (!n || n > 26) return;
    for (int i = 0; i < 32 * 4; i++) TXT[i] = 0;
    draw_box(0, 0, n + 3, 3);
    put_str(2, 1, s, 5);
    popup_t = 150;
}

static void show_room(int r) {
    if (r) show_popup(H_STR(H_ROOM[r].name));
}

static void popup_update(int covered) {
    if (!popup_t || --popup_t || covered) return;
    for (int i = 0; i < 32 * 4; i++) TXT[i] = 0;
}

// ------------------------------------------------------------ game modes
enum { M_WALK, M_TEXT, M_WAIT, M_MENU };
static int mode;

#define LINE_W 26
#define MAX_LINES 12
static char lines[MAX_LINES][LINE_W + 1];
static int nlines, page, shown;
static char msg[200];

static void wrap(const char *s) {
    nlines = 1;
    int len = 0;
    lines[0][0] = 0;
    while (*s) {
        if (*s == '\n') { s++; if (nlines < MAX_LINES) { lines[nlines][0] = 0; nlines++; len = 0; } continue; }
        if (*s == ' ') { s++; continue; }
        int wl = 0;
        while (s[wl] && s[wl] != ' ' && s[wl] != '\n') wl++;
        if (len && len + 1 + wl > LINE_W) {
            if (nlines >= MAX_LINES) break;
            lines[nlines][0] = 0; nlines++; len = 0;
        }
        char *ln = lines[nlines - 1];
        if (len) ln[len++] = ' ';
        for (int i = 0; i < wl && len < LINE_W; i++) ln[len++] = s[i];
        ln[len] = 0;
        s += wl;
    }
    if (nlines > 1 && lines[nlines - 1][0] == 0) nlines--;
}

static void show_message(const char *s) {
    wrap(s);
    page = 0;
    shown = 0;
    draw_box(0, 14, 29, 19);
    mode = M_TEXT;
}

static void show_wait(const char *s) {
    draw_box(0, 14, 29, 19);
    wrap(s);
    put_str(2, 15, lines[0], 5);
    put_str(2, 17, "...", 5);
    mode = M_WAIT;
}

static void text_update(void) {
    int l0 = page * 2, l1 = l0 + 1;
    int len0 = l0 < nlines ? s_len(lines[l0]) : 0;
    int len1 = l1 < nlines ? s_len(lines[l1]) : 0;
    int total = len0 + len1;
    if (shown < total) {
        int target = shown + ((keys & KEY_B) ? 3 : 1);
        if (pressed & (KEY_A | KEY_B)) target = total;
        if (target > total) target = total;
        for (int i = shown; i < target; i++) {
            if (i < len0) put_char(2 + i, 15, lines[l0][i], 5);
            else put_char(2 + i - len0, 17, lines[l1][i - len0], 5);
        }
        shown = target;
        return;
    }
    int more = l1 + 1 < nlines;
    if (more) put_char(28, 17, '\x80', 5);
    if (pressed & (KEY_A | KEY_B)) {
        SND_BLIP();
        if (more) { page++; shown = 0; draw_box(0, 14, 29, 19); }
        else { clear_text(); mode = M_WALK; }
    }
}

// ------------------------------------------------------------ link
static u8 seq, last_hb, pend_slot;
static u32 hb_frame, linked_since;
static int linked, pending, pend_timer, told_offline, placed;
static const char *pend_verb;
static const char *menu_note;
static int menu_note_t;
static char note[64];

static void read_note(void) {
    // the link's few words about its answer (printable characters only)
    int i = 0;
    for (; i < 63; i++) {
        char c = LINK->note[i];
        if (!c) break;
        note[i] = (c >= 32 && c < 127) ? c : ' ';
    }
    note[i] = 0;
}

static void copy_str(volatile u8 *dst, const char *src, int max) {
    int i = 0;
    for (; i < max - 1 && src[i]; i++) dst[i] = src[i];
    for (; i < max; i++) dst[i] = 0;
}

static void link_init(void) {
    LINK->magic[0] = 'H'; LINK->magic[1] = 'W'; LINK->magic[2] = 'L'; LINK->magic[3] = 'K';
    LINK->version = 4;
    OTHERS->n = 0;
    LINK->n_devices = NDEV;
    LINK->here = 0xFF;
    LINK->note[0] = 0;
    for (int i = 0; i < 16; i++) {
        volatile u8 *e = DEVTABLE + i * 80;
        copy_str(e, i < NDEV ? H_STR(H_DEV[i].id) : "", 32);
        copy_str(e + 32, i < NDEV ? H_STR(H_DEV[i].entity) : "", 48);
        LINK->kind[i] = i < NDEV ? dev_kind(i) : 0;
    }
    LINK->req_slot = 0;
    LINK->req_action = 0;
    LINK->req_seq = 0;
    LINK->ack_seq = 0;
    last_hb = LINK->heartbeat;
    hb_frame = 0;
    linked = 0;
}

static void on_ack(int result);
static int place_by(int d);

static void link_update(void) {
    u8 hb = LINK->heartbeat;
    if (hb != last_hb) { last_hb = hb; hb_frame = frame; if (!linked) linked_since = frame; linked = 1; }
    else if (frame - hb_frame > 180) linked = 0;
    if (linked)
        for (int i = 0; i < NDEV; i++) st[i] = LINK->state[i];
    if (linked && !placed) {
        // played on a Pietato that's in the house: you start beside it (before you've taken a step)
        int h = LINK->here;
        if (steps || moving) placed = 1;
        else if (h < NDEV && dev_kind(h) == K_PIETATO) {
            placed = 1;
            if (place_by(h)) show_room(H_ROOMMAP[py * MAP_W + px]);
        }
        else if (frame - linked_since > 60) placed = 1;
    }
    if (pending) {
        if (LINK->ack_seq == seq) { pending = 0; read_note(); on_ack(LINK->ack_result); }
        else if (++pend_timer > 300) { pending = 0; note[0] = 0; on_ack(R_TIMEOUT); }
    }
}

// returns 1 if the request went to the bridge (wait for on_ack), 0 if done locally
static int request(u8 slot, u8 action) {
    pend_slot = slot;
    if (linked) {
        LINK->req_slot = slot;
        LINK->req_action = action;
        seq++;
        LINK->req_seq = seq;
        pending = 1;
        pend_timer = 0;
        return 1;
    }
    if (slot == SLOT_ALL_OFF) { for (int i = 0; i < NDEV; i++) st[i] = 0; }
    else st[slot] = is_on_for_toggle(slot) ? 0 : 1;
    return 0;
}

static void compose_result(u8 d, const char *verb, int result, int offline) {
    msg[0] = 0;
    if (result == R_OK) {
        s_cat(msg, verb);
        s_cat(msg, "\n");
        if (note[0] && !offline) {
            // the link said what happened (a Pietato: what it's playing, paused or not)
            s_cat(msg, note);
            return;
        }
        s_cat(msg, dev_name(d));
        s_cat(msg, is_on_for_toggle(d) ? " is ON." : " is OFF.");
        if (offline && !told_offline) {
            s_cat(msg, "\n(Nothing links the game to your house, so this one is just pretend.)");
            told_offline = 1;
        }
        return;
    }
    s_cpy(msg, "Nothing happens. ");
    if (note[0]) s_cat(msg, note);
    else if (result == R_NOT_SET_UP)
        s_cat(msg, dev_kind(d) == K_PIETATO ? "This Pietato has no name yet." : "This one has no Home Assistant entity yet.");
    else if (result == R_ERROR) s_cat(msg, "Home Assistant didn't answer.");
    else s_cat(msg, "The link to your house isn't answering.");
}

static void on_ack(int result) {
    if (mode == M_WAIT) {
        compose_result(pend_slot, pend_verb, result, 0);
        show_message(msg);
    } else if (mode == M_MENU && result != R_OK) {
        menu_note = result == R_NOT_SET_UP ? "NOT SET UP" : "NO ANSWER";
        menu_note_t = 150;
    }
}

// ------------------------------------------------------------ menu
#define MENU_ROWS 8
static int menu_cur, menu_top;

static void menu_draw(void) {
    int n = NDEV + 2;
    draw_box(6, 0, 29, 19);
    put_str(8, 1, "HOME", 5);
    if (menu_note_t > 0) { menu_note_t--; put_str(29 - s_len(menu_note), 1, menu_note, 7); }
    else if (linked) put_str(23, 1, "LINKED", 6);
    else put_str(22, 1, "OFFLINE", 7);
    for (int k = 0; k < MENU_ROWS; k++) {
        int idx = menu_top + k;
        if (idx >= n) break;
        int row = 3 + k * 2;
        if (idx == menu_cur) put_char(7, row, '\x7f', 5);
        if (idx < NDEV) {
            put_str(8, row, dev_name(idx), 5);
            const char *v; int bank = 7;
            if (pending && pend_slot == idx) v = "...";
            else if (st[idx] == 1) { v = "ON"; bank = 6; }
            else if (st[idx] == 0) v = "OFF";
            else if (st[idx] == 0xFE) v = "--";
            else v = "?";
            put_str(29 - s_len(v), row, v, bank);
        } else if (idx == NDEV) {
            put_str(8, row, pending && pend_slot == SLOT_ALL_OFF ? "All off ..." : "All off", 5);
        } else {
            put_str(8, row, "Close", 5);
        }
    }
}

static void menu_update(void) {
    int n = NDEV + 2;
    if (pressed & (KEY_B | KEY_START)) { SND_BLIP(); clear_text(); mode = M_WALK; return; }
    if (pressed & KEY_UP) { SND_MOVE(); menu_cur = menu_cur == 0 ? n - 1 : menu_cur - 1; }
    if (pressed & KEY_DOWN) { SND_MOVE(); menu_cur = menu_cur == n - 1 ? 0 : menu_cur + 1; }
    if (menu_cur < menu_top) menu_top = menu_cur;
    if (menu_cur >= menu_top + MENU_ROWS) menu_top = menu_cur - (MENU_ROWS - 1);
    if ((pressed & KEY_A) && !pending) {
        SND_BLIP();
        if (menu_cur < NDEV) request(menu_cur, A_TOGGLE);
        else if (menu_cur == NDEV) request(SLOT_ALL_OFF, A_OFF);
        else { clear_text(); mode = M_WALK; return; }
    }
    menu_draw();
}

// ------------------------------------------------------------ the others in the house
// Each shown where the link last said (their pixels), walking there at your running speed (so
// a few words a second look like walking), in a cap and coat of their own colours.
static int o_on[OTHER_MAX], o_x[OTHER_MAX], o_y[OTHER_MAX], o_dir[OTHER_MAX], o_step[OTHER_MAX];
static char o_name[OTHER_MAX][16];
static const u16 o_cap[OTHER_MAX][2] = {
    { RGB(24, 9, 9), RGB(18, 6, 6) }, { RGB(16, 10, 24), RGB(12, 7, 18) },
    { RGB(6, 17, 17), RGB(4, 12, 12) }, { RGB(8, 8, 8), RGB(5, 5, 5) } };
static const u16 o_coat[OTHER_MAX][2] = {
    { RGB(28, 20, 8), RGB(22, 15, 5) }, { RGB(26, 16, 22), RGB(20, 11, 17) },
    { RGB(29, 29, 28), RGB(23, 23, 22) }, { RGB(24, 12, 6), RGB(18, 9, 4) } };

static void others_palettes(void) {
    // sprite palettes 2..: yours, with another cap (5, 6) and coat (7, 8) for each
    for (int k = 0; k < OTHER_MAX; k++) {
        volatile u16 *p = PAL_OBJ + (2 + k) * 16;
        for (int i = 0; i < 16; i++) p[i] = obj_pal[i];
        p[5] = o_cap[k][0]; p[6] = o_cap[k][1];
        p[7] = o_coat[k][0]; p[8] = o_coat[k][1];
    }
}

static char name_char(char c) { return (c >= 32 && c < 127) ? c : ' '; }

static int same_name(int k) {
    for (int i = 0; i < 15; i++) {
        char c = OTHERS->p[k].name[i];
        if (!c) return !o_name[k][i];
        if (name_char(c) != o_name[k][i]) return 0;
    }
    return 1;
}

static void take_name(int k) {
    int i = 0;
    for (; i < 15; i++) { char c = OTHERS->p[k].name[i]; if (!c) break; o_name[k][i] = name_char(c); }
    for (; i < 16; i++) o_name[k][i] = 0;
}

static int was_here(char was[OTHER_MAX][16], const int *was_on, const char *name) {
    for (int k = 0; k < OTHER_MAX; k++) {
        if (!was_on[k]) continue;
        int i = 0;
        while (i < 16 && was[k][i] == name[i] && name[i]) i++;
        if (i < 16 && was[k][i] == name[i]) return 1;
    }
    return 0;
}

static void others_update(void) {
    char was[OTHER_MAX][16];
    int was_on[OTHER_MAX];
    for (int k = 0; k < OTHER_MAX; k++) { was_on[k] = o_on[k]; s_cpy(was[k], o_name[k]); }
    int n = OTHERS->n;
    if (n > OTHER_MAX) n = 0;                      // (not written by a link: nobody)
    for (int k = 0; k < OTHER_MAX; k++) {
        if (k >= n) { o_on[k] = 0; continue; }
        volatile Other *p = &OTHERS->p[k];
        int tx = p->x, ty = p->y;
        if (!o_on[k] || !same_name(k)) {
            take_name(k);
            o_x[k] = tx; o_y[k] = ty; o_step[k] = 0; o_on[k] = 1;
            if (o_name[k][0] && !was_here(was, was_on, o_name[k])) {
                char s[32];
                s_cpy(s, o_name[k]); s_cat(s, " is here");
                if (mode != M_MENU) show_popup(s);
            }
        } else {
            int dx = tx - o_x[k], dy = ty - o_y[k];
            if (dx > 48 || dx < -48 || dy > 48 || dy < -48) { o_x[k] = tx; o_y[k] = ty; }
            else {
                o_x[k] += dx > 2 ? 2 : dx < -2 ? -2 : dx;
                o_y[k] += dy > 2 ? 2 : dy < -2 ? -2 : dy;
            }
        }
        o_dir[k] = p->dir & 3;
        if (o_x[k] != tx || o_y[k] != ty || p->moving) o_step[k]++;
        else o_step[k] = 0;
    }
}

// someone else is on that square (where they last said they are: you can't walk into them)
static int someone_at(int x, int y) {
    for (int k = 0; k < OTHER_MAX; k++)
        if (o_on[k] && (OTHERS->p[k].x + 8) / 16 == x && (OTHERS->p[k].y + 8) / 16 == y) return 1;
    return 0;
}

// ------------------------------------------------------------ player
static const int DX[4] = { 0, 0, -1, 1 }, DY[4] = { 1, -1, 0, 0 };  // down up left right

static int walkable(int x, int y) {
    return x >= 0 && y >= 0 && x < MAP_W && y < MAP_H && !H_COLL[y * MAP_W + x];
}
static int prog, turn_wait, walked_last, bump_cd;

static void interact(void) {
    int tx = px + DX[dir], ty = py + DY[dir];
    if (tx < 0 || ty < 0 || tx >= MAP_W || ty >= MAP_H) return;
    for (int k = 0; k < OTHER_MAX; k++)            // someone playing on another Pietato, there
        if (o_on[k] && (o_x[k] + 8) / 16 == tx && (o_y[k] + 8) / 16 == ty) {
            SND_BLIP();
            s_cpy(msg, "That's "); s_cat(msg, o_name[k]); s_cat(msg, ", on another Pietato.");
            show_message(msg);
            return;
        }
    int id = H_OBJMAP[ty * MAP_W + tx];
    if (!id) return;
    const HObject *o = &H_OBJ[id - 1];
    SND_BLIP();
    if (o->kind == OBJ_TEXT) { show_message(H_STR(o->text)); return; }
    pend_verb = H_STR(o->text);
    if (request(o->dev, A_TOGGLE)) show_wait(pend_verb);
    else { compose_result(o->dev, pend_verb, R_OK, 1); show_message(msg); }
}

// the player beside device d's furniture (the Pietato this game plays on): in front of it if
// there's room, else at its side, else behind it; facing it. 0: nowhere free beside it
static int place_by(int d) {
    static const int side[4] = { 0, 2, 3, 1 };   // below it, left of it, right of it, above it
    for (int y = 0; y < MAP_H; y++)
        for (int x = 0; x < MAP_W; x++) {
            int id = H_OBJMAP[y * MAP_W + x];
            if (!id || H_OBJ[id - 1].kind != OBJ_DEVICE || H_OBJ[id - 1].dev != d) continue;
            for (int k = 0; k < 4; k++) {
                int nx = x + DX[side[k]], ny = y + DY[side[k]];
                if (!walkable(nx, ny)) continue;
                px = nx; py = ny; dir = side[k] ^ 1;
                return 1;
            }
        }
    return 0;
}

static void walk_update(void) {
    if (bump_cd) bump_cd--;
    if (moving) {
        prog += (keys & KEY_B) ? 2 : 1;
        if (prog >= 16) {
            px += DX[dir]; py += DY[dir];
            moving = 0; prog = 0; walked_last = 1;
        } else return;
    }
    if (pressed & KEY_START) { SND_BLIP(); popup_t = 0; mode = M_MENU; menu_draw(); return; }
    if (pressed & KEY_A) { interact(); walked_last = 0; return; }
    int d = -1;
    if (keys & KEY_UP) d = 1;
    else if (keys & KEY_DOWN) d = 0;
    else if (keys & KEY_LEFT) d = 2;
    else if (keys & KEY_RIGHT) d = 3;
    if (d < 0) { walked_last = 0; turn_wait = 0; return; }
    if (d != dir) { dir = d; if (!walked_last) turn_wait = 6; }
    if (turn_wait) { turn_wait--; return; }
    if (walkable(px + DX[dir], py + DY[dir]) && !someone_at(px + DX[dir], py + DY[dir])) {
        moving = 1; prog = 0; steps++;
    }
    else { walked_last = 0; if (!bump_cd) { SND_BUMP(); bump_cd = 20; } }
}

// one person's sprite in OAM slot `slot`: at pixels x, y on the map, facing d, frame f (0 still,
// 1 and 2 stepping), in sprite palette `bank`
static void draw_person(int slot, int x, int y, int d, int f, int bank, int camx, int camy) {
    volatile u16 *o = OAM + slot * 4;
    int base = d == 0 ? 0 : d == 1 ? 3 : 6;
    if (d >= 2 && f == 2) f = 1;
    int sx = x - camx, sy = y - camy - 16;
    if (sx <= -16 || sx >= 240 || sy <= -32 || sy >= 160) { o[0] = 0x0200; return; }
    o[0] = (sy & 0xFF) | (2 << 14);
    o[1] = (sx & 0x1FF) | (2 << 14) | (d == 3 ? (1 << 12) : 0);
    o[2] = ((base + f) * 8) | (1 << 10) | (bank << 12);
}

// you and the others: whoever's lower on the screen drawn over the rest (you, of two as low)
static void draw_people(int ppx, int ppy, int camx, int camy) {
    int who[1 + OTHER_MAX], ys[1 + OTHER_MAX], n = 0;
    who[n] = -1; ys[n++] = ppy;
    for (int k = 0; k < OTHER_MAX; k++)
        if (o_on[k]) { who[n] = k; ys[n++] = o_y[k]; }
    for (int i = 1; i < n; i++)
        for (int j = i; j > 0 && ys[j] > ys[j - 1]; j--) {
            int t = ys[j]; ys[j] = ys[j - 1]; ys[j - 1] = t;
            t = who[j]; who[j] = who[j - 1]; who[j - 1] = t;
        }
    for (int s = 0; s < 1 + OTHER_MAX; s++) {
        if (s >= n) { OAM[s * 4] = 0x0200; continue; }
        int k = who[s];
        if (k < 0) {
            int f = 0;
            if (moving && prog < 8) f = (steps & 1) ? 1 : 2;
            if (!moving && bump_cd > 10) f = 1 + ((bump_cd >> 2) & 1);
            draw_person(s, ppx, ppy, dir, f, 0, camx, camy);
        } else {
            int f = o_step[k] ? (((o_step[k] >> 3) & 1) ? 1 : 2) : 0;
            draw_person(s, o_x[k], o_y[k], o_dir[k], f, 2 + k, camx, camy);
        }
    }
}

// ------------------------------------------------------------ main
static void no_house(void) {
    // ROM without a house blob: show a message and stop
    REG_DISPCNT = 0x0100;
    for (unsigned i = 0; i < sizeof(ui_tiles) / 4; i++) VRAM32[UI_BASE * 8 + i] = ui_tiles[i];
    for (int i = 0; i < 16; i++) PAL_BG[5 * 16 + i] = pal_ui[0][i];
    for (int i = 0; i < 1024; i++) TXT[i] = 0;
    REG_BG0CNT = SB_TEXT << 8;
    draw_box(0, 6, 29, 11);
    put_str(2, 7, "No house in this ROM.", 5);
    put_str(2, 9, "Build one with the editor.", 5);
    while (1) vsync();
}

static void load_graphics(void) {
    const u32 *tiles = (const u32 *)(HB + HOUSE->off_tiles);
    const u16 *map = (const u16 *)(HB + HOUSE->off_bgmap);
    for (int i = 0; i < HOUSE->n_tiles * 8; i++) VRAM32[i] = tiles[i];
    for (unsigned i = 0; i < sizeof(ui_tiles) / 4; i++) VRAM32[UI_BASE * 8 + i] = ui_tiles[i];
    for (int i = 0; i < 4096; i++) VRAM16[SB_MAP * 0x400 + i] = map[i];
    for (unsigned i = 0; i < sizeof(obj_tiles) / 4; i++) OBJ_VRAM[i] = obj_tiles[i];
    for (int b = 0; b < 3; b++)
        for (int i = 0; i < 16; i++) PAL_BG[(5 + b) * 16 + i] = pal_ui[b][i];
    for (int i = 0; i < 16; i++) PAL_OBJ[i] = obj_pal[i];
    for (int i = 0; i < 128; i++) { OAM[i * 4] = 0x0200; OAM[i * 4 + 1] = 0; OAM[i * 4 + 2] = 0; }
    for (int i = 0; i < 1024; i++) TXT[i] = 0;
}

int main(void) {
    REG_DISPCNT = 0x0080;  // forced blank while loading
    REG_SOUNDCNT_X = 0x80;
    REG_SOUNDCNT_L = 0x1177;
    REG_SOUNDCNT_H = 2;
    const char *m = HOUSE->magic;
    if (m[0] != 'H' || m[1] != 'W' || m[2] != 'H' || m[3] != 'S' || HOUSE->version != 1) no_house();

    MAP_W = HOUSE->w;
    MAP_H = HOUSE->h;
    NDEV = HOUSE->n_devices;
    px = HOUSE->start_x;
    py = HOUSE->start_y;
    dir = HOUSE->start_dir;
    load_graphics();
    others_palettes();
    find_pietatos();
    REG_BG0CNT = 0 | (SB_TEXT << 8);
    REG_BG1CNT = 2 | (SB_MAP << 8) | (3 << 14);   // 64x64 tiles

    // offline defaults: ceiling lights on, everything else off
    for (int i = 0; i < 16; i++) st[i] = (i < NDEV && dev_kind(i) == K_LIGHT) ? 1 : 0;
    link_init();
    update_palettes();
    REG_DISPCNT = 0x0040 | 0x0100 | 0x0200 | 0x1000;
    show_message("Home sweet home. Walk up to a switch and press A. START opens the home menu.");

    while (1) {
        vsync();
        frame++;
        int ppx = px * 16 + (moving ? DX[dir] * prog : 0);
        int ppy = py * 16 + (moving ? DY[dir] * prog : 0);
        int camx = ppx + 8 - 120, camy = ppy + 8 - 80;
        int mw = MAP_W * 16, mh = MAP_H * 16;
        if (mw <= 240) camx = (mw - 240) / 2;
        else { if (camx < 0) camx = 0; if (camx > mw - 240) camx = mw - 240; }
        if (mh <= 160) camy = (mh - 160) / 2;
        else { if (camy < 0) camy = 0; if (camy > mh - 160) camy = mh - 160; }
        REG_BG1HOFS = camx;
        REG_BG1VOFS = camy;
        others_update();
        draw_people(ppx, ppy, camx, camy);
        draw_pietatos(camx, camy);
        update_palettes();
        LINK->me_x = ppx; LINK->me_y = ppy; LINK->me_dir = dir; LINK->me_moving = moving;
        LINK->me_mode = mode; LINK->me_room = H_ROOMMAP[py * MAP_W + px];

        key_poll();
        link_update();
        popup_update(mode == M_MENU);
        switch (mode) {
            case M_WALK: walk_update(); break;
            case M_TEXT: text_update(); break;
            case M_WAIT: break;
            case M_MENU: menu_update(); break;
        }
    }
}
