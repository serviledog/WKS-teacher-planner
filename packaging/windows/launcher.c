/* WKS Staff Planner for Windows: the program staff double-click.
 *
 * From the downloaded folder it asks whether to run the planner from there or install it for this
 * Windows user (no administrator password: it goes to %LOCALAPPDATA%\Programs, with Start menu and
 * desktop shortcuts and an entry in Settings > Apps). The installed copy just opens the planner.
 * The planner itself is Python: python\pythonw.exe planner\desktop.py, as on Linux.
 * Each user's planner data is kept in %LOCALAPPDATA%\WKS Staff Planner and is never touched here.
 *
 * "--install --quiet" and "--uninstall --quiet" do the same without any windows (used by the Windows check).
 *
 * Build: packaging/windows/build.sh (MinGW). */
#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#define COBJMACROS
#include <windows.h>
#include <commctrl.h>
#include <shellapi.h>
#include <shlobj.h>
#include <shobjidl.h>
#include <objbase.h>
#include <wchar.h>

#define NAME L"WKS Staff Planner"
#define EXE L"WKS Staff Planner.exe"
#define UNINSTALL_KEY L"Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\WKSStaffPlanner"
#define IDC_RUN 101
#define IDC_INSTALL 102

static wchar_t here[MAX_PATH], installed[MAX_PATH];
static BOOL quiet;

static void join(wchar_t *out, const wchar_t *a, const wchar_t *b) {
    _snwprintf(out, MAX_PATH, L"%s\\%s", a, b);
    out[MAX_PATH - 1] = 0;
}

static void say(const wchar_t *text, UINT icon) {
    if (!quiet) MessageBoxW(NULL, text, NAME, MB_OK | icon);
}

static BOOL same_folder(const wchar_t *a, const wchar_t *b) {
    wchar_t x[MAX_PATH], y[MAX_PATH];
    if (!GetFullPathNameW(a, MAX_PATH, x, NULL) || !GetFullPathNameW(b, MAX_PATH, y, NULL)) return FALSE;
    return _wcsicmp(x, y) == 0;
}

static BOOL exists(const wchar_t *path) { return GetFileAttributesW(path) != INVALID_FILE_ATTRIBUTES; }

/* Start python\pythonw.exe planner\desktop.py from the given folder. */
static int run_planner(const wchar_t *folder) {
    wchar_t python[MAX_PATH], script[MAX_PATH], command[3 * MAX_PATH];
    join(python, folder, L"python\\pythonw.exe");
    join(script, folder, L"planner\\desktop.py");
    if (!exists(python) || !exists(script)) {
        say(L"Some of the planner's files are missing. Unzip the whole folder again, then open "
            EXE L" from inside it.", MB_ICONERROR);
        return 1;
    }
    _snwprintf(command, 3 * MAX_PATH, L"\"%s\" -E -s -B \"%s\"", python, script);
    command[3 * MAX_PATH - 1] = 0;
    STARTUPINFOW si = {sizeof si};
    PROCESS_INFORMATION pi;
    if (!CreateProcessW(python, command, NULL, NULL, FALSE, 0, NULL, folder, &si, &pi)) {
        say(L"Windows did not allow the planner to start. Ask the school IT team whether programs may "
            L"run from this folder.", MB_ICONERROR);
        return 1;
    }
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return 0;
}

/* Copy or delete whole folders with the shell (shows Windows' own progress and errors). */
static BOOL shell_files(UINT op, const wchar_t *from, const wchar_t *to) {
    static wchar_t src[MAX_PATH + 2], dst[MAX_PATH + 2];
    ZeroMemory(src, sizeof src);
    ZeroMemory(dst, sizeof dst);
    wcsncpy(src, from, MAX_PATH);
    if (to) wcsncpy(dst, to, MAX_PATH);
    SHFILEOPSTRUCTW f = {0};
    f.wFunc = op;
    f.pFrom = src;
    f.pTo = to ? dst : NULL;
    f.fFlags = FOF_NOCONFIRMATION | FOF_NOCONFIRMMKDIR | FOF_NOERRORUI | FOF_SILENT;
    return SHFileOperationW(&f) == 0 && !f.fAnyOperationsAborted;
}

