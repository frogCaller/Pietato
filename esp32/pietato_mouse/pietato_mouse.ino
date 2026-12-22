// pietato_mouse.ino - plug an ESP32-S3 (or S2) into the computer or TV you want to control from a Pietato.
//
// It shows up as a normal USB mouse + keyboard, so the computer or TV needs no software.
// Two modes:
//   PC mode - sticks move the mouse and scroll (works on any computer)
//   TV mode - sticks and buttons send the keys a TV menu expects (arrows, Enter,
//             Back, Home, volume...). Samsung TVs only use a mouse in their browser.
// Switch modes with X on its row in the Pietato's list, or by pressing BOOT on the board.
// The board remembers the mode.
//
// A Pietato on the same network lists the board under Home > Control another Pietato, by NAME below.
// Pick it there, and that Pietato's sticks and buttons work the computer or TV until you hold HOME
// for two seconds. The Pietato's web page works it the same way, with its remote, and has a slider
// for the cursor's speed while it's a computer's.
//
// Before you upload, fill in HOME_SSID and HOME_PASS: the WiFi your Pietatos are on. For somewhere with no
// WiFi, give AP_PASS a password instead: the board then makes a network of its own for the Pietato to join.
//
// Arduino IDE:  Board "ESP32S3 Dev Module"
//               Tools > USB Mode: "USB-OTG (TinyUSB)"
//               Tools > USB CDC On Boot: "Enabled"
// No extra libraries needed. If an upload later doesn't start, hold BOOT while you plug the board in.
//
// The status LED: red, looking for your WiFi. Blue (PC) or purple (TV), waiting for a Pietato.
// Green (PC) or magenta (TV), a Pietato has it. Yellow, paused (HOME tapped on the Pietato).

#include <WiFi.h>
#include <WiFiUdp.h>
#include "USB.h"
#include "USBHIDMouse.h"
#include "USBHIDKeyboard.h"
#include "USBHIDConsumerControl.h"
#include <Preferences.h>

#if defined(ARDUINO_USB_MODE) && ARDUINO_USB_MODE == 1
#error "Set Tools > USB Mode to \"USB-OTG (TinyUSB)\" - the board can't be a mouse in the other mode."
#endif

// ---------------------------------------------------------------- settings
const char HOME_SSID[] = "";            // your WiFi (a 2.4 GHz one), the one your Pietatos are on
const char HOME_PASS[] = "";
const char AP_SSID[]   = "Pietato Mouse";   // a WiFi network of its own: made only when AP_PASS is given
const char AP_PASS[]   = "";            // (8+ characters), and only while it isn't on your WiFi
const bool AP_ALWAYS   = false;         // true: its own network stays up beside your WiFi
const char NAME[]      = "";            // what a Pietato's list calls it ("" = Computer, or TV in TV mode)
const int STATUS_LED   = 14;            // WS2812 status pixel (14 = Waveshare ESP32-S3-Matrix,
                                        // 48 on most ESP32-S3 dev boards), -1 = none
const int BOOT_BUTTON  = 0;             // press to switch PC/TV mode, -1 = none
const uint16_t PORT    = 5566;

const float SPEED = 1400;               // cursor speed (pixels/second) with the stick all the way
const float SPEED_LEAST = 0.1;          // the Pietato's web page makes it slower or faster (Pointer speed):
const float SPEED_MOST = 4.0;           // no slower than this share of SPEED, and no faster than this
const float CURVE = 2.0;                // higher = finer control near the middle
const float DEADZONE = 0.12;
const float SLOW = 0.3;                 // speed multiplier while "slow" is held
const float FAST = 2.5;                 // speed multiplier while "fast" is held
const float SCROLL_SPEED = 10;          // wheel notches/second with the right stick all the way
const float SCROLL_DEADZONE = 0.2;
const uint32_t TIMEOUT_MS = 1000;       // let go of everything if the Pietato goes quiet

