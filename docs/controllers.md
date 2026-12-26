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

## A TrimUI Brick Pro's extra buttons

A Brick Pro has five buttons more than Pietato needs: Home on its left side (under the volume buttons), the two Fn
buttons, and a click in each stick. Settings > Buttons, there and on its web page, picks what each one does. ◀▶ go
through the choices, and A shows them all.

- Home starts as the [Intercom](apps.md#intercom)'s: hold it and talk, and all your other Pietatos hear you till you
  let go. It works on any page, in a game (the game's sound is off while you talk), over a video (it waits for you)
  and with the screen off. The others do nothing until you pick something.
- Each can hold to talk or to send a voice message, play or pause, skip a song, mute, turn the screen off, turn the
  LED lights on or off or change their colour or effect, turn the house's lights or the TV on or off, play a random
  song, start the last game you played, go to the home screen, or open any app.
- In a game, the ones that would leave it do nothing. While you control a computer, the sticks' clicks open the
  keyboard and the shortcuts, as they do with any controller.
- The MENU button on the front is still Home everywhere else in these pages.

Both sticks move through the menus, as the d-pad does. In a game, the right one does only what the game uses it for.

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
Home > Control another Pietato and pick it with A. In that list, X switches it between a computer and a TV, and Y
gives it a name.

The screen then shows what every button does, lit as you press it.

- On a computer, the left stick moves the pointer and the right one scrolls. A controller with no sticks, like
  the GPi Case's, moves the pointer with the d-pad (tap for a small step, hold to go faster) and scrolls with L
  and R. A is the left button and B the right one.
- On a TV, the d-pad moves through its menus, A selects and B goes back. Volume, channel, source and home are on
  the other buttons.
- Tap Home for a menu: the keyboard, the shortcuts, a computer or a TV, and the pointer's speed. Tap it twice to
  switch between a computer and a TV. Hold it for two seconds to have your buttons back.
- The keyboard types on the computer or TV. Pressing the left stick in opens it on a computer. While it's open, a
  keyboard plugged into the Pietato types there too, and so does the box under the screen on the
  [web page](web-page.md).
- The shortcuts are pages of keys to send, like Copy, Close tab and Task manager. Pressing the right stick in opens
  them on a computer. L and R turn the pages, and A sends one.
- The web page works it too. Pick it on the page's picture of the screen, and the page's remote is its remote. You
  can also tap any button, key or shortcut on the picture. Home under the screen lets go of it.
- The pointer's speed goes from a fifth of the usual to three times. It's in the menu, and on a slider under the web
  page's remote, and it's kept.
- It doesn't need Share with other Pietatos, only the same WiFi. A board works for one Pietato at a time: the list
  says which one has it, and A takes it over.
- A board with an older sketch on it still works, but without the keyboard and the shortcuts. Put `pietato_mouse`
  on it again to have them.

### Your own shortcuts and buttons

Put them in a text file called `shortcuts.txt`, and drop it on the [web page](web-page.md): it goes in the `static`
folder. It's read each time you start controlling a computer or a TV.

```
[Work]
Lock = win+l
Sign off = text:Thanks, talk soon; enter
Weather = win+r; wait:500; text:https://www.weather.gov; enter

[PC buttons]
Y = space
L3 = win+d

[TV buttons]
START = home
```

- A name in `[brackets]` starts a page, and each line in it is a shortcut: its name, then its keys. Your pages take
  the place of the ones that come with it. One whose name starts with TV comes first on a TV.
- Keys pressed together have a `+` between them. Steps done one after the other have a `;` between them: keys,
  `text:` and what to type (`\;` for a `;` in it), or `wait:` and how many milliseconds.
- `[PC buttons]` and `[TV buttons]` change what a button does. The buttons are `A`, `B`, `X`, `Y`, `UP`, `DOWN`,
  `LEFT`, `RIGHT`, `L1`, `R1`, `L2`, `R2`, `L3`, `R3`, `SELECT` and `START`. Give each one keys or steps, or one of
  `left_click`, `right_click`, `middle_click`, `slow`, `fast`, `keyboard`, `shortcuts`, `mode` and `menu`.
- The TV's buttons are set for a Samsung TV. If yours is another make and a button does nothing, or the wrong thing,
  give it another key under `[TV buttons]`.
- The keys are the letters and numbers, `f1` to `f12`, `enter`, `esc`, `tab`, `space`, `backspace`, `delete`,
  `insert`, `home`, `end`, `pageup`, `pagedown`, `up`, `down`, `left`, `right`, `ctrl`, `alt`, `shift`, `win`,
  `minus`, `equals`, `comma`, `period`, `slash`, `printscreen`, `playpause`, `nexttrack`, `prevtrack`, `volumeup`,
  `volumedown`, `mute`, `back` and `forward`.
