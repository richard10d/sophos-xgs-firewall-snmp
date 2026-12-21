# Features in detail

[← Back to the README](../README.md)

## What it does

| When this fails | You get | Suppressed |
|---|---|---|
| Firewall unreachable | Unavailable by ICMP ping | Everything else on the host |
| SNMP stops answering while ping answers | No SNMP data collection | All SNMP-based alerts |
| Physical / LAG / bridge port (e.g. Port2) | Interface Port2: Link down | VLANs on Port2 (Port2.10, Port2.20…) |
| WAN port a tunnel listens on | Interface Port2: Link down | Every IPsec tunnel whose local gateway is Port2 |
| Tunnel only (peer or Phase 2 issue) | VPN <name>: Tunnel down (gateway Port2 is up) | — |

Other design points:

- Interface items are keyed by **interface name**, not ifIndex. When SFOS adds or removes xfrm interfaces and renumbers ifIndex, history and triggers stay attached to the right port.
- Only **admin-up** interfaces are discovered. A link alert also checks admin status at alert time, so a port disabled between discovery runs won't alert.
- **VPN interfaces get traffic only.** xfrm tunnel interfaces get traffic graphs and no alerts. RED tunnels (`reds2`, `reds3`…, matched by `{$NET.IF.VPN.MATCHES}`) report as Ethernet, so they're discovered with the ports, but they get only link state and traffic: no error, discard or speed items. Physical, bridge and LAG interfaces get all of them. VLAN sub-interfaces get link state (tied to their parent port) and traffic only: errors and discards happen on the physical port and are counted there, so the VLAN copies would always read 0. Tunnel up/down comes from the SFOS VPN table, by connection name, tied to its local gateway port.
- Also monitored: CPU, memory, swap, disk, uptime/reboot, firmware change, HA state and failover, packet errors and discards per interface, IPS and web filter signature versions (with an alert when they stop updating), and twelve SFOS services (see [Services and licenses](#services-and-licenses)).
- **Host inventory** is filled from SNMP: name, model, serial number, firmware, the HA peer's serial number (*Serial number B*), and the **Contact** and **Location** set under *Administration > SNMP* on the firewall, plus the full system description (*OS (full details)*).
- **Licenses:** the subscriptions each firewall holds, with alerts before they expire. Features the firewall isn't licensed for are left out.
- **WAN usage reporting:** weekly and monthly GB, average, peak and 95th percentile per WAN port, ready for Zabbix scheduled PDF reports.
- **Interface names and zones (SFOS v23+):** items can carry the names assigned on the firewall, read from its REST API. WAN ports can be found by zone, and a zone change on any interface raises a Warning.
- **Hardware (SFOS v22+):** CPU and NPU temperature, fan speed, power supply status and PoE per port. Each firewall only gets the sensors its model has.

How the parent tie works: Zabbix can't make a discovered trigger depend on a trigger from a different discovery rule. So each VLAN and each tunnel gets a small calculated item that reads its parent interface's status. The trigger only fires if that parent stayed up for the whole alert window. You'll see this in the trigger expression, not on the Dependencies tab.

## Zabbix uplink: one alert when Zabbix itself loses internet

If you monitor firewalls over the internet and the Zabbix server (or proxy) loses its connection, every firewall fails at once. The import file includes a second template, **Zabbix Internet Uplink**, that turns this into a single alert.

1. Create a host, for example `Zabbix uplink`, monitored by the same server or proxy that polls your firewalls, and link **Zabbix Internet Uplink**. Zabbix requires an interface for ping checks, so give it one, for example an Agent interface on `127.0.0.1`; the pings go to their own targets, not to that address.
2. It pings `{$UPLINK.TARGET.1}`, `.2` and `.3` (1.1.1.1, 8.8.8.8 and 9.9.9.9 by default) every minute. *Zabbix server has lost internet access* (Disaster) fires when all three fail three times in a row.
3. While it is down, every firewall's *Unavailable by ICMP ping* alerts, WAN address alerts, *No SNMP data collection* and *Sophos REST API: requests failing* are suppressed. Each firewall checks this through its *Zabbix uplink: up* item, which counts the uplink as up if it answered within `{$SFOS.UPLINK.WINDOW}` (2 minutes), well before a firewall's 3 failed pings could raise an alert.

Notifications that leave over the same internet connection are delayed until it recovers.

Without an uplink host, firewalls behave exactly as before. If your server and proxies use different internet connections, this check covers the connection of the poller that monitors the uplink host only.

Watch the proxy itself too: if a proxy stops, its firewalls go quiet rather than alerting. Use the Zabbix server health template or a proxy "last seen" alert for that.

## Data collection: when the proxy stops collecting

Every check in this template runs on the Zabbix proxy (or server) that monitors the firewall. If that proxy stops collecting, values stop arriving and the template's other alerts stay quiet. Two alerts cover a proxy that is still connected but no longer collecting:

| Situation | Alert |
| --- | --- |
| No ICMP result, up or down, stored for `{$SFOS.NODATA.TIME}` (15m) | *No ICMP data for 15m* (Average). fping or the ICMP pinger on the proxy has stopped. A firewall outage does not raise it: failed pings are still stored as 0 |
| No SNMP value stored for 15m while ping answered the whole time | *No SNMP data for 15m* (Average). SNMP polling on the proxy has stopped. Suppressed while *No SNMP data collection* or an ICMP outage alert is active |

A proxy problem raises these on every firewall that proxy monitors. Both use Zabbix's default `nodata()`, which ignores the time the proxy is offline, so a proxy that is down entirely does not raise them. Watch proxies themselves with the stock templates:

- *Zabbix server health* on the Zabbix server host: an alert for each proxy not seen for `{$ZABBIX.PROXY.LAST_SEEN.MAX}` (600 s by default).
- *Remote Zabbix proxy health* (polled by the server; needs `StatsAllowedIP` on the proxy) or *Zabbix proxy health* (on a host monitored by that proxy): process load, caches and queue.

## Multi-WAN and VPN peers

**Multi-WAN firewalls (up to 4 WANs).** WAN1 is always the host's interface address, the one Zabbix polls. For each extra WAN, set `{$SFOS.WAN2.ADDRESS}`, `{$SFOS.WAN3.ADDRESS}` or `{$SFOS.WAN4.ADDRESS}` to its public IP or DNS name and the matching `{$SFOS.WANn.CHECK}` to `1`. `tools/set_snmpv3_interface.py --set-macros` asks for WAN2 to WAN4; enter `-` to remove one. Zabbix then pings every WAN that is turned on:

| Situation | Alert |
| --- | --- |
| Every enabled WAN fails | *Unavailable by ICMP ping* (Average) after 3 failed pings, then *Unavailable by ICMP ping for 10m* (Disaster) after `{$SFOS.OUTAGE.DISASTER.TIME}`. The Disaster alert does not depend on the Average one, so both are active during a sustained outage. Everything else on the firewall, and its VPN peers' tunnel alerts, are suppressed |
| WAN1 (host address) fails, another WAN answers | *Host address (WAN1) unreachable, reachable on another WAN* (Average); *No SNMP data collection* is suppressed, since SNMP goes to the host address. After `{$SFOS.WAN.DOWN.HIGH.TIME}` (1h), also *WAN1 (host address) unreachable for 1h* (High) |
| An extra WAN fails while the firewall is still reachable | *WAN2 address unreachable* (or WAN3, WAN4) (Average). After `{$SFOS.WAN.DOWN.HIGH.TIME}` (1h), also *WAN2 address unreachable for 1h* (High) |

Notifications for the two ICMP outage alerts list the host address (WAN1) and *Other WANs reachable*: the number of enabled WAN2 to WAN4 addresses that answered their last ping. WAN slots that are not enabled are left out.

Without these macros, a firewall behaves as before: one address, one ping. A WAN slot that isn't turned on pings the host address and is ignored.

**Packet loss and response time.** Each WAN that is turned on (and WAN1 always) also gets *ICMP packet loss* and *ICMP response time* items:

| Alert | Severity | When |
| --- | --- | --- |
| High ICMP packet loss on WANn | Warning | Loss above `{$ICMP.LOSS.WARN}` (20%) for 5 minutes, short of total loss (that's the unreachable alerts' job) |
| High ICMP response time on WANn | Warning | 5-minute average above `{$ICMP.RESPONSE.TIME.WARN}` (0.15 s). Suppressed while the same WAN has high loss |

Both are suppressed while the firewall or that WAN is unreachable, or while the Zabbix uplink is down. Set thresholds per WAN with context, for example `{$ICMP.RESPONSE.TIME.WARN:"WAN2"}` = `0.6` for an LTE backup. The response-time history is also a quick answer to "the internet is slow" from a Client.

**VPN peers.** When a tunnel's peer is another firewall in the same **VPN group**, its *Tunnel down* alert is suppressed while the peer's WAN address it connects to is unreachable; the peer's own alert is the one you get.

**Set a VPN group first.** Set `{$SFOS.VPN.GROUP}` on each firewall to a name shared by the firewalls that build tunnels to each other, for example a Client code such as `ACME`. Use letters, digits, `.`, `_` and `-`; case doesn't matter. A firewall only looks for peers with the same group, so the same site codes can be reused by different Clients without one Client's outage silencing another's tunnel alerts. A firewall with no group takes no part in peer correlation and its tunnels keep their normal alerts. `tools/set_snmpv3_interface.py --set-macros` asks for it, or use **Mass update → Macros** on a Client's host group.

Within a group, peers are matched from tunnel names using the convention in `{$SFOS.VPN.NAME.REGEX}`: local site, local WAN, peer site, peer WAN. The default matches names like `AA1_BB2`: the letters are a site code and the digit is that site's WAN number, so `AA1_BB2` runs from site AA's WAN1 to site BB's WAN2.

- Each firewall learns its own site code and WANs from its own tunnel names (*VPN site WAN discovery*); BB's tunnels `BB2_AA1` and `BB1_AA2` make it site BB with WAN1 and WAN2. It then publishes *VPN group ACME, site BB: WAN2 reachable (for peers)*, tagged with its group and site, which stores a value only while that address answers ping.
- On AA, tunnel `AA1_BB2` gets two items: *Peer BB WAN2 monitored* (how many firewalls in the same group report site BB WAN2) and *Peer BB WAN2 reachable* (whether that address answered within `{$SFOS.VPN.PEER.WINDOW}`, 3 minutes). Its tunnel alert becomes *Tunnel down (gateway Port2 and peer BB WAN2 are up)*.
- WAN1 is the host address Zabbix polls; WAN2 to WAN4 are `{$SFOS.WAN2.ADDRESS}` to `{$SFOS.WAN4.ADDRESS}`. Until a peer has that WAN's address turned on, the WAN follows its host address.
- Tunnels whose names don't follow the convention, and tunnels to peers not monitored in this Zabbix (for example `AA1_CC1` when CC isn't a host here), keep the normal alert.
- Site codes are compared in upper case. If a firewall's tunnels use more than one local code, the most common one is its site.
- If your naming differs, change `{$SFOS.VPN.NAME.REGEX}`; it must have four groups in that order. Avoid quotes and backslashes in it.

**Own WAN down.** Each tunnel also gets *Local WANn reachable*, from the local WAN in its name (`AA2_BB1` = WAN2). While that WAN address does not answer ping, the tunnel's down alert is suppressed and *WANn address unreachable* (or the firewall's outage alert) is the one alert. Tunnels whose name does not follow the convention, or whose local WAN's check macro is 0, are not affected. When a WAN (local or peer) answers again after an outage, its tunnels get `{$SFOS.VPN.WAN.SETTLE}` (3m) to reconnect before they can alert.

