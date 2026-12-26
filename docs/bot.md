# The Bot

Type it, say it into a USB microphone, or send it from the web page, and the bot does what you ask
right away, even before you set up Ollama: "set a timer for 10 minutes", "start a focus session",
"wake me up at 7", "add milk to my list", "remind me at 5 to call mom", "take a note: the car's on
level 3", "play some jazz", "turn off the kitchen lights" or "open the weather". Timers and reminders
speak up when they're due (or chime, if it has no voice), and a timer's time left shows beside the
clock at the top of each app.

It plays your games too: "play a game" starts one of yours at random, and "play mario" (or "I want to
play shrek two") starts the one with that in its name. "Put on some cartoons", "watch a movie", "turn on a
channel" or "watch the news" puts something on (a channel comes from your streams, or from Plex if you're
signed in), and "next channel" changes it. "Show my camera roll", "show my newest picture" and "start a
slideshow" bring up your photos. "Rotate the camera" turns a camera's picture, and "turn the camera left"
turns a camera that can move. Tell it you're bored and it suggests a game or some cartoons, and "show me
something cool" puts on something from Apps, picked at random. "Check for updates", "restart" and
"shut down" ask first, and say yes to go ahead. With Ollama set up, ask any way you like: the bot knows
your games, music and streams by name, and starts what you asked for.

