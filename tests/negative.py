"""Mutation tests. Operates only on disposable copies."""
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import redirect_stdout
from io import StringIO
import csv, shutil, zipfile
import check as v
source=v.root
def reject(call,label):
    try:
        with redirect_stdout(StringIO()):call()
    except ValueError as e:
        if label not in str(e):raise
        return
    raise AssertionError(label)
with TemporaryDirectory() as t:
    v.root=Path(t)/'tests'
    for folder in ['docs','plugin','dist','tests']:
        shutil.copytree(source.parent/folder,Path(t)/folder)
    shutil.copyfile(source.parent/'LICENSE',Path(t)/'LICENSE')
    contract=v.load('contract.json')
    version=contract['version']
    for file,old,new,message in [
        ('Acceptance-0.5.md','FR-40','FR-99','criteria'),
        ('Product-Conference-Selector-PRD.md',f'"version": "{version}"','"version": "0.0.0"','PRD manifests'),
        ('SKILL.md','Exclude it whenever discovered.','','bundle'),
        ('sources.md','ProductCamp','Changed','bundle')]:
        p=v.locate(file)
        initial=p.read_bytes()
        if old.encode() not in initial:raise AssertionError(file)
        p.write_bytes(initial.replace(old.encode(),new.encode()))
        reject(v.validate,message)
        p.write_bytes(initial)
    # Corrupt source and ZIP together to exercise the contract beyond byte equality.
    archive=Path(t)/'dist'/f'Product-Conference-Selector-{version}.zip'
    initial=archive.read_bytes()
    with zipfile.ZipFile(archive) as z:files={f:z.read(f) for f in z.namelist()}
    skill=v.locate('SKILL.md').relative_to(Path(t)/'plugin').as_posix()
    for file,old,new,message in [
        ('.app.json',b'asdk_app_',b'wrong_app_','app mapping'),
        ('.codex-plugin/plugin.json',b'./.mcp.json',b'./mcp.json','compatibility manifest'),
        ('.mcp.json',b'confcal.rpa.icu',b'example.invalid','compatibility MCP'),
        ('mcp.json',b'mcp:read',b'mcp:write','MCP changed'),
        (skill,contract['mcp_ownership'].encode(),b'','tool ownership')]:
        p=Path(t)/'plugin'/file
        originals={p:files[file]}
        if file==skill:
            # Keep the embedded skill in sync so only the ownership rule can reject this case.
            prd=v.locate('Product-Conference-Selector-PRD.md')
            originals[prd]=prd.read_bytes()
        for path,data in originals.items():
            if old not in data:raise AssertionError(path)
            path.write_bytes(data.replace(old,new,1))
        with zipfile.ZipFile(archive,'w') as z:
            for f,data in files.items():z.writestr(f,p.read_bytes() if f==file else data)
        reject(v.validate,message)
        for path,data in originals.items():path.write_bytes(data)
    archive.write_bytes(initial)
    with (source/'archive.csv').open(encoding='utf-8') as inp:orig=list(csv.DictReader(inp))
    for i,col,value,label in [(2,'ranking','BCA','blocked'),(1,'advice','B','leader'),(11,'s','110','s/ask'),(4,'advice','A','conditional')]:
        rows=[x.copy() for x in orig]
        next(r for r in rows if int(r['case'])==i)[col]=value
        f=v.root/'altered.csv'
        with f.open('w',encoding='utf-8',newline='') as out:
            w=csv.DictWriter(out,list(rows[0]));w.writeheader();w.writerows(rows)
        reject(lambda:v.replay(f),label)
print('PASS 13 negative controls')