// Button -> action:
//   left_click / right_click / middle_click   (held = drag)
//   slow / fast                               (hold to change cursor speed)
//   a key or combo: enter, esc, win, alt+tab, ctrl+c, f5, a..z, 0..9 ...
//   volumeup / volumedown / mute / playpause / nexttrack / prevtrack / back / forward
//   ""                                        do nothing
// TV column: keyboard keys a Samsung TV understands (other TVs use arrows/Enter/Esc too), and
// beside each, what it's for on the TV: the Pietato's screen says that next to the button.
// A Pietato's L and R are L1 and R1 here. HOME stays on the Pietato (tap = pause, hold = let go).
// PC mode, a controller with no stick: its d-pad is sent as the left stick (the cursor) and its L and R
// as the right one (the wheel), so UP DOWN LEFT RIGHT, L1 and R1 in the PC column are for controllers
// that have sticks.
const char *MAPPING[][4] = {
  // button    PC mode          TV mode        on the TV
  {"A",        "left_click",    "enter",       "Select"},
  {"B",        "right_click",   "esc",         "Back"},
  {"X",        "middle_click",  "win",         "Settings"},
  {"Y",        "enter",         "playpause",   "Play or pause"},
  {"UP",       "up",            "up",          ""},
  {"DOWN",     "down",          "down",        ""},
  {"LEFT",     "left",          "left",        ""},
  {"RIGHT",    "right",         "right",       ""},
  {"L1",       "alt+left",      "f9",          "Volume down"},
  {"R1",       "alt+right",     "f10",         "Volume up"},
  {"L2",       "slow",          "f11",         "Channel down"},
  {"R2",       "fast",          "f12",         "Channel up"},
  {"SELECT",   "esc",           "f6",          "Source"},
  {"START",    "win",           "f5",          "Home"},
  {"L3",       "",              "f8",          "Mute"},
  {"R3",       "",              "f7",          "Channel list"},
};
// TV mode sticks (held = repeats):  up, down, left, right
const char *TV_LEFT_STICK[4]  = {"up", "down", "left", "right"};
const char *TV_RIGHT_STICK[4] = {"f10", "f9", "", ""};   // volume up / down
const char *TV_STICKS_SAY[2]  = {"Move", "Volume"};      // what the left and the right stick are for
// --------------------------------------------------------------------------

// Anyone on the board's network can work the computer or TV through it, so it joins no network you
// haven't named, and makes none without a password of your own.
static_assert(sizeof(HOME_SSID) > 1 || sizeof(AP_PASS) > 8,
              "Fill in HOME_SSID and HOME_PASS (your WiFi), or give AP_PASS a password of 8+ characters");
static_assert(sizeof(AP_PASS) == 1 || sizeof(AP_PASS) > 8, "AP_PASS needs 8 or more characters");

const bool HAVE_HOME = sizeof(HOME_SSID) > 1;
const bool HAVE_OWN = sizeof(AP_PASS) > 8;
const uint32_t JOIN_MS = 20000;         // this long without your WiFi: its own network instead, if it has one
const uint32_t RETRY_MS = 300000;       // nobody on its own network for this long: your WiFi looked for again
const uint32_t NET_MS = 250;            // how often it looks at how its WiFi is

USBHIDMouse Mouse;
USBHIDKeyboard Keyboard;
USBHIDConsumerControl Media;
WiFiUDP udp;

