"""Rename photos and videos to <prefix>_YYYYMMDD_HHMMSS[subsec].<ext> from the date they were taken, in local time.

Files whose name already carries a date (see scan.extract_date) keep their name unless the user forces their rename.
The last batch of renames of a folder is written to a hidden log in that folder, so it can be undone.
"""
import json
import os
import re
import struct
import uuid
from datetime import datetime

from PIL import Image

from photo_burst_detection import favorites
from photo_burst_detection.scan import extract_date

PHOTO_EXTENSIONS = {'.jpg', '.jpeg', '.jfif', '.png', '.heic'}
VIDEO_EXTENSIONS = {'.mp4', '.mov', '.m4v', '.3gp'}
EXTENSION_ALIASES = {'.jpeg': '.jpg', '.jfif': '.jpg'}

LOG_NAME = '.rename-log.json'

# where the date comes from, most reliable first
SOURCE_EXIF = 'exif'
SOURCE_VIDEO = 'video'
SOURCE_NAME = 'name'
SOURCE_MODIFIED = 'modified'
# a date from these sources is a guess: the rename is not selected by default
UNRELIABLE_SOURCES = {SOURCE_MODIFIED}

STATUS_RENAME = 'rename'
STATUS_KEEP = 'keep'
STATUS_NO_DATE = 'no date'
STATUS_SKIP = 'skip'

EXIF_IFD = 0x8769
EXIF_DATETIME = 0x0132
EXIF_DATETIME_ORIGINAL = 0x9003
EXIF_SUBSEC_ORIGINAL = 0x9291

# seconds between the QuickTime epoch (1904-01-01) and the Unix epoch (1970-01-01)
QUICKTIME_EPOCH_OFFSET = 2082844800

NAME_PATTERNS = [
    # WhatsApp Image 2026-09-12 at 15.11.18 (1).jpeg
    re.compile(r'(\d{4})-(\d{2})-(\d{2}) at (\d{2})\.(\d{2})\.(\d{2})'),
    # VID-20260609-WA0005.mp4 / IMG-20260609-WA0005.jpg: day only
    re.compile(r'-(\d{4})(\d{2})(\d{2})-WA\d+', re.IGNORECASE),
]


def media_type(filename):
    ext = os.path.splitext(filename)[1].lower()
    if ext in PHOTO_EXTENSIONS:
        return 'photo'
    if ext in VIDEO_EXTENSIONS:
        return 'video'
    return None


def normalize_extension(filename):
    ext = os.path.splitext(filename)[1].lower()
    return EXTENSION_ALIASES.get(ext, ext)


def read_exif_date(path):
    """local date the photo was taken, from EXIF, with its sub-seconds digits"""
    try:
        with Image.open(path) as image:
            exif = image.getexif()
    except Exception:
        return None, ''
    details = exif.get_ifd(EXIF_IFD)
    value = details.get(EXIF_DATETIME_ORIGINAL) or exif.get(EXIF_DATETIME)
    if not value:
        return None, ''
    try:
        date = datetime.strptime(str(value).strip('\x00 '), '%Y:%m:%d %H:%M:%S')
    except ValueError:
        return None, ''
    subsec = re.sub(r'\D', '', str(details.get(EXIF_SUBSEC_ORIGINAL) or ''))
    return date, subsec


def _atoms(f, start, end):
    """yield (type, payload offset, payload end) of the MP4/QuickTime atoms between start and end"""
    offset = start
    while offset + 8 <= end:
        f.seek(offset)
        header = f.read(8)
        if len(header) < 8:
            return
        size, kind = struct.unpack('>I4s', header)
        payload = offset + 8
        if size == 1:
            large = f.read(8)
            if len(large) < 8:
                return
            size = struct.unpack('>Q', large)[0]
            payload = offset + 16
        elif size == 0:
            size = end - offset
        if size < payload - offset:
            return
        yield kind, payload, offset + size
        offset += size


