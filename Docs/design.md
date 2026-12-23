# SetPad - notes

## 1. The parts
`surface.py` is what Live loads: a timer of 30 ms. `server.py` is the web server and knows nothing of sets. `live_set.py` says what the set looks
like and does what the page asks; it takes the song as given, so the tests hand it a made-up one. `card.py` and `qr.py` are the page for the
computer itself. `page.html` is the controller.

## 2. One thread
Live's Python runs only while Live's main thread is in it, so a thread of our own would be starved. The server therefore never waits: each tick it
takes what has come, and sends what will go. A page slow to take the state gets the newest and never a backlog.

## 3. Who may
Every address holds the key. The one exception is the card at `http://localhost:<port>/`, given only to this computer and only under that name, so
another web site cannot reach it by a name of its own.

## 4. Names and clips
There can be 24,000 slots, too many for one tick of Live's main thread. They are looked at a little at a time: up to 20 ms a tick until the first
layout is out, 3 ms after. A set of 160 tracks and 150 scenes therefore shows a renamed clip after a few seconds. With no page open nothing is looked
at. The page's numbers mean the tracks it was last told of, held as objects, so a track deleted meanwhile cannot send a tap to its neighbour.

## 5. The fader's scale
Read once from the text Live writes beside the fader (`str_for_value`) at 401 places. Above -18 dB it is a straight 40 dB for the whole travel, used
exactly there since the text has one decimal. The meters are taken to be on the same scale: NOT YET CHECKED against Live's own.

## 6. The scene playing
Live tells which scene is waiting but not which is playing. SetPad takes the last one that stopped waiting while the transport ran, so clips launched one by
one after it do not change the mark.

## 7. The page
One file with nothing fetched from elsewhere, so it works on a network with no internet. The layout carries a number made from the page, so one left open over a
newer SetPad loads itself again.

## 8. Checks
`test/do-test`: the server, every command, a large set, and the QR codes read back by macOS. `python3 test/check.py serve` keeps the made-up set open
at `http://127.0.0.1:7119/?k=abcdefgh23456789`. Not yet run inside Live.
