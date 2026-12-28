#!/usr/bin/env python3
"""Generate 1200x630 Open Graph PNG cards for each product using headless Chromium."""

import base64
import html
import mimetypes
import shutil
import subprocess
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "static" / "og"

CARD_SPECS = {
    "market": {
        "title": "Market",
        "title_size": 46,
        "screenshot": "content/assets/market-screenshot-hidpi.png",
        "object_position": "left top",
        "highlights": ["跨服挂单与成交分布", "NPC 参考价线", "配方成本估算"],
    },
    "db": {
        "title": "DB",
        "title_size": 46,
        "screenshot": "content/assets/db-catalog.webp",
        "object_position": "left top",
        "highlights": ["51,200+ 物品", "交互任务星图", "WebGPU 三维试穿"],
    },
    "craft": {
        "title": "icexiv-craft-helper",
        "title_size": 34,
        "screenshot": "content/assets/craft-live.webp",
        "object_position": "left top",
        "highlights": ["纯外置零注入", "959 KB 离线 RL 模型", "游戏内轻浮层"],
    },
    "eorzea": {
        "title": "Eorzea",
        "title_size": 46,
        "screenshot": "content/assets/eorzea-screenshot-skeleton-hidpi.png",
        "object_position": "left top",
        "highlights": ["Rust 跨平台启动器", "多账号管理", "Dalamud 插件框架"],
    },
}

ICON_FILES = {
    "market": "static/logos/market.png",
    "db": "static/logos/db.png",
    "craft": "static/logos/craft.svg",
    "eorzea": "static/logos/eorzea.png",
}


