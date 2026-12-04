"""Optional: package the app as a program with PyInstaller, ON THE SYSTEM IT IS FOR (PyInstaller cannot build for another one).

    Windows:  windows\\.venv\\Scripts\\python.exe -m pip install -r desktop\\requirements-build.txt
              windows\\.venv\\Scripts\\python.exe -I -B windows\\tools\\app_package\\build_package.py   -> app\\dist\\FX30\\FX30.exe
    macOS:    macos/.venv/bin/python -m pip install -r desktop/requirements-build.txt
              macos/.venv/bin/python -I -B windows/tools/app_package/build_package.py   -> app/dist/FX30.app (unsigned: right-click > Open once)
    Linux:    linux/.venv/bin/python -m pip install -r desktop/requirements-build.txt
              linux/.venv/bin/python -I -B windows/tools/app_package/build_package.py   -> app/dist/FX30/FX30

The program is the app plus Python, tkinter, its fonts, pyusb and pycryptodomex (macOS: libusb-package too). It stays inside this
repository (anywhere under it): it finds windows/tools above itself and runs the kit's own scripts from there, as the app run from source
does. It runs them with the kit's Python environment when there is one (windows/.venv, macos/.venv, linux/.venv); without it, the
program itself runs them as Python would. The kit's scripts are read at run time, so PyInstaller cannot see what they import: this
script lists every module they import that this Python has as a hidden import, as the base kit's desktop/build_package.py does. Nothing
is downloaded by the program; PyInstaller itself comes from desktop/requirements-build.txt.
"""
import ast
import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
APP = REPO / "app"
NAME = "FX30"


def imported_modules(source):
    names = set()
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return names
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            names.add(node.module)
    return names


def hidden_imports():
    """Every module the kit's and the app's Python files import that is not one of their own files and that this Python can import."""
    own, wanted = {"pmca"}, set()
    for folder in (REPO / "windows" / "tools", APP):
        for p in folder.rglob("*.py"):
            if "dist" in p.parts or "build" in p.parts:
                continue
            own.add(p.stem)
            wanted |= imported_modules(p.read_text(encoding="utf-8", errors="replace"))
    out = []
    for name in sorted(wanted):
        if name.split(".")[0] in own:
            continue
        try:
            if importlib.util.find_spec(name) is not None:
                out.append(name)
        except (ImportError, ValueError):
            continue
    return out


def main():
    try:
        import PyInstaller.__main__ as pyi
    except ImportError:
        raise SystemExit("PyInstaller is not installed in this Python: pip install -r desktop/requirements-build.txt")
    sep = ";" if sys.platform == "win32" else ":"
    args = [str(APP / "fx30_app.py"), "--noconfirm", "--onedir", "--windowed", "--name", NAME,
            "--distpath", str(APP / "dist"), "--workpath", str(APP / "build"), "--specpath", str(APP / "build"),
            "--paths", str(APP), "--add-data", "%s%sfont" % (APP / "font", sep),
            "--collect-submodules", "usb", "--collect-submodules", "Cryptodome"]
    for m in sorted(p.stem for p in APP.glob("*.py") if p.stem != "fx30_app"):
        args += ["--hidden-import", m]                                   # the app's own modules (gui_tk is imported inside main())
    if importlib.util.find_spec("libusb_package") is not None:
        args += ["--collect-all", "libusb_package"]
    for m in hidden_imports():
        args += ["--hidden-import", m]
    print("PyInstaller with %d hidden imports" % sum(1 for a in args if a == "--hidden-import"))
    pyi.run(args)
    print("Built: %s" % (APP / "dist" / (NAME + ".app" if sys.platform == "darwin" else NAME)))
    print("Keep it inside this repository: it finds the kit (windows/tools) above itself.")


if __name__ == "__main__":
    main()
