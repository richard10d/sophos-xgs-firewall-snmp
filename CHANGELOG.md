# Changelog

Updating in place keeps history: item keys don't change between versions, except the zone items noted under 1.4.1. See *Upgrading to a newer version* in the [README](README.md).

## 2.0.3 — 2026-12-21

Data-collection alerts and VPN alert correlation fixes. Item keys and existing IDs are unchanged; import over 2.0.2 to update in place. In use on Zabbix 8.0.

- **New: *No ICMP data for 15m* (Average).** No ICMP result, up or down, stored for the host address in `{$SFOS.NODATA.TIME}` (default 15m): fping or the ICMP pinger on the monitoring proxy has stopped. Firewall outages do not raise it.
- **New: *No SNMP data for 15m* (Average).** No CPU utilization value stored in `{$SFOS.NODATA.TIME}` while ping answered the whole time and the SNMP interface is not marked unavailable: SNMP polling on the monitoring proxy has stopped. Depends on *No SNMP data collection* and the ICMP outage alerts.
- Both use the default proxy-aware `nodata()`, so they stay quiet while the monitoring proxy is offline. Proxy availability belongs to the stock *Zabbix server health* template.
- **Fix: peer-aware tunnel alerts were never created.** With `{$SFOS.VPN.GROUP}` set, the IPsec discovery override was meant to swap each tunnel's plain *Tunnel down* alert for the peer-aware one. Its two trigger operations matched on text containing LLD macros, which Zabbix never matched, so the peer items were created but the plain alerts stayed and the peer-aware ones were not. The operations now use regular expressions without LLD macros. On import, the plain alerts become lost and the peer-aware ones are created.
- **IPsec discovery disables lost entities immediately** (deleted after 7d as before), so tunnel alerts that are no longer discovered stop firing.
- **Tunnel alerts are suppressed while the tunnel's own local WAN address is unreachable.** New per-tunnel item *Local WANn reachable*, with the local WAN taken from the tunnel name (`AA2_BB1` = WAN2). A WAN address outage at the hub now raises that WAN's alert, not one alert per tunnel. Unknown local WAN, or a WAN whose check macro is 0: always reachable.
- ***VPN to site BB: all tunnels down*** now fires only when at least one tunnel to that site is expected up (enabled, activated, local WAN and, when monitored, peer WAN answering), using new items *Expected up* and *VPN to site BB: tunnels expected up*. A WAN outage at either end no longer raises it.
- **Tunnels get time to re-establish after a WAN comes back.** Tunnel-down and *all tunnels down* alerts now need the local and peer WAN to have answered ping for `{$SFOS.VPN.WAN.SETTLE}` (default 3m). Previously, when a site came back after a long outage, every peer raised a tunnel-down alert for the minute or so before its tunnels reconnected.
- ***Sophos REST API: requests failing*** also depends on *Host address (WAN1) unreachable, reachable on another WAN*: the API is reached on the host address.

## 2.0.2 — 2026-12-10

Alert severities and outage alerts reviewed. Item keys and existing IDs are unchanged; import over 2.0.1 to update in place. In use on Zabbix 8.0.

- **New: *Unavailable by ICMP ping for 10m* (Disaster).** Every enabled WAN address unreachable for `{$SFOS.OUTAGE.DISASTER.TIME}` (default 10m). It has no dependency on *Unavailable by ICMP ping*, so both are active during a sustained outage. Suppressed while the Zabbix uplink is down.
- ***Unavailable by ICMP ping*** (3 failed pings): High → Average.
- **Outage notifications no longer list unused WAN slots.** The outage alerts now use a new item, *Other WANs reachable* (enabled WAN2 to WAN4 addresses that answered their last ping), and show it with WAN1 in the operational data. WAN2 to WAN4 ping items are renamed to say they are used only when their check macro is 1.
- ***WAN2/3/4 address unreachable***: Warning → Average.
- **New: one High alert per WAN after `{$SFOS.WAN.DOWN.HIGH.TIME}` (default 1h)**: *WAN1 (host address) unreachable for 1h* while another WAN answers, and *WAN2/3/4 address unreachable for 1h*. Not raised when every WAN is unreachable.
- **New: *VPN to site BB: all tunnels down* (High).** A new discovery rule, *VPN peer site discovery*, reads peer site codes from tunnel names and alerts when every monitored tunnel to one site has been down for `{$SFOS.VPN.DOWN.TIME}`. Suppressed while the peer firewall (same VPN group) is unreachable. Tunnel status items get a `sfos.vpn.peer` tag.
- ***No SNMP data collection*** now needs the host address to have answered ping for the whole `{$SNMP.TIMEOUT}` window. It no longer fires just after an ICMP outage ends, while SNMP polling resumes.
- ***Zabbix server has lost internet access***: High → Disaster.
- ***License expires within 7 days***: High → Average. *License has expired* stays High.

