# Development and releases

[← Back to the README](../README.md)


| Path | What it is |
| --- | --- |
| `zabbix-7.0/` | The template for Zabbix 7.0. **This is the source file**: make every change here. |
| `zabbix-8.0/` | Built from the 7.0 file. Don't edit it by hand. |
| `zabbix-6.0/` | Frozen at version 1.15.2 for Zabbix 6.0 users. Not built or changed any more. |
| `docs/` | The documentation pages linked from the README; `docs/images/` holds the social preview image. |
| `.github/` | Issue forms and the pull request checklist. |
| `SECURITY.md` | How to report a security problem privately. |
| `CONTRIBUTING.md` | How to report bugs, test and propose changes. |
| `tools/` | The SNMPv3 switch script, the SNMPv3 test script and the dashboard script. |
| `build/` | The build script that makes the 8.0 file. |

To make a new release:

1. Edit `zabbix-7.0/Sophos_XGS_Firewall_SNMP.yaml` and update the version number in its description.
2. Run `python3 build/build_templates.py --fetch`. It downloads the Zabbix 7.0 and 8.0 front-end source, checks the 7.0 file with Zabbix 7.0's strict import validation and item API rules, then runs Zabbix 8.0's own import validation and converters on it, the same steps Zabbix takes when you import a 7.0 file. It writes the 8.0 file, checks it with 8.0's strict import validation and item API rules, and checks that both keep the same element IDs. It needs PHP 8 with bcmath, Python 3 with PyYAML, and git.
3. Add the release to `CHANGELOG.md`, commit, then on GitHub create a release tagged with the version (for example `v1.16.0`). Attach the 7.0 and 8.0 template files, renamed with their Zabbix version, for example `Sophos_XGS_Firewall_SNMP_zabbix-8.0.yaml`. Zabbix 6.0 users stay on the v1.15.2 release.

---

[← Back to the README](../README.md) · Copyright (c) 2026 Richard Roderick (10D Tech). Released under the MIT License.
