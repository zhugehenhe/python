# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller 打包配置文件
用于本地打包（非 GitHub Actions）

使用方法:
  pip install pyinstaller
  pyinstaller baidu_uploader.spec
"""

import sys
from PyInstaller.utils.hooks import collect_all, collect_submodules

# 收集所有必需的包
flask_datas, flask_binaries, flask_hiddenimports = collect_all('flask')
werkzeug_datas, werkzeug_binaries, werkzeug_hiddenimports = collect_all('werkzeug')
py7zr_datas, py7zr_binaries, py7zr_hiddenimports = collect_all('py7zr')

# 合并所有数据和隐藏导入
all_datas = flask_datas + werkzeug_datas + py7zr_datas + [
    ('web_app.py', '.'),
    ('baidu_uploader.py', '.'),
]
all_binaries = flask_binaries + werkzeug_binaries + py7zr_binaries
all_hiddenimports = flask_hiddenimports + werkzeug_hiddenimports + py7zr_hiddenimports + [
    'flask',
    'werkzeug',
    'py7zr',
    'bypy',
    'jinja2',
    'jinja2.ext',
    'requests',
    'urllib3',
]

# 主程序打包配置（带 GUI）
a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=all_binaries,
    datas=all_datas,
    hiddenimports=all_hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='BaiduUploader',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # 不显示控制台窗口
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,  # 可以添加图标: icon='icon.ico'
)