def read_video_date(path):
    """local date the video was recorded, from the creation time (UTC) of its movie header"""
    try:
        with open(path, 'rb') as f:
            end = os.fstat(f.fileno()).st_size
            for kind, payload, atom_end in _atoms(f, 0, end):
                if kind != b'moov':
                    continue
                for sub, sub_payload, _ in _atoms(f, payload, atom_end):
                    if sub != b'mvhd':
                        continue
                    f.seek(sub_payload)
                    version = f.read(4)[0]
                    seconds = struct.unpack('>Q' if version == 1 else '>I', f.read(8 if version == 1 else 4))[0]
                    if seconds == 0:
                        return None
                    return datetime.fromtimestamp(seconds - QUICKTIME_EPOCH_OFFSET)
    except (OSError, struct.error, IndexError, OverflowError, ValueError):
        return None
    return None


def read_name_date(filename):
    for pattern in NAME_PATTERNS:
        match = pattern.search(filename)
        if match:
            try:
                return datetime(*map(int, match.groups()))
            except ValueError:
                return None
    return None


def read_timestamp(path):
    """(date, subsec, source) of a photo or video, from the most reliable source available"""
    kind = media_type(path)
    if kind == 'photo':
        date, subsec = read_exif_date(path)
        if date:
            return date, subsec, SOURCE_EXIF
    elif kind == 'video':
        date = read_video_date(path)
        if date:
            return date, '', SOURCE_VIDEO
    date = read_name_date(os.path.basename(path))
    if date:
        return date, '', SOURCE_NAME
    try:
        return datetime.fromtimestamp(os.path.getmtime(path)).replace(microsecond=0), '', SOURCE_MODIFIED
    except OSError:
        return None, '', None


SUBSEC_DIGITS = 3

# _YYYYMMDD_HHMMSS and its milliseconds, in a name that already has a date
VALID_NAME_DATE = re.compile(r'_(\d{8}_\d{6})(\d{0,3})')


def build_name(date, subsec, prefix, ext, millis=None):
    """<prefix>_YYYYMMDD_HHMMSSmmm<ext>: always 3 digits of milliseconds, so names of a prefix have the same size"""
    if millis is None:
        millis = subsec_millis(subsec)
    return f'{prefix}_{date:%Y%m%d_%H%M%S}{millis:0{SUBSEC_DIGITS}d}{ext}'


def subsec_millis(subsec):
    # EXIF sub-seconds are the digits after the decimal point: '8' = 800 ms, '89' = 890 ms, '8991' = 899 ms
    return int((subsec or '')[:SUBSEC_DIGITS].ljust(SUBSEC_DIGITS, '0'))


def _same_file_name(a, b):
    # NAS shares and macOS are usually case-insensitive: renaming x.JPG to x.jpg is not a conflict
    return a.lower() == b.lower()


def read_valid_name_date(filename):
    """(date, subsec) of a name that already has one, e.g. PXL_20260519_171147072.LS.mp4"""
    match = VALID_NAME_DATE.search(filename)
    if not match:
        return None, ''
    return datetime.strptime(match.group(1), '%Y%m%d_%H%M%S'), match.group(2)