**All tunnels to one site.** *VPN peer site discovery* reads the peer site code from each tunnel name (`AA1_BB2` → site BB) and creates one set of items per peer site. *VPN to site BB: all tunnels down* (High) fires when no tunnel to BB has been up for `{$SFOS.VPN.DOWN.TIME}` although at least one is expected up: enabled, activated, with this firewall's WAN and (in the same VPN group) BB's WAN for that tunnel answering ping. A WAN outage at either end raises that WAN's alert instead. It is active in addition to the per-tunnel alerts (Average).

## Services and licenses

**Services.** Twelve SFOS services are checked every 5 minutes: DNS, HA, IPS, SSL VPN, IPsec VPN, Database, Network, Antivirus (`av`), Web server (`webserver`, the admin console and user portal), NTP (`ntp`), Logging (`logging`) and SSH (`ssh`). Each reports one of eight states (untouched, stopped, initializing, running, exiting, dead, frozen, unregistered).

- **Dead or frozen** always alerts (Average). That means a service that should be running has crashed or hung.
- **Stopped or untouched** doesn't alert by default, because that's how a service looks when it's unlicensed or not in use: IPS without a subscription, HA on a standalone firewall, SSL VPN at a site that doesn't use it.
- **Services you rely on:** set `{$SFOS.SERVICE.EXPECTED:"<service>"}` = `1` on the host, for example `{$SFOS.SERVICE.EXPECTED:"ips"}`. Then *Service IPS is not running* fires when it hasn't reported running for `{$SFOS.SERVICE.DOWN.TIME}` (15 minutes), for example after someone turns IPS off. A dead or frozen alert for the same service suppresses it, so a crash still raises one alert.

