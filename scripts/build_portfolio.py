#!/usr/bin/env python3
"""Generate only the managed Selected work region from public, opted-in repos.
Standard library only. Dry run by default. Never pushes or executes remote code.
"""
from __future__ import annotations
import argparse
import base64
import html
import json
import os
from pathlib import Path, PurePosixPath
import re
import struct
import sys
import urllib.error
import urllib.parse
import urllib.request
import zlib

START = "<!-- nandverse:portfolio:start -->"
END = "<!-- nandverse:portfolio:end -->"
CARD = re.compile(r"<!-- nandverse:card:(legacy|managed):([a-z0-9_.-]+) -->\n(.*?)\n<!-- nandverse:card:end -->", re.S)
OWNER = "armando-liedson-dev"
API_HOST = "https://api.github.com"
MAX_COVER = 900_000
STATUSES = {"completed": "completed", "in-development": "in development",
            "academic-prototype": "academic prototype", "archived": "archived"}
SAFE_NAME = re.compile(r"[A-Za-z0-9_.-]{1,100}\Z")


class PortfolioError(Exception):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class GitHub:
    def __init__(self, token=None):
        self.token = token
        self.opener = urllib.request.build_opener(NoRedirect())

    def get(self, endpoint, optional=False):
        if not endpoint.startswith("/") or endpoint.startswith("//"):
            raise PortfolioError("Invalid API endpoint")
        headers = {"Accept": "application/vnd.github+json", "User-Agent": "NandVerse-Portfolio/2.0",
                   "X-GitHub-Api-Version": "2022-11-28"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        req = urllib.request.Request(API_HOST + endpoint, headers=headers)
        try:
            with self.opener.open(req, timeout=25) as r:
                raw = r.read(2_500_001)
                if len(raw) > 2_500_000:
                    raise PortfolioError("API response too large")
                return json.loads(raw)
        except urllib.error.HTTPError as ex:
            if optional and ex.code == 404:
                return None
            raise PortfolioError(f"GitHub API HTTP {ex.code} for {endpoint.split('?')[0]}") from None
        except (urllib.error.URLError, TimeoutError, ValueError) as ex:
            raise PortfolioError(f"GitHub API response failed: {type(ex).__name__}") from None

    def repos(self):
        result = []
        for page in range(1, 101):
            rows = self.get(f"/users/{OWNER}/repos?type=owner&per_page=100&page={page}")
            if not isinstance(rows, list):
                raise PortfolioError("Unexpected repository-list response")
            result.extend(rows)
            if len(rows) < 100:
                return result
        raise PortfolioError("Pagination limit reached; no partial update")

    def file(self, repo, path, limit):
        url = f"/repos/{OWNER}/{urllib.parse.quote(repo['name'], safe='')}/contents/{urllib.parse.quote(path, safe='/')}?ref={urllib.parse.quote(repo['default_branch'], safe='')}"
        result = self.get(url, optional=True)
        if result is None:
            return None
        if not isinstance(result, dict) or result.get("type") != "file" or result.get("encoding") != "base64":
            raise PortfolioError(f"{repo['name']}: expected ordinary Base64 file at {path}")
        if type(result.get("size")) is not int or not 0 < result["size"] <= limit:
            raise PortfolioError(f"{repo['name']}: {path} exceeds the allowed size or is empty")
        try:
            data = base64.b64decode("".join(result["content"].split()), validate=True)
        except (ValueError, KeyError, AttributeError):
            raise PortfolioError(f"{repo['name']}: invalid Base64 at {path}") from None
        if len(data) != result["size"] or len(data) > limit:
            raise PortfolioError(f"{repo['name']}: file length mismatch")
        return data

    def languages(self, repo):
        data = self.get(f"/repos/{OWNER}/{urllib.parse.quote(repo['name'], safe='')}/languages")
        if not isinstance(data, dict) or any(type(v) is not int or v < 0 for v in data.values()):
            raise PortfolioError("Invalid language statistics")
        return sorted(data, key=lambda k: (-data[k], k.casefold()))


def plain(value, field, limit=600):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise PortfolioError(f"Missing or invalid {field}")
    if any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise PortfolioError(f"Control characters in {field}")
    # Encode Markdown/HTML syntax; remote data can never close a marker or inject a link.
    return "".join(f"&#{ord(c)};" if c in '&<>[]()!*`_|#\\~' else c for c in value.strip())


def valid_png(data):
    if len(data) > MAX_COVER or not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise PortfolioError("Cover must be a PNG under 900 KB")
    pos, first, idat = 8, True, False
    while pos + 12 <= len(data):
        length = struct.unpack(">I", data[pos:pos+4])[0]
        end = pos + 12 + length
        if end > len(data):
            raise PortfolioError("Truncated PNG")
        kind, chunk = data[pos+4:pos+8], data[pos+8:pos+8+length]
        crc = struct.unpack(">I", data[end-4:end])[0]
        if zlib.crc32(kind + chunk) & 0xffffffff != crc:
            raise PortfolioError("PNG checksum invalid")
        if first:
            if kind != b"IHDR" or length != 13:
                raise PortfolioError("PNG header invalid")
            w, h = struct.unpack(">II", chunk[:8])
            if not (320 <= w <= 4096 and 180 <= h <= 4096):
                raise PortfolioError("Cover dimensions must be 320–4096 by 180–4096")
            first = False
        if kind == b"IDAT":
            idat |= bool(length)
        if kind == b"IEND":
            if length != 0 or end != len(data) or not idat:
                raise PortfolioError("PNG end invalid")
            return
        pos = end
    raise PortfolioError("PNG incomplete")


def sections(readme):
    if readme.count(START) != 1 or readme.count(END) != 1:
        raise PortfolioError("Expected exactly one managed region")
    before, tail = readme.split(START)
    region, after = tail.split(END)
    if not before.rstrip().endswith("## Selected work") or not after.lstrip().startswith("[All repositories]"):
        raise PortfolioError("Managed region is not inside Selected work")
    matches = list(CARD.finditer(region))
    if CARD.sub("", region).strip():
        raise PortfolioError("Unrecognised manual text inside managed region; refusing overwrite")
    cards = {}
    for m in matches:
        kind, slug, body = m.groups()
        if slug in cards:
            raise PortfolioError("Duplicate project marker")
        cards[slug] = (kind, body)
    return before, after, cards


def card(kind, slug, body):
    return f"<!-- nandverse:card:{kind}:{slug} -->\n{body.strip()}\n<!-- nandverse:card:end -->"


def cover_path(value):
    if not isinstance(value, str) or len(value) > 180 or not re.fullmatch(r"[A-Za-z0-9_./-]+\.png", value):
        raise PortfolioError("cover must be a relative .png repository path")
    pp = PurePosixPath(value)
    if pp.is_absolute() or ".." in pp.parts or "." in value.split("/"):
        raise PortfolioError("Invalid cover path")
    return value


def get_status(repo, meta, seed):
    found = [STATUSES[t] for t in STATUSES if t in repo["topics"]]
    if len(found) > 1:
        raise PortfolioError(f"{repo['name']}: conflicting status topics")
    explicit = meta.get("status")
    if explicit is not None and explicit not in STATUSES:
        raise PortfolioError("Unknown portfolio status")
    if found and explicit and found[0] != STATUSES[explicit]:
        raise PortfolioError("Status metadata conflicts with topic")
    if repo.get("archived"):
        return "archived"
    return (found[0] if found else STATUSES.get(explicit)) or seed.get("status") or None


def project(api, repo, seed, root):
    slug = repo["name"].lower()
    raw = api.file(repo, "portfolio.json", 16_384)
    try:
        meta = json.loads(raw) if raw is not None else {}
    except (UnicodeError, ValueError):
        raise PortfolioError(f"{slug}: invalid portfolio.json") from None
    if not isinstance(meta, dict) or set(meta) - {"title", "description", "technologies", "status", "cover"}:
        raise PortfolioError(f"{slug}: unsupported portfolio.json field")
    title = plain(meta.get("title", seed.get("title", repo["name"])), "title", 100)
    desc = plain(meta.get("description", seed.get("description", repo.get("description"))), "description")
    status = get_status(repo, meta, seed)
    if not status:
        raise PortfolioError(f"{slug}: set a status topic or portfolio.json status")
    tech = meta.get("technologies", seed.get("technologies"))
    if tech is None:
        tech = api.languages(repo)
    if not isinstance(tech, list) or not 1 <= len(tech) <= 24:
        raise PortfolioError(f"{slug}: supply 1–24 technologies in portfolio.json")
    for x in tech:
        plain(x, "technology", 80)
        if "`" in x:
            raise PortfolioError("Backticks are not allowed in technology labels")
    tech = [x.strip() for x in tech]
    # Source-controlled cover, never arbitrary URLs or automatic fictitious screenshots.
    path = cover_path(meta.get("cover", "portfolio/cover.png"))
    data = api.file(repo, path, MAX_COVER)
    file = None
    if data is not None:
        valid_png(data)
        file = f"assets/portfolio-generated/{repo['id']}.png"
    elif "cover" in meta or not seed.get("cover"):
        raise PortfolioError(f"{slug}: missing official PNG at {path}")
    else:
        file = seed["cover"]
        if not (root / file).is_file():
            raise PortfolioError(f"{slug}: approved existing cover is missing")
    url = f"https://github.com/{OWNER}/{urllib.parse.quote(repo['name'], safe='')}"
    # Only the seed's verified demo link is supported; no untrusted URLs.
    demo = seed.get("demo", "")
    body = f'<a href="{url}"><img src="{file}" width="840" alt="{html.escape(meta.get("title", seed.get("title", repo["name"])), quote=True)}: official project cover"></a>\n\n### {title}\n\n**Problem:** {desc}\n\n' + " ".join(f"`{x}`" for x in tech) + f"\n\n**Status:** {plain(status, 'status')} · [Source]({url})" + demo
    return body, file if data is not None else None, data


def plan(root, api):
    readme = (root / "README.md").read_text(encoding="utf-8")
    before, after, previous = sections(readme)
    cfg = json.loads((root / "portfolio/seeds.json").read_text(encoding="utf-8"))
    eligible = {}
    for r in api.repos():
        if not isinstance(r, dict) or not isinstance(r.get("topics"), list):
            raise PortfolioError("Repository list is incomplete (topics unavailable)")
        if r.get("private") or r.get("fork") or "portfolio" not in r["topics"]:
            continue
        if r.get("owner", {}).get("login", "").casefold() != OWNER or str(r.get("name", "")).casefold() == OWNER:
            continue
        if not SAFE_NAME.fullmatch(r.get("name", "")) or type(r.get("id")) is not int or r["id"] <= 0 or not r.get("default_branch"):
            raise PortfolioError("Unexpected repository metadata")
        slug = r["name"].lower()
        if slug in eligible:
            raise PortfolioError("Duplicate repository in API response")
        eligible[slug] = r
    # Keep approved legacy entries until explicitly enrolled. Once enrolled, removing
    # the portfolio topic removes the managed entry, not the old legacy version.
    order = list(previous) + sorted(set(eligible) - set(previous),
                                    key=lambda k: ("featured" not in eligible[k]["topics"], k))
    blocks, writes = [], {}
    for slug in order:
        if slug not in eligible:
            if slug in previous and previous[slug][0] == "legacy":
                blocks.append(card("legacy", slug, previous[slug][1]))
            continue
        r = eligible[slug]
        body, path, data = project(api, r, cfg.get(slug, {}), root)
        if path is not None:
            writes[path] = data
        blocks.append(card("managed", slug, body))
    region = "\n\n".join(blocks)
    result = before + START + "\n\n" + region + "\n\n" + END + after
    return result, writes, len(eligible), sum(b.startswith("<!-- nandverse:card:legacy:") for b in blocks)


def atomic_write(target, data):
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(target)


def execute(root, api, apply=False):
    result, writes, count, legacy = plan(root, api)
    changed = (root / "README.md").read_text(encoding="utf-8") != result
    targetdir = root / "assets/portfolio-generated"
    existing = {p.relative_to(root).as_posix() for p in targetdir.glob("*.png") if re.fullmatch(r"\d+\.png", p.name)}
    stale = existing - set(writes)
    if apply:
        for rel, data in writes.items():
            dest = root / rel
            if not dest.exists() or dest.read_bytes() != data:
                atomic_write(dest, data)
        if changed:
            atomic_write(root / "README.md", result.encode("utf-8"))
        for rel in stale:
            (root / rel).unlink()
    print(f"Eligible: {count}; approved legacy: {legacy}; README changes: {changed}; covers: {len(writes)}; stale covers: {len(stale)}; {'APPLIED LOCALLY' if apply else 'DRY RUN (no writes)'}")
    return changed


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument("--apply", action="store_true")
    a = p.parse_args()
    try:
        execute(a.root.resolve(), GitHub(os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")), a.apply)
    except (PortfolioError, OSError, ValueError) as ex:
        print(f"Portfolio update cancelled: {ex}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
