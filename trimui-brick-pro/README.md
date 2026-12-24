# Pietato on a TrimUI Brick Pro

This page is for the TrimUI Brick Pro only. For a Raspberry Pi or a PC, see [Pietato's own README](../README.md).

## Set it up

You need a microSD card (8 GB or more) that can be erased. Nothing changes on the Brick itself: take the card out and
it starts as it did before.

1. From the [latest release](https://github.com/frogCaller/Pietato/releases/latest), download the file ending in
   `brick-pro.img.xz`.
2. Write it to the card with [Raspberry Pi Imager](https://www.raspberrypi.com/software/), under **Use custom**. If it
   asks about custom settings, say no.
3. With the Brick off, put the card in and turn it on. Pietato opens by itself.
4. Join your WiFi in Settings > WiFi.

If the clock is wrong, open Apps > Clock, press START and choose Set the time.

The password is `brickpro` on every card, and anyone on your WiFi could sign in with it. To change it, close Pietato
(hold MENU and press left), press SELECT for a keyboard and type `passwd`. START opens Pietato again.

Not on the Brick: Bluetooth, a hotspot of its own, and N64, PSP, DS and Dreamcast games.

<details>
<summary>Installing or updating by hand</summary>

You don't need this if you used the image above.

[`brickpro-debian-v2.img.xz`](brickpro-debian-v2.img.xz) has only Debian on it. Write it to a card the same way, put
your WiFi in `wifi.txt` on the card's drive called `BRICK`, and start the Brick from it. In the terminal that opens (or
over SSH, as `root`), type:

```
cd ~
apt update && apt install -y git ca-certificates
git clone https://github.com/frogCaller/Pietato.git
cd Pietato
bash trimui-brick-pro/setup.sh --without office
```

It can take an hour or more, so keep the Brick on its charger. To have Pietato open each time the Brick is turned on:

```
sed -i 's/^#systemctl start pitato/systemctl start pitato/' /etc/rc.local
```

If System > Update software says "Update by hand", do this once:

```
cd ~/Pietato
git pull
bash trimui-brick-pro/setup.sh --update
```

If Pietato closes by itself, `/run/pietato-brick/log` says why.

</details>
