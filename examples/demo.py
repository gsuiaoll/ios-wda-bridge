"""Tiny CLI around WDAClient.

Usage:
  python examples/demo.py shot screen.png
  python examples/demo.py tap 200 400
  python examples/demo.py swipe 200 700 200 250
  python examples/demo.py keys "hello world"
  python examples/demo.py button home
  python examples/demo.py status
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from wda_bridge import WDAClient  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default=os.environ.get("WDA_URL", "http://127.0.0.1:8100"))
    parser.add_argument("command", choices=["shot", "tap", "swipe", "keys", "button", "status"])
    parser.add_argument("args", nargs="*")
    ns = parser.parse_args()

    wda = WDAClient(ns.url)

    if ns.command == "shot":
        print(wda.screenshot(ns.args[0] if ns.args else "screen.png"))
    elif ns.command == "tap":
        print(wda.tap(int(ns.args[0]), int(ns.args[1])))
    elif ns.command == "swipe":
        print(wda.swipe(*map(int, ns.args[:4])))
    elif ns.command == "keys":
        print(wda.keys(ns.args[0]))
    elif ns.command == "button":
        print(wda.press_button(ns.args[0] if ns.args else "home"))
    elif ns.command == "status":
        print(wda.status())


if __name__ == "__main__":
    main()