## 2.0.1 — 2026-12-05

- Repository ready to go public: support statement in the README, `SECURITY.md` for private reports, issue forms (bug report, feature request) and a pull request checklist. 2.0.1 is in use on Zabbix 8.0.

- Documentation reorganized: a short README with a quick start, and the full guide split into pages under `docs/` (installation, configuration, features, reporting, troubleshooting, development). The text is unchanged.

- *High discard rate* is now *High outbound discard rate*: it alerts on outbound discards only (a full send queue, meaning congestion), still over `{$NET.IF.DISCARDS.WARN}` (10/s) for 5 minutes. Inbound discards are normal on Sophos, because Linux counts traffic the firewall doesn't handle (LLDP, spanning tree, unused IPv6, unconfigured VLAN tags) as discards. They're still collected, and alert only where the new `{$NET.IF.IN.DISCARDS.WARN}` is set above 0 (default 0). Open alerts caused by inbound discards close after the import.

## 2.0.0 — 2026-12-05

Zabbix 7.0 and 8.0 only. Zabbix 6.0 stays on 1.15.2.

- **Asynchronous SNMP polling.** Every SNMP check now uses the `walk[]` and `get[]` forms that Zabbix 7.0's asynchronous pollers handle:
  - Tables are walked once by nine new *Raw: …* items (interface status, interface counters, interface speed, IPsec tunnels, hardware sensors, HA, services, device information, licenses), and the individual items are filled from those walks with *SNMP walk value* preprocessing.
  - Single values (memory, swap, disk, live users, uptime, contact, location, description) use `get[]`.
  - Discovery rules and the CPU item walk with `walk[]` and *SNMP walk to JSON*.
- Item keys, names, value types and IDs are unchanged, so history, alerts, graphs and dashboards carry over. Converted items change type from SNMP agent to Dependent item.
- Some values are now collected more often because they share a walk: temperatures and fans every minute (were 3), HA peer serial and HA mode every minute (stored only on change), license expiry hourly (was 6 hours).
- Requires a Zabbix 7.0 or later server **and proxies**.
- `set_snmpv3_interface.py` 1.6.0: on Zabbix 7.0+ also sets the interface's **Max repetition count** (default 50, `--max-repetitions`), so each walk takes fewer round trips.
- The build now uses the 7.0 file as its source and builds 8.0 from it.
- New `tools/snmpv3_test.sh`: prompts for the firewall and SNMPv3 credentials, then tests a get and a bulk walk the way Zabbix polls, and explains common failures.

## 1.15.2 — 2026-12-05

- **Last release for Zabbix 6.0.** The 6.0 template is frozen at this version. From here on the 7.0 file is the source and the 8.0 file is built from it; new features go into 7.0 and 8.0 only.

- Now tested on Zabbix 8.0. Zabbix 6.0 was last tested with 1.15.0; the 6.0 and 7.0 files are still built and validated but no longer tested on a live server.

- Fixed importing the 7.0 and 8.0 files: Zabbix 7.0 and later reject an "In range" step whose upper limit equals its lower limit (`Invalid parameter "/52/preprocessing/1/params/2"`). *Zabbix uplink: up* and *VPN site WAN reachable* now keep values of 1 or more, with no upper limit; behaviour is unchanged.
- The build now also runs every preprocessing step through the Zabbix 7.0/8.0 item API rules, which are stricter than the import check.

## 1.15.1 — 2026-12-05

