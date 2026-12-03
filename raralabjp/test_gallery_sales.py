import unittest
from gallery_sales import display_description, render_purchase, status_for
from update_gallery_sales import update_html

URL = "https://shop.awaifacets.com/product/demantoid/ABCDEFGHIJKLMNOPQRSTUVWX"
DATA = {"TEST00": {"status":"sold_out", "square_item_id":"ABCDEFGHIJKLMNOPQRSTUVWX"}}
ITEM = {"product_id":"TEST00","shop_url":URL,"slug":"a-demo"}
SOURCE = ('<head><meta name="description" content="写真、制作過程、スペック、購入ページへのリンクを掲載しています。"></head>'
          '<main><section class="hero"><img src="/real.webp"></section>'
          '<iframe src="https://video.example/embed"></iframe>'
          + render_purchase(ITEM, "available") + '</main>')


class GallerySaleTest(unittest.TestCase):
    def test_confirmed_sold_has_no_link(self):
        self.assertEqual(status_for(ITEM, DATA), "sold_out")
        result = update_html(SOURCE, ITEM, "sold_out")
        self.assertIn("SOLD OUT", result)
        self.assertNotIn(URL, result)
        self.assertIn('src="/real.webp"', result)
        self.assertIn('src="https://video.example/embed"', result)
        self.assertIn(display_description(ITEM, "sold_out"), result)
        self.assertEqual(update_html(result, ITEM, "sold_out"), result)

    def test_unknown_retains_the_exact_link(self):
        result = update_html(SOURCE, ITEM, "unknown")
        self.assertIn("ショップで見る", result)
        self.assertIn(URL, result)
        self.assertNotIn("SOLD OUT", result)
        self.assertEqual(update_html(result, ITEM, "unknown"), result)

    def test_future_sale_reversal(self):
        result = update_html(update_html(SOURCE, ITEM, "sold_out"), ITEM, "available")
        self.assertIn(URL, result)
        self.assertIn("ショップで見る", result)
        self.assertNotIn("SOLD OUT", result)

    def test_conflicting_identity_and_missing_url_are_not_sold(self):
        self.assertEqual(status_for({**ITEM, "product_id":"OTHER00"}, DATA), "unknown")
        self.assertEqual(status_for({**ITEM, "shop_url":URL[:-1]+"Z"}, DATA), "unknown")
        self.assertEqual(status_for({**ITEM, "shop_url":""}, DATA), "unknown")
        self.assertEqual(render_purchase({}, "unknown"), "")

    def test_legacy_numeric_identity_needs_registered_match(self):
        item = {"product_id":"", "shop_url":"https://shop.awaifacets.com/product/sapphire/119"}
        self.assertEqual(status_for(item, {"HIST000":{"status":"sold_out","square_item_id":"119"}}), "sold_out")
        self.assertEqual(status_for(item, {"HIST000":{"status":"sold_out","square_item_id":"109"}}), "unknown")
        self.assertEqual(status_for({**item,"shop_url":"https://other.example/product/sapphire/119"},
                                    {"HIST000":{"status":"sold_out","square_item_id":"119"}}), "unknown")

    def test_upper_trial_link_removed_and_restored(self):
        item = {**ITEM, "slug":"winza-sapphire-0110ct-mirage"}
        hero = '<section class="hero hero--top-shop"><img src="/real.webp"></section>'
        page = hero + render_purchase(item, "available", top=True) + render_purchase(item, "available")
        sold = update_html(page, item, "sold_out")
        self.assertEqual(sold.count("SOLD OUT"), 1)
        self.assertNotIn(URL, sold)
        self.assertNotIn("hero--top-shop", sold)
        restored = update_html(sold, item, "unknown")
        self.assertIn("hero--top-shop", restored)
        self.assertEqual(restored.count(URL), 2)

    def test_scope_mismatch_refused(self):
        with self.assertRaises(ValueError):
            update_html(SOURCE, {**ITEM, "shop_url":URL[:-1]+"Z"}, "sold_out")


if __name__ == "__main__":
    unittest.main()
