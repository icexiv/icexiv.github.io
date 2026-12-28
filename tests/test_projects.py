import copy
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("projects", ROOT / "scripts/projects.py")
projects = importlib.util.module_from_spec(spec)
spec.loader.exec_module(projects)


class ExtensionTests(unittest.TestCase):
    def setUp(self):
        metadata = tomllib.loads((ROOT / "data/projects.toml").read_text())
        mock_pages = [
            {
                "route": {"path": "index.md", "url": "/"},
                "title": projects.HOME_TITLE,
                "attrs": {},
                "html": "",
            }
        ]
        for item in metadata["projects"]:
            if item.get("kind") == "overview" or item["id"] == "index":
                continue
            mock_pages.append({
                "route": {"path": item["page"], "url": f"/projects/{item['id']}.html"},
                "title": item["id"].title(),
                "attrs": {"template": "project"},
                "html": f"<p>{item['id']} body</p>",
            })
        self.request = {
            "version": 2, "event": "before_template", "root": str(ROOT),
            "data": {"projects": metadata, "other": {"preserved": True},
                     "deployment": tomllib.loads((ROOT / "data/deployment.toml").read_text())},
            "files": {},
            "pages": mock_pages,
        }

    def test_catalog_joins_compiled_bodies_and_metadata(self):
        result = projects.respond(self.request)["data"]
        self.assertEqual(result["other"], {"preserved": True})
        catalog = result["catalog"]
        self.assertEqual(catalog["count"], 5)
        self.assertEqual(catalog["max"], 4)
        self.assertEqual([p["id"] for p in catalog["products"]], ["market", "db", "craft", "eorzea"])
        self.assertTrue(catalog["cards"][0]["is_overview"])
        self.assertEqual(catalog["cards"][0]["id"], "index")
        for card, nav, panel in zip(catalog["cards"], catalog["navigation"], catalog["panels"]):
            self.assertEqual(card["id"], nav["id"])
            self.assertEqual(card["panel_id"], panel["panel_id"])
            self.assertNotIn("active", card)
            self.assertNotIn("active", nav)
            if not card["is_overview"]:
                self.assertIn(f"{card['id']} body", panel["html"])
                self.assertTrue(card["tags"])
        self.assertEqual(set(result["revisions"]), {"style.css", "projects.js", "downloads.js"})

    def test_project_count_is_not_hardcoded(self):
        self.request["data"]["projects"]["projects"].pop()
        result = projects.catalog(self.request)
        self.assertEqual(result["count"], 4)
        self.assertEqual(result["max"], 3)
        self.assertEqual(len(result["products"]), 3)

    def test_embedded_native_image_and_link_paths(self):
        body = '<img src="../assets/test.png"><a href="db.html">DB</a><a href="#cli">CLI</a>'
        result = projects.embedded_html(body, "/projects/eorzea.html")
        self.assertIn('src="/assets/test.png"', result)
        self.assertIn('href="/projects/db.html"', result)
        self.assertIn('href="#cli"', result)

    def test_embedded_html_fingerprints_body_assets(self):
        revisions = {
            "/assets/craft-live.webp": "111122223333",
            "/assets/craft-bench-matrix.png": "aaaabbbbcccc",
        }
        body = (
            '<img src="../assets/craft-live.webp">'
            '<a href="../assets/craft-bench-matrix.png"><img src="../assets/craft-bench-matrix.png?rev=old#view"></a>'
            '<a href="db.html">DB</a>'
            '<a href="https://icexiv.top/og/craft.png">OG</a>'
            '<a href="#cli">CLI</a>'
        )
        result = projects.embedded_html(body, "/projects/craft.html", revisions)
        self.assertIn('src="/assets/craft-live.webp?rev=111122223333"', result)
        self.assertIn('href="/assets/craft-bench-matrix.png?rev=aaaabbbbcccc"', result)
        self.assertIn('src="/assets/craft-bench-matrix.png?rev=aaaabbbbcccc#view"', result)
        self.assertIn('href="/projects/db.html"', result)
        self.assertIn('href="https://icexiv.top/og/craft.png"', result)
        self.assertIn('href="#cli"', result)

    def test_catalog_fingerprints_assets_from_content_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            asset_file = tmp_root / "content" / "assets" / "sample.webp"
            asset_file.parent.mkdir(parents=True)
            asset_file.write_bytes(b"first-version")

            req = copy.deepcopy(self.request)
            req["root"] = str(tmp_root)
            craft_page = next(p for p in req["pages"] if p["route"]["path"] == "projects/craft.md")
            craft_page["html"] = '<a href="../assets/sample.webp"><img src="../assets/sample.webp"></a>'

            first_rev = hashlib.sha256(b"first-version").hexdigest()[:12]
            first_html = next(p["html"] for p in projects.catalog(req)["panels"] if p["id"] == "craft")
            self.assertIn(f'href="/assets/sample.webp?rev={first_rev}"', first_html)
            self.assertIn(f'src="/assets/sample.webp?rev={first_rev}"', first_html)

            asset_file.write_bytes(b"second-version")
            second_rev = hashlib.sha256(b"second-version").hexdigest()[:12]
            self.assertNotEqual(first_rev, second_rev)
            second_html = next(p["html"] for p in projects.catalog(req)["panels"] if p["id"] == "craft")
            self.assertIn(f'href="/assets/sample.webp?rev={second_rev}"', second_html)
            self.assertIn(f'src="/assets/sample.webp?rev={second_rev}"', second_html)

    def test_rejects_missing_page_and_duplicate_id(self):
        missing = copy.deepcopy(self.request)
        missing["pages"].pop()
        with self.assertRaisesRegex(ValueError, "missing project page"):
            projects.catalog(missing)
        self.request["data"]["projects"]["projects"][2]["id"] = "market"
        with self.assertRaisesRegex(ValueError, "duplicate project id"):
            projects.catalog(self.request)

    def test_action_url_follows_deployment_target(self):
        global_cards = projects.catalog(self.request, "global")["cards"]
        domestic_cards = projects.catalog(self.request, "cn")["cards"]
        market = next(card for card in global_cards if card["id"] == "market")
        domestic = next(card for card in domestic_cards if card["id"] == "market")
        self.assertEqual(market["action_url"], "https://icexiv.github.io/icexiv-market/")
        self.assertEqual(domestic["action_url"], "https://market.icexiv.top/")
        self.assertEqual(domestic["action_label"], "打开 Market")

    def test_rejects_unknown_action_target(self):
        cards = projects.catalog(self.request, "staging")["cards"]
        market = next(card for card in cards if card["id"] == "market")
        self.assertEqual(market["action_url"], "https://icexiv.github.io/icexiv-market/")

    def test_protocol_handles_both_events_in_one_process(self):
        before = {"version": 2, "event": "before_compile", "documents": {}}
        completed = subprocess.run(
            [sys.executable, str(ROOT / "scripts/projects.py")],
            input="\n".join(json.dumps(r) for r in (before, self.request)) + "\n",
            text=True, capture_output=True, check=True,
        )
        responses = [json.loads(line) for line in completed.stdout.splitlines()]
        self.assertEqual(len(responses), 2)
        self.assertEqual(responses[0], {"version": 2, "event": "before_compile"})
        self.assertEqual(responses[1]["data"]["catalog"]["count"], 5)

    def test_download_metadata_resolves_per_project_and_target(self):
        global_cards = projects.catalog(self.request, "global")["cards"]
        domestic_cards = projects.catalog(self.request, "cn")["cards"]
        craft_global = next(card for card in global_cards if card["id"] == "craft")
        craft_cn = next(card for card in domestic_cards if card["id"] == "craft")
        eorzea_global = next(card for card in global_cards if card["id"] == "eorzea")
        eorzea_cn = next(card for card in domestic_cards if card["id"] == "eorzea")
        index_card = next(card for card in domestic_cards if card["id"] == "index")
        self.assertNotIn("download_manifest", index_card)
        self.assertEqual(craft_global["download_manifest"], "https://icexiv.top/downloads/icexiv-craft-helper.json")
        self.assertEqual(craft_cn["download_manifest"], "/downloads/icexiv-craft-helper.json")
        self.assertEqual(craft_cn["download_source"], "cdn")
        self.assertEqual(craft_cn["download_repo"], "icexiv/icexiv-craft")
        self.assertEqual(craft_cn["download_platforms"], ["windows-x86_64", "linux-x86_64", "macos-aarch64", "macos-x86_64"])
        self.assertEqual(eorzea_global["download_source"], "github")
        self.assertEqual(eorzea_cn["download_source"], "tos")

    def test_pages_meta_origins_canonical_and_og(self):
        for target, origin in (("global", "https://icexiv.github.io"), ("cn", "https://icexiv.top")):
            with self.subTest(target=target):
                catalog = projects.catalog(self.request, target)
                meta = projects.pages_meta(self.request, catalog, target)
                self.assertEqual(meta["/"]["title"], projects.HOME_TITLE)
                self.assertEqual(meta["/"]["description"], projects.HOME_DESCRIPTION)
                self.assertEqual(meta["/"]["canonical"], f"{origin}/")
                self.assertEqual(meta["/"]["og_url"], f"{origin}/")
                self.assertEqual(meta["/"]["og_image"], f"{origin}/og/index.png")
                self.assertEqual(meta["/"]["active_id"], "index")
                self.assertEqual(meta["/"]["active_index"], 0)
                self.assertNotIn("/projects/index.html", meta)
                # All four product pages have self-referential canonicals (including market)
                for index, key in ((1, "market"), (2, "db"), (3, "craft"), (4, "eorzea")):
                    entry = meta[f"/projects/{key}.html"]
                    self.assertEqual(entry["canonical"], f"{origin}/projects/{key}.html")
                    self.assertEqual(entry["og_url"], f"{origin}/projects/{key}.html")
                    self.assertEqual(entry["og_image"], f"{origin}/og/{key}.png")
                    self.assertEqual(entry["active_id"], key)
                    self.assertEqual(entry["active_index"], index)
                # Share paths follow index -> /, products -> /projects/<id>.html
                share_paths = {card["id"]: card["share_path"] for card in catalog["cards"]}
                self.assertEqual(share_paths, {
                    "index": "/",
                    "market": "/projects/market.html",
                    "db": "/projects/db.html",
                    "craft": "/projects/craft.html",
                    "eorzea": "/projects/eorzea.html",
                })
                self.assertEqual(projects.og_image_alt("IceXIV · FF14 工具集", is_overview=True), "IceXIV · FF14 工具集总览预览卡片")
                self.assertEqual(projects.og_image_alt("icexiv-craft-helper"), "icexiv-craft-helper 产品预览卡片")
                self.assertEqual(projects.og_image_alt("Market"), "icexiv Market 产品预览卡片")
