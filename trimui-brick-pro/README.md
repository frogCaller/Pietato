# Pietato on a TrimUI Brick Pro

This folder is for the TrimUI Brick Pro only. On a Raspberry Pi, follow [Pietato's own README](../README.md) and its
own `setup.sh`, not the one in here.

Pietato runs on Debian, so the Brick needs Debian first. There are two ways to have it. Pick one, then install
Pietato with the `setup.sh` in this folder: the same file does both, and works out which one it's on.

`ADDRESS` below is the Brick's address on your WiFi.

## 1. Put Debian on the Brick

### Either: Debian on an SD card of its own (no spruceOS)

The Brick starts straight into Debian from a spare SD card. Take the card out and its usual system is back.

1. Make the card as [brickpro-debian](https://github.com/frogCaller/brickpro-debian) says: build its image and flash
   it to a spare SD card, 16 GB or bigger.
2. Put the card in your computer, open the drive called `BRICK`, and put your WiFi name and password in `wifi.txt`.
3. Put the card in the Brick and turn it on. Its screen shows its address.
4. From your computer:

       ssh root@ADDRESS

   The password is `brickpro` until you change it with `passwd`.

### Or: Debian beside spruceOS

spruceOS still runs the Brick, and Debian lives in a folder on it (`debian.zip`).

1. Turn on SSH in spruce. From your computer, in the folder with `debian.zip`:

       scp debian.zip root@ADDRESS:/mnt/SDCARD/Projects/
       ssh root@ADDRESS
       cd /mnt/SDCARD/Projects
       unzip -o debian.zip && rm debian.zip
       sh debian/debian.sh

2. When the prompt starts with `(debian)`, you're in Debian.

## 2. Install Pietato

The same for both, in Debian on the Brick:

    cd ~
    apt update && apt install -y git ca-certificates
    git clone https://github.com/frogCaller/Pietato.git
    cd Pietato
    bash trimui-brick-pro/setup.sh --without office

`--without office` leaves LibreOffice out (about 400 MB). The first time can take an hour or more: keep the Brick on
its charger and the SSH window open.

On the Brick, always run this folder's `setup.sh`, as above. The `setup.sh` in the Pietato folder itself is a
Raspberry Pi's.

## Using it

|       | Debian card                             | spruceOS                               |
|-------|-----------------------------------------|----------------------------------------|
| Open  | Pietato, in the Brick's menu            | Apps > Pietato                         |
| Close | Hold MENU and press left                | Hold MENU and press left               |
| WiFi  | `wifi.txt`, or the `wifi` command       | spruce's settings                      |
| Log   | `/run/pietato-brick/log`                | `/mnt/SDCARD/App/Pietato/pietato.log`  |

- On the Debian card, START in the terminal opens the menu.
- The volume keys change Pietato's volume while it's open.
- Settings > LED lights sets the Brick's lights: on or off, a colour, how bright, and an effect. The effect
  On the beat follows the music.
- While Pietato is open, `http://ADDRESS:5432` on your phone or computer shows its screen, works it like a remote and
  takes files.

Not on the Brick: Bluetooth, Pietato's own WiFi and hotspot settings, System > Update software, and N64, PSP, DS and
Dreamcast games.

## Updating

Update software can't run on the Brick, so update by hand, in Debian (beside spruceOS, get there first with
`sh /mnt/SDCARD/Projects/debian/debian.sh`):

    cd ~/Pietato
    git pull
    bash trimui-brick-pro/setup.sh --update

If Pietato was open, it starts again by itself with what's new.
