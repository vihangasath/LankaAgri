"""Phase 0: verify every URL in docs/01 and write docs/URL_STATUS.md. Polite: 2 s gap per host, HEAD then GET."""

from __future__ import annotations

import re
import time
from datetime import UTC, datetime

import httpx

from agri_pipelines import config

URL_RE = re.compile(r"https?://[^\s)|`,>]+")


def extract_urls(text: str) -> list[str]:
    seen: dict[str, None] = {}
    for m in URL_RE.finditer(text):
        seen[m.group(0).rstrip(".;")] = None
    return [u for u in seen if "YYYY" not in u]


def check(url: str, client: httpx.Client) -> str:
    try:
        r = client.head(url)
        if r.status_code in (403, 405, 501):
            r = client.get(url, headers={"Range": "bytes=0-1023"})
        return str(r.status_code)
    except httpx.HTTPError as exc:
        return f"error: {type(exc).__name__}"


def main() -> None:
    text = (config.ROOT / "docs" / "01_DATA_SOURCES.md").read_text()
    urls = extract_urls(text)
    rows = []
    with httpx.Client(headers={"User-Agent": config.user_agent()}, timeout=20, follow_redirects=True) as c:
        for u in urls:
            rows.append((u, check(u, c)))
            time.sleep(config.MIN_REQUEST_GAP_S)
    out = [
        "# URL status (docs/01)\n",
        f"Checked {datetime.now(UTC):%Y-%m-%d %H:%M} UTC by `python -m agri_pipelines.urlcheck`.\n",
        "| URL | Result |",
        "|---|---|",
    ]
    out += [f"| {u} | {s} |" for u, s in rows]
    (config.ROOT / "docs" / "URL_STATUS.md").write_text("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
