import copy
import importlib.util
import json
import subprocess
import sys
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
        self.request = {
            "version": 2, "event": "before_template", "root": str(ROOT),
            "data": {"projects": metadata, "other": {"preserved": True},
                     "deployment": tomllib.loads((ROOT / "data/deployment.toml").read_text())},
            "files": {},
            "pages": [{"route": {"path": item["page"], "url": f"/projects/{item['id']}.html"},
                       "title": item["id"].title(), "attrs": {"template": "project"},
                       "html": f"<p>{item['id']} body</p>"} for item in metadata["projects"]],
        }

    def test_catalog_joins_compiled_bodies_and_metadata(self):
        result = projects.respond(self.request)["data"]
        self.assertEqual(result["other"], {"preserved": True})
        catalog = result["catalog"]
        self.assertEqual(catalog["count"], 4)
        self.assertEqual(catalog["max"], 3)
        for card, nav, panel in zip(catalog["cards"], catalog["navigation"], catalog["panels"]):
            self.assertEqual(card["id"], nav["id"])
            self.assertEqual(card["panel_id"], panel["panel_id"])
            self.assertIn(f"{card['id']} body", panel["html"])
        self.assertEqual(sum(card["active"] for card in catalog["cards"]), 1)
        self.assertEqual(set(result["revisions"]), {"style.css", "projects.js", "downloads.js"})

    def test_project_count_is_not_hardcoded(self):
        self.request["data"]["projects"]["projects"].pop()
        result = projects.catalog(self.request)
        self.assertEqual(result["count"], 3)
        self.assertEqual(result["max"], 2)

    def test_embedded_native_image_and_link_paths(self):
        body = '<img src="../assets/test.png"><a href="db.html">DB</a><a href="#cli">CLI</a>'
        result = projects.embedded_html(body, "/projects/eorzea.html")
        self.assertIn('src="/assets/test.png"', result)
        self.assertIn('href="/projects/db.html"', result)
        self.assertIn('href="#cli"', result)

    def test_rejects_missing_page_and_duplicate_id(self):
        missing = copy.deepcopy(self.request)
        missing["pages"].pop()
        with self.assertRaisesRegex(ValueError, "missing project page"):
            projects.catalog(missing)
        self.request["data"]["projects"]["projects"][1]["id"] = "market"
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
        self.assertEqual(responses[1]["data"]["catalog"]["count"], 4)

    def test_download_metadata_resolves_per_project_and_target(self):
        global_cards = projects.catalog(self.request, "global")["cards"]
        domestic_cards = projects.catalog(self.request, "cn")["cards"]
        craft_global = next(card for card in global_cards if card["id"] == "craft")
        craft_cn = next(card for card in domestic_cards if card["id"] == "craft")
        eorzea_global = next(card for card in global_cards if card["id"] == "eorzea")
        eorzea_cn = next(card for card in domestic_cards if card["id"] == "eorzea")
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
                self.assertEqual(meta["/"]["canonical"], f"{origin}/")
                self.assertEqual(meta["/"]["og_url"], f"{origin}/")
                self.assertEqual(meta["/"]["og_image"], f"{origin}/og/market.png")
                self.assertEqual(meta["/"]["active_id"], "market")
                self.assertEqual(meta["/"]["active_index"], 0)
                # /projects/market.html deduplicates canonical to /
                market = meta["/projects/market.html"]
                self.assertEqual(market["canonical"], f"{origin}/")
                self.assertEqual(market["og_url"], f"{origin}/projects/market.html")
                self.assertEqual(market["og_image"], f"{origin}/og/market.png")
                self.assertEqual(market["active_id"], "market")
                # Remaining product pages have self-referential canonicals
                for index, key in ((1, "db"), (2, "craft"), (3, "eorzea")):
                    entry = meta[f"/projects/{key}.html"]
                    self.assertEqual(entry["canonical"], f"{origin}/projects/{key}.html")
                    self.assertEqual(entry["og_url"], f"{origin}/projects/{key}.html")
                    self.assertEqual(entry["og_image"], f"{origin}/og/{key}.png")
                    self.assertEqual(entry["active_id"], key)
                    self.assertEqual(entry["active_index"], index)
                # Share paths follow market -> /, others -> /projects/<id>.html
                share_paths = {card["id"]: card["share_path"] for card in catalog["cards"]}
                self.assertEqual(share_paths, {
                    "market": "/",
                    "db": "/projects/db.html",
                    "craft": "/projects/craft.html",
                    "eorzea": "/projects/eorzea.html",
                })
                self.assertEqual(projects.og_image_alt("icexiv-craft-helper"), "icexiv-craft-helper 产品预览卡片")
                self.assertEqual(projects.og_image_alt("Market"), "icexiv Market 产品预览卡片")
