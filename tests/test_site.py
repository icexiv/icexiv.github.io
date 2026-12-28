import hashlib
import os
import struct
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlsplit


PROJECT = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get("SITE_ROOT", PROJECT / "dist"))
PAGE = ROOT / "index.html"
TRACKER = "/_analytics/tracker.js"


def is_origin_script(tag, field, value):
    return tag == "script" and field == "src" and value == TRACKER


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.elements = []
        self.locations = []
        self.stack = []
        self.anchor_depth = 0
        self.nested_links = False
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.elements.append((tag, attrs))
        self.locations.append((tag, attrs, tuple(self.stack)))
        if tag == "a":
            self.nested_links |= self.anchor_depth > 0
            self.anchor_depth += 1
        if tag not in {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}:
            self.stack.append((tag, attrs))

    def handle_data(self, data):
        if not self.stack:
            return
        tag, attrs = self.stack[-1]
        if tag == "title":
            self.title = getattr(self, "title", "") + data
        elif tag == "output" and attrs.get("id") == "carousel-position":
            self.carousel_position = getattr(self, "carousel_position", "") + data

    def handle_endtag(self, tag):
        if tag == "a":
            self.anchor_depth -= 1
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break

    def with_class(self, name):
        return [(tag, attrs) for tag, attrs in self.elements if name in attrs.get("class", "").split()]


class SiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = Page(PAGE.read_text())

    def test_asset_fingerprints(self):
        assets = [attrs["href"] for tag, attrs in self.page.elements if tag == "link" and attrs.get("rel") == "stylesheet"]
        assets += [attrs["src"] for tag, attrs in self.page.elements
                   if tag == "script" and "src" in attrs and "rev=" in attrs["src"]]
        self.assertEqual(len(assets), 3)
        for asset in assets:
            with self.subTest(asset=asset):
                url = urlsplit(asset)
                digest = hashlib.sha256((ROOT / url.path.lstrip("/")).read_bytes()).hexdigest()[:12]
                self.assertEqual(parse_qs(url.query).get("rev"), [digest], "资源修改后需要同步更新链接指纹")

    def test_body_asset_fingerprints(self):
        entry_pages = [
            ROOT / "index.html",
            ROOT / "projects" / "market.html",
            ROOT / "projects" / "db.html",
            ROOT / "projects" / "craft.html",
            ROOT / "projects" / "eorzea.html",
        ]
        for file_path in entry_pages:
            with self.subTest(page=str(file_path.relative_to(ROOT))):
                page = Page(file_path.read_text())
                body_assets = []
                for tag, attrs, parents in page.locations:
                    if not any("project-body" in a.get("class", "").split() for _, a in parents):
                        continue
                    for field in ("src", "href"):
                        value = attrs.get(field, "")
                        parsed = urlsplit(value)
                        if not parsed.scheme and parsed.path.startswith("/assets/"):
                            body_assets.append(value)
                # 19 screenshot <img> src + 2 benchmark chart <a href> original links
                self.assertEqual(len(body_assets), 21)
                for value in body_assets:
                    parsed = urlsplit(value)
                    target = ROOT / parsed.path.lstrip("/")
                    self.assertTrue(target.is_file(), value)
                    digest = hashlib.sha256(target.read_bytes()).hexdigest()[:12]
                    self.assertEqual(parse_qs(parsed.query).get("rev"), [digest], value)

    def test_local_assets_exist(self):
        for tag, attrs in self.page.elements:
            for attr in ("href", "src"):
                value = attrs.get(attr)
                if value and not is_origin_script(tag, attr, value) and not urlsplit(value).scheme:
                    url = urlsplit(value)
                    if url.path:
                        target = ROOT / ("index.html" if url.path == "/" else url.path.lstrip("/"))
                        self.assertTrue(target.is_file(), value)
                    elif url.fragment:
                        self.assertTrue(any(a.get("id") == url.fragment for _, a in self.page.elements), value)

    def test_independent_links(self):
        self.assertFalse(self.page.nested_links)
        self.assertEqual(self.page.anchor_depth, 0)
        self.assertEqual(len(self.page.with_class("product-link")), 6)

    def test_cards_and_placeholders(self):
        self.assertEqual(len(self.page.with_class("project-card")), 5)
        self.assertEqual(len(self.page.with_class("overview-card")), 4)
        placeholders = self.page.with_class("preview-placeholder")
        self.assertFalse(placeholders)
        self.assertEqual(len(self.page.with_class("db-fan")), 1)
        self.assertEqual(len(self.page.with_class("db-spread")), 4)

    def test_project_selection_structure(self):
        selectors = [a for _, a in self.page.elements if "data-select" in a]
        panels = [a for _, a in self.page.elements if "data-project-panel" in a]
        self.assertEqual(len(selectors), 5)
        self.assertEqual(len(panels), 5)
        self.assertEqual(sum(a.get("aria-pressed") == "true" for a in selectors), 1)
        self.assertEqual(sum("hidden" not in a for a in panels), 1)
        for selector in selectors:
            self.assertTrue(any(p["id"] == selector["aria-controls"] and p["data-project-panel"] == selector["data-select"] for p in panels))
        jumps = [a for _, a in self.page.elements if "data-jump" in a]
        self.assertEqual(len(jumps), 5)
        self.assertEqual(sum(a.get("aria-current") == "true" for a in jumps), 1)
        home_jump = next(a for a in jumps if a["data-jump"] == "index")
        self.assertEqual(home_jump.get("aria-label"), "总览")
        self.assertEqual(home_jump.get("title"), "总览")
        self.assertIn("project-jump-home", home_jump.get("class", "").split())
        self.assertEqual(len(self.page.with_class("jump-home-icon")), 1)
        overview_cards = [a for _, a in self.page.with_class("project-card") if "is-overview" in a.get("class", "").split()]
        self.assertEqual([a["data-project"] for a in overview_cards], ["index"])
        index_selector = next(a for a in selectors if a["data-select"] == "index")
        self.assertEqual(index_selector.get("aria-label"), "总览")
        self.assertEqual(index_selector.get("title"), "总览")
        self.assertEqual(len(self.page.with_class("overview-brand-tile")), 1)
        self.assertEqual(len(self.page.with_class("overview-brand-mark")), 1)
        for tag, attrs, parents in self.page.locations:
            classes = attrs.get("class", "").split()
            in_overview_card = any("project-card" in a.get("class", "").split() and "is-overview" in a.get("class", "").split() for _, a in parents)
            if in_overview_card:
                self.assertNotIn("project-description", classes)
                self.assertNotIn("card-meta", classes)
                self.assertNotIn("repo-link", classes)
                self.assertNotIn("overview-card-sub", classes)
        for jump in jumps:
            self.assertTrue(any(p["id"] == jump["aria-controls"] and p["data-project-panel"] == jump["data-jump"] for p in panels))
        overview_jumps = [a for _, a in self.page.elements if "data-overview-jump" in a]
        self.assertEqual([a["data-overview-jump"] for a in overview_jumps], ["market", "db", "craft", "eorzea"])
        self.assertEqual([a["href"] for a in overview_jumps], [
            "/projects/market.html",
            "/projects/db.html",
            "/projects/craft.html",
            "/projects/eorzea.html",
        ])
        scrollbars = [a for _, a in self.page.with_class("project-scrollbar")]
        self.assertEqual(len(scrollbars), 1)
        self.assertEqual(scrollbars[0]["type"], "range")
        self.assertEqual(scrollbars[0]["max"], "4")
        self.assertEqual(scrollbars[0]["step"], "any")
        self.assertEqual(scrollbars[0]["aria-controls"], "project-track")

    def test_actions_and_metadata_placement(self):
        for tag, attrs, parents in self.page.locations:
            classes = attrs.get("class", "").split()
            if "product-link" in classes:
                self.assertTrue(any("detail-heading" in a.get("class", "").split() for _, a in parents))
                self.assertTrue(any("project-panel" in a.get("class", "").split() for _, a in parents))
                self.assertFalse(any("project-card" in a.get("class", "").split() for _, a in parents))
            if any(name in classes for name in ("repo-link", "source", "platform-note")):
                self.assertTrue(any("project-card" in a.get("class", "").split() for _, a in parents))
            if "repo-link" in classes:
                self.assertTrue(any("project-header" in a.get("class", "").split() for _, a in parents))
            if tag == "img" and "brand-mark" in classes:
                self.assertTrue(any("brand" in a.get("class", "").split() for _, a in parents))
                self.assertFalse(attrs.get("alt"), "标志与文字并列，图像本身是装饰")
            elif tag == "img" and "project-logo" in classes:
                self.assertFalse(attrs.get("alt"), "项目标识与项目名称并列，图像本身是装饰")
                self.assertTrue(any("icon" in a.get("class", "").split() for _, a in parents))
            elif tag == "img" and "police-beian" not in attrs.get("src", ""):
                classes = {c for _, a in parents for c in a.get("class", "").split()}
                if "bench-chart" in classes:
                    links = [a for t, a in parents if t == "a"]
                    self.assertEqual(len(links), 1, "基准小图需外包指向原图的链接")
                    self.assertEqual(links[0].get("href"), attrs.get("src"))
                else:
                    self.assertFalse(any(t in {"a", "button"} for t, _ in parents), "截图仅展示，不提供点击放大")
                    self.assertTrue({"screen", "visual-stage"} <= classes or classes.intersection({"db-models", "db-fan", "db-spread"}))
                self.assertTrue(attrs.get("alt"))
            elif tag == "img":
                self.assertTrue(any("legal-police" in a.get("class", "").split() for _, a in parents))

    def test_screenshot_dimensions(self):
        images = [attrs for tag, attrs in self.page.elements
                  if tag == "img" and "brand-mark" not in attrs.get("class", "").split()
                  and "project-logo" not in attrs.get("class", "").split()
                  and "police-beian" not in attrs.get("src", "")]
        self.assertEqual(len(images), 19)
        for image in images:
            with self.subTest(image=image["src"]):
                self.assertTrue(image.get("alt"))
                url = urlsplit(image["src"])
                data = (ROOT / url.path.lstrip("/")).read_bytes()
                digest = hashlib.sha256(data).hexdigest()[:12]
                self.assertEqual(parse_qs(url.query).get("rev"), [digest], "正文图片需附带内容指纹")
                if url.path.endswith(".webp"):
                    self.assertEqual(data[0:4], b"RIFF")
                    self.assertEqual(data[8:12], b"WEBP")
                    continue
                self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
                width, height = struct.unpack(">II", data[16:24])
                self.assertGreaterEqual(width, 2080, "大图源文件需覆盖 1040px 展示宽度的 2 倍像素密度")
                self.assertGreater(height, 0)

    def test_download_split_button_placeholder(self):
        primary = self.page.with_class("download-primary")
        toggle = self.page.with_class("download-toggle")
        options = self.page.with_class("download-option")
        self.assertEqual(len(primary), 4)
        self.assertEqual({attrs["data-channel"] for _, attrs in primary}, {"stable", "dev"})
        for tag, attrs in primary:
            self.assertEqual(tag, "a")
            self.assertEqual(attrs["aria-disabled"], "true")
            self.assertNotIn("href", attrs)
        self.assertEqual(len(toggle), 4)
        for tag, attrs in toggle:
            self.assertEqual(tag, "summary")
            self.assertNotIn("disabled", attrs)
        self.assertEqual(len(options), 14)
        for _, attrs in options:
            self.assertIn("data-platform", attrs)
            self.assertEqual(attrs["aria-disabled"], "true")
        self.assertEqual(len(self.page.with_class("download-filename")), 4)

    def test_same_tab_links_use_horizontal_arrow(self):
        html = PAGE.read_text()
        self.assertIn('class="arrow" aria-hidden="true">→</span>', html)
        self.assertNotIn('↗', html)
        for tag, attrs in self.page.elements:
            if tag != "a":
                continue
            classes = attrs.get("class", "").split()
            if "product-link" in classes or "project-permalink" in classes:
                self.assertNotIn("target", attrs, "same-tab links must not force a new tab")

    def test_deployment_source_and_legal_footer(self):
        domestic = os.environ.get("SITE_TARGET") == "cn"
        groups = {attrs["data-download-repo"]: attrs for _, attrs in self.page.with_class("download-controls")}
        self.assertEqual(set(groups), {"icexiv/icexiv-craft", "icexiv/eorzea"})
        craft = groups["icexiv/icexiv-craft"]
        self.assertEqual(craft["data-download-source"], "cdn")
        self.assertEqual(craft["data-download-manifest"], "/downloads/icexiv-craft-helper.json" if domestic
                         else "https://icexiv.top/downloads/icexiv-craft-helper.json")
        eorzea = groups["icexiv/eorzea"]
        self.assertEqual(eorzea["data-download-source"], "tos" if domestic else "github")
        self.assertEqual(eorzea["data-download-manifest"], "/downloads/eorzea.json" if domestic
                         else "https://raw.githubusercontent.com/icexiv/eorzea/main/downloads/github.json")
        self.assertEqual(bool(self.page.with_class("legal-footer")), domestic)
        market = [attrs["href"] for _, attrs in self.page.with_class("product-link") if "href" in attrs]
        expected = "https://market.icexiv.top/" if domestic else "https://icexiv.github.io/icexiv-market/"
        self.assertIn(expected, market)
        self.assertIn("https://db.icexiv.top/", market)
        police = self.page.with_class("legal-police")
        self.assertEqual(len(police), 1 if domestic else 0)
        if domestic:
            self.assertEqual(police[0][1]["href"], "https://beian.mps.gov.cn/#/query/webSearch?code=11010502064164")
            self.assertIn("京公网安备11010502064164号", PAGE.read_text())
            self.assertTrue((ROOT / "assets/police-beian.png").is_file())

    def test_domestic_analytics_injection(self):
        domestic = os.environ.get("SITE_TARGET") == "cn"
        self.assertFalse((ROOT / "_analytics").exists())
        expected = [{"src": TRACKER, "defer": None, "referrerpolicy": "no-referrer"}] if domestic else []
        for path in ROOT.rglob("*.html"):
            with self.subTest(page=path):
                html = path.read_text()
                scripts = [attrs for tag, attrs in Page(html).elements
                           if tag == "script" and "_analytics/" in attrs.get("src", "")]
                self.assertEqual(scripts, expected)
                self.assertEqual(html.count("_analytics/"), len(expected))

    def test_entry_pages_and_social_meta(self):
        domestic = os.environ.get("SITE_TARGET") == "cn"
        origin = "https://icexiv.top" if domestic else "https://icexiv.github.io"
        self.assertFalse((ROOT / "projects" / "index.html").exists(), "index overview should live only at /")
        entries = [
            (ROOT / "index.html", "index", 0, f"{origin}/", f"{origin}/", "IceXIV · FF14 工具集", "index"),
            (ROOT / "projects" / "market.html", "market", 1, f"{origin}/projects/market.html", f"{origin}/projects/market.html", "Market · IceXIV", "market"),
            (ROOT / "projects" / "db.html", "db", 2, f"{origin}/projects/db.html", f"{origin}/projects/db.html", "DB · IceXIV", "db"),
            (ROOT / "projects" / "craft.html", "craft", 3, f"{origin}/projects/craft.html", f"{origin}/projects/craft.html", "icexiv-craft-helper · IceXIV", "craft"),
            (ROOT / "projects" / "eorzea.html", "eorzea", 4, f"{origin}/projects/eorzea.html", f"{origin}/projects/eorzea.html", "Eorzea · IceXIV", "eorzea"),
        ]
        for file_path, expected_id, expected_index, expected_canonical, expected_og_url, expected_title, expected_og_id in entries:
            with self.subTest(page=str(file_path.relative_to(ROOT))):
                html = file_path.read_text()
                page = Page(html)
                # Full carousel + 5 panels exist in DOM on every entry page
                cards = page.with_class("project-card")
                panels = page.with_class("project-panel")
                selectors = [a for _, a in page.elements if "data-select" in a]
                jumps = [a for _, a in page.elements if "data-jump" in a]
                copy_buttons = [a for _, a in page.elements if "data-copy-link" in a]
                self.assertEqual(len(cards), 5)
                self.assertEqual(len(panels), 5)
                self.assertEqual(len(selectors), 5)
                self.assertEqual(len(jumps), 5)
                self.assertEqual(len(copy_buttons), 5)
                # Baked initial state matches the target entry
                tracks = [a for _, a in page.elements if a.get("id") == "project-track"]
                self.assertEqual(len(tracks), 1)
                self.assertEqual(tracks[0].get("data-initial-project"), expected_id)
                self.assertEqual(getattr(page, "carousel_position", "").strip(), f"{expected_index + 1} / 5")
                selected_cards = [a["data-project"] for _, a in cards if "is-selected" in a.get("class", "").split()]
                self.assertEqual(selected_cards, [expected_id])
                pressed = [a["data-select"] for a in selectors if a.get("aria-pressed") == "true"]
                self.assertEqual(pressed, [expected_id])
                current_jumps = [a["data-jump"] for a in jumps if a.get("aria-current") == "true"]
                self.assertEqual(current_jumps, [expected_id])
                visible_panels = [a["data-project-panel"] for _, a in panels if "hidden" not in a]
                self.assertEqual(visible_panels, [expected_id])
                scrollbars = [a for _, a in page.with_class("project-scrollbar")]
                self.assertEqual(len(scrollbars), 1)
                self.assertEqual(scrollbars[0]["max"], "4")
                self.assertEqual(scrollbars[0]["value"], str(expected_index))
                # Copy-link targets follow canonical paths
                copy_paths = [a["data-copy-link"] for a in copy_buttons]
                self.assertEqual(copy_paths, [
                    "/",
                    "/projects/market.html",
                    "/projects/db.html",
                    "/projects/craft.html",
                    "/projects/eorzea.html",
                ])
                # Title, canonical, Open Graph, and Twitter Card meta
                self.assertEqual(getattr(page, "title", "").strip(), expected_title)
                canonicals = [a["href"] for tag, a in page.elements if tag == "link" and a.get("rel") == "canonical"]
                self.assertEqual(canonicals, [expected_canonical])
                meta_name = {a["name"]: a.get("content", "") for tag, a in page.elements if tag == "meta" and "name" in a}
                meta_prop = {a["property"]: a.get("content", "") for tag, a in page.elements if tag == "meta" and "property" in a}
                self.assertTrue(meta_name.get("description"))
                self.assertEqual(meta_prop.get("og:type"), "website")
                self.assertEqual(meta_prop.get("og:site_name"), "IceXIV")
                self.assertEqual(meta_prop.get("og:title"), expected_title)
                self.assertEqual(meta_prop.get("og:description"), meta_name["description"])
                self.assertEqual(meta_prop.get("og:url"), expected_og_url)
                expected_og_image = f"{origin}/og/{expected_og_id}.png"
                self.assertEqual(meta_prop.get("og:image"), expected_og_image)
                self.assertEqual(meta_prop.get("og:image:width"), "1200")
                self.assertEqual(meta_prop.get("og:image:height"), "630")
                self.assertEqual(meta_name.get("twitter:card"), "summary_large_image")
                self.assertEqual(meta_name.get("twitter:image"), expected_og_image)
                # OG image asset exists and is 1200x630 PNG
                og_file = ROOT / "og" / f"{expected_og_id}.png"
                self.assertTrue(og_file.is_file(), f"missing OG image: {og_file}")
                og_bytes = og_file.read_bytes()
                self.assertEqual(og_bytes[:8], b"\x89PNG\r\n\x1a\n")
                width, height = struct.unpack(">II", og_bytes[16:24])
                self.assertEqual((width, height), (1200, 630))
                # Every local src/href reference exists in ROOT
                for tag, attrs in page.elements:
                    for field in ("src", "href"):
                        value = attrs.get(field, "")
                        parsed = urlsplit(value)
                        if parsed.path and not parsed.scheme and not is_origin_script(tag, field, value):
                            if parsed.path == "/":
                                self.assertTrue((ROOT / "index.html").is_file(), value)
                            else:
                                self.assertTrue((ROOT / parsed.path.lstrip("/")).is_file(), value)


if __name__ == "__main__":
    unittest.main()
