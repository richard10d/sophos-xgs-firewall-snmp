#!/usr/bin/env python3
# Copyright (c) 2026 Richard Roderick (10D Tech)
# SPDX-License-Identifier: MIT
"""Switch the SNMP interface of every firewall that uses the "Sophos XGS Firewall SNMP"
template to SNMPv3, through the Zabbix API.

Each host's main SNMP interface gets these settings (change them with the options below):

  SNMP version              SNMPv3
  Context name              (empty)
  Security name             {$SNMPV3_SECURITYNAME}
  Security level            authPriv
  Authentication protocol   SHA256
  Authentication passphrase {$SNMPV3_AUTHPASS}
  Privacy protocol          AES128
  Privacy passphrase        {$SNMPV3_PRIVATEPASS}
  Use bulk requests         on

The IP address, DNS name, "Connect to" choice and port are left as they are, and so is any
other SNMP setting (such as max repetitions on 7.0 and later).

Safety:
  * It is a dry run unless --apply is given.
  * Hosts are skipped if any of the three macros is not defined on the host, a template it
    uses, or globally, because SNMP would stop working there.
  * Before changing anything, --apply saves every interface's current settings to a backup
    file (mode 600). --rollback <file> --apply puts them back.
  * Configure SNMPv3 on each firewall first. A host switched before its firewall has the
    matching SNMPv3 user goes unavailable until it does.

With --set-macros --apply, it first sets each host's macros: it asks for
{$SNMPV3_SECURITYNAME}, {$SNMPV3_AUTHPASS}, {$SNMPV3_PRIVATEPASS}, {$SFOS.API.KEY} and an
an optional VPN group ({$SFOS.VPN.GROUP}, e.g. a Client code), optional WAN2-WAN4
addresses ({$SFOS.WAN2.ADDRESS} etc.; entering one also sets that WAN's
{$SFOS.WANn.CHECK} = 1, and entering "-" clears it and sets the check to 0),
and builds {$SFOS.API.URL} itself as https://<the interface's DNS name or IP>:<port>, using
whichever address "Connect to" uses and the host's {$SFOS.API.PORT} (or --api-port, 4444).
Passphrases and the API key are typed at hidden prompts and saved as Secret text; they are
never shown or written to the backup file. Press Enter to keep a macro as it is. On Zabbix
6.0, {$SFOS.API.KEY} is saved as Text when {$SFOS.API.URL} is set, because 6.0 masks Secret
text in the discovery script that uses both.

--url is the address of your Zabbix web front end (the one you log in to), not a firewall.

The API token is read from the ZABBIX_API_TOKEN environment variable, or asked for at a
hidden prompt. It is never accepted on the command line. Works with Zabbix 6.0, 7.0 and 8.0.

Examples:
  ./set_snmpv3_interface.py --url https://zabbix.example.lan
  ./set_snmpv3_interface.py --url https://zabbix.example.lan --host "Site A firewall" --apply
  ./set_snmpv3_interface.py --url https://zabbix.example.lan --host "Site A firewall" --set-macros --apply
  ./set_snmpv3_interface.py --url https://zabbix.example.lan --status
  ./set_snmpv3_interface.py --url https://zabbix.example.lan --rollback snmpv3-backup-20261203-1310.json --apply
"""
import argparse
import datetime
import getpass
import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.request

