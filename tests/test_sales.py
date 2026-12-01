"""Synthetic sales acceptance. No real customer identity/model usage is created."""
import asyncio
import json
from pathlib import Path
import tempfile
import unittest

from fastapi.testclient import TestClient
from app.main import create_app
from app.storage.sqlite import SQLiteStore
from app.extraction.providers import Completion
from app.extraction.models import ExtractionError


class SalesFixtureBackend:
    provider="test_double";model="sales_fixture_not_ai";model_result=False
    def __init__(self,*,invalid=False,slow=False,paid=False):
        self.prompts=[];self.invalid=invalid;self.slow=slow;self.paid=paid
    def fingerprint(self):return {"provider":self.provider,"model":self.model,"model_result":False,"invalid":self.invalid,"slow":self.slow}
    def price(self,i,o):return i+o if self.paid else 0
    async def complete(self,messages,**kwargs):
        self.prompts.append(messages)
        if self.slow:await asyncio.sleep(1)
        return Completion(json.dumps({"reply":"Synthetic fixture draft, not model output","product_ids":["invented_sku" if self.invalid else "demo_headset"],"questions":[],"gaps":[]}),10,20)


class SalesTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.store=SQLiteStore(Path(self.temp.name)/"sales.sqlite3")
        self.backend=SalesFixtureBackend()
        self.app=create_app(store=self.store,provider=None,sales_backend=self.backend)
        self.client=TestClient(self.app);self.addCleanup(self.client.close)
        created=self.client.post("/api/sales",json={"name":"Synthetic fixture shop","demo":True}).json()
        self.token=created.pop("workspace_token");self.w=created
        self.base="/api/sales/"+created["id"];self.headers={"Authorization":"Bearer "+self.token}
    def call(self,path,body,method="post",status=200):
        response=getattr(self.client,method)(self.base+path,headers=self.headers,json={"expected_version":self.w["version"],**body})
        self.assertEqual(response.status_code,status,response.text[:1000])
        data=response.json()
        if response.status_code==200:self.w=data.get("workspace",data)
        return data
    def ask(self,**kw):return self.call("/assist",{"task":"consult","mode":"rules","message":"tai nghe gọn nhẹ","budget_vnd":300000,**kw})
    def customer(self):
        return self.call("/customers",{"customer":{"name":"Synthetic fixture contact","phone":"unit_phone_private","email":"unit_email_private","notes":"private_note_not_for_prompt","can_contact":None}})["customers"][-1]

    def test_rules_are_labelled_and_catalog_unknowns_are_not_zero(self):
        result=self.ask();draft=result["draft"]
        self.assertEqual(draft["origin"],"rules")
        self.assertEqual(draft["product_ids"],["demo_headset"])
        self.assertEqual(draft["evidence_products"][0]["price_vnd"],299000)
        self.assertEqual(draft["calls"],[])
        self.assertFalse(draft["outbound_sent"])
        self.assertEqual(self.backend.prompts,[])
        self.assertIsNone(next(p for p in self.w["products"] if p["id"]=="demo_charger")["price_vnd"])

    def test_customer_contacts_excluded_from_model_prompt_and_double_label_retained(self):
        c=self.customer()
        result=self.ask(mode="ai",customer_id=c["id"])
        draft=result["draft"]
        self.assertEqual(draft["origin"],"test_double")
        self.assertFalse(draft["calls"][0]["model_result"])
        prompt=json.dumps(self.backend.prompts)
        for secret in (c["phone"],c["email"],c["notes"],self.token):self.assertNotIn(secret,prompt)
        cached=self.ask(mode="ai",customer_id=c["id"])["draft"]
        self.assertTrue(cached["cache_hit"]);self.assertEqual(cached["calls"],[])
        self.assertEqual(len(self.backend.prompts),1)

    def test_invalid_model_product_ids_retry_bounded_and_leave_prior_drafts(self):
        self.ask();before=self.w["version"]
        self.backend.invalid=True
        self.call("/assist",{"task":"consult","mode":"ai","message":"invalid product test"},status=422)
        self.assertEqual(len(self.backend.prompts),2)
        latest=self.client.get(self.base,headers=self.headers).json()
        self.assertEqual(latest["version"],before);self.assertEqual(len(latest["drafts"]),1)

    def test_timeout_and_shared_budget_do_not_create_draft_or_send(self):
        self.backend.slow=True;self.app.state.sales.assistant.timeout_s=.001
        self.call("/assist",{"task":"care","mode":"ai","message":"timeout fixture"},status=504)
        self.assertEqual(len(self.backend.prompts),2)
        self.assertEqual(self.store.budget()["calls"],2)
        self.backend.slow=False;self.backend.paid=True
        self.store.reserve(provider="test_double",model="budget_fixture_not_billed",model_result=False,prompt_hash="fixture",maximum_microusd=5_000_000)
        self.call("/assist",{"task":"consult","mode":"ai","message":"budget fixture"},status=429)
        self.assertEqual(len(self.backend.prompts),2)
        self.assertEqual(self.client.get(self.base,headers=self.headers).json()["drafts"],[])

    def test_order_money_snapshot_and_stock_validation(self):
        self.call("/orders",{"lines":[{"product_id":"demo_charger","quantity":1}]},status=422)
        self.call("/orders",{"lines":[{"product_id":"demo_headset","quantity":13}]},status=422)
        self.call("/orders",{"lines":[{"product_id":"demo_headset","quantity":True}]},status=422)
        order=self.call("/orders",{"lines":[{"product_id":"demo_headset","quantity":2}]})["order"]
        self.assertEqual(order["total_vnd"],598000);self.assertEqual(order["status"],"draft")
        self.assertFalse(order["stock_reserved"]);self.assertEqual(order["payment_status"],"not_connected")
        self.assertEqual(self.w["products"][0]["stock"],12)
        product={k:v for k,v in self.w["products"][0].items() if k!="id"};product["price_vnd"]=399000
        self.call("/products/demo_headset",{"product":product},"put")
        self.assertEqual(self.w["orders"][0]["total_vnd"],598000)
        self.assertEqual(self.w["orders"][0]["lines"][0]["unit_price_vnd"],299000)

    def test_followup_policy_stale_recovery_and_private_export(self):
        c=self.customer();self.ask()
        self.call("/policies",{"policies":{"returns":"Synthetic policy supplied by shop","shipping":"","warranty":""}},"put")
        self.assertTrue(self.w["drafts"][0]["stale"])
        care=self.ask(task="care",care_topic="returns",customer_id=c["id"])["draft"]
        self.assertIn("Synthetic policy",care["reply"]);self.assertFalse(care["outbound_sent"])
        self.call("/followups",{"customer_id":c["id"],"title":"Synthetic followup","due_at":None})
        task=self.w["followups"][-1]
        self.call("/followups/"+task["id"],{"status":"done"},"put")
        self.assertEqual(self.w["followups"][-1]["status"],"done")
        self.assertEqual(self.client.get(self.base+"/export").status_code,404)
        exported=self.client.get(self.base+"/export",headers=self.headers)
        self.assertNotIn(self.token,exported.text)
        with TestClient(create_app(store=SQLiteStore(self.store.path),provider=None)) as reopened:
            restored=reopened.get(self.base,headers=self.headers).json()
            self.assertEqual(restored["orders"],self.w["orders"])
            self.assertEqual(restored["followups"],self.w["followups"])
        self.assertEqual(self.client.get("/api/projects/"+self.w["id"],headers=self.headers).status_code,404)

    def test_auth_and_conflict_and_no_real_provider(self):
        self.assertEqual(self.client.get(self.base).status_code,404)
        self.call("/products",{"expected_version":999,"product":{"name":"Fixture"}},status=409)
        self.call("/products",{"product":{"name":"Fixture","price_vnd":False}},status=422)
        with TestClient(create_app(store=self.store,provider=None)) as without:
            response=without.post(self.base+"/assist",headers=self.headers,json={"expected_version":self.w["version"],"task":"consult","mode":"ai","message":"no provider"})
            self.assertEqual(response.status_code,503)

    def test_human_reply_preserves_original_and_stale_catalog_blocks_edit(self):
        draft=self.ask()["draft"]
        self.call("/drafts/"+draft["id"],{"reply":"Human edited synthetic fixture"},"put")
        self.assertEqual(self.w["drafts"][0]["reply"],draft["reply"])
        self.assertEqual(self.w["drafts"][0]["human_reply"],"Human edited synthetic fixture")
        self.assertFalse(self.w["drafts"][0]["outbound_sent"])
        self.call("/policies",{"policies":{"returns":"Changed fixture policy"}},"put")
        self.call("/drafts/"+draft["id"],{"reply":"Do not save against old facts"},"put",status=422)
        self.assertEqual(self.client.get(self.base,headers=self.headers).json()["drafts"][0]["human_reply"],"Human edited synthetic fixture")


if __name__=="__main__":unittest.main()
