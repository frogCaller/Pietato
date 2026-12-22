"""The ESP32 board's sketch (esp32/pietato_mouse), built here with stand-ins for the board (its WiFi, its clock, its
USB) and run: for test_mouse.py and test_mouse_screen.py.

Two ways. board(): on a clock of the test's own, which goes on only as the sketch waits, with a script of what comes
and when (packets, your WiFi there or not, its BOOT button, the computer asleep); what it did comes back, each thing
with its time. Live: as it is on a real board, on this machine's clock and its own network (an address of
127.0.0.x), so a Pietato here finds it and works it as it would a real one; what the computer's told is noted as it
happens."""
import os, shutil, subprocess, threading, time
from paths import SP, ROOT  # noqa: E402

W = SP + "/mouse_board"
os.makedirs(W + "/board", exist_ok=True)
RUN, POPEN = subprocess.run, subprocess.Popen          # (the real ones: media mode's own is a pretend one in a test)
SKETCH = ROOT + "/esp32/pietato_mouse/pietato_mouse.ino"
CAN = shutil.which("g++") is not None                  # (no g++ here: the sketch isn't built)
# the board, as far as the sketch uses it
STUBS = {"Arduino.h": r'''
#pragma once
#include <cctype>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <string>
#include <vector>
extern bool LIVE;                   // on this machine's own clock and network
extern bool HOME_THERE;             // your WiFi's there to join
extern int STATIONS;                // how many are on the board's own network
extern bool BOOT_DOWN;              // its BOOT button's held down
uint32_t millis();
void delay(int ms);
#define NOW_MS millis()
template <typename T> T constrain(T v, T lo, T hi) { return v < lo ? lo : (v > hi ? hi : v); }
#define INPUT_PULLUP 5
#define LOW 0
#define HIGH 1
inline void pinMode(int pin, int how) { printf("PIN %d %d\n", pin, how); }
inline int digitalRead(int pin) { return BOOT_DOWN ? LOW : HIGH; }
// the board's software's version, as its own esp_arduino_version.h says it
#define ESP_ARDUINO_VERSION_MAJOR CORE_MAJOR
#define ESP_ARDUINO_VERSION_MINOR CORE_MINOR
#define ESP_ARDUINO_VERSION_PATCH CORE_PATCH
#define ESP_ARDUINO_VERSION_VAL(major, minor, patch) ((major << 16) | (minor << 8) | (patch))
#define ESP_ARDUINO_VERSION \
  ESP_ARDUINO_VERSION_VAL(ESP_ARDUINO_VERSION_MAJOR, ESP_ARDUINO_VERSION_MINOR, ESP_ARDUINO_VERSION_PATCH)
#define ARDUINO_USB_CDC_ON_BOOT 1
inline void led(int pin, int r, int g, int b) { printf("L %u %d %d %d %d\n", NOW_MS, pin, r, g, b); }
#if ESP_ARDUINO_VERSION >= ESP_ARDUINO_VERSION_VAL(3, 0, 5)   // (from 3.0.5 on: its LED lit by this name, the old one
inline void rgbLedWrite(uint8_t pin, uint8_t r, uint8_t g, uint8_t b) { led(pin, r, g, b); }
[[deprecated("Use rgbLedWrite() instead.")]]                  //  still there, but not to be used)
inline void neopixelWrite(uint8_t pin, uint8_t r, uint8_t g, uint8_t b) { printf("OLD\n"); }
#else                                                         // (before: by this one alone)
inline void neopixelWrite(uint8_t pin, uint8_t r, uint8_t g, uint8_t b) { led(pin, r, g, b); }
#endif
struct String {                     // (just what the sketch asks of one)
  std::string s;
  String(const char *c = "") : s(c) {}
  const char *c_str() const { return s.c_str(); }
  size_t length() const { return s.size(); }
};
struct SerialClass {                // (the Serial Monitor: each line it's sent noted)
  void begin(unsigned long speed) { ::printf("SB %lu\n", speed); }
  void setTxTimeoutMs(uint32_t ms) { ::printf("ST %u\n", ms); }
  void println(const char *s) { ::printf("# %u %s\n", NOW_MS, s); }
  void printf(const char *f, ...) __attribute__((format(printf, 2, 3))) {
    char line[400];
    va_list a; va_start(a, f); vsnprintf(line, sizeof line, f, a); va_end(a);
    size_t n = strlen(line);
    if (n && line[n - 1] == '\n') line[n - 1] = 0;
    ::printf("# %u %s\n", NOW_MS, line);
  }
};
extern SerialClass Serial;
struct EspClass { uint64_t getEfuseMac() { return 0x563412efcdabULL; } };
extern EspClass ESP;
typedef const char *esp_event_base_t;
typedef void (*esp_event_handler_t)(void *, esp_event_base_t, int32_t, void *);
''', "WiFi.h": r'''
#pragma once
#include "Arduino.h"
struct IPAddress {
  uint8_t b[4];
  IPAddress() : b{0, 0, 0, 0} {}
  IPAddress(uint8_t a, uint8_t c, uint8_t d, uint8_t e) : b{a, c, d, e} {}
  uint8_t operator[](int i) const { return b[i]; }
  bool operator==(const IPAddress &o) const { return !memcmp(b, o.b, 4); }
  bool operator!=(const IPAddress &o) const { return memcmp(b, o.b, 4) != 0; }
  std::string toString() const { char s[20]; snprintf(s, sizeof s, "%d.%d.%d.%d", b[0], b[1], b[2], b[3]); return s; }
};
enum { WIFI_OFF = 0, WIFI_STA = 1, WIFI_AP = 2, WIFI_AP_STA = 3 };
enum { WL_CONNECTED = 3, WL_DISCONNECTED = 6 };
struct WiFiClass {
  int now_mode = WIFI_OFF;
  bool asked = false;
  void mode(int m) { now_mode = m; if (!(m & WIFI_STA)) asked = false; printf("M %u %d\n", NOW_MS, m); }
  bool softAP(const char *name, const char *pass) {
    now_mode |= WIFI_AP;
    printf("A %u %s|%s\n", NOW_MS, name, pass);
    return true;
  }
  bool softAPdisconnect(bool off) { if (off) now_mode &= ~WIFI_AP; printf("AOFF %u %d\n", NOW_MS, off); return true; }
  int softAPgetStationNum() { return STATIONS; }
  void begin(const char *name, const char *pass) {
    now_mode |= WIFI_STA; asked = true;
    printf("W %u %s|%s\n", NOW_MS, name, pass);
  }
  bool disconnect(bool off = false) {
    asked = false;
    if (off) now_mode &= ~WIFI_STA;
    printf("D %u %d\n", NOW_MS, off);
    return true;
  }
  void setSleep(bool on) { printf("SLEEP %u %d\n", NOW_MS, on); }
  int status() { return HOME_THERE && asked && (now_mode & WIFI_STA) ? WL_CONNECTED : WL_DISCONNECTED; }
  IPAddress softAPIP() { return IPAddress(192, 168, 4, 1); }
  IPAddress localIP() { return IPAddress(10, 0, 0, 77); }
};
extern WiFiClass WiFi;
''', "WiFiUdp.h": r'''
#pragma once
#include "WiFi.h"
struct Packet { IPAddress from; uint16_t port; std::vector<uint8_t> data; };
extern std::deque<Packet> INBOX;
void net_open(uint16_t port);       // (live: a socket of this machine's)
void net_take();
void net_send(IPAddress to, uint16_t port, const std::vector<uint8_t> &data);
struct WiFiUDP {
  Packet cur; IPAddress to; uint16_t port = 0; std::vector<uint8_t> out; int begun = 0;
  int begin(uint16_t p) { if (LIVE) net_open(p); begun = p; printf("B %u %d\n", NOW_MS, p); return 1; }
  int parsePacket() {
    if (LIVE) net_take();
    if (!begun || INBOX.empty()) return 0;
    cur = INBOX.front(); INBOX.pop_front();
    return (int)cur.data.size();
  }
  int read(uint8_t *buf, size_t n) {
    size_t k = cur.data.size() < n ? cur.data.size() : n;
    memcpy(buf, cur.data.data(), k);
    return (int)k;
  }
  IPAddress remoteIP() { return cur.from; }
  uint16_t remotePort() { return cur.port; }
  int beginPacket(IPAddress ip, uint16_t p) { to = ip; port = p; out.clear(); return 1; }
  size_t write(const uint8_t *buf, size_t n) { out.insert(out.end(), buf, buf + n); return n; }
  int endPacket() {
    if (LIVE) { net_send(to, port, out); return 1; }
    printf("S %u %s %d ", NOW_MS, to.toString().c_str(), port);
    for (uint8_t c : out) printf("%02x", c);
    printf("\n");
    return 1;
  }
};
''', "Preferences.h": r'''
#pragma once
#include "Arduino.h"
struct Preferences {                // (what it keeps through a power cut: a file here, KEPT says which)
  bool begin(const char *name, bool readOnly = false) { printf("PB %s %d\n", name, readOnly); return true; }
  static std::string file(const char *key) {
    const char *path = getenv("KEPT");
    return path ? std::string(path) + "." + key : "";
  }
  static std::string kept(const char *key, const char *fallback) {
    const std::string path = file(key);
    FILE *f = path.empty() ? nullptr : fopen(path.c_str(), "rb");
    if (!f) return fallback;
    char s[200];
    const size_t n = fread(s, 1, sizeof s, f);
    fclose(f);
    return std::string(s, n);
  }
  static void keep(const char *key, const std::string &v) {
    printf("K %u %s %s\n", NOW_MS, key, v.c_str());
    const std::string path = file(key);
    FILE *f = path.empty() ? nullptr : fopen(path.c_str(), "wb");
    if (f) { fwrite(v.data(), 1, v.size(), f); fclose(f); }
  }
  uint8_t getUChar(const char *key, uint8_t fallback = 0) {
    const std::string v = kept(key, "");
    return v.empty() ? fallback : (uint8_t)atoi(v.c_str());
  }
  size_t putUChar(const char *key, uint8_t v) { keep(key, std::to_string((unsigned)v)); return 1; }
  String getString(const char *key, const char *fallback = "") { return String(kept(key, fallback).c_str()); }
  size_t putString(const char *key, const char *v) { keep(key, v); return strlen(v); }
};
''', "USB.h": r'''
#pragma once
#include "Arduino.h"
struct USBClass {
  bool productName(const char *name) { printf("USBNAME %s\n", name); return true; }
  bool usbAttributes(uint8_t a) { printf("ATT %d\n", a); return true; }
  bool begin() { printf("USB %u\n", NOW_MS); return true; }
};
extern USBClass USB;
''', "tusb.h": r'''
#pragma once
#include "Arduino.h"
#define TUSB_DESC_CONFIG_ATT_REMOTE_WAKEUP 0x20
#define TUSB_DESC_CONFIG_ATT_SELF_POWERED 0x40
extern bool MOUNTED, SUSPENDED;     // the computer has seen it; and is asleep
inline bool tud_mounted() { return MOUNTED; }
inline bool tud_suspended() { return SUSPENDED; }
inline bool tud_remote_wakeup() { printf("WAKE %u\n", NOW_MS); return true; }
''', "USBHIDMouse.h": r'''
#pragma once
#include "Arduino.h"
#define MOUSE_LEFT 0x01
#define MOUSE_RIGHT 0x02
#define MOUSE_MIDDLE 0x04
struct USBHIDMouse {
  void begin() { printf("MB\n"); }
  void move(int8_t x, int8_t y, int8_t wheel = 0, int8_t pan = 0) {
    printf("MV %u %d %d %d %d\n", NOW_MS, x, y, wheel, pan);
  }
  void press(uint8_t b = MOUSE_LEFT) { printf("MP %u %d\n", NOW_MS, b); }
  void release(uint8_t b = MOUSE_LEFT) { printf("MR %u %d\n", NOW_MS, b); }
};
''', "USBHIDKeyboard.h": r'''
#pragma once
#include "Arduino.h"
#define KEY_LEFT_CTRL 0x80
#define KEY_LEFT_SHIFT 0x81
#define KEY_LEFT_ALT 0x82
#define KEY_LEFT_GUI 0x83
#define KEY_UP_ARROW 0xDA
#define KEY_DOWN_ARROW 0xD9
#define KEY_LEFT_ARROW 0xD8
#define KEY_RIGHT_ARROW 0xD7
#define KEY_BACKSPACE 0xB2
#define KEY_TAB 0xB3
#define KEY_RETURN 0xB0
#define KEY_ESC 0xB1
#define KEY_INSERT 0xD1
#define KEY_DELETE 0xD4
#define KEY_PAGE_UP 0xD3
#define KEY_PAGE_DOWN 0xD6
#define KEY_HOME 0xD2
#define KEY_END 0xD5
#define KEY_F1 0xC2
#define KEY_F2 0xC3
#define KEY_F3 0xC4
#define KEY_F4 0xC5
#define KEY_F5 0xC6
#define KEY_F6 0xC7
#define KEY_F7 0xC8
#define KEY_F8 0xC9
#define KEY_F9 0xCA
#define KEY_F10 0xCB
#define KEY_F11 0xCC
#define KEY_F12 0xCD
#define KEY_PRINT_SCREEN 0xCE
extern const char *ARDUINO_USB_HID_KEYBOARD_EVENTS;
enum { ARDUINO_USB_HID_KEYBOARD_ANY_EVENT = -1, ARDUINO_USB_HID_KEYBOARD_LED_EVENT = 0 };
typedef struct { uint8_t leds; } arduino_usb_hid_keyboard_event_data_t;
extern esp_event_handler_t LEDS_TO;
struct USBHIDKeyboard {
  void onEvent(esp_event_handler_t fn) { LEDS_TO = fn; }
  void begin() { printf("KB\n"); }
  size_t press(uint8_t k) { printf("KP %u %d\n", NOW_MS, k); return 1; }
  size_t release(uint8_t k) { printf("KR %u %d\n", NOW_MS, k); return 1; }
};
''', "USBHIDConsumerControl.h": r'''
#pragma once
#include "Arduino.h"
struct USBHIDConsumerControl {
  void begin() { printf("CB\n"); }
  size_t press(uint16_t k) { printf("CP %u %d\n", NOW_MS, k); return 1; }
  size_t release() { printf("CR %u\n", NOW_MS); return 1; }
};
'''}
for _name, _text in STUBS.items():
    open(f"{W}/board/{_name}", "w").write(_text)
