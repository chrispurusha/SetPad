# SetPad

[![SetPad: your Live set, on an iPad](Docs/SetPad-promo.png)](https://github.com/chrispurusha/SetPad)

Ableton Live's clips, scenes, transport and mixer in an iPad's browser. SetPad is a control surface script: Live runs it, and it serves a
page on your own network. Nothing is installed on the iPad.

Made for Live 12 on a Mac. It should run on Windows, but has not been tried there.

**The easiest way to install it is with [ChrisPurushaInstaller](https://github.com/chrispurusha/ChrisPurushaInstaller)**, 0.3.0 or later, which also keeps it up to date and can remove it.
Or download `SetPad-<version>.zip` from the [releases page](https://github.com/chrispurusha/SetPad/releases) and unpack it: [Installing](#installing) says where it goes.

It is free and open source. Donations are gratefully received: see [Support](#support).

## What it does

- Launches and stops clips and scenes, on Live's own launch quantization.
- Transport, tempo, tap and click.
- The mixer: faders, pans, sends, mute, solo and arm, with meters.
- Puts itself on the iPad with a QR code, and fills the screen once it is on the Home Screen.

## Installing

With ChrisPurushaInstaller, start at step 3.

1. Quit Live.
2. Copy the `SetPad` folder (the inner one, holding `surface.py`) into `Remote Scripts` in your User Library:
   - Mac: `~/Music/Ableton/User Library/Remote Scripts`
   - Windows: `Documents\Ableton\User Library\Remote Scripts`

   Make the `Remote Scripts` folder if there is none. On a Mac, `./do-install` does this step.
3. Start Live. In Settings, on the tab that lists MIDI control surfaces, pick **SetPad** in an empty Control Surface row. Leave its Input and
   Output at None. Any controllers in the other rows go on working.
4. If macOS asks whether Live may accept incoming connections, allow it.

## Using it

### Open it on the iPad

1. On the computer, open <http://localhost:7118>. It shows a QR code for each network the computer is on, the best for a stage first.
2. Put the iPad on the same network and point its camera at the code.
3. In Safari, tap Share, then Add to Home Screen. Opened from there, it fills the screen.
4. Set the iPad's Auto-Lock to Never. The page cannot keep it awake.

The address stays the same until the network gives the computer another one. For a stage, use a wired link or a network of your own.

### Play

- Tap a clip, scene or stop button to launch or stop, on Live's own launch quantization. Empty slots do nothing.
- Faders, pans and sends move from where they are, never to your finger. Two taps centre a pan or the crossfader.
- The tabs choose what is shown, and the arrows step along the tracks. Tap a group's name to fold it on the iPad alone.
- Solo and Arm follow Live's Exclusive settings.

### If something is wrong

- **"Live is not answering"**: Live is closed or busy loading, or the iPad has changed network. The page tries again by itself.
- **SetPad is not in the list**: check that the files are in `Remote Scripts/SetPad`, not one folder deeper, and restart Live.
- **The page does not open on the iPad**: check that both are on the same network and that the firewall lets Live accept connections.
- **"port 7118 is taken"** in Live's status bar: another program has it. Change `port` in
  `~/Library/Application Support/SetPad/settings.json` and restart Live.

### Safety

Anyone with the address can play your set: it holds a key of 16 letters, without which nothing is answered. The link is not encrypted. To
change the key, delete `settings.json` and restart Live.

### Remove it

Set its Control Surface row to None and delete the `SetPad` folder.

## State of it

A beta. It passes its own tests against a made-up set, but has not been run inside Live yet: try it on a copy of a set first, and not on stage. The meters' scale has not been checked against Live's.

A report helps, that something works as much as that it does not: please [open an issue](https://github.com/chrispurusha/SetPad/issues/new) with your versions of Live, macOS and iPadOS.

## Support

If this is useful to you, you can [buy me a coffee](https://www.buymeacoffee.com/chrispurusha).

## Licence

GPL v3 or later: [LICENSE](LICENSE).

## Trademarks

Ableton and Live are trademarks of Ableton AG, and iPad is a trademark of Apple Inc. SetPad is not made or endorsed by either.

## Working with LLMs

Development uses LLM assistance as a tool for research, coding, debugging and experimentation.
