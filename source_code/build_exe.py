"""
build_exe.py - Build the Wurm Max Speed Calculator into a standalone .exe distribution.

Usage:
    python build_exe.py

Requires PyInstaller:
    pip install pyinstaller

The finished distribution is written to ../release/ : the .exe, its config file,
the licence and a short readme, ready to be zipped and attached to a Release.
"""

import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
APP_NAME = "WurmMaxSpeedCalculator"
ENTRY = "vehicle_calculator.py"
DIST_DIR = os.path.join(ROOT, "dist")
BUILD_DIR = os.path.join(ROOT, "build")
RELEASE_DIR = os.path.join(ROOT, "..", "release")
ICON = os.path.join(ROOT, "icon.ico")

# Copied next to the .exe so the distribution is self-contained.
STATIC_FILES = [
    "calculator_config.json",
    "LICENSE",
    "README.txt",
]


def read_version():
    """APP_VERSION out of the entry script, so the build never guesses the version."""
    with open(os.path.join(ROOT, ENTRY), encoding="utf-8") as f:
        match = re.search(r'^APP_VERSION\s*=\s*"([^"]+)"', f.read(), re.M)
    if not match:
        sys.exit(f"ERROR: no APP_VERSION found in {ENTRY}")
    return match.group(1)


def run_pyinstaller(version):
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--windowed",
        "--name", APP_NAME,
        "--distpath", DIST_DIR,
        "--workpath", BUILD_DIR,
        "--specpath", BUILD_DIR,
        "--noconfirm",
    ]
    if os.path.exists(ICON):
        cmd += ["--icon", ICON]
    else:
        print("NOTE: icon.ico not found - building with the default PyInstaller icon.")
    cmd.append(os.path.join(ROOT, ENTRY))

    print(f"Building {APP_NAME} {version} ...")
    subprocess.check_call(cmd, cwd=ROOT)


def assemble_release():
    if os.path.exists(RELEASE_DIR):
        for name in os.listdir(RELEASE_DIR):
            path = os.path.join(RELEASE_DIR, name)
            shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)
    else:
        os.makedirs(RELEASE_DIR)

    exe = os.path.join(DIST_DIR, APP_NAME + ".exe")
    if not os.path.exists(exe):
        sys.exit(f"ERROR: PyInstaller produced no {exe}")
    shutil.copy2(exe, RELEASE_DIR)

    for name in STATIC_FILES:
        src = os.path.join(ROOT, name)
        if os.path.exists(src):
            shutil.copy2(src, RELEASE_DIR)
        else:
            print(f"NOTE: {name} not found, skipped.")


def main():
    version = read_version()
    run_pyinstaller(version)
    assemble_release()
    out = os.path.normpath(RELEASE_DIR)
    size = os.path.getsize(os.path.join(out, APP_NAME + ".exe")) / (1024 * 1024)
    print(f"\nDone. {APP_NAME} {version} ({size:.1f} MB) is in {out}")
    print(f"Zip that folder as {APP_NAME}-{version}.zip for the GitHub Release.")


if __name__ == "__main__":
    main()
