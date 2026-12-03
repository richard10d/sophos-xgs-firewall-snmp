#!/usr/bin/env python3
# Copyright (c) 2026 Richard Roderick (10D Tech)
# SPDX-License-Identifier: MIT
"""Build WAN usage report dashboards for firewalls using the
"Sophos XGS Firewall SNMP" Zabbix template.

For each firewall host linked to the template, this creates one weekly and one
monthly dashboard. Each WAN port gets a usage table (data, average, peak and 95th
percentile), a utilization and availability table, and graphs of its hourly
data and peak bandwidth. Utilization columns appear only for ports whose plan
speed is set in {$NET.IF.WAN.DOWN.MBPS} / {$NET.IF.WAN.UP.MBPS}. The dashboards are ready to use in
Zabbix scheduled reports.

Supports Zabbix 6.0, 7.0 and 8.0 and writes widgets the way each version's own
front end saves them. It stops on other versions, because widget formats differ.

The script runs as a dry run unless --apply is given. It never changes or
deletes an existing dashboard unless --replace is given.

The API token is read from the ZABBIX_API_TOKEN environment variable, or asked
for at a hidden prompt. It is never accepted on the command line.

Examples:
  ./wan_report_dashboards.py --url https://zabbix.example.lan
  ./wan_report_dashboards.py --url https://zabbix.example.lan --host "Site A firewall" --apply
"""
import argparse
import getpass
import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.request

VERSION = '1.2.0'
DEFAULT_TEMPLATE = 'Sophos XGS Firewall SNMP'
DEFAULT_NAME = '{host} - Internet usage, {period}'

# Widget field types and constants; the same values in 6.0, 7.0 and 8.0 (ui/include/defines.inc.php).
F_INT, F_STR, F_HOST, F_GRAPH = 0, 1, 3, 6
DATA_ITEM_VALUE, DISPLAY_AS_IS, HISTORY_AUTO, AGGREGATE_NONE = 1, 1, 1, 0
GRID_WIDTH = {'6.0': 24, '7.0': 72, '8.0': 72}   # dashboard columns (DASHBOARD_MAX_COLUMNS)
TOP_HOSTS_HEIGHT = 3
GRAPH_HEIGHT = 5
MAX_ROWS = 64

# Report columns, in the order shown: (column name, item key prefix and suffix).
# Keys are net.if.wan.<dir>.<metric>[<port>], as defined in the template.
PERIODS = {
    'weekly': [
        ('Downloaded', 'in.bytes.week'),
        ('Uploaded', 'out.bytes.week'),
        ('Download avg', 'in.avg.week'),
        ('Upload avg', 'out.avg.week'),
        ('Download peak', 'in.peak.week'),
        ('Upload peak', 'out.peak.week'),
        ('Download 95th', 'in.p95.week'),
        ('Upload 95th', 'out.p95.week'),
    ],
    'monthly': [
        ('Downloaded', 'in.bytes.month'),
        ('Uploaded', 'out.bytes.month'),
        ('Download avg', 'in.avg.month'),
        ('Upload avg', 'out.avg.month'),
        ('Download peak', 'in.peak.month'),
        ('Upload peak', 'out.peak.month'),
        ('Download 95th (30 days)', 'in.p95'),
        ('Upload 95th (30 days)', 'out.p95'),
    ],
}
# Utilization and availability columns: (plan direction needed or None, column name, metric).
HEALTH = {
    'weekly': [
        ('DOWN', 'Download peak %', 'in.peak.util.week'),
        ('UP', 'Upload peak %', 'out.peak.util.week'),
        ('DOWN', 'Download 95th %', 'in.p95.util.week'),
        ('UP', 'Upload 95th %', 'out.p95.util.week'),
        ('DOWN', 'Download busy time', 'in.busy.week'),
        ('UP', 'Upload busy time', 'out.busy.week'),
        (None, 'Availability', 'avail.week'),
        (None, 'Downtime', 'downtime.week'),
        (None, 'Outages', 'outages.week'),
    ],
    'monthly': [
        ('DOWN', 'Download peak %', 'in.peak.util.month'),
        ('UP', 'Upload peak %', 'out.peak.util.month'),
        ('DOWN', 'Download 95th % (30 days)', 'in.p95.util.month'),
        ('UP', 'Upload 95th % (30 days)', 'out.p95.util.month'),
        ('DOWN', 'Download busy time (30 days)', 'in.busy.month'),
        ('UP', 'Upload busy time (30 days)', 'out.busy.month'),
        (None, 'Availability (30 days)', 'avail.month'),
        (None, 'Downtime (30 days)', 'downtime.month'),
        (None, 'Outages (30 days)', 'outages.month'),
    ],
}
PEAK_GRAPH_SUFFIX = ': WAN bandwidth (peak)'
KEY_RE = re.compile(r'^net\.if\.wan\.([a-z0-9.]+)\[(.+)\]$')
PLAN_RE = re.compile(r'^\{\$NET\.IF\.WAN\.(DOWN|UP)\.MBPS(?::(.+))?\}$')


