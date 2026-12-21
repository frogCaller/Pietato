# Pietato on a TrimUI Brick Pro

This folder is for the TrimUI Brick Pro only. On a Raspberry Pi or a PC, follow [Pietato's own README](../README.md)
and its own `setup.sh`, not the one in here.

Pietato runs on Debian, so the Brick needs Debian first. There are two ways to have it. Pick one, then install
Pietato with the `setup.sh` in this folder: the same file does both, and works out which one it's on.

`ADDRESS` below is the Brick's address on your WiFi.

## The quick way

Releases have an SD card image with Pietato already on it, `pietato-...-brick-pro.img.xz`: get it from the
[latest release](https://github.com/frogCaller/Pietato/releases/latest). Flash it and put your WiFi in its
`wifi.txt` as in step 1 below (or join it on the Brick afterwards, in Settings > WiFi), and the Brick starts in
Pietato every time it's turned on. Steps 1 and 2 are already done on it. Its password is the one step 1 gives:
change it as that step says.

A release from before this image was made doesn't have it: follow the steps below.

## 1. Put Debian on the Brick

### Either: Debian on an SD card of its own

[`brickpro-debian-v2.img.xz`](brickpro-debian-v2.img.xz), in this folder, is an SD card image that starts the Brick
straight into Debian.

1. Use a spare SD card (8 GB or bigger), because flashing erases it.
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


## Using it

|       |                                         |
|-------|-----------------------------------------|
| Open  | Pietato, in the Brick's menu            |
| Close | Hold MENU and press left                |
| WiFi  | Settings > WiFi, `wifi.txt`, or the `wifi` command |
| Log   | `/run/pietato-brick/log`                |

- On the Debian card, START in the terminal opens the menu.
- To have the Debian card open Pietato by itself when the Brick is turned on, run
  `sed -i 's/^#systemctl start pitato/systemctl start pitato/' /etc/rc.local` once. The quick way's card comes
  that way.
- The volume keys change Pietato's volume while it's open, in a game too.
- On the Debian card, Settings > WiFi looks for networks and joins them (for one that hides its name, pick
  Other network… and type its name). What it joins is kept in `wifi.txt`, so the Brick joins it by itself from
  then on.
- Settings > LED lights sets the Brick's lights: on or off, a colour, how bright, and an effect. The effect
  On beat follows the music.
- While Pietato is open, `http://ADDRESS:5432` on your phone or computer shows its screen, works it like a remote and
  takes files.

Not on the Brick: Bluetooth, a hotspot of its own, and N64, PSP, DS and Dreamcast games.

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
