# ios-wda-bridge

Control a USB-connected iPhone from **Windows** — no macOS, no Xcode, no Appium server.

A small, dependency-free toolkit built around [go-ios](https://github.com/danielpaulus/go-ios)
and a sideloaded [WebDriverAgent (WDA)](https://github.com/appium/WebDriverAgent):

```
Windows PC
├── go-ios  ── userspace tunnel (agent :28100) ──┐
│   ├── ios runwda                                │  USB
│   └── ios forward 8100 8100                     ▼
└── Python WDA client ── HTTP :8100 ──► WebDriverAgent (sideloaded)
                                          └── taps / swipes / keys / screenshots
```

## Why this exists

The usual iOS automation stacks assume a Mac: Xcode's `xcodebuild`, the XCTest runner,
Appium's XCUITest driver. On Windows people usually fall back to cloud devices.
This repo documents and packages a fully local alternative that works on iOS 17+
(verified on iOS 27.0.1 / iPhone 17-class hardware):

- `go-ios` provides the userspace tunnel and test-runner launch on Windows.
- WebDriverAgent is signed once with a free Apple ID via Sideloadly, then re-signed
  with `go-ios` to make the nested test bundle usable.
- A ~200-line Python client talks W3C WebDriver to WDA over a forwarded port.

## Prerequisites

1. iPhone on USB, **trusted** by the PC, Developer Mode enabled
   (`ios devmode reveal` then Settings → Privacy & Security → Developer Mode).
2. [go-ios](https://github.com/danielpaulus/go-ios) on `PATH` (`npm i -g go-ios`).
3. A signed WebDriverAgent installed on the device. The generic steps are in
   [SideTap's setup guide](https://github.com/ucsandman/SideTap/blob/main/docs/setup-windows.md):
   download an Appium `WebDriverAgentRunner-Runner.zip`, repackage it as an IPA,
   sign/install with Sideloadly using a free Apple ID, trust the developer profile,
   then run `phone-harness fix-input` (or re-sign the nested `.xctest` yourself) so
   touch injection works.
4. Python 3.8+ (standard library only).

Find the signed bundle id after installation:

```bat
ios apps | findstr /i WebDriverAgent
```

It looks like `com.facebook.WebDriverAgentRunner.xctrunner.<TEAMID>`.

## Quickstart

```bat
REM 1. terminal A — userspace tunnel (keep running)
set GO_IOS_AGENT_PORT=28100
ios tunnel start --userspace

REM 2. terminal B — start the WDA runner (keep running)
set GO_IOS_AGENT_PORT=28100
ios runwda --bundleid=com.facebook.WebDriverAgentRunner.xctrunner.<TEAMID> ^
           --testrunnerbundleid=com.facebook.WebDriverAgentRunner.xctrunner.<TEAMID> ^
           --xctestconfig=WebDriverAgentRunner.xctest

REM 3. terminal C — forward WDA's port 8100
set GO_IOS_AGENT_PORT=28100
ios forward 8100 8100

REM 4. drive it
curl http://127.0.0.1:8100/status
python examples/demo.py shot screen.png
python examples/demo.py tap 200 400
```

On PowerShell, use `scripts/start-tunnel.ps1`, `scripts/start-wda.ps1` and
`scripts/forward.ps1` (run with `-ExecutionPolicy Bypass`).

## Python API

```python
from wda_bridge import WDAClient

wda = WDAClient()                 # http://127.0.0.1:8100
wda.tap(200, 400)                 # points, not pixels
wda.swipe(200, 700, 200, 250)     # scroll up
wda.touch_and_hold(200, 400)      # long-press (opens iOS context menus)
wda.keys("hello")                 # type text
wda.press_button("home")
wda.screenshot("screen.png")
```

Coordinates are **points** (e.g. 390×844 on a 1170×2532 screen — divide pixels by 3).
The client never waits for app quiescence by default: WDA's idle-wait is what makes
taps hang on pages that animate or refresh continuously (see troubleshooting).

## Battle-tested pitfalls

Every entry below happened in production on a real Windows 11 + iPhone setup:

| Symptom | Root cause | Fix |
|---|---|---|
| `Login failed (-22406)` in Sideloadly | Apple-side rate limit / stale anisette, not necessarily a wrong password | Wait 10+ min, or change the password; retry |
| `macho sign/edit failed (-40)` on `…xctest.dSYM` | Sideloadly 0.72 chokes on the nested dSYM bundle | Rebuild the IPA without `*.dSYM` entries ([issue #14](https://github.com/ucsandman/SideTap/issues/14)) |
| `PackageExtractionFailed` on a repacked IPA | `Compress-Archive` produces an archive Sideloadly rejects | Rebuild with Python `zipfile`, preserving entries |
| `missing tunnel address and RSD port` | Tunnel agent listens on 28100, go-ios looks there only with `GO_IOS_AGENT_PORT=28100` | Set the env var for every `ios` command |
| `x509: certificate signed by unknown authority` (gs.apple.com) | Apple Root CA not in the Windows store; `ios image auto` fails | DDI is often already mounted on iOS 27; verify with the screenshot service instead of importing a CA |
| WDA session/actions time out; screenshots still work | WDA waits for the app to be idle ("quiescence") before gestures; auto-refreshing pages never go idle, and one timed-out gesture wedges the session | Create the session with `shouldWaitForQuiescence: false`; if already wedged, restart `runwda` and recreate forwards |
| `POST /wda/tap/0` → 404 | Removed from modern WDA | Use W3C `POST /session/{id}/actions` pointer gestures |
| Phone can't open the PC's `http.server`; server log shows no requests | Windows Firewall rules match the **exact exe path** — the venv `python.exe` is a different file from the base one, and USB tethering is a Public network | Serve with an allowed interpreter, or add a rule for the real exe (`docs/TROUBLESHOOTING.md` §12) |
| Long-press never opens the iOS context menu ("Save to Photos") | A W3C pointerDown + pause is too smooth for iOS long-press detection | `WDAClient.touch_and_hold()` → `/wda/touchAndHold` |
| PowerShell reports the script "is disabled on this system" | Execution policy | `powershell -ExecutionPolicy Bypass -File script.ps1` |

More detail: [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

## Layout

```
wda_bridge/client.py   W3C WebDriver client for WDA (stdlib only)
wda_bridge/goios.py    thin wrappers around go-ios (tunnel/forward/runwda/launch)
scripts/*.ps1          Windows PowerShell helpers
examples/demo.py       CLI demo: shot / tap / swipe / keys / button
examples/serve_photos.py  serve a folder so the iPhone can save images into Photos
docs/TROUBLESHOOTING.md  the full post-mortem
```

## Scope and ethics

Use this only on devices you own or are explicitly authorized to automate
(QA labs, your own phone, accessibility tooling). WebDriverAgent is a testing
tool; do not use it to bypass platform security or automate third-party
accounts without consent.

## License

MIT — see [LICENSE](LICENSE).
