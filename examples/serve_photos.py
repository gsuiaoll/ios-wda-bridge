r"""Serve a folder over HTTP so the iPhone can save images into Photos.

WDA can drive touches but cannot write into the camera roll. The reliable
route is:

  1. run this script on the PC          python examples/serve_photos.py .\photos
  2. open the printed URL in iPhone Safari (USB tethering or same Wi-Fi)
  3. long-press the image  ->  儲存到照片 / Save to Photos

The long-press must be driven with ``WDAClient.touch_and_hold`` (WDA's
``/wda/touchAndHold``). A W3C pointerDown + pause does not open the iOS
context menu.

If the phone reports "server stopped responding" and this process prints no
request lines, the Windows firewall is dropping the connection — see the
"File transfer PC -> iPhone" section in docs/TROUBLESHOOTING.md.
"""

import argparse
import functools
import socket
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer


class QuietHandler(SimpleHTTPRequestHandler):
    """SimpleHTTPRequestHandler that logs one line per request (default is fine,
    but we make the log explicit about the client address so a firewall block
    is obvious: zero lines = the phone never reached the server)."""

    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))


def lan_addresses():
    """Best-effort list of this machine's IPv4 addresses, hotspot first."""
    out = []
    try:
        host = socket.gethostname()
        for info in socket.getaddrinfo(host, None, socket.AF_INET):
            ip = info[4][0]
            if ip not in out and not ip.startswith("127."):
                out.append(ip)
    except OSError:
        pass
    # iPhone USB tethering hands the PC a 172.20.10.x address
    out.sort(key=lambda ip: not ip.startswith("172.20.10."))
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", help="folder to serve")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--bind", default="0.0.0.0")
    ns = parser.parse_args()

    handler = functools.partial(QuietHandler, directory=ns.directory)
    httpd = ThreadingHTTPServer((ns.bind, ns.port), handler)

    print(f"serving {ns.directory} on port {ns.port}")
    for ip in lan_addresses() or ["<your-ip>"]:
        print(f"  http://{ip}:{ns.port}/")
    print("if the phone cannot connect, check the Windows firewall rule for")
    print("THIS interpreter's exe path (venv python is a different path!)")
    sys.stdout.flush()

    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        httpd.shutdown()


if __name__ == "__main__":
    main()
