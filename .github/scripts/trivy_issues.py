#!/usr/bin/env python3
"""Open one GitHub issue per (image, vulnerability) found by the nightly Trivy gate scan.

Input: a directory of Trivy JSON reports named ``gate-<image>-<arch>.json`` (scan with the CI
blocking options: CRITICAL and HIGH with a fix available). With ``--expected-images``, a missing
report is reported as a Trivy failure (not as "no vulnerability").

Deduplication rule: the issue title is ``Trivy: <image> <vulnerability id>`` (the same
vulnerability on both architectures or in several packages gives one issue). Issues are looked
up among all issues labelled ``sécurité``, open or closed:
- an open issue with this title: nothing is done;
- only closed issues: a closed issue is a decision (fix done or risk accepted), so no new issue;
  if the vulnerability is still there, a comment is added on the most recent closed issue, at
  most once per day (UTC);
- no issue: one is created.

``--dry-run`` calls no ``gh`` command that writes: it prints what would be done.
``--existing-issues FILE`` (JSON list of {number, title, state, closedAt, comments}) replaces the
``gh issue list`` call, for offline tests.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

LABEL = "sécurité"
LABEL_DESCRIPTION = "Security finding (vulnerability, scan, remediation)"
LABEL_COLOR = "b60205"
NAME_RE = re.compile(r"^gate-(?P<image>.+)-(?P<arch>amd64|arm64)\.json$")
ARCHS = ("amd64", "arm64")
COMMENT_MARKER = "Trivy nightly: still present on"


def defang(text: str) -> str:
    """Neutralise @mentions in text copied from Trivy (narrow no-break space after the @)."""
    return text.replace("@", "@ ")


def collect(results_dir: Path, expected_images: list[str]) -> dict[tuple[str, str], dict[str, Any]]:
    """Group the findings by (image, vulnerability id)."""
    missing = [
        f"gate-{image}-{arch}.json"
        for image in expected_images
        for arch in ARCHS
        if not (results_dir / f"gate-{image}-{arch}.json").exists()
    ]
    if missing:
        print(f"::error::Trivy failed: no gate report for {', '.join(missing)}")
    found: dict[tuple[str, str], dict[str, Any]] = {}
    files = sorted(results_dir.glob("gate-*.json"))
    if not files:
        raise SystemExit(f"Trivy failed: no gate-*.json report in {results_dir}")
    for path in files:
        match = NAME_RE.match(path.name)
        if not match:
            raise SystemExit(f"unexpected report name: {path.name}")
        image, arch = match["image"], match["arch"]
        report = json.loads(path.read_text(encoding="utf-8"))
        for result in report.get("Results") or []:
            for vuln in result.get("Vulnerabilities") or []:
                entry = found.setdefault(
                    (image, vuln["VulnerabilityID"]),
                    {
                        "severity": vuln["Severity"],
                        "url": vuln.get("PrimaryURL", ""),
                        "title": vuln.get("Title", ""),
                        "packages": set(),
                        "archs": set(),
                    },
                )
                entry["archs"].add(arch)
                entry["packages"].add(
                    (vuln["PkgName"], vuln["InstalledVersion"], vuln.get("FixedVersion", "?"))
                )
                if vuln["Severity"] == "CRITICAL":
                    entry["severity"] = "CRITICAL"
    return found


def issue_title(image: str, vuln_id: str) -> str:
    return defang(f"Trivy: {image} {vuln_id}")


def issue_body(image: str, vuln_id: str, entry: dict[str, Any], tag: str, run_url: str) -> str:
    lines = [
        f"Nightly Trivy scan: **{entry['severity']}** vulnerability with a fix available "
        f"in `ghcr.io/luucaaas/{image}:{tag}`.",
        "",
        f"- Vulnerability: {defang(vuln_id)}" + (f" ({entry['url']})" if entry["url"] else ""),
        f"- Architectures: {', '.join(sorted(entry['archs']))}",
        "- Packages (installed version, fixed version):",
    ]
    lines += [f"  - `{n}` {i} -> {f}" for n, i, f in sorted(entry["packages"])]
    if entry["title"]:
        lines += ["", f"Description: {defang(entry['title'])}"]
    lines += [
        "",
        f"Workflow run: {run_url or '(not provided)'}",
        "",
        "Remediation: rebuild the image (push to `main`) so that the base image and the "
        "packages are updated, then check the next nightly scan. Plan: PA-21 of "
        "`docs/06-securite/plan-remediation.md`.",
    ]
    return "\n".join(lines)


def gh(*args: str, stdin: str | None = None) -> str:
    done = subprocess.run(["gh", *args], input=stdin, text=True, capture_output=True, check=False)
    if done.returncode != 0:
        print(f"::error::gh {' '.join(args[:2])} failed (code {done.returncode}): {done.stderr}")
        raise SystemExit(done.returncode)
    return done.stdout


def list_issues() -> list[dict[str, Any]]:
    out = gh(
        "issue", "list", "--label", LABEL, "--state", "all", "--limit", "1000",
        "--json", "number,title,state,closedAt,comments",
    )  # fmt: skip
    issues: list[dict[str, Any]] = json.loads(out)
    return issues


def ensure_label() -> None:
    """Create the label only if it is missing: an existing label is left untouched."""
    labels = json.loads(gh("label", "list", "--limit", "500", "--json", "name"))
    names = {item["name"] for item in labels}
    if LABEL not in names:
        gh(
            "label", "create", LABEL, "--description", LABEL_DESCRIPTION,
            "--color", LABEL_COLOR,
        )  # fmt: skip


def decide(title: str, issues: list[dict[str, Any]], today: str) -> tuple[str, int | None]:
    """Return ("skip" | "comment" | "create", issue number) for one finding."""
    same = [i for i in issues if i["title"] == title]
    if not same:
        return "create", None
    if any(i["state"].upper() == "OPEN" for i in same):
        return "skip", None
    latest = max(same, key=lambda i: i.get("closedAt") or "")
    marker = f"{COMMENT_MARKER} {today}"
    if any(marker in (c.get("body") or "") for c in latest.get("comments") or []):
        return "skip", None
    return "comment", int(latest["number"])


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("results_dir", type=Path)
    parser.add_argument("--tag", default="main")
    parser.add_argument("--run-url", default="")
    parser.add_argument("--expected-images", default="", help="comma-separated image names")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--existing-issues", type=Path)
    args = parser.parse_args()

    expected = [name for name in args.expected_images.split(",") if name]
    found = collect(args.results_dir, expected)
    if not found:
        print("No fixable CRITICAL or HIGH vulnerability: no issue to open.")
        return 0

    if args.existing_issues:
        issues: list[dict[str, Any]] = json.loads(args.existing_issues.read_text(encoding="utf-8"))
    elif args.dry_run:
        issues = []
        print("(dry run without --existing-issues: no existing issue is assumed)")
    else:
        issues = list_issues()

    today = datetime.datetime.now(datetime.UTC).date().isoformat()
    counts = {"create": 0, "comment": 0, "skip": 0}
    label_ready = False
    for (image, vuln_id), entry in sorted(found.items()):
        title = issue_title(image, vuln_id)
        action, number = decide(title, issues, today)
        counts[action] += 1
        if action == "skip":
            print(f"SKIP    (issue already open, or already commented today) {title}")
            continue
        run = args.run_url or "(not provided)"
        if action == "comment":
            text = f"{COMMENT_MARKER} {today} (run: {run}). The issue stays closed: reopen it if needed."  # noqa: E501
            if args.dry_run:
                print(f"COMMENT (dry run) on closed issue #{number}: {title}\n  {text}")
            else:
                gh("issue", "comment", str(number), "--body-file", "-", stdin=text)
                print(f"COMMENTED #{number} {title}")
            # Remember it for the rest of this run.
            for i in issues:
                if i["number"] == number:
                    i.setdefault("comments", []).append({"body": text})
            continue
        body = issue_body(image, vuln_id, entry, args.tag, args.run_url)
        if args.dry_run:
            print(f"CREATE  (dry run, label {LABEL}) {title}\n---\n{body}\n---")
        else:
            if not label_ready:
                ensure_label()
                label_ready = True
            gh(
                "issue",
                "create",
                "--title",
                title,
                "--label",
                LABEL,
                "--body-file",
                "-",
                stdin=body,
            )
            print(f"CREATED {title}")
        issues.append({"number": -1, "title": title, "state": "OPEN", "comments": []})
    print(
        f"{counts['create']} to create, {counts['comment']} to comment, {counts['skip']} skipped."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
