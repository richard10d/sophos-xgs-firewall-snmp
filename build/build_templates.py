#!/usr/bin/env python3
# Copyright (c) 2026 Richard Roderick (10D Tech)
# SPDX-License-Identifier: MIT
"""Builds the Zabbix 7.0 and 8.0 templates from the Zabbix 6.0 template.

zabbix-6.0/Sophos_XGS_Firewall_SNMP.yaml is the source. Make changes there, then
run this script. For each newer version it:
  1. runs that Zabbix version's own import validation and converters on the 6.0
     file, the same steps Zabbix runs when you import a 6.0 file,
  2. applies the few text differences between versions (see VERSION_TEXT),
  3. writes zabbix-<version>/Sophos_XGS_Firewall_SNMP.yaml,
  4. checks the result with that version's strict import validation, as a
     native file of that version, and checks every version keeps the same UUIDs.

Needs PHP 8 (with bcmath, ctype, json, mbstring and xml), Python 3 with PyYAML,
and git. --fetch downloads the Zabbix front-end source it needs into
build/.zabbix-src (ignored by git).

  python3 build/build_templates.py --fetch
  python3 build/build_templates.py
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FILE = 'Sophos_XGS_Firewall_SNMP.yaml'
SOURCE = '6.0'
TARGETS = ['7.0', '8.0']
SRC_DIR = os.path.join(HERE, '.zabbix-src')
NOTICE = '# Copyright (c) 2026 Richard Roderick (10D Tech)\n# SPDX-License-Identifier: MIT\n'

# Text that differs between versions: (old text in the 6.0 file, new text per version).
API_KEY_60 = ('SFOS v23 REST API key (read-only admin). Set on each host as Secret text, except on Zabbix 6.0 '
              'with {$SFOS.API.URL} set: there it must be Text, because 6.0 masks Secret text in discovery '
              'scripts. Empty = REST API features off.')
API_KEY_NEW = 'SFOS v23 REST API key (read-only admin). Set on each host as Secret text. Empty = REST API features off.'
VERSION_TEXT = {
    '7.0': [('Format: Zabbix 6.0.', 'Format: Zabbix 7.0.'), (API_KEY_60, API_KEY_NEW)],
    '8.0': [('Format: Zabbix 6.0.', 'Format: Zabbix 8.0.'), (API_KEY_60, API_KEY_NEW)],
}


class Dumper(yaml.SafeDumper):
    def ignore_aliases(self, data):
        return True


def _str(dumper, data):
    return dumper.represent_scalar('tag:yaml.org,2002:str', data, style='|' if '\n' in data else None)


Dumper.add_representer(str, _str)


def ui_dir(version):
    return os.path.join(SRC_DIR, version, 'ui')


def fetch():
    os.makedirs(SRC_DIR, exist_ok=True)
    for v in [SOURCE] + TARGETS:
        dest = os.path.join(SRC_DIR, v)
        if os.path.isdir(os.path.join(dest, '.git')):
            subprocess.run(['git', '-C', dest, 'pull', '-q', '--depth', '1'], check=True)
        else:
            subprocess.run(['git', 'clone', '-q', '--depth', '1', '--filter=blob:none', '--sparse',
                            '-b', 'release/' + v, 'https://github.com/zabbix/zabbix', dest], check=True)
            subprocess.run(['git', '-C', dest, 'sparse-checkout', 'set', 'ui/include'], check=True)
        rev = subprocess.run(['git', '-C', dest, 'log', '-1', '--format=%h %cs'], capture_output=True,
                             text=True).stdout.strip()
        print('Zabbix %s source: %s' % (v, rev))


def php(version, *args):
    r = subprocess.run(['php', os.path.join(HERE, 'zbx_convert.php'), ui_dir(version)] + list(args),
                       capture_output=True, text=True)
    out = (r.stdout + r.stderr).strip()
    if r.returncode:
        sys.exit('Zabbix %s: %s' % (version, out))
    return out


def uuids(o, acc):
    if isinstance(o, dict):
        if 'uuid' in o:
            acc.add(o['uuid'])
        for v in o.values():
            uuids(v, acc)
    elif isinstance(o, list):
        for v in o:
            uuids(v, acc)
    return acc


def replace_text(o, old, new, hits):
    if isinstance(o, dict):
        return {k: replace_text(v, old, new, hits) for k, v in o.items()}
    if isinstance(o, list):
        return [replace_text(v, old, new, hits) for v in o]
    if isinstance(o, str) and old in o:
        hits.append(1)
        return o.replace(old, new)
    return o


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    p.add_argument('--fetch', action='store_true', help='download or update the Zabbix source, then build')
    a = p.parse_args()
    if a.fetch:
        fetch()
    for v in [SOURCE] + TARGETS:
        if not os.path.isdir(ui_dir(v)):
            sys.exit('Zabbix %s source not found in %s. Run with --fetch.' % (v, SRC_DIR))

    src_path = os.path.join(ROOT, 'zabbix-' + SOURCE, FILE)
    source = yaml.safe_load(open(src_path, encoding='utf-8'))
    src_uuids = uuids(source, set())
    tmp = tempfile.mkdtemp(prefix='sfos-build-')
    src_json = os.path.join(tmp, 'source.json')
    json.dump(source, open(src_json, 'w', encoding='utf-8'), ensure_ascii=False)
    print('%s: %s' % (SOURCE, php(SOURCE, 'check', src_json)))

    for v in TARGETS:
        out_json = os.path.join(tmp, v + '.json')
        php(v, 'convert', src_json, out_json)
        data = json.load(open(out_json, encoding='utf-8'))
        for old, new in VERSION_TEXT[v]:
            hits = []
            data = replace_text(data, old, new, hits)
            if not hits:
                sys.exit('%s: text to change not found in the source: %r' % (v, old[:60]))
        if uuids(data, set()) != src_uuids:
            sys.exit('%s: UUIDs differ from the 6.0 source; upgrades would lose history.' % v)

        dest_dir = os.path.join(ROOT, 'zabbix-' + v)
        os.makedirs(dest_dir, exist_ok=True)
        dest = os.path.join(dest_dir, FILE)
        with open(dest, 'w', encoding='utf-8') as f:
            f.write(NOTICE + '# Zabbix %s template: Sophos XGS Firewall SNMP. Built from zabbix-%s/%s by '
                    'build/build_templates.py; edit the %s file, not this one.\n' % (v, SOURCE, FILE, SOURCE))
            yaml.dump(data, f, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=10000,
                      default_flow_style=False)

        check_json = os.path.join(tmp, v + '-check.json')
        json.dump(yaml.safe_load(open(dest, encoding='utf-8')), open(check_json, 'w', encoding='utf-8'),
                  ensure_ascii=False)
        print('%s: %s -> %s' % (v, php(v, 'check', check_json), os.path.relpath(dest, ROOT)))
    print('All versions keep the same %d UUIDs.' % len(src_uuids))


if __name__ == '__main__':
    main()