struct KeyName { const char *name; uint16_t code; bool media; };
const KeyName KEYS[] = {
  {"enter", KEY_RETURN, false},      {"esc", KEY_ESC, false},
  {"backspace", KEY_BACKSPACE, false}, {"tab", KEY_TAB, false},
  {"space", ' ', false},
  {"left", KEY_LEFT_ARROW, false},   {"up", KEY_UP_ARROW, false},
  {"right", KEY_RIGHT_ARROW, false}, {"down", KEY_DOWN_ARROW, false},
  {"home", KEY_HOME, false},         {"end", KEY_END, false},
  {"pageup", KEY_PAGE_UP, false},    {"pagedown", KEY_PAGE_DOWN, false},
  {"insert", KEY_INSERT, false},     {"delete", KEY_DELETE, false},
  {"printscreen", KEY_PRINT_SCREEN, false},
  {"win", KEY_LEFT_GUI, false},      {"ctrl", KEY_LEFT_CTRL, false},
  {"shift", KEY_LEFT_SHIFT, false},  {"alt", KEY_LEFT_ALT, false},
  {"f1", KEY_F1, false},  {"f2", KEY_F2, false},  {"f3", KEY_F3, false},  {"f4", KEY_F4, false},
  {"f5", KEY_F5, false},  {"f6", KEY_F6, false},  {"f7", KEY_F7, false},  {"f8", KEY_F8, false},
  {"f9", KEY_F9, false},  {"f10", KEY_F10, false}, {"f11", KEY_F11, false}, {"f12", KEY_F12, false},
  {"volumeup", 0x00E9, true},  {"volumedown", 0x00EA, true}, {"mute", 0x00E2, true},
  {"playpause", 0x00CD, true}, {"nexttrack", 0x00B5, true},  {"prevtrack", 0x00B6, true},
  {"back", 0x0224, true},      {"forward", 0x0225, true},
};

enum Kind : uint8_t { NONE, CLICK, MODE, KEYS_DOWN, MEDIA_KEY };
struct Action { Kind kind; uint8_t n; uint16_t code[4]; };

const int NB = sizeof(MAPPING) / sizeof(MAPPING[0]);
Action actions[2][NB];        // [PC, TV][button]
Action stickActions[2][4];    // TV mode: [left, right stick][up, down, left, right]
uint8_t mode = 0;             // 0 = PC, 1 = TV
Preferences prefs;
const char *AXES[4] = {"LX", "LY", "RX", "RY"};

uint32_t held = 0;            // bit per MAPPING row
float ax[4] = {0, 0, 0, 0};
bool slowMode = false, fastMode = false;
float speedK = 1.0;           // the Pietato's Pointer speed: a share of SPEED (1 = as it is)
float accX = 0, accY = 0, accW = 0, accP = 0;

bool haveHand = false, paused = false, seqValid = false;   // the Pietato that has it
IPAddress handIP;
uint16_t handPort = 0;
uint32_t sid = 0, lastSeq = 0, lastRx = 0;

// ------------------------------------------------------------------ actions

bool lookupKey(const char *tok, uint16_t &code, bool &media) {
  if (strlen(tok) == 1 && isalnum((unsigned char)tok[0])) {
    code = tolower(tok[0]);
    media = false;
    return true;
  }
  for (const KeyName &k : KEYS) {
    if (!strcmp(k.name, tok)) { code = k.code; media = k.media; return true; }
  }
  return false;
}

Action parseAction(const char *text) {
  Action a = {NONE, 0, {0, 0, 0, 0}};
  char s[48];
  size_t i = 0;
  for (; text[i] && i < sizeof(s) - 1; i++) s[i] = tolower((unsigned char)text[i]);
  s[i] = 0;
  if (!s[0]) return a;
  if (!strcmp(s, "left_click"))   return {CLICK, 1, {MOUSE_LEFT, 0, 0, 0}};
  if (!strcmp(s, "right_click"))  return {CLICK, 1, {MOUSE_RIGHT, 0, 0, 0}};
  if (!strcmp(s, "middle_click")) return {CLICK, 1, {MOUSE_MIDDLE, 0, 0, 0}};
  if (!strcmp(s, "slow"))         return {MODE, 1, {0, 0, 0, 0}};
  if (!strcmp(s, "fast"))         return {MODE, 1, {1, 0, 0, 0}};
  Action k = {KEYS_DOWN, 0, {0, 0, 0, 0}};
  for (char *tok = strtok(s, "+"); tok && k.n < 4; tok = strtok(nullptr, "+")) {
    uint16_t code;
    bool media;
    if (!lookupKey(tok, code, media)) {
      Serial.printf("MAPPING: unknown key '%s' in '%s' - ignored\n", tok, text);
      return a;
    }
    if (media) return {MEDIA_KEY, 1, {code, 0, 0, 0}};
    k.code[k.n++] = code;
  }
  return k.n ? k : a;
}