static BOOL shortcut(int folder_id, const wchar_t *target, const wchar_t *workdir) {
    wchar_t folder[MAX_PATH], link[MAX_PATH];
    if (FAILED(SHGetFolderPathW(NULL, folder_id, NULL, 0, folder))) return FALSE;
    join(link, folder, NAME L".lnk");
    IShellLinkW *sl = NULL;
    IPersistFile *pf = NULL;
    BOOL ok = FALSE;
    if (SUCCEEDED(CoCreateInstance(&CLSID_ShellLink, NULL, CLSCTX_INPROC_SERVER, &IID_IShellLinkW, (void **)&sl))) {
        IShellLinkW_SetPath(sl, target);
        IShellLinkW_SetWorkingDirectory(sl, workdir);
        IShellLinkW_SetDescription(sl, L"Wartburg Kirchdorf School staff planner");
        IShellLinkW_SetIconLocation(sl, target, 0);
        if (SUCCEEDED(IShellLinkW_QueryInterface(sl, &IID_IPersistFile, (void **)&pf))) {
            ok = SUCCEEDED(IPersistFile_Save(pf, link, TRUE));
            IPersistFile_Release(pf);
        }
        IShellLinkW_Release(sl);
    }
    return ok;
}

static void remove_shortcut(int folder_id) {
    wchar_t folder[MAX_PATH], link[MAX_PATH];
    if (SUCCEEDED(SHGetFolderPathW(NULL, folder_id, NULL, 0, folder))) {
        join(link, folder, NAME L".lnk");
        DeleteFileW(link);
    }
}

static void set_text(HKEY key, const wchar_t *name, const wchar_t *value) {
    RegSetValueExW(key, name, 0, REG_SZ, (const BYTE *)value, (DWORD)((wcslen(value) + 1) * sizeof(wchar_t)));
}

static void register_uninstall(const wchar_t *exe) {
    HKEY key;
    wchar_t command[MAX_PATH + 20];
    if (RegCreateKeyExW(HKEY_CURRENT_USER, UNINSTALL_KEY, 0, NULL, 0, KEY_WRITE, NULL, &key, NULL)) return;
    _snwprintf(command, MAX_PATH + 20, L"\"%s\" --uninstall", exe);
    command[MAX_PATH + 19] = 0;
    set_text(key, L"DisplayName", NAME);
    set_text(key, L"Publisher", L"Wartburg Kirchdorf School");
    set_text(key, L"DisplayIcon", exe);
    set_text(key, L"InstallLocation", installed);
    set_text(key, L"UninstallString", command);
    DWORD one = 1;
    RegSetValueExW(key, L"NoModify", 0, REG_DWORD, (const BYTE *)&one, sizeof one);
    RegSetValueExW(key, L"NoRepair", 0, REG_DWORD, (const BYTE *)&one, sizeof one);
    RegCloseKey(key);
}

static int install(void) {
    wchar_t parent[MAX_PATH], exe[MAX_PATH], pieces[MAX_PATH];
    if (same_folder(here, installed)) return quiet ? 0 : run_planner(here);
    wcsncpy(parent, installed, MAX_PATH);
    *wcsrchr(parent, L'\\') = 0;
    SHCreateDirectoryExW(NULL, parent, NULL);
    if (exists(installed) && !shell_files(FO_DELETE, installed, NULL)) {
        say(L"The installed planner is still open. Close it with the power button at the bottom of its "
            L"sidebar, then choose Install again.", MB_ICONWARNING);
        return 1;
    }
    CreateDirectoryW(installed, NULL);
    const wchar_t *parts[] = {L"python", L"planner", EXE};
    for (int i = 0; i < 3; i++) {
        join(pieces, here, parts[i]);
        if (exists(pieces) && !shell_files(FO_COPY, pieces, installed)) {
            say(L"The planner could not be copied to this computer. Check that there is free disk space, "
                L"then try again.", MB_ICONERROR);
            return 1;
        }
    }
    join(exe, installed, EXE);
    BOOL links = shortcut(CSIDL_PROGRAMS, exe, installed);
    links = shortcut(CSIDL_DESKTOPDIRECTORY, exe, installed) && links;
    register_uninstall(exe);
    say(links ? L"WKS Staff Planner is installed for you on this computer. Open it from the Start menu or "
                L"the desktop shortcut. It will open now."
              : L"WKS Staff Planner is installed, but Windows did not allow the shortcuts. It will open now; "
                L"next time, open " EXE L" in your Programs folder.", MB_ICONINFORMATION);
    if (quiet) return links ? 0 : 2;
    return run_planner(installed);
}

