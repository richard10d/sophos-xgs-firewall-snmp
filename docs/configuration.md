# Configuration reference

[← Back to the README](../README.md)


Set these on the host to override. Context macros scope to one interface or tunnel.

| Macro | Default | Purpose |
|---|---|---|
| `{$NET.IF.CONTROL:"Port7"}` | 1 | 0 silences link alerts for one port |
| `{$NET.IF.DOWN.TIME}` | 2m | Port must be down this long |
| `{$NET.IF.LINK.SEEN.WINDOW}` | 30d | *Link down* fires only for a port that had link within this window. Ports that were never connected, such as empty bridge members or spare ports, stay quiet without any macro. The alert stays open until the link returns; close it by hand if a cable was removed on purpose. |
| `{$NET.IF.CHILD.DOWN.TIME}` | 3m | VLAN window; keep it longer than the port window |
| `{$SFOS.VPN.CONTROL:"name"}` | 1 | 0 silences one tunnel |
| `{$SFOS.UPLINK.WINDOW}` | 2m | The Zabbix uplink counts as up if it answered within this time |
| `{$SFOS.WAN2.ADDRESS}` / `{$SFOS.WAN2.CHECK}` (also WAN3, WAN4) | empty / 0 | Address of each extra WAN; set its check to 1 to ping it too. WAN1 is the host address |
| `{$SFOS.OUTAGE.DISASTER.TIME}` | 10m | Every enabled WAN unreachable this long raises *Unavailable by ICMP ping for 10m* (Disaster) |
| `{$SFOS.WAN.DOWN.HIGH.TIME}` | 1h | One WAN unreachable this long, while the firewall answers on another WAN, raises that WAN's High alert |
| `{$SFOS.NODATA.TIME}` | 15m | No stored ICMP or SNMP value for this long raises *No ICMP data* or *No SNMP data* (collection stopped on the proxy or server) |
| `{$ICMP.LOSS.WARN:"WAN2"}` | 20 | Packet loss (%) over 5 minutes before a Warning, per WAN (`WAN1` to `WAN4`) |
| `{$ICMP.RESPONSE.TIME.WARN:"WAN2"}` | 0.15 | Average response time in seconds over 5 minutes before a Warning, per WAN; raise it for LTE or satellite |
| `{$SFOS.VPN.NAME.REGEX}` | `^([A-Za-z]+)([0-9]+)_([A-Za-z]+)([0-9]+)$` | Tunnel naming convention: local site, local WAN, peer site, peer WAN |
| `{$SFOS.VPN.GROUP}` | empty | VPN correlation group, e.g. a Client code; tunnels are only tied to peer firewalls with the same group. Empty = no peer correlation |
| `{$SFOS.VPN.PEER.WINDOW}` | 3m | A peer WAN counts as reachable if it answered ping within this time |
| `{$NET.IF.ERRORS.WARN:"Port2"}` / `{$NET.IF.DISCARDS.WARN:"Port2"}` | 2 / 10 | Errors / **outbound** discarded packets per second, sustained 5 minutes, before a Warning. Outbound discards mean a full send queue (congestion) |
| `{$NET.IF.IN.DISCARDS.WARN:"Port2"}` | 0 | Inbound discards per second before a Warning; 0 = never. Inbound discards are normal on Sophos: Linux counts traffic the firewall doesn't handle (LLDP, spanning tree, IPv6 when it's off, VLAN tags not configured on the port) as discards. They're still collected and graphed |
| `{$NET.IF.VPN.MATCHES}` | `^reds[0-9]+$` | Interfaces that are VPN tunnels but report as Ethernet (RED); link state and traffic only |
| `{$SFOS.SERVICE.EXPECTED:"ips"}` | 0 | 1 = alert when that service isn't running. Contexts: dns, ha, ips, sslvpn, ipsec, database, network, av, webserver, ntp, logging, ssh |
| `{$SFOS.SIG.IPS.MAXAGE}` / `{$SFOS.SIG.IPS.CHECK}` | 7d / 1 | Alert if the IPS signature version hasn't changed for this long while the IPS service runs; 0 turns it off |
| `{$SFOS.SIG.WEBCAT.MAXAGE}` / `{$SFOS.SIG.WEBCAT.CHECK}` | 14d / 0 | The same for web filter categories; off by default, set the check to 1 on firewalls with Web Protection |
| `{$SFOS.SERVICE.DOWN.TIME}` | 15m | How long an expected service may be not running before it alerts |
| `{$SFOS.LIC.EXPIRY.WARN}` / `{$SFOS.LIC.EXPIRY.CRIT}` | 30 / 7 | Days before expiry for the Warning / Average license alerts |
| `{$SFOS.LIC.CONTROL:"Web Protection"}` | 1 | 0 silences one license, e.g. one the Client chose not to renew |
| `{$SFOS.LIC.ACTIVE.LOOKBACK}` | 365d | The expired alert fires only if the license was subscribed or in trial within this window |
| `{$SFOS.LIC.STATUS.MATCHES}` | `^(1\|3\|4\|5)$` | License statuses discovered: evaluating, subscribed, expired, deactivated |
| `{$SFOS.VPN.PARENT.CHECK}` | 1 | 0 = plain tunnel-down alert (no gateway tie) |
| `{$SFOS.VPN.DOWN.TIME}` | 3m | Tunnel must be inactive this long; also the window for *VPN to site …: all tunnels down* |
| `{$SFOS.VPN.WAN.SETTLE}` | 3m | After a local or peer WAN answers ping again, tunnels using it get this long to reconnect before any tunnel alert |
| `{$SFOS.VPN.TYPE.MATCHES}` | ^(2\|3)$ | Add 1 to include host-to-host connections |
| `{$NET.IF.IFNAME.NOT_MATCHES}` | lo, xfrm, kernel tunnels, XGS internal interfaces (oct0, switch chip) | Interfaces never discovered for link alerts |
| `{$SFOS.TEMP.WARN:"CPU"}` / `{$SFOS.TEMP.CRIT:"CPU"}` | 85 / 95 | Temperature thresholds per sensor (CPU or NPU) |
| `{$SFOS.FAN.CONTROL:"Fan 2"}` | 1 | 0 silences one fan position |
| `{$SFOS.POE.UTIL.WARN}` | 90 | PoE warning, percent of the port's limit |
| `{$NET.IF.WAN.MATCHES}` | `^$` (none) | WAN port names on this host, e.g. `^(Port2\|Port3)$`. Turns on WAN usage items |
| `{$NET.IF.WAN.ZONE.MATCHES}` | `^WAN$` | With the REST API on, interfaces in a matching zone are treated as WAN. `^$` turns zone detection off |
| `{$NET.IF.WAN.DOWN.MBPS:"Port2"}` / `{$NET.IF.WAN.UP.MBPS:"Port2"}` | 0 (not set) | Plan download / upload speed of that WAN port in Mbps, for utilization |
| `{$NET.IF.WAN.BUSY.PCT}` | 80 | Utilization (% of plan) above which time counts as busy |
| `{$SFOS.API.PORT}` | `4444` | Web admin port for the API poll; the address comes from the host's interface |
| `{$SFOS.API.URL}` | empty | Optional, e.g. `https://172.16.1.4:4444`. Only needed for interface names on SNMP items and WAN-by-zone. Also overrides the poll's address |
| `{$SFOS.ZONE.IFTYPE.NOT_MATCHES}` | `^xfrm$` | Interface types left out of zone tracking |
| `{$SFOS.API.KEY}` | empty | REST API key. Secret text, except on Zabbix 6.0 with `{$SFOS.API.URL}` set: Text. Empty = REST API features off |
| `{$SFOS.API.INTERVAL}` | `5m` | How often the REST API is polled for zones and API health |

---

[← Back to the README](../README.md) · Copyright (c) 2026 Richard Roderick (10D Tech). Released under the MIT License.
