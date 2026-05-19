# -*- coding: utf-8 -*-
from __future__ import annotations

import os
import shutil
import subprocess
import sys


PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
WEBUI_DIR = os.path.join(PROJECT_DIR, 'webui')
ELECTRON_DIR = os.path.join(PROJECT_DIR, 'electron')
DIST_DIR = os.path.join(PROJECT_DIR, 'dist')
BUILD_DIR = os.path.join(PROJECT_DIR, 'build', 'paperlab-backend')
RELEASE_DIR = os.path.join(PROJECT_DIR, 'release')
BACKEND_SPEC = os.path.join(PROJECT_DIR, 'paperlab-backend.spec')


def run(command: list[str], cwd: str) -> None:
    command = [resolve_command(command[0]), *command[1:]]
    print(f'[package] running in {cwd}: {" ".join(command)}')
    subprocess.check_call(command, cwd=cwd)


def resolve_command(name: str) -> str:
    if os.name == 'nt':
        for suffix in ('.cmd', '.exe', '.bat'):
            resolved = shutil.which(f'{name}{suffix}')
            if resolved:
                return resolved
    resolved = shutil.which(name)
    if resolved:
        return resolved
    return name


def ensure_node_modules() -> None:
    if not os.path.isdir(os.path.join(WEBUI_DIR, 'node_modules')):
        run(['npm', 'install'], WEBUI_DIR)
    if not os.path.isdir(os.path.join(ELECTRON_DIR, 'node_modules')):
        run(['npm', 'install'], ELECTRON_DIR)


def build_webui() -> None:
    run(['npm', 'run', 'build'], WEBUI_DIR)


def build_backend() -> str:
    os.makedirs(DIST_DIR, exist_ok=True)
    run(
        [
            sys.executable,
            '-m',
            'PyInstaller',
            '--clean',
            '--noconfirm',
            '--distpath',
            DIST_DIR,
            '--workpath',
            BUILD_DIR,
            BACKEND_SPEC,
        ],
        PROJECT_DIR,
    )
    backend_exe = os.path.join(DIST_DIR, 'paperlab-backend.exe')
    if not os.path.isfile(backend_exe):
        raise FileNotFoundError(f'Backend sidecar was not created: {backend_exe}')
    return backend_exe


def build_installer() -> None:
    os.makedirs(RELEASE_DIR, exist_ok=True)
    run(['npm', 'run', 'dist'], ELECTRON_DIR)


def main() -> None:
    os.environ.setdefault('CSC_IDENTITY_AUTO_DISCOVERY', 'false')
    ensure_node_modules()
    build_webui()
    backend_exe = build_backend()
    print(f'[package] backend sidecar ready: {backend_exe}')
    build_installer()
    print(f'[package] done. Installer output: {RELEASE_DIR}')


if __name__ == '__main__':
    main()
