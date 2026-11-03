#!/usr/bin/env python3
"""Discover portal.* labels on running containers and render a static dashboard.

Usage: python3 portal/render-portal.py  →  writes portal/index.html
Self-registration: any container with portal.tile=true appears automatically.
No central list to maintain (see PRINCIPLES.md §4).
"""
import html
import json
import subprocess
from collections import defaultdict
from pathlib import Path

OUT = Path(__file__).parent / "index.html"


def running_containers():
    ids = subprocess.run(
        ["docker", "ps", "-q"], capture_output=True, text=True, check=True
    ).stdout.split()
    if not ids:
        return []
    out = subprocess.run(
        ["docker", "inspect", *ids], capture_output=True, text=True, check=True
    ).stdout
    return json.loads(out)


def tiles():
    result = []
    for c in running_containers():
        labels = c.get("Config", {}).get("Labels") or {}
        if labels.get("portal.tile") != "true":
            continue
        result.append({
            "title": labels.get("portal.title", "Untitled"),
            "description": labels.get("portal.description", ""),
            "section": labels.get("portal.section", "apps"),
            "url": labels.get("portal.url", "#"),
        })
    return result


def render(tile_list):
    sections = defaultdict(list)
    for t in tile_list:
        sections[t["section"]].append(t)
    parts = ["<!doctype html><meta charset='utf-8'><title>homelab portal</title>",
             "<style>body{font-family:system-ui;margin:2rem;background:#0f172a;color:#e2e8f0}"
             "h1{font-weight:600}h2{margin-top:2rem;text-transform:capitalize}"
             ".grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:1rem}"
             "a.card{display:block;padding:1rem;border:1px solid #334155;border-radius:12px;"
             "text-decoration:none;color:inherit;background:#1e293b}a.card:hover{border-color:#38bdf8}"
             ".card b{font-size:1.05rem}.card p{margin:.4rem 0 0;color:#94a3b8;font-size:.85rem}</style>",
             "<h1>homelab portal</h1>"]
    for section in sorted(sections):
        parts.append(f"<h2>{html.escape(section)}</h2><div class='grid'>")
        for t in sorted(sections[section], key=lambda x: x["title"]):
            parts.append(
                f"<a class='card' href='{html.escape(t['url'])}'><b>{html.escape(t['title'])}</b>"
                f"<p>{html.escape(t['description'])}</p></a>"
            )
        parts.append("</div>")
    if not tile_list:
        parts.append("<p>No portal.tile=true containers running.</p>")
    return "\n".join(parts)


if __name__ == "__main__":
    tile_list = tiles()
    page = render(tile_list)
    OUT.write_text(page, encoding="utf-8")
    print(f"Wrote {OUT} ({len(tile_list)} tiles)")
