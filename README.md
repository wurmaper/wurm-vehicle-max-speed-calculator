# Wurm Max Speed Calculator

Works out the top speed of a hitched vehicle in the sandbox game **Wurm Online** — cart,
wagon, chariot and the rest — and shows it both in km/h and in the steps the client
actually displays.

**[Use it online](https://wurmaper.github.io/wurm-vehicle-max-speed-calculator/)**, on a computer or a phone.
Nothing to install.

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
- **Saved setups:** slots kept in your browser.
- **Share my setup:** copies a link that opens your exact setup.
  Making a link sends nothing anywhere:
  the whole setup is written in the link itself.
- **Formulas:** the formulas behind the result, with every vehicle, animal and trait
  value the calculator uses.

## Planned

- **Uphill slopes.** How much climbing slows a vehicle down. The current version reports
  top speed on flat ground or downhill, which is no faster than flat.
- **Under load.** How much a loaded vehicle slows down as the cargo fills up.

## Files

- `calculator.js` - the formula and all values
- `setups.js` - setups as short text, for links and for the slots saved in the browser. The ids must not change: people
  have saved links that use them.
- `app.js`, `index.html`, `style.css` - the page

No build step and no dependencies: open `index.html` in a browser to run it locally.

There used to be a Windows `.exe` written in Python as well. It is discontinued: 1.3.0 was the last version, and only
the online version gets updates. Its source is under the tag [v1.3.0](../../tree/v1.3.0).

## Licence

[GNU Affero General Public License v3](LICENSE).
