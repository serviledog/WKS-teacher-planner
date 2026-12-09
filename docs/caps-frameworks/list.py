import re,html,json,sys
out=[]
for p in ['FP','IP','SP']:
    t=open(f'/tmp/dl/dbe/{p}.html',encoding='utf-8',errors='ignore').read()
    grade=None; stop=False
    for m in re.finditer(r'(Grade\s*R|Grade\s*\d+)|<a[^>]*href="([^"]*fileticket[^"]*)"[^>]*>(.*?)</a>',t,re.S):
        if m.group(1):
            g=m.group(1).replace('Grade','').strip()
            if g in ('R','12'): grade=None
            elif grade and g!=grade and int(g)<int(grade): grade=None
            else: grade=g
            continue
        txt=html.unescape(re.sub('<[^>]+>','',m.group(3)).strip())
        h=html.unescape(m.group(2))
        if txt=='Download' or 'forcedownload' in h or not grade: continue
        if re.search('afrikaans|isi|sepedi|sesotho|setswana|siswati|tshivenda|xitsonga|xitshonga|ndebele|sign|graad|stswana',txt,re.I): continue
        out.append(dict(grade=grade,title=txt,url='https://www.education.gov.za'+h))
# drop trailing duplicates after last grade within a phase (multigrade): keep first occurrence of (grade,title-normalised)
seen=set();res=[]
for o in out:
    k=(o['grade'],re.sub(r'\W','',o['title'].lower().replace('grade3','').replace('teachingplan','')))
    if k in seen: continue
    seen.add(k);res.append(o)
json.dump(res,open('/tmp/work/atp_links.json','w'),indent=1)
for o in res: print(o['grade'],o['title'])
