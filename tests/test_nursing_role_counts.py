"""No Azure account, source rows or publisher access."""
from hashlib import sha256
import json
import os
import unittest
from unittest.mock import Mock, patch

from scripts import nursing_role_counts as role


class PrivateMemory:
    def __init__(self):
        self.objects = {}
        self.restricted = True

    def private(self):
        if not self.restricted:
            raise ValueError("public container")

    def exists(self,name):
        return name in self.objects

    def head(self,name):
        data = self.objects[name]
        return dict(bytes=len(data),etag=sha256(data).hexdigest())

    def chunks(self,name,etag):
        if self.head(name)["etag"] != etag:
            raise ValueError("changed")
        yield self.objects[name]

    def create(self,name,stream,size,kind):
        if name in self.objects or name not in (role.OBJECT,role.COMPLETE):
            raise ValueError("unexpected write")
        self.objects[name] = stream.read()
        return self.head(name)["etag"]

    def list(self,prefix):
        for name in self.objects:
            if name.startswith(prefix + "/"):
                yield dict(name=name,**self.head(name))


class CountsTest(unittest.TestCase):
    def test_field_boundary(self):
        role.scope()
        self.assertEqual(role.metadata()["fields"],["state","ccn","organization_role_row_counts"])
        self.assertEqual(len(role.metadata()["roles"]),11)
        with patch.object(role,"FIELDS",role.FIELDS+["name"]), self.assertRaises(ValueError):
            role.scope()
        for raw in (b"{}",b"x"*role.SIZE):
            with self.assertRaises(ValueError):
                role.validate(raw)

    def test_reported_rows_and_unknowns(self):
        directory = {("AZ","001000"),("AZ","002000")}
        rows = [("AZ","001000","a",3)]
        self.assertEqual(role.group(rows,directory,["b","a"]),[["AZ","001000",[0,3]]])
        for wrong in (rows[0],("NY","001000","a",1),("AZ","001000","c",1),
                      ("AZ","002000","b",0),("AZ","002000","b",True)):
            with self.assertRaises(ValueError):
                role.group(rows+[wrong],directory,["b","a"])

    def test_exact_protected_context_before_connection(self):
        env = dict(GITHUB_REPOSITORY="JeremyHennessy/FacilitySignal",GITHUB_REF="refs/heads/main",
                   GITHUB_EVENT_NAME="push",GITHUB_JOB="deliver",GITHUB_RUN_ATTEMPT="1",
                   GITHUB_RUN_ID="123",GITHUB_SHA="a"*40,GITHUB_WORKFLOW_REF=role.WORKFLOW)
        for job in ("deliver","readback"):
            self.assertEqual(role.trusted({**env,"GITHUB_JOB":job}),("bootstrap-123-1","a"*40))
        for key,value in (("GITHUB_EVENT_NAME","pull_request"),("GITHUB_JOB","other"),("GITHUB_SHA",""),
                          ("GITHUB_RUN_ATTEMPT","2"),("GITHUB_WORKFLOW_REF","x"),("GITHUB_REF","refs/heads/pr")):
            with patch.dict(os.environ,{**env,key:value},clear=True), patch.object(role,"RoleStore") as client:
                with self.assertRaises(ValueError):
                    role.main()
                client.assert_not_called()
        store = role.RoleStore.__new__(role.RoleStore)
        with self.assertRaises(ValueError):
            store.create(role.OBJECT,None,0,"")
        store.writable = True
        with self.assertRaises(ValueError):
            store.create(role.archive.POINTER,None,0,"")
        with self.assertRaises(ValueError):
            store.delete_probe(role.OBJECT,"x")
        with self.assertRaises(ValueError):
            next(store.list(role.PREFIX))

    def test_no_write_on_invalid_projection_or_public_container(self):
        store = PrivateMemory()
        producer = Mock(return_value=b"wrong")
        with self.assertRaises(ValueError):
            role.publish(store,producer,"bootstrap-123-1","a"*40)
        store.restricted = False
        with self.assertRaises(ValueError):
            role.publish(store,producer,"bootstrap-123-1","a"*40)
        producer.assert_called_once()
        self.assertFalse(store.objects)

    def test_delivery_readback_resume_and_tamper(self):
        store = PrivateMemory()
        sample = b"test"
        producer = Mock(return_value=sample)
        def validate(data):
            if data != sample:
                raise ValueError("payload changed")
            return {"provider_keys":1}
        def publish():
            return role.publish(store,producer,"bootstrap-123-1","a"*40)
        with patch.object(role,"SIZE",len(sample)), patch.object(role,"PIN",role.archive.bytes_record(role.FILE,sample)), \
             patch.object(role,"validate",side_effect=validate):
            result,writes = publish()
            self.assertEqual(writes,2)
            self.assertFalse(result["public_serving"])
            self.assertEqual(role.verify(store),result)
            self.assertEqual(publish(),(result,0))
            del store.objects[role.COMPLETE]
            self.assertEqual(publish(),(result,1))
            producer.assert_called_once()
            store.objects[role.PAYLOAD+"/unlisted"] = sample
            with self.assertRaises(ValueError):
                role.verify(store)
            del store.objects[role.PAYLOAD+"/unlisted"]
            store.objects[role.OBJECT] = b"evil"
            with self.assertRaises(ValueError):
                publish()
            store.objects[role.OBJECT] = sample
            receipt = json.loads(store.objects[role.COMPLETE])
            receipt["public_serving"] = True
            store.objects[role.COMPLETE] = role.archive.encode(receipt)
            with self.assertRaises(ValueError):
                role.verify(store)
