"""Decide whether an action is allowed, needs the user's OK, or is refused.

This is a seat belt, not a sandbox: pattern lists cannot catch every harmful action.
"""
import re

BLOCKED_COMMANDS = [
    r"\bformat(\.com)?\s+[a-z]:", r"\bformat-volume\b", r"\bclear-disk\b", r"\bdiskpart\b",
    r"\bmkfs(\.\w+)?\b", r"\brm\s+(-\S+\s+)*(/|~|\$HOME)(\s|$)",
    r"\b(rmdir|rd|del)\s+(/\w\s+)*[a-z]:\\?(\*(\.\*)?)?(\s|$)",
    r"\bremove-item\b.*\s[a-z]:\\?\*?(\s|$)",
    r"\bvssadmin\s+delete\b", r"\bbcdedit\b", r"\bcipher\s+/w", r"\breg\s+delete\s+hklm\b",
]

# tools that only look
READ_ONLY = {"system_info", "list_windows", "ui_elements", "read_screen", "list_files",
             "read_file", "clipboard_read", "wait", "fetch_page"}
# tools that bring in text somebody else may have written
UNTRUSTED_SOURCES = {"ui_elements", "read_screen", "read_file", "fetch_page", "clipboard_read",
                     "run_command", "list_windows", "list_files"}
ALWAYS_CONFIRM = {"run_command", "delete_path", "move_path", "close_window"}
# confirmed after PIKO has read outside text, because it might contain planted instructions
AFTER_UNTRUSTED = ALWAYS_CONFIRM | {"write_file", "fetch_page", "open_url", "web_search", "open_app"}
RUNNABLE = r"\.(bat|cmd|ps1|vbs|vbe|js|jse|wsf|exe|msi|reg|scr|hta|jar|py|pyw|lnk)\b"
# places where typing Enter runs something
SHELL_PROCESSES = ("cmd.exe", "powershell.exe", "pwsh.exe", "windowsterminal.exe", "conhost.exe",
                   "bash.exe", "wsl.exe", "searchhost.exe", "searchapp.exe")
RISKY_KEYS = ("delete", "alt+f4", "win+r", "win+x", "ctrl+alt")


def blocked_reason(name, args):
    key = {"run_command": "command", "type_text": "text"}.get(name)
    if key:
        text = str(args.get(key, "")).lower()
        if any(re.search(p, text) for p in BLOCKED_COMMANDS):
            return "This could destroy data or the system, so PIKO never does it."
    return None


def is_shell_window(window):
    w = window.lower()
    return w == "run" or w.startswith("run [") or any(p in w for p in SHELL_PROCESSES)


def needs_confirmation(mode, name, args, tainted=False, window="", overwrites=False):
    if name in READ_ONLY and not (name == "fetch_page" and tainted):
        return False
    if mode == "strict":
        return True
    if name in ("type_text", "press_keys") and is_shell_window(window):
        return True
    if name == "open_app":
        target = str(args.get("name", "")).lower()
        if re.search(RUNNABLE, target) or re.search(r"\s[-/]|[&|;<>]", target):
            return True
    if name == "write_file":
        path = str(args.get("path", "")).lower()
        if re.search(RUNNABLE, path) or "startup" in path:
            return True
    if tainted and name in AFTER_UNTRUSTED:
        return True
    if mode == "auto":
        return False
    if name in ALWAYS_CONFIRM or (name == "write_file" and overwrites):
        return True
    if name == "press_keys":
        keys = str(args.get("keys", "")).lower().replace(" ", "").replace("windows", "win")
        return any(r in keys for r in RISKY_KEYS)
    if name == "type_text":
        return tainted and ("\n" in str(args.get("text", "")) or bool(args.get("press_enter")))
    return False
