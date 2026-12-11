"""Opt-in Linux application menu integration, and matching the planner window to its menu and taskbar icon."""
from pathlib import Path
import os,re,json,shutil,tempfile
from contextlib import suppress
from urllib.parse import urlsplit

ENTRY_NAME='wks-staff-planner.desktop'
# Chrome names a --app window after the host and path of the address it opened (not the port or query),
# and on Wayland adds its own program name and the browser profile, e.g. chrome-127.0.0.1__open-Default.
BROWSERS={'google-chrome':('chrome','google-chrome'),'google-chrome-stable':('chrome','google-chrome'),
          'chromium':('chrome','chromium'),'chromium-browser':('chrome','chromium'),'microsoft-edge':('msedge','microsoft-edge')}

def linux_browser():
    return next((path for name in BROWSERS if (path:=shutil.which(name))),None)

def app_address(address):
    """http://127.0.0.1:PORT/open/KEY becomes http://127.0.0.1:PORT/open?key=KEY: the same window name on every start."""
    base,_,key=address.partition('/open/')
    return base+'/open?key='+key if key else address

def share():
    return Path(os.environ.get('XDG_DATA_HOME',Path.home()/'.local/share'))

def app_name(address):
    """Chrome's window name for an --app address: host and path, with / turned into _ and outer _ trimmed."""
    parts=urlsplit(address)
    return re.sub(r'[/\\:*?"<>|]','_',parts.hostname+'_'+(parts.path or '/')).strip('_')

def profile(config):
    """The browser profile folder that --app windows open in: the last one used, else Default."""
    try:
        state=json.loads((config/'Local State').read_text(encoding='utf-8'))
        name=state.get('profile',{}).get('last_used')
        if isinstance(name,str) and name and '/' not in name:return name
    except (OSError,ValueError,AttributeError):pass
    return 'Default'

def window_class(address,browser):
    """The name the desktop sees for the planner window, for StartupWMClass."""
    name=app_name(address)
    if os.environ.get('XDG_SESSION_TYPE')!='wayland' and not os.environ.get('WAYLAND_DISPLAY'):
        return name
    program,folder=BROWSERS.get(Path(browser or '').name,('chrome','google-chrome'))
    config=Path(os.environ.get('XDG_CONFIG_HOME',Path.home()/'.config'))/folder
    return re.sub(r'[/\\:*?"<>| ]','_',f'{program}-{name}-{profile(config)}')

def entry_text(command,wm_class):
    return ('[Desktop Entry]\nType=Application\nName=WKS Staff Planner\nComment=Lesson planning for teachers\n'
            'Exec="'+command+'" --appimage-extract-and-run\nIcon=wks-staff-planner\nTerminal=false\nCategories=Education;\n'
            +('StartupWMClass='+wm_class+'\n' if wm_class else ''))

def refresh(address,browser):
    """Keep the menu entry's StartupWMClass in step with this computer's browser and session.
    Without it, a pinned taskbar icon is not highlighted and the window gets a second, generic icon."""
    entry=share()/'applications'/ENTRY_NAME
    try:
        text=entry.read_text(encoding='utf-8')
    except OSError:
        return False
    wanted='StartupWMClass='+window_class(address,browser)
    if wanted in text.splitlines():return False
    lines=[line for line in text.splitlines() if not line.startswith('StartupWMClass=')]
    entry.write_text('\n'.join(lines)+'\n'+wanted+'\n',encoding='utf-8');entry.chmod(0o600)
    return True

def install(root,address='http://127.0.0.1:8876/open',browser=None):
    browser=browser or linux_browser()
    if os.name=='nt':raise ValueError('On Windows, use the Install choice when you open WKS Staff Planner.')
    src=Path(os.environ.get('APPIMAGE',''))
    if not src.is_file():raise ValueError('Open the downloaded AppImage to add it to your applications menu.')
    destination=Path.home()/'Applications'/'WKS-Staff-Planner.AppImage'
    icon=share()/'icons/hicolor/256x256/apps/wks-staff-planner.png'
    entry=share()/'applications'/ENTRY_NAME
    for p in (destination,icon,entry):p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    if src.resolve()!=destination.resolve():
        with tempfile.NamedTemporaryFile(dir=destination.parent,delete=False) as f:
            tmp=Path(f.name)
        try:
            shutil.copyfile(src,tmp);tmp.chmod(0o700);tmp.replace(destination)
        finally:
            with suppress(FileNotFoundError):tmp.unlink()
    shutil.copyfile(root/'web/app-icon.png',icon)
    command=str(destination).replace('\\','\\\\').replace('"','\\"').replace('$','\\$').replace('`','\\`').replace('%','%%').replace('\\','\\\\')
    entry.write_text(entry_text(command,window_class(address,browser)));entry.chmod(0o600)
    return {'ok':True}
