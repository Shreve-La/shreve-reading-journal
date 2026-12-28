import copy
import json
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from sync_books import isbn_key, parse_source, synchronize

ROOT=Path(__file__).resolve().parents[1]
source=json.loads((ROOT/'tests/initial-snapshot.json').read_text())
corrections=json.loads((ROOT/'tests/baseline-corrections.json').read_text())
manifest=json.loads((ROOT/'tests/baseline-manifest.json').read_text())
history={'schema':1,'records':manifest['reads']}
metadata=manifest['editions']

class SyncTests(unittest.TestCase):
    def test_isbn_normalization(self):
        self.assertEqual(isbn_key('1400077303'),'9781400077304')
        self.assertEqual(isbn_key('9780349117171'),'9780349117171')
    def test_live_snapshot(self):
        h,m,p=synchronize(source,history,metadata,corrections,today='2026-12-28')
        self.assertEqual(len(p['reads']),21)
        totals={y:sum(m[r['isbn']]['page_count'] for r in p['reads'] if r['year']==y) for y in [2025,2026]}
        self.assertEqual(totals,{2025:2208,2026:5673})
        self.assertEqual(m['9780349117171']['page_count'],448)
        self.assertEqual(m['9780349117171']['microblog_page_count'],5)
        self.assertTrue(all(v.get('color') for v in p['editions'].values()))
    def test_rolling_calendar_expiry(self):
        s=copy.deepcopy(source);s['calendar']=[b for b in s['calendar'] if b['finished_date'].startswith('2026')]
        _,_,p=synchronize(s,history,metadata,corrections,today='2027-01-01')
        self.assertEqual(len([r for r in p['reads'] if r['year']==2025]),6)
    def test_isbn_correction_no_duplicate(self):
        s=copy.deepcopy(source)
        h=copy.deepcopy(history)
        r=next(r for r in h['records'] if r['isbn']=='9780349117171')
        r['isbn']='9781405501163'
        _,_,p=synchronize(s,h,metadata,corrections,today='2026-12-28')
        self.assertEqual(len(p['reads']),21)
        self.assertEqual(len([r for r in p['reads'] if r['isbn']=='9780349117171']),1)
    def test_removed_book_not_public(self):
        s=copy.deepcopy(source);s['gallery']=[b for b in s['gallery'] if b['isbn']!='9780349117171']
        h,_,p=synchronize(s,history,metadata,corrections,today='2026-12-28')
        self.assertEqual(len(h['records']),21);self.assertEqual(len(p['reads']),20)
    def test_unknown_suspicious_pages(self):
        s={'gallery':[{'isbn':'9780349117171','title':'Example','author':'Author','cover':''}],
           'calendar':[{'id':1,'isbn':'9780349117171','finished_date':'2026-12-28','page_count':5}], 'annual':{}}
        _,m,p=synchronize(s,{}, {},{},today='2026-12-28')
        self.assertNotIn('page_count',m['9780349117171'])
        self.assertEqual(m['9780349117171']['page_status'],'unresolved')
    def test_reject_empty_source(self):
        with self.assertRaises(ValueError):synchronize({'gallery':[],'calendar':[]},history,metadata,corrections)
    def test_public_html_adapter(self):
        html='''<section><div class="bookshelf__item"><a href="https://micro.blog/books/9780349117171"><img class="bookshelf__cover" src="https://cdn.micro.blog/photos/300x/https%3A%2F%2Fexample.org%2Fcover.jpg"></a><div class="bookshelf__meta"><a><h3 class="bookshelf__title">Persian Fire</h3></a><span class="bookshelf__author">Tom Holland</span></div></div></section>
        <script type="application/json" id="reading-calendar-data">{"months":[{"books":[{"id":12,"isbn":"9780349117171","finished_date":"2026-07-26","page_count":5}]}]}</script>
        <template id="rj-years"><div data-rj-year="2025"><div><img src="https://example.org/cover.jpg" alt="Persian Fire"></div></div></template>'''
        parsed=parse_source(html)
        self.assertEqual(parsed['gallery'][0]['title'],'Persian Fire')
        self.assertEqual(parsed['gallery'][0]['author'],'Tom Holland')
        self.assertEqual(parsed['gallery'][0]['cover'],'https://example.org/cover.jpg')
        self.assertEqual(parsed['calendar'][0]['id'],12)
        self.assertEqual(parsed['annual']['2025'][0]['title'],'Persian Fire')

if __name__=='__main__':unittest.main()
