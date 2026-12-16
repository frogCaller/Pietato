# Pietato: Your Raspberry Pi Entertainment Hub

Pietato turns a Raspberry Pi and a game controller into a media center for live TV, videos, music, radio, photos, smart home controls, security cameras and the games you own. With more than one Pi, they can play music together and sync ESP32 LED lights to the beat. It also works in a GPi Case 2W or GPi Case 2.

**Works on:** Raspberry Pi, PCs with Ubuntu or Debian, and the [TrimUI Brick Pro](#trimui-brick-pro).

<p>
  <img src="docs/home-screen.png" height="260" alt="The home screen">
  <img src="docs/tv.gif" height="260" alt="Watching TV">
  <img src="docs/tv_remote.gif" height="260" alt="The TV remote">
  <img src="docs/obsbot-controller.gif" height="260" alt="Steering a camera">
</p>

## Install

### SD card image (easiest)

For a 64-bit Pi: Zero 2 W, 3, 4, 5 or Compute Module 4.

1. From the [latest release](https://github.com/frogCaller/Pietato/releases/latest), download the image for your setup:

   | Setup | File ending in |
   | --- | --- |
   | TV or monitor | `hdmi.img.xz` |
   | GPi Case 2W | `gpi-case-2w.img.xz` |
   | GPi Case 2, with a Compute Module 4 without eMMC | `gpi-case-2.img.xz` |

2. Write it to a microSD card (8 GB or more) with [Raspberry Pi Imager](https://www.raspberrypi.com/software/), under **Use custom**. You can add your WiFi, time zone, username and password there.
3. Put the card in the Pi and turn it on.

If you skip Imager's settings, add your WiFi in Pietato's Settings. The user is `pi`, with no password until you set one with `sudo passwd pi`.

### On Raspberry Pi OS Lite, Ubuntu or Debian

```
git clone https://github.com/frogCaller/Pietato.git
cd Pietato
sudo bash setup.sh
```

It asks a few questions first. Pick Default for everything your Pi or PC can run, or Custom to choose. The first time can take an hour or more, so leave it on until it says All set.

On a PC, it needs Ubuntu 24.04, or Debian 12 or 13. After that, the PC starts in Pietato instead of the desktop ([more](docs/pc.md)).

### TrimUI Brick Pro

The Brick Pro has its own setup and needs Debian on it first: [start here](trimui-brick-pro/README.md). Then, in the Brick's terminal:

```
apt update && apt install -y git ca-certificates
git clone https://github.com/frogCaller/Pietato.git
cd Pietato
bash trimui-brick-pro/setup.sh --without office
```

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
