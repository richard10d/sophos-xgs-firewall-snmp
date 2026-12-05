# Sophos XGS Firewall SNMP — Zabbix template

A Zabbix template for Sophos Firewall (SFOS) over SNMP, built to raise **one root-cause alert per failure** instead of an alert storm. It also handles interfaces that come and go (VPN xfrm tunnels), skips admin-down ports, and can read the interface names and zones you assign on the firewall from its REST API.

- **Version:** 2.0.1 for Zabbix 7.0 and 8.0; 1.15.2 (frozen) for Zabbix 6.0 (see [CHANGELOG.md](CHANGELOG.md))
- **License:** MIT (see [LICENSE](LICENSE))
- **Author:** Richard Roderick, 10D Tech

Copyright (c) 2026 Richard Roderick (10D Tech).

## Which file to use

Each Zabbix version has its own folder. Use the file that matches your Zabbix server; the same files are attached to each release on the [Releases](../../releases) page.

| Zabbix | Template file | Status |
| --- | --- | --- |
| 6.0 LTS (6.0.13 or later) | [`zabbix-6.0/Sophos_XGS_Firewall_SNMP.yaml`](zabbix-6.0/Sophos_XGS_Firewall_SNMP.yaml) | **Frozen at 1.15.2, no longer maintained.** Last tested on a 6.0 server with 1.15.0 (XGS 116, 126 and 2100). New features go into the 7.0 and 8.0 files only |
| 7.0 LTS | [`zabbix-7.0/Sophos_XGS_Firewall_SNMP.yaml`](zabbix-7.0/Sophos_XGS_Firewall_SNMP.yaml) | Passes Zabbix 7.0's import and item API validation; never tested on a 7.0 server |
| 8.0 LTS | [`zabbix-8.0/Sophos_XGS_Firewall_SNMP.yaml`](zabbix-8.0/Sophos_XGS_Firewall_SNMP.yaml) | **Tested** with 1.15.2 on a Zabbix 8.0 server; the version tested going forward. 2.0.0 (asynchronous polling) passes Zabbix 8.0's import and item API validation and awaits its first live test |

