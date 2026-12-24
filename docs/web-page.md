# The web page

Open `http://<your Pi's IP address>:5432` on your phone or computer. Anyone on your WiFi
can open it, so if you share your WiFi, give it a password in the page's Settings. On a phone, you can add
it to your home screen (Share, then Add to Home Screen on an iPhone, or Add to Home screen in Chrome's menu)
and it opens like an app.

![The web page: the Pi's screen, with the remote beside it](webui.png)

**Screen** is the Pi's screen in media mode, and it works like the Pi: tap something on it to open it, and swipe
or scroll to move along a list. Back and Home are under it, and the whole remote is behind Remote. Its Hotkey is
the controller's HOME (a game's menu, say), while Home under the screen goes to the home screen. In a game, a
button you hold on the remote (or your keyboard's arrows) stays held till you let go, as on a controller. It's
the same on a camera's picture: hold the d-pad to turn a camera that turns, click it to turn a little, and hold
X or Y to zoom. In Apps > Fish Tank, hold the d-pad to swim your fish, and in Games > Rotten, to walk. In Home >
Intercom, hold A and talk into the Pi's microphone, or X for a voice message. While the Pi is controlling a
computer or a TV ([A computer or a TV](controllers.md#a-computer-or-a-tv)), the remote's buttons are that
computer's or TV's, and Home under the screen lets go of it. For a computer, a Pointer speed slider under the
remote sets how fast its pointer goes. When the Pi has a box to type in, one comes up under the screen too, so
you can type on your phone or computer. With the keyboard open for a computer or a TV it's controlling, what you
type in the box is typed there. Further down, you can set up controllers and pair Bluetooth devices. A Pi with
no screen works the same from here: Screen shows the menus it would have.

When the Pi is at its terminal instead of media mode, Screen on the secure page (below) shows the
terminal. Type the password you sign in to the Pi with, and you can use it from there: click it and
type, or on a phone, type in the box under it. Esc, Tab, Ctrl+C and the arrows are under it too, and
Lock asks for the password again. Changing your Pi password locks it on every page. The plain page
only links to the secure one, so your password and what you type never cross your WiFi as they are.

Beside the screen (under it on a phone), On this computer (or On this phone) has three switches:

- **Play here**: what you pick plays on your phone or computer instead of the Pi. That's your videos
  and music, cartoons, films and radio, and NES, SNES, Game Boy, GBA, Genesis, Master System, Game
  Gear, PlayStation, N64 and DS games. Games play in [EmulatorJS](https://emulatorjs.org), which the
  Pi gets from npm the first time you play that kind of game (about 5 MB). A game's save comes from
  the Pi and goes back to it as you play, so you can carry on on the Pi. Turn Play here on while a
  game's on the Pi, and it moves here; turn it off, and it goes back to the Pi. It carries on from the
  same moment when your browser plays that kind of game with the same emulator as the Pi, and from
  the game's last save when it doesn't (NES, Master System and Game Boy games). While a game plays
  here, the remote (and your keyboard) are its buttons, and Hotkey brings up its save and load. A
  controller connected to your phone or computer works too, on the secure page (below), as browsers
  only let a secure page have one. Plex, Jellyfin, live
  channels, Neo Geo, Neo Geo Pocket, PSP and Dreamcast games, and games in more than one file (a `.cue`)
  still play on the Pi.
- **Sound here**: the Pi's sound plays on your phone or computer instead of the Pi. It's a moment
  behind the picture, and a little further behind after it's cut out, so it doesn't again. On a
  computer, rest the pointer on the switch to see how far behind it is, and how often it's cut out.
- **Mic here**: the bot hears you through your phone's or computer's microphone instead of one
  plugged into the Pi (unless Settings > Bot > Listens is off). Browsers only let a page use your
  microphone over a secure connection, so the Pi has a secure page too:
  `https://<your Pi's IP address>:5443`. The first time, your browser warns you about it, because
  the Pi made its own certificate. Go on to the page from there.

If Sound here or Mic here says to run setup.sh again, run `sudo bash setup.sh` once more. It adds
the sound card they use.

**Library** puts cartoons, films, news, sports, radio or a camera on the Pi, and you can talk to your
bot there, type a message for the bot's voice to read on your other Pietatos, or on just one of them, and hear
what's been said on them ([Intercom](apps.md#intercom)). All it has is listed down its left. On a phone it's a
page of buttons instead: tap one to open it, and Library again to come back to them.

While something plays on the Pi, its name stays at the top of the page with Pause and Stop (above the
bottom bar on a phone), wherever you are. Tap the name for the screen and the rest of its buttons.

**Draw**, in Library, is paper the shape of the Pi's screen. Draw with your finger or the mouse, add
words or a photo, and press Show on the Pi: it stays on the screen until you press B, and it's kept
in `~/Pictures/Drawings`, so you can open it again in Photos. With Live on, it goes to the screen as
you draw. If you've set up a bot, Ask your bot has it say what it sees.

**Fish Tank**, in Library, shows the fish tanks of all your Pietatos at once. Tap one to feed it, or
press Arrange and drag the tanks into a grid, and set the space between your screens. See
[Fish Tank](apps.md#fish-tank).

**LED backlight**, in Library on a Pi with LEDs behind the TV, shows them as they're lit, as a grid or a
strip round the TV. Tap a colour for them, or change how bright they are, which Pietato they follow, the
strip's LEDs and the rest. It lists the ESP32 boards on the network too, on any Pietato that has found one,
with a colour to tap, a brightness slider and effects for music for each, and whether they all pulse to the
same beat or each to its own. See
[LED backlight](apps.md#led-backlight).

**Eyes**, in Library on a Pi that can have Waveshare's DualEye module, shows the eyes as they look now, and how
they look: their mood (the Bot's, or one of their own), colour, style, lids, pupils, blinking and brightness, a
blink or a wink, what each eye shows (itself, the time, the weather, prices, what's playing, a QR code for this
page...), a message, a timer, dancing to the music, one of your pictures (on an eye, across both, or as their
irises), following you with a camera, what they do while the Bot is bored, and each eye turned or mirrored for
however the module sits. See [Eyes](apps.md#eyes).

**Soundboard**, in Library, has the Pi's [Soundboard](apps.md#sequencer): its banks' buttons, laid out as on
a controller, and the sounds on them. Tap a button to hear its sound on your phone or computer. Add sounds (wav,
mp3 or ogg) with the button or by dropping them on the page, record one with your microphone, and rename or
delete them in the list. Drag a sound onto a button or a bank to put it there, or on a phone tap the sound, then
the button. Above the banks is the loop: whether one's playing, and its tempo, length, snapping and click. Under it
is Bounce, with its balls, spin, speed, shape, scale, key, reverb, echo, tone, drone and snapping, and the sound
its balls play. The Pi's Soundboard has each change at once.

**Files** takes files or whole folders dropped on it. Music, videos, pictures, documents and games
each go to their own folder, and settings files like `radio.txt` go to Settings. Each file can
be shown on the Pi's screen, downloaded or deleted. The Computers tab has your other computers' files.

**Settings** has everything the Pi's Settings has, and each app's own: Home Assistant's address and
token, WiFi and its hotspot, Weather's place, the Bot's computer, your stocks and coins, and this page's password.
It's easier than the Pi's keyboard for pasting a token. Passwords and tokens can be put in or taken
off there, but the page never shows them. The home screen's backgrounds are there as little pictures to
pick from.