void pressAction(const Action &a) {
  switch (a.kind) {
    case CLICK: Mouse.press(a.code[0]); break;
    case MODE: (a.code[0] ? fastMode : slowMode) = true; break;
    case KEYS_DOWN: for (int k = 0; k < a.n; k++) Keyboard.press(a.code[k]); break;
    case MEDIA_KEY: Media.press(a.code[0]); break;
    default: break;
  }
}

void releaseAction(const Action &a) {
  switch (a.kind) {
    case CLICK: Mouse.release(a.code[0]); break;
    case MODE: (a.code[0] ? fastMode : slowMode) = false; break;
    case KEYS_DOWN: for (int k = a.n - 1; k >= 0; k--) Keyboard.release(a.code[k]); break;
    case MEDIA_KEY: Media.release(); break;
    default: break;
  }
}

void press(int i) { pressAction(actions[mode][i]); }
void release(int i) { releaseAction(actions[mode][i]); }

// TV mode: a stick push "taps" a key, and repeats it while held
const Action *tapping = nullptr;
uint32_t tapUpAt = 0;
struct StickState { int8_t dir; uint32_t nextAt; } stickState[2] = {{-1, 0}, {-1, 0}};

void endTap() {
  if (tapping) releaseAction(*tapping);
  tapping = nullptr;
}

void tap(const Action &a, uint32_t now) {
  endTap();
  if (a.kind == NONE) return;
  pressAction(a);
  tapping = &a;
  tapUpAt = now + 40;
}

void setButtons(uint32_t mask) {
  for (int i = 0; i < NB; i++) {
    uint32_t bit = 1UL << i;
    if ((held & bit) && !(mask & bit)) release(i);
  }
  for (int i = 0; i < NB; i++) {
    uint32_t bit = 1UL << i;
    if (!(held & bit) && (mask & bit)) press(i);
  }
  held = mask;
}

void releaseAll() {
  setButtons(0);
  endTap();
  stickState[0].dir = stickState[1].dir = -1;
  for (float &v : ax) v = 0;
}

// ------------------------------------------------------------------- motion

float scrollCurve(float v) {
  if (fabsf(v) < SCROLL_DEADZONE) return 0;
  float m = (fabsf(v) - SCROLL_DEADZONE) / (1 - SCROLL_DEADZONE);
  return v < 0 ? -m * m : m * m;
}

int8_t takeInt(float &acc) {
  int v = (int)acc;                      // toward zero; the rest stays for next time
  if (v > 127) v = 127;
  if (v < -127) v = -127;
  acc -= v;
  return (int8_t)v;
}

int stickDir(float x, float y, int current) {
  float m = fmaxf(fabsf(x), fabsf(y));
  if (m < (current >= 0 ? 0.35f : 0.5f)) return -1;
  if (fabsf(y) >= fabsf(x)) return y < 0 ? 0 : 1;    // up, down
  return x < 0 ? 2 : 3;                               // left, right
}

void tickTV(uint32_t now) {
  if (tapping && (int32_t)(now - tapUpAt) >= 0) endTap();
  for (int s = 0; s < 2; s++) {
    float x = ax[s * 2], y = ax[s * 2 + 1];
    StickState &st = stickState[s];
    int d = stickDir(x, y, st.dir);
    if (d != st.dir) {
      st.dir = d;
      if (d >= 0) {
        tap(stickActions[s][d], now);
        st.nextAt = now + 400;                       // first repeat
      }
    } else if (d >= 0 && (int32_t)(now - st.nextAt) >= 0) {
      tap(stickActions[s][d], now);
      st.nextAt = now + (fmaxf(fabsf(x), fabsf(y)) > 0.9f ? 90 : 160);
    }
  }
}