**Licenses.** *License discovery* reads the firewall's subscriptions twice a day: Base Firewall, Network Protection, Web Protection, Email Protection, Web Server Protection, Zero-Day Protection, Enhanced Support, Enhanced Plus Support and Central Orchestration. Only licenses the firewall holds (evaluating, subscribed, expired or deactivated) are discovered; *not subscribed* ones are left out, so features nobody bought raise nothing.

| Alert | Severity | When |
| --- | --- | --- |
| License X expires within 30 days | Warning | Subscribed or trial, 30 days or fewer left (`{$SFOS.LIC.EXPIRY.WARN}`) |
| License X expires within 7 days | Average | 7 days or fewer left (`{$SFOS.LIC.EXPIRY.CRIT}`); suppresses the Warning |
| License X has expired | High | The status is expired or deactivated, and Zabbix saw the license subscribed or in trial within the last `{$SFOS.LIC.ACTIVE.LOOKBACK}` (365 days) |

Licenses that were already expired when Zabbix first found them, such as an old trial or a subscription the Client let go before monitoring started, never alert. A license that lapses while monitored does. The expired alert also clears by itself once the license hasn't been active for `{$SFOS.LIC.ACTIVE.LOOKBACK}`. To make this possible, license status history is kept for 400 days, with an unchanged status stored once a day.

