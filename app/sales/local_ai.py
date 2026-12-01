"""Explicit local-only Ollama transport. Paid providers and cloud models are not accepted."""
import json
import os
import re
from dataclasses import dataclass

import httpx

from app.extraction.models import ExtractionError
from app.extraction.providers import Completion
from app.sales.consult_models import NeedProposal


@dataclass(frozen=True)
class LocalCompletion(Completion):
    load_ms:int=0
    prompt_ms:int=0
    generation_ms:int=0


class LocalSalesBackend:
    provider='ollama'
    model_result=True
    local_only=True
    timeout_s=90

    def __init__(self,model,expected_digest=None,*,transport=None):
        if not re.fullmatch(r'[A-Za-z0-9_.-]+:[A-Za-z0-9_.-]+',model) or model.endswith(':cloud'):
            raise ValueError('local_model_name_required')
        if expected_digest and not re.fullmatch(r'[a-f0-9]{64}',expected_digest):raise ValueError('invalid_model_digest')
        self.model=model;self.expected_digest=expected_digest;self.transport=transport

    def fingerprint(self):
        return {'provider':self.provider,'model':self.model,'model_digest':self.expected_digest,
                'model_result':True,'transport':'local-sales-json-1','input_rate':'0','output_rate':'0'}

    def price(self,input_tokens,output_tokens):return 0

    async def status(self):
        result={'configured':True,'provider':self.provider,'model':self.model,'local_only':True,
                'ready':False,'reason':None,'expected_digest':self.expected_digest,'model_result':self.model_result}
        try:
            async with httpx.AsyncClient(trust_env=False,transport=self.transport,timeout=3) as client:
                response=await client.get('http://127.0.0.1:11434/api/tags');response.raise_for_status()
                item=next((m for m in response.json()['models'] if m['name']==self.model),None)
                if item is None:result['reason']='local_model_missing'
                elif self.expected_digest and item['digest']!=self.expected_digest:result['reason']='local_model_changed'
                else:
                    shown=await client.post('http://127.0.0.1:11434/api/show',json={'model':self.model});shown.raise_for_status();metadata=shown.json()
                    if metadata.get('remote_host') or metadata.get('remote_model') or metadata.get('details',{}).get('format')!='gguf':result['reason']='local_model_not_local'
                    else:result.update(ready=True,model_digest=item['digest'])
        except (httpx.HTTPError,ValueError,KeyError,TypeError):result['reason']='local_model_unavailable'
        return result

    async def complete(self,messages,*,max_output_tokens,timeout_s,schema=None):
        status=await self.status()
        if not status['ready']:raise ExtractionError(status['reason'])
        # A byte bound is conservative for tokenization and leaves room for output.
        if len(json.dumps(messages,ensure_ascii=False).encode())+max_output_tokens+512>8192:
            raise ExtractionError('local_context_too_large')
        payload={'model':self.model,'messages':messages,'stream':False,'think':False,
                 'format':schema or NeedProposal.model_json_schema(),'keep_alive':'5m',
                 'options':{'temperature':0.7,'top_p':0.8,'top_k':20,'num_ctx':8192,'num_predict':max_output_tokens}}
        try:
            async with httpx.AsyncClient(trust_env=False,transport=self.transport,timeout=min(timeout_s,90)) as client:
                async with client.stream('POST','http://127.0.0.1:11434/api/chat',json=payload) as response:
                    if response.status_code!=200:raise ExtractionError('local_model_http_error')
                    raw=bytearray()
                    async for chunk in response.aiter_bytes():
                        raw.extend(chunk)
                        if len(raw)>1_000_000:raise ExtractionError('local_model_response_too_large')
            result=json.loads(raw);text=result['message']['content']
            counts=[result.get('prompt_eval_count'),result.get('eval_count')]
            if not isinstance(text,str) or any(type(v) is not int or v<0 for v in counts):raise ValueError
            return LocalCompletion(text,*counts,'complete' if result.get('done') and result.get('done_reason')=='stop' else 'truncated',
                **{field:max(0,int(result.get(key,0)))//1_000_000 for field,key in
                   (('load_ms','load_duration'),('prompt_ms','prompt_eval_duration'),('generation_ms','eval_duration'))})
        except httpx.TimeoutException:raise ExtractionError('local_model_timeout') from None
        except httpx.HTTPError:raise ExtractionError('local_model_unavailable') from None
        except (ValueError,KeyError,TypeError):raise ExtractionError('local_model_invalid_response') from None


def configured_local_backend():
    model=os.getenv('PROMOTION_SALES_AI_MODEL','')
    if model and not os.getenv('PROMOTION_SALES_AI_DIGEST'):raise ValueError('local_model_digest_required')
    return LocalSalesBackend(model,os.getenv('PROMOTION_SALES_AI_DIGEST') or None) if model else None
