# Sophos XGS Firewall SNMP — Zabbix template

A Zabbix template for Sophos Firewall (SFOS) over SNMP, built to raise **one root-cause alert per failure** instead of an alert storm. It follows interfaces as they come and go, understands VPN tunnels and their peers, and can read the interface names and zones you assign on the firewall.

- **Version:** 2.0.3 for Zabbix 7.0 and 8.0; 1.15.2 (frozen) for Zabbix 6.0 (see [CHANGELOG.md](CHANGELOG.md))
- **License:** MIT (see [LICENSE](LICENSE))
- **Author:** Richard Roderick, 10D Tech

Copyright (c) 2026 Richard Roderick (10D Tech).

**Support:** provided as is, without warranty. Issues and pull requests are welcome, but there's no guaranteed response time. Before posting a walk, log or screenshot, remove IP addresses, serial numbers, tunnel and site names, and anything that identifies your network. To report a security problem privately, see [SECURITY.md](SECURITY.md).

**Community:** discussion on the [Zabbix forum](https://www.zabbix.com/forum/zabbix-cookbook/519081-sophos-xgs-firewall-snmp-template-zabbix-7-0-8-0) · submitted to the official [Zabbix community templates](https://github.com/zabbix/community-templates/pull/916) repository (under review).

## Which file to use

Each Zabbix version has its own folder. Use the file that matches your Zabbix server; the same files are attached to each release on the [Releases](https://github.com/richard10d/sophos-xgs-firewall-snmp/releases) page.

| Zabbix | Template file | Status |
| --- | --- | --- |
| 6.0 LTS (6.0.13 or later) | [`zabbix-6.0/Sophos_XGS_Firewall_SNMP.yaml`](zabbix-6.0/Sophos_XGS_Firewall_SNMP.yaml) | **Frozen at 1.15.2, no longer maintained.** Last tested on a 6.0 server with 1.15.0 (XGS 116, 126 and 2100). New features go into the 7.0 and 8.0 files only |
| 7.0 LTS | [`zabbix-7.0/Sophos_XGS_Firewall_SNMP.yaml`](zabbix-7.0/Sophos_XGS_Firewall_SNMP.yaml) | Passes Zabbix 7.0's import and item API validation; never tested on a 7.0 server |
| 8.0 LTS | [`zabbix-8.0/Sophos_XGS_Firewall_SNMP.yaml`](zabbix-8.0/Sophos_XGS_Firewall_SNMP.yaml) | **Tested.** In use with 2.0.3 on a Zabbix 8.0 server; the version tested going forward |

All three files are the same template with the same element IDs, so after you upgrade Zabbix you can import the newer file over the old one and keep all history (see [Upgrading Zabbix](docs/install.md#upgrading-zabbix-60--70--80)). Versions in between (6.2, 6.4, 7.2, 7.4) can import the file for the version below them.

The dashboard script in [`tools/`](tools) works with all three versions.


## What it does

| When this fails | You get | Suppressed |
|---|---|---|
| Firewall unreachable on every WAN | Unavailable by ICMP ping | Everything else on the host, and its VPN peers' tunnel alerts |
| Your Zabbix server's own internet | Zabbix server has lost internet access | Every firewall's reachability alerts |
| SNMP stops answering | No SNMP data collection | All SNMP-based alerts |
| A port (e.g. Port2) | Interface Port2: Link down | Its VLANs, and every IPsec tunnel using it |
| Tunnel only (peer or Phase 2 issue) | VPN <name>: Tunnel down | — |

Also: interfaces and VLANs, IPsec tunnels, multi-WAN reachability with packet loss and response time, HA, CPU, memory, disk, twelve SFOS services, license expiry, signature updates, hardware sensors (SFOS v22+), inventory, and weekly and monthly WAN usage reports. On Zabbix 7.0 and 8.0 it uses Zabbix's asynchronous SNMP polling. Details: [docs/features.md](docs/features.md).

## Quick start

1. **Firewall:** under *Administration > SNMP*, add an SNMPv3 user (SHA256 / AES) or a v2c community, and allow SNMP and ping from your Zabbix server or proxy only.
2. **Zabbix:** import the template file for your Zabbix version (table above) under *Data collection > Templates > Import*.
3. **Host:** set its SNMP interface to the firewall's address with your SNMPv3 or v2c credentials (as host macros), and link **Sophos XGS Firewall SNMP**. To switch many firewalls at once, use [`tools/set_snmpv3_interface.py`](tools/set_snmpv3_interface.py); to test credentials first, [`tools/snmpv3_test.sh`](tools/snmpv3_test.sh).
4. **Optional, SFOS v23+:** add a read-only REST API key as `{$SFOS.API.KEY}` for interface names and zone tracking.
5. **Optional:** set `{$SFOS.VPN.GROUP}` (e.g. a Client code) on firewalls that build tunnels to each other, extra WAN addresses (`{$SFOS.WAN2.ADDRESS}`…), and an uplink host for the *Zabbix Internet Uplink* template.
6. **Check:** after discovery runs (or *Execute now*), *Latest data* should show interfaces, tunnels and services updating.

Replacing another Sophos template? Read [Installation](docs/install.md#installation) first: it covers keeping old history and freeing the inventory fields.

## Documentation

| Page | Covers |
|---|---|
| [Installation and upgrades](docs/install.md) | Requirements, step-by-step setup (SNMPv2c and SNMPv3, the SNMPv3 scripts), verification, upgrading the template or Zabbix, rollback |
| [Configuration reference](docs/configuration.md) | Every macro you can tune, with defaults |
| [Features in detail](docs/features.md) | How the alerts are tied together, Zabbix uplink, data collection (proxy stopped collecting), multi-WAN and VPN peers, services and licenses, hardware, interface names and zones from the REST API |
| [WAN usage reporting](docs/reporting.md) | Weekly and monthly reports and the dashboard script |
| [Troubleshooting and notes](docs/troubleshooting.md) | Known limitations, Zabbix 7.0 and 8.0 notes |
| [Development and releases](docs/development.md) | Repository layout, the build, making a release |
| [Changelog](CHANGELOG.md) | What changed in each version |
| [Contributing](CONTRIBUTING.md) | Reporting bugs, testing, and proposing changes |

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
