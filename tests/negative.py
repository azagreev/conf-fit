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
    for file,old,new,message in [
        ('Acceptance-0.5.md','FR-40','FR-99','criteria'),
        ('Product-Conference-Selector-PRD.md','0.5.0"','0.6.0"','PRD manifests'),
        ('SKILL.md','Exclude it whenever discovered.','','bundle'),
        ('sources.md','ProductCamp','Changed','bundle')]:
        p=v.locate(file)
        initial=p.read_bytes()
        p.write_text(p.read_text().replace(old,new))
        reject(v.validate,message)
        p.write_bytes(initial)
    orig=list(csv.DictReader((source/'archive.csv').open()))
    for i,col,value,label in [(2,'ranking','BCA','blocked'),(1,'advice','B','leader'),(11,'s','110','s/ask'),(4,'advice','A','conditional')]:
        rows=[x.copy() for x in orig]
        next(r for r in rows if int(r['case'])==i)[col]=value
        f=v.root/'altered.csv'
        with f.open('w') as out:
            w=csv.DictWriter(out,list(rows[0]));w.writeheader();w.writerows(rows)
        reject(lambda:v.replay(f),label)
print('PASS 8 negative controls')
