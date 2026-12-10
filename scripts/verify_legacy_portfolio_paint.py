"""Read-only exact #648 768-CSS-pixel legacy portfolio paint qualification."""
import argparse
import base64
import csv
import hashlib
import io
import json
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

BASE = "https://jeremyhennessy.github.io/FacilitySignal/"
COMMIT = "34a79696fb09540cbc1e054996d9bddc3baa88c2"
MARKER = "3c59e01b33501b94f0dce05f62b392fdae4d5bab8bf7ae3f40266bc3253f7ef9"
ASSETS = {
    "index.html": "51604112b75869fdff62abcb975ce750b4cc4555df399a706e718a44fdcfae2e",
    "pages.js": "48c2c56afe58974ab2b9bf4d09ae4889c01e077bb8a675fb1f3005ac5dc9bf59",
    "pages.css": "f94ca8ab68c09e83a83d2e7fa2043badbb1cb715ad2241f78820a85aa69bfb48",
}
ROWS = (("nursing", "025025"), ("dialysis", "022509"))


def sha(b):
    return hashlib.sha256(b).hexdigest()


def marker(request):
    r = request.get(BASE + "regulatory-delivery.json", headers={"Cache-Control": "no-cache"})
    assert r.ok, r.status
    value = sha(r.body())
    assert value == MARKER, ("exact #648 marker", value)
    return value


def text_boxes(locator):
    return locator.evaluate("""e => {
        const r = document.createRange(); r.selectNodeContents(e);
        return [...r.getClientRects()].filter(x=>x.height>4 && x.width>4)
            .map(x=>[Math.ceil(x.left),Math.ceil(x.top),Math.floor(x.right),Math.floor(x.bottom)]);
    }""")


def measured_ink(canvas, image, *groups):
    return canvas.evaluate("""async data => {
      const img = new Image(); img.src = 'data:image/png;base64,' + data.png;
      await img.decode();
      const c=document.createElement('canvas');
      c.width=img.naturalWidth; c.height=img.naturalHeight;
      const ctx=c.getContext('2d',{willReadFrequently:true}); ctx.drawImage(img,0,0);
      const counts=data.groups.map(boxes=>boxes.map(([l,t,r,b])=>{
        if(!(l>=0 && t>=0 && l<r && t<b && r<=c.width && b<=c.height))
            throw Error('Invalid text box '+[l,t,r,b]);
        const px=ctx.getImageData(l,t,r-l,b-t).data;
        let count=0;
        for(let i=0;i<px.length;i+=4)
          if(px[i]<=145 && px[i+1]<=168 && px[i+2]<=182 && px[i+3]>=254) count++;
        return count;
      }));
      return {width:c.width,height:c.height,counts};
    }""", {"png":base64.b64encode(image).decode("ascii"),"groups":groups})


def run(output):
    output.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as p:
        browser=p.chromium.launch()
        ctx=browser.new_context(viewport={"width":768,"height":900},device_scale_factor=1,
                                accept_downloads=True)
        initial=marker(ctx.request)
        page=ctx.new_page()
        page.set_default_timeout(20000)
        loaded={}
        def record(resp):
            u=urlparse(resp.url)
            if u.netloc != urlparse(BASE).netloc or not resp.ok:
                return
            if u.path == urlparse(BASE).path:
                key="index.html"
            elif u.path in (urlparse(BASE).path+"web/pages.js",urlparse(BASE).path+"web/pages.css"):
                key=u.path.rsplit("/",1)[-1]
            else:
                return
            loaded.setdefault(key,set()).add(sha(resp.body()))
        page.on("response",record)
        response=page.goto(BASE,wait_until="load")
        assert response and response.ok, "ordinary public legacy entry"
        for category,ccn in ROWS:
            page.goto(BASE+f"#detail?source={category}&id={ccn}&state=AK")
            page.get_by_role("button",name="Save to research portfolio",exact=True).click()
            page.get_by_role("link",name="Open saved portfolio",exact=True).click()
            page.locator(".portfolio-count").wait_for()
        assert "2 saved source records" in page.locator(".portfolio-count").inner_text()
        with page.expect_download() as out:
            page.get_by_role("button",name="Export filtered portfolio CSV",exact=True).click()
        content=out.value.path().read_bytes()
        rows=list(csv.DictReader(io.StringIO(content.decode("utf-8-sig"))))
        assert len(rows)==2 and {(r["source"],r["source_identifier"]) for r in rows}==set(ROWS), rows
        assert all(r["saved_source_release"] for r in rows)
        table=page.locator(".portfolio-results")
        note=page.get_by_text("Source names and dates are saved snapshots.",exact=False)
        footer=page.locator("footer")
        assert note.count()==1 and footer.count()==1
        table.evaluate("e=>e.scrollLeft=e.scrollWidth")
        now=table.evaluate("""e=>{
          const cell=e.querySelector('tbody tr td:last-child');
          return {left:e.scrollLeft, right:cell.getBoundingClientRect().right,
                  clipRight:e.getBoundingClientRect().right, width:innerWidth,
                  documentWidth:document.documentElement.scrollWidth};
        }""")
        assert now["left"]>0 and now["right"]<=now["clipRight"]+2 and now["width"]==768 and now["documentWidth"]<=769,now
        immediate=page.screenshot(path=str(output/"768-scrolled-full-immediate.png"),full_page=True)

        # A real viewport, after vertical navigation, is the user-relevant evidence.
        # No style overrides and no reset of the table's horizontal position.
        page.evaluate("()=>scrollTo({top:document.documentElement.scrollHeight,behavior:'instant'})")
        page.evaluate("()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))")
        assert table.evaluate("e=>e.scrollLeft")==now["left"]
        assert all(x.is_visible() for x in [note,footer])
        buttons=page.get_by_role("button",name="Remove",exact=True)
        assert buttons.count()==2
        rects=[text_boxes(note),text_boxes(footer),text_boxes(buttons.last)]
        assert all(rects), rects
        stable=page.screenshot(path=str(output/"768-scrolled-bottom-viewport.png"),animations="disabled")
        canvas=ctx.new_page()
        pixels=measured_ink(canvas,stable,*rects[:2])
        canvas.close()
        assert (pixels["width"],pixels["height"])==(768,900),pixels
        assert all(sum(lines)>140 for lines in pixels["counts"]), ("painted note and footer",pixels)
        assert all(len(lines)>0 and all(x>15 for x in lines) for lines in pixels["counts"]),pixels
        assert all(0<=l<r<=768 and 0<=t<b<=900 for l,t,r,b in rects[2]),rects[2]
        assert loaded=={n:{v} for n,v in ASSETS.items()},loaded
        end=marker(ctx.request)
        report={"disposition":"PASS","release":COMMIT,"marker_before":initial,"marker_after":end,
                "browser":browser.version,"assets":ASSETS,"saved_rows":len(rows),"export_sha256":sha(content),
                "horizontal_position":now["left"],"asset_origin":BASE,"visible_text_boxes":rects,
                "paint_pixels":pixels,"immediate_full_capture_sha256":sha(immediate),
                "settled_viewport_capture_sha256":sha(stable)}
        (output/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        print(json.dumps(report))
        ctx.close()
        browser.close()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    run(p.parse_args().output)
