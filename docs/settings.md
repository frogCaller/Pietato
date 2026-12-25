# Settings files

All optional, in the `static` folder. Git leaves them out, so they stay off GitHub. The web page's
Settings writes most of them for you.

| File | What goes in it |
| --- | --- |
| `streams.txt`, `radio.txt` | your own streams and stations, `Name \| URL` per line |
| `finance.txt` | `stocks =` the stocks to show (tickers, as on Yahoo Finance) and `coins =` the coins (CoinGecko ids). Y on the Finance tab adds and removes them |
| `camera.txt` | `camera =` an address per line, a name after it if you like |
| `bot.txt` | `server =`, `model =`, `style =`, `voice =`, `listen =`, `wake =`, `face_only =`, `colour =`, `background =`, `lashes =`, and its shape from 0 to 10: `eye_size =`, `eye_height =`, `eye_corners =`, `eye_gap =`, `mouth_size =` (Settings > Bot and its Character write these) |
| `homeassistant.txt` | `url =` and `token =` (a long-lived access token): Settings > Home Assistant writes them, on the Pi or the web page. Your TVs and lights are found by themselves, and `tv =` and `lights =` pick which ones show |
| `pihole.txt` | `address =` and `password =`: the Pi-hole page writes them when you sign in there |
| `jellyfin.txt` | `server =` if your Jellyfin server isn't found by itself, and `user =` and `password =` if you'd rather not use Quick Connect |
| `webui.txt` | `password =` if you want the web page to ask for one, `hosts =` other names you open it by |
| `hotspot.txt` | `name =` and `password =` of your Pietatos' [hotspot](apps.md#hotspot): Settings > WiFi > Hotspot writes them, on the Pi or the web page. The web page never shows the password |
| `soundboard.txt` | the [Soundboard](apps.md#sequencer)'s banks: a bank's name in `[brackets]`, then `button = sound` for each of its buttons. The Soundboard and the web page write it |
| `shortcuts.txt` | [your shortcuts and buttons](controllers.md#your-own-shortcuts-and-buttons) for a computer or a TV |

## Another Pietato's settings

A new Pietato, or one whose SD card died, can copy its settings from another of yours, sign-ins and all. On the
new one, open Settings > Copy settings (or Settings > Other Pietatos on its web page) and pick the one to copy
from. That one then asks if it's all right: if it shows the same number as the new one, press A on it twice. Pick
what to copy, and Pietato starts again with it.

It can copy Plex, Jellyfin, Home Assistant, Pi-hole and RetroAchievements (signed in, as they are on the other
one), your other computers, stations, streams, cameras, stocks and coins, the Bot, Weather's location, how it
looks, your button codes and shortcuts. What the new one has none of is picked already. What it has of its own
stays, unless you pick the other's for it. Its name, sound, screen, controllers and WiFi are always its own. If it
isn't what you wanted, Undo the copy, on the same page, puts back what was there before.

They cross your network sealed, so only the Pietato that asked can open them. Yes has to be said with the other
one's own buttons. Its web page can say it too, once the page has a password. Settings > Share with other Pietatos
needs to be on, on both.

## Signing in, and big videos

Plex signs in with a code at plex.tv/link. Jellyfin signs in with a Quick Connect code: in Jellyfin on
your phone or computer, open your profile, then Quick Connect, and type the code.

If a video is too big for the Pi to play smoothly (a 1080p film on a Pi Zero, or one in HEVC), the Pi
makes it smaller by itself in the background, in place of the original. On a Pi Zero a film can take
hours: it pauses while you watch or play something, carries on where it left off if you turn the Pi
off, and System shows how far it's got and how busy the CPU is.
