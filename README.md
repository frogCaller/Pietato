# Pietato: Raspberry Pis that play together

Put Pietato on the TV, in the kitchen and in a handheld. They find each other on your WiFi and work together.

<p>
  <img src="docs/together.gif" alt="A TV, a small screen and a handheld: the same song on all three, one talking to the others, a game watched from another room, and one tune across them all">
</p>

- **Music:** the same song or radio station in every room, [at the same moment](docs/apps.md#party-mode). ESP32 LED lights keep the beat.
- **Intercom:** [talk to the other rooms](docs/apps.md#intercom), live or with a message.
- **Games:** [carry one on](docs/games.md#with-another-pietato) in another room, join in as player 2, or link two Game Boy games to trade.
- **Buttons:** [work one from another](docs/controllers.md#another-pietato), like the TV's from the handheld.

One is enough to start. On its own, it's a media center you use with a game controller: live TV, videos, music, radio, photos, smart home controls, security cameras and the games you own. Your iPhone can play its sound on it too, with [AirPlay](docs/apps.md#airplay).

<p>
  <img src="docs/home-screen.png" height="260" alt="The home screen">
  <img src="docs/tv.gif" height="260" alt="Watching TV">
  <img src="docs/tv_remote.gif" height="260" alt="The TV remote">
  <img src="docs/obsbot-controller.gif" height="260" alt="Steering a camera">
</p>

**Works on:** Raspberry Pi (in a GPi Case 2W or GPi Case 2 too), PCs with Ubuntu or Debian, and the [TrimUI Brick Pro](#trimui-brick-pro).

**Website:** [frogcaller.github.io/Pietato](https://frogcaller.github.io/Pietato/)

## Install

### SD card image (easiest)

For a 64-bit Pi (Zero 2 W, 3, 4, 5 or Compute Module 4) or a TrimUI Brick Pro.

1. From the [latest release](https://github.com/frogCaller/Pietato/releases/latest), download the image for your setup:

   | Setup | File ending in |
   | --- | --- |
   | TV or monitor | `hdmi.img.xz` |
   | GPi Case 2W | `gpi-case-2w.img.xz` |
   | GPi Case 2, with a Compute Module 4 without eMMC | `gpi-case-2.img.xz` |
   | TrimUI Brick Pro | `brick-pro.img.xz` |

2. Write it to a microSD card (8 GB or more) with [Raspberry Pi Imager](https://www.raspberrypi.com/software/), under **Use custom**. For a Pi, you can add your WiFi, time zone, username and password there.
3. Put the card in the Pi or the Brick Pro and turn it on.

If you skip Imager's settings, add your WiFi in Pietato's Settings. On a Pi, the user is `pi`, with no password until you set one with `sudo passwd pi`.

If you already have a Pietato, a new one can [copy its sign-ins and settings](docs/settings.md#another-pietatos-settings).

### On Raspberry Pi OS Lite, Ubuntu or Debian

```
git clone https://github.com/frogCaller/Pietato.git
cd Pietato
sudo bash setup.sh
```

It asks a few questions first. Pick Default for everything your Pi or PC can run, or Custom to choose. The first time can take an hour or more, so leave it on until it says All set.

On a PC, it needs Ubuntu 24.04, or Debian 12 or 13. After that, the PC starts in Pietato instead of the desktop ([more](docs/pc.md)).

### TrimUI Brick Pro

Use the `brick-pro.img.xz` image above. If Imager asks about custom settings, say no. [Its own page](trimui-brick-pro/README.md) has the steps and the password.

## More

- [Setup options, updating and removing it](docs/setup.md)
- [The apps](docs/apps.md)
- [Controllers](docs/controllers.md)
- [The web page](docs/web-page.md)
- [Games](docs/games.md)
- [Cameras](docs/cameras.md)
- [Other computers](docs/computers.md)
- [The Bot](docs/bot.md)
- [Settings files](docs/settings.md)

## License

Pietato's own code is [MIT](LICENSE). The emulators, fonts, console pictures and sounds that come with it have their own licenses, listed in [THIRD-PARTY-LICENSES.md](THIRD-PARTY-LICENSES.md).
