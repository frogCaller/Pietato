// pietato_mouse.ino, version 2
//
// Plug an ESP32-S3 (or S2) into the computer or TV you want to control from a Pietato. It shows up as a normal
// USB mouse + keyboard, so the computer or TV needs no software.
//
// A Pietato on the same network lists the board under Home > Control another Pietato. Pick it there, and
// that Pietato's sticks and buttons work the computer or TV until you hold HOME for two seconds. The
// Pietato's web page works it the same way. What the buttons do, the cursor's speed, the keyboard, the
// shortcuts, and whether it's a computer or a TV: all of that is the Pietato's, so this is only flashed once.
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
// Green (PC) or magenta (TV), a Pietato has it. Yellow, paused (its menu is open).

#include <WiFi.h>
#include <WiFiUdp.h>
#include <Preferences.h>
#include "USB.h"
#include "USBHIDMouse.h"
#include "USBHIDKeyboard.h"
#include "USBHIDConsumerControl.h"
#include "tusb.h"

#if defined(ARDUINO_USB_MODE) && ARDUINO_USB_MODE == 1
#error "Set Tools > USB Mode to \"USB-OTG (TinyUSB)\" - the board can't be a mouse in the other mode."
#endif

// ---------------------------------------------------------------- settings
const char HOME_SSID[] = "";            // your WiFi (a 2.4 GHz one), the one your Pietatos are on
const char HOME_PASS[] = "";
const char AP_SSID[]   = "Pietato Mouse";   // a WiFi network of its own: made only when AP_PASS is given
const char AP_PASS[]   = "";            // (8+ characters), and only while it isn't on your WiFi
const bool AP_ALWAYS   = false;         // true: its own network stays up beside your WiFi
const char NAME[]      = "";            // what a Pietato's list calls it, till you name it there
                                        // ("" = Computer, or TV in TV mode)
const int STATUS_LED   = 14;            // WS2812 status pixel (14 = Waveshare ESP32-S3-Matrix,
                                        // 48 on most ESP32-S3 dev boards), -1 = none
const int BOOT_BUTTON  = 0;             // press to switch PC/TV mode, -1 = none
const uint16_t PORT    = 5566;
const uint32_t TIMEOUT_MS = 1000;       // let go of everything if the Pietato goes quiet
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
Preferences prefs;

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
  {"minus", '-', false}, {"equals", '=', false}, {"comma", ',', false}, {"period", '.', false}, {"slash", '/', false},
  {"f1", KEY_F1, false},  {"f2", KEY_F2, false},  {"f3", KEY_F3, false},  {"f4", KEY_F4, false},
  {"f5", KEY_F5, false},  {"f6", KEY_F6, false},  {"f7", KEY_F7, false},  {"f8", KEY_F8, false},
  {"f9", KEY_F9, false},  {"f10", KEY_F10, false}, {"f11", KEY_F11, false}, {"f12", KEY_F12, false},
  {"volumeup", 0x00E9, true},  {"volumedown", 0x00EA, true}, {"mute", 0x00E2, true},
  {"playpause", 0x00CD, true}, {"nexttrack", 0x00B5, true},  {"prevtrack", 0x00B6, true},
  {"back", 0x0224, true},      {"forward", 0x0225, true},
};

struct Key { uint16_t code; bool media; };
struct Keys { uint8_t n; Key key[6]; };  // keys held together

// what's waiting to be done, one after the other: keys tapped, a letter typed, a wait
enum Kind : uint8_t { TAP, LETTER, WAIT };
struct Step { Kind kind; uint16_t value; Keys keys; };
const int QUEUE = 200;
Step queue[QUEUE];
int queueAt = 0, queued = 0;
bool tapping = false;                    // queue[queueAt] is down now
uint32_t stepAt = 0;                     // when to let it go, or to go on

// what's held and moving, as the Pietato last said
Keys held = {0, {}};
uint8_t buttons = 0;
float motion[4] = {0, 0, 0, 0};          // cursor x, y (pixels/second), wheel up, right (notches/second)
float rest[4] = {0, 0, 0, 0};            // what's too small to send yet