**Signature updates.** *IPS signature version* and *Web filter signature version* are read hourly. *IPS signatures not updated for 7d* fires when the IPS service is running but the version hasn't changed in `{$SFOS.SIG.IPS.MAXAGE}`, which usually means pattern updates are failing: no internet, DNS, or an expired license. It can only fire once Zabbix has that much history. The web filter alert works the same way but is off by default; set `{$SFOS.SIG.WEBCAT.CHECK}` = `1` on firewalls with Web Protection. Some firmware reports the web filter version as "Not Available" even with Web Protection (seen on SFOS 23.0, XGS 126); that value never alerts, so check *Latest data* before turning it on.

If a Client chooses not to renew a subscription, set `{$SFOS.LIC.CONTROL:"<license name>"}` = `0` on that host, for example `{$SFOS.LIC.CONTROL:"Web Protection"}`, and its alerts stop.

**Expiry date format.** The firewall reports expiry dates as text, and Sophos doesn't document the format. SFOS 23.0 on an XGS 126 reports `Dec 31 2999` (perpetual, read as no practical expiry) and dates like `Sep 28 2024`, which the parser reads; licenses the firewall doesn't hold report `fail` and are never discovered. The template reads the common ones (2026-12-31, Dec 31 2026, 31 Dec 2026, 12/31/2026), and reads "unlimited" or an empty date as no expiry. After linking, open Latest data, filter by tag `component: license`, and check that each *Days until expiry* item shows a number. If one shows **Not supported** with "Unrecognized license expiry date", send the text from its *Expiry date* item so the parser can be extended. To see what a firewall reports:

