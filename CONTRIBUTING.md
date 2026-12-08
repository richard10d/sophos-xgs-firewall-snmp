# Contributing

Copyright (c) 2026 Richard Roderick (10D Tech). Released under the MIT License.

Thanks for helping. This is a small, volunteer-maintained project, so clear reports and focused
changes are the most useful contributions. There's no guaranteed response time.

## Ways to help

- **Report a bug** with the [bug report form](../../issues/new/choose). Include your Zabbix
  version, firewall model and SFOS version.
- **Test on something new.** Results from models other than the XGS 116, 126 and 2100, from
  XG or virtual firewalls, or from a live Zabbix 7.0 server are especially welcome, even when
  everything works. Open an issue with what you tested.
- **Suggest a feature** with the feature request form. Mention the SNMP OID or REST API
  endpoint if you know it.
- **Improve the docs.** Corrections to `README.md` or `docs/` are as welcome as template changes.

Security problems: don't open an issue. Follow [SECURITY.md](SECURITY.md) instead.

## Keep real data out

Before you post a walk, log, screenshot or file, remove IP addresses, serial numbers, host,
tunnel and site names, and anything else that identifies a network. Never include passwords,
SNMP community strings or passphrases, API keys or tokens. If one slips through, rotate it
straight away; deleting the post doesn't make it safe.

## Making a change

1. **Fork** the repository and create a branch for your change.
2. **Edit the right file.** Template changes go in `zabbix-7.0/Sophos_XGS_Firewall_SNMP.yaml`
   only. The 8.0 file is built from it, and the 6.0 file is frozen at 1.15.2.
3. **Keep upgrades safe.** Don't change existing item keys or UUIDs: Zabbix uses them to match
   items on import, and changing them loses history. New elements need new, unique UUIDs.
4. **Build and check.** Run `python3 build/build_templates.py --fetch`. It builds the 8.0 file
   and runs Zabbix 7.0's and 8.0's own import validation and item API checks. It needs PHP 8
   with bcmath, Python 3 with PyYAML, and git. Commit the 7.0 file and the generated 8.0 file
   together.
5. **Update the docs.** Add your change to `CHANGELOG.md` under a new version, and update
   `README.md` or `docs/` where behaviour changes.
6. **Open a pull request** and fill in its checklist, including what you tested it on (Zabbix
   version, firewall model, SFOS version).

For scripts in `tools/`: never accept passwords, passphrases or keys as command-line
arguments, never write them to disk, and keep a dry run as the default where a script changes
anything.

More detail on the build and releases: [docs/development.md](docs/development.md).

## Licensing

By contributing, you agree that your contribution is released under this project's
[MIT License](LICENSE).

## Be respectful

Be courteous and constructive in issues and pull requests. Discussion is about the template,
not the people. The maintainer may close or lock threads that aren't.