bool haveHand = false, paused = false, seqValid = false;   // the Pietato that has it
IPAddress handIP;
uint16_t handPort = 0;
char handName[33] = "";
uint32_t sid = 0, lastSeq = 0, lastRx = 0, lastDone = 0;

uint8_t mode = 0;                        // 0 = PC, 1 = TV: the Pietato's, kept here for next time
char boardName[33] = "";                 // the name it's been given from a Pietato
char boardId[16] = "";
uint32_t bootPresses = 0;
volatile uint8_t leds = 0;               // the keyboard's lights, as the computer sets them (2 = Caps Lock)
uint32_t wakeAt = 0;

// --------------------------------------------------------------------- keys

bool lookupKey(const char *name, size_t len, uint16_t &code, bool &media) {
  if (len == 1 && isalnum((unsigned char)name[0])) {
    code = tolower((unsigned char)name[0]);
    media = false;
    return true;
  }
  for (const KeyName &k : KEYS) {
    if (strlen(k.name) == len && !strncmp(k.name, name, len)) {
      code = k.code;
      media = k.media;
      return true;
    }
  }
  return false;
}

void addKey(Keys &keys, const char *name, size_t len) {
  if (keys.n < 6 && lookupKey(name, len, keys.key[keys.n].code, keys.key[keys.n].media)) keys.n++;
}

void keyDown(const Key &k) { if (k.media) Media.press(k.code); else Keyboard.press(k.code); }
void keyUp(const Key &k) { if (k.media) Media.release(); else Keyboard.release(k.code); }

bool has(const Keys &keys, const Key &k) {
  for (int i = 0; i < keys.n; i++) {
    if (keys.key[i].code == k.code && keys.key[i].media == k.media) return true;
  }
  return false;
}

void hold(uint8_t nowButtons, const Keys &nowKeys) {
  const uint8_t bits[3] = {MOUSE_LEFT, MOUSE_RIGHT, MOUSE_MIDDLE};
  for (int i = 0; i < 3; i++) {
    if ((nowButtons ^ buttons) & bits[i]) {
      if (nowButtons & bits[i]) Mouse.press(bits[i]); else Mouse.release(bits[i]);
    }
  }
  buttons = nowButtons;
  for (int i = held.n - 1; i >= 0; i--) if (!has(nowKeys, held.key[i])) keyUp(held.key[i]);
  for (int i = 0; i < nowKeys.n; i++) if (!has(held, nowKeys.key[i])) keyDown(nowKeys.key[i]);
  held = nowKeys;
}

// ------------------------------------------------------- what's done just once

bool room(int n) { return queued + n <= QUEUE; }

void addStep(Kind kind, uint16_t value, const Keys &keys) {
  queue[(queueAt + queued) % QUEUE] = {kind, value, keys};
  queued++;
}

void nextStep() {
  queueAt = (queueAt + 1) % QUEUE;
  queued--;
}

void endTap() {
  if (!tapping) return;
  Step &s = queue[queueAt];
  if (s.kind == LETTER) Keyboard.release(s.value);
  else for (int i = s.keys.n - 1; i >= 0; i--) if (!has(held, s.keys.key[i])) keyUp(s.keys.key[i]);
  tapping = false;
  nextStep();
}

void typeOn(uint32_t now) {
  if (!queued || (int32_t)(now - stepAt) < 0) return;
  if (tapping) {
    endTap();
    stepAt = now + (mode ? 25 : 10);     // a TV wants its keys slower
    return;
  }
  Step &s = queue[queueAt];
  if (s.kind == WAIT) {
    stepAt = now + s.value;
    nextStep();
    return;
  }
  if (s.kind == LETTER) Keyboard.press(s.value);
  else for (int i = 0; i < s.keys.n; i++) keyDown(s.keys.key[i]);
  tapping = true;
  stepAt = now + (s.kind == TAP || mode ? 40 : 12);
}