void tick(float dt) {
  if (mode == 1) {
    tickTV(millis());
    return;
  }
  int8_t dx = 0, dy = 0, wheel = 0, pan = 0;
  float lx = ax[0], ly = ax[1];
  float mag = sqrtf(lx * lx + ly * ly);
  if (mag > DEADZONE) {
    float m = fminf(1.0f, (mag - DEADZONE) / (1 - DEADZONE));
    float mult = slowMode ? SLOW : (fastMode ? FAST : 1.0f);
    float speed = SPEED * speedK * powf(m, CURVE) * mult;
    accX += lx / mag * speed * dt;
    accY += ly / mag * speed * dt;
    dx = takeInt(accX);
    dy = takeInt(accY);
  } else {
    accX = accY = 0;
  }
  float vy = -scrollCurve(ax[3]);        // stick up = scroll up
  float vx = scrollCurve(ax[2]);         // stick right = scroll right
  if (vy == 0) accW = 0; else { accW += vy * SCROLL_SPEED * dt; wheel = takeInt(accW); }
  if (vx == 0) accP = 0; else { accP += vx * SCROLL_SPEED * dt; pan = takeInt(accP); }
  if (dx || dy || wheel || pan) Mouse.move(dx, dy, wheel, pan);
}

// --------------------------------------------------------- tiny JSON reading
// The Pietato sends compact JSON like
//   {"t":"s","sid":12,"seq":5,"b":["A","L2"],"ax":{"LX":0.5,"LY":0},"p":0,"speed":150}

const char *after(const char *s, const char *key) {
  char pat[16];
  snprintf(pat, sizeof(pat), "\"%s\":", key);
  const char *p = strstr(s, pat);
  return p ? p + strlen(pat) : nullptr;
}

bool getStr(const char *s, const char *key, char *out, size_t n) {
  const char *p = after(s, key);
  if (!p || *p != '"') return false;
  p++;
  size_t i = 0;
  while (*p && *p != '"' && i < n - 1) out[i++] = *p++;
  out[i] = 0;
  return true;
}

uint32_t getUint(const char *s, const char *key) {
  const char *p = after(s, key);
  return p ? strtoul(p, nullptr, 10) : 0;
}

uint32_t getButtons(const char *s) {
  uint32_t mask = 0;
  const char *p = after(s, "b");
  if (!p || *p != '[') return 0;
  p++;
  while (*p && *p != ']') {
    if (*p == '"') {
      const char *start = ++p;
      while (*p && *p != '"') p++;
      size_t len = p - start;
      for (int i = 0; i < NB; i++) {
        if (strlen(MAPPING[i][0]) == len && !strncmp(MAPPING[i][0], start, len)) mask |= 1UL << i;
      }
    }
    if (*p) p++;
  }
  return mask;
}

void getAxes(const char *s, float out[4]) {
  for (int i = 0; i < 4; i++) out[i] = 0;
  const char *p = after(s, "ax");
  if (!p || *p != '{') return;
  p++;
  while (*p && *p != '}') {
    if (*p == '"') {
      const char *start = ++p;
      while (*p && *p != '"') p++;
      size_t len = p - start;
      if (*p) p++;                       // closing quote
      if (*p == ':') p++;
      char *end;
      float v = strtof(p, &end);
      for (int i = 0; i < 4; i++) {
        if (strlen(AXES[i]) == len && !strncmp(AXES[i], start, len)) out[i] = constrain(v, -1.0f, 1.0f);
      }
      p = end;
    } else {
      p++;
    }
  }
}