VERSION = '1.6.0'
DEFAULT_TEMPLATE = 'Sophos XGS Firewall SNMP'
INTERFACE_TYPE_SNMP = 2
# Values from ui/include/defines.inc.php; the same in Zabbix 6.0, 7.0 and 8.0.
SECURITY_LEVELS = {'noAuthNoPriv': 0, 'authNoPriv': 1, 'authPriv': 2}
AUTH_PROTOCOLS = {'MD5': 0, 'SHA1': 1, 'SHA224': 2, 'SHA256': 3, 'SHA384': 4, 'SHA512': 5}
PRIV_PROTOCOLS = {'DES': 0, 'AES128': 1, 'AES192': 2, 'AES256': 3, 'AES192C': 4, 'AES256C': 5}
VERSIONS = {'1': 'SNMPv1', '2': 'SNMPv2c', '3': 'SNMPv3'}
AVAILABLE = {'0': 'unknown', '1': 'available', '2': 'unavailable'}
MACRO_TEXT, MACRO_SECRET = 0, 1
# (macro, prompt, secret, required for the SNMPv3 switch)
HOST_MACROS = [
    ('{$SNMPV3_SECURITYNAME}', 'SNMPv3 security name (user name)', False),
    ('{$SNMPV3_AUTHPASS}', 'SNMPv3 authentication passphrase', True),
    ('{$SNMPV3_PRIVATEPASS}', 'SNMPv3 privacy passphrase', True),
    ('{$SFOS.API.KEY}', 'Sophos REST API key (Enter = none)', True),
    ('{$SFOS.VPN.GROUP}', 'VPN group for peer correlation, e.g. a Client code (Enter = none)', False),
]
VPN_GROUP_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.\-]{0,63}$')
API_URL = '{$SFOS.API.URL}'   # not asked for: built from the host's SNMP interface address
EXTRA_WANS = (2, 3, 4)   # WAN1 is always the host interface address
WAN_MACROS = [m for n in EXTRA_WANS for m in ('{$SFOS.WAN%d.ADDRESS}' % n, '{$SFOS.WAN%d.CHECK}' % n)]
FIELDS = ['version', 'contextname', 'securityname', 'securitylevel', 'authprotocol', 'authpassphrase',
          'privprotocol', 'privpassphrase', 'bulk']


class ApiError(Exception):
    pass