# the test's word with it, a line at a time: "t MS" (its loop, till then), "p ADDRESS PORT HEX" (a packet for it),
# "wifi 0|1" (your WiFi's there to join, or not), "sta N" (how many are on its own network), "boot 0|1" (its button),
# "usb MOUNTED ASLEEP" (the computer), "leds N" (its keyboard's lights, as the computer sets them)
open(W + "/main.cpp", "w").write(r'''
#include "Arduino.h"
#include "WiFi.h"
#include "WiFiUdp.h"
#include "USB.h"
#include "USBHIDKeyboard.h"
#include "tusb.h"
#include <arpa/inet.h>
#include <fcntl.h>
#include <poll.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>
static uint32_t CLOCK = 0; bool LIVE = false, HOME_THERE = false, BOOT_DOWN = false; int STATIONS = 0;
bool MOUNTED = true, SUSPENDED = false;
WiFiClass WiFi; std::deque<Packet> INBOX; SerialClass Serial; USBClass USB; EspClass ESP;
const char *ARDUINO_USB_HID_KEYBOARD_EVENTS = "keyboard"; esp_event_handler_t LEDS_TO = nullptr;
static int SOCK = -1;
uint32_t millis() {
  if (!LIVE) return CLOCK;
  struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t);
  return (uint32_t)(t.tv_sec * 1000ull + t.tv_nsec / 1000000);
}
void delay(int ms) { if (LIVE) usleep(ms * 1000); else CLOCK += ms; }
void net_open(uint16_t port) {
  if (SOCK >= 0) return;
  SOCK = socket(AF_INET, SOCK_DGRAM, 0);
  struct sockaddr_in a; memset(&a, 0, sizeof a);
  a.sin_family = AF_INET; a.sin_port = htons((uint16_t)atoi(getenv("LIVE_PORT")));
  inet_pton(AF_INET, getenv("LIVE_ADDR"), &a.sin_addr);
  if (bind(SOCK, (struct sockaddr *)&a, sizeof a)) { printf("NOPORT\n"); exit(3); }
  fcntl(SOCK, F_SETFL, O_NONBLOCK);
}
void net_take() {
  static uint8_t buf[4096];
  struct sockaddr_in a; socklen_t len = sizeof a;
  ssize_t n;
  while (SOCK >= 0 && (n = recvfrom(SOCK, buf, sizeof buf, 0, (struct sockaddr *)&a, &len)) >= 0) {
    Packet p; memcpy(p.from.b, &a.sin_addr, 4); p.port = ntohs(a.sin_port); p.data.assign(buf, buf + n);
    INBOX.push_back(p);
  }
}
void net_send(IPAddress to, uint16_t port, const std::vector<uint8_t> &data) {
  struct sockaddr_in a; memset(&a, 0, sizeof a);
  a.sin_family = AF_INET; a.sin_port = htons(port); memcpy(&a.sin_addr, to.b, 4);
  sendto(SOCK, data.data(), data.size(), 0, (struct sockaddr *)&a, sizeof a);
}
#include "sketch.cpp"
static char line[20000], hex[19000];
static void told() {
  unsigned t; int a, b, c, d, port, on;
  if (sscanf(line, "t %u", &t) == 1) { while (!LIVE && CLOCK < t) loop(); }
  else if (sscanf(line, "wifi %d", &on) == 1) HOME_THERE = on;
  else if (sscanf(line, "sta %d", &on) == 1) STATIONS = on;
  else if (sscanf(line, "boot %d", &on) == 1) BOOT_DOWN = on;
  else if (sscanf(line, "usb %d %d", &a, &b) == 2) { MOUNTED = a; SUSPENDED = b; }
  else if (sscanf(line, "leds %d", &on) == 1 && LEDS_TO) {
    arduino_usb_hid_keyboard_event_data_t e = {(uint8_t)on};
    LEDS_TO(nullptr, ARDUINO_USB_HID_KEYBOARD_EVENTS, ARDUINO_USB_HID_KEYBOARD_LED_EVENT, &e);
  }
  else if (sscanf(line, "p %d.%d.%d.%d %d %18999s", &a, &b, &c, &d, &port, hex) == 6) {
    Packet p; p.from = IPAddress(a, b, c, d); p.port = (uint16_t)port;
    for (size_t i = 0; i + 1 < strlen(hex); i += 2) {
      unsigned v;
      sscanf(hex + i, "%2x", &v);
      p.data.push_back((uint8_t)v);
    }
    INBOX.push_back(p);
  }
}
int main() {
  LIVE = getenv("LIVE_ADDR") != nullptr;
  if (LIVE) setvbuf(stdout, nullptr, _IOLBF, 0);
  setup();
  while (LIVE) {                    // (till whoever began it closes its end)
    loop();
    struct pollfd in = {0, POLLIN, 0};
    while (poll(&in, 1, 0) > 0) {
      size_t n = 0;
      char c = 0;
      while (n < sizeof line - 1 && read(0, &c, 1) == 1 && c != '\n') line[n++] = c;
      if (c != '\n') return 0;
      line[n] = 0;
      told();
    }
  }
  while (fgets(line, sizeof line, stdin)) told();
  return 0;
}
''')
SET = {"home": ('const char HOME_SSID[] = "";', 'const char HOME_SSID[] = "{}";'),
       "home_pass": ('const char HOME_PASS[] = "";', 'const char HOME_PASS[] = "{}";'),
       "own_pass": ('const char AP_PASS[]   = "";', 'const char AP_PASS[]   = "{}";'),
       "always": ('const bool AP_ALWAYS   = false;', 'const bool AP_ALWAYS   = {};'),
       "name": ('const char NAME[]      = "";', 'const char NAME[]      = "{}";'),
       "led": ('const int STATUS_LED   = 14;', 'const int STATUS_LED   = {};'),
       "boot": ('const int BOOT_BUTTON  = 0;', 'const int BOOT_BUTTON  = {};')}
