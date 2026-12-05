#!/usr/bin/env bash
# Copyright (c) 2026 Richard Roderick (10D Tech)
# SPDX-License-Identifier: MIT
#
# snmpv3_test.sh - test SNMPv3 to a Sophos firewall the way the Zabbix template polls it.
#
# Prompts for the firewall address, security name and both passphrases (passphrases are
# hidden and never written to disk or shell history), then:
#   1. reads the system name (proves authentication and encryption work),
#   2. reads the Sophos device name, model and firmware,
#   3. bulk-walks the Sophos branch with 50 rows per request, as Zabbix 7.0+ walk[] does,
#      and reports how long it took.
# Run it from the Zabbix proxy or server that polls the firewall; the firewall only
# answers SNMP from that address.
#
#   bash snmpv3_test.sh                 # asks for everything
#   bash snmpv3_test.sh 172.16.1.4      # firewall address given, asks for the rest
#
# Matches the template's settings: authPriv, SHA-256 and AES (AES128). Needs net-snmp 5.8 or
# later (snmpget, snmpbulkwalk) for SHA-256.
set -u

VERSION=1.0.0
OIDS_DEVICE=(1.3.6.1.4.1.2604.5.1.1.1.0 1.3.6.1.4.1.2604.5.1.1.2.0 1.3.6.1.4.1.2604.5.1.1.3.0)
SOPHOS_BRANCH=1.3.6.1.4.1.2604.5.1
REPETITIONS=50

for tool in snmpget snmpbulkwalk; do
    command -v "$tool" >/dev/null 2>&1 || {
        echo "$tool not found. Install net-snmp-utils (Rocky/RHEL) or snmp (Debian/Ubuntu)." >&2
        exit 1
    }
done

cleanup() { unset SNMP_NAME SNMP_AUTH SNMP_PRIV ARGS; }
trap cleanup EXIT

echo "SNMPv3 test for a Sophos firewall (snmpv3_test.sh $VERSION, $(snmpget -V 2>&1 | head -1))"
FW=${1:-}
while [ -z "$FW" ]; do read -rp 'Firewall IP or DNS name: ' FW; done
SNMP_NAME=''
while [ -z "$SNMP_NAME" ]; do read -rp 'Security name: ' SNMP_NAME; done
SNMP_AUTH=''
while [ -z "$SNMP_AUTH" ]; do read -rsp 'Authentication passphrase: ' SNMP_AUTH; echo; done
SNMP_PRIV=''
while [ -z "$SNMP_PRIV" ]; do read -rsp 'Privacy passphrase: ' SNMP_PRIV; echo; done
if [ ${#SNMP_AUTH} -lt 8 ] || [ ${#SNMP_PRIV} -lt 8 ]; then
    echo 'Note: SNMPv3 passphrases must be at least 8 characters; a shorter one will fail.' >&2
fi

ARGS=(-v3 -l authPriv -u "$SNMP_NAME" -a SHA-256 -A "$SNMP_AUTH" -x AES -X "$SNMP_PRIV" -On -t 5 -r 1)

explain() {
    case "$1" in
        *Timeout*)            echo '  -> No answer. Check the ACL exception rule for this host, that the SNMP agent is on, the address, and any firewall in between.' ;;
        *uthentication*)      echo '  -> Wrong security name or authentication passphrase, or the firewall is not set to SHA256.' ;;
        *ecrypt*)             echo '  -> Wrong privacy passphrase, or the firewall is not set to AES.' ;;
        *nknown\ user*)       echo '  -> The security name does not match the SNMPv3 user on the firewall.' ;;
        *nknown\ host*)       echo '  -> The firewall name does not resolve from this machine.' ;;
        *SHA-256*|*Invalid\ authentication\ protocol*)
                              echo '  -> This net-snmp is too old for SHA-256; it needs 5.8 or later.' ;;
        *)                    echo '  -> See the message above.' ;;
    esac
}

step() {   # step <title> <command...>
    local title=$1; shift
    echo; echo "== $title"
    local out rc
    out=$("$@" 2>&1); rc=$?
    if [ $rc -ne 0 ] || [ -z "$out" ] || grep -qiE 'timeout|failure|error|unknown' <<<"$out"; then
        echo "$out"; echo 'FAILED'; explain "$out"
        return 1
    fi
    echo "$out"
    return 0
}

step 'System name (authentication and encryption)' snmpget "${ARGS[@]}" "$FW" 1.3.6.1.2.1.1.5.0 || exit 2
step 'Sophos device name, model, firmware' snmpget "${ARGS[@]}" "$FW" "${OIDS_DEVICE[@]}" ||
    echo '  (Older SFOS or a non-Sophos device may not have these.)'

echo; echo "== Bulk walk of the Sophos branch ($SOPHOS_BRANCH), $REPETITIONS rows per request"
start=$(date +%s%N)
out=$(snmpbulkwalk "${ARGS[@]}" -Cr$REPETITIONS "$FW" "$SOPHOS_BRANCH" 2>&1); rc=$?
end=$(date +%s%N)
if [ $rc -ne 0 ] || grep -qiE 'timeout|failure|error' <<<"$out"; then
    echo "$out" | tail -5; echo 'FAILED'; explain "$out"; exit 3
fi
rows=$(grep -c ' = ' <<<"$out")
echo "$out" | head -20
[ "$rows" -gt 20 ] && echo "  ... $((rows - 20)) more rows"
awk -v r="$rows" -v ns="$((end - start))" 'BEGIN { printf "OK: %d values in %.2f s\n", r, ns / 1e9 }'
echo
echo 'SNMPv3 works with these settings. If Zabbix still fails with them, check the host interface and'
echo 'macros, then reload the SNMP cache: zabbix_proxy -R snmp_cache_reload (or zabbix_server).'
