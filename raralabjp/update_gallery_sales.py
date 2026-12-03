#!/usr/bin/env python3
"""Scopedly render purchase blocks in existing static Gallery pages."""
import argparse
import html
import json
from pathlib import Path
import re
from gallery_sales import (LEGACY_DESCRIPTION, DESCRIPTION, display_description,
                           load_statuses, render_purchase, sku_for, square_item_id, status_for,
                           TOP_SHOP_LINK_SLUGS)

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "assets/data"
SECTION = re.compile(r'<section class="cta-block(?P<top> cta-block--top)?">\s*'
                     r'(?:<a href="(?P<url>[^"]+)" class="cta-link" target="_blank" rel="noopener">'
                     r'(?:商品を見る|Squareで販売状況を見る|ショップで見る) →</a>|'
                     r'<p class="cta-sale-status" data-sale-status="sold_out">SOLD OUT</p>)'
                     r'\s*</section>')
META_COPY = re.compile("|".join(re.escape(text) for text in
                                sorted({LEGACY_DESCRIPTION, *DESCRIPTION.values()}, key=len, reverse=True)))


def update_html(original, item, status):
    expected_url = (item.get("shop_url") or "").strip()
    matches = list(SECTION.finditer(original))
    if not expected_url:
        if matches:
            raise ValueError("Unexpected purchase section for item with no shop URL")
        return original
    if sum(not m["top"] for m in matches) != 1 or sum(bool(m["top"]) for m in matches) > 1:
        raise ValueError("Unexpected purchase section count")
    for m in matches:
        if m["url"] and html.unescape(m["url"]) != expected_url:
            if not square_item_id(expected_url) or square_item_id(html.unescape(m["url"])) != square_item_id(expected_url):
                raise ValueError("Page/shop product mismatch")
    def replace(match):
        current = match["url"]
        return render_purchase(
            {**item, "shop_url": html.unescape(current)} if current else item,
            status, top=bool(match["top"]))
    changed = SECTION.sub(replace, original)
    if status == "sold_out" and any(m["top"] for m in matches):
        changed = changed.replace('class="hero hero--top-shop"', 'class="hero"', 1)
    if status != "sold_out" and item.get("slug") in TOP_SHOP_LINK_SLUGS and not any(m["top"] for m in matches):
        # Restore the existing upper link trial only when a formerly sold page
        # is explicitly rolled back (e.g. confirmed cancellation/restock).
        if not any(m["url"] is None for m in matches):
            raise ValueError("Expected upper purchase slot is missing")
        hero = re.compile(r'(<section class="hero")(>.*?</section>)', re.S)
        changed, count = hero.subn(lambda m: '<section class="hero hero--top-shop"'
                                   + m[2] + "\n  " + render_purchase(item, status, top=True),
                                   changed, count=1)
        if count != 1:
            raise ValueError("Cannot restore upper purchase slot")
    # These phrases are written only inside the head description / OG / Twitter tags.
    head, boundary, body = changed.partition("</head>")
    if boundary:
        head = META_COPY.sub(lambda _m: display_description(item, status), head)
        changed = head + boundary + body
    return changed


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--all", action="store_true", help="Render all Gallery products")
    cli.add_argument("--sku", action="append", help="Exact SKU, repeatable")
    cli.add_argument("--apply", action="store_true", help="Write after all selected pages pass validation")
    args = cli.parse_args()
    if bool(args.all) == bool(args.sku):
        cli.error("Choose --all or one or more --sku values")
    items = json.loads((DATA / "items.json").read_text(encoding="utf-8"))
    statuses = load_statuses(DATA / "gallery_sales.json")
    matched = {sku: 0 for sku in args.sku or []}
    changes = {}
    seen_statuses = {sku: 0 for sku in statuses}
    for item in items:
        sku = sku_for(item, statuses)
        if not args.all and sku not in matched:
            continue
        if sku in matched:
            matched[sku] += 1
        status = status_for(item, statuses)
        if sku in statuses:
            seen_statuses[sku] += 1
            if status != statuses[sku]["status"]:
                raise ValueError(f"Square product ID mismatch for {sku}; refresh evidence")
        path = ROOT / "site/gallery" / item["slug"] / "index.html"
        original = path.read_text(encoding="utf-8")
        try:
            new = update_html(original, item, status)
        except ValueError as exc:
            raise ValueError(f"{item['slug']}: {exc}") from exc
        if new != original:
            changes[path] = new
            print(sku, item["slug"], status)
    if any(count != 1 for count in matched.values()):
        raise ValueError(f"Some requested SKUs are missing or repeated: {matched}")
    if args.all and any(count != 1 for count in seen_statuses.values()):
        raise ValueError(f"Sales records must map to one Gallery item: {seen_statuses}")
    if args.apply:
        for path, rendered in changes.items():
            path.write_text(rendered, encoding="utf-8")
    print(f"{len(changes)} pages {'written' if args.apply else 'would change'}")


if __name__ == "__main__":
    main()
