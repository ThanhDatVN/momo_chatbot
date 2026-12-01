"""Build the Sales S7 PDF/source preparation, never submit or invent external gates."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
from html import escape
import hashlib,json,os,re,zipfile
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph,Table,TableStyle
from pypdf import PdfReader

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/sales-s7'
EVIDENCE=ROOT/'evaluation/results/sales-s7'
VERSION='sales-0.3.0-s7-prep.1'
INK=HexColor('#282331');MUTED=HexColor('#665c6b');PINK=HexColor('#a50064')
LAYOUT=[]


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def write(p,data):p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def fonts():
    pairs=[(os.getenv('PROMOTION_PDF_FONT'),os.getenv('PROMOTION_PDF_FONT_BOLD')),('C:/Windows/Fonts/arial.ttf','C:/Windows/Fonts/arialbd.ttf'),('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf')]
    for normal,bold in pairs:
        if normal and bold and Path(normal).is_file() and Path(bold).is_file():
            pdfmetrics.registerFont(TTFont('SalesBody',normal));pdfmetrics.registerFont(TTFont('SalesBold',bold));return
    raise RuntimeError('Unicode TrueType font required; set PROMOTION_PDF_FONT and PROMOTION_PDF_FONT_BOLD')


def text(c,s,x,y,width,*,size=18,bold=False,color=INK,leading=None,page='guide',minimum=65):
    s=escape(s.replace('–','-').replace('—','-')).replace('\n','<br/>')
    p=Paragraph(s,ParagraphStyle('Sales',fontName='SalesBold' if bold else 'SalesBody',fontSize=size,leading=leading or size*1.35,textColor=color))
    _,height=p.wrap(width,2000)
    if y-height<minimum:raise ValueError(f'Overflow {page}: y={y}, h={height}, text={s[:60]}')
    p.drawOn(c,x,y-height);LAYOUT.append({'page':page,'bbox':[x,y-height,x+width,y],'text':s,'size':size});return y-height


def guide():
    data=read(OUT/'guide-content.json');c=canvas.Canvas(str(OUT/'huong-dan-sales.pdf'),pagesize=(595.2756,841.8898),invariant=1)
    c.setTitle('Trợ lý bán hàng - hướng dẫn BGK - bản chuẩn bị')
    y=text(c,data['title'],40,802,515,size=29,bold=True,color=INK)
    y=text(c,data['subtitle'],40,y-6,515,size=13,color=MUTED)
    y=text(c,data['status'],40,y-16,515,size=10,bold=True,color=PINK)
    y=text(c,data['intro'],40,y-9,515,size=10.1,leading=13.5)
    for heading,body in data['sections']:
        y=text(c,heading,40,y-13,515,size=11.7,bold=True,color=PINK)
        y=text(c,body,40,y-5,515,size=10.1,leading=13.5)
    text(c,data['footer'],40,40,515,size=8,leading=10.5,color=MUTED,minimum=16)
    c.linkURL('https://techday.momo.vn/content/exam.json',(40,17,555,40),relative=0,thickness=0)
    c.showPage();c.save()


def table(c,data,y,index):
    cols=data['columns'];rows=[cols]+data['rows'];widths=[852/len(cols)]*len(cols)
    if len(cols)==3:widths=[320,205,327]
    wrapped=[]
    for i,row in enumerate(rows):
        wrapped.append([Paragraph(escape(v),ParagraphStyle('cell',fontName='SalesBold' if i==0 else 'SalesBody',fontSize=16.5 if len(rows)>4 else 18,leading=22.5,textColor=PINK if i==0 else INK)) for v in row])
    t=Table(wrapped,colWidths=widths,hAlign='LEFT')
    t.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),0),('RIGHTPADDING',(0,0),(-1,-1),22),('TOPPADDING',(0,0),(-1,-1),10),('BOTTOMPADDING',(0,0),(-1,-1),11),('LINEBELOW',(0,0),(-1,0),.7,PINK),('LINEBELOW',(0,1),(-1,-1),.3,HexColor('#d7d0d9'))]))
    _,height=t.wrap(852,1000)
    if y-height<145:raise ValueError('Table overflow on slide '+str(index))
    t.drawOn(c,54,y-height);LAYOUT.append({'page':index,'bbox':[54,y-height,906,y],'type':'data_table'});return y-height


def slides():
    items=read(OUT/'slides-content.json')['slides'];c=canvas.Canvas(str(OUT/'slide-sales.pdf'),pagesize=(960,540),invariant=1)
    c.setTitle('Trợ lý bán hàng - Sales S7 - bản chuẩn bị')
    for i,s in enumerate(items,1):
        if s.get('layout')=='cover':
            y=text(c,s['title'],54,478,790,size=55,bold=True,leading=61,page=i)
            y=text(c,s['subtitle'],57,y-30,800,size=25,leading=32,page=i)
            y=text(c,s['body'][0],57,y-28,800,size=17,color=MUTED,page=i)
            text(c,s['body'][1],57,y-17,800,size=18,bold=True,color=PINK,page=i)
        else:
            y=text(c,s['title'],54,493,852,size=31,bold=True,leading=38,page=i)-22
            if 'table' in s:y=table(c,s['table'],y,i)-14
            if 'steps' in s:
                for number,title,body in s['steps']:
                    text(c,number,54,y,60,size=25,bold=True,color=PINK,page=i)
                    y=text(c,title,135,y,765,size=22,bold=True,leading=28,page=i)
                    y=text(c,body,135,y-5,765,size=18,leading=24,page=i)-21
            for p in s.get('body',[]):
                y=text(c,p,54,y,852,size=17 if 'table' in s else 21,leading=23 if 'table' in s else 29,page=i)-18
        text(c,s['source'],54,58,852,size=9.5,leading=12,color=MUTED,page=i,minimum=29)
        for n,url in enumerate(s.get('source_urls',[])):
            c.linkURL(url,(54+n*270,30,306+n*270,58),relative=0,thickness=0)
        c.setFont('SalesBody',9);c.setFillColor(MUTED);c.drawRightString(906,18,f'{i}/{len(items)} · Sales S7')
        c.showPage()
    c.save()


def source_files():
    allowed_ext={'.py','.js','.cjs','.mjs','.html','.css','.json','.jsonl','.md','.yaml','.yml','.txt','.lock','.ndjson'}
    paths=[]
    for folder in ('app','tests','data_tools','evaluation','schemas','examples','topic','data','third_party','scripts','deploy'):
        for p in (ROOT/folder).rglob('*'):
            if not p.is_file() or any(part in {'.runtime','.git','.aws','.agents','.codex','.venv','venv','node_modules','__pycache__'} for part in p.parts):continue
            if p.is_relative_to(EVIDENCE):continue
            if p.suffix not in allowed_ext and not p.name.endswith('.example'):continue
            if p.name.startswith('.env') and p.name not in {'.env.production.example','.env.sales.example'}:continue
            paths.append(p)
    paths += [ROOT/name for name in ('HANDOFF.md','THIRD_PARTY_NOTICES.md','requirements.lock','requirements-artifacts.lock','package.json','package-lock.json','Dockerfile','.dockerignore','.gitignore')]
    # Explicit authoring source allowlist; no PDFs, videos or manifest self-hash cycles.
    paths += [OUT/name for name in ('README.md','ASSETS.md','video-plan.md','guide-content.json','slides-content.json','RUNBOOK.md')]
    paths += [EVIDENCE/name for name in ('official-requirements.json','s7-gates.json','archived-artifacts-review.json','pdf-visual-review.json')]
    return sorted(set(paths))


def source_zip():
    payload={p.relative_to(ROOT).as_posix():(p.read_bytes(),p.relative_to(ROOT).as_posix()) for p in source_files()}
    payload['README.md']=((OUT/'README.md').read_bytes(),'output/sales-s7/README.md')
    payload['ASSETS.md']=((OUT/'ASSETS.md').read_bytes(),'output/sales-s7/ASSETS.md')
    entries=[];secrets=[os.getenv(k,'').encode() for k in ('OPENAI_API_KEY','AWS_SECRET_ACCESS_KEY') if len(os.getenv(k,''))>=16]
    with zipfile.ZipFile(OUT/'source-sales.zip','w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name,(content,origin) in sorted(payload.items()):
            if re.search(rb'sk-(?:proj-)?[A-Za-z0-9_-]{35,}',content) or any(secret in content for secret in secrets):raise ValueError('Potential credential in source: '+name)
            entry=zipfile.ZipInfo(name,date_time=(2026,11,28,0,0,0));entry.compress_type=zipfile.ZIP_DEFLATED;z.writestr(entry,content)
            entries.append({'path':name,'source_path':origin,'sha256':hashlib.sha256(content).hexdigest(),'bytes':len(content)})
        z.writestr('SOURCE-MANIFEST.json',json.dumps({'package_version':VERSION,'status':'PREPARED_INCOMPLETE','public_url':None,'submitted':False,'runtime_labels_separated':True,'files':entries},ensure_ascii=False,indent=2))
    return entries


def main():
    OUT.mkdir(parents=True,exist_ok=True);EVIDENCE.mkdir(parents=True,exist_ok=True)
    s6=read(ROOT/'evaluation/results/sales-s6/report.json')
    if not s6['technical_local_passed']:raise ValueError('S6 local checks must pass before preparing S7')
    requirements=read(EVIDENCE/'official-requirements.json')
    if requirements['submission_deadline']!='2026-12-03T23:59:59+07:00':raise ValueError('Review changed official requirements')
    # Preserve working links when copying topic-owned runbooks into the artifact folder.
    def artifact_links(content):
        def resolve(match):
            label,target=match.groups()
            if target.startswith(('https://','http://','#')):return match.group(0)
            return '['+label+']('+os.path.relpath((ROOT/'topic'/target).resolve(),OUT).replace('\\','/')+')'
        return re.sub(r'\[([^\]]+)\]\(([^)]+)\)',resolve,content)
    operational=(ROOT/'topic/sales-s6-runbook.md').read_text(encoding='utf-8')
    final=(ROOT/'topic/sales-s7-submission.md').read_text(encoding='utf-8').split('## Runbook duy trì truy cập bản chốt',1)[1]
    (OUT/'RUNBOOK.md').write_text('# Runbook Sales S7 · PREPARED_INCOMPLETE\n\nChưa có host/URL/model thật; nội dung dưới là bước operator cần thực hiện. Không tự nộp hoặc chấp nhận điều khoản.\n\n'+artifact_links(operational)+'\n## Runbook duy trì truy cập bản chốt\n'+artifact_links(final),encoding='utf-8')
    fonts();guide();slides();write(EVIDENCE/'pdf-layout.json',LAYOUT)
    source=source_zip();g=PdfReader(OUT/'huong-dan-sales.pdf');s=PdfReader(OUT/'slide-sales.pdf')
    assert len(g.pages)==1 and len(s.pages)<=10
    files={p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in sorted(OUT.iterdir()) if p.is_file() and p.name!='manifest.json'}
    manifest={'package_version':VERSION,'app_version':'0.3.0','prepared_at':datetime.now(timezone(timedelta(hours=7))).isoformat(),
        'status':'PREPARED_INCOMPLETE','ready_to_submit':False,'submitted':False,'terms_accepted':False,'public_url':None,
        'local_demo_url':'http://127.0.0.1:53599/sales-consult','guide':{'pages':len(g.pages),'paper':'A4','public_url_verified':False},
        'slides':{'pages':len(s.pages),'format':'PDF','authoring_source':'slides-content.json'},
        'video':{'present':False,'capture_verified':False,'duration_seconds':None,'screenplay_seconds':170,'reason':'Browser access host unavailable; no actual product footage'},
        'gates':s6['gates'],'official_requirements_sha256':sha(EVIDENCE/'official-requirements.json'),'s6_evidence_sha256':sha(ROOT/'evaluation/results/sales-s6/report.json'),
        'source_files':len(source),'source_allowlist':'scripts/build_sales_submission.py:source_files','files':files,
        'open_gates':['working public HTTPS URL and external access/demo verification','real model/core AI evidence and independent review','browser/real external-user session','container/host restart and backup/restore','actual product MP4 <=180 seconds','team registration/rights/identity/operating owner and final submission confirmation'],
        'visual_review_status':'agent inspected 10 rendered PDF pages; not product browser or independent human review',
        'visual_review_evidence':'evaluation/results/sales-s7/pdf-visual-review.json','submission_action_performed':False}
    write(OUT/'manifest.json',manifest)
    print(json.dumps({'status':manifest['status'],'guide_pages':len(g.pages),'slide_pages':len(s.pages),'source_files':len(source),'public_url':None,'video_present':False},indent=2))


if __name__=='__main__':main()