CHECKED = ["-fsanitize=address,undefined", "-fno-sanitize-recover=all"]   # (a write past the end of anything: it stops)
BUILT = {"checked": None, "said": ""}
RUNS = []                              # how each run of it ended


def build(prog, core="3,3,12", sketch=None, **given):
    """The sketch, built for the stand-in board with these of its settings filled in (core: the version of the board's
    software): the program, or None (BUILT["said"]: what the compiler said). A warning's an error; and built so that a
    write past the end of anything stops it, where this machine's compiler can."""
    src = open(sketch or SKETCH).read()
    for was, now in [(SET[k][0], SET[k][1].format(v)) for k, v in given.items()]:
        assert src.count(was) == 1, was
        src = src.replace(was, now)
    open(W + "/sketch.cpp", "w").write(src)
    out = f"{W}/{prog}"
    major, minor, patch = core.split(",")
    cmd = ["g++", "-std=c++17", "-O1", "-g", "-Wall", "-Werror", "-Wno-unused", "-I", W + "/board",
           f"-DCORE_MAJOR={major}", f"-DCORE_MINOR={minor}", f"-DCORE_PATCH={patch}", "-o", out, W + "/main.cpp"]
    if BUILT["checked"] is None:       # (is there what it takes to build it checked? A program of nothing says)
        open(W + "/nothing.cpp", "w").write("int main() { return 0; }\n")
        BUILT["checked"] = RUN(["g++", "-o", W + "/nothing", W + "/nothing.cpp"] + CHECKED,
                               capture_output=True, text=True).returncode == 0
    r = RUN(cmd + (CHECKED if BUILT["checked"] else []), capture_output=True, text=True)
    BUILT["said"] = r.stderr
    return out if r.returncode == 0 else None