class ApiError(Exception):
    pass


class ZabbixApi:
    def __init__(self, url, token, insecure=False, ca_file=None, timeout=30):
        self.header_auth = False   # 7.0 and later take the token as an HTTP Bearer header
        url = url.rstrip('/')
        if not url.endswith('api_jsonrpc.php'):
            url += '/api_jsonrpc.php'
        self.url = url
        self.token = token
        self.timeout = timeout
        if insecure:
            self.ctx = ssl._create_unverified_context()
        else:
            self.ctx = ssl.create_default_context(cafile=ca_file)
        self.n = 0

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
            raise ApiError('%s: cannot reach %s (%s)' % (method, self.url, e.reason))
        except ValueError:
            raise ApiError('%s: the reply was not JSON. Check that --url points at the Zabbix front end.' % method)
        if 'error' in reply:
            err = reply['error']
            raise ApiError('%s: %s %s' % (method, err.get('message', ''), err.get('data', '')))
        return reply['result']


def port_of(key):
    m = KEY_RE.match(key)
    return (m.group(1), m.group(2)) if m else (None, None)


def port_label(item_name, port):
    # Item names read "Interface WAN-ISP1 (Port2): WAN downloaded, previous week".
    head = item_name.split(': WAN ', 1)[0]
    return head[len('Interface '):] if head.startswith('Interface ') else port


# Top hosts column fields as each version's front end saves them for an item-value column
# with no aggregation (6.0: ui/include/classes/widgets/fields/CWidgetFieldColumnsList.php;
# 7.0: same path; 8.0: ui/widgets/tophosts/includes/CWidgetFieldColumnsList.php, which leaves
# out fields that hold their default value).
COLUMN_FIELDS = {
    '6.0': [('timeshift', F_STR, ''), ('aggregate_function', F_INT, AGGREGATE_NONE),
            ('aggregate_interval', F_STR, ''), ('display', F_INT, DISPLAY_AS_IS),
            ('history', F_INT, HISTORY_AUTO), ('base_color', F_STR, ''), ('min', F_STR, ''), ('max', F_STR, '')],
    '7.0': [('aggregate_function', F_INT, AGGREGATE_NONE), ('min', F_STR, ''), ('max', F_STR, ''),
            ('decimal_places', F_INT, 2), ('display', F_INT, DISPLAY_AS_IS), ('history', F_INT, HISTORY_AUTO),
            ('base_color', F_STR, '')],
    '8.0': [],
}


