#!/usr/bin/env python3
"""Install a systemd user service and enable it at boot."""

import argparse
import os
from pathlib import Path
import pwd
import shutil
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("service", type=Path, help="path to a .service file")
    source = parser.parse_args().service
    if os.getuid() == 0:
        parser.error("run as the user who should own the service, without sudo")
    if not source.is_file() or source.suffix != ".service":
        parser.error("supply an existing .service file")
    if source.name.endswith("@.service"):
        parser.error("supply a concrete service unit, such as worker@main.service")

    user = pwd.getpwuid(os.getuid()).pw_name
    linger = subprocess.check_output(
        ["loginctl", "show-user", user, "--property=Linger", "--value"], text=True
    ).strip()
    if linger == "no":
        subprocess.run(["loginctl", "enable-linger", user], check=True)
    elif linger != "yes":
        raise SystemExit(f"Unexpected Linger value for {user}: {linger!r}")

    config = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    target = Path(config) / "systemd/user" / source.name
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists() or not source.samefile(target):
        shutil.copyfile(source, target)

    systemctl = ["systemctl", "--user"]
    subprocess.run([*systemctl, "daemon-reload"], check=True)
    subprocess.run([*systemctl, "enable", "--", target.name], check=True)
    subprocess.run([*systemctl, "restart", "--", target.name], check=True)
    print(f"Installed and started {target.name}. Lingering is enabled for {user}.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error))