NOTED = ("M", "A", "AOFF", "W", "D", "B", "S", "L", "#", "K", "MV", "MP", "MR", "KP", "KR", "CP", "CR", "SLEEP",
         "USBNAME", "ATT", "PIN", "PB", "OLD", "WAKE")


def noted(line):
    """A line of what it did: (what kind of thing, the rest: numbers where they are)."""
    w = line.split()
    if not w or w[0] not in NOTED:
        return None, None
    if w[0] == "S":
        return "S", (int(w[1]), w[2], int(w[3]), bytes.fromhex(w[4]))
    if w[0] in ("#", "A", "W"):
        rest = line.split(None, 2)
        return w[0], (int(w[1]), rest[2] if len(rest) > 2 else "")
    if w[0] == "K":
        rest = line.split(None, 3)
        return "K", (int(w[1]), w[2], rest[3] if len(rest) > 3 else "")
    if w[0] == "USBNAME":
        return "USBNAME", line.split(None, 1)[1]
    if w[0] in ("PB", "OLD"):
        return w[0], tuple(w[1:])
    return w[0], tuple(int(x) for x in w[1:])


def surroundings(kept=None, **more):
    env = dict(os.environ, ASAN_OPTIONS="detect_leaks=0", **more)
    env.pop("KEPT", None)
    if kept:
        env["KEPT"] = kept
    return env


