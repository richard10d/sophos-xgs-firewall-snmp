# WAN usage reporting

[← Back to the README](../README.md)


Sophos does not send GUI interface names over SNMP. There are two ways to mark WAN ports:

- **By zone (SFOS v23+):** with the REST API set up (see [Interface names and zones](features.md#interface-names-and-zones-from-the-sophos-rest-api-sfos-v23)), interfaces in the WAN zone are picked up automatically.
- **By name:** list the WAN ports per host in `{$NET.IF.WAN.MATCHES}`. This works on any firmware and adds to zone detection.

WAN ports then get a weekly and a monthly set of usage items:

| Item (per WAN port) | Weekly (tag `report: weekly`) | Monthly (tag `report: monthly`) | Unit |
|---|---|---|---|
| WAN downloaded / uploaded | Previous week | Previous calendar month | Bytes |
| WAN download / upload average | Previous week | Previous calendar month | bps |
| WAN download / upload peak | Previous week | Previous calendar month | bps (highest 3-minute average) |
| WAN download / upload 95th percentile | Previous week | Last 30 days, ending at midnight | bps |
| WAN download / upload peak utilization | Previous week | Previous calendar month | % of plan speed |
| WAN download / upload 95th percentile utilization | Previous week | Last 30 days | % of plan speed |
| WAN download / upload time above busy threshold | Previous week | Last 30 days | Time above `{$NET.IF.WAN.BUSY.PCT}` (80%) of plan speed |
| WAN availability | Previous week | Last 30 days | % of link checks that found the link up |
| WAN downtime | Previous week | Last 30 days | Time the link was not up |
| WAN outages | Previous week | Last 30 days | Times the link left the up state |

Each WAN port also gets two graphs: *WAN data per hour* (volume) and *WAN bandwidth (peak)*, which draws download and upload speed with the maximum kept at every point, so short bursts stay visible on a week-long graph.

**Utilization needs the plan speed.** Set the circuit's purchased speeds in Mbps on the firewall's host, per WAN port, with context: `{$NET.IF.WAN.DOWN.MBPS:"Port2"}` = `500` and `{$NET.IF.WAN.UP.MBPS:"Port2"}` = `50`. Use plain numbers in Mbps, not suffixes such as `500M`. Until a port's speeds are set, its utilization items read 0 and the dashboard script leaves those columns out. A *WAN download / upload utilization* item per port tracks the current rate as a percentage of the plan every 3 minutes; the busy-time figures count its samples.

**Availability** comes from the 1-minute link status checks, which WAN ports keep for 35 days. A period when the firewall didn't answer SNMP isn't counted as up or down; the ICMP and *No SNMP data* alerts cover that.

A week runs Monday 00:00 to Monday 00:00 in the Zabbix server's time zone. A *WAN downloaded / uploaded, previous hour* item per direction feeds both byte totals. WAN ports also keep 35 days of traffic history, which the percentiles need. Their link-down alerts are raised to **High** and tagged `role: wan`.

Why the monthly 95th percentile is a rolling 30 days: percentiles come from history, which can align to days and weeks but not to calendar months. A monthly report sent on the 1st therefore covers the 30 days ending at month end. The weekly percentile covers exactly the previous week.

### Steps

1. **Mark the WAN ports.** Use the REST API (WAN zone) or, on each firewall host, set `{$NET.IF.WAN.MATCHES}`, for example `^Port2$` or `^(Port2|Port3)$`. Use the names exactly as shown in Latest data.
2. **Rediscover.** Run **Execute now** on the host's *Network interfaces discovery* rule. Then filter Latest data by tag `role: wan` and confirm the WAN items appeared.
3. **Set the plan speeds** (optional, for utilization): `{$NET.IF.WAN.DOWN.MBPS:"<port>"}` and `{$NET.IF.WAN.UP.MBPS:"<port>"}` on each firewall host, in Mbps.
4. **Size the value cache.** ⚠️ The 30-day figures read up to 30 days of history through the server's value cache: about 14,400 traffic samples and 43,200 link status checks per WAN port, roughly 2 MB per port against an 8 MB default. The weekly figures read the same data, so they add little.
    - Set `ValueCacheSize=256M` in `zabbix_server.conf`.
    - Restart `zabbix-server` in a quiet window; monitoring pauses during the restart.
    - Afterwards, watch "Value cache, % used" in the Zabbix server health template.
5. **Expect a run-in period.** Hourly totals start at the next hour. The first complete weekly figures appear on the Monday after a full Monday-to-Sunday week of data, and the first monthly figures on the 1st after a full month.

### Dashboard per site

Make one dashboard per site for each report you send; the steps are the same for weekly and monthly.

1. Monitoring > Dashboard > **Create dashboard**, named for example "Site A – Internet usage, weekly".
2. Add a **Top hosts** widget, which Zabbix recommends in place of the deprecated Data overview widget:
    - **Hosts:** that site's firewall. **Host count** (called **Host limit** in 7.0 and 8.0): 1.
    - **Columns:** one per figure. For each, set Data to **Item value**, pick the item (for example "Interface WAN (Port2): WAN downloaded, previous week"), set Aggregation function to **none**, and give it a short Name such as "Downloaded".
    - Each WAN port has eight weekly items, all ending in ", previous week". The monthly items end in ", previous month", except the 95th percentiles, which end in ", last 30 days".
    - With two WAN ports, add one Top hosts widget per port so the row stays readable.
    - On Zabbix 7.2 or later, use the **Top items** widget instead. It selects items by pattern, such as `*previous week*`, so you don't need a column per figure.
3. Add a **Graph prototype** widget using "Interface {#IFLABEL}: WAN data per hour" from that firewall. The report's period sets the graph's time range.
4. Save.

### Build the dashboards automatically

`tools/wan_report_dashboards.py` builds the dashboards above through the Zabbix API: a weekly and a monthly dashboard for every firewall that uses this template. Each WAN port gets a usage table, a utilization and availability table, and the hourly data and peak bandwidth graphs side by side. Utilization columns appear only for ports whose plan speeds are set. It needs Python 3 and nothing else.

1. **Create an API token.** In Zabbix, go to **User settings > API tokens** and create one. Its user needs read access to the firewall hosts and a user role that allows API access and creating dashboards.
2. **Dry run.** On any machine that reaches the Zabbix front end, enter the token at a hidden prompt, then preview the changes:
    ```
    read -rsp 'Zabbix API token: ' ZABBIX_API_TOKEN; echo; export ZABBIX_API_TOKEN
    python3 tools/wan_report_dashboards.py --url https://zabbix.example.lan
    ```
    It lists each dashboard it would create, and changes nothing.
3. **Try one firewall.** Add `--host "<host name>" --apply`, then open the new dashboard and check the figures and the graph.
4. **Build the rest.** Run again with `--apply`. Add `--share-group "<user group>"` to give a group read-only access. Then run `unset ZABBIX_API_TOKEN`.

Things to know:

- Dashboards are named "<host> - Internet usage, weekly" or "monthly"; change this with `--name`. Hosts with no WAN report items yet are skipped.
- A dashboard that already exists with that name is left alone. ⚠️ `--replace` rebuilds it and discards any changes you made to it by hand.
- Run it again after adding firewalls or WAN ports; it creates only what's missing. After setting plan speeds, or upgrading from template 1.6 or earlier, rebuild with `--replace` to add the new tables and graph.
- New dashboards belong to the token's user and are private. The owner of a scheduled report must be able to open its dashboard, so share it with `--share-group` or use the same user.
- Use `--ca-file` if the front end has a self-signed certificate. `--insecure` turns certificate checks off.
- It works with Zabbix 6.0, 7.0 and 8.0 and writes each version's widget format. It stops on other versions (6.2, 6.4, 7.2, 7.4), because their widget formats differ.

### Scheduled PDF

Scheduled reports need the Zabbix web service and Google Chrome installed, plus `WebServiceURL` and `StartReportWriters` set in `zabbix_server.conf`. The Frontend URL must also be set under Administration > General > Other. Confirm the details against the Zabbix 6.0 "Setting up scheduled reports" page before installing.

1. Reports > Scheduled reports > **Create report**:

    | Setting | Weekly | Monthly |
    | --- | --- | --- |
    | Dashboard | The site's weekly dashboard | The site's monthly dashboard |
    | Period | Previous week | Previous month |
    | Cycle | Weekly, Monday | Monthly |
    | Start time | 06:00 | 06:00 |

2. Recipients must be Zabbix users with email media. Send to an internal group first and review before reports go out to anyone else. If you later send them directly, create a recipient-only Zabbix user per recipient with email media and no frontend access.
3. Use **Test** to send one immediately and check the PDF.

If you only want one report, skip the other's dashboard and schedule; its items cost nothing at the firewall.

### Accuracy notes

- Zabbix shows bytes with 1024-based prefixes, so "GB" figures read about 7% lower than an ISP's decimal GB.
- An hour that passes while the Zabbix server is down is not backfilled, so the totals undercount by that hour.
- The last hour of each week or month is counted in the next one, because each hourly total is stored just after its hour ends. The error is at most 1 hour in 168 for a week, or about 730 for a month.
- Don't use Execute now on the hourly items; a second run in the same hour can double-count it.

---

[← Back to the README](../README.md) · Copyright (c) 2026 Richard Roderick (10D Tech). Released under the MIT License.
