# -*- mode: python ; coding: utf-8 -*-

import os
import sys

from PyInstaller.utils.hooks import collect_submodules


SPEC_DIR = os.path.abspath(SPECPATH)


def _require_path(relative_path):
    absolute_path = os.path.join(SPEC_DIR, *relative_path.split('/'))
    if not os.path.exists(absolute_path):
        raise FileNotFoundError(f'Missing resource: {absolute_path}')
    return absolute_path


datas = [
    (_require_path('modules/prompt_defaults.json'), 'modules'),
]

for relative_dir, target_root in (
    ('Management', 'Management'),
    ('Introduction', 'Introduction'),
):
    source_root = _require_path(relative_dir)
    for current_root, _dirnames, filenames in os.walk(source_root):
        relative_subdir = os.path.relpath(current_root, source_root)
        destination_dir = target_root if relative_subdir == '.' else os.path.join(target_root, relative_subdir)
        for filename in filenames:
            datas.append((os.path.join(current_root, filename), destination_dir))

hiddenimports = list(
    dict.fromkeys(
        [
            'backend.server',
            'uvicorn',
            'uvicorn.logging',
            'uvicorn.loops',
            'uvicorn.loops.auto',
            'uvicorn.protocols',
            'uvicorn.protocols.http',
            'uvicorn.protocols.http.auto',
            'uvicorn.protocols.websockets',
            'uvicorn.protocols.websockets.auto',
            'uvicorn.lifespan',
            'uvicorn.lifespan.on',
            'fastapi',
            'starlette',
            'pydantic',
            'fitz',
            'docx',
            'docx.shared',
            'docx.enum.text',
            *collect_submodules('backend'),
            *collect_submodules('modules'),
        ]
    )
)

excludes = ['tkinter'] if sys.platform != 'win32' else []

a = Analysis(
    ['backend/server.py'],
    pathex=[SPEC_DIR],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='paperlab-backend',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