- `oct0` (the internal link to the Xstream Flow Processor on XGS 2100 and up) is no longer discovered as an interface. Its items are removed after the lost-resource period.

## 1.15.0 — 2026-12-05

- **VPN groups:** peer correlation now only matches firewalls with the same `{$SFOS.VPN.GROUP}` (e.g. a Client code), so site codes can repeat across Clients safely. Firewalls without a group take no part in peer correlation and their tunnels keep normal alerts. **Action needed:** set the group on firewalls that should keep peer correlation; until then their tunnels raise normal alerts.
- `set_snmpv3_interface.py` 1.5.0: `--set-macros` asks for the VPN group.

## 1.14.1 — 2026-12-05

- VLAN sub-interfaces no longer get error and discard items or their alerts; they keep link state and traffic. Physical problems are counted, and alert, on the parent port. Existing VLAN error items are removed at the next discovery (after the lost-resource period).

## 1.14.0 — 2026-12-05

- **Multi-WAN:** up to four WANs. WAN1 is the host address; WAN2 to WAN4 are set with `{$SFOS.WANn.ADDRESS}` and `{$SFOS.WANn.CHECK}` = 1 (WAN2 macros unchanged). *Unavailable by ICMP ping* now fires only when every WAN that is turned on fails.
- Renamed (same IDs, history kept): *Host address unreachable, reachable on second WAN address* → *Host address (WAN1) unreachable, reachable on another WAN*; *Second WAN address unreachable* → *WAN2 address unreachable*. New *WAN3/WAN4 address unreachable*.
- **ICMP packet loss and response time** per WAN, with Warnings over `{$ICMP.LOSS.WARN}` (20%) and `{$ICMP.RESPONSE.TIME.WARN}` (0.15 s), settable per WAN with context.
- VPN peer checks cover WAN1 to WAN4 (tunnel names like `AA3_BB4`).
- `set_snmpv3_interface.py` 1.4.0: `--set-macros` asks for WAN2 to WAN4 addresses; `-` removes one.

## 1.13.1 — 2026-12-05

- Checked against an SNMP walk of SFOS 23.0 on an XGS 126: the IPS signature version, the five new services, the HA items and the license expiry format (`Dec 31 2999`, `Sep 28 2024`) are all reported as expected.
- The web filter signature version reads "Not Available" on that firmware even with Web Protection subscribed; the opt-in web filter alert now ignores that value.

## 1.13.0 — 2026-12-05

- **Inventory:** System contact, location and description (SNMPv2-MIB) fill the inventory *Contact*, *Location* and *OS (full details)* fields. The HA peer's serial number fills *Serial number B*.
- **Interface discards:** inbound and outbound discarded packets per real interface, with *High discard rate* (Warning, `{$NET.IF.DISCARDS.WARN}`, default 10/s for 5m).
- **VPN interfaces:** RED tunnel interfaces (`{$NET.IF.VPN.MATCHES}`, default `^reds[0-9]+$`) keep link state and traffic only. Their error and speed items are removed, and they get no discard items. xfrm tunnels are unchanged (traffic only).
- **Signature versions:** IPS and web filter signature versions, with *IPS signatures not updated for 7d* (only while the IPS service runs) and an opt-in web filter equivalent.
- **Services:** Antivirus, Web server, NTP, Logging and SSH join the service checks, with the same expected-service macro (contexts `av`, `webserver`, `ntp`, `logging`, `ssh`).
- **HA:** HA configuration mode item (information only; no new HA alerts).

## 1.12.0 — 2026-12-04

- *Link down* (and the VLAN variant) fires only for ports that had link within `{$NET.IF.LINK.SEEN.WINDOW}` (30d). Enabled ports with nothing plugged in, such as empty bridge members, no longer alert.
- The alert now stays open until the link returns (or the port is disabled or silenced) and can be closed by hand.
- New item prototype *Link state changes*: stores the link state only when it changes, so the check costs almost nothing.
- Fixed the operational data on both link alerts, which pointed at the wrong item.

## 1.11.1 — 2026-12-03