// The Pietato's Pointer speed: "speed":150 is one and a half times SPEED. None, or no number: SPEED as it is.
float getSpeed(const char *s) {
  const char *p = after(s, "speed");
  if (!p) return 1.0f;
  char *end;
  float v = strtof(p, &end);
  if (end == p || !(v > 0)) return 1.0f;
  return constrain(v / 100.0f, SPEED_LEAST, SPEED_MOST);
}

// ----------------------------------------------------------- the Pietato's

void setStatus(uint8_t r, uint8_t g, uint8_t b) {
  static uint32_t last = 0xFFFFFFFF;
  uint32_t c = ((uint32_t)r << 16) | (g << 8) | b;
  if (STATUS_LED < 0 || c == last) return;
  last = c;
#if defined(ESP_ARDUINO_VERSION) && ESP_ARDUINO_VERSION >= ESP_ARDUINO_VERSION_VAL(3, 0, 5)
  rgbLedWrite(STATUS_LED, r, g, b);      // what the board's software calls it, from 3.0.5 on
#else
  neopixelWrite(STATUS_LED, r, g, b);    // ...and what it called it before
#endif
}

// A message put together a piece at a time, never past its end (n: how long it is so far).
int add(char *msg, int n, int size, const char *s) {
  for (; *s && n < size - 1; s++) msg[n++] = *s;
  return n;
}

int addText(char *msg, int n, int size, const char *s) {      // a name or a label, as JSON takes it
  for (; *s && n < size - 1; s++) {
    if ((unsigned char)*s >= ' ' && *s != '"' && *s != '\\') msg[n++] = *s;
  }
  return n;
}

int addPair(char *msg, int n, int size, const char *key, const char *value, bool &first) {
  if (n + (int)strlen(key) + (int)strlen(value) + 24 > size) return n;   // no room for it: left out
  n = add(msg, n, size, first ? "\"" : ",\"");
  n = add(msg, n, size, key);
  n = add(msg, n, size, "\":\"");
  n = addText(msg, n, size, value);
  first = false;
  return add(msg, n, size, "\"");
}

void sendHere(IPAddress ip, uint16_t port) {
  static char msg[1200];
  const int size = sizeof(msg);
  int n = add(msg, 0, size, "{\"t\":\"here\",\"name\":\"");
  n = addText(msg, n, n + 41, NAME[0] ? NAME : (mode ? "TV" : "Computer"));   // (40 characters of it, at most)
  n = add(msg, n, size, mode ? "\",\"mode\":\"tv\"" : "\",\"mode\":\"pc\"");
  n = add(msg, n, size, ",\"speed\":1,\"map\":{");   // (speed: a Pietato's packets may say the cursor's)
  bool first = true;
  for (int i = 0; i < NB; i++) {
    if (MAPPING[i][1 + mode][0]) n = addPair(msg, n, size, MAPPING[i][0], MAPPING[i][1 + mode], first);
  }
  if (mode) {                            // what each TV key is for, where the settings say
    n = add(msg, n, size, "},\"says\":{");
    first = true;
    for (int i = 0; i < NB; i++) {
      if (MAPPING[i][2][0] && MAPPING[i][3][0]) n = addPair(msg, n, size, MAPPING[i][0], MAPPING[i][3], first);
    }
    if (TV_STICKS_SAY[0][0]) n = addPair(msg, n, size, "LS", TV_STICKS_SAY[0], first);
    if (TV_STICKS_SAY[1][0]) n = addPair(msg, n, size, "RS", TV_STICKS_SAY[1], first);
  }
  n = add(msg, n, size, "}}");
  udp.beginPacket(ip, port);
  udp.write((const uint8_t *)msg, n);
  udp.endPacket();
}

void setMode(uint8_t m) {
  releaseAll();
  held = 0;
  mode = m ? 1 : 0;
  prefs.putUChar("mode", mode);
  Serial.printf("%s mode\n", mode ? "TV" : "PC");
  if (haveHand) sendHere(handIP, handPort);
}

