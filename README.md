# Wurm Max Speed Calculator

Works out the top speed of a hitched vehicle in the sandbox game **Wurm Online** — cart,
wagon, chariot and the rest — and shows it both in km/h and in the steps the client
actually displays.

**[Use it online](https://wurmaper.github.io/wurm-vehicle-max-speed-calculator/)**, on a computer or a phone, or
download the Windows `.exe` below to have it offline.

Guessing whether a second horseshoe set or a better animal is worth the effort means
doing the hitch formula by hand. This does it for you, including the point where the
client's own speed cap makes further upgrades pointless.

## Features

- **Vehicles:** large cart, wagon, ship/creature transporter and sturdy chariot, each with
  its own base speed and number of hitch slots.
- **Draught animals:** horses, hell horses, bison, unicorns, brown and black bears, cows,
  bulls, donkeys, mules, trolls (dominated or zombie) and crocodiles, configured one by one.
  Troll and crocodile strengths are still to be verified in game.
- **Traits** that actually affect speed, set per animal.
- **Horseshoes** per animal: metal, quality, rarity and speed enchant power (WoA and BotD
  both count the same).
- **Rarity and speed runes** on the vehicle.
- **Next threshold:** how much quality or enchant power is still needed for one more step,
  and whether that step is reachable at all before the client cap at 56.16 km/h.
- **Share my setup:** copies a link that opens your exact setup in the online version.
  **Open link** loads such a link into the program. Making a link sends nothing anywhere:
  the whole setup is written in the link itself.
- **Formulas tab:** the formulas behind the result, with every vehicle, animal and trait
  value the calculator uses.

## Planned

- **Uphill slopes.** How much climbing slows a vehicle down. The current version reports
  top speed on flat ground or downhill, which is no faster than flat.
- **Under load.** How much a loaded vehicle slows down as the cargo fills up.

## How to use

1. Download the latest [Release](../../releases) and unzip it.
2. Double-click `WurmMaxSpeedCalculator.exe`. Nothing to install — no Python needed,
   no internet connection, nothing written outside the folder.

Windows SmartScreen warns about an unknown publisher the first time, because the `.exe`
is not code-signed: **More info → Run anyway**.

## Updating

Double-click `Update.exe`. It asks GitHub whether a newer release exists and, if so,
downloads it and replaces the files in the folder. Nothing in the folder is ever
deleted, so anything else you keep next to the calculator survives. Close the calculator
before updating; the updater says so if you forget.

`Update.exe` is the only part that touches the internet, and only while it runs. The
calculator itself never connects to anything.

## Running from source

The `.exe` is only a convenience wrapper. The calculator is a plain Python program with
**no dependencies at all** — standard library and Tkinter, which ships with CPython — so
it runs anywhere Python does: Windows, Linux, macOS.

- **Python 3.7 or newer** (3.9+ recommended)

```
cd source_code
python vehicle_calculator.py
```

The updater is Windows-only, since it replaces `.exe` files; from source you just pull
the repository instead.

## Building the .exe yourself

```
pip install pyinstaller
cd source_code
python build_exe.py
```

That produces both executables — the calculator and `Update.exe` — and writes the
finished distribution to [release/](release), together with the `version.txt` the
updater compares against the latest release tag. Drop an `icon.ico` into `source_code/`
and the build will use it for both.

## Licence

[GNU Affero General Public License v3](source_code/LICENSE).