def board(prog, script, kept=None):
    """Its loop, run through what the test says: {what kind of thing it did: [each, as numbers where they are]}.
    M mode, A its own network up, AOFF off, W your WiFi asked for, D that given up, B its UDP begun, S a packet
    sent (when, to, port, its bytes), L its LED (when, pin, r, g, b), # the Serial Monitor (when, the line), K kept
    (when, name, what), MV MP MR the mouse, KP KR the keyboard, CP CR the volume and music keys, WAKE the computer
    woken."""
    r = RUN([prog], input="\n".join(script) + "\n", capture_output=True, encoding="utf-8", errors="replace",
            timeout=120, env=surroundings(kept))
    RUNS.append((r.returncode, r.stderr[-600:]))
    out = {k: [] for k in NOTED}
    for line in r.stdout.splitlines():
        kind, what = noted(line)
        if kind:
            out[kind].append(what)
    return out


def packet_for(data, addr="10.0.0.5", port=40000):
    """A line of board()'s script: a packet for it, now."""
    return f"p {addr} {port} {data.hex()}"


def moved(got, after=-1, till=1 << 40):
    """How far the mouse went in all, and its wheel: (across, down, the wheel's notches, sideways)."""
    return tuple(sum(m[k] for m in got["MV"] if after < m[0] <= till) for k in (1, 2, 3, 4))


