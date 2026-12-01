"""Serve only the public artifact folder on loopback for playback verification."""
import json,subprocess,socket,sys,time
from scripts.prepare_current_submission import ROOT,RUN,OUT,dump


def create_app():
    from fastapi import FastAPI,Request
    from fastapi.responses import Response
    from fastapi.staticfiles import StaticFiles
    app=FastAPI(docs_url=None,redoc_url=None)
    @app.middleware('http')
    async def local_only(request:Request,call_next):
        if request.url.hostname not in ('127.0.0.1','localhost'):return Response(status_code=403)
        return await call_next(request)
    app.mount('/',StaticFiles(directory=OUT,html=True),name='bundle')
    return app


if __name__=='__main__':
    import httpx
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    with (RUN/'delivery-server.log').open('a') as log:
        child=subprocess.Popen([sys.executable,'-m','uvicorn','scripts.serve_current_submission:create_app','--factory','--host','127.0.0.1','--port',str(port),'--no-access-log'],cwd=ROOT,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
    meta={'origin':f'http://127.0.0.1:{port}','url':f'http://127.0.0.1:{port}/INDEX.html','pid':child.pid}
    for _ in range(100):
        try:
            if httpx.get(meta['origin']+'/README.md',trust_env=False,timeout=1).status_code==200:break
        except httpx.HTTPError:pass
        time.sleep(.1)
    else:raise RuntimeError('Artifact server failed')
    dump(RUN/'delivery-server.json',meta);print(json.dumps(meta))
