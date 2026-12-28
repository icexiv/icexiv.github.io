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

DEFAULT_ORIGINS = {
    "global": "https://icexiv.github.io",
    "cn": "https://icexiv.top",
}

HOME_TITLE = "IceXIV · FF14 工具集"
HOME_DESCRIPTION = (
    "IceXIV · FF14 工具集：Market 市场查价、DB 物品与任务图鉴、"
    "icexiv-craft-helper 离线 AI 生产制作助手、Eorzea 跨平台国服启动器。"
)


def embedded_html(body, page_url):
    """Keep local document links valid when a body is embedded on the homepage."""
    def replace(match):
        target = html.unescape(match[2])
        if target.startswith("#") or urlsplit(target).scheme or target.startswith("//"):
            return match[0]
        return f'{match[1]}="{html.escape(urljoin(page_url, target), quote=True)}"'
    return re.sub(r'\b(href|src)="([^"]*)"', replace, body)


def resolve_origin(deployment, target="global"):
    """Resolve absolute site origin for the build target."""
    key = "cn_origin" if target == "cn" else "global_origin"
    origin = deployment.get(key) or DEFAULT_ORIGINS.get(target, DEFAULT_ORIGINS["global"])
    return origin.rstrip("/")


def catalog(request, target="global"):
    """Join project metadata with compiled bodies; resolve per-target action URLs."""
    pages = {page["route"]["path"]: page for page in request["pages"]}
    entries = request["data"]["projects"]["projects"]
    deployment = request["data"].get("deployment", {})
    origin = resolve_origin(deployment, target)
    home_page = pages.get("index.md")
    home_title = home_page["title"] if home_page and home_page.get("title") else HOME_TITLE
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
        is_default = index == 0
        page_url = page["route"]["url"]
        share_path = "/" if is_default else page_url
        og_image_path = f"og/{key}.png"
        common = dict(
            entry,
            title=page["title"],
            nav_title=entry.get("nav_title", page["title"]),
            page_title=home_title if is_default else f"{page['title']} · IceXIV",
            url=page_url,
            share_path=share_path,
            share_url=f"{origin}{share_path}",
            og_image_path=og_image_path,
            og_image=f"{origin}/{og_image_path}",
            icon_path=ICON_FILES[entry["icon"]],
            active=is_default,
            panel_id=f"project-{key}",
            heading_id=f"{key}-heading",
        )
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
            "title": common["nav_title"],
            "active": common["active"],
            "panel_id": common["panel_id"],
        })
        panels.append(dict(common, html=embedded_html(page["html"], page_url)))
    return {"cards": cards, "navigation": navigation, "panels": panels,
            "count": len(cards), "max": len(cards) - 1}


def og_image_alt(title):
    if title.lower().startswith("icexiv"):
        return f"{title} 产品预览卡片"
    return f"icexiv {title} 产品预览卡片"


def pages_meta(request, catalog_data, target="global"):
    """Build per-URL document metadata and baked initial selection state."""
    deployment = request["data"].get("deployment", {})
    origin = resolve_origin(deployment, target)
    pages_by_path = {page["route"]["path"]: page for page in request["pages"]}
    home_page = pages_by_path.get("index.md")
    home_title = home_page["title"] if home_page and home_page.get("title") else HOME_TITLE
    default_card = catalog_data["cards"][0]

    home_meta = {
        "title": home_title,
        "description": HOME_DESCRIPTION,
        "canonical": f"{origin}/",
        "og_title": home_title,
        "og_description": HOME_DESCRIPTION,
        "og_url": f"{origin}/",
        "og_image": default_card["og_image"],
        "og_image_alt": og_image_alt(default_card["title"]),
        "active_index": 0,
        "active_id": default_card["id"],
        "active_nav_title": default_card["nav_title"],
    }

    meta = {"default": home_meta, "/": home_meta, "/index.html": home_meta}
    if home_page:
        meta[home_page["route"]["url"]] = home_meta

    for index, card in enumerate(catalog_data["cards"]):
        is_default = index == 0
        product_title = f"{card['title']} · IceXIV"
        canonical_url = f"{origin}/" if is_default else f"{origin}{card['url']}"
        product_meta = {
            "title": product_title,
            "description": card["description"],
            "canonical": canonical_url,
            "og_title": product_title,
            "og_description": card["description"],
            "og_url": canonical_url,
            "og_image": card["og_image"],
            "og_image_alt": og_image_alt(card["title"]),
            "active_index": index,
            "active_id": card["id"],
            "active_nav_title": card["nav_title"],
        }
        meta[card["url"]] = product_meta

    return meta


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
    catalog_data = catalog(request, target)
    data["catalog"] = catalog_data
    data["pages_meta"] = pages_meta(request, catalog_data, target)
    deployment = data["deployment"]
    data["deployment"] = dict(
        deployment,
        target=target,
        origin=resolve_origin(deployment, target),
        manifest=deployment["server_manifest" if target == "cn" else "github_manifest"],
        source="tos" if target == "cn" else "github",
    )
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
