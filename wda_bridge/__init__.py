"""ios-wda-bridge: control a USB-connected iPhone from Windows via WebDriverAgent."""

from .client import WDAClient, WDAError

__all__ = ["WDAClient", "WDAError"]
__version__ = "0.1.0"