def plan_renames(folder, photo_prefix='IMG', video_prefix='VID'):
    """the renames of the media files of folder, without touching anything.

    A name without a date is renamed from the date the file was taken (selected unless that date is a guess).
    A name that already has a date is kept: renaming it from its metadata is offered, never selected.
    """
    files = sorted(f for f in os.listdir(folder)
                   if not f.startswith('.') and os.path.isfile(os.path.join(folder, f)))
    # never overwrite: an existing file, or a name given to another file of this batch
    # (old names stay taken too: the renames are applied one by one)
    taken = {f.lower() for f in files}
    entries = {}
    for name in files:
        entry = {'name': name, 'new_name': name, 'date': None, 'subsec': '', 'source': None,
                 'kind': media_type(name), 'selected': False}
        if entry['kind'] is None:
            entry['status'] = STATUS_SKIP
        elif extract_date(name):
            entry['status'] = STATUS_KEEP
        else:
            date, subsec, source = read_timestamp(os.path.join(folder, name))
            entry.update(date=date, subsec=subsec, source=source,
                         status=STATUS_RENAME if date else STATUS_NO_DATE)
        entries[name] = entry

    # names without a date first: the optional renames of valid names must not push them aside
    for status in (STATUS_RENAME, STATUS_KEEP):
        for entry in (e for e in entries.values() if e['status'] == status):
            name = entry['name']
            if status == STATUS_KEEP:
                path = os.path.join(folder, name)
                date, subsec, source = read_timestamp(path) if entry['kind'] else (None, '', None)
                if source not in (SOURCE_EXIF, SOURCE_VIDEO):
                    # no metadata: the date of the name is the best one
                    (date, subsec), source = read_valid_name_date(name), SOURCE_NAME
                entry.update(date=date, subsec=subsec, source=source)
            prefix = photo_prefix if entry['kind'] == 'photo' else video_prefix
            ext = normalize_extension(name)
            # a clash takes the next millisecond, so the name keeps its size
            millis = subsec_millis(entry['subsec'])
            candidate = build_name(entry['date'], entry['subsec'], prefix, ext, millis)
            while candidate.lower() in taken and not _same_file_name(candidate, name):
                millis += 1
                if millis >= 10 ** SUBSEC_DIGITS:
                    raise ValueError(f'no free name for {name} in {folder}')
                candidate = build_name(entry['date'], entry['subsec'], prefix, ext, millis)
            entry['new_name'] = candidate
            if candidate != name:
                taken.add(candidate.lower())
                entry['selected'] = status == STATUS_RENAME and entry['source'] not in UNRELIABLE_SOURCES

    plan = []
    for entry in entries.values():
        entry['changed'] = entry['new_name'] != entry['name']
        if entry['date']:
            entry['date_fmt'] = entry['date'].strftime('%d/%m/%Y %H:%M:%S')
        plan.append(entry)
    return plan


def _rename(folder, old, new):
    old_path, new_path = os.path.join(folder, old), os.path.join(folder, new)
    if _same_file_name(old, new):
        # change of case only: go through a temporary name for case-insensitive file systems
        tmp_path = os.path.join(folder, f'.rename-{uuid.uuid4().hex}')
        os.rename(old_path, tmp_path)
        os.rename(tmp_path, new_path)
        return
    if os.path.exists(new_path):
        raise FileExistsError(f'{new} already exists')
    os.rename(old_path, new_path)


def apply_renames(folder, names, photo_prefix='IMG', video_prefix='VID'):
    """rename the files of folder listed in names, as planned now: the new names never come from the caller"""
    names = set(names)
    plan = [e for e in plan_renames(folder, photo_prefix, video_prefix) if e['changed'] and e['name'] in names]
    done = []
    try:
        for entry in plan:
            _rename(folder, entry['name'], entry['new_name'])
            done.append({'from': entry['name'], 'to': entry['new_name']})
    finally:
        if done:
            with open(os.path.join(folder, LOG_NAME), 'w', encoding='utf-8') as f:
                json.dump({'date': datetime.now().isoformat(timespec='seconds'), 'renames': done}, f, indent=1)
            # starred photos stay starred under their new name
            favorites.rename(folder, [(r['from'], r['to']) for r in done])
    return done


def read_log(folder):
    try:
        with open(os.path.join(folder, LOG_NAME), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def undo_renames(folder):
    """revert the last batch of renames of folder; a file renamed or deleted since is left alone"""
    log = read_log(folder)
    if not log:
        return [], []
    undone, failed = [], []
    for rename in reversed(log['renames']):
        old, new = os.path.basename(rename['from']), os.path.basename(rename['to'])
        try:
            if not os.path.isfile(os.path.join(folder, new)):
                raise FileNotFoundError(f'{new} not found')
            _rename(folder, new, old)
            undone.append(rename)
        except OSError as e:
            failed.append({**rename, 'error': str(e)})
    favorites.rename(folder, [(os.path.basename(r['to']), os.path.basename(r['from'])) for r in undone])
    if failed:
        with open(os.path.join(folder, LOG_NAME), 'w', encoding='utf-8') as f:
            json.dump({**log, 'renames': [{'from': r['from'], 'to': r['to']} for r in reversed(failed)]}, f, indent=1)
    else:
        os.remove(os.path.join(folder, LOG_NAME))
    return undone, failed
