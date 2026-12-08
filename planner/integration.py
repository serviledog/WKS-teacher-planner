"""Opt-in Linux application menu integration."""
from pathlib import Path
import os,shutil,tempfile
from contextlib import suppress
def install(root):
    if os.name=='nt':raise ValueError('On Windows, use the Install choice when you open WKS Staff Planner.')
    src=Path(os.environ.get('APPIMAGE',''))
    if not src.is_file():raise ValueError('Open the downloaded AppImage to add it to your applications menu.')
    destination=Path.home()/'Applications'/'WKS-Staff-Planner.AppImage'
    share=Path(os.environ.get('XDG_DATA_HOME',Path.home()/'.local/share'))
    icon=share/'icons/hicolor/256x256/apps/wks-staff-planner.png'
    entry=share/'applications/wks-staff-planner.desktop'
    for p in (destination,icon,entry):p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    if src.resolve()!=destination.resolve():
        with tempfile.NamedTemporaryFile(dir=destination.parent,delete=False) as f:
            tmp=Path(f.name)
        try:
            shutil.copyfile(src,tmp);tmp.chmod(0o700);tmp.replace(destination)
        finally:
            with suppress(FileNotFoundError):tmp.unlink()
    shutil.copyfile(root/'web/crest.png',icon)
    command=str(destination).replace('\\','\\\\').replace('"','\\"').replace('$','\\$').replace('`','\\`').replace('%','%%').replace('\\','\\\\')
    entry.write_text('[Desktop Entry]\nType=Application\nName=WKS Staff Planner\nComment=Wartburg Kirchdorf School\nExec="'+command+'" --appimage-extract-and-run\nIcon=wks-staff-planner\nTerminal=false\nCategories=Education;\n');entry.chmod(0o600)
    return {'ok':True}