def top_hosts_widget(zver, hostid, port_title, columns, y):
    if zver == '6.0':
        fields = [{'type': F_HOST, 'name': 'hostids', 'value': hostid},
                  {'type': F_INT, 'name': 'column', 'value': 0},
                  {'type': F_INT, 'name': 'count', 'value': 1}]
        fname = lambda i, f: 'columns.%s.%d' % (f, i)
    else:
        fields = [{'type': F_HOST, 'name': 'hostids.0', 'value': hostid},
                  {'type': F_INT, 'name': 'show_lines', 'value': 1}]
        fname = lambda i, f: 'columns.%d.%s' % (i, f)
    for i, (name, item_name) in enumerate(columns):
        col = [('name', F_STR, name), ('data', F_INT, DATA_ITEM_VALUE), ('item', F_STR, item_name)]
        for field, ftype, value in col + COLUMN_FIELDS[zver]:
            fields.append({'type': ftype, 'name': fname(i, field), 'value': value})
    return {'type': 'tophosts', 'name': port_title, 'x': 0, 'y': y, 'width': GRID_WIDTH[zver],
            'height': TOP_HOSTS_HEIGHT, 'view_mode': 0, 'fields': fields}


def graph_widget(zver, graphid, title, y, x, width):
    if zver == '6.0':
        fields = [{'type': F_INT, 'name': 'source_type', 'value': 0},
                  {'type': F_GRAPH, 'name': 'graphid', 'value': graphid}]
    else:
        # Source "Graph" is the default; the time period follows the dashboard (and so the report).
        fields = [{'type': F_GRAPH, 'name': 'graphid.0', 'value': graphid}]
    return {'type': 'graph', 'name': title, 'x': x, 'y': y, 'width': width,
            'height': GRAPH_HEIGHT, 'view_mode': 0, 'fields': fields}


def plan_speeds(api, host, templateid):
    """Returns {(port or None, 'DOWN'|'UP'): Mbps} for plan speed macros set on the host or template."""
    macros = api.call('usermacro.get', {'output': ['macro', 'value'], 'hostids': [host['hostid'], templateid],
                                        'search': {'macro': '{$NET.IF.WAN.'}, 'startSearch': True})
    speeds = {}
    for m in macros:
        mm = PLAN_RE.match(m['macro'])
        if not mm:
            continue
        try:
            mbps = float(m['value'])
        except ValueError:
            continue
        ctx = mm.group(2)
        if ctx is not None and ctx.startswith('"') and ctx.endswith('"'):
            ctx = ctx[1:-1]
        speeds[(ctx, mm.group(1))] = mbps
    return speeds


def plan_set(speeds, port, direction):
    """True if a plan speed above 0 applies to this port and direction (context, regex context or default)."""
    for (ctx, d), mbps in speeds.items():
        if d != direction or ctx is None:
            continue
        if ctx.startswith('regex:'):
            pattern = ctx[6:].strip('"')
            if re.search(pattern, port):
                return mbps > 0
        elif ctx == port:
            return mbps > 0
    return speeds.get((None, direction), 0) > 0


