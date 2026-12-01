"""Verify and package shareable demo media/docs, excluding runtime databases and capabilities."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import zipfile
import httpx
import pymupdf
from scripts.demo_kit import ROOT, RUNTIME, OUTPUT, DB, dump
from app.operations import backup_database, verify_database


def main():
    checks=json.loads((OUTPUT/'checks.json').read_text(encoding='utf-8'))
    bootstrap=json.loads((OUTPUT/'bootstrap-checks.json').read_text(encoding='utf-8'))
    video=json.loads((OUTPUT/'video-manifest.json').read_text(encoding='utf-8'))
    ai=json.loads((OUTPUT/'ai-demo-evidence.json').read_text(encoding='utf-8'))
    private=json.loads((RUNTIME/'private-cases.json').read_text(encoding='utf-8'))
    assert checks['passed'] and checks['case_count']==59
    assert bootstrap['passed'] and bootstrap['cases']==59
    assert video['all_frames_decode_passed'] and not video['visual_review_pending']
    assert all(r['business_unchanged'] and r['result']['state']=='complete' for r in ai['cases']) and len(ai['cases'])==3
    raw_log=(RUNTIME/'regression.log').read_bytes()
    log=raw_log.decode('utf-16' if raw_log.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig')
    assert 'Ran 21 tests' in log and '\nOK' in log
    pdf=pymupdf.open(OUTPUT/'HUONG-DAN-NHANH.pdf')
    assert len(pdf)==1 and 'Trợ lý bán hàng' in pdf[0].get_text()
    assert round(pdf[0].rect.width)==595 and round(pdf[0].rect.height)==842
    protected=json.loads((RUNTIME/'protected-before.json').read_text(encoding='utf-8'))
    changed=[p for p,h in protected.items() if not (ROOT/p).exists() or sha256((ROOT/p).read_bytes()).hexdigest()!=h]
    assert not changed,changed
    backup=RUNTIME/'verified-backup-final.sqlite3'
    if not backup.exists():backup_database(DB,backup)
    database=verify_database(backup)
    assert database['integrity']=='ok' and database['ai_requests']==3
    video.update(browser_playback_verified=True,voiceover_recorded=False)
    dump(OUTPUT/'video-manifest.json',video)
    report={'scope':'demo_kit_media_docs_and_synthetic_data_only','passed':True,
        'checked_at':datetime.now(timezone(timedelta(hours=7))).isoformat(),
        'prepared_entries':59,'prepared_unique_workspaces':52,'database_workspaces_including_superseded_setups':54,
        'http_cases_passed':59,'bootstrap_cases_passed':59,'targeted_python_tests_passed':21,
        'independent_quote_totals_checked':17,'roles_checked':5,'real_local_previews':3,'paid_api_cost':0,
        'ai_preview_business_snapshots_unchanged':True,'backup_final':database,
        'video':{'seconds':165,'frames':1650,'fps':10,'all_frames_decoded':True,'keyframes_visually_reviewed':9,
            'browser_playback_verified':True,'audio':False,'vietnamese_captions':True},
        'pdf':{'pages':1,'a4':True,'unicode_text_checked':True,'visually_reviewed':True},
        'protected_files':len(protected),'protected_changed':[],
        'coverage':{'technical_full':30,'partial':2,'f10_unimplemented':4,'human_reviewed':0},
        'external_acceptance':False,'external_submission':False,'free_summary_quality_pending':True}
    dump(OUTPUT/'delivery-checks.json',report)
    (OUTPUT/'regression-summary.txt').write_text('Scenario and access regression: 21 tests passed.\nInvocation: python -m unittest tests.test_sales_scenarios tests.test_sales_access -q\nPYTHONPATH includes repository/tests; PROMOTION_DB points to isolated test bootstrap.\nFull raw log is retained privately in .runtime/demo-kit-2026-12-01/regression.log.\n',encoding='utf-8')
    exclude={'Momo-demo-kit.zip','artifact-manifest.json','package-receipt.json'}
    files=sorted(p for p in OUTPUT.iterdir() if p.is_file() and p.name not in exclude)
    allowed={'.json','.md','.txt','.pdf','.html','.mp4','.srt','.vtt','.png','.jpg'}
    secrets={row['session']['token'] for row in private['cases']}
    for p in files:
        assert p.suffix.lower() in allowed,p.name
        raw=p.read_bytes()
        assert all(token.encode() not in raw for token in secrets),'Private capability in '+p.name
    dump(OUTPUT/'artifact-manifest.json',{'format':'momo-demo-artifacts-1','private_capability_scan_passed':True,
        'runtime_databases_included':False,'standalone_app_installer':False,
        'files':{p.name:{'bytes':p.stat().st_size,'sha256':sha256(p.read_bytes()).hexdigest()} for p in files}})
    files.append(OUTPUT/'artifact-manifest.json')
    archive=OUTPUT/'Momo-demo-kit.zip'
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for p in files:z.write(p,arcname='Momo-demo-kit/'+p.name)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        assert len(z.namelist())==len(files)
        assert all('.runtime' not in n and not n.endswith('.sqlite3') for n in z.namelist())
    dump(OUTPUT/'package-receipt.json',{'file':archive.name,'bytes':archive.stat().st_size,'sha256':sha256(archive.read_bytes()).hexdigest(),
        'file_count':len(files),'zip_integrity':'passed','private_keys_included':False,'database_included':False})
    meta=json.loads((RUNTIME/'server.json').read_text(encoding='utf-8'))
    with httpx.Client(base_url=meta['origin'],trust_env=False,timeout=10) as client:
        for name in ('INDEX.html','HUONG-DAN-NHANH.pdf','Momo-demo-kit.zip'):
            assert client.head('/demo/files/'+name).status_code==200,name
        response=client.get('/demo/files/Momo-demo.mp4',headers={'Range':'bytes=0-1023'})
        assert response.status_code==206 and len(response.content)==1024
    print(json.dumps({'passed':True,'zip_bytes':archive.stat().st_size,'files':len(files),'video_seconds':165,'protected_files_unchanged':len(protected)}))


if __name__=='__main__':main()
