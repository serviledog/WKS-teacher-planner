import re
GARBLE=re.compile(r'\b[A-Z]{2}[a-z]{2,}|\b\w*[a-z][A-Z]\w*[a-z][A-Z]|([A-Za-z])\1([A-Za-z])\2([A-Za-z])\3|••|\b[a-z]+[A-Z][a-z]+[A-Z]')
def degarble(t):
    return '\n'.join(l for l in (t or '').split('\n') if not GARBLE.search(l))
import json as _j
VOCAB=set(_j.load(open('/tmp/work/vocab.json')))
def wordy(t):
    ws=re.findall(r'[A-Za-z]+',t or '')
    return bool(ws) and all(w.lower() in VOCAB or len(w)<=2 for w in ws)
