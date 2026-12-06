# Troubleshooting and notes

[← Back to the README](../README.md)

## Known limitations

- SNMP and the REST API don't link an xfrm interface to its VPN connection. Tunnel graphs show the xfrm number, or the name you gave the xfrm interface on the firewall (e.g. "Tunnel Branch-A (xfrm3)") when `{$SFOS.API.URL}` is set.
- VPN tunnel alerts name the gateway port by hardware name (Port2), not by its assigned name.
- If Zabbix reaches the firewall through the WAN that failed, you'll get the ICMP alert instead of the link alert. It is still a single alert.
- Remote access IPsec is excluded by the type filter so idle connections don't show as down.
- Port-to-LAG and port-to-bridge membership isn't modeled. A LAG or bridge member that loses its link raises its own alert; members that never had link don't.

## Zabbix 7.0 and 8.0 notes

- Menu paths move from **Configuration** to **Data collection**.
- **Asynchronous polling (2.0.0 and later).** The 7.0 and 8.0 templates use Zabbix 7.0's asynchronous SNMP pollers, which run many requests at once from a few processes instead of one request per poller process:
  - **Tables are walked once and split.** A *Raw: …* item walks a whole table in bulk requests, and the individual items are filled from it inside Zabbix (*SNMP walk value* preprocessing). Interface status and admin state: one walk a minute. Traffic, errors and discards: one walk every 3 minutes. Speed: every 5 minutes. IPsec tunnels, HA and hardware sensors: one walk a minute each. The twelve services: one walk every 5 minutes. Device information and licenses: hourly.
  - **Single values** (memory, swap, disk, users, uptime, contact, location, description) are read with `get[]`.
  - **Discovery** walks its columns with `walk[]` and builds the lists with *SNMP walk to JSON*.
  - The *Raw* items aren't stored, and their values never alert. If one shows **Not supported**, every item split from it stops updating, and its error says why, for example a timeout.
  - Walks return every interface the firewall lists, including the internal ones the template doesn't monitor, so each answer is larger than a single value. Set the interface's **Max repetition count** to 50 (the SNMPv3 script does) so a walk takes one or two round trips.
- Lost network interface items are kept for 7 days (zone items are removed at the next discovery). On these versions you can also set the discovery rules' **Disable lost resources** to Immediately, so removed interfaces stop polling right away.
- On 8.0 (and 7.2 or later), the **Top items** widget can show the report figures by item pattern instead of one Top hosts column per figure.

---

[← Back to the README](../README.md) · Copyright (c) 2026 Richard Roderick (10D Tech). Released under the MIT License.
