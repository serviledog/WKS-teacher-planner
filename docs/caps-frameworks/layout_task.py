import re
def task_text(name,n):
    """Body of 'FORMAL ASSESSMENT TASK n' read from the -layout text by column. Returns (page, text) of the longest."""
    pages=open(f'/tmp/dl/atp/{name}.txt').read().split('\f')
    best=(0,'')
    for pi,pg in enumerate(pages,1):
        lines=pg.split('\n')
        for li,l in enumerate(lines):
            for m in re.finditer(r'FORMAL ASSESSMENT TASK\s*(\d+)',l):
                if int(m.group(1))!=n: continue
                a=m.start(); nxt=re.search(r'FORMAL ASSESSMENT TASK',l[m.end():])
                b=m.end()+nxt.start() if nxt else 10**4
                out=[l[a:b].strip()]; blank=0
                for l2 in lines[li+1:]:
                    if len(re.findall(r'\S(?:\s{5,})\S',l2[max(0,a-4):b]))>=2: break
                    seg=l2[max(0,a-4):b].strip() if len(l2)>a-4 else ''
                    seg=re.split(r'\s{5,}',seg)[0]
                    if re.fullmatch(r'\d{1,3}',seg) or 'ANNUAL TEACHING PLAN' in l2.upper() or 'FORMAL ASSESSMENT TASK' in seg: break
                    if not seg:
                        blank+=1
                        if blank>=2: break
                        continue
                    blank=0; out.append(seg)
                t='\n'.join(out)
                if len(t)>len(best[1]): best=(pi,t)
    return best
if __name__=='__main__':
    for f,n in [('G7_English_HL',3),('G8_English_HL',5),('G9_English_HL',3),('G9_English_HL',8),('G6_English_FAL',6),('G6_English_HL',9),('G5_English_FAL',5)]:
        print(f,n,task_text(f,n)); print()
