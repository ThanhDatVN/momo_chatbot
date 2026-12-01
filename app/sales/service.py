import secrets
from app.sales.models import ProductInput,CustomerInput
from app.sales.assistant import SalesAssistant
from app.services.projects import identifier,now,ReviewError
from app.storage.sqlite import ConflictError
from app.schemas import MAX_MONEY


class SalesService:
    def __init__(self,store,backend=None):
        self.store=store; self.assistant=SalesAssistant(store,backend)

    def create(self,*,name,demo=False):
        wid=identifier("sales");token=secrets.token_urlsafe(32)
        data={"id":wid,"kind":"sales","name":name,"demo":demo,"version":0,"catalog_version":0,
              "products":[],"customers":[],"drafts":[],"orders":[],"followups":[],"audit":[],
              "policies":{"shipping":"","returns":"","warranty":""}}
        if demo:
            data["products"]=[{"id":"demo_headset","name":"Tai nghe mẫu A","category":"Phụ kiện mẫu","description":"Dữ liệu minh họa: tai nghe không dây gọn nhẹ.","price_vnd":299000,"stock":12,"source_note":"Catalog synthetic, không phải hàng/giá MoMo","active":True},
                {"id":"demo_speaker","name":"Loa mẫu B","category":"Phụ kiện mẫu","description":"Dữ liệu minh họa: loa để bàn, dùng trong phòng.","price_vnd":490000,"stock":5,"source_note":"Catalog synthetic","active":True},
                {"id":"demo_charger","name":"Bộ sạc mẫu C","category":"Phụ kiện mẫu","description":"Dữ liệu minh họa: bộ sạc di động. Chưa có giá hoặc tồn kho.","price_vnd":None,"stock":None,"source_note":"Cần cửa hàng xác nhận dữ kiện thiếu","active":True}]
            data["catalog_version"]=1
        self.store.put(wid,data,expected_version=0);self.store.set_token(wid,token)
        return self.view(wid)|{"workspace_token":token}

    def load(self,wid,version=None):
        data=self.store.get(wid)
        if not data or data.get("kind")!="sales": raise KeyError("sales_workspace_not_found")
        if version is not None and data["version"]!=version: raise ConflictError("stale_workspace_version")
        return data

    def view(self,wid):
        data=self.load(wid)
        return data|{"drafts":[d|{"stale":d["catalog_version"]!=data["catalog_version"]} for d in data["drafts"]],
                     "ai_configured":self.assistant.backend is not None,"outbound_integrations":[],"payments_connected":False}

    def save(self,data,event):
        if "workflow" in data:
            raise ReviewError("workflow_requires_versioned_service")
        data["audit"].append({"kind":event,"at":now(),"actor":"workspace_user"})
        self.store.put(data["id"],data,expected_version=data["version"])
        return self.view(data["id"])

    def product(self,wid,*,expected_version,product,product_id=None):
        data=self.load(wid,expected_version)
        value=ProductInput.model_validate(product).model_dump(mode="json")
        if product_id:
            current=next((p for p in data["products"] if p["id"]==product_id),None)
            if not current: raise KeyError("product_not_found")
            current.update(value)
        else:
            if len(data["products"])>=60: raise ReviewError("catalog_limit_60")
            data["products"].append({"id":identifier("sku"),**value})
        data["catalog_version"]+=1
        return self.save(data,"edit_catalog")

    def policies(self,wid,*,expected_version,policies):
        data=self.load(wid,expected_version);data["policies"]=policies;data["catalog_version"]+=1
        return self.save(data,"edit_policies")

    def customer(self,wid,*,expected_version,customer,customer_id=None):
        data=self.load(wid,expected_version);value=CustomerInput.model_validate(customer).model_dump(mode="json")
        if customer_id:
            current=next((c for c in data["customers"] if c["id"]==customer_id),None)
            if not current:raise KeyError("customer_not_found")
            current.update(value)
        else:
            if len(data["customers"])>=200:raise ReviewError("customer_limit_200")
            data["customers"].append({"id":identifier("customer"),**value,"created_at":now()})
        return self.save(data,"edit_customer")

    def require_customer(self,data,cid):
        if cid is not None and not any(c["id"]==cid for c in data["customers"]):raise KeyError("customer_not_found")

    async def assist(self,wid,request):
        data=self.load(wid,request["expected_version"]);self.require_customer(data,request.get("customer_id"))
        if "workflow" in data:raise ReviewError("workflow_requires_versioned_service")
        if len(data["drafts"])>=200:raise ReviewError("draft_limit_200")
        proposal=await self.assistant.generate(data,request)
        # A provider call may finish after another tab edits the catalog/customer data.
        self.load(wid,data["version"])
        evidence=[p.copy() for p in data["products"] if p["id"] in proposal["product_ids"]]
        unknown=[]
        if any(p["price_vnd"] is None for p in evidence):unknown.append("Có sản phẩm chưa có giá; cần bổ sung trước khi lập đơn.")
        if any(p["stock"] is None for p in evidence):unknown.append("Tồn kho chưa được xác nhận; chưa thể hứa có hàng.")
        if request["task"]=="care":unknown.append("Chưa kết nối vận chuyển, gửi tin hoặc hệ thống hoàn tiền; đây là phản hồi nháp.")
        draft={"id":identifier("draft"),"created_at":now(),"task":request["task"],"request":request["message"],
               "customer_id":request.get("customer_id"),"catalog_version":data["catalog_version"],"evidence_products":evidence,
               **proposal,"gaps":proposal["gaps"]+unknown,"outbound_sent":False,"requires_human_review":True}
        data["drafts"].append(draft)
        return {"workspace":self.save(data,"create_reply_draft"),"draft":draft}

    def order(self,wid,request):
        data=self.load(wid,request["expected_version"]);self.require_customer(data,request.get("customer_id"))
        if len(data["orders"])>=200:raise ReviewError("order_limit_200")
        if len({line["product_id"] for line in request["lines"]})!=len(request["lines"]):raise ReviewError("duplicate_order_product")
        lines=[];warnings=[];total=0
        for line in request["lines"]:
            product=next((p for p in data["products"] if p["id"]==line["product_id"] and p["active"]),None)
            if not product:raise KeyError("product_not_found")
            if product["price_vnd"] is None:raise ReviewError("product_price_unknown")
            quantity=line["quantity"]
            if product["stock"] is not None and quantity>product["stock"]:raise ReviewError("insufficient_stock")
            if product["stock"] is None:warnings.append(product["name"]+": chưa xác nhận tồn kho")
            subtotal=quantity*product["price_vnd"];total+=subtotal
            if total>MAX_MONEY:raise ReviewError("order_total_out_of_range")
            lines.append({"product_id":product["id"],"name":product["name"],"unit_price_vnd":product["price_vnd"],"quantity":quantity,"subtotal_vnd":subtotal})
        order={"id":identifier("order"),"status":"draft","created_at":now(),"customer_id":request.get("customer_id"),
               "lines":lines,"total_vnd":total,"currency":"VND","catalog_version":data["catalog_version"],"note":request["note"],
               "warnings":warnings,"stock_reserved":False,"payment_status":"not_connected",
               "kind":"legacy_draft","amount_basis":"items_only_legacy","payable_vnd":None,"quote_ready":False}
        data["orders"].append(order)
        return {"workspace":self.save(data,"create_order_draft"),"order":order}

    def followup(self,wid,request):
        data=self.load(wid,request["expected_version"]);self.require_customer(data,request["customer_id"])
        if len(data["followups"])>=200:raise ReviewError("followup_limit_200")
        data["followups"].append({"id":identifier("followup"),"status":"pending","created_at":now(),
            **{k:v for k,v in request.items() if k!="expected_version"}})
        return self.save(data,"create_followup")

    def edit_reply(self,wid,*,expected_version,draft_id,reply):
        data=self.load(wid,expected_version)
        draft=next((d for d in data["drafts"] if d["id"]==draft_id),None)
        if not draft:raise KeyError("draft_not_found")
        if draft["catalog_version"]!=data["catalog_version"]:raise ReviewError("draft_catalog_outdated")
        draft.update(human_reply=reply,human_edited_at=now())
        return self.save(data,"edit_reply_draft")

    def finish_followup(self,wid,*,expected_version,followup_id,status):
        data=self.load(wid,expected_version)
        item=next((t for t in data["followups"] if t["id"]==followup_id),None)
        if not item:raise KeyError("followup_not_found")
        item["status"]=status
        return self.save(data,"change_followup_status")