```
snmpwalk -v3 -l authPriv -u <secname> -a SHA-256 -A '<authpass>' -x AES -X '<privpass>' -On 172.16.1.4 1.3.6.1.4.1.2604.5.1.5
```

## Hardware monitoring (SFOS v22+)

SFOS v22 added hardware sensors to the Sophos MIB under `1.3.6.1.4.1.2604.5.1.9`. One discovery rule, *Hardware sensors discovery*, walks that branch and creates items only for the sensors the model actually reports.

| Sensor | Models (per Sophos) | Item | Alert |
|---|---|---|---|
| CPU temperature | All XGS | °C | Warning above `{$SFOS.TEMP.WARN}` (85), High above `{$SFOS.TEMP.CRIT}` (95), sustained for `{$SFOS.TEMP.TIME}` (10m) |
| NPU temperature | XGS except 88, 108, 118, 128 | °C | Same as CPU |
| Fan speed | XGS except 88 and 108 | rpm | Average when a fan reads 0 rpm for 5 minutes |
| Power supply | XGS 2100 and larger | up / down | High when a supply that was up in the last 7 days reports down |
| PoE per port | PoE models except XGS 116 | status, limit (W), used (W), V, A | Warning when a port uses over `{$SFOS.POE.UTIL.WARN}`% (90) of its limit |

**Before relying on it**

- Firmware must be SFOS 22.0 GA Build 411 or later. Earlier v22 builds return the sensor values as text, so the items go unsupported.
- The temperature thresholds are generic. Let each model run for a few days, look at the normal range, then set per-sensor values with context. For example, set `{$SFOS.TEMP.WARN:"NPU"}` on the template for all firewalls, or on one host for a single unit.
- A power supply slot that has never reported up won't alert, so an empty redundant slot stays quiet. The trade-off is that a supply already failed when you link the template won't alert either; check Latest data once after linking.
- If a fan position isn't fitted and reads 0, set `{$SFOS.FAN.CONTROL:"Fan 2"}` = 0 on that host.
- In an HA pair, these readings come from whichever unit answers on the polled address. They don't prove the other unit's hardware is healthy.
- Virtual and cloud firewalls return nothing here, which is expected.

**Check what a firewall reports**

```
read -rsp 'Community: ' C; echo
snmpwalk -v2c -c "$C" -On 172.16.1.4 1.3.6.1.4.1.2604.5.1.9
unset C
```

## Interface names and zones from the Sophos REST API (SFOS v23+)

SNMP only carries hardware names (Port2). On SFOS v23 and later, the template can read the names you assign on the firewall from its REST API, so items read "Interface WAN-ISP1 (Port2): Bits received". The port stays in brackets so technicians can find the cable. Ports you haven't renamed show just the hardware name.

What each macro turns on:

| Set on the host | You get |
| --- | --- |
| `{$SFOS.API.KEY}` only | API health alerts and zone tracking on enabled interfaces. The poll reaches the firewall at the host's interface address on `{$SFOS.API.PORT}` (4444) |
| `{$SFOS.API.KEY}` + `{$SFOS.API.URL}` | Also the assigned names on every interface item, including tunnel (xfrm) interfaces you renamed on the firewall, and WAN ports found by zone |

