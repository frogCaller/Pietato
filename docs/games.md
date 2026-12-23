# Games

Put your games in the `Games` folder in your home folder. It has a folder for each: `gb`, `gbc`, `gba`,
`nes`, `snes`, `genesis`, `sms`, `gg`, `ngp`, `ngpc`, `neogeo` and `ps1`, and on a Pi 4 or 5 or a PC, `n64`,
`psp`, `nds` and `dc`, and on a PC, `ps2`, `gc` and `wii`. You can also drop them on the web page (zips work
too, for the cartridge ones). They're played by mGBA, Nestopia, Snes9x, Genesis Plus GX, Beetle NeoPop,
FinalBurn Neo, PCSX ReARMed, Mupen64Plus-Next, PPSSPP, melonDS, Flycast, and on a PC, LRPS2 and Dolphin
(and gambatte, for the Game Boy's link cable).

If you have more than a dozen games, the Games tab shows an icon for each console to pick from, plus
Recently played, Favourites and All games. In a folder, ◀ and ▶ jump by letter, and SELECT adds a game
to your favourites (or takes it out). START searches all your games by name.

In a game, Home opens its menu: save or load a state, start over, the players, the volume, the picture
size, the AI player (see [the Bot](bot.md)), or quit. For the picture, Fit keeps the game's shape, Sharp uses
whole pixels, and Fill fills the screen: on a TV an N64 game is drawn wide, and the others are
stretched. Each console keeps its own. (A Pi with no TV can play them on a
[1.69 inch LCD](apps.md#169-inch-lcd).) Quitting keeps your place for next time. If you want to play
with someone, plug in or pair a second controller: the one that started the game is player 1, and the
next one to press a button is player 2 (an N64, Dreamcast, GameCube or Wii game takes four).

Your place is saved as you play too, every minute (every three for a big N64 or PSP game, so you don't feel
it), so a flat battery loses very little, and switching the case off saves it before the Pi shuts down. To
have the Pi start in the game you played last, right where you were, set Settings > At start-up to Game.

- N64: the right stick is the C buttons, and L2 is Z.
- DS (with the 64-bit Raspberry Pi OS): both screens side by side, and the right stick moves a pointer
  on the touch screen, with R2 to touch it. Screens in the game's menu puts one above the other, makes one of
  them big, or shows just one of them.
- PlayStation: `.cue` and `.bin`, `.chd`, `.pbp` or `.m3u` files. Change discs in the game's menu.
- Dreamcast: `.gdi` (keep each game's tracks in a folder of its own), `.chd`, `.cdi` or `.cue` files. L
  and R are its triggers, as are L2 and R2.
- PlayStation 2 (on a PC): `.iso`, `.chd` (in the `ps2` folder), `.cso` or `.cue` files. It needs the BIOS
  from your own PS2 in `Games/BIOS` (a file like `scph39001.bin`).
- GameCube and Wii (on a PC): `.iso`, `.rvz`, `.gcz`, `.ciso` or `.wia` files, and `.gcm` for a GameCube or
  `.wbfs` for a Wii. L2 and R2 are a GameCube's triggers, and R is Z. For a Wii, your controller is a Wii
  remote with its nunchuk: the left stick is the nunchuk's, the right stick points at the screen, X and Y
  are C and Z, and R2 shakes the remote.
- Neo Geo (on a Pi 2 or newer): each game is a zip with the name FinalBurn Neo knows it by (like
  `mslug.zip`), and they need the Neo Geo's BIOS, `neogeo.zip`, in `Games/BIOS`. SELECT puts in a coin.
- Other than that, a BIOS isn't needed, but if you have one from your own console, put it in `Games/BIOS`
  and more PlayStation games work (for a Dreamcast, that's `dc_boot.bin`; a few games need it).

## Rotten

Rotten is a game for your Pietatos together, in the Games tab. Everyone's a potato in an old farmhouse at night, and
two of you are rotten (one, with fewer than seven playing). Nobody else knows who.

- **The good ones** have jobs to do around the house. Walk with the d-pad, and A does whatever's there: a job (the
  yellow marks show you where), a barrel or a cupboard to hide in for up to 20 seconds, the bell. SELECT is the
  map. They win when the sun comes up, and every job they finish brings that closer.
- **The rotten ones** mash the others: X, when one's close enough, and not again for a while. A goes down a tunnel
  to another room (◀ ▶ picks which) or looks in a hiding place, and Y cuts the lights until somebody gets to the
  fuse box in the workshop. They win when there are as many of them left as good ones.
- **Meetings**: when you find somebody who's been mashed, A rings the bell. So does A at the dining table, once each.
  Everyone says where they were and who they saw, then votes on who goes on the compost heap. A mashed potato is a
  ghost: it can still do its jobs, but it can't talk or vote.

Start plays at once, with bots. Your other Pietatos are listed below it. A asks one to play, and whoever's there
presses A to join. ◀ ▶ makes it a bot instead: its potato plays by itself, and it says its lines in the meetings out
loud, through its own speaker. One with no screen can only be a bot. It takes 4 to play, and up to 12 can.

You can set how many are rotten, how long the night is and how good the bots are. With Meetings off it's hide and
seek, and everyone can see who's rotten. START, in the game, has the volume, its sounds, and the way out.

The Pietato that starts the game runs it, so it's over for everyone when that one leaves. When another one leaves,
its potato plays on by itself. All of them need Settings > Share with other Pietatos on, and a version of Pietato
with Rotten in it.

## With another Pietato

If you have two Pietatos, with Settings > Share with other Pietatos on, a game's menu has two more:

- **Play on another Pietato** carries the game on there from the same moment (◀▶ picks which one), and
  its menu there sends it back. It plays there as a guest: that Pietato's own save of the game stays as it
  is, and what you play goes back to the one the game came from, when you send it back or when you're done
  (if that one's off, the next time both are on). If you played it on both meanwhile, each keeps its own,
  and starting the game asks whose to play. HOME on a video or on Now playing has it too, for the video,
  song or station (so does X twice), and for a picture, a PDF, a document or some text you're looking at,
  HOME has **View on another Pietato**: it opens there where you were (the same page, zoom and place), and
  HOME there sends it back. **Send to another Pietato** gives it a copy to keep instead, in its Pictures
  (for a picture) or Documents (the rest), with a number added to the name if it already has one. A song
  of yours on Now playing has it too: a copy goes in its Music, and the song keeps playing here. HOME on a
  song picked in your Music list, a video in Videos or a picture in Photos has the same menu for it, without
  opening it first: Play on another Pietato starts the song there (a video, from where you left off), and
  View on another Pietato shows the picture. Send to another Pietato keeps a copy there, a video in its Videos.
  A song's cover goes with it either way, so the other one doesn't have to look for it.
- **Play together** asks the other one to play too. In an NES, SNES, Genesis, Master System or Neo Geo
  game, it joins as player 2 (if it hasn't got the game, it's copied over). A Game Boy or Game Boy Color
  game has **Link cable** instead: you each play your own game, linked, to trade or battle Pokémon. It
  starts from the game's own save, so save in the game first, and what you traded is in your save after.

When another of your Pietatos is playing a game, the home screen shows it top right (`Living room is playing`,
the game and its console):

- **X** watches it. This Pietato runs the same game along with it, from its buttons alone, so the picture is
  sharp and next to nothing goes over your network. It's a moment behind, and its menu has Stop watching.
  Nothing of the game is kept here. Game Boy, Game Boy Color, Game Boy Advance, NES, SNES, Genesis, Master
  System, Game Gear, Neo Geo Pocket and Neo Geo games can be watched, by as many of yours as you like.
- **SELECT** joins it as player 2, in a game two can play.
- L and R go through them, when more than one is playing.

Both need the same version of the game's emulator (System > Update software on both), and if this one hasn't got
the game, it's copied over first.

To play on a Pietato that has no controller (one on the TV, say) with another one's buttons, see
[Another Pietato](controllers.md#another-pietato).

Each Pietato's name has a dot beside it in its accent colour, so if you give each one its own colour in
Settings > Appearance > Accent color, you can tell them apart at a glance. Two with the same name also show
the end of their address after it, like `raspberrypi (.62)`.

Left on the home screen with nothing going on while it's plugged in, your Bot finds things to do. Once it
has been through the other things it does ([The Bot](bot.md) has them), it plays one of your games by
itself. With the AI player set up, it plays from where you were, on a copy of your saves; otherwise it's
the game's own demo. START plays it for real, and any other button goes back.

Press Y on the Games tab to find pictures of your games. If you have a lot of them, press Start to
search by name (or by console, like `gba`), and B to see them all again.

If you have a RetroAchievements account (it's free, at [retroachievements.org](https://retroachievements.org)),
sign in on the web page, in Settings > Achievements, and your games earn achievements as you play. Each one
shows at the top of the game when you get it, and Achievements in the game's menu lists them all. They're the
regular kind (not hardcore), so save states still work. Disc games in `.chd` files don't get them yet.

With an LED grid behind your TV, a game lights it with the colours along its edges: see
[LED backlight](apps.md#led-backlight).

Housewalk is a Game Boy Advance game of your own house: you walk around it and turn your real lights, lamps,
TV and plugs on and off through Home Assistant. It comes with Pietato: once Home Assistant is set up (its
address and token in Settings > Home Assistant), it's in Games with your GBA games, and Pietato links it to your
house with those. In the sample house, the TV is the one your TV Remote is on, and the other devices work if Home
Assistant has devices with their names (Kitchen light, Porch light...). For your own house, open Library >
Housewalk on the web page: its editor's Save to Pietato puts your house in Games, listed instead of the sample (and
the editor opens with it next time). The editor also works on its own: open `housewalk/editor.html` from the Pietato
folder in a browser, and put the `housewalk.gba` it gives you in `Games/gba`. In the editor you can put your other
Pietatos in the house too, each by its name as Settings > Other Pietatos lists it: one's screen is lit while it's
playing something, and A pauses it or plays it on.
They need Settings > Share with other Pietatos on, and if one's web page has a password, use Control another
Pietato with it once, so this one knows it. Housewalk always starts afresh, where the editor's Start is, or beside
the Pietato you're playing on if it's in the house. It doesn't keep your place like other games, and its menu has
no save states, so a house you've just saved again always plays as it is now.
When your other Pietatos (as Settings > Other Pietatos lists them) play the same house, you see each other in
it, walking about, and A on one says whose it is. A house saved with an older Pietato needs saving again for that.
The [AI player](bot.md) plays Housewalk too.
