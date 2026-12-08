# Housewalk

A GBA game where you walk around a house and flip real switches. Lights, lamps, the TV and smart plugs are controlled through Home Assistant, and your other Pietatos can be in the house too.

A GBA game can't reach the network by itself. On a Pietato, Pietato links it to your house while it plays. Elsewhere it runs in RetroArch, and a small Python bridge passes requests to Home Assistant through RetroArch's network commands.

## Controls

- D-pad: walk (hold B to run)
- A: use a switch, lamp, TV or Pietato, or read something
- START: home menu (every device, plus "All off")

If nothing links the game to your house, toggling still works in the game but doesn't change anything in your house.

## Build your own house

Open `editor.html` in a browser. Draw walls and floors, split the house into rooms, place furniture, and give each switch, lamp, TV, fan or coffee maker a device with its Home Assistant entity id (like `light.kitchen`). On a Pietato you can leave it empty: the device is then the one in Home Assistant with its name (`Kitchen light` finds `light.kitchen_light`, or a light called Kitchen light), and a TV is the Pietato's own TV. A Pietato's device takes its name instead, as Settings > Other Pietatos lists it (like `Living room`). **Download ROM** gives you `housewalk.zip` with the new `housewalk.gba` and your layout (`house.json`). Use **Open…** to load that layout again later.

- A wall right above a floor shows its face; draw top walls 3 cells deep for a tall wall.
- Switches and windows go on a wall face.
- Each room is lit by its own ceiling lights, lamps and TV.
- Up to 32×32 cells, 12 rooms and 16 devices.

## On a Pietato

Housewalk comes with Pietato. Once Home Assistant is set up (its address and a long-lived access token in Settings > Home Assistant), it's in Games with your GBA games, with the sample house. Pietato links it to your house with those settings; there's no bridge to run. In the sample house, the TV is the one your TV Remote is on, and the other devices work if Home Assistant has devices with their names (Kitchen light, Porch light...). For the rest, make your own house.

For your own house, open Library > Housewalk on the Pietato's web page: the editor is there, and **Save to Pietato** puts your house in Games, listed instead of the sample. Or use `editor.html` on its own and put the `housewalk.gba` from its `housewalk.zip` in `Games/gba` (or drop it on Pietato's web page). With that name, it's listed instead of the sample.

A Pietato in the house has its screen lit while it's playing something, and A pauses it or plays it on. The other Pietatos need Settings > Share with other Pietatos on. If one's web page has a password, use Control another Pietato with it once, so the Pietato you play on knows it.

On a Pietato, Housewalk always starts afresh: where the editor's Start is, or beside the Pietato you're playing on if it's in the house. It doesn't keep your place like other games, and its menu has no save states. A saved place belongs to one house and one build of the game, and both change whenever you save your house again or Housewalk is updated.

Your other Pietatos playing the same house are in it too: you see them walk about where they are, they're in your way, and A on one says whose it is. A house saved with an older Housewalk needs saving again for that. The AI player in the game's menu plays Housewalk as well: it walks the house, reads things and says hello to the others, and switches nothing.

## On RetroPie (RetroArch)

1. Copy `housewalk.gba` to your GBA roms folder. Use the **mGBA** core (on RetroPie that's `lr-mgba`).
2. Turn on RetroArch network commands in `retroarch.cfg` (on RetroPie: `/opt/retropie/configs/all/retroarch.cfg`):
   ```
   network_cmd_enable = "true"
   network_cmd_port = "55355"
   ```
3. Copy `bridge/config.example.json` to `bridge/config.json` and add your Home Assistant URL and a long-lived access token (Profile > Security in Home Assistant).
4. Run the bridge (Python 3, no extra packages):
   ```
   python3 bridge/housewalk_bridge.py bridge/config.json
   ```
   If the bridge runs on a different machine from RetroArch, set `retroarch.host` to that machine's IP.

The bridge reads the devices and entity ids from the game itself. `devices` in `config.json` can override an entity id by device id (shown under each device in the editor). The home menu shows `LINKED` once the bridge sees the game. The bridge can't reach your Pietatos: those answer only when the game plays on a Pietato.

## Building from source

```
sudo apt install gcc-arm-none-eabi nodejs
make
```

`make` builds `housewalk.gba` with the sample house from `layouts/default.json`, and `editor.html`. `make LAYOUT=house.json` builds with your own layout. `make assets` regenerates the font, text box and player sprite (needs `unifont`).
