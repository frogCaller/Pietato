# Controllers

Any USB or Bluetooth game controller (Xbox, PlayStation, 8BitDo, the cheap SNES-style ones), or a
GPi Case's own buttons. Plug them in any time.

- Hold Home and press Left to go from the apps to the console, where the buttons work as keys (Up for
  the last command, A for Enter), and press Home to come back. Home on its own never leaves the apps. To
  start in the console instead, set Settings > At start-up to Terminal (or Game, to start in the game you
  played last).
- If your controller is Bluetooth, put it in pairing mode and pick it in Settings > Bluetooth, or
  under Bluetooth on the web page. Keyboards and headphones pair the same way. While headphones or a
  speaker are connected, sound plays through them (to hear the TV instead, pick it in Settings >
  Sound), and if they disconnect, what's playing pauses. If their sound skips, move the Pi closer to
  them: a Pi's Bluetooth shares one radio with its WiFi, so 5 GHz WiFi helps too, where the Pi has it.
  A USB speaker plays the sound while it's plugged in, with Settings > Sound on Auto.
- If A and B are the wrong way round, use that controller to set Settings > Swap A and B to On.
- If a button does the wrong thing, open Settings > Controller and press each button it asks for.
- If your controller has no Home button, press Select and Start together.
- In a GPi Case, if the case's buttons don't come on when it starts (it happens now and then),
  Pietato plugs the case's USB in again by itself after about 10 seconds. If they still don't come
  on, switch it off and on again.
- A keyboard works the apps too: W A S D (or the arrow keys) is the d-pad, Enter or Space is A,
  Backspace or Esc is B, X and Y are X and Y, Q and E are L and R, P is Start and O is Select. Home
  stays on the controller. In the console, and in a box you're typing into, it types as usual.
- A trackpad (like the BB9900's) or a mouse works too: swipe to move, one step for a short swipe and a
  few for a long one, and press it to pick. The right button goes back.

## Another Pietato

One Pietato's buttons can work another of yours, as if they were a controller plugged into it: a Pietato on
the TV that has no controller, say, from your GPi Case. On the one in your hand, open Home > Control another
Pietato and pick the other one with A. From then on your buttons are the other one's, held ones too, so its
games play as they should. The screen in your hand shows which one it's controlling and lights up the buttons
you press. To have your buttons back, hold Home (or Select and Start together) for two seconds.

- Both need Settings > Share with other Pietatos on, and it only works on your own network. If the other one's
  web page has a password, you type it once, the first time.
- If the WiFi drops for a moment, what you're holding is let go of over there, and it carries on when the WiFi's
  back.
- Like the web page's remote, it can't use the other one's terminal (Home brings its menus back).
- Up to four can control the same one at once, each a player of its own in a game.

## A computer or a TV

A computer or a TV with an ESP32-S3 board plugged into it is on the same list. The board is a USB mouse and
keyboard to it, so it needs nothing installed. [esp32/README.md](../esp32/README.md) has how to set one up. Open
Home > Control another Pietato and pick it with A.

- On a computer, the left stick moves the pointer and the right one scrolls. A controller with no sticks, like
  the GPi Case's, moves the pointer with the d-pad (tap for a small step, hold to go faster) and scrolls with L
  and R. A is the left button and B the right one.
- On a TV, the d-pad moves through its menus, A selects and B goes back. Volume, channel, source and home are on
  the other buttons. Press X on the board's row in the list to switch it between a computer and a TV.
- The screen shows what every button does. Tap Home to pause, and hold it for two seconds to have your buttons
  back.
- The [web page](web-page.md) works it too. Pick it on the page's picture of the screen, and the page's remote
  is its remote. Home under the screen lets go of it.
- While a computer is controlled, the web page has a Pointer speed slider under its remote: from a fifth of the
  board's own speed to three times. It's kept, and it's the same for a controller as for the page's remote. A
  board with an older sketch on it has no slider: put `pietato_mouse` on it again.
- It doesn't need Share with other Pietatos, only the same WiFi. A board works for one Pietato at a time.
