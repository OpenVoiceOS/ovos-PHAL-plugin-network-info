# ovos-PHAL-plugin-network-info

PHAL plugin for [OpenVoiceOS](https://openvoiceos.com). It reports the IP addresses and the
Wi-Fi network of the device it runs on. Skills such as
[ovos-skill-ip](https://github.com/OpenVoiceOS/ovos-skill-ip) can ask for this data over the
messagebus. A skill that reads the network interfaces itself reports the address of the
machine that runs the skill. On a HiveMind satellite, that machine is the server. This plugin
runs on the satellite, so the answer is the address of the satellite.

## Install

```bash
uv pip install --prerelease=allow ovos-phal-plugin-network-info
```

The plugin loads when `ovos-phal` starts. It needs no configuration.

## Bus API

The plugin uses the `message.response()` convention. `bus.wait_for_response` works across
HiveMind sessions.

| Request | Request data | Response | Response data |
| :--- | :--- | :--- | :--- |
| `ovos.phal.network.info.get` | none | `ovos.phal.network.info.get.response` | `{"interfaces": {name: ipv4}, "ssid": str or null, "signal": str or null}` |

- `interfaces` maps the name of each network adapter to its first IPv4 address. The loopback
  adapter `lo` is not in the list.
- `ssid` is the name of the Wi-Fi network, or `null` when the device has no Wi-Fi connection.
- `signal` is the link quality as a percentage, for example `"71%"`, or `null` when unknown.

The plugin does not scan and does not need root. It reads the SSID with `iwgetid -r` and the
link quality from `/proc/net/wireless`. When one of them is not available, it uses
`nmcli -t -f active,ssid,signal dev wifi`.

Example:

```json
{"interfaces": {"eth0": "192.168.1.10"}, "ssid": "HomeNet", "signal": "71%"}
```

## HiveMind

On the HiveMind server, allow the satellite to send the response message:

```bash
hivemind-core allow-msg ovos.phal.network.info.get.response <node_id>
```

The satellite must also accept the request. Run this on the server when the skill runs there.

## Test

```bash
uv pip install -e ".[test]"
pytest test
```
