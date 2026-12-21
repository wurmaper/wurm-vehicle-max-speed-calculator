"""
build_exe.py - Build the Wurm Max Speed Calculator distribution.

Produces two executables:
    WurmMaxSpeedCalculator.exe   the calculator itself (windowed, no console)
    Update.exe                   the updater (console, prints its progress)

Usage:
    python build_exe.py

Requires PyInstaller:
    pip install pyinstaller

The finished distribution is written to ../release/ , ready to be zipped and
attached to a GitHub Release.
"""

import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
ENTRY = "vehicle_calculator.py"
APP_NAME = "WurmMaxSpeedCalculator"
UPDATER_ENTRY = "updater.py"
UPDATER_NAME = "Update"
DIST_DIR = os.path.join(ROOT, "dist")
BUILD_DIR = os.path.join(ROOT, "build")
RELEASE_DIR = os.path.join(ROOT, "..", "release")
ICON = os.path.join(ROOT, "icon.ico")

# Copied next to the .exe files so the distribution is self-contained.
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


def check_updater_repo():
    """The updater hard-codes the repo it downloads from; a typo there would send
    every user to the wrong releases page, so fail the build instead."""
    with open(os.path.join(ROOT, UPDATER_ENTRY), encoding="utf-8") as f:
        match = re.search(r'^GITHUB_REPO\s*=\s*"([^"]+)"', f.read(), re.M)
    if not match or match.group(1).count("/") != 1:
        sys.exit(f"ERROR: GITHUB_REPO in {UPDATER_ENTRY} is missing or malformed")
    return match.group(1)


def run_pyinstaller(entry, name, windowed):
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--windowed" if windowed else "--console",
        "--name", name,
        "--distpath", DIST_DIR,
        "--workpath", BUILD_DIR,
        "--specpath", BUILD_DIR,
        "--noconfirm",
    ]
    if os.path.exists(ICON):
        cmd += ["--icon", ICON]
    cmd.append(os.path.join(ROOT, entry))
    print(f"Building {name}.exe ...")
    subprocess.check_call(cmd, cwd=ROOT)


def assemble_release(version):
    if os.path.exists(RELEASE_DIR):
        for item in os.listdir(RELEASE_DIR):
            path = os.path.join(RELEASE_DIR, item)
            shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)
    else:
        os.makedirs(RELEASE_DIR)

    for name in (APP_NAME, UPDATER_NAME):
        exe = os.path.join(DIST_DIR, name + ".exe")
        if not os.path.exists(exe):
            sys.exit(f"ERROR: PyInstaller produced no {exe}")
        shutil.copy2(exe, RELEASE_DIR)

    for name in STATIC_FILES:
        src = os.path.join(ROOT, name)
        if os.path.exists(src):
            shutil.copy2(src, RELEASE_DIR)
        else:
            print(f"NOTE: {name} not found, skipped.")

    # Update.exe compares this against the latest GitHub release tag.
    with open(os.path.join(RELEASE_DIR, "version.txt"), "w", encoding="utf-8") as f:
        f.write(version + "\n")


def main():
    version = read_version()
    repo = check_updater_repo()
    if not os.path.exists(ICON):
        print("NOTE: icon.ico not found - building with the default PyInstaller icon.")

    run_pyinstaller(ENTRY, APP_NAME, windowed=True)
    run_pyinstaller(UPDATER_ENTRY, UPDATER_NAME, windowed=False)
    assemble_release(version)

    out = os.path.normpath(RELEASE_DIR)
    size = sum(
        os.path.getsize(os.path.join(out, f)) for f in os.listdir(out)
    ) / (1024 * 1024)
    print(f"\nDone. Version {version} ({size:.1f} MB) is in {out}")
    print(f"Update.exe will look for newer releases at github.com/{repo}")
    print(f"Zip that folder as {APP_NAME}-{version}.zip for the GitHub Release.")


if __name__ == "__main__":
    main()
