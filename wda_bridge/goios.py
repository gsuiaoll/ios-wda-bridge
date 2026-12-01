"""Thin helpers around the go-ios CLI (https://github.com/danielpaulus/go-ios).

All helpers keep the important Windows quirk front and centre: the userspace
tunnel agent listens on port 28100 by default, and every go-ios command that
uses the tunnel must see ``GO_IOS_AGENT_PORT=28100``.
"""

import os
import shutil
import subprocess

DEFAULT_AGENT_PORT = int(os.environ.get("GO_IOS_AGENT_PORT", "28100"))


def _exe(ios_exe=None):
    return ios_exe or shutil.which("ios") or "ios"


def _env(agent_port):
    env = os.environ.copy()
    env["GO_IOS_AGENT_PORT"] = str(agent_port)
    return env


def run(args, ios_exe=None, agent_port=DEFAULT_AGENT_PORT, timeout=None):
    """Run a go-ios command and return (returncode, stdout, stderr)."""
    cmd = [_exe(ios_exe)] + list(args)
    proc = subprocess.run(
        cmd,
        capture_output=True,
        env=_env(agent_port),
        timeout=timeout,
    )
    return (
        proc.returncode,
        proc.stdout.decode("utf-8", "replace"),
        proc.stderr.decode("utf-8", "replace"),
    )


def list_devices(ios_exe=None, agent_port=DEFAULT_AGENT_PORT):
    return run(["list"], ios_exe=ios_exe, agent_port=agent_port, timeout=30)


def list_apps(ios_exe=None, agent_port=DEFAULT_AGENT_PORT):
    """List installed apps; grep for WebDriverAgent to find the signed bundle id."""
    return run(["apps"], ios_exe=ios_exe, agent_port=agent_port, timeout=30)


def launch(bundle_id, ios_exe=None, agent_port=DEFAULT_AGENT_PORT):
    return run(["launch", bundle_id], ios_exe=ios_exe, agent_port=agent_port, timeout=30)


def kill(bundle_id, ios_exe=None, agent_port=DEFAULT_AGENT_PORT):
    return run(["kill", bundle_id], ios_exe=ios_exe, agent_port=agent_port, timeout=30)


# ---------------------------------------------------------------- long-running


def start_tunnel(ios_exe=None, agent_port=DEFAULT_AGENT_PORT, log_path="tunnel.log"):
    """Start `ios tunnel start --userspace` in the background."""
    out = open(log_path, "ab")
    return subprocess.Popen(
        [_exe(ios_exe), "tunnel", "start", "--userspace"],
        env=_env(agent_port),
        stdout=out,
        stderr=subprocess.STDOUT,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def start_wda(bundle_id, ios_exe=None, agent_port=DEFAULT_AGENT_PORT,
              log_path="runwda.log", xctestconfig="WebDriverAgentRunner.xctest"):
    """Start `ios runwda` in the background. The bundle id is usually
    ``com.facebook.WebDriverAgentRunner.xctrunner.<TEAMID>``."""
    out = open(log_path, "ab")
    return subprocess.Popen(
        [
            _exe(ios_exe),
            "runwda",
            f"--bundleid={bundle_id}",
            f"--testrunnerbundleid={bundle_id}",
            f"--xctestconfig={xctestconfig}",
        ],
        env=_env(agent_port),
        stdout=out,
        stderr=subprocess.STDOUT,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def start_forward(host_port, target_port, ios_exe=None,
                  agent_port=DEFAULT_AGENT_PORT, log_path="forward.log"):
    """Forward a host port to the same (or another) device port."""
    out = open(log_path, "ab")
    return subprocess.Popen(
        [_exe(ios_exe), "forward", str(host_port), str(target_port)],
        env=_env(agent_port),
        stdout=out,
        stderr=subprocess.STDOUT,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
