"""Evaluate independent chat completions and export audit-ready results."""
import argparse
import csv
import hashlib
import json
import os
import urllib.request
from collections import defaultdict
from pathlib import Path
from benchmark import cases

ROOT = Path(__file__).resolve().parent
LABELS = {'YES', 'NO'}


def classify(raw):
    answer = raw.strip().upper()
    return answer if answer in LABELS else 'INVALID'


def score(rows):
    groups, pairs = defaultdict(list), defaultdict(list)
    for r in rows:
        groups[r['pair'], r['expected']].append(r)
        pairs[r['pair'], r['variant']].append(r)
    if not rows or any(sorted(r['variant'] for r in g) != [0, 1, 2] for g in groups.values()):
        raise ValueError('Each scenario requires three unique variants')
    if any(sorted(r['expected'] for r in g) != ['NO','YES'] for g in pairs.values()):
        raise ValueError('Incomplete contrast pair')
    def correct(r):
        return r['answer'] == r['expected']
    stable = wrong = 0
    for g in groups.values():
        answers = {r['answer'] for r in g}
        consistent = len(answers) == 1 and answers <= LABELS
        stable += int(consistent)
        wrong += int(consistent and not correct(g[0]))
        for r in g:
            r['error'] = ('Invalid format' if r['answer'] not in LABELS else
                          'Correct' if correct(r) else 'Stable error' if consistent else
                          'False positive' if r['answer'] == 'YES' else 'False negative')
    def rate(count, total):
        return round(100 * count / total, 2)
    return dict(prompts=len(rows), scenarios=len(groups), contrasts=len(pairs),
                accuracy=rate(sum(map(correct, rows)),len(rows)),
                consistency=rate(stable,len(groups)),
                paired=rate(sum(all(map(correct,g)) for g in pairs.values()),len(pairs)),
                stable_error=rate(wrong,len(groups)),
                invalid=sum(r['answer']=='INVALID' for r in rows))


def complete(base, model, prompt, temperature):
    data = dict(model=model, messages=[dict(role='user',content=prompt)],
                temperature=temperature, max_tokens=24, stream=False)
    headers = {'Content-Type':'application/json'}
    if os.getenv('EVAL_API_KEY'):
        headers['Authorization'] = 'Bearer ' + os.environ['EVAL_API_KEY']
    req = urllib.request.Request(base.rstrip('/')+'/chat/completions',
                                 json.dumps(data).encode(), headers)
    with urllib.request.urlopen(req, timeout=180) as res:
        obj = json.load(res)
    return obj['choices'][0]['message']['content'] or ''


def export(out, rows, meta):
    stats = []
    for model in sorted({r['model'] for r in rows}):
        subset = [r for r in rows if r['model']==model]
        for family in ['Overall'] + sorted({r['family'] for r in subset}):
            part = [r for r in subset if family=='Overall' or r['family']==family]
            stats.append(dict(model=model,family=family,**score(part)))
    for name, data in [('summary',stats), ('answers',rows)]:
        with (out/(name+'.csv')).open('w',encoding='utf8',newline='') as f:
            writer = csv.DictWriter(f, fieldnames=list(data[0]))
            writer.writeheader()
            for row in data:
                writer.writerow({k: "'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v for k,v in row.items()})
    payload = json.dumps(dict(meta=meta,stats=stats,rows=rows)).replace('<',r'\u003c')
    template = (ROOT/'report.html.in').read_text(encoding='utf8')
    (out/'report.html').write_text(template.replace('__DATA__',payload),encoding='utf8')
    print(out/'report.html')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--demo',action='store_true')
    mode.add_argument('--models',nargs='+')
    p.add_argument('--base',default='http://127.0.0.1:11434/v1')
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--seed',type=int,default=42)
    p.add_argument('--pairs',type=int,choices=range(1,51),default=6,metavar='1..50')
    p.add_argument('--temperature',type=float,default=0)
    a=p.parse_args()
    models = a.models or ['Always YES','Injected faults']
    if len(set(models))!=len(models):
        p.error('Duplicate model')
    dataset=cases(a.seed,a.pairs)
    encoded=json.dumps(dataset,sort_keys=True)
    meta=dict(mode='Synthetic controls' if a.demo else 'Model run',models=models,
              seed=a.seed,pairs=a.pairs,temperature=a.temperature,version=1,
              digest=hashlib.sha256(encoded.encode()).hexdigest(),
              endpoint=None if a.demo else a.base)
    out=a.out
    out.mkdir(exist_ok=True,parents=True)
    config=out/'run.json'
    if config.exists() and json.loads(config.read_text())!=meta:
        p.error('Use a fresh output folder for a different configuration')
    config.write_text(json.dumps(meta,indent=2))
    (out/'cases.json').write_text(json.dumps(dataset,indent=2))
    log=out/'responses.jsonl'
    cache={}
    if log.exists():
        for line in log.read_text(encoding='utf8').splitlines():
            item=json.loads(line)
            cache[item['model'],item['id']]=item['raw']
    rows=[]
    with log.open('a',encoding='utf8') as f:
        for model in models:
            for r in dataset:
                key=(model,r['id'])
                if key not in cache:
                    if not a.demo:
                        raw=complete(a.base,model,r['prompt'],a.temperature)
                    elif model=='Always YES':
                        raw='YES'
                    else:
                        raw=r['expected']
                        if r['family']=='Net sales':
                            raw='YES'
                        elif r['family']=='Chronology' and r['variant']==2:
                            raw='NO'
                        elif r['family']=='Exceptions' and r['variant']==1 and raw=='YES':
                            raw='YES.'
                    cache[key]=raw
                    f.write(json.dumps(dict(model=model,id=r['id'],raw=raw))+'\n')
                    f.flush()
                rows.append(dict(model=model,**r,raw=cache[key],answer=classify(cache[key])))
    export(out,rows,meta)


if __name__=='__main__':
    main()
