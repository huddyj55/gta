# gta
gta like game

## Low Season

An original 3D open-world driving and crime game that runs in the browser. You play Pina, a hotel driver chasing four months of unpaid wages through Porto Verano, a seaside resort in November 1979. Six story jobs, two races, taxi shifts, seven cars, police, day and night, rain, and four radio stations.

### Run it

The game uses JavaScript modules, so it needs a small web server; opening `index.html` directly won't work. From this folder:

```bash
python3 -m http.server 8000
```

Then open http://localhost:8000. There is nothing to install or build. You need an internet connection, because three.js and the fonts load from the web.

### Controls

To skid, tap the handbrake while turning, then hold the slide on the accelerator and steer the angle. Handbrake, accelerator and full lock from a standstill does doughnuts.

Plays with a controller (Xbox, PlayStation, Switch or generic), keyboard and mouse, or touch. Click once in the page, then press any button on the controller. The full list is in the game under Controls.

### What's where

- `js/world` the town: terrain, streets, buildings, trees
- `js/actors` people, cars, traffic, police, the player
- `js/game` jobs, menus, map, sound, radio, saving
- `js/gfx` sky, light, water, effects, camera pipeline
- `js/lib` input and picture quality
- `assets` characters, movement clips, surface textures
- `tools` the Python scripts that made the assets (not needed to play)

### Credits

Bodies shaped with [MakeHuman](http://www.makehumancommunity.org) (CC0). Movement from the Carnegie Mellon motion capture database, mocap.cs.cmu.edu, created with funding from NSF EIA-0196217. Built on [three.js](https://threejs.org) (MIT).
