Wurm Max Speed Calculator 1.1.0
===============================

Works out the top speed of a hitched vehicle in Wurm Online: cart, wagon,
chariot and the rest, with the animals, their traits, horseshoes, runes and
rarity all taken into account. The result is given in km/h and in the steps
the client actually shows.

HOW TO RUN
    Double-click WurmMaxSpeedCalculator.exe. Nothing to install - no Python
    needed, no internet connection, nothing written outside this folder.

    Windows SmartScreen may warn about an unknown publisher the first time,
    because the .exe is not code-signed. "More info" -> "Run anyway".

UPDATING
    Double-click Update.exe. It asks GitHub whether a newer release exists
    and, if so, downloads it and replaces the files in this folder. Your
    settings in calculator_config.json are kept as they are, and nothing in
    this folder is ever deleted. Close the calculator before updating.

    Update.exe is the only part that uses the internet, and only while it
    runs. The calculator itself never connects to anything.

FILES
    WurmMaxSpeedCalculator.exe   the program
    Update.exe                   downloads and installs newer releases
    calculator_config.json       animal strengths and trait bonuses; the
                                 Settings tab writes your changes back here
    version.txt                  which version this folder holds; Update.exe
                                 compares it against the latest release
    LICENSE                      GNU Affero General Public License v3

SOURCE
    https://github.com/wurmaper/wurm-vehicle-max-speed-calculator
