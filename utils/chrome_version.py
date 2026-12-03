import os
import winreg
from pathlib import Path

import pefile


def find_chrome() -> Path:
    app_paths_key = r"Software\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe"
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            access = winreg.KEY_READ | view
            try:
                with winreg.OpenKey(hive, app_paths_key, 0, access) as key:
                    value, _ = winreg.QueryValueEx(key, "")
            except OSError:
                continue

            if isinstance(value, str) and value:
                path = Path(os.path.expandvars(value.strip('"')))
                if path.is_file():
                    return path

    for directory in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        root = os.environ.get(directory)
        if root:
            path = Path(root) / "Google" / "Chrome" / "Application" / "chrome.exe"
            if path.is_file():
                return path

    raise FileNotFoundError("Google Chrome não encontrado para iniciar o WaSys.")


def read_executable_version(path: Path) -> str:
    resource_directory = pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"]
    with pefile.PE(str(path), fast_load=True) as executable:
        executable.parse_data_directories(directories=[resource_directory])
        version_info = getattr(executable, "VS_FIXEDFILEINFO", [])
        if not version_info:
            raise ValueError(f"Não foi possível ler a versão de {path}.")
        version = version_info[0]

    return (
        f"{version.FileVersionMS >> 16}.{version.FileVersionMS & 0xffff}."
        f"{version.FileVersionLS >> 16}.{version.FileVersionLS & 0xffff}"
    )
