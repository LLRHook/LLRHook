# After hours

Three small WebGL2 experiments. The recordings live separately from the previews so opening the menu only loads the stills.

## Take a copy offline

From the repository root, use Python 3.10 or later with the standard library.

```sh
python scripts/offline_lab.py after-hours.html
```

Open the new file in a browser. Pick an experiment and use **← after hours** to return. The packer refuses to overwrite an existing file. It embeds the code, Barlow typeface and three stills. The source link opens GitHub. No server or sign-in is needed for the experiments. A device without WebGL2 gets a still image.

## Play

- **Burn after reading** — choose **write** to edit the letter. Escape closes the editor. Click the paper or use **light it** to start the flame. **Reset** restores the paper with your text intact.
- **Moths** — type up to fourteen characters, move the pointer, or use the arrow keys outside the text field. **Settle** brings the word together immediately.
- **Small planet** — drag or use the arrows to turn the globe. Click a spot to hit it or use **drop a meteor** to hit the centre. While paused the result appears immediately.

Reduced motion starts paused. You can play and pause at any time. Lighting a match starts the fire. Hidden tabs do no frame work and skip any elapsed background time on return. The letter and word stay in memory for that visit.

## Develop

Serve the repository root on loopback to use the source modules directly, for example with `python -m http.server 8000 --bind 127.0.0.1`. Open [the lab](http://127.0.0.1:8000/lab/) in a browser. For frame capture add `#film` to a scene URL and call `window.film(steps)`. A step covers 1/60 second. Zero steps draws the current state.

Run `python -m unittest discover -s tests`. With local `playwright-core` and Chromium available, run `node tests/check_lab.cjs` for playback, tab visibility, keyboard, reduced motion, recording and fallback tests. The test uses an isolated browser and synthetic local requests. Run `node tests/check_profile.cjs` to verify README art, source links and preview selection.