void letGo() {
  const Keys none = {0, {}};
  hold(0, none);
  endTap();
  queued = 0;
  for (int i = 0; i < 4; i++) motion[i] = 0;
}

// ------------------------------------------------------------------- motion

int8_t takeInt(float &acc) {
  int v = (int)acc;                      // toward zero; the rest stays for next time
  if (v > 127) v = 127;
  if (v < -127) v = -127;
  acc -= v;
  return (int8_t)v;
}

void move(float dt) {
  int8_t out[4];
  bool any = false;
  for (int i = 0; i < 4; i++) {
    if (motion[i] == 0) rest[i] = 0; else rest[i] += motion[i] * dt;
    out[i] = takeInt(rest[i]);
    any = any || out[i];
  }
  if (any) Mouse.move(out[0], out[1], out[2], out[3]);
}

// --------------------------------------------------------- tiny JSON reading
// The Pietato sends compact JSON like
//   {"t":"h","v":2,"sid":12,"seq":5,"n":"Den","m":"pc","p":0,"s":[120.5,0,0,0],"b":1,"k":["alt","left"],
//    "e":[[7,"k","ctrl+c"],[8,"x","68656c6c6f"],[9,"w",400]]}

const char *after(const char *s, const char *key) {
  char pat[12];
  snprintf(pat, sizeof(pat), "\"%s\":", key);
  const char *p = strstr(s, pat);
  return p ? p + strlen(pat) : nullptr;
}

bool getStr(const char *s, const char *key, char *out, size_t n) {
  const char *p = after(s, key);
  if (!p || *p != '"') return false;
  p++;
  size_t i = 0;
  while (*p && *p != '"' && i < n - 1) {
    const char c = *p++;
    out[i++] = c == '\\' || (unsigned char)c < ' ' ? '_' : c;
  }
  if ((*p & 0xC0) == 0x80) {             // cut in the middle of a letter: that letter goes too
    while (i && (out[i - 1] & 0xC0) == 0x80) i--;
    if (i) i--;
  }
  out[i] = 0;
  return true;
}

uint32_t getUint(const char *s, const char *key) {
  const char *p = after(s, key);
  return p ? strtoul(p, nullptr, 10) : 0;
}

int hexValue(char c) {
  return c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : -1;
}

