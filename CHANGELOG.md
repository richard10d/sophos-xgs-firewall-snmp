# Changelog

Updating in place keeps history: item keys don't change between versions, except the zone items noted under 1.4.1. See *Upgrading to a newer version* in the [README](README.md).

## 1.5.1 — 2026-12-03

- Renamed the template to **Sophos XGS Firewall SNMP** and released it under the MIT License.
- Tested on XGS 116, XGS 126 and XGS 2100 with SNMPv2c and SNMPv3.
- README: SNMPv3 passphrase macros must be Text, not Secret text, on Zabbix 6.0.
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