SHIFTED = {0xB0: "\n", 0xB2: "\b", 0xB3: "\t"}


def typed(got, after=-1):
    """What a computer has had typed on it: letters as they are, \\n for Enter, \\b for Backspace, and any other key
    (or keys together) in <>, as Alt and Left are <alt+left>, and Win by itself <win>."""
    names = {0x80: "ctrl", 0x81: "shift", 0x82: "alt", 0x83: "win", 0xDA: "up", 0xD9: "down", 0xD8: "left",
             0xD7: "right", 0xB1: "esc", 0xD4: "delete", 0xD2: "home", 0xD5: "end", 0xD3: "pageup", 0xD6: "pagedown"}
    names.update({0xC2 + n: f"f{n + 1}" for n in range(12)})
    out, down, win = "", [], False                     # (win: held, and nothing pressed with it yet)
    events = sorted([(t, "+", i, k) for i, (t, k) in enumerate(got["KP"])]
                    + [(t, "-", i, k) for i, (t, k) in enumerate(got["KR"])], key=lambda x: (x[0], x[1] == "+", x[2]))
    for t, way, _, k in events:
        if way == "-":
            down = [d for d in down if d != k]
            if k == 0x83 and win and t > after:
                out += "<win>"
            win = win and k != 0x83
            continue
        withs = [d for d in down if 0x80 <= d <= 0x83]
        down.append(k)
        win = k == 0x83 and not withs
        if t <= after or 0x80 <= k <= 0x83:            # (Ctrl, Shift, Alt and Win say nothing till a key's with them)
            continue
        name = SHIFTED.get(k) or names.get(k) or chr(k)
        if len(name) > 1 or withs:
            word = {"\n": "enter", "\b": "backspace", "\t": "tab"}.get(name, name)
            name = "<" + "+".join([names[d] for d in withs] + [word]) + ">"
        out += name
    return out


