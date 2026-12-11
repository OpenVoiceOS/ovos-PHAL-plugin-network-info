"""PHAL plugin that reports the IP addresses and Wi-Fi network of the device it runs on."""
import re
import subprocess
from shutil import which
from typing import Dict, Optional, Tuple

from ifaddr import get_adapters
from ovos_bus_client import Message
from ovos_plugin_manager.phal import PHALPlugin

PROC_WIRELESS = "/proc/net/wireless"
LINK_QUALITY_MAX = 70  # scale of the kernel link quality value


def get_ifaces() -> Dict[str, str]:
    """Map each non-loopback adapter name to its first IPv4 address."""
    res = {}
    for iface in get_adapters():
        if iface.name == "lo":
            continue
        for addr in iface.ips:
            if addr.is_IPv4:
                res[iface.nice_name] = addr.ip
                break
    return res


def _run(*cmd: str) -> str:
    try:
        return subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def _nmcli_wifi() -> Tuple[Optional[str], Optional[str]]:
    """SSID and signal of the active Wi-Fi connection, from NetworkManager."""
    for line in _run("nmcli", "-t", "-f", "active,ssid,signal", "dev", "wifi").splitlines():
        # terse mode escapes ":" inside the SSID as "\:"
        match = re.fullmatch(r"yes:(.*):(\d+)", line)
        if match:
            return match.group(1).replace("\\:", ":") or None, f"{match.group(2)}%"
    return None, None


def _proc_signal() -> Optional[str]:
    """Link quality of the first wireless interface, as a percentage."""
    try:
        with open(PROC_WIRELESS) as f:
            lines = f.read().splitlines()[2:]
    except OSError:
        return None
    if not lines:
        return None
    quality = float(lines[0].split()[2].rstrip("."))
    return f"{min(100, round(quality * 100 / LINK_QUALITY_MAX))}%"


def get_wifi() -> Tuple[Optional[str], Optional[str]]:
    """SSID and signal quality of the Wi-Fi network, or None for each unknown value."""
    ssid = _run("iwgetid", "-r") if which("iwgetid") else ""
    signal = _proc_signal()
    if (not ssid or signal is None) and which("nmcli"):
        nm_ssid, nm_signal = _nmcli_wifi()
        ssid = ssid or nm_ssid
        signal = signal if signal is not None else nm_signal
    return ssid or None, signal


class NetworkInfoPlugin(PHALPlugin):
    """Answers ``ovos.phal.network.info.get`` with the network state of this device."""

    def __init__(self, bus=None, config=None):
        super().__init__(bus=bus, name="ovos-phal-plugin-network-info", config=config or {})
        self.bus.on("ovos.phal.network.info.get", self.handle_get)

    def handle_get(self, message: Message):
        ssid, signal = get_wifi()
        self.bus.emit(message.response({"interfaces": get_ifaces(), "ssid": ssid, "signal": signal}))

    def shutdown(self):
        self.bus.remove("ovos.phal.network.info.get", self.handle_get)
        super().shutdown()
