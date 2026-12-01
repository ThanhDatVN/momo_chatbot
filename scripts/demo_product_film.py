"""Local-only, read-only product presentation. Editorial text is outside the product UI."""
import json
import os
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.demo_kit import RUNTIME, DB, PIN, dump
RUN=RUNTIME/'product-film'
OUT=ROOT/'output/momo-product-2026-12-01'


def create_app():
    os.environ['PROMOTION_DB']=str(DB)
    from scripts import demo_full_review as review
    review.OUT=OUT;review.RUN=RUN
    app=review.create_app()
    from fastapi import Request,HTTPException
    from fastapi.responses import FileResponse
    original=next(r.endpoint for r in app.routes if getattr(r,'path','')=='/review/case/{id}')
    chapters=json.loads((OUT/'chapters.json').read_text(encoding='utf-8'))['chapters']
    for c in chapters:
        if c['id']=='role_viewer':c['captions'][1]='Quyền đọc được tách khỏi quyền ghi. Người bán xử lý từng bước; các giao dịch bên ngoài chưa được kết nối.'
        if c['id']=='ai_natural':c['captions'][1]='AI local đã tạo bản tóm tắt và nháp trả lời. Người bán đối chiếu nguồn trước khi sử dụng nội dung.'
    dump(OUT/'chapters.json',{'chapters':chapters,'fictional':True,'audio':False,'scope':'59 prepared entrypoints shown in the real product UI'})
    state={'running':False,'ready':False,'finished':False,'id':None,'index':-1,'phase':0,'error':None}
    @app.get('/presentation')
    def presentation():return FileResponse(ROOT/'scripts/product-presentation.html',headers={'Cache-Control':'no-store'})
    @app.get('/film/chapters')
    def listing():return chapters
    @app.get('/film/case/{id}')
    def case(id:str):
        row=original(id);doc=app.state.consultations.store.get(row['session']['id'])
        row['session']['name']=doc['name']
        if row['page']=='/sales-consult':
            if row['group']=='Nhu cầu':row['focus']=['#messages','#need-profile']
            elif row['group']=='Tương thích':row['focus']=['#need-profile','#choices']
            else:row['focus']=['#quote-workbench','#quote-summary']
        if id=='ai_natural':row['focus']=['#ai-summary','#ai-reply']
        if id=='quote_lifecycle':row['focus']=['#quote-diff','#quote-order']
        if id=='today_tasks':row['focus']=['#today-desk','#desk-rows']
        if row['page']=='/sales-data':row['focus']=['#data-content','#data-records']
        if row['page']=='/sales-access':row['focus']=['#access-main','#access-members']
        return row
    @app.get('/film/state')
    def getstate():return state
    @app.post('/film/state')
    async def setstate(request:Request):
        body=await request.json()
        if set(body)-{'running','ready','finished','id','index','phase','error','visible_target','elapsed'}:raise HTTPException(422)
        if body.get('id') is not None and body.get('id') not in {c['id'] for c in chapters}:raise HTTPException(422)
        state.update(body)
        with (RUN/'events.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(state,ensure_ascii=False)+'\n')
        return {'ok':True}
    return app


if __name__=='__main__':
    import socket,subprocess,time,httpx
    RUN.mkdir(parents=True,exist_ok=True);OUT.mkdir(parents=True,exist_ok=True)
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    env=os.environ.copy();env.update(PROMOTION_DB=str(DB),PROMOTION_SALES_AI_MODEL='qwen3:4b',PROMOTION_SALES_AI_DIGEST=PIN)
    with (RUN/'stdout.log').open('a') as out,(RUN/'stderr.log').open('a') as err:
        p=subprocess.Popen([sys.executable,'-m','uvicorn','scripts.demo_product_film:create_app','--factory','--host','127.0.0.1','--port',str(port),'--no-access-log'],cwd=ROOT,env=env,stdout=out,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW)
    meta={'origin':f'http://127.0.0.1:{port}','url':f'http://127.0.0.1:{port}/presentation','pid':p.pid}
    for _ in range(100):
        try:
            if httpx.get(meta['url'],trust_env=False,timeout=1).status_code==200:break
        except httpx.HTTPError:pass
        time.sleep(.1)
    else:raise RuntimeError('Product film server failed')
    dump(RUN/'server.json',meta);print(json.dumps(meta))
