"""The signed header shares a versioned stylesheet across generated pages."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import build


class SignatureStylesheetTests(unittest.TestCase):
    def test_link_is_shared_and_tracks_css_bytes(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            css = root / "assets/css/site.css"
            css.parent.mkdir(parents=True)
            css.write_bytes(b"body { color: #222 }")
            with patch.object(build, "ROOT", root):
                href = build.site_stylesheet_href()
                for url in ["/", "/gallery/", "/gallery/page-2.html", "/gallery/epoch/", "/news/"]:
                    page = build.render_head(title="Title", description="", canonical=url)
                    self.assertIn(f'href="{href}"', page)
                css.write_bytes(b"body { color: #333 }")
                self.assertNotEqual(href, build.site_stylesheet_href())

    def test_existing_shared_pages_change_the_link_only(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            html = (
                '<link rel="stylesheet" href="/assets/css/site.css?v=old">'
                '<link rel="stylesheet" href="/assets/css/gallery-outline-filter.css">'
                '<header class="site-header site-header--signature"></header>'
                '<main>内容</main>'
            )
            gallery = root / "gallery.html"
            standalone = root / "standalone.html"
            other = html.replace(" site-header--signature", "")
            gallery.write_text(html, encoding="utf-8")
            standalone.write_text(other, encoding="utf-8")
            with patch.object(build, "SITE_ROOT", root), patch.object(
                build, "site_stylesheet_href", return_value="/assets/css/site.css?v=new"
            ):
                self.assertEqual(build.sync_signature_stylesheet_links(), 1)
                self.assertEqual(build.sync_signature_stylesheet_links(), 0)
            self.assertEqual(gallery.read_text(encoding="utf-8"), html.replace("?v=old", "?v=new"))
            self.assertEqual(standalone.read_text(encoding="utf-8"), other)
