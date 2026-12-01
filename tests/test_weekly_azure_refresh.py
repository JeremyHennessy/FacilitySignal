import unittest
from scripts import weekly_azure_refresh as w
class WeeklyRefreshTests(unittest.TestCase):
    def test_release_policy(self):
        old={"release":"2026-10-28","download_url":"https://data.cms.gov/provider-data/a.csv","input_rows":100}
        meta={"released":old["release"],"url":old["download_url"]}
        self.assertEqual(w.release_state(meta,100,old),"unchanged")
        self.assertEqual(w.release_state(meta,101,old),"same_date_revision_review")
        self.assertEqual(w.release_state({**meta,"released":"2026-11-25"},110,old),"new_release")
        self.assertEqual(w.release_state({**meta,"released":"2026-11-25"},10,old),"count_change_review")
        self.assertEqual(w.release_state({**meta,"released":"2026-10-01"},100,old),"older_release_review")
    def test_private_namespace(self):
        self.assertEqual(w.safe_name(w.PREFIX+"/care-compare/hospital/"+"a"*64+"/candidate.sqlite3"),w.PREFIX+"/care-compare/hospital/"+"a"*64+"/candidate.sqlite3")
        for s in (w.archive.POINTER,w.PREFIX+"/care-compare/hospital/"+"a"*64+"/raw.csv","TowerSignal/x",w.PREFIX+"/nppes-weekly/"+"a"*64+"/../complete.json"):
            with self.assertRaises(ValueError):w.safe_name(s)
    def test_weekly_release_discovery(self):
        html='<a href="/nppes/w.zip">NPPES Data Dissemination V.2 - Weekly Update - 111626_112226</a><a href="/nppes/m.zip">NPPES Data Dissemination V.2 (November 09, 2026)</a>'
        weeks,monthly=w.discover_nppes(html)
        self.assertEqual(weeks[0]["end"],"2026-11-22")
        self.assertEqual(monthly["url"],"https://download.cms.gov/nppes/m.zip")
        with self.assertRaises(ValueError):w.discover_nppes(html.replace("/nppes/w.zip","https://example.org/w.zip"))
    def test_fingerprint_is_order_independent(self):
        self.assertEqual(w.fingerprint({"a":1,"b":2}),w.fingerprint({"b":2,"a":1}))

    def test_refresh_new_release_has_distinct_private_identity(self):
        week={"label":"synthetic","url":"https://download.cms.gov/nppes/example.zip"}
        self.assertNotEqual(w.fingerprint({"policy":w.POLICY_VERSION,"release":week}),w.fingerprint({"policy":w.POLICY_VERSION,"release":week,"private_projection":1}))

    def test_observer_final_flush_without_prior_count(self):
        import csv,io,sqlite3,tempfile,zipfile
        from pathlib import Path
        from scripts import qualify_nppes_v2 as n,archive_hcris_nppes as p
        npi=next("123456789"+str(i) for i in range(10) if n.npi_valid("123456789"+str(i)))
        h=n.REQUIRED+["Healthcare Provider Taxonomy Code_"+str(i) for i in range(2,16)]
        def csv_bytes(rows):
            f=io.StringIO();writer=csv.writer(f);writer.writerows(rows);return f.getvalue()
        def row(entity):
            d={"Entity Type Code":entity,"NPI":npi,"Provider Organization Name (Legal Business Name)":"SECRET","Provider Enumeration Date":"01/01/2024","Healthcare Provider Taxonomy Code_1":"123456789X"}
            return [d.get(k,"") for k in h]
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);path=root/"source.zip"
            suffix="11162026-11222026"
            with zipfile.ZipFile(path,"w") as z:
                z.writestr("npidata_pfile_"+suffix+".csv",csv_bytes([h,row("1"),row("2")]))
                z.writestr("npidata_pfile_"+suffix+"_fileheader.csv",csv_bytes([h]))
                z.writestr("othername_pfile_"+suffix+".csv",csv_bytes([["NPI"],[npi]]))
                z.writestr("pl_pfile_"+suffix+".csv",csv_bytes([["NPI"],[npi]]))
                z.writestr("endpoint_pfile_"+suffix+".csv","SECRET ENDPOINT")
            db=root/"projection.sqlite3";a=p.nppes_project(path,db,"weekly")
            self.assertEqual(a["organization_observations"],1)
            self.assertEqual(a["taxonomy_observations"],1)
            self.assertEqual(a["individual_identifiers_retained"],0)
            with sqlite3.connect(db) as conn:self.assertNotIn("SECRET",str(list(conn.iterdump())))


    def test_weekly_store_limits_create_only_to_qualified_namespaces(self):
        from unittest.mock import Mock,patch
        store=object.__new__(w.WeeklyAzure)
        store.private=Mock()
        allowed=(w.PREFIX+"/care-compare/hospital/"+"a"*64+"/candidate.sqlite3",
                 w.source_archive.PREFIX+"/nppes-weekly/v1/"+"a"*64+"/files/projection.sqlite3")
        denied=(w.archive.POINTER,w.source_archive.PREFIX+"/nppes-monthly/v1/"+"a"*64+"/files/projection.sqlite3",
                w.PREFIX+"/nppes-weekly/"+"a"*64+"/candidate.sqlite3","TowerSignal/x")
        with patch.object(w.archive.Azure,"create",return_value="etag") as create:
            for name in allowed:self.assertEqual(store.create(name,None,1,"application/octet-stream"),"etag")
            self.assertEqual(create.call_count,2)
            for name in denied:
                with self.assertRaises(ValueError):store.create(name,None,1,"application/octet-stream")
            with self.assertRaises(ValueError):store.create(allowed[0],None,w.archive.MAX_DB+1,"application/octet-stream")
            self.assertEqual(create.call_count,2)
        with self.assertRaises(ValueError):store.delete_probe(allowed[0],"etag")

    def test_changed_sources_enter_qualified_acquisition(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import Mock,patch
        from contextlib import ExitStack
        old={"release":"2026-10-28","download_url":"https://data.cms.gov/provider-data/a.csv","input_rows":100}
        meta={"released":"2026-11-25","url":"https://data.cms.gov/provider-data/b.csv"}
        week={"label":"new week","url":"https://download.cms.gov/nppes/w.zip","start":"2026-11-16","end":"2026-11-22"}
        monthly={"label":"new month","url":"https://download.cms.gov/nppes/m.zip"}
        ledger={"nppes_v2_qualified_baselines":{}}
        store=Mock()
        national={"pointer":{"release":"pinned"}}
        with tempfile.TemporaryDirectory() as d, ExitStack() as ctx:
            ctx.enter_context(patch.object(w,"load_evidence",return_value=({"sources":[]},ledger,{"hospital":old},{})))
            ctx.enter_context(patch.object(w.cms,"metadata",return_value=meta))
            ctx.enter_context(patch.object(w.cms,"count",return_value=110))
            ctx.enter_context(patch.object(w,"existing",return_value=None))
            response=ctx.enter_context(patch.object(w.nppes,"response"))
            response.return_value.__enter__.return_value.read.return_value=b"index"
            ctx.enter_context(patch.object(w,"discover_nppes",return_value=([week],monthly)))
            ctx.enter_context(patch.object(w.registry,"get_json",return_value={}))
            ctx.enter_context(patch.object(w,"discover_registry",return_value={}))
            ctx.enter_context(patch("scripts.weekly_archive_monitor.monitor",return_value={}))
            ctx.enter_context(patch.object(w,"unchanged"))
            cms=ctx.enter_context(patch.object(w,"qualify_cms_candidate",return_value=({"import":{"stored_rows":110}},Path(d)/"mock.sqlite3")))
            nppes=ctx.enter_context(patch.object(w,"qualify_nppes_week",return_value={"organization_observations":7}))
            publish=ctx.enter_context(patch.object(w,"publish_candidate",side_effect=lambda store,prefix,key,identity,files,result,national:{"result":result}))
            result=w.run(store,national,Path(d))
            cms.assert_called_once()
            nppes.assert_called_once()
            self.assertEqual(publish.call_count,2)
        self.assertEqual(result["failed_checks"],[])
        self.assertTrue(result["new_candidate_writes_enabled"])
        self.assertEqual(result["acquisition_attempts"],{"care_compare":1,"nppes_weekly":1})
        self.assertEqual(result["sources"]["hospital"]["state"],"private_candidate_qualified")
        self.assertEqual(result["sources"]["nppes"]["weeks"][0]["state"],"private_candidate_qualified")
        self.assertEqual(result["sources"]["nppes"]["monthly"]["state"],"new_monthly_release_review")

    def test_preview_treats_storage_gate_as_review_not_unchanged(self):
        from scripts import qualify_blob_release_preview as p
        pins={k:{} for k in p.SOURCES}
        report={"format_version":1,"policy_version":w.POLICY_VERSION,"public_promotion":False,
                "failed_checks":[],"sources":{k:{"state":w.WRITE_BLOCK_STATE} for k in pins}}
        selected,blocked=p.selection(report,pins)
        self.assertEqual(selected,{})
        self.assertEqual(blocked,{k:w.WRITE_BLOCK_STATE for k in pins})

    def test_cms_publisher_denial_stops_same_host_only(self):
        from unittest.mock import Mock,patch
        from contextlib import ExitStack
        from pathlib import Path
        from urllib.error import HTTPError
        import tempfile
        def denied(_):
            try:raise HTTPError("https://data.cms.gov/provider-data/private",403,"DO NOT EXPOSE",{},None)
            except HTTPError as e:raise RuntimeError("sensitive upstream error") from e
        old={"release":"2026-10-28","download_url":"https://data.cms.gov/provider-data/a.csv","input_rows":100}
        monthly={"label":"unchanged","url":"https://download.cms.gov/nppes/m.zip"}
        ledger={"nppes_v2_qualified_baselines":{}}
        national={"pointer":{"release":"pinned"}}
        with tempfile.TemporaryDirectory() as d, ExitStack() as ctx:
            ctx.enter_context(patch.object(w,"load_evidence",return_value=({"sources":[]},ledger,{"hospital":old,"nursing":old},{"nursing-penalties":{}})))
            metadata=ctx.enter_context(patch.object(w.cms,"metadata",side_effect=denied))
            count=ctx.enter_context(patch.object(w.cms,"count"))
            response=ctx.enter_context(patch.object(w.nppes,"response"))
            response.return_value.__enter__.return_value.read.return_value=b"index"
            ctx.enter_context(patch.object(w,"discover_nppes",return_value=([],monthly)))
            ctx.enter_context(patch.object(w.registry,"get_json",return_value={}))
            registry=ctx.enter_context(patch.object(w,"discover_registry",return_value={}))
            monitor=ctx.enter_context(patch("scripts.weekly_archive_monitor.monitor",return_value={}))
            ctx.enter_context(patch.object(w,"unchanged"))
            store=Mock()
            result=w.run(store,national,Path(d))
        metadata.assert_called_once();count.assert_not_called();registry.assert_called_once()
        monitor.assert_called_once_with(store,national,cms_denial="hospital")
        self.assertEqual(result["failed_checks"],["hospital"])
        self.assertEqual(result["sources"]["hospital"],{"state":"failed","phase":"metadata","error_type":"RuntimeError","root_error_type":"HTTPError","http_status":403})
        for key in ("nursing","nursing-penalties"):
            self.assertEqual(result["sources"][key],{"state":"deferred_after_publisher_denial","denial_source":"hospital"})
        self.assertIn("monthly",result["sources"]["nppes"])
        self.assertNotIn("sensitive",str(result))


    def test_retained_denial_never_recontacts_care_compare(self):
        from unittest.mock import Mock,patch
        from contextlib import ExitStack
        from pathlib import Path
        import tempfile
        hold=w.retained_care_compare_denial()
        old={"release":"2026-10-28","download_url":"https://data.cms.gov/provider-data/a.csv","input_rows":100}
        monthly={"label":"unchanged","url":"https://download.cms.gov/nppes/m.zip"}
        ledger={"nppes_v2_qualified_baselines":{}}
        national={"pointer":{"release":"pinned"}}
        with tempfile.TemporaryDirectory() as d, ExitStack() as ctx:
            ctx.enter_context(patch.object(w,"load_evidence",return_value=({"sources":[]},ledger,{"dialysis":old,"hospital":old},{"nursing-penalties":{}})))
            metadata=ctx.enter_context(patch.object(w.cms,"metadata"))
            count=ctx.enter_context(patch.object(w.cms,"count"))
            response=ctx.enter_context(patch.object(w.nppes,"response"))
            response.return_value.__enter__.return_value.read.return_value=b"index"
            ctx.enter_context(patch.object(w,"discover_nppes",return_value=([],monthly)))
            ctx.enter_context(patch.object(w.registry,"get_json",return_value={}))
            registry=ctx.enter_context(patch.object(w,"discover_registry",return_value={}))
            monitor=ctx.enter_context(patch("scripts.weekly_archive_monitor.monitor",return_value={}))
            ctx.enter_context(patch.object(w,"unchanged"))
            store=Mock()
            result=w.run(store,national,Path(d),retained_denial=hold)
        metadata.assert_not_called()
        count.assert_not_called()
        registry.assert_called_once()
        monitor.assert_called_once_with(store,national,cms_denial="dialysis")
        self.assertEqual(result["failed_checks"],["dialysis"])
        self.assertEqual(result["sources"]["dialysis"]["state"],"blocked_retained_publisher_denial")
        self.assertFalse(result["sources"]["dialysis"]["network_attempted"])
        self.assertEqual(result["sources"]["dialysis"]["prior_run"],46542759980)
        self.assertNotIn("http_status",result["sources"]["dialysis"])
        self.assertEqual(result["sources"]["hospital"]["state"],"deferred_after_publisher_denial")
        self.assertEqual(result["sources"]["nursing-penalties"]["state"],"deferred_after_publisher_denial")
        self.assertIn("monthly",result["sources"]["nppes"])
        self.assertFalse(result["public_promotion"])
