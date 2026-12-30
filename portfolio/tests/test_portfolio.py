from pathlib import Path
import json
import shutil
import struct
import sys
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import build_portfolio as bp

def png():
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind+data)&0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB",320,180,8,2,0,0,0)) + chunk(b"IDAT", zlib.compress((b"\0"+b"\x11\x22\x33"*320)*180)) + chunk(b"IEND", b"")

def repo(name="Fresh", topics=None, **kwargs):
    return dict({"name":name, "id":102, "private":False,"fork":False,"owner":{"login":bp.OWNER},
                 "default_branch":"main","description":"Authentic description","topics":topics if topics is not None else ["portfolio","completed"]}, **kwargs)

class API:
    def __init__(self, rows=(), files=None):
        self.rows = rows
        self.files = files or {}
    def repos(self): return self.rows
    def file(self, r, p, limit): return self.files.get((r["name"], p))
    def languages(self, r): return ["Python","C#"]

class PortfolioTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        (self.root/"portfolio").mkdir()
        shutil.copy(ROOT/"portfolio/seeds.json",self.root/"portfolio/seeds.json")
        self.readme=self.root/"README.md"
        shutil.copy(Path(__file__).parent/"fixtures/initial_readme.md",self.readme)
        self.initial=self.readme.read_bytes()
        (self.root/"assets/covers").mkdir(parents=True)
        for name in ("nandbank","mova","secureshare"):
            (self.root/f"assets/covers/{name}.png").write_bytes(png())
    def test_initial_unchanged(self):
        self.assertFalse(bp.execute(self.root,API(),True))
        self.assertEqual(self.initial,self.readme.read_bytes())
    def test_generate_filter_preserve_and_remove(self):
        files={("Fresh","portfolio/cover.png"):png()}
        api=API([repo(),repo("Private",private=True),repo("Fork",fork=True),repo("Other",topics=[]),repo(bp.OWNER)],files)
        self.assertTrue(bp.execute(self.root,api))
        self.assertEqual(self.readme.read_bytes(),self.initial)
        self.assertFalse((self.root/"assets/portfolio-generated").exists())
        self.assertTrue(bp.execute(self.root,api,True))
        current=self.readme.read_text(encoding="utf-8")
        before,after,cards=bp.sections(current)
        orig_before,orig_after,orig_cards=bp.sections(self.initial.decode())
        self.assertEqual((before,after),(orig_before,orig_after))
        self.assertEqual({k:cards[k] for k in orig_cards},orig_cards)
        self.assertEqual(set(cards)-set(orig_cards),{"fresh"})
        self.assertIn("`C#`",current)
        self.assertEqual((self.root/"assets/portfolio-generated/102.png").read_bytes(),png())
        self.assertFalse(bp.execute(self.root,api,True))
        self.assertTrue(bp.execute(self.root,API([repo(topics=[])]),True))
        self.assertEqual(self.readme.read_bytes(),self.initial)
        self.assertFalse((self.root/"assets/portfolio-generated/102.png").exists())
    def test_migrate_legacy_and_remove(self):
        r=repo("NandBank-System",["portfolio"],id=55)
        bp.execute(self.root,API([r]),True)
        cards=bp.sections(self.readme.read_text(encoding="utf-8"))[2]
        self.assertEqual(cards["nandbank-system"][0],"managed")
        self.assertIn("Static visual demo",cards["nandbank-system"][1])
        self.assertIn("assets/covers/nandbank.png",cards["nandbank-system"][1])
        bp.execute(self.root,API(),True)
        self.assertNotIn("nandbank-system",bp.sections(self.readme.read_text(encoding="utf-8"))[2])
        self.assertTrue((self.root/"assets/covers/nandbank.png").exists())
    def test_missing_cover_aborts(self):
        with self.assertRaises(bp.PortfolioError): bp.execute(self.root,API([repo()]),True)
        self.assertEqual(self.initial,self.readme.read_bytes())
    def test_missing_status_aborts(self):
        with self.assertRaises(bp.PortfolioError): bp.execute(self.root,API([repo(topics=["portfolio"])],{("Fresh","portfolio/cover.png"):png()}),True)
        self.assertEqual(self.initial,self.readme.read_bytes())
    def test_bad_cover(self):
        for data in (b"not a PNG",png()[:-1]):
            with self.subTest(data=data[:10]),self.assertRaises(bp.PortfolioError): bp.valid_png(data)
    def test_metadata_escaping(self):
        meta={"title":"<script>","description":"<!-- nandverse:portfolio:end --> [link](bad)","technologies":["C#"],"status":"completed","cover":"docs/real.png"}
        api=API([repo()],{("Fresh","portfolio.json"):json.dumps(meta).encode(),("Fresh","docs/real.png"):png()})
        bp.execute(self.root,api,True)
        text=self.readme.read_text(encoding="utf-8")
        self.assertEqual(text.count(bp.END),1)
        self.assertNotIn("<script>",text)
        self.assertIn("`C#`",text)
    def test_status_conflict(self):
        with self.assertRaises(bp.PortfolioError): bp.execute(self.root,API([repo(topics=["portfolio","completed","in-development"])]),True)
    def test_marker_refusal(self):
        self.readme.write_text(self.initial.decode().replace(bp.START,bp.START+"\nUnexpected manual content"), encoding="utf-8")
        with self.assertRaises(bp.PortfolioError): bp.execute(self.root,API(),True)
    def test_api_pagination(self):
        api=bp.GitHub()
        calls=[]
        def get(endpoint,optional=False):
            calls.append(endpoint)
            return [repo()]*100 if len(calls)==1 else [repo("Last")]
        api.get=get
        self.assertEqual(len(api.repos()),101)
        self.assertEqual(len(calls),2)
    def test_cover_path_traversal(self):
        for path in ("../secret.png","/absolute.png","a/../b.png","https://example.org/a.png"):
            with self.subTest(path=path),self.assertRaises(bp.PortfolioError): bp.cover_path(path)

if __name__=="__main__": unittest.main()
