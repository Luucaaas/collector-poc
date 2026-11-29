"""Summary of the ZAP reports of a zap-compose.sh run, and the `fail_on` decision.

Usage: python3 -I zap_report.py <results folder> [--fail-on none|low|medium|high]
Writes a Markdown summary (alerts per level for each pass, then the alert list) on standard
output, meant for $GITHUB_STEP_SUMMARY. Exit code 1 if an alert of the requested level or above
exists (default `none`: never). Standard library only.
"""

import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

# ZAP riskcode -> label; threshold of --fail-on -> minimum riskcode.
RISKS = {3: "High", 2: "Medium", 1: "Low", 0: "Informational"}
THRESHOLDS = {"none": 4, "low": 1, "medium": 2, "high": 3}
# Scope proof: every site ZAP reports must be an origin of the runner's stack (the same list as
# the exclusion regex of zap-compose.sh). Anything else fails the job whatever fail_on says.
# https:// too: rule 10106 (HTTP Only Site) probes the same localhost port over TLS (still the runner).
ALLOWED_SITE = re.compile(r"^https?://localhost:(8001|8002|8080|5173)$")


def load_sites(path: Path) -> list[str]:
    """Names (origins) of the sites listed in a ZAP JSON report."""
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return []
    return [str(site.get("@name", "")) for site in data.get("site", [])]


def load_alerts(path: Path) -> list[dict[str, Any]] | None:
    """Alerts of a ZAP JSON report, or None if the file is unreadable."""
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    return [alert for site in data.get("site", []) for alert in site.get("alerts", [])]


def parse_args(argv: list[str]) -> tuple[Path, str] | None:
    """Returns (results folder, fail_on), or None if the arguments are invalid."""
    fail_on = "none"
    rest = list(argv)
    if "--fail-on" in rest:
        index = rest.index("--fail-on")
        if index + 1 >= len(rest):
            return None
        fail_on = rest[index + 1]
        del rest[index : index + 2]
    if len(rest) != 1 or fail_on not in THRESHOLDS:
        return None
    return Path(rest[0]), fail_on


def main(argv: list[str]) -> int:
    parsed = parse_args(argv)
    if parsed is None:
        print(
            "Usage: zap_report.py <results folder> [--fail-on none|low|medium|high]",
            file=sys.stderr,
        )
        return 2
    results, fail_on = parsed
    threshold = THRESHOLDS[fail_on]
    files = sorted(results.glob("zap-*.json"))
    print("## OWASP ZAP (docker compose stack of the runner)\n")
    if not files:
        print("No ZAP report found.")
        return 1
    print("| Pass | High | Medium | Low | Informational | Total |")
    print("| --- | --- | --- | --- | --- | --- |")
    details: list[str] = []
    blocking = 0
    sites: set[str] = set()
    for file in files:
        name = file.stem.removeprefix("zap-")
        sites.update(load_sites(file))
        alerts = load_alerts(file)
        if alerts is None:
            print(f"| {name} | unreadable report | | | | |")
            blocking += 1
            continue
        by = Counter(int(a.get("riskcode", 0)) for a in alerts)
        blocking += sum(n for risk, n in by.items() if risk >= threshold)
        print(f"| {name} | {by[3]} | {by[2]} | {by[1]} | {by[0]} | {len(alerts)} |")
        for alert in sorted(alerts, key=lambda a: (-int(a.get("riskcode", 0)), str(a.get("name")))):
            risk = RISKS.get(int(alert.get("riskcode", 0)), "?")
            count = alert.get("count", len(alert.get("instances", [])))
            details.append(
                f"| {name} | {risk} | {alert.get('pluginid')} | {alert.get('name')} | {count} |"
            )
    print()
    if details:
        print("<details><summary>Alert list</summary>\n")
        print("| Pass | Level | Rule | Alert | Instances |")
        print("| --- | --- | --- | --- | --- |")
        print("\n".join(details))
        print("\n</details>\n")
    outside = sorted(site for site in sites if not ALLOWED_SITE.match(site))
    print("Sites seen by ZAP: " + (", ".join(f"`{site}`" for site in sorted(sites)) or "none"))
    print()
    if outside:
        print("**Scope violation: " + ", ".join(f"`{site}`" for site in outside) + ".**")
        return 1
    if fail_on == "none":
        print("`fail_on` = none: the alerts do not fail the job.")
        return 0
    if blocking:
        print(f"**`fail_on` = {fail_on}: {blocking} alert(s) at this level or above: job failed.**")
        return 1
    print(f"`fail_on` = {fail_on}: no alert at this level or above.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
