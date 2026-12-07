import ast
import unittest
from scripts import observe_full_product_live as m

FIXTURE=b"""widths=(390,768)
for width in widths:
    ctx=b.new_context(viewport={"width":width})
    page=ctx.new_page();errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    def ready(view):
        page.locator(view).wait_for(timeout=30000)
    ready("facility")
    assert width==390
    ctx.close()
"""

class Page:
    def __init__(self,events):self.events=events
    def on(self,*args):pass
    def locator(self,view):
        self.events.append(("locator",view));return self
    def wait_for(self,timeout):self.events.append(("wait",timeout))
class Context:
    def __init__(self,events):self.events=events
    def new_page(self):return Page(self.events)
    def close(self):self.events.append(("close",))
class Browser:
    def __init__(self,events):self.events=events
    def new_context(self,viewport):return Context(self.events)
class Observer:
    def __init__(self,page,width,events):self.width=width;self.events=events
    def completed(self):self.events.append(("completed",self.width))
    def capture_failure(self,e):self.events.append(("failure",self.width,type(e).__name__))

class InstrumentationTests(unittest.TestCase):
    def test_preserve_actions_and_failure(self):
        events=[]
        tree=m.instrument(FIXTURE)
        with self.assertRaises(AssertionError):
            exec(compile(tree,"fixture","exec"),{"b":Browser(events),"_observer_factory":lambda p,w:Observer(p,w,events)})
        self.assertEqual(events,[("locator","facility"),("wait",30000),("completed",390),("close",),
                                 ("locator","facility"),("wait",30000),("failure",768,"AssertionError")])
    def test_fail_closed_on_different_test_structure(self):
        with self.assertRaises(ValueError):m.instrument(FIXTURE.replace(b'ctx.close()',b'pass'))
    def test_public_paths(self):
        self.assertEqual(m.public_path(m.BASE+"product/?utm_source=chatgpt.com#facility"),"product/index.html")
        self.assertEqual(m.public_path(m.BASE+"web/cms-test/shards/AK.json?v=123"),"web/cms-test/shards/AK.json")
        self.assertIsNone(m.public_path("https://example.org/x"))
        self.assertIsNone(m.public_path(m.BASE+"../private"))
    def test_exact_remaining_legacy_plan(self):
        raw=(m.ROOT/"scripts/verify_pages_live_visual.py").read_bytes()
        plan=m.legacy_remaining_plan(raw)
        self.assertEqual(len(plan),14)
        self.assertEqual(len(set(plan)),14)
        self.assertEqual([n for q,n in plan if not q],list(m.LEGACY_ENTRIES[5:]))
        self.assertEqual([n for q,n in plan if q],[n for n in m.LEGACY_ENTRIES if n!="fire_ordinary_entry"])
        with self.assertRaises(ValueError):
            m.legacy_remaining_plan(raw+b"\n# changed")
    def test_actual_exact_source_instrumentable(self):
        raw=(m.ROOT/"scripts/test_greenfield_product.py").read_bytes()
        self.assertEqual(m.git_blob(raw),m.PRODUCT_TEST_BLOB)
        compile(m.instrument(raw),"actual","exec")

if __name__=="__main__":
    unittest.main()
