"""Start the staff edition in its own browser window, using the signed-in OS user's workspace."""
from pathlib import Path
import os,sys,json,subprocess,shutil
from urllib.request import build_opener, ProxyHandler,Request
import run, integration

def edge():
    """Microsoft Edge on Windows, wherever Windows put it."""
    for base in (os.environ.get('ProgramFiles(x86)'),os.environ.get('ProgramFiles'),os.environ.get('LOCALAPPDATA')):
        if base and (path:=Path(base)/'Microsoft/Edge/Application/msedge.exe').is_file():return str(path)
    return shutil.which('msedge')

def open_browser(address):
    if os.name=='nt':
        browser=edge()
        if not browser:
            os.startfile(address);return True
        subprocess.Popen([browser,'--app='+address,'--start-maximized'],creationflags=subprocess.DETACHED_PROCESS,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        return True
    browser=integration.linux_browser()
    if browser:
        address=integration.app_address(address)
        try:integration.refresh(address,browser)
        except OSError:pass
    command=[browser, '--app='+address, '--start-maximized'] if browser else ['xdg-open',address]
    subprocess.Popen(command,start_new_session=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    return True

def data_folder():
    """Each signed-in user keeps their own planner, outside the program folder."""
    if os.name=='nt':
        return Path(os.environ.get('LOCALAPPDATA') or Path.home()/'AppData/Local')/'WKS Staff Planner/data'
    return Path(os.environ.get('XDG_DATA_HOME',Path.home()/'.local/share'))/'wks-staff-planner/data'

def main():
    db=data_folder()/'planner.sqlite3'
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
