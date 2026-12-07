"""Start the staff edition in its own browser window, using the signed-in OS user's workspace."""
from pathlib import Path
import os,sys,json,subprocess,shutil
from urllib.request import build_opener, ProxyHandler,Request
import run

def open_browser(address):
    browser=next((path for name in ('google-chrome-stable','google-chrome','chromium','chromium-browser','microsoft-edge') if (path:=shutil.which(name))),None)
    command=[browser, '--app='+address] if browser else ['xdg-open',address]
    subprocess.Popen(command,start_new_session=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    return True

def main():
    db=Path(os.environ.get('XDG_DATA_HOME',Path.home()/'.local/share'))/'wks-staff-planner/data/planner.sqlite3'
    if len(sys.argv)==1:
        try:
            port=int(db.with_suffix('.port').read_text());url='http://127.0.0.1:'+str(port)+'/'
            token=db.with_suffix('.key').read_text().strip()
            req=Request(url+'api/workspace',headers={'Cookie':'wks_staff_'+str(port)+'='+token})
            with build_opener(ProxyHandler({})).open(req,timeout=1) as response:
                if json.load(response).get('edition')=='wks-staff-1':
                    open_browser(url+'open/'+token);return 0
        except (OSError,ValueError):pass
    sys.argv[1:1]=['--db',str(db),'--port','8876']
    run.webbrowser.open=open_browser
    return run.main()
if __name__=='__main__':sys.exit(main())
