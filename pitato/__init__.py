"""Pietato: game controller buttons as keys, plus a media mode. pitato.py starts it.

  theme.py          colours (the pages dark or light), fonts and the accent
  config.py         the static folder, settings files, saved settings
  util.py           small helpers: files, kinds of file, text, numbers
  asyou.py          what the players and games run as: you, not root (setpriv's no new privileges too)
  lengths.py        how long songs and videos are: their own headers, else ffprobe
  net.py            machines on your network: addresses, requests
  system.py         this Pi's numbers, and WiFi
  gpicase.py        the GPi Case it's in (the 2W, or the GPi Case 2), and the GPi Case 2's dock
  handheld.py       an RK3326 handheld on dArkOS (the R36S...), told by its device tree: its own gamepad,
                    battery and temperatures, and WiFi through a USB dongle
  bluetooth.py      Bluetooth: finding, pairing and connecting devices (BlueZ)
  screen.py         the screen, the framebuffer, sound outputs (Bluetooth headphones too), a TV or
                    monitor's resolution, and a screen on its side (the picture turned)
  fine.py           the menus drawn in finer detail on a big screen (a 4K TV): Image and ImageDraw for it; and
                    the menus' fonts, which keep the lines they've made (a list drawn again is mostly the same text)
  radio.py          internet radio
  lofi.py           Now playing's lofi art: three pixel-art scenes, drawn here
  tv.py             the TV tab's shelves: old cartoons and films, live channels' words
  library.py        what's in each tab, and what plays things
  home.py           the home screen's icons and background (Games: a console you have games for, a new one each visit)
  weather.py        weather, and finding where you are
  documents.py      documents to text
  filters.py        photo filters
  cameras.py        the Camera tab's cameras
  recording.py      ...and a video of one (A held): into ~/Videos, as the camera sends it
  nearby.py         what another Pi on your network has already fetched
  voice.py          the bot's voice (Piper)
  listen.py         the bot's ears: a USB microphone, the wake phrase, and Vosk fetched the first time
  bot.py            the bot (Ollama), and how it talks
  assist.py         what you ask the bot to do, understood without a model; your list, notes, reminders
                    and timers, kept
  face.py           the bot's face: its eyes and mouth, drawn as shapes, blinking and glancing
  crypto.py         coin prices (CoinGecko), for the Finance tab
  stocks.py         stock prices (Yahoo Finance), for the Finance tab
  homeassistant.py  the TV remote and lights (Home Assistant)
  plex.py           Plex
  plexfree.py       ...its own free films, which are on no server of yours (screens/plexfree.py plays them)
  plexads.py        ...and the ads that come with those: when, and which
  reel.py           ...and one of them threaded through here while you watch it, so going on or back is quick
  mp4cut.py         ...its sound cut to begin with its picture
  watchlist.py      ...your Watchlist: where each title on it can be watched
  jellyfin.py       Jellyfin
  computers.py      your other computers' files (shared folders, SSH), opened read-only
  shrink.py         big videos made smaller for this Pi, in the background
  update.py         System > Update software: main's newest version (git), put in by setup.sh --update (just
                    Pietato's own files and a restart of Pietato alone, when nothing else has changed)
  release.py        which release is the latest: GitHub's answer, else the newest version tag (Update software
                    followed it before; it follows main now)
  sims.py           Apps' little worlds
  clock.py          Apps' Clock
  notes.py          Apps' Notes: what you type on a keyboard (screens/notes.py: its files, the keyboard, its buttons)
  fortune.py        Apps' Fortune Cookie: a new fortune with A (screens/fortune.py: its buttons)
  soundboard.py     Apps' Soundboard: a sound on every button (screens/soundboard.py: its buttons, recording)
  soundbank.py      ...its sounds (sounds/: the starter pack, public domain) and its banks' file
  soundplay.py      ...its player, a process of its own, as you: the sounds mixed for aplay, and recording
  bounce.py         ...its Bounce: balls in a shape, a note off each wall (screens/bounce.py: its buttons)
  sequencer.py      ...its Sequencer: a tune of sixteen steps, drawn as a grid (screens/sequencer.py: its buttons)
  bandstage.py      Apps' Band: your Pietatos play together, each its own instrument (screens/band.py: the others in
                    it, its buttons, who decides)
  band.py           ...the music: the songs, each instrument's parts, the song's shape, the dice
  bandplay.py       ...its player (soundplay.py's, and more): each note heard at its moment; the instruments, made
  snake.py          Snake, and its AI's thread
  rotten.py         Rotten, a game for your Pietatos together: the farmhouse, the rules, and how its bots think
  rottenplay.py     ...one Pietato's part in it: walking, what its buttons do, the jobs, what it says and votes
  rottenlook.py     ...its pictures: the farmhouse, the potatoes, what one can see by its lantern
  rottenpage.py     ...its page: who's playing, the night, a meeting, who won (screens/rotten.py: its buttons)
  rottenlink.py     ...what goes between the Pietatos in it
  games.py          your own games: finding them and their emulators, one while it runs
  consoles.py       ...the Games tab's icon for each console: RetroArch's picture of it (icons/consoles), on a tile
  discs.py          disc games: PlayStation and PSP ones, and their game codes
  emulator.py       a game in a process of its own (libretro): its pictures, sound, saves
  gpu.py            the graphics chip, for a game drawn in 3D (an N64's, a PSP's)
  gameai.py         the AI player: a decision model on your bot's computer plays the game, looking at its screen
  anygame.py        ...any game: by instinct (an action game), or the next button to press, from the screen
  instincts.py      ...how a racer, a platformer, a fighter or a shooter plays, many times a second
  coach.py          ...and your Bot's model coaching it: the kind of game, what to aim for and how, kept
  emerald.py        ...Pokémon Emerald: from the game's memory too (emerald_maps.py: its maps' names)
  housewalk.py      Housewalk, a game of your own house: linked to it while it plays (Home Assistant, your Pietatos)
  inputs.py         controllers, keys, the power switch (a GPi Case's buttons looked for again if they don't come on)
  pilot.py          one of your Pietatos controlling another: its buttons as a controller plugged into the other one
  walkie.py         the intercom: what's said into one Pietato's microphone, or typed, heard on your others
  control.py        the web page's requests
  term.py           the Pi's terminal on the web page: its console as it is, typed into, after your Pi password
  media.py          media mode: class Media
  app.py            the main loop, and starting up
  screens/          media mode, a part for each app: its buttons and what it draws

Beside them, each run on its own:
  webui.py          the web page (port 5432): setup.sh makes it a service of its own
  camera.py         a Pi's camera on your network, for the Camera tab (setup.sh --camera); also
                    imported for this Pi's own cameras (on 127.0.0.1, and for your other Pietatos)
  hear.py           what a USB microphone hears, made out by Vosk (listen.py starts it, as you)
  oled.py           a Waveshare 2.23inch OLED HAT on the Pi's pins: bars that move with the music, or a picture
  eink.py           a Waveshare 2.13inch e-Paper HAT there instead: the time, the weather, prices, the Bot's face
  cover.py          a song's cover art (beside it in its folder, or inside its file), and what Music draws of it
  coverfind.py      covers for the songs with none: from your other Pietatos, then looked up online (Y on Music)
  ear.py            the beats of the song that's playing, for the glow round its cover on Now playing
  convert_videos.sh videos made smaller on your computer (the Pi does it by itself too)
"""


def _whole_pixel_boxes():
    """Pillow 10.2 (Ubuntu 24.04's) stops on a rounded box whose corners nearly meet when the box isn't whole pixels
    ("y1 must be greater than or equal to y0"): such boxes go to it in whole pixels instead, as later Pillows do
    themselves. Any other Pillow (a Pi's): as it is."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return
    try:
        ImageDraw.Draw(Image.new("L", (48, 24))).rounded_rectangle((0, 0, 40, 17.6), radius=8, fill=1)
        return
    except ValueError:
        pass
    except Exception:                                  # (an older Pillow's own way: left as it is)
        return
    real = ImageDraw.ImageDraw.rounded_rectangle

    def rounded_rectangle(self, xy, *args, **kwargs):
        if isinstance(xy[0], (list, tuple)):
            (x0, y0), (x1, y1) = xy
        else:
            x0, y0, x1, y1 = xy
        return real(self, (round(x0), round(y0), round(x1), round(y1)), *args, **kwargs)

    ImageDraw.ImageDraw.rounded_rectangle = rounded_rectangle


_whole_pixel_boxes()
