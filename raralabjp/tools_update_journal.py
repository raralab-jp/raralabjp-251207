"""Prepare an isolated Journal-only candidate after confirmed new public note article.
No Git, network publishing, or whole-site build. Run from a clean public-base checkout.
"""
import argparse
import json
from pathlib import Path
import tempfile
from datetime import datetime

import note_feed

def prepare(root, expected_url, *, fetcher=note_feed.fetch):
    root = Path(root).resolve()
    expected_url = note_feed.url_ok(expected_url)
    page_path = root/'site/index.html'
    page = page_path.read_text(encoding='utf-8')
    base_path = root/'assets/note/current.json'
    mirror_path = root/'site/assets/note/current.json'
    # Do not fall back silently for a publication baseline.
    base = note_feed.validate_snapshot(base_path.parent, json.loads(base_path.read_bytes()))
    mirror = note_feed.validate_snapshot(mirror_path.parent, json.loads(mirror_path.read_bytes()))
    if base != mirror or page != note_feed.insert_section(page, base, root=root):
        raise note_feed.Invalid('Published snapshot, mirror and Journal disagree; reconcile before preparing')
    baseline = base['generation']
    if expected_url in {r['url'] for r in base['articles']}:
        return {'state':'already-listed','generation':baseline,'writes':[]}
    with tempfile.TemporaryDirectory(prefix='journal-fetch-') as td:
        src = Path(td)
        # refresh() requires a new successful fetch, never fallback to a stale target.
        data, status = note_feed.refresh(src, fetcher=fetcher)
        receipt_path = src/'_work/note/status.json'
        receipt = json.loads(receipt_path.read_bytes()) if receipt_path.exists() else {}
        if not data or receipt.get('state') != 'success' or receipt.get('generation') != data['generation']:
            return {'state':'retry','reason':'RSS or thumbnail refresh failed; keep current Journal','generation':baseline,'writes':[]}
        records = data['articles']
        if expected_url not in {r['url'] for r in records}:
            return {'state':'retry','reason':'Expected newly public article not in latest three RSS records; keep current Journal','generation':baseline,'writes':[]}
        expected = next(r for r in records if r['url'] == expected_url)
        key = lambda r: (datetime.fromisoformat(r['published']).timestamp(), r['url'])
        if key(expected) <= max(map(key, base['articles'])) or len(records) < len(base['articles']):
            return {'state':'retry','reason':'Not newer than published Journal or feed incomplete; keep current Journal','generation':baseline,'writes':[]}
        desired = note_feed.insert_section(page, data, root=src)
        # Preflight the allowed subset and all target immutable image paths.
        for prefix in ('assets/note','site/assets/note'):
            for row in records:
                if row['image']:
                    path = root/prefix/row['image']
                    if path.exists() and (path.is_symlink() or note_feed.digest(path.read_bytes()) != row['image_sha256']):
                        raise note_feed.Invalid('Existing immutable target image differs')
        # Avoid overwriting an unrelated concurrent modification.
        if page_path.read_text(encoding='utf-8') != page or json.loads(base_path.read_bytes()) != base or json.loads(mirror_path.read_bytes()) != mirror:
            raise note_feed.Invalid('Candidate baseline changed; start from current published base again')
        data, writes = note_feed.transfer(src, root, baseline, use_candidate=True, candidate_generation=data['generation'])
        if desired != page:
            note_feed.atomic(page_path, desired.encode('utf-8'))
            writes.append('site/index.html')
        return {'state':'prepared','generation':data['generation'],'previous_generation':baseline,'writes':writes}

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root', required=True, type=Path, help='raralabjp directory in isolated clean public-base checkout')
    ap.add_argument('--expected-url', required=True, help='new note article URL verified as generally public')
    args = ap.parse_args()
    try:
        result = prepare(args.root, args.expected_url)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({'state':'blocked','reason':str(exc)}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 3 if result['state'] == 'retry' else 0

if __name__ == '__main__':
    raise SystemExit(main())
