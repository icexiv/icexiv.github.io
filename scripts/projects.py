"""Notist site extension: join project metadata with compiled document bodies."""

import hashlib
import html
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urljoin, urlsplit

ICON_FILES = {
    "market": "logos/market.png",
    "db": "logos/db.png",
    "craft": "logos/craft.svg",
    "eorzea": "logos/eorzea.png",
}

DEFAULT_DOWNLOAD_PLATFORMS = ["windows-x86_64", "linux-x86_64", "macos-aarch64"]


def embedded_html(body, page_url):
    """Keep local document links valid when a body is embedded on the homepage."""
    def replace(match):
        target = html.unescape(match[2])
        if target.startswith("#") or urlsplit(target).scheme or target.startswith("//"):
            return match[0]
        return f'{match[1]}="{html.escape(urljoin(page_url, target), quote=True)}"'
    return re.sub(r'\b(href|src)="([^"]*)"', replace, body)


def catalog(request, target="global"):
    """Join project metadata with compiled bodies; resolve per-target action URLs."""
    pages = {page["route"]["path"]: page for page in request["pages"]}
    entries = request["data"]["projects"]["projects"]
    deployment = request["data"].get("deployment", {})
    default_manifest = deployment.get("server_manifest" if target == "cn" else "github_manifest", "")
    default_source = "tos" if target == "cn" else "github"
    if not entries:
        raise ValueError("projects must not be empty")
    cards, navigation, panels = [], [], []
    seen = set()
    for index, entry in enumerate(entries):
        key = entry["id"]
        if not re.fullmatch(r"[a-z][a-z0-9-]*", key) or key in seen:
            raise ValueError(f"invalid or duplicate project id: {key}")
        seen.add(key)
        source = entry["page"]
        if source not in pages:
            raise ValueError(f"missing project page: {source}")
        page = pages[source]
        if page["attrs"].get("template") != "project":
            raise ValueError(f"project page must use the project template: {source}")
        if entry["icon"] not in ICON_FILES:
            raise ValueError(f"unknown project icon: {entry['icon']}")
        common = dict(entry, title=page["title"], url=page["route"]["url"],
                      icon_path=ICON_FILES[entry["icon"]],
                      active=index == 0, panel_id=f"project-{key}", heading_id=f"{key}-heading")
        action_urls = entry.get("action_urls")
        if action_urls:
            resolved = action_urls.get(target, entry.get("action_url"))
            if not resolved:
                raise ValueError(f"missing {target} action URL for project: {key}")
            common["action_url"] = resolved
        if entry.get("action") == "download":
            manifests = entry.get("download_manifests") or {}
            sources = entry.get("download_sources") or {}
            common["download_manifest"] = manifests.get(target, entry.get("download_manifest", default_manifest))
            common["download_source"] = sources.get(target, entry.get("download_source", default_source))
            common["download_repo"] = entry.get("download_repo", "icexiv/eorzea")
            common["download_platforms"] = entry.get("download_platforms", list(DEFAULT_DOWNLOAD_PLATFORMS))
            common["download_releases_url"] = entry.get("download_releases_url", "")
        cards.append(common)
        navigation.append({
            "id": common["id"],
            "title": entry.get("nav_title", common["title"]),
            "active": common["active"],
            "panel_id": common["panel_id"],
        })
        panels.append(dict(common, html=embedded_html(page["html"], page["route"]["url"])))
    return {"cards": cards, "navigation": navigation, "panels": panels,
            "count": len(cards), "max": len(cards) - 1}


def respond(request):
    response = {"version": 2, "event": request["event"]}
    if request["version"] != 2:
        raise ValueError("unsupported protocol version")
    if request["event"] == "before_compile":
        return response
    if request["event"] != "before_template":
        raise ValueError("unsupported event")
    data = dict(request["data"])
    target = os.environ.get("SITE_TARGET", "global")
    if target not in {"global", "cn"}:
        raise ValueError("SITE_TARGET must be global or cn")
    data["catalog"] = catalog(request, target)
    deployment = data["deployment"]
    data["deployment"] = dict(deployment, target=target,
        manifest=deployment["server_manifest" if target == "cn" else "github_manifest"],
        source="tos" if target == "cn" else "github")
    root = Path(request["root"])
    data["revisions"] = {
        name: hashlib.sha256((root / "static" / name).read_bytes()).hexdigest()[:12]
        for name in ("style.css", "projects.js", "downloads.js")
    }
    response["data"] = data
    return response


def main():
    for line in sys.stdin:
        request = json.loads(line)
        try:
            response = respond(request)
        except Exception as error:
            response = {"version": 2, "event": request["event"], "errors": [str(error)]}
        print(json.dumps(response, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
