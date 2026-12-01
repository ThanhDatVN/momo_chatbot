import asyncio
import json
from app.extraction.providers import Completion


class LocalAIFake:
    provider='test_double';model='local_ai_fixture_not_real';model_result=False;local_only=True;timeout_s=15
    def __init__(self):self.prompts=[];self.reply=None;self.after=None;self.bad_quote=False;self.block=None;self.entered=None
    def fingerprint(self):return {'provider':self.provider,'model':self.model,'fixture':True}
    def price(self,i,o):return 0
    async def status(self):return {'configured':True,'ready':True,'provider':self.provider,'model':self.model,'local_only':True,'model_result':False}
    async def complete(self,messages,*,schema=None,**kwargs):
        self.prompts.append(messages)
        if self.entered:self.entered.set()
        if self.block:await self.block.wait()
        if self.after:self.after()
        if schema is None:return Completion('{"updates":[]}',20,10)
        if 'message_id' in schema['properties']:
            payload=json.loads(messages[-1]['content'])
            updates={u['field']:{k:u[k] for k in ('value','status')} for u in payload['grounded_candidates']}
            # Deliberate bad outputs for DOM diagnostics, only in this test double.
            if '[FIXTURE_OMIT_FIELDS]' in payload['message']['text']:
                for field in ('product_type','use_case'):updates.pop(field,None)
            if '[FIXTURE_UNSUPPORTED_AMOUNT]' in payload['message']['text']:updates['budget_vnd']={'value':350000,'status':'known'}
            return Completion(json.dumps({'message_id':payload['message']['id'],'updates':updates}),50,60)
        cards=json.loads(messages[-1]['content'])['source_cards'];message=next(c for c in cards if c['kind']=='message')
        contract=json.loads(messages[-1]['content'])['reply_contract']
        proposal={'summary':'Khách có nhu cầu cần được làm rõ.','next_question':contract.get('question',''),
            'reply':self.reply or contract.get('text','Chào bạn! Shop cần làm rõ nhu cầu trước khi xác nhận sản phẩm và tổng tiền.'),
            'citations':[message['id']],
            'suggestions':[{'field':'preference','value':'gọn nhẹ','status':'known','constraint':'preference',
                'message_id':message['value']['message_id'],'quote':'not in message' if self.bad_quote else message['value']['text']}]}
        if contract['mode']=='stopped' or json.loads(messages[-1]['content']).get('policy_review'):proposal['suggestions']=[]
        return Completion(json.dumps(proposal,ensure_ascii=False),100,140)
