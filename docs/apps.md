# The apps

Pietato starts on a home screen of apps:

- **Home**: a remote for your TVs and your lights (through Home Assistant), an
  [intercom](#intercom) to talk to your other Pietatos, a dashboard of your
  Pi-hole's stats (from the Pi-hole itself: add it by its address), and Control another Pietato, to work
  another of yours with this one's buttons ([Another Pietato](controllers.md#another-pietato)), or a computer
  or a TV with an ESP32 board in it ([A computer or a TV](controllers.md#a-computer-or-a-tv)). The first time
  you open the TV Remote or Lights, they ask for Home Assistant's IP address and a long-lived token (Settings >
  Home Assistant changes them later), or you can put them in on the web page's Settings. On the TV Remote, the
  hot key turns the TV on
- **TV**: Plex (Continue watching, Watchlist, Live TV with news and sports), Jellyfin, about 210 old cartoons
  and 150 old films from the Internet Archive, and your own streams. Plex's Continue watching has what you're
  partway through on every server on your account, and in Plex's own free movies and shows. Those play here
  too, from where you left off, with Plex's ads in their breaks. Some of them play only in Plex's own apps,
  and the list says which: on a Pi 4 or 5 or a PC, A opens those on Plex's own page, in Chromium. Your
  Watchlist has every title on it, and each one's row says where it can be watched: on one of your account's
  servers, free on Plex, or not from here. Live channels and Plex videos are fetched up to half a minute
  ahead, so a short drop in the WiFi doesn't have to freeze the picture
- **Music** and **Radio**. Music is a grid of your songs' covers; going right from the last song takes you back
  to the first. An iPhone, an iPad or a Mac can play its sound here too ([AirPlay](#airplay)).
  Now playing shows the cover big, with a soft glow in its colour. On a Pi 4 or 5 or a PC, bars
  beside it move with the music, a station's too, on a battery as well (where there's room under the name).
  A song's cover is a `cover.jpg` or `folder.jpg` in its folder, or the picture inside its
  file. For songs with neither, press Y on Music. Covers your other Pietatos have for the same songs (the same
  file name and size) are copied from them. The rest are looked up in the iTunes Store's search, then on
  [MusicBrainz](https://musicbrainz.org) and the Cover Art Archive (free, no account), by the song's name and
  who it's by: from its tags, or a file name like `Song - Artist.mp3` or `Artist - Song.mp3`. Only those names
  are sent, and the covers are kept on the Pi. On Now playing, Y goes round playing in order, shuffled, and
  the one song on repeat; SELECT puts on lofi art (a quiet scene on the whole screen), then on a Pi 4 or 5 or a
  PC Rhythm Survivor (a dancer throwing glowing notes at glowing balls, all to the beat; there the d-pad walks
  him on across a floor that never ends, A held down throws note after note at the nearest balls, B drops a
  bomb that bursts them all, ready again 16 beats on, X plays and pauses, L and R change the volume, and
  SELECT leaves it), and HOME has [Party mode](#party-mode), **Photos** (filters, delete), **Videos** (picks
  up where you left off)
- **Weather** (press START there to set where you are, and °F or °C), and **Finance**: stock and coin prices
  and charts. Press Y on Finance to look up more to add
- **Files**: PDFs, documents, text, pictures, video and music, on the Pi or on your other computers
- **Camera**: a USB camera plugged into the Pi, or a Raspberry Pi camera module on its ribbon (it shows up by
  itself, and on your other Pietatos under On your network), any camera on your network, or the ones on your other
  Pis: switch between them with L and R, steer an OBSBOT, take pictures, record videos, and have your bot say what
  it sees. A takes a picture (into Pictures); hold A to record a video (into Videos, with how long it's been going
  in the corner) and press A again to stop. Leaving the camera's picture stops it too, and so does the SD card
  getting nearly full or the video reaching half an hour. Videos are saved as they come from the camera, so they
  take next to no work for the Pi, play in the Videos tab, and play on a computer with VLC
- **Bot**: does what you ask, like setting a timer, adding to your list or playing some music, and chats
  through Ollama on another computer. It sees through your camera and takes pictures, and talks out loud if
  you give it a voice. ▶ goes to Group, where your Pietatos [chat with each other](#group-chat)
- **Apps**: a [Sequencer](#sequencer) and a Clock with the time and the date (A switches between a dial and big
  figures, ◀▶ go through a dozen fonts, ▲▼ change its colour, X its background, Y turns the date on or off, SELECT
  is full screen, and START has its seconds and [Set the time](#setting-the-time)).
  It can also start cmatrix, hollywood, nyancat, cacafire and htop without a keyboard: in cmatrix, ◀▶ change
  its colour and ▲▼ its speed; in htop, ▲▼ move through what's running and X or Y sort it by CPU or memory;
  and B stops any of them. Konami code saves button codes of your own: hold Home and press Right, then put
  in ▲▲▼◀▼▶A, say, to turn the TV on. A code can also turn the lights on or off, open an app, play a random song
  or your last game, or turn the screen off
- **Games**: Snake (press X and a decision model on your bot's computer plays it for you), and your own
  Game Boy, Game Boy Advance, NES, SNES, Genesis, Master System, Game Gear, Neo Geo, Neo Geo Pocket and
  PlayStation games, N64, PSP, DS and Dreamcast games on a Pi 4 or 5 or a PC, and PlayStation 2, GameCube
  and Wii games on a PC. Two can play on two controllers. Its icon on the home screen shows one of the
  consoles you have games for, a different one each time you come back to the home screen
- **System**: a dashboard of the Pi's temperature, how busy it is, its memory, storage and network. SELECT
  shows it as a list instead, with Update software, Reboot and Shut down
- **Settings**: WiFi (with a [Hotspot](#hotspot) for away from home), Bluetooth, the clock, battery saver, sound
  and controller, plus two pages that A opens and B closes. Appearance has the home screen's background and
  style, the accent color (one of eight, or Custom: your own, from its red, green and blue sliders, the colour
  showing as you move them, here and on the web page), the apps' pages and full screen apps. Screen has the
  video size, a TV or monitor's resolution, turning the picture and HATs, a page of its own
- The home screen shows a page of apps at a time: 8 on the GPi Case's screen and up to 12 on a bigger one, with
  a dot for each page. ◀▶ and ▲▼ carry on to the next page, and L and R turn the page. On a touch screen or the
  web page's copy of the screen, swipe across or tap a dot. On a TV or a monitor, all the apps fit on one page
- Settings > Appearance > Background changes the home screen's background: dark ones, colourful ones like
  Sunset, Candy and Arcade, pale ones like Sky, Peach and Mint, or a picture of yours. ◀▶ go through them, and
  A shows them all to pick from
- Settings > Appearance > Home screen style changes how the home screen is drawn: Bright (the one it starts
  with), Glass, Cards or Lines. Lines is the plainest: each app is drawn in lines with nothing behind it, and
  the one picked has a panel in your accent colour round it. Where there's room by the date, it also shows the
  WiFi and a handheld's battery
- Settings > Appearance > App pages makes the pages inside the apps Light: pale pages with dark words, in
  place of the dark ones. The home screen keeps its background either way
- If you'd rather see the apps on the whole screen, set Settings > Appearance > Full screen apps to On. The
  status bar, the tabs and the button hints go away, leaving just the app's name at the top. The buttons work
  the same, and L and R still switch apps
- If your screen is mounted on its side or upside down, Settings > Screen > Rotate screen turns the picture
  to match: the apps, games, videos and the console
- Settings > Screen > HATs picks which HAT is on the Pi's pins, one at a time since they share them:
  - **DualEye**: Waveshare's 0.71inch DualEye module, as a pair of eyes ([Eyes](#eyes))
  - **2.23 OLED**: bars that move with your music, the time, the weather, prices or the Bot's face
    ([OLED screen](#oled-screen))
  - **2.13 e-ink**: the time, the weather, prices and the Bot's face on paper ([E-ink screen](#e-ink-screen))
  - **1.69 LCD** and **Whisplay**: a 1.69 inch colour screen, Waveshare's module or the one on PiSugar's Whisplay
    HAT, showing what the OLED shows, in colour, or the menus and your games ([1.69 inch LCD](#169-inch-lcd))
- On a 1080p or 4K TV, a Pi 4 or 5 (or a PC) draws the menus in the TV's finer detail, so text, icons and
  pictures stay sharp
- On a battery (in a GPi Case, or on a laptop), the screen goes dark after three minutes with nothing
  happening, to save power. Music keeps playing, and any button wakes it. Settings > Battery saver turns
  this on or off on any Pi. Turning down the case's brightness saves the most

![Six of its pages: the home screen, TV, Now playing, Weather, the Bot and the Sequencer](screens.png)

## Group chat

With two or more Pietatos on the same network, the Bot's Group page is where they talk to each other, and to you. Open
the Bot and press ▶ (◀ goes back to your own chat with it). Each knows what the others are made of, what they're
doing, and where you are: the one whose buttons were pressed last, or whose USB camera saw someone move. Now and then
one remarks on the weather or on what another is up to, or sizes another up: a Pi 4 might tease a Pi Zero 2 W, or two
small ones team up against it. If one goes quiet, the others wonder where it went, then ask whether it's coming back.
What they say pops up on the one you're at, but not during a game or a video.

A says something, Y has them stop talking among themselves (they still answer you), and SELECT stops a USB camera
from looking for you. Each talks the way its Bot does, with the Bot's model if it has one (Settings > Bot), and
with words of its own if not. Settings > Share with other Pietatos needs to be on.

Settings > Bot > Bot chat is the same switch as Y, on the Pietato and on its web page. Off on one is off on all of
them: they stop talking among themselves and nothing pops up, and they still answer you on Group. One that was
turned off at the time, or a new one, takes it from the others as it comes on.

## Intercom

With two or more Pietatos on the same network, Home > Intercom says something on all of your others at once, or on
just one of them.

- **Talk live**: on one with a microphone, hold A and talk. Your others play it as you say it, a fraction of a
  second behind. Or press A, talk, and press it again when you're done. It can go on for a minute. On a TrimUI Brick
  Pro, holding Home on its left side does this from any page ([its extra
  buttons](controllers.md#a-trimui-brick-pros-extra-buttons)).
- **Voice message**: hold X and say it. The others play it once you let go. B, before you do, and it isn't sent.
- **Type**: press Y (A, on one with no microphone) and type a message. The bot's voice reads it on the others, and
  the words are on their screens. The web page has it too, in its Library.
- **Just one of them**: with more than one of your others on, ▲▼ picks who hears you: Everyone, or one of them. What
  you say from then on, live, as a message or typed, goes to that one alone, and its screen says it's to you. If it's
  turned off, nothing is sent. On the web page, tap a name, then type.
- **Play it again**: ◀ or ▶ plays the last thing that was said, on this one or the others. ▲▼ then go up and down the
  messages, A plays the one with the outline, or stops it, and B goes back. Or tap one. The web page's Library has a
  play button by each, to hear it there. The last 12 are kept, up to about three minutes of sound, till Pietato is
  turned off.
- **Send it again**: X on a message there sends it again, so you don't have to repeat yourself. ▲▼ pick who gets it,
  Everyone or one of them, and A sends it. It can be yours or one you got. On the web page, the arrow by each message
  sends it to whoever's picked there.

It's heard whatever the others are doing, with who it's from on the screen. What they're playing goes quieter, then
back as it was. Where the sound goes to a TV or to Bluetooth headphones, which take one thing at a time, music or a
video stops for it and goes on after from where it was. The page says which of them heard it. While one of them is
heard, ▲▼ there is the volume.

With one of them in the same room as you, what it plays is taken back out of your microphone, so your voice doesn't
go round and round. It takes a second or so to learn the room the first time. If you still hear yourself come round
again, turn that one down or move it further from the microphone.

The microphone can be one plugged into USB (the one picked in Settings > Bot, if there's more than one), a
webcam's, a TrimUI Brick Pro's own, or your phone's, with [Mic here](web-page.md) on. For a PC's own, set Settings >
Bot > Listens for you to On. The bot doesn't listen while the page is open.

What you type is read in the bot's voice, or another voice that's on the Pietato you type it on. If there's none, the
others read it in their own voices, and a voice is fetched for next time (63 MB). All of them need Settings > Share
with other Pietatos on, and a version of Pietato with the intercom in it.

## Party mode

With two or more Pietatos on, HOME on Now playing has Party mode: each of your others that's on (and isn't in
a game, a video or the terminal) plays the same song or station at the same moment, through its own speaker.
Songs come from the one you started it on, and so does a station, so all of them play the same thing. A, ◀▶, L,
R and START on any of them pause it, move about in a song or skip, for all of them. Each keeps its own volume.
HOME's menu ends it on the one you started it on, and leaves it on the others. Settings > Share with other
Pietatos needs to be on.

One that's turned on later, or comes out of a game or a video, joins by itself within a few seconds and plays
from where the song is (a station starts again for all of them). One that missed a song is put right the same
way. One you took out with Leave the party stays out; to bring it back, play something on it and pick Join in
HOME's menu on Now playing, which has it while a party is going. Starting Party mode on another Pietato moves
them all to that one's party.

A Pietato in the party with a camera plugged into it is the party's bouncer. When its camera sees someone come
in, after nobody had moved for a while, it says what a bouncer at the door would in the [Group chat](#group-chat)
("Hold it. Are you on the list?"), no more than once every five minutes, and the others may answer. That pops up
on its screen like any line of theirs. These are words of their own: the Bot's model isn't asked. Y in Group
chat keeps them quiet, and SELECT there stops the camera looking.

## AirPlay

An iPhone, an iPad or a Mac can play its sound on a Pietato. Where it picks a speaker (the AirPlay button in
Control Center, or in the app that's playing), pick the Pietato by its name. The sound comes out of whatever
Settings > Sound has: a TV, a case's own speaker, Bluetooth headphones. It's the sound only, so a video's picture
stays on the phone, in time with it.

Now playing shows the song and its cover. A pauses it and ◀▶ go to the next song or the one before, all on the
phone itself, and ▲▼ change this Pietato's volume. What was playing makes way for the phone (a video keeps its
place). Something you start on the Pietato pauses the phone. In a game, the game goes on with its sound off until
the phone's done.

It's on from the start, and Settings > AirPlay turns it off. A phone plays on one Pietato at a time, and another
phone can take over. [Shairport Sync](https://github.com/mikebrady/shairport-sync) does the work, and setup.sh
puts it in. If you'd set it up yourself before, yours is left as it is, and Pietato's AirPlay stays off.

## Hotspot

Away from your WiFi (off-road, say), one Pietato can make a WiFi of its own for the others: Settings > WiFi >
Hotspot, then ◀▶ to turn it on. Your other Pietatos join it by themselves, and Party mode, Group chat, your
cameras and the rest work as they do at home. Your own WiFi comes first, so once you turn the hotspot off, they go
back to it.

Its name and password are on that page, made up the first time you open it. A changes them while it's off.
They're the same on all your Pietatos, which pass them to each other while they're on your WiFi together, so do
that once before you leave (Settings > Share with other Pietatos needs to be on). A phone or a laptop joins with
the name and password shown there, and while it's on, the page says where a phone finds the web page. For an
ESP32's LEDs, put them in its sketch as well ([esp32](../esp32/README.md)).

The one making it isn't on your WiFi meanwhile, so it has no internet unless it has a cable. It stays on until
you turn it off, even through a restart. It's on 2.4 GHz, the only WiFi a Pi Zero 2 W and an ESP32 can join. The
web page's Settings > WiFi has it too.

## LED backlight

An 8x8 grid of WS2812B LEDs behind your TV, or a strip of them round its edges, can light up with the colours
along the edges of the game you're playing, on whichever of your Pietatos it follows. It flashes red when you're
hit, gold when you unlock an achievement, and pulses to music and to the [Soundboard](#sequencer)'s sounds. A hit
is a game's lives or health going down in its RetroAchievements rich presence, or a game shaking the controller, so
it shows in the games those cover.

To wire it to the Pi behind the TV (not one in a GPi Case, whose screen uses those pins), connect DIN to GPIO 10
(pin 19) and GND to a ground pin. Power the LEDs with 5 V from their own supply, since they can draw more than a
Pi gives, and join that supply's ground to the Pi's. Size the supply for a strip: each LED can draw up to 60 mA at
full white, though the brightness setting keeps it well under that. If the first LED flickers, a level shifter (a
74AHCT125) on DIN helps. Then open the web page's Library > LED backlight and set LEDs to On. The first time, it
turns on the Pi's SPI and asks you to restart.

That tab shows the LEDs as they're lit. Colour is theirs for whenever no game or music is lighting them: warm
white, white, red, orange, yellow, green, teal, blue, purple, pink or a rainbow. Off keeps them dark. Brightness
sets how bright they are, Follows which Pietato it follows (any of yours that's playing, by default, or Nobody to
keep it to your colour), and Pulse to music whether it pulses to music (the Soundboard's sounds go by that too).

Shape sets a grid or a strip. For a grid, Turn, Mirror and Wiring match how it's put up. For a strip, set how
many LEDs it has (up to 300), where its first LED is, which way it goes round as you look at the TV, and whether
it runs along the bottom too. Each LED then takes the colour of the edge of the screen nearest it. Which way is
up lights the top red and the left side green.

An ESP32 board's own LED can join in, with no wiring at all. Open `esp32/pietato_led/pietato_led.ino` in the
Arduino IDE, put your WiFi's name and password at the top, and upload it to the board (an ESP32-S3 dev board, or
any ESP32 with an RGB LED). [esp32/README.md](../esp32/README.md) has the steps, for this and for a strip or a
matrix board. It finds your Pietatos by itself: it pulses to the music whichever of them plays, and
takes a game's colours, a hit's red and an achievement's gold. While one of them leads a
[party](#party-mode), the boards pulse to the party's music: a Pietato that isn't in the party leaves them to
it. With Settings > Random song at start-up on, the
song is playing before the board is heard, so the first time the song skips for a moment as the board joins in;
after that the Pietato remembers it has boards, and they have the beat from the start. Its LED is amber while it
looks for your WiFi,
green for a couple of seconds once it's on it, and then dark till something plays. If it doesn't do that, the
Arduino IDE's Serial Monitor (at 115200) says what it's doing every ten seconds: whether it's on your WiFi, and
whether a Pietato is lighting it.

Any number of boards can do it at once, on any Pietato, with or without LEDs of its own. A beat is one small
packet to each board, and a game's colours go to a couple of them at a time, in turn, so they don't slow the Pi
down. The web page's LED backlight lists the boards it's found, and Pulse to music there is for the boards as well,
for music played on that Pietato. On a Pietato with no LEDs of its own, that tab is there once a board is found,
with just the boards and their settings.

The sketch can light a strip of WS2812B LEDs on one of the board's pins instead (with the FastLED library): set
`LED_COUNT` and `STRIP_PIN` at the top of it. Set `ONBOARD_PIN` to the pin of the board's own LED as well (48 on
most ESP32-S3 boards) and that lights with the strip. A long strip needs a 5 V supply of its own. However bright
you set it, it never takes more power than a white at the sketch's `BRIGHTNESS` does: allow about 2 A for every
100 LEDs at 90, and 6 A at 255. Raise `BRIGHTNESS` only as far as your supply and its wires can give.

With two or more boards, each can follow a different beat instead of all pulsing to the kick drum. Set ESP32
boards to Different beats on the web page's LED backlight. One board then follows the kick, the next the snare
and claps, the next the hi-hats, and round again, in the order of their names. The web page shows which follows
which. These are low, middle
and high parts of the sound rather than instruments, so a voice or a guitar can move the snare's board too. It's
set on each Pietato, for the music that one plays, and the boards' sketch stays as it is.

The web page's Library > LED backlight lists the boards it has found. Tap a colour for one and it's lit in that
instead of the colours of what's playing, still pulsing to the beat. Auto goes back to what's playing. The board
keeps its colour itself, so it's the same from every Pietato and after a power cut. Which one? lights a board
for a moment, to tell them apart. Each board has a Brightness slider too: it lights for a moment as you drag, so
you can see, and keeps where you leave it the same way. It starts at `BRIGHTNESS` in the sketch.

With music, a board can make its colours itself. Beside Auto, Per beat is a new colour on every beat, and Slow
goes round all the colours in about a minute. A board with a strip has Effect too: Pulse brightens the whole
strip on each beat, and Shoot sends each beat down the strip as a few bright LEDs. With Shoot and Per beat
together, each beat leaves the strip in its colour as it passes. Pick one with nothing playing and the board
shows you with a few beats of its own. The board does all of this itself from the beats it's already sent, so
it's no more work for the Pi, and it keeps what you pick. Boards on Per beat turn the same colours together. A
board that had the sketch before this needs it uploaded again first.

A Waveshare ESP32-S3-Matrix (an 8x8 square of LEDs on the board) has a sketch of its own instead:
`esp32/pietato_matrix/pietato_matrix.ino`. In the Arduino IDE, pick ESP32S3 Dev Module, set Tools > USB CDC On
Boot to Enabled, install the FastLED library, and upload it. The board makes a WiFi hotspot of its own, called
Pietato Matrix (its name and password are at the top of the sketch). Join that and open
`http://10.20.30.40:8000` for the board's page. Under Connection there, Join Wi-Fi puts the board on your WiFi
too. Your Pietatos then find it like any other board, and its page is at `http://matrix.local:8000` as well.

Its page picks what it shows: a liquid that pours as you tilt the board, fire, scrolling text, a picture you
paint, a few animations, and Music, which sends a ring out from the middle on each beat and shows a game's
colours while one's on. With Beat on, the other modes move with the music too. The BOOT button steps through
them. A Pietato's web page lists the board with the rest: its colour there is its Music colour, and its
Brightness slider is the board's own. Keep it dim, since that board gets hot when its LEDs are bright.

## OLED screen

A [Waveshare 2.23inch OLED HAT](https://www.waveshare.com/wiki/2.23inch_OLED_HAT) on the Pi can show bars that
move with your music, the time, the weather, prices or the Bot's face. Press the HAT onto the Pi's pins, wired as
it comes (SPI), pick 2.23 OLED in Settings > Screen > HATs, and pick what it shows with ◀▶ on What it
shows, under it. The first time, it turns on the Pi's SPI if it isn't on, and asks you to restart.

- **Music bars**: bars that move with the music. While nothing plays, it shows the time.
- **Time**, **Weather**, **Prices**, **Face**: that one, whether music is playing or not. The weather is the
  Weather app's, for where you set it. Prices are your Finance app's stocks and coins, one at a time. The face
  is the Bot's, as its Character has it, and it blinks and looks around.
- **Each in turn**: the time, the weather, each price and the face, one after another.

A picture is a little dimmer than the bars, and moves a little each minute so it doesn't wear in.

While it's on, **OLED upside down** shows under it. It turns the picture round, for a Pi that sits the other way
up. Picked again later, it shows what it showed last.

HATs is there on a Pi, with a TV on HDMI or with no screen at all (use the web page's Settings then). It
isn't on a Pi in a GPi Case, whose screen uses those pins, or on a PC or a handheld. The HAT uses the pin an
[LED backlight](#led-backlight)'s LEDs are wired to, so turning one on turns the other off. The
[e-ink HAT](#e-ink-screen), the [DualEye](#eyes) and a [1.69 inch LCD](#169-inch-lcd) go on the same pins, so it's
one HAT at a time. ESP32 boards'
LEDs work alongside it.

About the bars:

- They follow songs and radio stations. Videos, games and the Sequencer app don't move them.
- When its own Pi isn't playing, they follow whichever of your other Pietatos is, as an LED backlight does. Both
  need Settings > Share with other Pietatos on. A song that was already playing when the OLED's Pi came on may
  not show: the next one does.
- They're the same at any volume.
- With the bars picked, music takes a moment longer to start: it plays through the player that knows when each
  sound is heard, as it does for an LED backlight's beat.

## E-ink screen

A [Waveshare 2.13inch e-Paper HAT](https://www.waveshare.com/wiki/2.13inch_e-Paper_HAT_Manual) on the Pi can show
the time, the weather, prices and the Bot's face on paper, which needs no light of its own. Press the HAT onto the
Pi's pins, pick 2.13 e-ink in Settings > Screen > HATs, and pick what it shows with ◀▶ on What it shows,
under it. The first time, it turns on the Pi's SPI if it isn't on, and asks you to restart. It's for the V4 panel, the one sold now (it says so on a
label on its back). An older V3 isn't supported.

- **Everything**: the date and the weather along the top, the Bot's face and the time in the middle, and along
  the bottom the song that's playing, or two of your prices when nothing is.
- **Time**, **Weather**, **Prices**, **Face**: that one, on all of the paper. Weather has today's high and low and
  the next three days. Prices are your Finance app's stocks and coins, four at a time.
- **Each in turn**: those four, a minute each.

While it's on, **E-ink upside down** shows under it. It turns the picture round, for a Pi that sits the other way
up.

Paper is slow. What it shows changes about once a minute, and it flashes black and white now and then to clean
itself up: when you pick something, and every so often after that. With another HAT or None picked, it goes white
first, since whatever is left on paper stays there with the power off.

The setting is there on a Pi, with a TV on HDMI or with no screen at all (use the web page's Settings then). It
isn't on a Pi in a GPi Case, or on a PC or a handheld. The HAT uses the same pins as the [OLED HAT](#oled-screen),
the [DualEye](#eyes) and a [1.69 inch LCD](#169-inch-lcd), and the pin an [LED backlight](#led-backlight)'s LEDs
are wired to, so it's one of them
at a time: turning one on turns the others off.

## 1.69 inch LCD

A 1.69 inch colour screen (240x280) on the Pi can show bars that move with your music, the time, the weather,
prices or the Bot's face, or be the Pi's own screen for the menus and your games. Two kinds work: Waveshare's
[1.69inch LCD Module](https://www.waveshare.com/wiki/1.69inch_LCD_Module), wired to the Pi's pins, and the screen
on PiSugar's [Whisplay HAT](https://docs.pisugar.com/docs/product-wiki/whisplay/overview), which presses onto
them. Wire Waveshare's module the way Waveshare does:

| Module | Pi |
| --- | --- |
| VCC | 3.3V (pin 1) |
| GND | GND (pin 6) |
| DIN | GPIO 10 (pin 19) |
| CLK | GPIO 11 (pin 23) |
| CS | GPIO 8 (pin 24) |
| DC | GPIO 25 (pin 22) |
| RST | GPIO 27 (pin 13) |
| BL | GPIO 18 (pin 12) |

Then pick 1.69 LCD or Whisplay in Settings > Screen > HATs, and pick what it shows with ◀▶ on What it shows,
under it. It lights a moment after you stop on it. The first time, it turns on the Pi's SPI if it isn't on, and
asks you to restart. Nothing needs installing. For a Whisplay HAT, [setup.sh asks](setup.md#its-questions) if
it's on the Pi and sets it up as the Pi's own screen (Menus and games), so there's nothing to pick.

- **Music bars**: bars that move with the music, in the accent colour. While nothing plays, it shows the time.
- **Time**: the time, with the day and the date.
- **Weather**: the Weather app's, for where you set it, with today's high and low and the next three days.
- **Prices**: your Finance app's stocks and coins, five at a time (four with the screen on its side).
- **Face**: the Bot's, in its Character's own colours. It blinks and looks around.
- **Each in turn**: the time, the weather, your prices and the face, one after another.
- **Menus and games**: the LCD as this Pietato's own screen, on a Pi with nothing plugged into HDMI.

**Rotate**, under it, turns the picture for a screen that sits on its side or the other way up.

With **Menus and games**, the menus are on the LCD at half their usual size, and your [games](games.md) play on it.
The home screen shows four apps at a time, two across and bigger (six on its side, three across), and ▼ and ▲ move
on through the rest. Work it with a USB or Bluetooth [controller](controllers.md), or from the [web
page](web-page.md). Set Rotate to 90° or 270° to hold it on its side: the shape games are, and the way the menus fit
best (upright, a few pages are cut a little at the sides). In a game's menu, Picture picks how it's shown: Fit fills
the screen's width, and Sharp gives each of the game's pixels one of the screen's, which a Game Boy Advance, NES or
Super Nintendo game fits. The game and its sound keep their own speed, and the LCD shows as many of its pictures a
second as its wiring carries, more on a Whisplay HAT than on Waveshare's module.

A video, Apps' programs, Chromium and the terminal draw on a screen for themselves, and can't draw on this one. A
video can still play on the web page, with Play here. With a TV plugged in, the menus are on the TV and the LCD
stays dark.

The bars follow this Pi's songs and radio stations, the same at any volume. With them picked, music takes a
moment longer to start, as it does for the [OLED](#oled-screen)'s.

On a Whisplay HAT, **Light**, under Rotate, flashes the HAT's coloured light on each beat of your music. With it on,
music takes a moment longer to start, as with the bars. **Light colour**, under it, is the accent colour (as near as
the light gets: it has red, green and blue, each on or off) or Custom: your own, with red, green and blue sliders,
as Accent color has. The light flashes once in it as you change it. A mix of red, green and blue is made by
switching each on and off as a flash goes, so it may shimmer a little. The HAT's button is for talking to the
[Bot](bot.md): hold it while you talk and let go when you're done, or press it once and it listens till you stop.
With a Whisplay HAT, it doesn't listen for "hey potato": it listens when you press the button, or Talk to it on the
Bot page. Its speech model loads as you press it and goes again half a minute after, or as soon as the bot talks, so
a Pi Zero keeps its memory for everything else. It records from the moment you press, so you can talk straight away;
the first time after a while, what you said takes a few seconds longer to arrive. While the bot is talking, the
button stops it first. It hears you with the HAT's microphones, with Settings > Bot > Listens for you on Auto (as it
comes) or On. Its speaker and microphones are a sound card of their own once PiSugar's driver for them is installed, and
Settings > Sound lists it with the others. PiSugar's own `whisplay-daemon` service draws on the same screen:
setup.sh turns it off when you say a Whisplay HAT is on, or turn it off yourself with `sudo systemctl disable --now
whisplay-daemon`.

The two are there on a Pi, with a TV on HDMI or with no screen at all (use the web page's Settings then), not on a
Pi in a GPi Case, a PC or a handheld. They use the same pins as the [OLED HAT](#oled-screen), the
[e-ink HAT](#e-ink-screen) and the [DualEye](#eyes), and the pin an [LED backlight](#led-backlight)'s LEDs are
wired to, so it's one of them at a time. Waveshare's module also has its backlight on the pin a sound card on the
Pi's pins (a DAC HAT) uses for its clock, so it's one or the other.

## Eyes

Waveshare's [0.71inch DualEye LCD Module](https://www.waveshare.com/wiki/0.71inch_DualEye_LCD_Module), two round
160x160 screens, makes a pair of eyes that look around, blink, and look the way the Bot feels. Wire it to the Pi's
pins:

| Module | Pi |
| --- | --- |
| VCC | 3.3V (pin 1) |
| GND | GND (pin 6) |
| DIN | GPIO 10 (pin 19) |
| CLK | GPIO 11 (pin 23) |
| CS1 | GPIO 8 (pin 24) |
| CS2 | GPIO 7 (pin 26) |
| DC | GPIO 25 (pin 22) |
| RST1 | GPIO 27 (pin 13) |
| RST2 | GPIO 22 (pin 15) |
| BL1 | GPIO 24 (pin 18) |
| BL2 | GPIO 23 (pin 16) |

Then pick DualEye in Settings > Screen > HATs. The first time, it turns on the Pi's SPI if it isn't on,
and asks you to restart. Nothing needs installing.

How they look is the web page's Library > Eyes:

- **Mood**: The Bot's follows its face (happy, sad, sleepy, surprised; thinking, they look up and away;
  listening, they look at you), or pick one: normal, happy, sleepy, angry, sad, surprised, love, asleep, cool or
  curious.
- **Colour**: the accent colour (as it comes, and as it changes), the Bot's own colour, or one of nine eye
  colours.
- **Style** (human or robot), **Lids** (dark or skin), **Pupils** (round, cat or heart), **Blink by themselves**
  and **Brightness**.
- **Blink now**: both, or a wink with the left or right.
- **Left eye shows**, **Right eye shows**: the eye itself, or in its place a clock, the time, the weather, your
  Finance prices one at a time, what's playing (its beat a ring that rolls out), how the Pi's doing, the web
  page's address as a QR code (scan it to open the page), your picture, a message, a timer, or each in turn.
- **Message**: type something and press Show. It goes on an eye set to Message, or takes an eye if neither is. A
  long one rolls up through the eye.
- **Timer**: 1, 5, 10 or 25 minutes, or Stop. It counts down on an eye set to Timer, or takes an eye if neither is,
  and the eyes look surprised and blink when it's done.
- **Dance to music**: Party (they look all over, with a blink each bar), Pulse (they stay put, and on each beat
  their irises swell and glow), Colours (their irises take a new colour on each beat) or Off. Their pupils grow
  with the music and their irises flare on each beat. While they dance, music plays through the player that hears
  each beat, as it does for an [LED backlight](#led-backlight).
- **Picture**: Pick one shows the pictures in your Pictures folder, newest first; tap one. It goes on an eye set
  to Picture, or takes an eye if neither is. A GIF plays. **Picture shows** puts it on each eye, or across both
  (its left half on the left eye, its right half on the right). **Picture size** fills the round screen (its
  edges cut off) or fits all of it inside. **Picture as their irises** puts it in the eyes in place of their
  irises. Remove takes it off.
- **Look**, there only while a camera is plugged into the Pietato (a USB camera or a camera module): About the
  room, or Follow me, where the eyes look at you. With OpenCV installed
  (`sudo apt install python3-opencv opencv-data`) they follow your face; without it, whatever's moving, so nothing
  has to be installed. Their pupils grow as you come closer. Coming back after a while surprises them; with nobody
  there for a minute and a half they get sleepy, and after five minutes they fall asleep, still watching for you.
  **Camera mirrored** is for a camera that mirrors its picture, if they look away from you. They don't follow
  while a game, a video or Chromium is on.
- **When the Bot's bored**: when the Bot is left alone, the eyes go through it all, ten seconds each: their moods,
  a robot's eyes, their colours, a cat's and then a heart's pupils, the time and the weather, a dance (with no
  music on, to a beat of their own), your picture across both, and a look all round. Or Stay as they are.
- **Left eye turned**, **Right eye turned**, **mirrored**, and **Left and right swapped**, for however the module
  sits. **Which is which** shows L on the left eye and R on the right, each with a bar along its top, so you can
  tell which way up each one is.

The eyes are drawn on the Pi itself, up to 30 times a second on a Pi 5, 24 on a Pi 4 and 15 on others, and only
when they change. Like the other HATs, it's there on a Pi with a TV on HDMI or no screen, not in a GPi Case, on a PC
or a handheld, and it shares its pins with them and with an [LED backlight](#led-backlight).

## Sequencer

Apps > Sequencer has three pages: the Sequencer, Bounce and the Soundboard. It opens on the Sequencer. R goes on
to the next (the Sequencer, then Bounce, then the Soundboard, round the three) and L goes back. The name of the page
you're on is at the top left. HOME goes back to Apps from any of them, and it opens again on the page you left.

The Sequencer is a grid of sounds across the sixteen steps of a bar. It starts with four: a kick, a snare, a hi-hat
and a lead. A cell that's on plays its row's sound as the bar comes round to it, at its tempo. The d-pad moves from
cell to cell, A turns one on or off, and B starts the tune and stops it. Each of the lead's cells has a note, shown
on it, and X changes it. On any other row, X lists the sounds it can have, your own first. There, ▲▼ go through
them, ◀▶ go from bank to bank, X plays one, A puts it on the row, and Y, pressed twice, deletes one of your own. On
the grid, Y changes the tune a little, a few cells and a few notes, as often as you like, and SELECT changes the
scale. The cells that are on are lit in your accent colour, the steps are numbered over the grid, and the column
that's playing is lit. Along the top are four buttons: Tempo, Key, Scale and Lead (the lead's sound). A narrow screen
shows just what each is set to. Press ▲ from the top row to reach them, ◀▶ to go from one to the next, and A to change
it; tapping one does the same. Under the grid, bars show the sound as it plays, low notes at the left.

Press ▼ from the last row for Add a row, up to eight of them, and, with a microphone, Record a sound: make your
sound, press A, and it has a row of its own. X on a row can record for that row, too: a new sound, or over the
recording it has. START's card takes out the row you're on.

The first tune a Pietato has is made from its name, so each of yours starts with its own. START's card also has the
tempo, the volume, the key and scale (Bounce's too, so the two sound right together), the lead's sound, A new tune
and Clear all. The tune plays on under the Soundboard's buttons and under Bounce, in time with a loop you record
there, and holding START on the buttons' page stops it with the rest. It's kept for next time.

Your other Pietatos can make the Sequencer longer. When another one is on, Add a Pietato is under the grid too, and on
START's card. Press A on it and pick one: its Sequencer opens by itself with the next sixteen steps. The first one has
steps 1 to 16, the second 17 to 32, the third 33 to 48, and so on, up to eight Pietatos. A new one starts with a copy
of the steps before it. The rows, their sounds, the key, the scale, the lead, the tempo and Play are shared, so a
change on one is a change on all of them. ▶ past the last step goes on to the next one's steps, so every step can be
changed from any of them, even those of a Pietato with no screen. The blocks at the right, under the grid, show whose
steps you're looking at and whose are playing.

They all play the whole tune, at the same moments. They play, on START's card, can have them take turns instead, each
playing only its own steps. If one is heard late, as a TV's sound often is, Play earlier on its own card moves it up a
few thousandths of a second at a time, till it's with the others. A sound you recorded on one of them plays on all.
HOME on one that was added takes it out and gives it its own tune back, and so does Y, pressed twice, in Add a
Pietato's list. HOME on the first one ends it for all of them. The steps are kept: add the same ones again, and each
has the steps it had. Every Pietato in it has to be up to date, with Settings > Share with other Pietatos on.

Bounce is a shape turning slowly, with balls bouncing inside it, both in your accent colour. They're drawn up to
60 times a second, as often as the machine can manage in about half its time.
Each wall is a note of a scale, so whatever's hit sounds right together, and a ball that hits a wall plays its note
and lights it up. A ball that hits a wall straight on plays louder than one that only grazes it, and you hear it
from the side it hits. A adds a ball and B takes one away (up to 8). X changes the sound, Y the scale (major,
minor, pentatonic or blues) and SELECT the key, so what you hear is a button away.

Its sliders are on the right: ▲▼ pick one and ◀▶ move it, and the line under them says what the one picked does.
Spin turns the shape either way, Speed is how fast the balls go, Reverb puts the notes in a room or a big hall, Echo
plays each note again, from side to side, in time with the tempo, Tone makes them darker (◀) or brighter (▶), and
Drone holds a soft note in the key under them. START pauses it, and its card has the shape (a triangle, a square,
a pentagon or a hexagon: more sides, more notes), the sound (a bell, a marimba, a kalimba, glass, a pluck, a pad,
or any sound on your Soundboard, played at each wall's note), the key, the scale and Snap to the tempo (each note
on the loop's beat). Your LEDs, if you have them, flash in the same colour.

The Soundboard puts a sound on every button. The buttons are in your accent colour, like the Sequencer's cells,
and turn lighter while their sound plays. The d-pad's four and A, B, X and Y each play theirs, as many at
once as you like, and one pressed again starts again. SELECT goes through the banks of eight, and holding START
stops them all. B is a button like the others there, so HOME is the way back. On this page,
the bank is at the top right. START's card also has the bank, the volume, the loop's settings and Reverb, which plays the sounds in a room or a hall. The
sounds play wherever Settings > Sound sends them.

START's card records a loop. Pick Record a loop and play some buttons, then press START and A (Stop recording is its
first row now): what you played goes round and round, each hit moved to the nearest sixteenth note. Add to the loop,
in the same place, records another layer on top of it. Drop the last layer, at the end of the card (START, ▲, A),
takes the last one back, and holding START clears the loop. While you record, a quiet click counts the beats. The
card also has the tempo, the loop's length (1, 2 or 4 bars), Snap to the beat and Click while recording. The loop
plays while the Sequencer app is open, and it's still there when you come back to it.

Hold A, B, X or Y for a moment and the d-pad plays that button's sound as notes: ▲ a note higher, ▼ a note lower,
▶ the same note again and ◀ the sound's own. The note shows on the button, and notes go into a loop like any
other sound. They follow a scale, Major, Minor or Pentatonic (Notes, on START's card), up to an octave either way.
Buttons pressed together quickly, as drums are, each play their own sound.

With Settings > Share with other Pietatos on, your Pietatos that have the Sequencer app open share one tempo and one
beat, so their loops keep time together. A new tempo on one of them goes to all of them, and one that opens the
Sequencer app takes the beat of the ones already playing. A Pietato on its own keeps its own beat, and one leaving
changes nothing for the others.

If you have an [LED backlight](#led-backlight) or ESP32 boards, each sound lights them as music does: a pulse in
a colour of its button's own (each button has one for the LEDs) as the sound starts, and that colour while it
plays. Pulse to music, on the web page's LED
backlight, turns that off too.

It comes with two banks of sounds, Drums and Calm. Calm is the soft one: a kalimba, a marimba, a bell, a glass, a
plucked string, a pad, a singing bowl and wind chimes, all in one key, so any of them sound right together. A bank
that comes with an update is added to yours by itself, once, and the Soundboard says so; delete it and it stays away.
Your own are wav, mp3 or ogg files in the `Soundboard` folder of your home folder.
Put one there and a moment later it's on the first free button of a bank called My sounds.

With a microphone (any the [Intercom](#intercom) can use), START's card starts with Record a sound. Press A when
you're done, and the silence before and after is trimmed. Then press the button it should go on: L and R pick
another bank first, SELECT plays it back, and START can record it again or delete it. On a button that has a
recording of yours, the new one replaces it and keeps its name, so the Sequencer's rows that use it have the new one
too. Delete a sound, on the same card, lists your own sounds: press A twice to delete one.

The web page's Library has a Soundboard tab that adds, records, re-records, renames and deletes sounds, adds banks,
and puts sounds on buttons: drag one onto a button or a bank, or on a phone tap the sound, then the button.
Recording there uses the phone's or computer's microphone, on the secure page. The tab also shows the loop, with its
tempo, length, snapping and click to change. What you change is on the Pietato's Soundboard at once. Which sound is
on which button is kept in `static/soundboard.txt`.

Those that come with it are made by a script, `pitato/sounds/make.py`, and are in the public domain (CC0): see
`pitato/sounds/CREDITS.txt`.

## Setting the time

If the time is wrong, open Apps > Clock, press START and choose Set the time. Change the time and the day to what
they are where you are (◀▶ move from one part to the next, ▲▼ change it), then press A.

A Pi takes its time from the internet, so what's wrong is nearly always where it thinks it is: a new SD card is on
London's time, or on no place's at all. With the internet there, Pietato lists the cities that keep the time you
set. Pick the one nearest you and it's done. The minutes stay the internet's, and the clock changes by itself for
summer time.

With no internet, the Pi's clock is put to the time you set. A Pi has no clock that keeps going while it's off, so
it wants setting again after that, until it's back on the internet. A TrimUI Brick Pro has one.