void drop(const char *why) {
  releaseAll();
  haveHand = false;
  paused = false;
  Serial.println(why);
}

void handle(const char *msg, IPAddress ip, uint16_t port) {
  char t[8];
  if (!getStr(msg, "t", t, sizeof(t))) return;
  bool busy = haveHand && ip != handIP;
  if (!strcmp(t, "hello")) {
    if (!busy) sendHere(ip, port);
  } else if (!strcmp(t, "s") && !busy) {
    uint32_t s = getUint(msg, "sid"), q = getUint(msg, "seq");
    if (!haveHand || port != handPort || s != sid) {
      if (!haveHand) Serial.printf("Pietato connected (%s)\n", ip.toString().c_str());
      releaseAll();
      haveHand = true;
      handIP = ip;
      handPort = port;
      sid = s;
      seqValid = false;
    }
    if (seqValid && q <= lastSeq) return;   // old or repeated packet
    lastSeq = q;
    seqValid = true;
    lastRx = millis();
    paused = getUint(msg, "p") != 0;
    speedK = getSpeed(msg);
    float a[4] = {0, 0, 0, 0};
    uint32_t mask = 0;
    if (!paused) {
      mask = getButtons(msg);
      getAxes(msg, a);
    }
    setButtons(mask);
    for (int i = 0; i < 4; i++) ax[i] = a[i];
  } else if (!strcmp(t, "mode") && !busy) {
    if (!haveHand || ip != handIP) sendHere(ip, port);
    else setMode(!mode);
  } else if (!strcmp(t, "bye") && haveHand && ip == handIP) {
    drop("Pietato disconnected");
  }
}

// ------------------------------------------------------------------ its WiFi
// Your WiFi, if it's given. A network of its own where that isn't given or isn't found, if AP_PASS is.

enum Net : uint8_t { JOINING, ON_HOME, ON_OWN };
Net net = JOINING;
bool ownUp = false;                      // its own network is up
uint32_t netAt = 0;                      // when it began looking for your WiFi, or its own was last in use

void ownOn() {
  if (ownUp) return;
  WiFi.softAP(AP_SSID, AP_PASS);
  ownUp = true;
  Serial.printf("Its own WiFi \"%s\" is up, at %s\n", AP_SSID, WiFi.softAPIP().toString().c_str());
}

void ownOff() {
  if (!ownUp) return;
  WiFi.softAPdisconnect(true);
  ownUp = false;
  Serial.println("Its own WiFi is off");
}

void lookForHome(bool withOwn) {         // your WiFi asked for, with its own network up meanwhile or not
  WiFi.mode(withOwn ? WIFI_AP_STA : WIFI_STA);
  if (withOwn) ownOn();
  WiFi.begin(HOME_SSID, HOME_PASS);
  WiFi.setSleep(false);                  // power saving adds lag to every packet
  net = JOINING;
  netAt = millis();
}

void ownOnly() {                         // its own network alone, kept steady: nothing's looked for meanwhile
  WiFi.disconnect(true);
  WiFi.mode(WIFI_AP);
  ownOn();
  WiFi.setSleep(false);
  udp.begin(PORT);
  net = ON_OWN;
  netAt = millis();
}

void network() {
  const uint32_t now = millis();
  const bool onHome = HAVE_HOME && WiFi.status() == WL_CONNECTED;
  switch (net) {
    case JOINING:
      if (onHome) {
        net = ON_HOME;
        udp.begin(PORT);
        Serial.printf("On your WiFi \"%s\" as %s\n", HOME_SSID, WiFi.localIP().toString().c_str());
      } else if (now - netAt > JOIN_MS) {
        if (HAVE_OWN) {
          Serial.printf("Couldn't join \"%s\" - its own WiFi for now\n", HOME_SSID);
          ownOnly();
        } else {                         // asked for again
          netAt = now;
          WiFi.disconnect();
          WiFi.begin(HOME_SSID, HOME_PASS);
        }
      }
      break;
    case ON_HOME:
      if (!onHome) {                     // lost: the board looks for it itself at first
        net = JOINING;
        netAt = now;
        Serial.println("Lost your WiFi - looking for it");
      } else if (ownUp && !AP_ALWAYS && !haveHand && WiFi.softAPgetStationNum() == 0) {
        ownOff();                        // on your WiFi, and nobody on its own: that one isn't needed
      }
      break;
    case ON_OWN:
      if (haveHand || WiFi.softAPgetStationNum() > 0) netAt = now;
      else if (HAVE_HOME && now - netAt > RETRY_MS) lookForHome(true);   // nobody on it: your WiFi again
      break;
  }
}

