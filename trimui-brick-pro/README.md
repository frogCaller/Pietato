# Pietato on a TrimUI Brick Pro

This folder is for the TrimUI Brick Pro only. On a Raspberry Pi or a PC, follow [Pietato's own README](../README.md)
and its own `setup.sh`, not the one in here.

Pietato runs on Debian, so the Brick needs Debian first. There are two ways to have it. Pick one, then install
Pietato with the `setup.sh` in this folder: the same file does both, and works out which one it's on.

`ADDRESS` below is the Brick's address on your WiFi.

## 1. Put Debian on the Brick

### Either: Debian on an SD card of its own (no spruceOS)

[`brickpro-debian-v2.img.xz`](brickpro-debian-v2.img.xz), in this folder, is an SD card image that starts the Brick
straight into Debian.

1. Use a spare SD card (8 GB or bigger), because flashing erases it. Keep your spruce card as it is.
2. Flash the image with Raspberry Pi Imager ("Use custom") or Etcher. Say no if Imager offers to apply custom
   settings.
3. Put the card back in your PC and open the drive called `BRICK`. Put your WiFi name and password in `wifi.txt`.
4. With the Brick off, put the card in and turn it on. You should get a terminal on its screen, with its IP address
   at the top.
5. From your PC (the first line clears the old SSH key if the IP address is the same):

       ssh-keygen -R ADDRESS
       ssh root@ADDRESS

   The password is `brickpro`. Anyone on your WiFi could guess it, so change it with `passwd`.

On the Brick:

- SELECT opens an on-screen keyboard.
- L1 and R1 change the letter size.
- Hold power for 2 seconds to turn it off.

Going back: turn it off and take the card out. Nothing on the card writes to the Brick's internal storage.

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
Raspberry Pi's and a PC's.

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
  On beat follows the music.
- While Pietato is open, `http://ADDRESS:5432` on your phone or computer shows its screen, works it like a remote and
  takes files.

Not on the Brick: Bluetooth, Pietato's own WiFi and hotspot settings, and N64, PSP, DS and Dreamcast games.

## Updating

System > Update software, as on any Pietato. It gets the newest version, puts it in with this folder's `setup.sh`,
and Pietato starts again by itself. The Brick stays on.

Or by hand, in Debian (beside spruceOS, get there first with `sh /mnt/SDCARD/Projects/debian/debian.sh`):

    cd ~/Pietato
    git pull
    bash trimui-brick-pro/setup.sh --update

If Pietato was open, it starts again by itself with what's new.

If Update software says "Update by hand", this Pietato was put in before it could update itself on the Brick. Update
by hand once, and it can from then on.
