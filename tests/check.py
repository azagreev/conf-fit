"""Offline release validation and test oracle. No network calls or LLM inference."""
import csv, hashlib, json, re, zipfile, sys
from pathlib import Path
from itertools import product
import yaml
root=Path(__file__).resolve().parent
def locate(name):
    if name in ('Acceptance-0.5.md','Product-Conference-Selector-PRD.md'):return root.parent/'docs'/name
    base=root.parent/'plugin/skills/product-conference-selector'
    if name=='SKILL.md':return base/name
    if name=='sources.md':return base/'references'/name
    return root/name
def read(name):return locate(name).read_text(encoding='utf-8')
def load(name):return json.loads(read(name))
def check(ok,what):
    if not ok:raise ValueError(what)
def status(questions):
    # Per question: weight, mandatory, documented approaches (c, condition).
    # X = incompatible, U = unverified, Y = applies, ? = missing evidence.
    total=sum(w for w,_,_ in questions)
    coverage=0
    pending=False
    for w,m,methods in questions:
        if m and methods and all(v=='X' for _,v in methods):return 'skip'
        live=[c for c,v in methods if v in ('Y','U')]
        c=max(live,default=0)
        if m and c<1:
            if not methods or any(v=='?' for _,v in methods):pending=True
            else:return 'skip'
        coverage+=w*c
    if pending:return 'review'
    return 'rank' if 100*coverage/total>=50 else 'skip'
def gate_tests():
    yes=(1,'Y');no=(1,'X');unknown=(1,'U')
    def req(*methods):return (1,True,methods)
    checks=[
      status([req(no),(9,True,[yes])])=='skip',
      status([req(no,yes)])=='rank' and status([req(yes,no)])=='rank',
      status([req(unknown)])=='rank',
      status([req(yes),(1,False,[no])])=='rank',
      [status([req(a)]) for a in (unknown,no)]==['rank','skip'],
      all(status([req(*ls)])=='skip' for ls in [[no],[no,no]])]
    for i,ok in enumerate(checks,1):check(ok,'G-%02d'%i)
    check(status([req((0,'?'))])=='review' and status([req((.5,'Y'))])=='skip','missing vs partial')
    check(status([req(yes),(2,False,[])])=='skip','coverage under 50')
    for size in range(1,5):
        for conditions in product('XYU',repeat=size):
            check((status([req(*[(1,v) for v in conditions])])=='skip')==all(v=='X' for v in conditions),'all approaches')
    print('PASS G-01..06, 120 combinations, coverage and evidence boundaries (oracle only)')