class ZabbixApi:
    def __init__(self, url, token, insecure=False, ca_file=None, timeout=30):
        url = url.rstrip('/')
        if not url.endswith('api_jsonrpc.php'):
            url += '/api_jsonrpc.php'
        self.url, self.token, self.timeout, self.n = url, token, timeout, 0
        self.header_auth = False   # 7.0 and later take the token as an HTTP Bearer header
        self.ctx = ssl._create_unverified_context() if insecure else ssl.create_default_context(cafile=ca_file)

    def call(self, method, params, auth=True):
        self.n += 1
        body = {'jsonrpc': '2.0', 'method': method, 'params': params, 'id': self.n}
        headers = {'Content-Type': 'application/json-rpc'}
        if auth and self.header_auth:
            headers['Authorization'] = 'Bearer ' + self.token
        elif auth:
            body['auth'] = self.token   # Zabbix 6.0 takes the token in the request body
        req = urllib.request.Request(self.url, data=json.dumps(body).encode('utf-8'), headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout, context=self.ctx) as r:
                reply = json.loads(r.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            raise ApiError('%s: HTTP %s from %s' % (method, e.code, self.url))
        except urllib.error.URLError as e:
            raise ApiError('%s: cannot reach %s (%s). --url must be your Zabbix web front end, the address you '
                           'log in to in a browser (http or https as there, plus /zabbix if it uses that path).'
                           % (method, self.url, e.reason))
        except ValueError:
            raise ApiError('%s: the reply was not JSON. Check that --url points at the Zabbix front end.' % method)
        if 'error' in reply:
            err = reply['error']
            raise ApiError('%s: %s %s' % (method, err.get('message', ''), err.get('data', '')))
        return reply['result']


def get_token():
    token = os.environ.get('ZABBIX_API_TOKEN', '').strip()
    if token:
        return token
    if not sys.stdin.isatty():
        sys.exit('Set ZABBIX_API_TOKEN, or run from a terminal to be asked for the token.')
    return getpass.getpass('Zabbix API token: ').strip()


def describe(d):
    """One-line summary of interface details, without passphrase values."""
    v = str(d.get('version', ''))
    if v != '3':
        return VERSIONS.get(v, 'SNMP version %s' % v)
    lvl = {str(n): k for k, n in SECURITY_LEVELS.items()}.get(str(d.get('securitylevel')), '?')
    auth = {str(n): k for k, n in AUTH_PROTOCOLS.items()}.get(str(d.get('authprotocol')), '?')
    priv = {str(n): k for k, n in PRIV_PROTOCOLS.items()}.get(str(d.get('privprotocol')), '?')
    rep = ', max repetitions %s' % d['max_repetitions'] if d.get('max_repetitions') else ''
    return 'SNMPv3 %s %s/%s, name %s%s' % (lvl, auth, priv, d.get('securityname') or '(empty)', rep)


def macro_name(text):
    """'{$SNMPV3_AUTHPASS}' -> '{$SNMPV3_AUTHPASS}'; literal values return None (not checked)."""
    t = text.strip()
    return t if t.startswith('{$') and t.endswith('}') else None


def defined_macros(api, host):
    """Macro names defined on the host, its directly linked templates, or globally."""
    ids = [host['hostid']] + [t['templateid'] for t in host.get('parentTemplates', [])]
    names = {m['macro'] for m in api.call('usermacro.get', {'output': ['macro'], 'hostids': ids})}
    names |= {m['macro'] for m in api.call('usermacro.get', {'output': ['macro'], 'globalmacro': True})}
    return names


def host_macros(api, hostid):
    return {m['macro']: m for m in api.call('usermacro.get', {
        'output': ['hostmacroid', 'macro', 'value', 'type'], 'hostids': [hostid]})}


def ask(prompt, secret):
    if secret:
        first = getpass.getpass('    %s: ' % prompt)
        if first and getpass.getpass('    Again to confirm: ') != first:
            print('    The two entries differ; left unchanged.')
            return ''
        return first.strip()
    return input('    %s: ' % prompt).strip()


def api_url(iface, existing, default_port):
    """https://<DNS name or IP, whichever the interface connects to>:<{$SFOS.API.PORT} on the host, or default>."""
    addr = iface['ip'] if str(iface['useip']) == '1' else iface['dns']
    if not addr:
        return None
    if ':' in addr:
        addr = '[%s]' % addr   # IPv6
    port = (existing.get('{$SFOS.API.PORT}') or {}).get('value') or default_port
    return 'https://%s:%s' % (addr, port)


def set_host_macros(api, host, zver, iface, default_port):
    """Prompts for the SNMPv3 macros and API key on one host, builds the API URL, and saves them."""
    print('  %s' % host['name'])
    existing = host_macros(api, host['hostid'])
    values = {}
    for macro, prompt, secret in HOST_MACROS:
        have = macro in existing
        hint = ' [set; Enter keeps it]' if have else ''
        values[macro] = ask(prompt + hint, secret)
        if macro == '{$SFOS.VPN.GROUP}' and values[macro]:
            if VPN_GROUP_RE.match(values[macro]):
                values[macro] = values[macro].upper()
            else:
                print('    Letters, digits, . _ - only (up to 64); VPN group left unchanged.')
                values[macro] = ''
    url = api_url(iface, existing, default_port) if iface else None
    if url and (existing.get(API_URL) or {}).get('value') != url:
        values[API_URL] = url
        print('    %s = %s' % (API_URL, url))
    elif url:
        values[API_URL] = ''
        print('    %s already %s' % (API_URL, url))
    else:
        values[API_URL] = ''
        print('    %s not set: the SNMP interface has no address' % API_URL)
    for n in EXTRA_WANS:
        addr_m, check_m = '{$SFOS.WAN%d.ADDRESS}' % n, '{$SFOS.WAN%d.CHECK}' % n
        have = (existing.get(addr_m) or {}).get('value')
        ans = ask('WAN%d address, public IP or DNS name (Enter = %s%s)'
                  % (n, 'keep ' + have if have else 'none', ', - = remove' if have else ''), False)
        if ans == '-' and have:
            values[addr_m], values[check_m] = None, '0'
        elif ans == '-':
            values[addr_m], values[check_m] = '', ''
        else:
            values[addr_m], values[check_m] = ans, ('1' if ans else '')
    url_set = bool(url) or bool((existing.get(API_URL) or {}).get('value'))
    changed = []
    for macro, _prompt, secret in HOST_MACROS + [(API_URL, '', False)] + [(m, '', False) for m in WAN_MACROS]:
        value = values[macro]
        if value is None:   # "-": remove the address macro from the host
            if macro in existing:
                api.call('usermacro.delete', [existing[macro]['hostmacroid']])
                changed.append('%s (removed)' % macro)
            continue
        if not value:
            continue
        mtype = MACRO_SECRET if secret else MACRO_TEXT
        if macro == '{$SFOS.API.KEY}' and zver == '6.0' and url_set:
            mtype = MACRO_TEXT
        if macro in existing:
            api.call('usermacro.update', {'hostmacroid': existing[macro]['hostmacroid'], 'value': value, 'type': mtype})
        else:
            api.call('usermacro.create', {'hostid': host['hostid'], 'macro': macro, 'value': value, 'type': mtype})
        changed.append('%s (%s)' % (macro, 'Secret text' if mtype == MACRO_SECRET else 'Text'))
    print('    saved: %s' % (', '.join(changed) if changed else 'nothing'))
    return changed


def select_hosts(api, args):
    tpl = api.call('template.get', {'output': ['templateid'], 'filter': {'host': [args.template]}})
    if not tpl:
        sys.exit('Template "%s" not found, or this token cannot read it.' % args.template)
    hosts = api.call('host.get', {'output': ['hostid', 'host', 'name'], 'templateids': [tpl[0]['templateid']],
                                  'selectParentTemplates': ['templateid'], 'sortfield': 'name'})
    if args.host:
        want = set(args.host)
        hosts = [h for h in hosts if h['host'] in want or h['name'] in want]
        for u in sorted(want - {h['host'] for h in hosts} - {h['name'] for h in hosts}):
            print('Not found among hosts using the template: %s' % u, file=sys.stderr)
    if not hosts:
        sys.exit('No matching hosts use the template.')
    return hosts


def snmp_interfaces(api, hostids):
    rows = api.call('hostinterface.get', {
        'output': ['interfaceid', 'hostid', 'main', 'type', 'useip', 'ip', 'dns', 'port', 'details',
                   'available', 'error'],
        'hostids': hostids, 'filter': {'type': INTERFACE_TYPE_SNMP}})
    by_host = {}
    for r in rows:
        by_host.setdefault(r['hostid'], []).append(r)
    return by_host


def status(api, args):
    hosts = select_hosts(api, args)
    ifs = snmp_interfaces(api, [h['hostid'] for h in hosts])
    for h in hosts:
        for i in sorted(ifs.get(h['hostid'], []), key=lambda r: r['main'], reverse=True):
            addr = i['ip'] if str(i['useip']) == '1' else i['dns']
            err = (' - ' + i['error']) if i.get('error') else ''
            print('%-40s %-22s %-50s %s%s' % (h['name'], '%s:%s' % (addr, i['port']), describe(i['details']),
                                              AVAILABLE.get(str(i.get('available')), '?'), err))
        if not ifs.get(h['hostid']):
            print('%-40s no SNMP interface' % h['name'])


def change(api, args):
    target = {
        'version': '3',
        'contextname': args.context_name,
        'securityname': args.security_name,
        'securitylevel': str(SECURITY_LEVELS[args.security_level]),
        'authprotocol': str(AUTH_PROTOCOLS[args.auth_protocol]),
        'authpassphrase': args.auth_passphrase,
        'privprotocol': str(PRIV_PROTOCOLS[args.priv_protocol]),
        'privpassphrase': args.priv_passphrase,
        'bulk': '0' if args.no_bulk else '1',
    }
    if args.zver != '6.0':
        # Zabbix 7.0+: rows per GetBulk request for walk[] items. The template walks whole interface
        # columns, so a higher value means fewer round trips to the firewall.
        target['max_repetitions'] = str(args.max_repetitions)
    needed = [m for m in (macro_name(args.security_name),
                          macro_name(args.auth_passphrase) if args.security_level != 'noAuthNoPriv' else None,
                          macro_name(args.priv_passphrase) if args.security_level == 'authPriv' else None) if m]

    hosts = select_hosts(api, args)
    ifs = snmp_interfaces(api, [h['hostid'] for h in hosts])
    main_if = {hid: next((r for r in rows if str(r['main']) == '1'), None) for hid, rows in ifs.items()}
    if args.set_macros:
        if args.apply:
            if not sys.stdin.isatty():
                sys.exit('--set-macros needs a terminal to prompt for the values.')
            print('Macros for %d host(s). Press Enter to keep a macro as it is.' % len(hosts))
            for h in hosts:
                set_host_macros(api, h, args.zver, main_if.get(h['hostid']), args.api_port)
        else:
            print('DRY RUN: --set-macros would ask for these macros on each host (current state shown):')
            for h in hosts:
                have = host_macros(api, h['hostid'])
                iface = main_if.get(h['hostid'])
                url = api_url(iface, have, args.api_port) if iface else None
                print('  %s: %s; %s -> %s' % (h['name'], ', '.join('%s %s' % (m, 'set' if m in have else 'missing')
                                                                  for m, _p, _s in HOST_MACROS),
                                             API_URL, url or 'not set (no interface address)'))
    print('%s %d host(s). Target: %s, bulk %s.%s' % (
        'APPLY:' if args.apply else 'DRY RUN:', len(hosts), describe(target), 'on' if target['bulk'] == '1' else 'off',
        '' if args.apply else ' Nothing is changed; add --apply.'))
    todo, counts = [], {'change': 0, 'same': 0, 'skip': 0}
    for h in hosts:
        rows = [r for r in ifs.get(h['hostid'], []) if args.all_interfaces or str(r['main']) == '1']
        if not rows:
            counts['skip'] += 1
            print('  - %s: no main SNMP interface, skipped' % h['name'])
            continue
        missing = sorted(set(needed) - defined_macros(api, h))
        if missing and args.set_macros and not args.apply:
            print('  ? %s: %s missing now; --set-macros --apply would ask for them first'
                  % (h['name'], ', '.join(missing)))
            missing = []
        if missing:
            counts['skip'] += 1
            print('  ! %s: %s not defined on the host, its templates or globally; skipped (SNMP would fail)'
                  % (h['name'], ', '.join(missing)))
            continue
        for r in rows:
            cur = r['details']
            if all(str(cur.get(k, '')) == target[k] for k in target):
                counts['same'] += 1
                print('  = %s: already set' % h['name'])
                continue
            counts['change'] += 1
            print('  ~ %s: %s -> %s' % (h['name'], describe(cur), describe(target)))
            todo.append((h, r))

    if args.apply and todo:
        path = args.backup or 'snmpv3-backup-%s.json' % datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
        backup = [{'hostid': h['hostid'], 'host': h['name'], 'interfaceid': r['interfaceid'], 'details': r['details']}
                  for h, r in todo]
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w') as f:
            json.dump({'created': datetime.datetime.now().isoformat(timespec='seconds'), 'url': api.url,
                       'interfaces': backup}, f, indent=2)
        print('Backup of the current settings: %s (keep it private; it can hold v2c community strings)' % path)
        for h, r in todo:
            details = {k: v for k, v in r['details'].items() if k != 'community'}
            details.update(target)
            api.call('hostinterface.update', {'interfaceid': r['interfaceid'], 'details': details})
            print('  updated %s' % h['name'])
    verb = 'changed' if args.apply else 'to change'
    print('%s: %d %s, %d already set, %d skipped' % ('Done' if args.apply else 'Dry run', counts['change'], verb,
                                                    counts['same'], counts['skip']))
    if args.apply and todo:
        print('Check in a few minutes with --status: each host should show "available".')


def rollback(api, args):
    data = json.load(open(args.rollback))
    rows = data.get('interfaces', [])
    print('%s restore %d interface(s) from %s (saved %s).%s' % (
        'APPLY:' if args.apply else 'DRY RUN:', len(rows), args.rollback, data.get('created', '?'),
        '' if args.apply else ' Nothing is changed; add --apply.'))
    current = {r['interfaceid']: r for r in api.call('hostinterface.get', {
        'output': ['interfaceid', 'details'], 'interfaceids': [x['interfaceid'] for x in rows]})}
    for x in rows:
        if x['interfaceid'] not in current:
            print('  - %s: interface no longer exists, skipped' % x['host'])
            continue
        print('  ~ %s: %s -> %s' % (x['host'], describe(current[x['interfaceid']]['details']), describe(x['details'])))
        if args.apply:
            api.call('hostinterface.update', {'interfaceid': x['interfaceid'], 'details': x['details']})


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    p.add_argument('--url', required=True,
                   help='your Zabbix web front end (the page you log in to), e.g. http://zabbix.example.lan/zabbix')
    p.add_argument('--template', default=DEFAULT_TEMPLATE, help='template name (default: %(default)s)')
    p.add_argument('--host', action='append', default=[],
                   help='only this host (host name or visible name); repeat for more')
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--status', action='store_true', help='list each host\'s SNMP settings and availability')
    mode.add_argument('--rollback', metavar='FILE', help='restore the settings saved in a backup file')
    p.add_argument('--apply', action='store_true', help='make the changes (default: dry run)')
    p.add_argument('--backup', metavar='FILE', help='backup file name (default: snmpv3-backup-<date-time>.json)')
    p.add_argument('--set-macros', action='store_true',
                   help='ask for each host\'s SNMPv3 and REST API macros and save them on the host first')
    p.add_argument('--api-port', default='4444',
                   help='firewall web admin port for {$SFOS.API.URL} when the host has no {$SFOS.API.PORT} (default: %(default)s)')
    p.add_argument('--all-interfaces', action='store_true', help='change every SNMP interface, not just the main one')
    p.add_argument('--security-name', default='{$SNMPV3_SECURITYNAME}', help='default: %(default)s')
    p.add_argument('--security-level', choices=list(SECURITY_LEVELS), default='authPriv')
    p.add_argument('--auth-protocol', choices=list(AUTH_PROTOCOLS), default='SHA256')
    p.add_argument('--auth-passphrase', default='{$SNMPV3_AUTHPASS}', help='default: %(default)s')
    p.add_argument('--priv-protocol', choices=list(PRIV_PROTOCOLS), default='AES128')
    p.add_argument('--priv-passphrase', default='{$SNMPV3_PRIVATEPASS}', help='default: %(default)s')
    p.add_argument('--context-name', default='', help='default: empty')
    p.add_argument('--no-bulk', action='store_true', help='turn off "Use bulk requests"')
    p.add_argument('--max-repetitions', type=int, default=50, choices=range(1, 101), metavar='1-100',
                   help='Zabbix 7.0+: "Max repetition count" for walk[] (rows per bulk request; default 50)')
    p.add_argument('--insecure', action='store_true', help="don't verify the front end's TLS certificate")
    p.add_argument('--ca-file', help='CA bundle for a self-signed front-end certificate')
    p.add_argument('--version', action='version', version='%(prog)s ' + VERSION)
    a = p.parse_args()
    for name in ('auth_passphrase', 'priv_passphrase'):
        if not macro_name(getattr(a, name)) and getattr(a, name):
            sys.exit('--%s must be a macro such as {$SNMPV3_AUTHPASS}, so no passphrase is typed on the command '
                     'line or stored in the backup file.' % name.replace('_', '-'))

    if a.insecure:
        print('WARNING: TLS certificate checks are off; use --ca-file where you can.', file=sys.stderr)
    api = ZabbixApi(a.url, get_token(), insecure=a.insecure, ca_file=a.ca_file)
    try:
        version = api.call('apiinfo.version', {}, auth=False)
        if version.split('.')[0] not in ('6', '7', '8'):
            sys.exit('Zabbix %s found. This script supports 6.0, 7.0 and 8.0.' % version)
        api.header_auth = not version.startswith(('6.0.', '6.2.'))
        a.zver = '.'.join(version.split('.')[:2])
        if a.status:
            status(api, a)
        elif a.rollback:
            rollback(api, a)
        else:
            change(api, a)
    except ApiError as e:
        sys.exit('Zabbix API error: %s' % e)


if __name__ == '__main__':
    main()
