"""Rewrites the block between the live markers in README.md. Any failed source aborts the run and leaves the file as it is."""
import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

USER = "zaifastafa"
FEED = "https://huzaifamustafa.com/rss.xml"
README = Path(__file__).resolve().parent.parent / "README.md"
QUERY = """query($user: String!) {
  user(login: $user) { contributionsCollection { contributionCalendar {
    totalContributions weeks { contributionDays { contributionCount } } } } }
}"""


def fetch(url, data=None, headers=None):
    request = urllib.request.Request(url, data, {"User-Agent": "readme-updater", **(headers or {})})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def link(title, url):
    title = re.sub(r"([\[\]<>*_`|])", r"\\\1", " ".join(title.split()))
    return f"[{title}]({url})"


def main():
    result = json.loads(fetch(
        "https://api.github.com/graphql",
        json.dumps({"query": QUERY, "variables": {"user": USER}}).encode(),
        {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"},
    ))
    if result.get("errors"):
        raise SystemExit(f"GitHub API: {result['errors']}")
    calendar = result["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    days = [day["contributionCount"] for week in calendar["weeks"] for day in week["contributionDays"]]
    posts = ET.fromstring(fetch(FEED)).findall("./channel/item")[:3]
    if not posts:
        raise SystemExit("No blog posts in the feed")

    now = datetime.now(timezone.utc)
    block = "\n".join([
        f"{calendar['totalContributions']:,} contributions in the past year, {sum(days[-7:]):,} of them in the last 7 days.",
        "",
        "Latest blog posts:",
        "",
        *(f"- {link(post.findtext('title'), post.findtext('link'))}" for post in posts),
        "",
        f"<sub>Updated {now.day} {now:%B %Y}</sub>",
    ])
    text, count = re.subn(
        r"(<!-- live:start -->\n).*?(\n<!-- live:end -->)",
        lambda match: match[1] + block + match[2],
        README.read_text(encoding="utf-8"),
        flags=re.S,
    )
    if count != 1:
        raise SystemExit(f"Expected 1 live block in README.md, found {count}")
    README.write_text(text, encoding="utf-8")


main()
