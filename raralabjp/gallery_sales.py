"""Render Square-backed purchase information without requesting it from the browser."""
import html
import json
import re
from urllib.parse import urlsplit


UNKNOWN = "unknown"
SQUARE_HOST = "shop.awaifacets.com"
# Some verified legacy storefront permalinks use a numeric ID. This is not a
# Catalog API identifier: resolve it to a modern ID before any future API sync.
SQUARE_ITEM_ID = re.compile(r"(?:[A-Z0-9]{20,32}|[0-9]{1,8})")
TOP_SHOP_LINK_SLUGS = {
    "winza-sapphire-0110ct-mirage",
    "pink-tourmaline-0856ct-tessellation-13-f",
}
SKU = re.compile(r"[A-Z0-9-]{4,32}")
LINK_TEXT = {"available": "ショップで見る →", UNKNOWN: "ショップで見る →"}
DESCRIPTION = {
    "sold_out": "写真、制作過程、スペックを掲載しています。販売済みの作品です。",
    UNKNOWN: "写真、制作過程、スペックを掲載しています。",
    "linked": "写真、制作過程、スペック、Squareで販売状況を確認できるリンクを掲載しています。",
}
LEGACY_DESCRIPTION = "写真、制作過程、スペック、購入ページへのリンクを掲載しています。"


def square_item_id(url):
    try:
        p = urlsplit(url)
        parts = p.path.strip("/").split("/")
        if p.scheme == "https" and p.netloc == SQUARE_HOST and len(parts) == 3 and parts[0] == "product":
            return parts[2] if SQUARE_ITEM_ID.fullmatch(parts[2]) else None
    except ValueError:
        pass
    return None


def load_statuses(path):
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or set(data) != {"version", "by_sku"} or data["version"] != 1:
        raise ValueError("Unexpected Gallery sales data format")
    statuses = data["by_sku"]
    if not isinstance(statuses, dict):
        raise ValueError("Unexpected Gallery sales SKU map")
    ids = set()
    for sku, row in statuses.items():
        if (not SKU.fullmatch(sku) or not isinstance(row, dict)
                or set(row) != {"status", "square_item_id"}
                or row["status"] not in ("sold_out", "available")
                or not SQUARE_ITEM_ID.fullmatch(row["square_item_id"])
                or row["square_item_id"] in ids):
            raise ValueError(f"Invalid sales record for SKU {sku}")
        ids.add(row["square_item_id"])
    return statuses


def sku_for(item, statuses):
    sku = (item.get("product_id") or "").strip().upper()
    if sku:
        return sku
    # Legacy Gallery records sometimes have only the verified storefront ID.
    # An explicit, conflicting SKU is never overridden by the ID.
    item_id = square_item_id((item.get("shop_url") or "").strip())
    return next((key for key, row in statuses.items() if row["square_item_id"] == item_id), "")


def status_for(item, statuses):
    url = (item.get("shop_url") or "").strip()
    row = statuses.get(sku_for(item, statuses))
    return row["status"] if row and square_item_id(url) == row["square_item_id"] else UNKNOWN


def display_description(item, status):
    if status == "sold_out":
        return DESCRIPTION["sold_out"]
    return DESCRIPTION["linked" if item.get("shop_url") else UNKNOWN]


def render_purchase(item, status, *, top=False):
    url = (item.get("shop_url") or "").strip()
    if status == "sold_out":
        if top:
            return ""
        return '<section class="cta-block"><p class="cta-sale-status" data-sale-status="sold_out">SOLD OUT</p></section>'
    if not url:
        return ""
    classes = "cta-block cta-block--top" if top else "cta-block"
    return (f'<section class="{classes}">\n'
            f'  <a href="{html.escape(url, quote=True)}" class="cta-link" target="_blank" '
            f'rel="noopener">{LINK_TEXT[status]}</a>\n</section>')
