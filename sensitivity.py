"""Replay the published run, relaxing only a single terminal period."""
import json
from pathlib import Path
from benchmark import cases
from evaluate import classify, score

def replay():
    path = Path(__file__).parent / 'study'
    config = json.loads((path/'run.json').read_text())
    prompts = cases(config['seed'], config['pairs'])
    if prompts != json.loads((path/'cases.json').read_text()):
        raise ValueError('Dataset changed')
    lines = (path/'responses.jsonl').read_text(encoding='utf8').splitlines()
    outputs = {(o['model'],o['id']):o['raw'] for o in map(json.loads,lines)}
    if len(outputs) != len(lines) or len(lines) != len(prompts)*len(config['models']):
        raise ValueError('Missing or duplicate responses')
    for model in config['models']:
        for mode in ['strict', 'optional period']:
            rows = []
            for r in prompts:
                raw = outputs[model,r['id']].strip()
                if mode == 'optional period' and raw.upper() in ('YES.', 'NO.'):
                    raw = raw[:-1]
                rows.append(dict(r, answer=classify(raw)))
            print(model, mode, score(rows))

if __name__=='__main__':
    replay()
