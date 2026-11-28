"""Store browsing shapes are based on the face-up outline, not the cut name."""
import html
import json
from collections import Counter
from pathlib import Path

# Cushion and cut-corner controls will be introduced together.
SHOW_CUSHION_FILTER = False

SHAPES = {
    "round": "丸",
    "oval": "オーバル",
    "triangle": "三角形",
    "quadrilateral": "四角形",
    "pentagon": "五角形",
    "hexagon": "六角形",
    "heptagon": "七角形",
    "octagon": "八角形",
    "polygon": "その他の多角形",
}


def load_shapes(path=None):
    path = path or (Path(__file__).resolve().parent / "assets/data/gallery_shapes.json")
    entries = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(entries, dict) or any(
        not isinstance(slug, str) or not slug or not isinstance(entry, dict)
        or entry.get("shape") not in SHAPES or not isinstance(entry.get("cushion", False), bool)
        or ("detail" in entry and (not isinstance(entry["detail"], str) or not entry["detail"]))
        or set(entry) - {"shape", "cushion", "detail"}
        for slug, entry in entries.items()
    ):
        raise ValueError("Invalid gallery outline classification")
    return entries


def shape_control(keys, has_cushion):
    counts = Counter(keys)
    options = "".join(
        f'<option value="{key}">{html.escape(label)}（{counts[key]}）</option>'
        for key, label in SHAPES.items() if counts[key]
    )
    if not options:
        return ""
    return (
        '<div class="gallery-filter-field"><label for="gallery-shape">形で絞り込む</label>\n'
        '<select id="gallery-shape"><option value="">すべての形</option>'
        f'{options}</select></div>\n'
        + ('<label class="gallery-filter-cushion"><input type="checkbox" id="gallery-cushion"> クッションのみ</label>\n'
           if SHOW_CUSHION_FILTER and has_cushion else '')
    )