- *HA state changed* fires only while HA is enabled on the firewall. Standalone firewalls, whose HA state can briefly read something other than standAlone during a reboot or firmware update, no longer raise it. The trigger moved to template level (it now uses two items); its ID is unchanged.

## 1.11.0 — 2026-12-03

- Zone tracking covers enabled interfaces only. *Interface zones discovery (REST API)* now discovers over SNMP like *Network interfaces discovery*: admin-down ports and interfaces the REST API marks disabled get no *Zone* item, and the same `{$NET.IF.IFNAME.*}` filters apply. Items for interfaces that are disabled later are removed at the next discovery (previously kept 7 days).
- The rule keeps its ID, key and prototypes, so zone history for enabled interfaces is kept. It still runs only where `{$SFOS.API.KEY}` is set. Without `{$SFOS.API.URL}`, zone items are named by port (for example "Port1") rather than the name on the firewall.

## 1.10.0 — 2026-12-03

- New template **Zabbix Internet Uplink** in the same import file: pings three public addresses and alerts *Zabbix server has lost internet access* when all fail.
- While that uplink is down, each firewall's reachability and data alerts (*Unavailable by ICMP ping*, the WAN address alerts, *No SNMP data collection*, *Sophos REST API: requests failing*) are suppressed, so a Zabbix-side outage raises one alert. New items *Zabbix uplink: monitored* / *up* and macro `{$SFOS.UPLINK.WINDOW}` (2m). No uplink host = unchanged behaviour.
- *No SNMP data collection* and *Sophos REST API: requests failing* moved to template level, as they now use more than one item; their IDs are unchanged.

## 1.9.0 — 2026-12-03

- Dual WAN: `{$SFOS.WAN2.ADDRESS}` and `{$SFOS.WAN2.CHECK}`. With the check on, *Unavailable by ICMP ping* fires only if both addresses fail; new alerts *Host address unreachable, reachable on second WAN address* (Average, suppresses *No SNMP data collection*) and *Second WAN address unreachable* (Warning).
- VPN peers: tunnels named by `{$SFOS.VPN.NAME.REGEX}` (default like `AA1_BB2`) suppress their down alert while the peer firewall's WAN address they connect to is unreachable, when that peer is monitored in the same Zabbix. New *VPN site WAN discovery* rule and per-tunnel *Peer ... monitored* / *reachable* items; tunnels not following the convention are unchanged.
- `set_snmpv3_interface.py --set-macros` also asks for the second WAN address.

## 1.8.2 — 2026-12-03

- *License X has expired* fires only for licenses Zabbix saw subscribed or in trial within `{$SFOS.LIC.ACTIVE.LOOKBACK}` (new macro, 365d). Licenses already expired when first discovered no longer alert. License status history is kept 400 days, storing an unchanged status once a day.

## 1.8.1 — 2026-12-03

- The `interface` tag on interface, tunnel and zone items and their alerts now shows the name assigned on the firewall with the port in brackets, e.g. `AA1_CC1 (xfrm6)`, instead of only the hardware name. Interfaces that aren't renamed, or hosts without `{$SFOS.API.URL}`, still show the hardware name. Update any action conditions or filters that match this tag.

## 1.8.0 — 2026-12-03

- `tools/set_snmpv3_interface.py` switches each firewall's SNMP interface to SNMPv3 (authPriv, SHA256, AES128) through the API, optionally asking for and saving the five host macros first; dry run by default, with backup and rollback.
- README uses the macro names `{$SNMPV3_SECURITYNAME}`, `{$SNMPV3_AUTHPASS}` and `{$SNMPV3_PRIVATEPASS}`.
- License discovery: the subscriptions each firewall holds, with Warning at 30 days and High at 7 days before expiry, and High once expired or deactivated. Unsubscribed licenses are not discovered. New macros `{$SFOS.LIC.EXPIRY.WARN}`, `{$SFOS.LIC.EXPIRY.CRIT}`, `{$SFOS.LIC.CONTROL}` and `{$SFOS.LIC.STATUS.MATCHES}`.
- Services: optional *Service X is not running* alert for services marked with `{$SFOS.SERVICE.EXPECTED:"<service>"}` = 1, after `{$SFOS.SERVICE.DOWN.TIME}` (15m). Dead or frozen still alerts for every service.
- The build also checks every trigger expression with each Zabbix version's own trigger validation.

