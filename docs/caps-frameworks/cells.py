import pdfplumber, json, glob, os, sys
files=sys.argv[1:] or sorted(glob.glob('/tmp/dl/atp/*.bin'))
for f in files:
    out='/tmp/dl/cells/'+os.path.basename(f)[:-4]+'.json'
    if os.path.exists(out): continue
    res=[]
    with pdfplumber.open(f) as pdf:
        for i,p in enumerate(pdf.pages,1):
            rows=[]
            try:
                for t in p.find_tables():
                    for r in t.rows:
                        cells=[]
                        for c in r.cells:
                            if c is None: continue
                            try: txt=p.crop(c).extract_text() or ''
                            except Exception: txt=''
                            cells.append([round(c[0],1),round(c[1],1),round(c[2],1),round(c[3],1),txt])
                        if cells: rows.append(cells)
            except Exception as e: pass
            res.append(dict(page=i,w=p.width,text=(p.extract_text() or '')[:300],rows=rows))
    json.dump(res,open(out,'w'))
    print(os.path.basename(out),len(res),flush=True)
