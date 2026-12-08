<!-- Copyright (c) 2026 Richard Roderick (10D Tech). Released under the MIT License. -->

## What this changes

<!-- One or two sentences. Link the issue if there is one (e.g. "Fixes #12"). -->

## Checklist

- [ ] Template changes are made in `zabbix-7.0/Sophos_XGS_Firewall_SNMP.yaml` only (the 8.0 file is built from it, and the 6.0 file is frozen).
- [ ] I ran `python3 build/build_templates.py --fetch` and it passed.
- [ ] Existing item keys and UUIDs are unchanged, so upgrades keep history.
- [ ] `CHANGELOG.md` and the docs are updated.
- [ ] No IP addresses, serial numbers, names or credentials from a real network are included.
- [ ] Tested on: <!-- Zabbix version, firewall model, SFOS version -->
