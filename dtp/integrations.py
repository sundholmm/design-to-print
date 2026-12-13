"""Resolve local tools without starting applications or inferring live capability."""
import os
from pathlib import Path
import shutil
import sys


def preview_python(root, platform=sys.platform):
    suffix = 'Scripts/python.exe' if platform == 'win32' else 'bin/python'
    folder = root/'local'/'preview-env'
    legacy = root/'local'/'preview315'
    if not folder.exists() and (legacy/suffix).is_file():
        folder = legacy
    if folder.is_symlink() or folder.parent.is_symlink():
        raise ValueError('Expected a local preview environment')
    return folder/suffix


def tool_path(key, default, executable=None):
    if key in os.environ:
        path = Path(os.environ[key])
        if not path.is_absolute():
            raise ValueError(f'{key} must be an absolute path')
        return path
    if executable and not default.is_file():
        found = shutil.which(executable)
        if found:
            return Path(found).absolute()
    return default


def bundle(name):
    return Path('/Applications')/(name+'.app')/'Contents'


# Only SolidCraft CLI discovery is portable. Studio export remains a macOS integration.
CAD = tool_path('DTP_SOLIDCRAFT_CLI', bundle('SolidCraft')/'MacOS/solidcraft-cli', 'solidcraft-cli')
STUDIO = tool_path('DTP_STUDIO', bundle('BambuStudio')/'MacOS/BambuStudio')
CATALOG = tool_path('DTP_STUDIO_CATALOG', STUDIO.parent.parent/'Resources/profiles/BBL.json')