class Live:
    """The sketch running, as on a board: at an address of this machine's own network (127.0.0.x), on a port."""

    def __init__(self, prog, addr, port, kept=None):
        self.addr, self.port, self.log, self.lock = addr, port, {k: [] for k in NOTED}, threading.Lock()
        self.p = POPEN([prog], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                       encoding="utf-8", errors="replace", bufsize=1,
                       env=surroundings(kept, LIVE_ADDR=addr, LIVE_PORT=str(port)))
        threading.Thread(target=self.read, daemon=True).start()
        self.tell("wifi 1")

    def read(self):
        for line in self.p.stdout:
            kind, what = noted(line.rstrip("\n"))
            if kind:
                with self.lock:
                    self.log[kind].append(what)

    def tell(self, line):
        self.p.stdin.write(line + "\n")
        self.p.stdin.flush()

    def boot(self):
        """Its BOOT button, pressed."""
        self.tell("boot 1")
        time.sleep(0.12)
        self.tell("boot 0")
        time.sleep(0.08)

    def did(self, since=None):
        """What it's done (since: mark()'s, from then on)."""
        with self.lock:
            return {k: list(v[(since or {}).get(k, 0):]) for k, v in self.log.items()}

    def mark(self):
        with self.lock:
            return {k: len(v) for k, v in self.log.items()}

    def typed(self, since=None):
        return typed(self.did(since))

    def held(self):
        """What the computer has held down now: ({the mouse's buttons}, {keys})."""
        got = self.did()
        clicks, keys = set(), set()
        for on, off, now in (("MP", "MR", clicks), ("KP", "KR", keys)):
            for k in {x[1] for x in got[on]}:
                if sum(x[1] == k for x in got[on]) > sum(x[1] == k for x in got[off]):
                    now.add(k)
        return clicks, keys

    def stop(self):
        """It ends as it should: 0 (a write past the end of anything: not)."""
        try:
            self.p.stdin.close()
        except OSError:
            pass
        try:
            code = self.p.wait(10)
        except subprocess.TimeoutExpired:
            self.p.kill()
            code = self.p.wait(10)
        RUNS.append((code, ""))
        return code