static int uninstall(void) {
    if (!quiet && MessageBoxW(NULL, L"Remove WKS Staff Planner from this computer? Close the planner first.\n\nYour plans are kept. They stay in "
                          L"your user folder and come back if you install the planner again.",
                    NAME, MB_YESNO | MB_ICONQUESTION | MB_DEFBUTTON2) != IDYES)
        return 0;
    remove_shortcut(CSIDL_PROGRAMS);
    remove_shortcut(CSIDL_DESKTOPDIRECTORY);
    RegDeleteKeyW(HKEY_CURRENT_USER, UNINSTALL_KEY);
    /* This program is inside the folder, so a short helper removes the folder once it has closed. */
    wchar_t command[3 * MAX_PATH], cmd[MAX_PATH];
    GetEnvironmentVariableW(L"ComSpec", cmd, MAX_PATH);
    _snwprintf(command, 3 * MAX_PATH, L"\"%s\" /c ping -n 3 127.0.0.1 >nul & rmdir /s /q \"%s\"", cmd, installed);
    command[3 * MAX_PATH - 1] = 0;
    STARTUPINFOW si = {sizeof si};
    PROCESS_INFORMATION pi;
    wchar_t temp[MAX_PATH];
    GetTempPathW(MAX_PATH, temp);
    if (CreateProcessW(NULL, command, NULL, NULL, FALSE, CREATE_NO_WINDOW, NULL, temp, &si, &pi)) {
        CloseHandle(pi.hThread);
        CloseHandle(pi.hProcess);
    }
    say(L"WKS Staff Planner has been removed. Your plans are kept.", MB_ICONINFORMATION);
    return 0;
}

/* Two clear choices; falls back to a plain Yes/No/Cancel box where task dialogs are not available. */
static int ask(void) {
    BOOL update = exists(installed);
    TASKDIALOG_BUTTON buttons[] = {
        {IDC_RUN, L"Run now\nUse the planner from this folder without installing it."},
        {IDC_INSTALL, update ? L"Install (update)\nReplace the installed copy with this version. Your plans are kept."
                             : L"Install\nCopy the planner to this computer for you, with Start menu and desktop shortcuts. "
                               L"No administrator password is needed."},
    };
    TASKDIALOGCONFIG c = {sizeof c};
    c.dwFlags = TDF_USE_COMMAND_LINKS | TDF_ALLOW_DIALOG_CANCELLATION;
    c.dwCommonButtons = TDCBF_CANCEL_BUTTON;
    c.pszWindowTitle = NAME;
    c.pszMainIcon = TD_INFORMATION_ICON;
    c.pszMainInstruction = L"Run the planner or install it?";
    c.pszContent = L"Your plans are saved in your own Windows user folder either way.";
    c.cButtons = 2;
    c.pButtons = buttons;
    c.nDefaultButton = IDC_RUN;
    int chosen = 0;
    typedef HRESULT(WINAPI * TaskDialogFn)(const TASKDIALOGCONFIG *, int *, int *, BOOL *);
    HMODULE comctl = LoadLibraryW(L"comctl32.dll");
    TaskDialogFn dialog = comctl ? (TaskDialogFn)(void *)GetProcAddress(comctl, "TaskDialogIndirect") : NULL;
    if (!dialog || FAILED(dialog(&c, &chosen, NULL, NULL))) {
        int answer = MessageBoxW(NULL, L"Install WKS Staff Planner on this computer?\n\nYes: install it for you, with "
                                       L"Start menu and desktop shortcuts.\nNo: just run it now from this folder.",
                                 NAME, MB_YESNOCANCEL | MB_ICONQUESTION | MB_DEFBUTTON2);
        chosen = answer == IDYES ? IDC_INSTALL : answer == IDNO ? IDC_RUN : 0;
    }
    if (chosen == IDC_RUN) return run_planner(here);
    if (chosen == IDC_INSTALL) return install();
    return 0;
}

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR args, int show) {
    (void)instance; (void)previous; (void)show;
    wchar_t local[MAX_PATH];
    GetModuleFileNameW(NULL, here, MAX_PATH);
    *wcsrchr(here, L'\\') = 0;
    if (FAILED(SHGetFolderPathW(NULL, CSIDL_LOCAL_APPDATA, NULL, 0, local))) {
        say(L"Windows did not give a user folder for the planner.", MB_ICONERROR);
        return 1;
    }
    join(installed, local, L"Programs\\" NAME);
    CoInitializeEx(NULL, COINIT_APARTMENTTHREADED);
    INITCOMMONCONTROLSEX icc = {sizeof icc, ICC_STANDARD_CLASSES};
    InitCommonControlsEx(&icc);
    int result;
    quiet = wcsstr(args, L"--quiet") != NULL;
    if (wcsstr(args, L"--uninstall")) result = uninstall();
    else if (wcsstr(args, L"--install")) result = install();
    else if (same_folder(here, installed)) result = run_planner(here);
    else result = ask();
    CoUninitialize();
    return result;
}
