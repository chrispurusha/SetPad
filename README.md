# SetPad

Ableton Live's clips, scenes, transport and mixer in an iPad's browser. SetPad is a control surface script: Live runs it and it serves a
page on your own network. Nothing is installed on the iPad.

Made for Live 12 on a Mac. It should run on Windows, but has not been tried there.

## Get it

**The easiest way is with [ChrisPurushaInstaller](https://github.com/chrispurusha/ChrisPurushaInstaller)**, 0.3.0 or later: it does steps 1 and 2 below, keeps SetPad up to
date and can remove it. Then start at step 3.

Or download `SetPad-<version>.zip` from [Releases](https://github.com/chrispurusha/SetPad/releases) and unpack it. It is a beta: see the
release's known issues.

## Install

1. Quit Live.
2. Copy the `SetPad` folder (the inner one, holding `surface.py`) into `Remote Scripts` in your User Library:
   - Mac: `~/Music/Ableton/User Library/Remote Scripts`
   - Windows: `Documents\Ableton\User Library\Remote Scripts`

   Make the `Remote Scripts` folder if there is none. On a Mac, `./do-install` does this step.
3. Start Live. In Settings, on the tab that lists MIDI control surfaces, pick **SetPad** in an empty Control Surface row. Leave its Input and
   Output at None. Any controllers in the other rows go on working.
4. If macOS asks whether Live may accept incoming connections, allow it.

## Open it on the iPad

1. On the computer, open <http://localhost:7118>. It shows a QR code for each network the computer is on, the best for a stage first.
2. Put the iPad on the same network and point its camera at the code.
3. In Safari, tap Share, then Add to Home Screen. Opened from there, it fills the screen.
4. Set the iPad's Auto-Lock to Never. The page cannot keep it awake.

The address stays the same until the network gives the computer another one. For a stage, use a wired link or a network of your own.

## Use

- Tap a clip, scene or stop button to launch or stop, on Live's own launch quantization. Empty slots do nothing.
- Faders, pans and sends move from where they are, never to your finger. Two taps centre a pan or the crossfader.
- The tabs choose what is shown, and the arrows step along the tracks. Tap a group's name to fold it on the iPad alone.
- Solo and Arm follow Live's Exclusive settings.

## If something is wrong

- **"Live is not answering"**: Live is closed or busy loading, or the iPad has changed network. The page tries again by itself.
- **SetPad is not in the list**: check that the files are in `Remote Scripts/SetPad`, not one folder deeper, and restart Live.
- **The page does not open on the iPad**: check that both are on the same network and that the firewall lets Live accept connections.
- **"port 7118 is taken"** in Live's status bar: another program has it. Change `port` in
  `~/Library/Application Support/SetPad/settings.json` and restart Live.

## Safety

Anyone with the address can play your set: it holds a key of 16 letters, without which nothing is answered. The link is not encrypted. To
change the key, delete `settings.json` and restart Live.

## Remove

Set its Control Surface row to None and delete the `SetPad` folder.

GPL v3 or later. SetPad is not made or endorsed by Ableton.

## Support

If this is useful to you, you can [buy me a coffee](https://www.buymeacoffee.com/chrispurusha).