## 1.7.0 — 2026-12-03

- WAN ports get a *WAN bandwidth (peak)* graph: download and upload speed with the maximum kept at every point.
- Utilization against the plan speed: new macros `{$NET.IF.WAN.DOWN.MBPS}` and `{$NET.IF.WAN.UP.MBPS}` (per port, in Mbps) and `{$NET.IF.WAN.BUSY.PCT}` (80). Weekly and monthly peak and 95th percentile as % of plan, and time above the busy threshold.
- WAN availability: weekly and 30-day availability %, downtime and outage count. WAN ports keep link status history for 35 days.
- Dashboard script: a utilization and availability table per WAN port, and the peak bandwidth graph beside the hourly data graph.
- The build checks every calculated formula with each Zabbix version's own item validation.

## 1.6.0 — 2026-12-03

- Templates for Zabbix 6.0, 7.0 and 8.0, in `zabbix-6.0/`, `zabbix-7.0/` and `zabbix-8.0/`. The 6.0 file is the source; `build/build_templates.py` builds the others with each Zabbix version's own import converters. All three keep the same element IDs, so upgrading Zabbix and importing the newer file keeps history.
- The 8.0 file is built against the 8.0 release candidates.
- `tools/wan_report_dashboards.py` builds the weekly and monthly WAN report dashboards for every firewall through the Zabbix API (6.0, 7.0 and 8.0).
- The `{$SFOS.API.KEY}` macro description says when Text is needed on 6.0.
- README: dashboard steps use the Top hosts widget instead of the deprecated Data overview.

## 1.5.1 — 2026-12-03

- Renamed the template to **Sophos XGS Firewall SNMP** and released it under the MIT License.
- Tested on XGS 116, XGS 126 and XGS 2100 with SNMPv2c and SNMPv3.
- No functional changes. The template UUID and all element UUIDs are unchanged, so importing over an earlier version renames the existing template in place and keeps its history. Update anything that refers to the template by its old name, such as API scripts.

## 1.5

- Weekly WAN usage items (previous Monday-to-Sunday week): GB, average, peak and 95th percentile per direction, tagged `report: weekly`, alongside the monthly set.

## 1.4.2

- Tunnel (xfrm) interfaces take the names assigned on the firewall from the REST API, the same way as other interfaces.

## 1.4.1

- Zone tracking moved to its own discovery rule (*Interface zones discovery (REST API)*) with a new item key. The 1.4 zone items are replaced within 5 minutes and their few hours of history are dropped.
- The REST API poll uses the host's interface address; `{$SFOS.API.PORT}` (default 4444) sets the port and `{$SFOS.API.URL}` is only needed for interface names.

## 1.4

- Zone item per interface from the REST API, with a Warning when an interface's zone changes, polled every `{$SFOS.API.INTERVAL}`.

## 1.3

- Interface names assigned on the firewall, read from the SFOS v23 REST API, shown on item names. WAN ports can be detected by zone.
- REST API status item, with an alert after 3 failed polls in a row.

## 1.2.1

- Every element has a fixed UUID. The first upgrade onto 1.2.1 changes element IDs once; on Zabbix 6.0.13 or later these are matched by key, so the import preview shows updates, not remove-and-add pairs.

## 1.2

- Hardware sensors from the SFOS v22+ MIB: CPU and NPU temperature, fans, power supplies and PoE, discovered per model.

## 1.1.1

- Fixed import of trigger prototypes on item prototypes.

## 1.1

- Monthly WAN usage items: GB, average, peak and 95th percentile per direction, tagged `report: monthly`. WAN link alerts raised to High.

## 1.0

- First release: dependency chain (ICMP > SNMP > everything else; port > VLANs; local gateway port > IPsec tunnels), interfaces keyed by name, admin-down ports skipped, xfrm interfaces graphed without alerts, VPN tunnels by connection name, system, HA and service monitoring.

---

Copyright (c) 2026 Richard Roderick (10D Tech). Released under the MIT License.