All three files are the same template with the same element IDs, so after you upgrade Zabbix you can import the newer file over the old one and keep all history (see [Upgrading Zabbix](#upgrading-zabbix-60--70--80)). Versions in between (6.2, 6.4, 7.2, 7.4) can import the file for the version below them.

The dashboard script in [`tools/`](tools) works with all three versions.

## What it does

| When this fails | You get | Suppressed |
|---|---|---|
| Firewall unreachable | Unavailable by ICMP ping | Everything else on the host |
| SNMP stops answering | No SNMP data collection | All SNMP-based alerts |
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

## Requirements

- Zabbix server or proxy **7.0 or 8.0**, with the matching template file from the table above. Zabbix **6.0.13 or later** can use the frozen 6.0 file (version 1.15.2).
- Sophos Firewall running SFOS, with the SFOS-FIREWALL-MIB (enterprise OID 1.3.6.1.4.1.2604.5). Hardware sensors need SFOS v22 or later, and the REST API features need v23 or later.
- Zabbix admin rights, and super admin or equivalent on the Sophos Firewall.
- fping installed on the server or proxy that polls the firewall (for the ICMP check).
- SNMPv2c or SNMPv3. Credentials live on the host's SNMP interface, not in the template.

Tested on XGS 116, XGS 126 and XGS 2100 over both SNMPv2c and SNMPv3, with Zabbix 8.0 from version 1.15.2. Zabbix 6.0 was tested up to version 1.15.0, and its file is frozen at 1.15.2. The 7.0 file is built and validated with each release but not tested on a live server. Older SFOS versions are supported; only the hardware sensors (v22 or later) and the REST API features (v23 or later) need newer firmware. Other models, XG and virtual appliances should work but haven't been tested; confirm with the walks under [Verification](#verification). Virtual and cloud firewalls report no hardware sensors.

## Before you start

1. Export the host's current Zabbix configuration as a backup (Configuration > Hosts > select host > Export).

Menu paths in this guide are from Zabbix 6.0. In 7.0 and 8.0, **Configuration** is called **Data collection**.
2. Have the SNMP credentials ready in your password manager. Don't paste them into tickets or chat.

## Installation

### 1. Sophos Firewall: enable SNMP

Menu names below match recent SFOS releases; confirm them on your firmware. Use SNMPv3 where you can: it authenticates each request and encrypts the traffic. SNMPv2c sends its community string in clear text.

1. **Administration > SNMP**: confirm the SNMP agent is enabled.
2. Add credentials for the poller, one of:
   - **SNMPv3:** a user under SNMPv3 users (for example `zabbix-ro`), authentication **SHA256**, encryption **AES**.
   - **SNMPv2c:** a community named with a random string of 20 or more letters and digits (never `public`), queries over v2c only, traps off.
   - Either way, allow the Zabbix server or proxy IP only (e.g. 172.16.1.20).
3. **Administration > Device access**: SNMP must be enabled for the zone the poller lives in (usually LAN). Ping should be allowed too.
4. If you're moving from v2c to v3, **don't remove the v2c community yet.** Do that after Verification passes.

### 2. Zabbix: configure the host's SNMP interface

**SNMPv2c**

1. Host > **Macros**, add `{$SNMP_COMMUNITY}` = the community string, type **Secret text**.
2. Host > **Interfaces** > SNMP interface: SNMP version SNMPv2, SNMP community `{$SNMP_COMMUNITY}`, Use bulk requests on.

**SNMPv3**

1. Host > **Macros**, add host-level macros. Set both passphrases to type **Secret text**:
   - `{$SNMPV3_SECURITYNAME}` = the SNMPv3 user name
   - `{$SNMPV3_AUTHPASS}` = authentication passphrase (Secret text)
   - `{$SNMPV3_PRIVATEPASS}` = privacy passphrase (Secret text)
2. Host > **Interfaces** > SNMP interface:
   - SNMP version: SNMPv3
   - Security name: `{$SNMPV3_SECURITYNAME}`
   - Security level: authPriv
   - Authentication protocol: SHA256
   - Authentication passphrase: `{$SNMPV3_AUTHPASS}`
   - Privacy protocol: AES128
   - Privacy passphrase: `{$SNMPV3_PRIVATEPASS}`
   - Use bulk requests: on
   - Max repetition count: 50 (Zabbix 7.0 and later; rows per bulk request, so each table walk takes fewer round trips)
3. To test the credentials from the proxy first, run `bash tools/snmpv3_test.sh 172.16.1.4`. It asks for the security name and both passphrases (hidden), reads the system name and Sophos device details, bulk-walks the Sophos branch the way Zabbix 7.0+ does, and explains common failures.
4. If snmpwalk works but Zabbix reports authentication errors, reload the SNMP cache on whichever process polls the host: `zabbix_server -R snmp_cache_reload` or `zabbix_proxy -R snmp_cache_reload`.

**Or switch every firewall with the script.** `tools/set_snmpv3_interface.py` makes the SNMPv3 change above on each host that uses the template, through the Zabbix API, and leaves the address, DNS name and port alone. With `--set-macros` it first asks for each host's `{$SNMPV3_SECURITYNAME}`, `{$SNMPV3_AUTHPASS}`, `{$SNMPV3_PRIVATEPASS}` and `{$SFOS.API.KEY}`, and builds `{$SFOS.API.URL}` itself from the interface's current DNS name or IP (whichever "Connect to" uses) and the host's `{$SFOS.API.PORT}`, or 4444: for example `https://firewall.example.lan:4444`. Passphrases and the API key are typed at hidden prompts and saved as Secret text (the API key as Text on 6.0, because the URL is set). Press Enter to keep a macro as it is. On Zabbix 7.0 and later it also sets **Max repetition count** to 50 (`--max-repetitions` to change it). `--url` is your Zabbix web front end, the address you log in to, not a firewall.

```
read -rsp 'Zabbix API token: ' ZABBIX_API_TOKEN; echo; export ZABBIX_API_TOKEN
python3 tools/set_snmpv3_interface.py --url https://zabbix.example.lan --set-macros             # preview
python3 tools/set_snmpv3_interface.py --url https://zabbix.example.lan --host "<host>" --set-macros --apply
python3 tools/set_snmpv3_interface.py --url https://zabbix.example.lan --status               # check availability
unset ZABBIX_API_TOKEN
```

- ⚠️ Set up the SNMPv3 user on each firewall first (step 1). A host switched before its firewall is ready goes unavailable until it is.
- It's a dry run without `--apply`, and it skips hosts where any of the three SNMPv3 macros isn't defined.
- `--apply` saves each interface's previous settings to `snmpv3-backup-<date-time>.json` (readable only by you). `--rollback <file> --apply` restores them. Macro values aren't in the backup and aren't rolled back.
- Do one firewall with `--host` and check `--status` shows it **available** before doing the rest.

### 3. Import the template

1. Configuration > Templates > **Import** > choose `Sophos_XGS_Firewall_SNMP.yaml` from the folder for your Zabbix version.
2. Leave the default rules (create new). It lands in *Templates/Network devices*.

### 4. Link it to the host and retire any old template

History in Zabbix belongs to each item. Another template's items use different keys from this one, so their history can't move across. You can keep it readable until it ages out:

1. Host > Templates: remove the old Sophos and interface templates with **Unlink**, not "Unlink and clear", and click **Update**. The old items stay on the host with their history.
2. Free the inventory fields. This template fills the host inventory fields **Name**, **Model**, **Serial number A**, **Serial number B**, **OS**, **OS (full details)**, **Contact** and **Location**, and Zabbix allows only one item per field ("Two items ... cannot populate one host inventory field"). In the host's Items list, open each leftover old item that fills one of them (typically device name, model, serial number and firmware) and set **Populates host inventory field** to **-None-**. Disabling the item isn't enough.
3. Host > Templates: link **Sophos XGS Firewall SNMP**. If the inventory error appears again, it names the field still taken; repeat step 2 for it.
4. Stop the leftovers polling and alerting. In the host's Items list, filter to the old items, select them all and click **Disable**. Do the same for the old discovery rules.
5. Old graphs remain available from each item's History link until the history and trend periods expire, typically 1 year for trends. After that, delete the disabled items.
   - ⚠️ **Unlink and clear** deletes the old items **and their history** immediately. This cannot be undone.
6. Wait for discovery (interfaces 1h, VPN 30m, hardware 1h) or run **Execute now** on each discovery rule. Discovered items can take several minutes to appear after Execute now.

### 5. Other firewalls

Repeat steps 1–4 for each firewall. If you moved from v2c to v3, remove the v2c community on each firewall once Verification passes.

## Verification

Run these from the server or proxy that polls the firewall. Replace the IP and placeholders with your values.

```
# SNMPv3
snmpwalk -v3 -l authPriv -u <secname> -a SHA-256 -A '<authpass>' -x AES -X '<privpass>' -On 172.16.1.4 <OID>
# SNMPv2c
snmpwalk -v2c -c '<community>' -On 172.16.1.4 <OID>
```

| Check | OID | Expected |
|---|---|---|
| Interface names | 1.3.6.1.2.1.31.1.1.1.1 | Port1, Port2, Port2.10, xfrm1… |
| Tunnel local gateway | 1.3.6.1.4.1.2604.5.1.6.1.1.1.1.7 | An interface name from the row above (e.g. Port2) |
| Tunnel type | 1.3.6.1.4.1.2604.5.1.6.1.1.1.1.6 | 1 host-to-host, 2 site-to-site, 3 tunnel-interface |
| Tunnel status | 1.3.6.1.4.1.2604.5.1.6.1.1.1.1.9 | 0 inactive, 1 active, 2 partially active |
| Service status block | 1.3.6.1.4.1.2604.5.1.3 | Integers 0–7 (3 = running) |

Then in Zabbix:

1. **Latest data**, filter tag `component: vpn`. Every "Local gateway interface status" item should show **up**. If one shows **Not supported**, its gateway text didn't match an interface name. On that host, set `{$SFOS.VPN.PARENT.CHECK:"<tunnel name>"}` = `0` so that tunnel uses the plain tunnel-down alert.
2. Filter tag `component: network`. VLAN rows should have a "Parent link status" item; physical ports should not.
3. Confirm the service items show sensible states (3 = running).
4. Functional test, **in a lab or a maintenance window, with the network owner's approval**: unplug a WAN that carries a test tunnel. Expect exactly one problem ("Interface PortX: Link down"). Plug it back in and confirm it resolves, and that the tunnel alert doesn't fire once the tunnel re-establishes.

## Upgrading to a newer version

Updating the template in place keeps all history. Item keys don't change between versions, and every element has a fixed ID (UUID).

1. Check the Zabbix version at the bottom of any page. It must be **6.0.13 or later**; earlier 6.0 builds can fail to match existing items on import.
2. Back up the current template: Configuration > Templates, tick it, **Export**.
3. Import the new file with **Create new** and **Update existing** ticked, and **Delete missing** unticked.
4. Check the preview screen before you click Import:
    - Good: existing items listed as unchanged (grey) or updated, and new items in green.
    - Stop and cancel: an existing item shown as removed (red) and the same key added again (green). That would replace the item and lose its history.

Version 1.5.1 renamed the template. Zabbix matches templates by UUID before name, so importing it over an earlier version renames the existing template in place and keeps its history. Update anything that refers to the template by its old name, such as API scripts.

**Upgrading to 2.0.0 (Zabbix 7.0 and 8.0).** 2.0.0 changes how values are polled, not what is monitored. In the import preview, the interface, tunnel, sensor, license, service, HA and device-information items show as **updated** (their type changes from SNMP agent to Dependent item), and nine *Raw: …* items show as new. No existing item should show as removed. Keys, names and IDs are unchanged, so history, graphs, alerts and dashboards carry on. Every proxy that polls these firewalls must also run Zabbix 7.0 or later.

## Upgrading Zabbix (6.0 → 7.0 → 8.0)

When you upgrade the Zabbix server, it converts the template already in its database, so monitoring carries on. Afterwards, import the file from the new version's folder over it, with the same import settings as above. Every version's file has the same template and element IDs, so Zabbix updates the template in place and keeps all history.

After moving off 6.0, you can switch `{$SFOS.API.KEY}` back to Secret text on hosts where you set it to Text; 7.0 and later pass Secret text to discovery scripts correctly.

## Rollback

1. Re-link the old template on the host (or re-import the host export from *Before you start*, step 1).
2. Unlink this template.
3. If SNMPv3 is the problem, set the host interface back to SNMPv2c. The community is still active on the firewall if you left it in step 1.4.
4. History removed by "Unlink and clear" cannot be restored.

## Tuning macros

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
| `{$SFOS.LIC.EXPIRY.WARN}` / `{$SFOS.LIC.EXPIRY.CRIT}` | 30 / 7 | Days before expiry for the Warning / High license alerts |
| `{$SFOS.LIC.CONTROL:"Web Protection"}` | 1 | 0 silences one license, e.g. one the Client chose not to renew |
| `{$SFOS.LIC.ACTIVE.LOOKBACK}` | 365d | The expired alert fires only if the license was subscribed or in trial within this window |
| `{$SFOS.LIC.STATUS.MATCHES}` | `^(1\|3\|4\|5)$` | License statuses discovered: evaluating, subscribed, expired, deactivated |
| `{$SFOS.VPN.PARENT.CHECK}` | 1 | 0 = plain tunnel-down alert (no gateway tie) |
| `{$SFOS.VPN.DOWN.TIME}` | 3m | Tunnel must be inactive this long |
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

## WAN usage reporting

Sophos does not send GUI interface names over SNMP. There are two ways to mark WAN ports:

- **By zone (SFOS v23+):** with the REST API set up (see [Interface names and zones](#interface-names-and-zones-from-the-sophos-rest-api-sfos-v23)), interfaces in the WAN zone are picked up automatically.
- **By name:** list the WAN ports per host in `{$NET.IF.WAN.MATCHES}`. This works on any firmware and adds to zone detection.

WAN ports then get a weekly and a monthly set of usage items:

| Item (per WAN port) | Weekly (tag `report: weekly`) | Monthly (tag `report: monthly`) | Unit |
|---|---|---|---|
| WAN downloaded / uploaded | Previous week | Previous calendar month | Bytes |
| WAN download / upload average | Previous week | Previous calendar month | bps |
| WAN download / upload peak | Previous week | Previous calendar month | bps (highest 3-minute average) |
| WAN download / upload 95th percentile | Previous week | Last 30 days, ending at midnight | bps |
| WAN download / upload peak utilization | Previous week | Previous calendar month | % of plan speed |
| WAN download / upload 95th percentile utilization | Previous week | Last 30 days | % of plan speed |
| WAN download / upload time above busy threshold | Previous week | Last 30 days | Time above `{$NET.IF.WAN.BUSY.PCT}` (80%) of plan speed |
| WAN availability | Previous week | Last 30 days | % of link checks that found the link up |
| WAN downtime | Previous week | Last 30 days | Time the link was not up |
| WAN outages | Previous week | Last 30 days | Times the link left the up state |

Each WAN port also gets two graphs: *WAN data per hour* (volume) and *WAN bandwidth (peak)*, which draws download and upload speed with the maximum kept at every point, so short bursts stay visible on a week-long graph.

**Utilization needs the plan speed.** Set the circuit's purchased speeds in Mbps on the firewall's host, per WAN port, with context: `{$NET.IF.WAN.DOWN.MBPS:"Port2"}` = `500` and `{$NET.IF.WAN.UP.MBPS:"Port2"}` = `50`. Use plain numbers in Mbps, not suffixes such as `500M`. Until a port's speeds are set, its utilization items read 0 and the dashboard script leaves those columns out. A *WAN download / upload utilization* item per port tracks the current rate as a percentage of the plan every 3 minutes; the busy-time figures count its samples.

**Availability** comes from the 1-minute link status checks, which WAN ports keep for 35 days. A period when the firewall didn't answer SNMP isn't counted as up or down; the ICMP and *No SNMP data* alerts cover that.

A week runs Monday 00:00 to Monday 00:00 in the Zabbix server's time zone. A *WAN downloaded / uploaded, previous hour* item per direction feeds both byte totals. WAN ports also keep 35 days of traffic history, which the percentiles need. Their link-down alerts are raised to **High** and tagged `role: wan`.

Why the monthly 95th percentile is a rolling 30 days: percentiles come from history, which can align to days and weeks but not to calendar months. A monthly report sent on the 1st therefore covers the 30 days ending at month end. The weekly percentile covers exactly the previous week.

### Steps

1. **Mark the WAN ports.** Use the REST API (WAN zone) or, on each firewall host, set `{$NET.IF.WAN.MATCHES}`, for example `^Port2$` or `^(Port2|Port3)$`. Use the names exactly as shown in Latest data.
2. **Rediscover.** Run **Execute now** on the host's *Network interfaces discovery* rule. Then filter Latest data by tag `role: wan` and confirm the WAN items appeared.
3. **Set the plan speeds** (optional, for utilization): `{$NET.IF.WAN.DOWN.MBPS:"<port>"}` and `{$NET.IF.WAN.UP.MBPS:"<port>"}` on each firewall host, in Mbps.
4. **Size the value cache.** ⚠️ The 30-day figures read up to 30 days of history through the server's value cache: about 14,400 traffic samples and 43,200 link status checks per WAN port, roughly 2 MB per port against an 8 MB default. The weekly figures read the same data, so they add little.
    - Set `ValueCacheSize=256M` in `zabbix_server.conf`.
    - Restart `zabbix-server` in a quiet window; monitoring pauses during the restart.
    - Afterwards, watch "Value cache, % used" in the Zabbix server health template.
5. **Expect a run-in period.** Hourly totals start at the next hour. The first complete weekly figures appear on the Monday after a full Monday-to-Sunday week of data, and the first monthly figures on the 1st after a full month.

### Dashboard per site

Make one dashboard per site for each report you send; the steps are the same for weekly and monthly.

1. Monitoring > Dashboard > **Create dashboard**, named for example "Site A – Internet usage, weekly".
2. Add a **Top hosts** widget, which Zabbix recommends in place of the deprecated Data overview widget:
    - **Hosts:** that site's firewall. **Host count** (called **Host limit** in 7.0 and 8.0): 1.
    - **Columns:** one per figure. For each, set Data to **Item value**, pick the item (for example "Interface WAN (Port2): WAN downloaded, previous week"), set Aggregation function to **none**, and give it a short Name such as "Downloaded".
    - Each WAN port has eight weekly items, all ending in ", previous week". The monthly items end in ", previous month", except the 95th percentiles, which end in ", last 30 days".
    - With two WAN ports, add one Top hosts widget per port so the row stays readable.
    - On Zabbix 7.2 or later, use the **Top items** widget instead. It selects items by pattern, such as `*previous week*`, so you don't need a column per figure.
3. Add a **Graph prototype** widget using "Interface {#IFLABEL}: WAN data per hour" from that firewall. The report's period sets the graph's time range.
4. Save.

### Build the dashboards automatically

`tools/wan_report_dashboards.py` builds the dashboards above through the Zabbix API: a weekly and a monthly dashboard for every firewall that uses this template. Each WAN port gets a usage table, a utilization and availability table, and the hourly data and peak bandwidth graphs side by side. Utilization columns appear only for ports whose plan speeds are set. It needs Python 3 and nothing else.

1. **Create an API token.** In Zabbix, go to **User settings > API tokens** and create one. Its user needs read access to the firewall hosts and a user role that allows API access and creating dashboards.
2. **Dry run.** On any machine that reaches the Zabbix front end, enter the token at a hidden prompt, then preview the changes:
    ```
    read -rsp 'Zabbix API token: ' ZABBIX_API_TOKEN; echo; export ZABBIX_API_TOKEN
    python3 tools/wan_report_dashboards.py --url https://zabbix.example.lan
    ```
    It lists each dashboard it would create, and changes nothing.
3. **Try one firewall.** Add `--host "<host name>" --apply`, then open the new dashboard and check the figures and the graph.
4. **Build the rest.** Run again with `--apply`. Add `--share-group "<user group>"` to give a group read-only access. Then run `unset ZABBIX_API_TOKEN`.

Things to know:

- Dashboards are named "<host> - Internet usage, weekly" or "monthly"; change this with `--name`. Hosts with no WAN report items yet are skipped.
- A dashboard that already exists with that name is left alone. ⚠️ `--replace` rebuilds it and discards any changes you made to it by hand.
- Run it again after adding firewalls or WAN ports; it creates only what's missing. After setting plan speeds, or upgrading from template 1.6 or earlier, rebuild with `--replace` to add the new tables and graph.
- New dashboards belong to the token's user and are private. The owner of a scheduled report must be able to open its dashboard, so share it with `--share-group` or use the same user.
- Use `--ca-file` if the front end has a self-signed certificate. `--insecure` turns certificate checks off.
- It works with Zabbix 6.0, 7.0 and 8.0 and writes each version's widget format. It stops on other versions (6.2, 6.4, 7.2, 7.4), because their widget formats differ.

### Scheduled PDF

Scheduled reports need the Zabbix web service and Google Chrome installed, plus `WebServiceURL` and `StartReportWriters` set in `zabbix_server.conf`. The Frontend URL must also be set under Administration > General > Other. Confirm the details against the Zabbix 6.0 "Setting up scheduled reports" page before installing.

1. Reports > Scheduled reports > **Create report**:

    | Setting | Weekly | Monthly |
    | --- | --- | --- |
    | Dashboard | The site's weekly dashboard | The site's monthly dashboard |
    | Period | Previous week | Previous month |
    | Cycle | Weekly, Monday | Monthly |
    | Start time | 06:00 | 06:00 |

2. Recipients must be Zabbix users with email media. Send to an internal group first and review before reports go out to anyone else. If you later send them directly, create a recipient-only Zabbix user per recipient with email media and no frontend access.
3. Use **Test** to send one immediately and check the PDF.

If you only want one report, skip the other's dashboard and schedule; its items cost nothing at the firewall.

### Accuracy notes

- Zabbix shows bytes with 1024-based prefixes, so "GB" figures read about 7% lower than an ISP's decimal GB.
- An hour that passes while the Zabbix server is down is not backfilled, so the totals undercount by that hour.
- The last hour of each week or month is counted in the next one, because each hourly total is stored just after its hour ends. The error is at most 1 hour in 168 for a week, or about 730 for a month.
- Don't use Execute now on the hourly items; a second run in the same hour can double-count it.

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

## Zabbix uplink: one alert when Zabbix itself loses internet

If you monitor firewalls over the internet and the Zabbix server (or proxy) loses its connection, every firewall fails at once. The import file includes a second template, **Zabbix Internet Uplink**, that turns this into a single alert.

1. Create a host, for example `Zabbix uplink`, monitored by the same server or proxy that polls your firewalls, and link **Zabbix Internet Uplink**. Zabbix requires an interface for ping checks, so give it one, for example an Agent interface on `127.0.0.1`; the pings go to their own targets, not to that address.
2. It pings `{$UPLINK.TARGET.1}`, `.2` and `.3` (1.1.1.1, 8.8.8.8 and 9.9.9.9 by default) every minute. *Zabbix server has lost internet access* (High) fires when all three fail three times in a row.
3. While it is down, every firewall's *Unavailable by ICMP ping*, WAN address alerts, *No SNMP data collection* and *Sophos REST API: requests failing* are suppressed. Each firewall checks this through its *Zabbix uplink: up* item, which counts the uplink as up if it answered within `{$SFOS.UPLINK.WINDOW}` (2 minutes), well before a firewall's 3 failed pings could raise an alert.

Without an uplink host, firewalls behave exactly as before. If your server and proxies use different internet connections, this check covers the connection of the poller that monitors the uplink host only.

Watch the proxy itself too: if a proxy stops, its firewalls go quiet rather than alerting. Use the Zabbix server health template or a proxy "last seen" alert for that.

## Multi-WAN and VPN peers

**Multi-WAN firewalls (up to 4 WANs).** WAN1 is always the host's interface address, the one Zabbix polls. For each extra WAN, set `{$SFOS.WAN2.ADDRESS}`, `{$SFOS.WAN3.ADDRESS}` or `{$SFOS.WAN4.ADDRESS}` to its public IP or DNS name and the matching `{$SFOS.WANn.CHECK}` to `1`. `tools/set_snmpv3_interface.py --set-macros` asks for WAN2 to WAN4; enter `-` to remove one. Zabbix then pings every WAN that is turned on:

| Situation | Alert |
| --- | --- |
| Every WAN that is turned on fails | *Unavailable by ICMP ping* (High); everything else on the firewall, and its VPN peers' tunnel alerts, are suppressed |
| WAN1 (host address) fails, another WAN answers | *Host address (WAN1) unreachable, reachable on another WAN* (Average); *No SNMP data collection* is suppressed, since SNMP goes to the host address |
| An extra WAN fails while the firewall is still reachable | *WAN2 address unreachable* (or WAN3, WAN4) (Warning) |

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

## Services and licenses

**Services.** Twelve SFOS services are checked every 5 minutes: DNS, HA, IPS, SSL VPN, IPsec VPN, Database, Network, Antivirus (`av`), Web server (`webserver`, the admin console and user portal), NTP (`ntp`), Logging (`logging`) and SSH (`ssh`). Each reports one of eight states (untouched, stopped, initializing, running, exiting, dead, frozen, unregistered).

- **Dead or frozen** always alerts (Average). That means a service that should be running has crashed or hung.
- **Stopped or untouched** doesn't alert by default, because that's how a service looks when it's unlicensed or not in use: IPS without a subscription, HA on a standalone firewall, SSL VPN at a site that doesn't use it.
- **Services you rely on:** set `{$SFOS.SERVICE.EXPECTED:"<service>"}` = `1` on the host, for example `{$SFOS.SERVICE.EXPECTED:"ips"}`. Then *Service IPS is not running* fires when it hasn't reported running for `{$SFOS.SERVICE.DOWN.TIME}` (15 minutes), for example after someone turns IPS off. A dead or frozen alert for the same service suppresses it, so a crash still raises one alert.

**Licenses.** *License discovery* reads the firewall's subscriptions twice a day: Base Firewall, Network Protection, Web Protection, Email Protection, Web Server Protection, Zero-Day Protection, Enhanced Support, Enhanced Plus Support and Central Orchestration. Only licenses the firewall holds (evaluating, subscribed, expired or deactivated) are discovered; *not subscribed* ones are left out, so features nobody bought raise nothing.

| Alert | Severity | When |
| --- | --- | --- |
| License X expires within 30 days | Warning | Subscribed or trial, 30 days or fewer left (`{$SFOS.LIC.EXPIRY.WARN}`) |
| License X expires within 7 days | High | 7 days or fewer left (`{$SFOS.LIC.EXPIRY.CRIT}`); suppresses the Warning |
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

## Repository layout and maintenance

| Path | What it is |
| --- | --- |
| `zabbix-7.0/` | The template for Zabbix 7.0. **This is the source file**: make every change here. |
| `zabbix-8.0/` | Built from the 7.0 file. Don't edit it by hand. |
| `zabbix-6.0/` | Frozen at version 1.15.2 for Zabbix 6.0 users. Not built or changed any more. |
| `tools/` | The SNMPv3 switch script, the SNMPv3 test script and the dashboard script. |
| `build/` | The build script that makes the 8.0 file. |

To make a new release:

1. Edit `zabbix-7.0/Sophos_XGS_Firewall_SNMP.yaml` and update the version number in its description.
2. Run `python3 build/build_templates.py --fetch`. It downloads the Zabbix 7.0 and 8.0 front-end source, checks the 7.0 file with Zabbix 7.0's strict import validation and item API rules, then runs Zabbix 8.0's own import validation and converters on it, the same steps Zabbix takes when you import a 7.0 file. It writes the 8.0 file, checks it with 8.0's strict import validation and item API rules, and checks that both keep the same element IDs. It needs PHP 8 with bcmath, Python 3 with PyYAML, and git.
3. Add the release to `CHANGELOG.md`, commit, then on GitHub create a release tagged with the version (for example `v1.16.0`). Attach the 7.0 and 8.0 template files, renamed with their Zabbix version, for example `Sophos_XGS_Firewall_SNMP_zabbix-8.0.yaml`. Zabbix 6.0 users stay on the v1.15.2 release.

## License

Released under the [MIT License](LICENSE). Copyright (c) 2026 Richard Roderick (10D Tech).

Created and maintained by Richard Roderick at 10D Tech.

## Acknowledgements

- **Sophos:** the OIDs come from Sophos's SFOS-FIREWALL-MIB, and the interface names and zones from the SFOS v23 Firewall Configuration REST API.
- **Zabbix:** the interface filter macros (`{$NET.IF.IFNAME.MATCHES}`, `{$NET.IF.IFADMINSTATUS.MATCHES}`, `{$NET.IF.IFOPERSTATUS.NOT_MATCHES}`) and the overall item and trigger layout follow the conventions of Zabbix's official SNMP templates, so they behave the way Zabbix users expect.
- **[loardracoon/sfos-topology](https://github.com/loardracoon/sfos-topology):** its notes on the SFOS REST API's interface endpoint and paging were a useful cross-check.

No third-party code is included in this repository.

## Trademarks

Sophos, Sophos Firewall and XGS are trademarks of Sophos Ltd. Zabbix and other product names are trademarks of their respective owners. This is an independent project and is not affiliated with, sponsored by or endorsed by Sophos or Zabbix.