Why names need the URL: names are set when the *Network interfaces discovery* rule runs, inside its preprocessing script. Zabbix gives those scripts user macros only, not the host's address (true from 6.0 through the current 8.0 code). Script items, like the API poll, do get the address, which is why everything else works with the key alone.

How it works:

- With `{$SFOS.API.URL}` set, the *Network interfaces discovery* rule calls `GET /api/firewall-config/v1/network/interfaces/network-interfaces` on the firewall each time it runs (hourly), from the Zabbix server or proxy that polls the host.
- Only item **names** and the `interface` tag change; the tag reads like the names, e.g. `WAN-ISP1 (Port2)`, so Latest data's tag filter lists your names. Item keys stay on the hardware name, so history is kept, and renaming a port on the firewall later just renames the items at the next discovery.
- Interfaces in the WAN zone get WAN usage items automatically (see *WAN usage reporting*).
- *Sophos REST API: interface data* makes one API call every `{$SFOS.API.INTERVAL}` (5 minutes). It isn't stored; it feeds two things:
    - *Sophos REST API status*. A Warning fires after 3 failed polls in a row.
    - The *Zone* items. The *Interface zones discovery (REST API)* rule creates one for each **enabled** interface: admin-up over SNMP, and not marked disabled in the REST API when `{$SFOS.API.URL}` is set. It uses the same name filters as *Network interfaces discovery* and leaves out xfrm tunnels. Disabled ports (for example unused Port5–Port8) get no zone item, and when you disable an interface its zone item is removed at the next hourly discovery, along with its zone history. When an interface's zone changes, "Interface LAN (Port1): Zone changed (now DMZ)" fires at Warning. It doesn't close itself: acknowledge and close it once the change is confirmed. The previous zone is in the item's history (kept 365 days).
- An API outage pauses the zone items and keeps them; it never raises a zone alert. Removing the key removes them at the next discovery.
- If the API fails, the discovery rule shows the error in its Info column and keeps the last names. While it fails, new or removed interfaces aren't picked up, which is why the status alert exists.

Hosts without the API key behave exactly as before, apart from the fixed names.

### Prerequisites

- SFOS v23.0 or later. The REST API doesn't exist on v22.
- The LAN IP of the Zabbix server or proxy that polls this firewall (example 172.16.1.20).
- A password manager entry for this firewall to hold the API key. The key is shown once, when it's created.
- Your Zabbix version. Zabbix 6.0 passes Secret text macros to discovery scripts as `******`, so on 6.0 the key macro must be Text if you set `{$SFOS.API.URL}` for interface names. Without the URL, the API poll and zone tracking work with Secret text on any version.

### Steps: Sophos Firewall

Menu names are from SFOS v23; confirm them on your firmware. The key only needs **Network read-only**.

1. **Allow the poller.** Go to **Administration > API access**, turn on **API access**, and add the poller's IP under **Allowed IP hosts** (create an IP host object for it first). Click **Apply**.
2. **Create a read-only profile.** Go to **Profiles > Device access** and add a profile, e.g. `Zabbix-API-RO`. Set **Network** to read-only and everything else to none.
3. **Grant temporary access.** On the same profile, set **System** to read-only for now. A key can only be created by the administrator it belongs to, and System read-only is enough for that administrator to create one; Sophos has no way for one admin to create a key for another.
4. **Create a dedicated administrator.** Go to **Authentication > Users**, add a user of type Administrator with that profile, e.g. `zabbix-api`. Store its password in the password manager. Don't use the default admin or a personal account.
5. **Create the key.** Sign in to the web admin as `zabbix-api`. Go to **Administration > API access > REST API keys > Add API key**, name it `zabbix`, and generate it. Copy the key straight into the password manager; it is never shown again. Sign out.
6. **Remove the temporary access straight away.** Sign in as your own admin and set **System** back to none on `Zabbix-API-RO`. Key permissions are checked live against the profile, so the key drops to Network read-only immediately. Until this is done, the key can also read system settings.
7. **Set a reminder.** Keys are valid for one year. Put a reminder two weeks before expiry in your calendar or ticket system. Rotation repeats steps 3, 5 and 6.
8. **Device access.** The API uses the web admin port (usually 4444). The poller's zone needs HTTPS admin access under **Administration > Device access**, or use a local service ACL exception rule for HTTPS from the poller only, as with SNMP. ⚠️ Never open admin access on the WAN zone.

