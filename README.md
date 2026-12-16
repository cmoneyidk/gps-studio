# GPS Studio

Change a USB-connected iPhone's location from your Mac, using Apple's developer location simulation. No jailbreak.

- **Teleport:** click the map or search a place, then jump there.
- **Route:** add stops, pick a speed, follow roads, pause, or loop.

This runs on your Mac. It cannot run as a GitHub Pages website.

## You need
- A Mac with a recent Python 3 (from python.org)
- An iPhone on iOS 17 or newer and a USB cable

## Set up (once)
1. Plug in the iPhone, unlock it, tap **Trust**.
2. On the iPhone: Settings > Privacy & Security > **Developer Mode** > On, then restart.
   If you don't see Developer Mode, run `bash start.sh` once, quit with Ctrl+C, then run
   `.venv/bin/pymobiledevice3 amfi reveal-developer-mode` and look again.

## Run
In Terminal, go to this folder and run:

    bash start.sh

Your browser opens at http://127.0.0.1:8765. Keep Terminal open.
To try the screen without a phone: `python3 app.py --demo`

## Going back to normal
Press **Restore my real location** (or Ctrl+C) *before* unplugging. If it's stuck, restart the iPhone.

## Good to know
- Find My and some apps may still show your real location.
- Games and other apps can ban accounts for fake locations.
- Road routing, search and map tiles use free public OpenStreetMap services, so keep use light.
