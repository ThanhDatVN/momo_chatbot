"""Verify every packaged source hash, then boot that extracted source on a fresh DB."""
from hashlib import sha256
import json,os,subprocess,sys,zipfile,uuid
from scripts.prepare_current_submission import ROOT,RUN,FILES,EXTRA,dump


def main():
    archive=FILES/'04-ma-nguon.zip';suffix=uuid.uuid4().hex[:8];dest=RUN/('source-smoke-'+suffix);dest.mkdir()
    assert dest.resolve().is_relative_to(ROOT.resolve())
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        manifest=json.loads(z.read('SOURCE-MANIFEST.json'))
        for row in manifest['files']:
            name=row['path'];assert not name.startswith('/') and '..' not in name.split('/')
            assert sha256(z.read(name)).hexdigest()==row['sha256'],name
        assert all(not any(x in name.split('/') for x in ('.runtime','node_modules','.venv','.aws','.codex','.git')) for name in z.namelist())
        z.extractall(dest)
    env=os.environ.copy();env.update(PROMOTION_DB=str(RUN/('source-smoke-'+suffix+'.sqlite3')))
    for key in ('PYTHONPATH','PROMOTION_SALES_AI_MODEL','PROMOTION_SALES_AI_DIGEST','OPENAI_API_KEY'):env.pop(key,None)
    program="from fastapi.testclient import TestClient; from app.main import app; c=TestClient(app); paths=['/sales-consult','/sales-care','/sales-data','/sales-access','/assets/sales-shell.css']; assert all(c.get(p).status_code==200 for p in paths); assert 'class=\"brand\"' in c.get('/sales-consult').text; print('Extracted source boot and five HTTP resources passed')"
    process=subprocess.run([sys.executable,'-c',program],cwd=dest,env=env,capture_output=True,text=True,encoding='utf-8',timeout=60,creationflags=subprocess.CREATE_NO_WINDOW)
    (RUN/'source-smoke.log').write_text(process.stdout+process.stderr,encoding='utf-8')
    assert process.returncode==0,process.stdout+process.stderr
    report={'passed':True,'source_sha256':sha256(archive.read_bytes()).hexdigest(),'source_files':len(manifest['files']),'all_source_hashes_verified':True,'zip_crc_passed':True,'extracted_source_booted':True,'fresh_database':True,'http_resources_checked':5,'clean_dependency_install_performed':False,'uses_existing_locked_environment':True}
    dump(EXTRA/'source-checks.json',report);print(json.dumps(report))


if __name__=='__main__':main()