### Steps: Zabbix

1. On the firewall's host, **Macros** tab, set:

| Macro | Type | Value |
| --- | --- | --- |
| `{$SFOS.API.KEY}` | Secret text (Text on 6.0 if you also set the URL) | the API key from the password manager |
| `{$SFOS.API.URL}` | Text, optional | `https://172.16.1.4:4444`, only if you want assigned names on all interface items |
| `{$SFOS.API.PORT}` | Text, optional | only if the web admin port isn't 4444 |

2. Run **Execute now** on *Sophos REST API: interface data* (from the host's Items list), then on *Interface zones discovery (REST API)*, and on *Network interfaces discovery* if you set the URL. New and renamed items can take a few minutes to appear.

### Verification

1. Latest data, item **Sophos REST API status**: shows **OK (200)**.
2. Each enabled interface has a *Zone* item, e.g. "Interface LAN (Port1): Zone" = LAN. Interfaces with no zone show "none".
3. The host's Discovery rules list: *Network interfaces discovery* has no red icon in **Info**.
4. Item names match the names on the firewall, e.g. "Interface LAN (Port1)". Ports you haven't renamed show just "Port3".
5. If the WAN port is in the WAN zone, its WAN usage items exist (filter Latest data by tag `role: wan`).
6. Check a VLAN and a RED interface if the firewall has them. Matching for those two types hasn't been checked against a live v23 response yet. If one shows only its hardware name despite having a name on the firewall, compare its `hardwareName` in the API response with the SNMP name in Latest data; the discovery script matches on those two being equal.

### Rollback

1. Delete the API macros from the host. At the next discovery, items go back to hardware names; their history is unaffected. Zone items are removed at the next discovery.
2. On the firewall, delete the API key under **Administration > API access > REST API keys**, then the `zabbix-api` administrator and its profile, and remove the poller from **Allowed IP hosts**.

### Troubleshooting

| Status item shows | Meaning | Fix |
| --- | --- | --- |
| not configured (0) | `{$SFOS.API.KEY}` missing or empty on this host | Add the key macro |
| unreachable (1) | No HTTPS connection to the admin port | Check the URL and port, Device access or the ACL exception rule, and routing from the poller |
| invalid response (2) | Something other than JSON came back, often a login page | Check `{$SFOS.API.PORT}` (and `{$SFOS.API.URL}` if set) point at the web admin port, not the user portal |
| unauthorized (401) on the status item | Key wrong or expired | Create a new key and update `{$SFOS.API.KEY}` |
| HTTP 401 on *Network interfaces discovery* only, while the status item shows 200 (Zabbix 6.0) | 6.0 masks Secret text macros as `******` in discovery scripts, with or without a proxy | Set `{$SFOS.API.KEY}` to Text on that host. Switch back to Secret text after upgrading to 7.0 or later |
| forbidden (403) | Poller IP not allowed, or profile too narrow | Check **Allowed IP hosts**, then the profile's Network permission |
| not found (404) | Firmware older than v23 | Delete the API macros until the firewall is on v23 |

---

[← Back to the README](../README.md) · Copyright (c) 2026 Richard Roderick (10D Tech). Released under the MIT License.