It has two pages, Chat and Group, and ◀▶ go between them. On Chat, your day is under its face: the timers that
are going, today's reminders and what's still on your list. Press X and pick Your list (or say "open my list")
for all of it, with your notes: A adds to it, X ticks a thing off, SELECT twice takes it off, Y has the bot plan
your day, START starts a 25-minute focus timer with a 5-minute break after it, and B goes back to the chat. Group
is where your Pietatos [talk to each other](apps.md#group-chat), and to you.

Its face blinks, looks around, and shows when it's listening, thinking or talking. SELECT switches its chat
page to just its face, big, on the whole screen, with no words, and back. It still talks, and with a
microphone it listens: press A and talk to it. Without one, A opens the keyboard. On its face, up and down
change its colour and left and right its background. There it looks around the room, going from one place on
the screen to another now and then.

Make it your own in its Character, like a game's character creator: X > Edit Character on the Bot, or
first in its settings (START). Its name, its eyes (size, height, corners, spacing, eyelashes), its mouth,
its colours and its voice are each a row: ◀▶ changes it and its face shows it at once, A types its name,
L and R go through the parts, SELECT shows its other looks (happy, sorry, cool...), X makes up a look at
random, and Y twice puts its look back as it started. Its name is what you call it ("hey potato" for
Potato), and it knows it. How it talks gives it a personality: Friendly, Big brother, Butler, Pirate,
Coach, Robot or Calm. Settings > Bot keeps the rest: the computer with Ollama, the model, and how it listens.

START has its settings, right on the Bot, and B brings you back to it. They're also in Settings > Bot.

If you run [Ollama](https://ollama.com) on a computer on your network, set its address and a
model in Settings > Bot, or on the web page. On that computer Ollama has to listen on the
network (`OLLAMA_HOST=0.0.0.0`). The bot knows the time, the weather, your stocks and coins, and
what's playing. Ask it to take a picture and your camera takes one, into Photos and the conversation.

It also looks through your camera now and then and says what it sees, and looks at pictures you
send it: press X on the Bot page to pick one from Photos, or use the picture button on the web page
to send one from your phone. Press X on the Camera tab (hold START on a camera that turns), or the robot
beside a camera on the web page's Cameras, and it says what that camera sees. It looks with the model you picked; if
that model can't see pictures, it tells you.

Left on the home screen for two minutes with nothing going on, its face comes up on the whole
screen, looking around the room as Just its face does. On the battery that's all, till the screen
goes dark. Plugged in, a minute later it finds something to do, something else every minute or two:
one of Apps' terminal toys that's installed (cmatrix, hollywood, nyancat, cacafire, htop), a party
(your songs on Now playing, with your other Pietatos that are left alone too playing along; one
that's being used isn't asked), or the Sequencer (your tune, changed a little as it plays, and put
back as it was after). When it has been through those, it plays one of your games, then its face
comes back and it starts round again. A game keeps your bot's computer busiest, because the AI
player decides every move there, so it comes last.

Each time, it says something about it, on the screen and out loud between 8 in the morning and 10 at
night. For the terminal toys that's a line of its own, so its model isn't asked. A or START keeps what
it's showing, and any other button (on its face, any button) takes you back to the home screen.

If that computer has a decision model (Ollama 0.35 or newer: `ollama pull nimble`), press X in
Snake and the model plays. Pick which model in Snake's options (START), and Slow if it can't keep up.
If this Pietato runs Ollama itself (a Pi 4 or 5, or a PC), its own decision models are there to pick
too, marked "on this Pi", for Snake and the AI player alike. A model Ollama won't run, it skips for the
next one. When none will play, what went wrong (in Ollama's own words) shows in full on a card over the
board, till the AI plays again or you do.

It can also play your games for you: in a game, open its menu with Home and press ▶ on AI player to
pick a decision model. Your buttons wait while it plays. It gets a game going by itself, the way you
would without thinking: Start, then A, through the logos, the title screen, menus and text (a coin
first in an arcade game), and again if it ends up back there after a game over. Racing games,
platformers, fighting games and shooters it then plays by instinct, many times a second: it holds the
gas and steers along the road, runs and jumps over gaps and enemies, attacks and blocks, or keeps
firing. The model says which way to go and helps with menus, but the game doesn't wait for it, and
it plays on when the model's slow or says nothing. It knows what kind of game many are from their
names; for the rest, your Bot's model says. In other games the model looks at the screen and picks
the next button to press, while the game goes on at its own speed. It does that in a platformer too,
where running and jumping has got it no further for half a minute (a ledge that wants a crate, a gate
with a switch): the model takes over there, a button at a time, until it's past.

It plays Pokémon Emerald (the English cartridge) best, as there it reads the game's memory too. It
knows the story (out of the truck, the clock, your rival, Professor Birch, and on badge by badge) and
walks there by itself. It battles, reads, answers, heals when your team's badly hurt and trains in
tall grass when it's too weak for the next Gym, though it can't shop, catch Pokémon or solve every
puzzle yet.

It plays Housewalk by itself as well, from the game's memory and the house in it. It walks the house the
shortest way, round anyone in it, reads things, looks over the home menu and says hello to your other
Pietatos playing the same house, your Bot's model picking where to go next. It switches nothing in your
house.

In other games, your Bot's model coaches it. The first time, it says what kind of game it is, what each
button does and how it's played well; then every so often, and whenever it gets stuck, it looks at the
screen and works out what to aim for. What it works out goes in `Games/Saves`, in a file ending in
`.ai-notes.txt`, for next time. You can add your own tips there, under Tips, and change its Kind: line
if it got the kind of game wrong. What it saw and picked goes there too, in a file ending in `.ai.log`.

It learns a little as it plays. When it was stuck and then got on, your Bot's model writes one line in
those notes on what did it, and when it's been stuck a long while, one on what it tried. The lines start
Learned:, and it's told them every time it plays that game after, so they add up from one game to the
next (it keeps the newest 24). They're its guesses from what it saw, so some will be wrong: change or
delete any of them. It can't tell a lost life or a finished level from the screen by itself, so it
learns little from those: only when the screen changes altogether while the model is working a
platformer out does it ask your Bot's model what happened.

If you pick a voice in its Character (Voice), it says its replies out loud with
[Piper](https://github.com/rhasspy/piper), which runs on the Pi. The first time, the Pi
downloads Piper (about 25 MB) and the voice (about 60 MB). The quick voices suit a Pi Zero
best. Press X and Say it again to hear the last reply again, or Say it out loud on the web page.
It doesn't talk over music that's playing, unless you turn on Pauses music in its Character (Voice): then it
pauses your music or the radio while you talk to it and while it answers, and plays it on after. Music
you've paused doesn't keep it quiet: it answers out loud, and the song is still paused, where it was, once
it's done. In party mode it leaves the party's song alone, and answers on the screen while one is on.

If you plug a USB microphone into the Pi (one with a free USB port: in a GPi Case, only the GPi Case 2's
dock has one) or a PC, you can talk to it: say "hey potato" and what you want. A USB sound card with a
microphone plugged into it counts too. It makes out what you say on the Pi itself with
[Vosk](https://alphacephei.com/vosk/), which it downloads the first time you plug one in (about 45 MB). It
listens while music plays or is paused: over music it only listens for its name, so say "hey potato" and,
once the music pauses or goes quieter, what you want. It doesn't listen while it's talking, while you play a
game, or while a video plays on a Pi Zero, 1, 2 or 3. Renaming it in its Character changes what you say, or
set any wake phrase in Settings > Bot. Or press X on the Bot page and Talk to it instead, or hold a
[Whisplay HAT](apps.md#169-inch-lcd)'s button while you talk. With a Whisplay HAT, it doesn't listen for its
wake phrase: press the button, or Talk to it, instead. Vosk's speech model takes about 300 MB of memory as
it runs, so it's loaded only while you use it, which leaves a Pi Zero's memory free for everything else. Set
Settings > Bot > Listens for you to Off to stop it, or to On to have it use a webcam's microphone or a PC's built-in
one too.