def plan_host(api, zver, host, templateid, periods, wide):
    """Returns {period: (widgets, notes)} for one host."""
    items = api.call('item.get', {
        'output': ['itemid', 'name', 'key_', 'status'],
        'hostids': [host['hostid']],
        'search': {'key_': 'net.if.wan.'},
        'startSearch': True,
        'filter': {'status': 0},
    })
    by_port = {}
    for it in items:
        metric, port = port_of(it['key_'])
        if metric:
            by_port.setdefault(port, {})[metric] = it['name']

    graphs = api.call('graph.get', {
        'output': ['graphid', 'name'],
        'hostids': [host['hostid']],
        'selectItems': ['key_'],
    })
    hourly, peak = {}, {}
    for g in graphs:
        for gi in g.get('items', []):
            metric, port = port_of(gi['key_'])
            if metric in ('in.bytes.hour', 'out.bytes.hour'):
                hourly[port] = g
                break
            m = re.match(r'^net\.if\.(?:in|out)\[(.+)\]$', gi['key_'])
            if m and g['name'].endswith(PEAK_GRAPH_SUFFIX):
                peak[m.group(1)] = g
                break

    speeds = plan_speeds(api, host, templateid)
    out = {}
    for period in periods:
        widgets, notes, y = [], [], 0
        word = 'previous week' if period == 'weekly' else 'previous month'
        for port in sorted(by_port, key=natural_key):
            metrics = by_port[port]
            wanted = PERIODS[period]
            missing = [name for name, m in wanted if m not in metrics]
            if len(missing) == len(wanted):
                continue
            if missing:
                notes.append('%s: no item for %s, column left out' % (port, ', '.join(missing)))
            cols = [(name, metrics[m]) for name, m in wanted if m in metrics]
            label = port_label(cols[0][1], port)

            health = []
            for direction, name, m in HEALTH[period]:
                if m not in metrics:
                    continue
                if direction and not plan_set(speeds, port, direction):
                    continue
                health.append((name, metrics[m]))
            unset = [d.lower() for d in ('DOWN', 'UP') if not plan_set(speeds, port, d)]
            if unset and any(m.endswith('.util') for m in metrics):
                notes.append('%s: plan %s speed not set, utilization columns left out' % (port, ' and '.join(unset)))

            need = TOP_HOSTS_HEIGHT * (2 if health else 1) + GRAPH_HEIGHT
            if y + need > MAX_ROWS:
                notes.append('%s: dashboard is full, port left out' % port)
                continue
            widgets.append(top_hosts_widget(zver, host['hostid'], '%s: usage, %s' % (label, word), cols, y))
            y += TOP_HOSTS_HEIGHT
            if health:
                widgets.append(top_hosts_widget(zver, host['hostid'],
                                                '%s: utilization and availability, %s' % (label, word), health, y))
                y += TOP_HOSTS_HEIGHT
            half = wide // 2
            placed = False
            for x, g, what in ((0, hourly.get(port), 'hourly data'), (half, peak.get(port), 'peak bandwidth')):
                if g:
                    widgets.append(graph_widget(zver, g['graphid'], g['name'], y, x, half))
                    placed = True
                else:
                    notes.append('%s: %s graph not found, graph left out' % (port, what))
            if placed:
                y += GRAPH_HEIGHT
        out[period] = (widgets, notes)
    return out


def natural_key(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r'(\d+)', s)]