// The numbered things to do that are new. What there's no room for yet isn't taken: it's sent again.
void doEvents(const char *s) {
  const char *p = after(s, "e");
  if (!p || *p != '[') return;
  p++;
  while (*p == '[') {
    char *q;
    const uint32_t n = strtoul(p + 1, &q, 10);
    if (q[0] != ',' || q[1] != '"' || !q[2] || q[3] != '"' || q[4] != ',') return;
    const char kind = q[2];
    const char *value = q + 5, *end;
    if (*value == '"') {
      value++;
      end = strchr(value, '"');
      if (!end) return;
      p = end + 1;
    } else {
      end = value;
      while (*end && *end != ']') end++;
      p = end;
    }
    if (n > lastDone) {
      Keys keys = {0, {}};
      if (kind == 'x') {                 // letters, as their bytes in hex
        if (!room((end - value) / 2)) return;
        for (const char *h = value; h + 1 < end; h += 2) {
          const int c = hexValue(h[0]) * 16 + hexValue(h[1]);
          if (c == '\n' || c == '\t' || (c >= ' ' && c < 127)) addStep(LETTER, c, keys);
        }
      } else {
        if (!room(1)) return;
        if (kind == 'k') {               // keys together: "ctrl+c"
          for (const char *a = value; a < end;) {
            const char *b = a;
            while (b < end && *b != '+') b++;
            addKey(keys, a, b - a);
            a = b + 1;
          }
          if (keys.n) addStep(TAP, 0, keys);
        } else if (kind == 'w') {
          addStep(WAIT, constrain((int)strtol(value, nullptr, 10), 0, 10000), keys);
        }
      }
      lastDone = n;
    }
    if (*p != ']') return;
    p++;
    if (*p == ',') p++;
  }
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

// how it's getting on with what it's plugged into
const char *usbState() { return !tud_mounted() ? "off" : tud_suspended() ? "asleep" : "ok"; }

void sendMsg(const char *msg, int n, IPAddress ip, uint16_t port) {
  udp.beginPacket(ip, port);
  udp.write((const uint8_t *)msg, n);
  udp.endPacket();
}

void sendHere(IPAddress ip, uint16_t port, uint32_t ts) {
  char msg[360];
  const char *name = boardName[0] ? boardName : NAME[0] ? NAME : mode ? "TV" : "Computer";
  const int n = snprintf(msg, sizeof(msg),
      "{\"t\":\"here\",\"v\":2,\"id\":\"%s\",\"kind\":\"esp32\",\"name\":\"%.32s\",\"mode\":\"%s\",\"usb\":\"%s\","
      "\"caps\":%d,\"btn\":%lu,\"busy\":\"%s\",\"ts\":%lu}",
      boardId, name, mode ? "tv" : "pc", usbState(), leds & 2 ? 1 : 0, (unsigned long)bootPresses,
      haveHand && ip != handIP ? handName : "", (unsigned long)ts);
  if (n < (int)sizeof(msg)) sendMsg(msg, n, ip, port);
}

void drop(const char *why) {
  letGo();
  haveHand = false;
  paused = false;
  Serial.println(why);
}

void keepMode(uint8_t m) {
  if (m == mode) return;
  mode = m;
  prefs.putUChar("mode", mode);
  Serial.printf("%s mode\n", mode ? "TV" : "PC");
}

void wakeComputer(uint32_t now) {        // asleep: a key or a click wakes it, as any keyboard's would
  if (tud_suspended() && now - wakeAt > 1000) {
    wakeAt = now;
    tud_remote_wakeup();
  }
}

void handle(const char *msg, IPAddress ip, uint16_t port) {
  char t[8];
  if (!getStr(msg, "t", t, sizeof(t))) return;
  const uint32_t now = millis();
  if (!strcmp(t, "hello")) {
    if (getUint(msg, "v") >= 2) {
      sendHere(ip, port, getUint(msg, "ts"));
    } else {                             // an older Pietato: its own list says what to do
      const char *old = "{\"t\":\"here\",\"name\":\"Update this Pietato first\",\"mode\":\"pc\",\"map\":{}}";
      sendMsg(old, strlen(old), ip, port);
    }
  } else if (!strcmp(t, "h")) {
    const bool other = haveHand && ip != handIP;
    if (other && !getUint(msg, "take")) return;
    const uint32_t s = getUint(msg, "sid"), q = getUint(msg, "seq");
    if (!haveHand || other || port != handPort || s != sid) {
      if (!getStr(msg, "n", handName, sizeof(handName))) handName[0] = 0;
      if (!haveHand || other) Serial.printf("%s connected (%s)\n", handName, ip.toString().c_str());
      letGo();
      if (s != sid) lastDone = 0;
      haveHand = true;
      handIP = ip;
      handPort = port;
      sid = s;
      seqValid = false;
    }
    if (after(msg, "e")) {
      doEvents(msg);
      if (queued) wakeComputer(now);
      char ok[40];
      sendMsg(ok, snprintf(ok, sizeof(ok), "{\"t\":\"ok\",\"e\":%lu}", (unsigned long)lastDone), ip, port);
    }
    if (seqValid && q <= lastSeq) return;   // old or repeated packet
    lastSeq = q;
    seqValid = true;
    lastRx = now;
    paused = getUint(msg, "p") != 0;
    char m[4] = "";
    getStr(msg, "m", m, sizeof(m));
    keepMode(!strcmp(m, "tv"));
    const char *p = after(msg, "s");
    for (int i = 0; i < 4; i++) {
      motion[i] = 0;
      if (p && (*p == '[' || *p == ',')) {
        char *end;
        const float v = strtof(p + 1, &end);
        if (v > -20000 && v < 20000) motion[i] = v;   // (and nothing that isn't a number)
        p = end;
      }
    }
    Keys keys = {0, {}};
    p = after(msg, "k");
    if (p && *p == '[') {
      p++;
      while (*p == '"') {
        const char *end = strchr(p + 1, '"');
        if (!end) break;
        addKey(keys, p + 1, end - p - 1);
        p = end + 1;
        if (*p == ',') p++;
      }
    }
    const uint8_t b = getUint(msg, "b") & (MOUSE_LEFT | MOUSE_RIGHT | MOUSE_MIDDLE);
    if ((b & ~buttons) || keys.n > held.n) wakeComputer(now);
    hold(b, keys);
  } else if (!strcmp(t, "name")) {
    char name[33];
    if (!getStr(msg, "n", name, sizeof(name))) return;
    strcpy(boardName, name);             // ("": back to Computer, or TV)
    prefs.putString("name", boardName);
    Serial.printf("Called \"%s\" now\n", boardName);
    sendHere(ip, port, 0);
  } else if (!strcmp(t, "bye") && haveHand && ip == handIP && getUint(msg, "sid") == sid) {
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

void onKeyboard(void *, esp_event_base_t base, int32_t id, void *data) {
  if (base == ARDUINO_USB_HID_KEYBOARD_EVENTS && id == ARDUINO_USB_HID_KEYBOARD_LED_EVENT) {
    leds = ((arduino_usb_hid_keyboard_event_data_t *)data)->leds;
  }
}

void setup() {
  Serial.begin(115200);
#if ARDUINO_USB_CDC_ON_BOOT
  Serial.setTxTimeoutMs(0);              // never stall the mouse waiting on the serial monitor
#endif
  USB.productName("Pietato Mouse");
  USB.usbAttributes(TUSB_DESC_CONFIG_ATT_SELF_POWERED | TUSB_DESC_CONFIG_ATT_REMOTE_WAKEUP);   // may wake it
  Mouse.begin();
  Keyboard.onEvent(onKeyboard);
  Keyboard.begin();
  Media.begin();
  USB.begin();
  setStatus(20, 0, 0);                   // red: no network yet

  const uint64_t mac = ESP.getEfuseMac();
  snprintf(boardId, sizeof(boardId), "esp-%02x%02x%02x", (int)(mac >> 24 & 255), (int)(mac >> 32 & 255),
           (int)(mac >> 40 & 255));
  prefs.begin("pietatomouse", false);
  mode = prefs.getUChar("mode", 0) ? 1 : 0;
  snprintf(boardName, sizeof(boardName), "%s", prefs.getString("name", "").c_str());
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
  Serial.printf("Pietato Mouse, version 2: UDP port %u, %s mode\n", PORT, mode ? "TV" : "PC");
}

void loop() {
  static char buf[1500];
  while (udp.parsePacket() > 0) {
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

  bool tellNow = false;                  // something the Pietato's screen shows has changed
  if (BOOT_BUTTON >= 0) {                // BOOT button: switch PC/TV mode
    static bool wasDown = false;
    static uint32_t changedAt = 0;
    bool down = digitalRead(BOOT_BUTTON) == LOW;
    if (down != wasDown && now - changedAt > 50) {
      wasDown = down;
      changedAt = now;
      if (down && haveHand) {            // (the Pietato that has it switches, and says so back)
        bootPresses++;
        tellNow = true;
      } else if (down) {
        keepMode(!mode);
      }
    }
  }
  static uint8_t toldLeds = 0;
  static const char *toldUsb = "";
  if (leds != toldLeds || strcmp(usbState(), toldUsb)) {
    toldLeds = leds;
    toldUsb = usbState();
    tellNow = true;
  }
  if (tellNow && haveHand) sendHere(handIP, handPort, 0);
  showStatus();

  if (!tud_suspended()) typeOn(now);
  if (now - lastTick >= 8) {             // ~125 mouse reports a second
    float dt = fminf(0.05f, (now - lastTick) / 1000.0f);
    lastTick = now;
    move(dt);
  }
  delay(1);
}
