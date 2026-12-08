# Security policy

Copyright (c) 2026 Richard Roderick (10D Tech). Released under the MIT License.

## Reporting a problem

Please **don't** open a public issue for a security problem. Report it privately instead:

1. Go to this repository's **Security** tab and click **Report a vulnerability**
   ([direct link](https://github.com/richard10d/sophos-xgs-firewall-snmp/security/advisories/new)).
2. Describe what you found, how to reproduce it, and which version you used.

You'll get a reply when the report has been reviewed. This is a volunteer project with no
guaranteed response time.

## What counts

- The scripts in `tools/` handle Zabbix API tokens, SNMPv3 passphrases and the Sophos API key.
  Anything that could expose those (written to disk, shown on screen, sent somewhere
  unexpected) is a security problem.
- A template setting that weakens the firewall or Zabbix, for example by sending a credential
  in clear text where it shouldn't.

Problems in Sophos Firewall or Zabbix themselves should go to Sophos or Zabbix through their own
security reporting processes.

## Supported versions

| Version | Supported |
| --- | --- |
| 2.x (Zabbix 7.0 and 8.0) | Yes |
| 1.15.2 (Zabbix 6.0, frozen) | Critical fixes only, at the maintainer's discretion |
| Earlier | No |

## Never post secrets

Don't include passwords, SNMP community strings or passphrases, API keys or tokens in any
issue, discussion or report. If you posted one by mistake, rotate it straight away; deleting
the post doesn't make it safe.
