# Wurm Max Speed Calculator

Works out the top speed of a hitched vehicle in the sandbox game **Wurm Online** — cart,
wagon, chariot and the rest — and shows it both in km/h and in the steps the client
actually displays. Distributed as a single Windows `.exe`.

Guessing whether a second horseshoe set or a better animal is worth the effort means
doing the hitch formula by hand. This does it for you, including the point where the
client's own speed cap makes further upgrades pointless.

## Features

- **Vehicles:** large cart, wagon, ship/creature transporter and sturdy chariot, each with
  its own base speed and number of hitch slots.
- **Draught animals:** horses, hell horses, bison, unicorns, brown and black bears, cows,
  bulls, donkeys and mules, configured one by one.
- **Traits** that actually affect speed, set per animal.
- **Horseshoes** per animal: metal, quality and Wind of Ages.
- **Rarity and speed runes** on the vehicle.
- **Next threshold:** how much quality or enchant power is still needed for one more step,
  and whether that step is reachable at all before the client cap at 56.16 km/h.
- **Settings tab:** animal strengths and trait bonuses are editable and saved to
  `calculator_config.json`, so you can correct them yourself if the game changes.

## Planned

- **Uphill slopes.** How much climbing slows a vehicle down. The current version reports
  top speed on flat ground, which is also the ceiling - going downhill is no faster.
- **Under load.** How much a loaded vehicle slows down as the cargo fills up.

## How to use

1. Download the latest [Release](../../releases) and unzip it.
2. Double-click `WurmMaxSpeedCalculator.exe`. Nothing to install — no Python needed,
   no internet connection, nothing written outside the folder.

Windows SmartScreen warns about an unknown publisher the first time, because the `.exe`
is not code-signed: **More info → Run anyway**.

## Running from source

The `.exe` is only a convenience wrapper. The calculator is a plain Python program with
**no dependencies at all** — standard library and Tkinter, which ships with CPython — so
it runs anywhere Python does: Windows, Linux, macOS.

- **Python 3.7 or newer** (3.9+ recommended)

```
cd source_code
python vehicle_calculator.py
```

## Building the .exe yourself

```
pip install pyinstaller
cd source_code
python build_exe.py
```

The finished distribution lands in [release/](release). Drop an `icon.ico` into
`source_code/` and the build will use it.

## Licence

[GNU Affero General Public License v3](source_code/LICENSE).
