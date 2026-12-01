"""Start a separate S2 server; preserve the user's 8000 server and all S1 data."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import httpx

ROOT=Path(__file__).resolve().parents[1]


def main(milestone='s2'):
    if milestone not in {'s2','s3','s4','s5','s6','samples','freshness','language-r1','data-r2','ux-r3','ops-r4','access-r4b','history-r4c','ai-a1','ai-quality','ai-language','ai-stability','ai-policy'}:raise ValueError('unsupported_demo_milestone')
    runtime=ROOT/'.runtime';runtime.mkdir(exist_ok=True);metadata=runtime/f'sales-{milestone}-server.json'
    fresh='--fresh' in sys.argv[1:]
    if fresh and metadata.exists():
        (runtime/f'sales-{milestone}-server.previous.json').write_bytes(metadata.read_bytes())
    with httpx.Client(trust_env=False,timeout=1) as client:
        if metadata.exists() and not fresh:
            old=json.loads(metadata.read_text(encoding='utf-8'))
            try:
                if old['origin'].startswith('http://127.0.0.1:') and old['origin']!='http://127.0.0.1:8000' and client.get(old['url']).status_code==200:
                    print(json.dumps(old|{'reused':True}));return 0
            except httpx.HTTPError:pass
        with socket.socket() as listener:listener.bind(('127.0.0.1',0));port=listener.getsockname()[1]
        origin=f'http://127.0.0.1:{port}'
        env=os.environ.copy();env.update(PROMOTION_DB=str(runtime/f'sales-{milestone}-demo.sqlite3'),PROMOTION_PROVIDER='ollama')
        env.pop('PROMOTION_OLLAMA_MODEL',None)
        for variable in ('PROMOTION_SALES_AI_MODEL','PROMOTION_SALES_AI_DIGEST'):env.pop(variable,None)
        if milestone in {'ai-a1','ai-quality','ai-language','ai-stability','ai-policy'}:
            env.update(PROMOTION_SALES_AI_MODEL='qwen3:4b',PROMOTION_SALES_AI_DIGEST='359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7')
        # Demo launcher is rules/fallback by default; no implicit paid calls.
        with (runtime/f'sales-{milestone}.stdout.log').open('a',encoding='utf-8') as out,(runtime/f'sales-{milestone}.stderr.log').open('a',encoding='utf-8') as err:
            child=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port),'--no-access-log','--no-proxy-headers'],cwd=ROOT,env=env,
                stdout=out,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        try:
            end=time.monotonic()+15
            while time.monotonic()<end:
                if child.poll() is not None:raise RuntimeError('s2_demo_exited')
                try:
                    if client.get(origin+'/ready').status_code==200:break
                except httpx.HTTPError:pass
                time.sleep(.1)
            else:raise RuntimeError('s2_demo_not_ready')
        except Exception:
            child.terminate();child.wait(timeout=5);raise
    result={'url':origin+('/sales-care' if milestone=='s4' else '/sales-data' if milestone in {'data-r2','history-r4c'} else '/sales-access' if milestone=='access-r4b' else '/sales-consult'),'origin':origin,'pid':child.pid,'database':f'.runtime/sales-{milestone}-demo.sqlite3','mode':'rules_or_fallback_no_paid_calls'}
    if milestone in {'ai-quality','ai-language','ai-stability','ai-policy'}:result['mode']='local_ai_zero_api_cost'
    metadata.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');print(json.dumps(result));return 0


if __name__=='__main__':raise SystemExit(main())