def get_token():
    token = os.environ.get('ZABBIX_API_TOKEN', '').strip()
    if token:
        return token
    if not sys.stdin.isatty():
        sys.exit('Set ZABBIX_API_TOKEN, or run from a terminal to be asked for the token.')
    return getpass.getpass('Zabbix API token: ').strip()


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    p.add_argument('--url', required=True, help='Zabbix front-end URL, e.g. https://zabbix.example.lan')
    p.add_argument('--template', default=DEFAULT_TEMPLATE, help='template name (default: %(default)s)')
    p.add_argument('--host', action='append', default=[],
                   help='only this host (host name or visible name); repeat for more')
    p.add_argument('--period', choices=['weekly', 'monthly', 'both'], default='both')
    p.add_argument('--name', default=DEFAULT_NAME,
                   help='dashboard name; {host} and {period} are filled in (default: "%(default)s")')
    p.add_argument('--share-group', action='append', default=[],
                   help='give this Zabbix user group read-only access; repeat for more')
    p.add_argument('--apply', action='store_true', help='create the dashboards (default: dry run)')
    p.add_argument('--replace', action='store_true',
                   help='rebuild dashboards that already exist with the same name (replaces their widgets)')
    p.add_argument('--insecure', action='store_true', help="don't verify the front end's TLS certificate")
    p.add_argument('--ca-file', help='CA bundle for a self-signed front-end certificate')
    p.add_argument('--version', action='version', version='%(prog)s ' + VERSION)
    a = p.parse_args()

    if a.insecure:
        print('WARNING: TLS certificate checks are off; use --ca-file where you can.', file=sys.stderr)
    api = ZabbixApi(a.url, get_token(), insecure=a.insecure, ca_file=a.ca_file)

    try:
        version = api.call('apiinfo.version', {}, auth=False)
        zver = '.'.join(version.split('.')[:2])
        if zver not in COLUMN_FIELDS:
            sys.exit('Zabbix %s found. This script supports 6.0, 7.0 and 8.0; widget formats differ in other '
                     'versions.' % version)
        api.header_auth = zver != '6.0'

        tpl = api.call('template.get', {'output': ['templateid'], 'filter': {'host': [a.template]}})
        if not tpl:
            sys.exit('Template "%s" not found, or this token cannot read it.' % a.template)

        hosts = api.call('host.get', {'output': ['hostid', 'host', 'name'],
                                      'templateids': [tpl[0]['templateid']], 'sortfield': 'name'})
        if a.host:
            want = set(a.host)
            hosts = [h for h in hosts if h['host'] in want or h['name'] in want]
            unknown = want - {h['host'] for h in hosts} - {h['name'] for h in hosts}
            for u in sorted(unknown):
                print('Not found among hosts using the template: %s' % u, file=sys.stderr)
        if not hosts:
            sys.exit('No matching hosts use the template.')

        groups = []
        if a.share_group:
            found = api.call('usergroup.get', {'output': ['usrgrpid', 'name'], 'filter': {'name': a.share_group}})
            missing = set(a.share_group) - {g['name'] for g in found}
            if missing:
                sys.exit('User group not found: %s' % ', '.join(sorted(missing)))
            groups = [{'usrgrpid': g['usrgrpid'], 'permission': 2} for g in found]

        periods = ['weekly', 'monthly'] if a.period == 'both' else [a.period]
        counts = {'create': 0, 'replace': 0, 'skip': 0, 'empty': 0}
        print('%s Zabbix %s, template "%s", %d host(s)%s' % (
            'APPLY:' if a.apply else 'DRY RUN:', version, a.template, len(hosts),
            '' if a.apply else '. Nothing is changed; add --apply to create.'))

        for h in hosts:
            plan = plan_host(api, zver, h, tpl[0]['templateid'], periods, GRID_WIDTH[zver])
            for period in periods:
                widgets, notes = plan[period]
                name = a.name.format(host=h['name'], period=period)
                ports = len({w['name'].split(': usage')[0] for w in widgets if ': usage, ' in w['name']})
                for n in notes:
                    print('    note: %s' % n)
                if not widgets:
                    counts['empty'] += 1
                    print('  - %s: no WAN report items yet (set WAN ports and wait for discovery), skipped' % name)
                    continue
                existing = api.call('dashboard.get', {'output': ['dashboardid'], 'filter': {'name': name}})
                if existing and not a.replace:
                    counts['skip'] += 1
                    print('  = %s: already exists, left as is (use --replace to rebuild)' % name)
                    continue
                action = 'replace' if existing else 'create'
                counts[action] += 1
                print('  %s %s: %d WAN port(s), %d widgets' % (
                    '~' if existing else '+', name, ports, len(widgets)))
                if not a.apply:
                    continue
                pages = [{'widgets': widgets}]
                if existing:
                    params = {'dashboardid': existing[0]['dashboardid'], 'pages': pages}
                    if groups:
                        params['userGroups'] = groups
                    api.call('dashboard.update', params)
                else:
                    params = {'name': name, 'display_period': 30, 'auto_start': 1, 'pages': pages}
                    if groups:
                        params['userGroups'] = groups
                    api.call('dashboard.create', params)

        verbs = ('created', 'replaced') if a.apply else ('to create', 'to replace')
        print('%s: %d %s, %d %s, %d left as is, %d without WAN items' % (
            'Done' if a.apply else 'Dry run', counts['create'], verbs[0], counts['replace'], verbs[1],
            counts['skip'], counts['empty']))
    except ApiError as e:
        sys.exit('Zabbix API error: %s' % e)


if __name__ == '__main__':
    main()
