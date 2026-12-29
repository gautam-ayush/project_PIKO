import argparse
import ctypes
import importlib
import os
import platform

from . import agent, config, ollama_server


def check(cfg):
    print(f"System : {platform.system()} {platform.release()}, Python {platform.python_version()}")
    print(f"Models : {config.model_path(cfg)}")
    print(f"Ollama : {ollama_server.find_binary(cfg) or 'NOT FOUND - https://ollama.com/download'}")
    print(f"Wake   : hold {cfg['hotkey']} for {cfg['hold_seconds']}s")
    for module in ("tkinter", "pynput", "pyautogui", "pywinauto", "PIL", "pyperclip", "psutil",
                   "send2trash"):
        try:
            importlib.import_module(module)
            print(f"  ok      {module}")
        except Exception as exc:
            print(f"  MISSING {module}: {exc}")


def main():
    parser = argparse.ArgumentParser(prog="piko")
    parser.add_argument("--cli", action="store_true", help="use the terminal instead of the window")
    parser.add_argument("--download-model", action="store_true", help="download the model into model/")
    parser.add_argument("--check", action="store_true", help="diagnose the installation")
    args = parser.parse_args()
    if os.name == "nt":             # keep screenshot and click coordinates in step
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except (AttributeError, OSError):
            pass
    cfg = config.load()
    try:
        if args.check:
            check(cfg)
        elif args.download_model:
            ollama_server.pull(cfg)
            print(f"Done. Model stored in {config.model_path(cfg)}")
        elif args.cli:
            bot = agent.Agent(cfg, agent.UI())
            while True:
                task = input("\nyou> ").strip()
                if task in ("exit", "quit"):
                    break
                if task:
                    print("piko>", bot.run(task))
        else:
            from .app import App
            App().run()
    except (KeyboardInterrupt, EOFError):
        print()
    except (RuntimeError, OSError) as exc:
        raise SystemExit(f"PIKO: {exc}")
    finally:
        ollama_server.stop()
