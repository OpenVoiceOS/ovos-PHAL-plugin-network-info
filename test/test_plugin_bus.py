"""FakeBus round trip for the network info request."""
from unittest.mock import patch

from ovos_bus_client import Message
from ovos_utils.fakebus import FakeBus

import ovos_phal_plugin_network_info as mod
from ovos_phal_plugin_network_info import NetworkInfoPlugin


def _ask(ifaces, wifi):
    bus = FakeBus()
    responses = []
    bus.on("ovos.phal.network.info.get.response", responses.append)
    with patch.object(mod, "get_ifaces", return_value=ifaces), \
            patch.object(mod, "get_wifi", return_value=wifi):
        plugin = NetworkInfoPlugin(bus=bus)
        bus.emit(Message("ovos.phal.network.info.get", context={"session": {"session_id": "s1"}}))
        plugin.shutdown()
    assert len(responses) == 1
    return responses[0]


def test_round_trip_payload():
    response = _ask({"eth0": "192.168.1.10", "wlan0": "10.0.0.7"}, ("HomeNet", "71%"))
    assert response.data == {
        "interfaces": {"eth0": "192.168.1.10", "wlan0": "10.0.0.7"},
        "ssid": "HomeNet",
        "signal": "71%",
    }
    assert response.context["session"]["session_id"] == "s1"


def test_no_wifi_gives_null():
    response = _ask({"eth0": "192.168.1.10"}, (None, None))
    assert response.data == {"interfaces": {"eth0": "192.168.1.10"}, "ssid": None, "signal": None}


class _Ip:
    def __init__(self, ip, v4=True):
        self.ip, self.is_IPv4 = ip, v4


class _Adapter:
    def __init__(self, name, ips):
        self.name = self.nice_name = name
        self.ips = ips


def test_get_ifaces_rules():
    adapters = [
        _Adapter("lo", [_Ip("127.0.0.1")]),
        _Adapter("eth0", [_Ip("fe80::1", False), _Ip("192.168.1.10"), _Ip("192.168.1.11")]),
        _Adapter("down0", []),
        _Adapter("v6only", [_Ip("fe80::2", False)]),
    ]
    with patch.object(mod, "get_adapters", return_value=adapters):
        assert mod.get_ifaces() == {"eth0": "192.168.1.10"}


def test_wifi_from_iwgetid_and_proc(tmp_path):
    proc = tmp_path / "wireless"
    proc.write_text("Inter-| sta-|   Quality\n face | tus | link level noise\n"
                    " wlan0: 0000   35.  -75.  -256        0      0      0      0      0        0\n")
    with patch.object(mod, "PROC_WIRELESS", str(proc)), \
            patch.object(mod, "which", return_value="/usr/bin/x"), \
            patch.object(mod, "_run", return_value="HomeNet"):
        assert mod.get_wifi() == ("HomeNet", "50%")


def test_wifi_falls_back_to_nmcli(tmp_path):
    nmcli = "no:Other:20\nyes:Cafe\\: Free:64\n"
    with patch.object(mod, "PROC_WIRELESS", str(tmp_path / "missing")), \
            patch.object(mod, "which", side_effect=lambda c: "/x" if c == "nmcli" else None), \
            patch.object(mod, "_run", return_value=nmcli):
        assert mod.get_wifi() == ("Cafe: Free", "64%")


def test_wifi_unavailable(tmp_path):
    with patch.object(mod, "PROC_WIRELESS", str(tmp_path / "missing")), \
            patch.object(mod, "which", return_value=None):
        assert mod.get_wifi() == (None, None)
