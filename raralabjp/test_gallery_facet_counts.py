"""Use the shipped script with the rendered inventory and an independent count oracle."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parent
JSC = Path('/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc')
HARNESS = """
const speciesSelect = {options: matrix.species, value: '', addEventListener(_, fn) { this.change = fn; }};
const shapeSelect = {options: matrix.shape, value: '', addEventListener(_, fn) { this.change = fn; }};
const inv = matrix.cards.map(data => ({dataset: data, cloneNode() { return this; }}));
const status = {};
const pager = {};
const grid = {childNodes: inv.slice(0, matrix.pageSize), replaceChildren(...nodes) { this.childNodes = nodes; },
  querySelectorAll() { return this.childNodes; }};
const dict = {'.gallery-filter': {querySelector: () => status}, '#gallery-species': speciesSelect,
  '#gallery-shape': shapeSelect, '.gallery-pager': pager, 'main.gallery-index > .rl-gallery': grid,
  '#gallery-all-items': {content: {querySelectorAll: () => inv}}};
globalThis.document = {querySelector: css => dict[css] || null};
globalThis.window = {addEventListener: (_, fn) => { window.restore = fn; }};
globalThis.location = {pathname: '/gallery/', href: 'https://example.test/gallery/', search: ''};
globalThis.history = {replaceState() {}};
globalThis.URLSearchParams = class { get() { return null; } };
globalThis.URL = class { searchParams = {set() {}, delete() {}}; };
"""
EXERCISE = """
const counts = select => select.options.map(o => Number(o.textContent.match(/（(\\d+)）$/)?.[1]));
const results = [];
for (const s of speciesSelect.options) for (const h of shapeSelect.options) {
  speciesSelect.value = s.value;
  shapeSelect.value = h.value;
  (results.length % 2 ? speciesSelect : shapeSelect).change();
  results.push([s.value, h.value, counts(speciesSelect), counts(shapeSelect), grid.childNodes.length, pager.hidden, status.textContent]);
}
speciesSelect.value = '';
shapeSelect.value = '';
shapeSelect.change();
(typeof print === 'function' ? print : console.log)(JSON.stringify({results, reset: [counts(speciesSelect), counts(shapeSelect), grid.childNodes.length, pager.hidden]}));
"""


class TestLiveFacetCounts(unittest.TestCase):
    def test_counts_and_results_for_every_option_pair(self):
        runtime = shutil.which('node') or (str(JSC) if JSC.is_file() else None)
        if runtime is None:
            self.skipTest('Node.js or macOS JavaScriptCore required')
        page = (ROOT / 'site/gallery/index.html').read_text()
        fields = {
            name: [dict(value=value, textContent=label) for value, label in re.findall(
                r'<option value="([^"]*)">([^<]+)</option>',
                re.search(fr'<select id="gallery-{name}">(.*?)</select>', page, re.S)[1])]
            for name in ('species', 'shape')
        }
        cards = [dict(species=s, shape=h, cushion=c) for s,h,c in re.findall(
            r'data-species="([^"]+)" data-shape="([^"]+)" data-cushion="([01])"', page)]
        initial = page.count('<figure class="rl-item">')
        self.assertGreater(initial, 0)
        self.assertEqual(len(cards), int(re.search(r'すべての石（(\d+)）', page)[1]))
        js = (ROOT / 'assets/js/gallery-filter.js').read_text()
        script = 'const matrix = ' + json.dumps(dict(fields, cards=cards, pageSize=initial)) + ';' + HARNESS + js + EXERCISE
        report = json.loads(subprocess.check_output([runtime, '-e', script], text=True))
        options = {key: [o['value'] for o in value] for key, value in fields.items()}
        def n(s, h):
            return sum((not s or d['species'] == s) and (not h or d['shape'] == h) for d in cards)
        all_species = lambda h: [n(s,h) for s in options['species']]
        all_shapes = lambda s: [n(s,h) for h in options['shape']]
        self.assertEqual(len(report['results']), len(options['species']) * len(options['shape']))
        for s,h,sc,hc,shown,hidden,status in report['results']:
            with self.subTest(species=s, shape=h):
                self.assertEqual(sc, all_species(h))
                self.assertEqual(hc, all_shapes(s))
                self.assertEqual(shown, n(s,h) if s or h else initial)
                self.assertEqual(hidden, bool(s or h))
                self.assertIn('条件に合う石はありません' if not shown else f'{shown}点', status)
        self.assertEqual(report['reset'], [all_species(''), all_shapes(''), initial, False])
        print(f"Checked {len(report['results'])} combinations across {len(cards)} stones, including zero results and reset.")


if __name__ == '__main__':
    unittest.main()