def data_uri(path: Path) -> str:
    mime, _ = mimetypes.guess_type(path.name)
    if path.suffix == ".svg":
        mime = "image/svg+xml"
    elif path.suffix == ".webp":
        mime = "image/webp"
    elif not mime:
        mime = "application/octet-stream"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def render_html(project: dict, spec: dict, brand_logo_uri: str, icon_uri: str, screenshot_uri: str) -> str:
    title = html.escape(spec["title"])
    description = html.escape(project["description"])
    repo_name = html.escape(project["repo_name"])
    badge_html = ""
    if project.get("badge"):
        badge_cls = html.escape(project.get("badge_class", "experimental"))
        badge_html = f'<span class="badge {badge_cls}">{html.escape(project["badge"])}</span>'

    chips_html = "".join(
        f'<span class="chip">{html.escape(item)}</span>'
        for item in spec["highlights"]
    )

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1200px;
    height: 630px;
    overflow: hidden;
    background: #ffffff;
    color: #171b22;
    font-family: "HarmonyOS Sans SC", "HarmonyOS Sans", "Noto Sans CJK SC", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    -webkit-font-smoothing: antialiased;
  }}
  .card {{
    display: grid;
    grid-template-columns: 536px 664px;
    width: 1200px;
    height: 630px;
    background: #ffffff;
  }}
  .copy {{
    display: flex;
    flex-direction: column;
    padding: 48px 42px 42px 54px;
    background: #ffffff;
    border-right: 1px solid #eef0f3;
  }}
  .brand {{
    display: flex;
    align-items: center;
    gap: 10px;
  }}
  .brand img {{
    width: 26px;
    height: 26px;
    display: block;
  }}
  .brand-name {{
    font-size: 19px;
    font-weight: 600;
    color: #171b22;
    letter-spacing: -0.02em;
  }}
  .brand-sep {{
    color: #c3cdd6;
    font-size: 17px;
  }}
  .brand-sub {{
    font-size: 16px;
    color: #737b87;
    font-weight: 400;
  }}
  .main {{
    margin-top: auto;
    margin-bottom: auto;
    padding-top: 8px;
  }}
  .product-head {{
    display: flex;
    align-items: center;
    gap: 16px;
    margin-bottom: 22px;
  }}
  .product-icon {{
    width: 56px;
    height: 56px;
    flex: none;
    display: block;
    object-fit: contain;
  }}
  .title-wrap {{
    display: flex;
    align-items: center;
    gap: 12px;
    min-width: 0;
  }}
  h1 {{
    font-size: {spec["title_size"]}px;
    font-weight: 600;
    line-height: 1.15;
    letter-spacing: -0.03em;
    color: #171b22;
    white-space: nowrap;
  }}
  .badge {{
    display: inline-block;
    font-size: 14px;
    font-weight: 500;
    line-height: 1.4;
    padding: 3px 9px;
    border-radius: 5px;
    white-space: nowrap;
  }}
  .badge.experimental {{
    color: #88682f;
    background: #f6f1e7;
  }}
  .desc {{
    font-size: 19px;
    line-height: 1.72;
    color: #555f6d;
    margin-bottom: 28px;
  }}
  .chips {{
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
  }}
  .chip {{
    display: inline-flex;
    align-items: center;
    padding: 7px 13px;
    border: 1px solid #e4e8ec;
    border-radius: 7px;
    background: #f5f7f9;
    color: #38434f;
    font-size: 14px;
    line-height: 1.3;
    font-weight: 500;
  }}
  .meta {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-top: 20px;
    border-top: 1px solid #eef0f3;
    color: #818995;
    font-size: 14px;
    line-height: 1.4;
  }}
  .meta-repo {{
    font-family: "JetBrains Mono", ui-monospace, SFMono-Regular, Consolas, monospace;
    font-size: 13.5px;
    color: #66717d;
  }}
  .stage {{
    position: relative;
    overflow: hidden;
    background-color: #f7f9fb;
    background-image: radial-gradient(circle, #d4dbe3 1.1px, transparent 1.15px);
    background-size: 18px 18px;
    padding: 40px 0 40px 40px;
    display: flex;
    align-items: center;
  }}
  .screen {{
    width: 644px;
    height: 550px;
    border: 1px solid #dce2e8;
    border-right: 0;
    border-radius: 12px 0 0 12px;
    overflow: hidden;
    background: #ffffff;
    box-shadow: 0 2px 0 #e4e9ed, 0 22px 44px -22px rgba(38, 54, 70, 0.28);
  }}
  .screen img {{
    width: 100%;
    height: 100%;
    display: block;
    object-fit: cover;
    object-position: {spec["object_position"]};
  }}
</style>
</head>
<body>
  <div class="card">
    <div class="copy">
      <div class="brand">
        <img src="{brand_logo_uri}" alt="">
        <span class="brand-name">icexiv</span>
        <span class="brand-sep">·</span>
        <span class="brand-sub">FF14 工具集</span>
      </div>
      <div class="main">
        <div class="product-head">
          <img class="product-icon" src="{icon_uri}" alt="">
          <div class="title-wrap">
            <h1>{title}</h1>
            {badge_html}
          </div>
        </div>
        <p class="desc">{description}</p>
        <div class="chips">{chips_html}</div>
      </div>
      <div class="meta">
        <span class="meta-repo">github.com/icexiv/{repo_name}</span>
        <span>icexiv.top</span>
      </div>
    </div>
    <div class="stage">
      <div class="screen">
        <img src="{screenshot_uri}" alt="">
      </div>
    </div>
  </div>
</body>
</html>
"""


def find_browser() -> str:
    for name in ("chromium", "google-chrome", "google-chrome-stable"):
        found = shutil.which(name)
        if found:
            return found
    raise RuntimeError("No Chromium/Chrome binary found in PATH")


def main() -> None:
    browser = find_browser()
    projects_data = tomllib.loads((ROOT / "data" / "projects.toml").read_text())["projects"]
    brand_logo_uri = data_uri(ROOT / "static" / "logo.svg")
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="icexiv-og-") as tmpdir:
        tmp = Path(tmpdir)
        for project in projects_data:
            key = project["id"]
            spec = CARD_SPECS[key]
            icon_uri = data_uri(ROOT / ICON_FILES[key])
            screenshot_uri = data_uri(ROOT / spec["screenshot"])
            html_file = tmp / f"{key}.html"
            out_file = OUT_DIR / f"{key}.png"
            html_file.write_text(
                render_html(project, spec, brand_logo_uri, icon_uri, screenshot_uri),
                encoding="utf-8",
            )
            subprocess.run(
                [
                    browser,
                    "--headless=new",
                    "--no-sandbox",
                    "--disable-gpu",
                    "--hide-scrollbars",
                    "--force-device-scale-factor=1",
                    "--window-size=1200,630",
                    "--virtual-time-budget=2000",
                    f"--screenshot={out_file}",
                    html_file.as_uri(),
                ],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            print(f"Generated {out_file.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
