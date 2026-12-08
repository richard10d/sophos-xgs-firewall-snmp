# Installation and upgrades

[← Back to the README](../README.md)

## Requirements

- Zabbix server or proxy **7.0 or 8.0**, with the matching template file from the table above. Zabbix **6.0.13 or later** can use the frozen 6.0 file (version 1.15.2).
- Sophos Firewall running SFOS, with the SFOS-FIREWALL-MIB (enterprise OID 1.3.6.1.4.1.2604.5). Hardware sensors need SFOS v22 or later, and the REST API features need v23 or later.
- Zabbix admin rights, and super admin or equivalent on the Sophos Firewall.
- fping installed on the server or proxy that polls the firewall (for the ICMP check).
- SNMPv2c or SNMPv3. Credentials live on the host's SNMP interface, not in the template.

Tested on XGS 116, XGS 126 and XGS 2100 over both SNMPv2c and SNMPv3, with Zabbix 8.0 from version 1.15.2 (2.0.1 in use on Zabbix 8.0). Zabbix 6.0 was tested up to version 1.15.0, and its file is frozen at 1.15.2. The 7.0 file is built and validated with each release but not tested on a live server. Older SFOS versions are supported; only the hardware sensors (v22 or later) and the REST API features (v23 or later) need newer firmware. Other models, XG and virtual appliances should work but haven't been tested; confirm with the walks under [Verification](#verification). Virtual and cloud firewalls report no hardware sensors.

## Before you start

Menu paths in this guide are from Zabbix 6.0. In 7.0 and 8.0, **Configuration** is called **Data collection**.

1. Export the host's current Zabbix configuration as a backup (Configuration > Hosts > select host > Export).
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

---

[← Back to the README](../README.md) · Copyright (c) 2026 Richard Roderick (10D Tech). Released under the MIT License.
