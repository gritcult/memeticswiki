"""Free stale task claims: the lease rule in docs/RESULTS.md.

Runs daily in GitHub Actions (.github/workflows/leases.yml). A claim is an open issue
labelled "claim". Its lease is 3 days for writing, expanding, fact-checking and
reviewing, and 14 days for research, experiments, replications and methods. Any
comment, edit or open pull request that names the issue (#123) renews it. When a
lease runs out the bot comments, labels the issue "lapsed" and closes it.

    GITHUB_TOKEN=... GITHUB_REPOSITORY=owner/repo python3 tools/leases.py [--dry-run]
"""
import datetime
import json
import os
import re
import sys
import urllib.request

API = "https://api.github.com"
SHORT = ("write a wanted page", "expand a short article", "fact-check an article", "review a pull request")
SHORT_DAYS, LONG_DAYS = 3, 14


def call(method, path, token, body=None):
    req = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body is not None else None)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "memeticswiki-leases")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b"null")


def pages(path, token):
    out, page = [], 1
    while True:
        sep = "&" if "?" in path else "?"
        batch = call("GET", f"{path}{sep}per_page=100&page={page}", token)
        out += batch
        if len(batch) < 100:
            return out
        page += 1


def lease_days(body):
    m = re.search(r"### Task\s+(.+)", body or "")
    task = (m.group(1).strip().lower() if m else "")
    return SHORT_DAYS if task in SHORT else LONG_DAYS


def linked_open_prs(repo, number, token):
    """Open pull requests that link the issue from GitHub's side (the sidebar, or a mention GitHub tracked)."""
    found = []
    for ev in pages(f"/repos/{repo}/issues/{number}/timeline", token):
        src = (ev.get("source") or {}).get("issue") or {}
        if ev.get("event") == "cross-referenced" and src.get("pull_request") and src.get("state") == "open":
            found.append(src["number"])
    return found


def main():
    dry = "--dry-run" in sys.argv
    token = os.environ.get("GITHUB_TOKEN")
    repo = os.environ.get("GITHUB_REPOSITORY", "gritcult/memeticswiki")
    now = datetime.datetime.now(datetime.timezone.utc)
    claims = [i for i in pages(f"/repos/{repo}/issues?state=open&labels=claim", token) if "pull_request" not in i]
    prs = pages(f"/repos/{repo}/pulls?state=open", token)
    named = {}
    for pr in prs:
        text = (pr.get("body") or "") + " " + (pr.get("title") or "")
        refs = re.findall(r"#(\d+)\b", text) + re.findall(rf"github\.com/{re.escape(repo)}/issues/(\d+)\b", text)
        for n in refs:
            named.setdefault(int(n), []).append(pr["number"])
    for i in claims:
        days = lease_days(i.get("body"))
        last = datetime.datetime.fromisoformat(i["updated_at"].replace("Z", "+00:00"))
        idle = (now - last).total_seconds() / 86400
        if i["number"] in named:
            print(f"#{i['number']}: renewed by pull request {named[i['number']]}")
            continue
        if idle <= days:
            print(f"#{i['number']}: {idle:.1f} of {days} days used")
            continue
        linked = linked_open_prs(repo, i["number"], token)
        if linked:
            print(f"#{i['number']}: renewed by linked pull request {linked}")
            continue
        print(f"#{i['number']}: lease of {days} days ran out ({idle:.1f} days idle)" + (" [dry run]" if dry else ""))
        if dry or not token:
            continue
        call("POST", f"/repos/{repo}/issues/{i['number']}/comments", token,
             {"body": f"This claim's lease of {days} days ran out with no comment, edit or linked pull request, "
                      "so the task is free again and anyone may take it. If you are still working on it, reopen "
                      "this issue or open a new claim. The rule is in docs/RESULTS.md."})
        call("POST", f"/repos/{repo}/issues/{i['number']}/labels", token, {"labels": ["lapsed"]})
        call("PATCH", f"/repos/{repo}/issues/{i['number']}", token, {"state": "closed", "state_reason": "not_planned"})


if __name__ == "__main__":
    main()