void showStatus() {
  if (net == JOINING && !ownUp) setStatus(20, 0, 0);                       // red: looking for your WiFi
  else if (!haveHand) mode ? setStatus(10, 0, 20) : setStatus(0, 0, 20);   // waiting: purple TV / blue PC
  else if (paused) setStatus(20, 12, 0);                                   // yellow
  else mode ? setStatus(20, 0, 20) : setStatus(0, 20, 0);                  // magenta TV / green PC
}

// -------------------------------------------------------------------- main

uint32_t lastTick = 0, lastNet = 0;

void setup() {
  Serial.begin(115200);
#if ARDUINO_USB_CDC_ON_BOOT
  Serial.setTxTimeoutMs(0);              // never stall the mouse waiting on the serial monitor
#endif
  USB.productName("Pietato Mouse");
  Mouse.begin();
  Keyboard.begin();
  Media.begin();
  USB.begin();
  setStatus(20, 0, 0);                   // red: no network yet

  prefs.begin("pietatomouse", false);
  mode = prefs.getUChar("mode", 0) ? 1 : 0;
  for (int m = 0; m < 2; m++)
    for (int i = 0; i < NB; i++) actions[m][i] = parseAction(MAPPING[i][1 + m]);
  for (int d = 0; d < 4; d++) {
    stickActions[0][d] = parseAction(TV_LEFT_STICK[d]);
    stickActions[1][d] = parseAction(TV_RIGHT_STICK[d]);
  }
  if (BOOT_BUTTON >= 0) pinMode(BOOT_BUTTON, INPUT_PULLUP);

  if (HAVE_HOME) {
    lookForHome(AP_ALWAYS && HAVE_OWN);
  } else {
    WiFi.mode(WIFI_AP);
    ownOn();
    WiFi.setSleep(false);
    net = ON_OWN;
  }
  udp.begin(PORT);
  lastTick = millis();
  Serial.printf("Pietato Mouse: UDP port %u, %s mode\n", PORT, mode ? "TV" : "PC");
}

void loop() {
  int len;
  static char buf[600];
  while ((len = udp.parsePacket()) > 0) {
    int n = udp.read((uint8_t *)buf, sizeof(buf) - 1);
    if (n <= 0) continue;
    buf[n] = 0;
    handle(buf, udp.remoteIP(), udp.remotePort());
  }

  uint32_t now = millis();
  if (haveHand && now - lastRx > TIMEOUT_MS) drop("Lost the Pietato - waiting for it...");

  if (now - lastNet >= NET_MS) {
    lastNet = now;
    network();
  }

  if (BOOT_BUTTON >= 0) {                // BOOT button: switch PC/TV mode
    static bool wasDown = false;
    static uint32_t changedAt = 0;
    bool down = digitalRead(BOOT_BUTTON) == LOW;
    if (down != wasDown && now - changedAt > 50) {
      wasDown = down;
      changedAt = now;
      if (down) setMode(!mode);
    }
  }
  showStatus();

  if (now - lastTick >= 8) {             // ~125 mouse reports a second
    float dt = fminf(0.05f, (now - lastTick) / 1000.0f);
    lastTick = now;
    tick(dt);
  }
  delay(1);
}
