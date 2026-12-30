import hashlib
import io
from pathlib import Path
import tempfile
import unittest
from PIL import Image
import note_feed
import tools_update_journal

BASE_URL='https://note.com/awaifacets/n/'
IMAGE_URL='https://assets.st-note.com/production/uploads/images/fixture.jpeg'
IMAGE=io.BytesIO()
Image.new('RGB',(800,419),'white').save(IMAGE,format='PNG')
PNG=IMAGE.getvalue()
def feed(rows):
    items=''.join(f'<item><title>{k}</title><link>{BASE_URL}{k}</link><pubDate>{date}</pubDate><media:thumbnail>{IMAGE_URL}</media:thumbnail></item>' for k,date in rows)
    return f'<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/"><channel><link>https://note.com/awaifacets</link>{items}</channel></rss>'.encode()
OLD=[('nold1','Sun, 06 Dec 2026 20:01:09 +0900'),('nold2','Sun, 22 Nov 2026 21:27:44 +0900'),('nold3','Mon, 02 Nov 2026 20:35:44 +0900')]
NEW=('nnew','Mon, 28 Dec 2026 16:49:24 +0900')
STALE=('nstale','Fri, 30 Oct 2026 20:00:00 +0900')
def fetch(rows):
    return lambda url,*args: feed(rows) if url==note_feed.FEED else PNG
def hashes(root):
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file() and '_work' not in p.parts}

class JournalTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/'target'
        self.src=Path(self.tmp.name)/'seed'
        seed,_=note_feed.refresh(self.src, fetcher=fetch(OLD))
        data,_=note_feed.transfer(self.src,self.root,None,True,seed['generation'])
        self.page=self.root/'site/index.html'
        self.page.write_text('Current Works\n<!-- note-feed:start -->\n'+note_feed.render(data,root=self.root)+'\n<!-- note-feed:end -->\nNews')
    def test_new_duplicate_repeat(self):
        first=tools_update_journal.prepare(self.root,BASE_URL+NEW[0],fetcher=fetch([NEW,NEW,*OLD]))
        self.assertEqual(first['state'],'prepared')
        data=note_feed.load(self.root)
        self.assertEqual([r['id'] for r in data['articles']], [NEW[0],OLD[0][0],OLD[1][0]])
        self.assertEqual(self.page.read_text().count(BASE_URL+NEW[0]),1)
        self.assertTrue(self.page.read_text().startswith('Current Works\n'))
        self.assertTrue(self.page.read_text().endswith('\nNews'))
        self.assertIn('aspect-ratio:800/419',self.page.read_text())
        before=hashes(self.root)
        second=tools_update_journal.prepare(self.root,BASE_URL+NEW[0],fetcher=lambda *a:self.fail('already listed should not fetch'))
        self.assertEqual(second['state'],'already-listed')
        self.assertEqual(second['writes'],[])
        self.assertEqual(before,hashes(self.root))
    def test_not_yet_in_feed(self):
        before=hashes(self.root)
        r=tools_update_journal.prepare(self.root,BASE_URL+NEW[0],fetcher=fetch(OLD))
        self.assertEqual(r['state'],'retry')
        self.assertEqual(before,hashes(self.root))
    def test_old_article_is_not_new(self):
        before=hashes(self.root)
        r=tools_update_journal.prepare(self.root,BASE_URL+STALE[0],fetcher=fetch([OLD[1],OLD[2],STALE]))
        self.assertEqual(r['state'],'retry')
        self.assertEqual(before,hashes(self.root))
    def test_fetch_failure(self):
        before=hashes(self.root)
        def bad(*a):raise OSError('test')
        r=tools_update_journal.prepare(self.root,BASE_URL+NEW[0],fetcher=bad)
        self.assertEqual(r['state'],'retry')
        self.assertEqual(before,hashes(self.root))
    def test_wrong_baseline(self):
        self.page.write_text(self.page.read_text().replace('nold1','other'))
        before=hashes(self.root)
        with self.assertRaises(note_feed.Invalid):
            tools_update_journal.prepare(self.root,BASE_URL+NEW[0],fetcher=fetch([NEW,*OLD]))
        self.assertEqual(before,hashes(self.root))
if __name__=='__main__': unittest.main()
