from pathlib import Path
import subprocess,json,hashlib,datetime
r=Path(__file__).resolve().parents[1]
sources={
'coauthor_v1.zip':'https://drive.usercontent.google.com/download?id=1C9FCCsyY-5I7mcBHi-__R7lxHkGX_-9Q&export=download&confirm=t',
'metadata.csv':'https://docs.google.com/spreadsheets/d/1O3EXJm52TQHfFSbzVGZmNIzzdu5ow6IjnOBrGTUY02o/export?format=csv&gid=0',
'coauthor_home.html':'https://coauthor.stanford.edu/',
'coauthor_browse.html':'https://coauthor.stanford.edu/browse/',
'coauthor_paper.pdf':'https://www-cs.stanford.edu/~minalee/pdf/chi2022-coauthor.pdf',
'logging.js':'https://raw.githubusercontent.com/minalee-research/coauthor-interface/main/frontend/js/logging.js',
'editor.js':'https://raw.githubusercontent.com/minalee-research/coauthor-interface/main/frontend/js/editor.js',
'dropdown.js':'https://raw.githubusercontent.com/minalee-research/coauthor-interface/main/frontend/js/dropdown.js',
'async.js':'https://raw.githubusercontent.com/minalee-research/coauthor-interface/main/frontend/js/async.js'
}
manifest=[]
for name,url in sources.items():
 p=r/('data/raw' if name.endswith(('.zip','.csv')) else 'sources')/name
 if not p.exists() or p.stat().st_size==0:
  temp=p.with_suffix(p.suffix+'.part')
  print('DOWNLOADING',name,flush=True)
  subprocess.run(['curl','-L','--fail','--retry','2','--connect-timeout','20','--max-time','240','--silent','--show-error','-o',str(temp),url],check=True)
  temp.replace(p)
 manifest.append(dict(file=str(p.relative_to(r)),url=url,bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),retrieved_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
 print('SAVED',name,p.stat().st_size,flush=True)
 (r/'sources/source_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
print('ACQUISITION_COMPLETE',flush=True)
