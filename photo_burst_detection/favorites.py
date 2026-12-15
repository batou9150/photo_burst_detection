"""Favorites: the photos starred to make a selection (prints, a calendar, a photo book...), shared by every user.

Each folder keeps its favorites in a hidden FILE_NAME: {"files": {name: {"by": email, "at": iso date}}}.
The file name is the key: renaming a photo (rename.py) moves its star, trashing it keeps the star so a restore
brings it back. Callers check the names: this module only reads and writes the file.
"""
import json
import os
import tempfile
import threading
from datetime import datetime

FILE_NAME = '.favorites.json'

# read-modify-write of a favorites file, one at a time within this process
_lock = threading.Lock()


def read(folder):
    """{name: {"by": ..., "at": ...}} of the photos starred in folder; empty when the file is missing or broken"""
    try:
        with open(os.path.join(folder, FILE_NAME), encoding='utf-8') as f:
            files = json.load(f).get('files')
    except (OSError, ValueError, AttributeError):
        return {}
    return files if isinstance(files, dict) else {}


def _write(folder, files):
    path = os.path.join(folder, FILE_NAME)
    if not files:
        if os.path.exists(path):
            os.remove(path)
        return
    # a temporary file then a rename: a reader never sees half a file
    fd, tmp = tempfile.mkstemp(prefix='.favorites-', suffix='.tmp', dir=folder)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump({'files': files}, f, indent=1, sort_keys=True)
        os.replace(tmp, path)
    except BaseException:
        os.remove(tmp)
        raise


def set_favorite(folder, names, favorite, user=None):
    """star (favorite=True) or unstar the photos names of folder"""
    with _lock:
        files = read(folder)
        for name in names:
            if favorite:
                files.setdefault(name, {'by': user, 'at': datetime.now().isoformat(timespec='seconds')})
            else:
                files.pop(name, None)
        _write(folder, files)


def rename(folder, renames):
    """move the stars of renamed photos: renames is a list of (old name, new name)"""
    with _lock:
        files = read(folder)
        moved = {old: files.pop(old) for old, new in renames if old in files}
        if not moved:
            return
        for old, new in renames:
            if old in moved:
                files[new] = moved[old]
        _write(folder, files)


def clear(folder):
    with _lock:
        _write(folder, {})
