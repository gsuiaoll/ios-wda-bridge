# Troubleshooting: Windows → iPhone automation

Everything here was observed on a real setup: Windows 11, iPhone on iOS 27.0.1,
go-ios 1.3.2, Sideloadly 0.72, WDA 17.1.10, Python 3.12.

## 1. Sideloadly login fails with `-22406`

**Symptom**

```
Login failed (-22406)
```

**What it is**

This is Apple's authentication layer failing — rate limiting, anisette data
issues, or a stale session. It is **not** proof that the password is wrong.

**What worked**

1. Stop retrying for 10+ minutes (attempts make it worse).
2. Change the Apple ID password, then log in with the new one.
3. Enter the 2FA code promptly; the dialog closes quickly.

Do not try to extract credentials from Apple/iTunes/Sideloadly stores — ask the
owner of the Apple ID to type the password into the Sideloadly dialog.

## 2. `macho sign/edit failed (-40)` — nested `.dSYM`

**Symptom**

```
SignBinary(.../WebDriverAgentRunner.xctest.dSYM/Contents/Resources/DWARF/WebDriverAgentRunner):
macho sign/edit failed (-40)
```

**Cause**

Sideloadly 0.72 tries to re-sign the `.dSYM` debug bundle inside the test bundle
and fails. This is [SideTap issue #14](https://github.com/ucsandman/SideTap/issues/14).

**Fix**

Rebuild the IPA keeping every entry except anything containing `dSYM`:

```python
import zipfile

src = zipfile.ZipFile("WebDriverAgent.orig.ipa")
dst = zipfile.ZipFile("WebDriverAgent.clean.ipa", "w", zipfile.ZIP_DEFLATED)
for info in src.infolist():
    if "dSYM" in info.filename:
        continue
    dst.writestr(info, src.read(info.filename),
                 compress_type=zipfile.ZIP_DEFLATED)
dst.close()
```

Load the rebuilt IPA into Sideloadly again. Do not delete the real `.xctest`
bundle — only the dSYM.

## 3. `PackageExtractionFailed` after repacking

`Compress-Archive` (PowerShell) produced a zip Sideloadly refuses, even though
both archives looked valid to Python's `zipfile`. Build the IPA with Python
`zipfile` as shown above; the issue is the archive layout/metadata, not the files.

## 4. go-ios cannot mount the developer image (`x509`)

**Symptom**

```
ios image auto
... x509: certificate signed by unknown authority
```

go-ios verifies Apple's TSS server with the Windows certificate store, which may
not contain the Apple Root CA. Importing it system-wide is intrusive — don't do
that as a first step.

On iOS 17+ the Developer Disk Image is often delivered as a cryptex and is
already mounted. Check functionality instead of trust:

```bat
ios image list
```

A missing "signature" field on iOS 27 is a false negative. If screenshots and WDA
work, the DDI is mounted; ignore this error.

## 5. `missing tunnel address and RSD port`

The userspace tunnel agent listens on **28100**. go-ios's default lookup is
60105, which Hyper-V likes to reserve.

```bat
set GO_IOS_AGENT_PORT=28100
ios tunnel start --userspace
```

Set `GO_IOS_AGENT_PORT=28100` for **every** subsequent `ios` command
(`runwda`, `forward`, `launch`, `image`, …).

## 6. WDA taps hang forever (the quiescence trap)

**Symptom**

- `POST /session/{id}/actions` times out after 30 s.
- Afterwards even `GET /sessions` and `POST /session` time out.
- `GET /screenshot` still works, so the tunnel is fine.

**Cause**

XCUITest only synthesizes touches once the app reports itself idle
("quiescence"). Pages with a live countdown, a ticker, or constant animation
never go idle. The gesture request blocks, and a timed-out gesture leaves the
WDA session wedged.

**Fix**

1. Create sessions with the wait disabled:

   ```json
   {"capabilities": {"alwaysMatch": {"shouldWaitForQuiescence": false}}}
   ```

2. If the session is already wedged, restart the runner and recreate the forward:

   ```bat
   powershell -ExecutionPolicy Bypass -File scripts\stop-wda.ps1
   powershell -ExecutionPolicy Bypass -File scripts\start-wda.ps1 -BundleId <id>
   powershell -ExecutionPolicy Bypass -File scripts\forward.ps1
   ```

   A new `runwda` alone is not always enough: the port forward can also be stale
   after the phone is unplugged or the machine sleeps. Recreate both.

3. On very busy pages, use the W3C actions endpoint only (not `/wda/tap/0`).

## 7. Legacy tap endpoints return 404

`POST /wda/tap/0` and friends are gone. Use:

```
POST /session/{sid}/actions
```

with a pointer source (`pointerType: "touch"`). See `wda_bridge/client.py`.

## 8. Coordinate systems

- `/screenshot` returns **device pixels** (e.g. 1170×2532 on a 390×844 pt screen).
- Gestures take **points**.
- `points = pixels / screen_scale` (typically 3).
- When you view a downscaled screenshot, convert back: `points = displayed_px * point_size / displayed_size`.

## 9. PowerShell refuses to run the scripts

```
... cannot be loaded because running scripts is disabled on this system
```

Run with `powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-wda.ps1 ...`
or set a user-scope policy.

## 10. Encoding garbage in subprocess output on Chinese Windows

`netstat`/`tasklist` emit GBK, go-ios emits UTF-8. Capturing mixed tools in
Python text mode raises `UnicodeDecodeError`. Capture bytes and decode with
`errors="replace"`, as `wda_bridge/goios.py` does.

## 11. Free Apple ID signatures expire every 7 days

Re-run `phone-harness fix-input` (SideTap) or re-sign/reinstall WDA with
Sideloadly. The phone must be **unlocked** during the install step.

## 12. The iPhone cannot open `http://<pc-ip>:8765/` (file transfer)

**Symptom**

- Safari on the phone shows "Safari cannot open the page because the server
  stopped responding" (or just spins forever).
- The PC-side server log shows **zero** requests — the phone's packets never
  arrive, they are dropped before the process sees them.
- `curl http://127.0.0.1:8765/` works fine on the PC.

**Cause**

Windows Firewall inbound allow rules are matched against the **exact exe path**
of the listening process. A rule created for the base interpreter

```
C:\Users\<you>\AppData\Local\Programs\Python\Python312\python.exe
```

does **not** apply to a copy of `python.exe` inside a virtualenv
(`C:\Users\<you>\.venvs\<env>\Scripts\python.exe`), even though both are
"python". The venv listener is silently blocked. A second trap: the USB
tethering adapter is often classified as a **Public** network, so rules scoped
to Private only still block it.

Diagnosis:

```powershell
Get-NetFirewallRule -DisplayName '*python*' |
  Select-Object DisplayName, Direction, Action, Profile, Enabled
Get-NetFirewallRule -DisplayName '*python*' |
  Get-NetFirewallApplicationFilter | Select-Object Program
Get-NetConnectionProfile | Select-Object InterfaceAlias, NetworkCategory
```

**Fix (no admin needed)**

Serve the files with an interpreter that already has an allow rule — the base
Python, not the venv one:

```bat
"C:\Users\<you>\AppData\Local\Programs\Python\Python312\python.exe" ^
  -m http.server 8765 --bind 0.0.0.0
```

or use the helper, which prints every LAN URL to try:

```bat
python examples\serve_photos.py .\photos
```

**Fix (with admin)** — add a rule for the real exe on the real profiles:

```bat
netsh advfirewall firewall add rule name="python-http-dev" ^
  dir=in action=allow program="C:\path\to\python.exe" ^
  protocol=TCP localport=8765 profile=private,public
```

Once TCP gets through, the iPhone flow is: open the directory listing in
Safari → long-press the image → 儲存到照片 / **Save to Photos**. Drive the
long-press with `WDAClient.touch_and_hold` (see #13).

## 13. Long-press does not open the iOS context menu

Synthesizing `pointerDown` → `pause(1200ms)` → `pointerUp` via W3C actions
does **not** trigger iOS's context menu — the synthesized hold is too smooth,
menus don't appear. Use WDA's dedicated endpoint instead:

```python
wda.touch_and_hold(x, y, duration=1.5)   # POST /session/{sid}/wda/touchAndHold
```

That opens Safari's image menu (`分享`, `儲存到照片`, `拷貝`, …); a normal
`tap` on the menu item completes the save.

Two practical notes:

- Tapping a thumbnail in an app's photo picker right after the picker opens
  can be swallowed while the sheet is still animating — wait ~1s or retry
  once.
- When a system keyboard is up, in-page buttons move; take a fresh screenshot
  before computing the tap point.