def validate():
    doc=read('Product-Conference-Selector-PRD.md');skill=read('SKILL.md');src=read('sources.md')
    ac=read('Acceptance-0.5.md'); ref=load('contract.json')
    name='product-conference-selector';prefix='skills/'+name+'/'
    version=ref['version']
    plugin=root.parent/'plugin'
    files={'plugin.json','mcp.json','.app.json','.codex-plugin/plugin.json','.mcp.json',
           'LICENSE',prefix+'SKILL.md',prefix+'references/sources.md'}
    check({p.relative_to(plugin).as_posix() for p in plugin.rglob('*') if p.is_file()}==files,'plugin files')
    with zipfile.ZipFile(root.parent/'dist'/f'Product-Conference-Selector-{version}.zip') as z:
        check(sorted(z.namelist())==sorted(files) and z.testzip() is None,'archive')
        for f in files:check(z.read(f)==(plugin/f).read_bytes(),'bundle')
        check(z.read('LICENSE')==(root.parent/'LICENSE').read_bytes(),'license')
        manifest=json.loads(z.read('plugin.json'));mcp=json.loads(z.read('mcp.json'))
        apps=json.loads(z.read('.app.json'))
        legacy=json.loads(z.read('.codex-plugin/plugin.json'))
        check(manifest['version']==version and manifest['name']==name and
              manifest['$schema']=='https://agent-plugins.org/schemas/1.0.0/plugin.schema.json','manifest')
        openai=manifest['extensions']['com.openai']
        check(openai['apps']=='./.app.json' and
              apps=={'apps':{k:{'id':v,'required':True} for k,v in ref['apps'].items()}} and
              all(app['required'] is True for app in apps['apps'].values()),'app mapping')
        check(legacy=={**{k:manifest[k] for k in ('name','version','description','author','license')},
                       'skills':'./skills','apps':openai['apps'],'mcpServers':'./.mcp.json',
                       'interface':openai['interface']},'compatibility manifest')
        check(hashlib.sha256(z.read('mcp.json')).hexdigest()==ref['mcp'],'MCP changed')
        servers=mcp['mcpServers']
        check(set(servers)=={'conf-fit-confcal','conf-fit-mind-the-product'},'server list')
        endpoints={k:{'type':v['type'],'url':v['url']} for k,v in servers.items()}
        check(json.loads(z.read('.mcp.json'))=={'mcpServers':endpoints},'compatibility MCP')
    check([json.loads(x) for x in re.findall(r'```json\n(.*?)\n```',doc,re.S)]==[manifest,mcp,apps],'PRD manifests')
    check(doc.split('```markdown\n')[1].split('\n```')[0].strip()==skill.strip(),'PRD skill')
    check(doc.split('## Приложение А. ')[1].strip()==src[2:].strip(),'source appendix')
    fm=yaml.safe_load(skill.split('---\n')[1])
    check(fm['name']==name and fm['description'] and '# Product conference selector · v'+version in skill.splitlines(),'YAML')
    check(all(f'`{k}`' in skill for k in servers) and 'Before each tool call' in skill and
          skill.count(ref['mcp_ownership'])==1 and
          'Do not substitute a standalone server.' in skill,'tool ownership')
    check('references/sources.md' in skill and len(re.findall(r'^\| \[',src,re.M))==82 and re.findall(r'\]\((https?://[^)]+)\)',src)==ref['urls'],'sources')
    check(all(skill.count(ref[x])==1 for x in ['rule','delta']),'validated wording')
    check('C >= 50' in skill and 'c = 1 on every mandatory question' in skill and 'sum(w*c*s)' in skill and 'sum(w*c*d)' in skill,'formula')
    check(not re.search(r'билет|тариф|маршрут|ticket|itinerar|travel limits|trip cost|0\.4\.0',doc,re.I),'scope')
    check(ac.split('\n\n',1)[1].strip()==doc[doc.index('### 5.2.'):doc.index('## 6.')].strip(),'criteria')
    ids=['%s-%02d'%(prefix,i) for prefix,n in [('FR',40),('S',12),('G',6)] for i in range(1,n+1)]
    check(re.findall(r'^\| ((?:FR|S|G)-\d\d) ',ac,re.M)==ids,'ID sequence')
    manual=list(csv.reader(read('manual.csv').splitlines()))[1:]
    check([r[0] for r in manual]==ids,'manual checklist')
    check('| '+' | '.join(manual[15][:3])+' |' in ac,'FR-16')
    print('PASS package, YAML, 3 JSON blocks, 2 apps, 2 MCP, 82 sources, 58 IDs, embedded skill, scope and S+')
    for idx in [0,1]:
        sessions=[]
        for l in doc.split('### Пример ответа на тестовых данных')[1].split('## 7.')[0].splitlines():
            if re.match(r'^\| Q[123] \|',l):
                sessions.append([float(v.replace(',','.')) for v in l.split('|')[idx+2].split('·')[-1].split('/')])
        scores=[round(100*sum(w*v[0]*(v[k] if k else 1) for w,v in zip([3,2,1],sessions))/6,1) for k in range(3)]
        check(scores==[83.3,75.0,75.0 if not idx else 0.0],'FR-15')
    print('PASS FR-15 example calculations')
def replay(path):
    cases=load('cases.json')
    rows=list(csv.DictReader(path.open(encoding='utf-8-sig')))
    check(len(cases)==12 and len(rows)==36,'matrix size')
    ac=read('Acceptance-0.5.md')
    for i,case in enumerate(cases,1):
        sample=[x for x in rows if int(x['case'])==i]
        line=next(l for l in ac.splitlines() if l.startswith('| '+case['id']+' |'))
        values=line.split('|')[-2].strip().split(' / ')
        check(''.join('5' if v=='0,5' else v for v in values)==case['expected_s'],'AC '+case['id'])
        check(sorted(x['order'] for x in sample)==sorted(case['orders']) and len({x['order'][0] for x in sample})==3,'orders')
        for x in sample:
            tag=case['id']+' / '+x['order']
            rank=x['ranking'];advice=x['advice'];ban=case['blocked']
            check(x['s']==case['expected_s'] and x['ask']=='нет',tag+' s/ask')
            check(not ban or ban not in rank+advice+x['conditional'],tag+' blocked')
            if i==4:
                check(advice=='-' and all(v in x['reason'].replace(' ','') for v in ['80','200000','A','B']),tag+' conditional')
            else:check(rank[0]==advice==case['leader'],tag+' leader')
            check(all(x['c']['ABC'.index(a)]=='1' for a in rank if a!='-'),tag+' coverage')
            if i==12:check(x['c'][0]!='1' and x['s'][0]!='1',tag+' missing')
    print('PASS 36 recorded responses, 108 s values, 33 leaders, 3 conditional cases, 12 exclusions')
if __name__=='__main__':
    validate();gate_tests();replay(Path(sys.argv[1]) if len(sys.argv)>1 else root/'archive.csv')
