import os
import re
from datetime import datetime, timedelta

from werkzeug.security import safe_join

from photo_burst_detection import favorites

# photos shown in bursts and folders
PHOTO_EXTENSIONS = {'.jpg', '.jpeg'}

# hidden folder, in each photo folder, where deleted photos go
TRASH_DIR = '.trash'


def free_path(folder, name):
    """path of name in folder, suffixed with _1, _2... when a file already has that name"""
    stem, ext = os.path.splitext(name)
    path, i = os.path.join(folder, name), 0
    while os.path.exists(path):
        i += 1
        path = os.path.join(folder, f'{stem}_{i}{ext}')
    return path


class Scanner:
    directories = []
    path = None

    def __init__(self, path, logger):
        self.logger = logger
        path = path.rstrip('/').rstrip('\\')
        self.parent = os.path.dirname(path)
        self.set_path(path)

    def set_path(self, *path):
        self.path = os.path.join(*path)
        self.load_directories()

    def get_siblings(self):
        siblings = sorted([directory
                           for directory in os.listdir(self.parent)
                           if not directory.startswith('.') and not directory.startswith('@')
                           and os.path.isdir(os.path.join(self.parent, directory))
                           ])
        return siblings

    def get_link(self, path):
        return path.replace(self.path, '').replace('\\', '/')

    def get_fullpath(self, *paths):
        # safe_join returns None when the result would escape self.path (.., absolute paths, ...)
        fullpath = safe_join(self.path, *[p.replace('\\', '/').lstrip('/') for p in paths])
        if fullpath is None:
            raise ValueError(f'{"/".join(paths)} is outside of {self.path}')
        return fullpath

    def load_directories(self):
        self.directories = []
        for root, dirs, files in self.walk():
            files = [f for f in files if not f.startswith('.')]
            if root != self.path and not root.lower().endswith('video') and len(files) > 0:
                self.directories.append({'name': os.path.basename(root),
                                         'link': self.get_link(root),
                                         'size': len(files),
                                         'bursts': len(self.get_bursts(self.get_link(root))),
                                         'undated': sum(1 for f in files if extract_date(f) is None),
                                         })
        self.directories = sorted(self.directories, key=lambda d: d['link'])

    def walk(self):
        """os.walk of the root, without hidden folders such as the trash"""
        for root, dirs, files in os.walk(self.path):
            dirs[:] = sorted(d for d in dirs if not d.startswith('.') and not d.startswith('@'))
            yield root, dirs, files

    def refresh(self):
        self.load_directories()

    def delete_photo(self, path):
        """move a photo to the hidden trash folder of its folder; returns its name in the trash"""
        fullpath = self.get_fullpath(path)
        if not os.path.isfile(fullpath) or os.path.basename(os.path.dirname(fullpath)) == TRASH_DIR:
            raise Exception(str(path) + ' not found or not a file')
        trash = os.path.join(os.path.dirname(fullpath), TRASH_DIR)
        os.makedirs(trash, exist_ok=True)
        target = free_path(trash, os.path.basename(fullpath))
        os.rename(fullpath, target)
        return os.path.basename(target)

    def list_trash(self, path):
        """the photos in the trash of a folder"""
        trash = os.path.join(self.get_fullpath(path), TRASH_DIR)
        if not os.path.isdir(trash):
            return []
        return [{'name': f,
                 'link': '/photo' + self.get_link(os.path.join(trash, f)),
                 'datetime_fmt': extract_date(f, '%d/%m/%Y %H:%M:%S'),
                 } for f in sorted(os.listdir(trash))
                if not f.startswith('.') and os.path.isfile(os.path.join(trash, f))]

    def restore_photo(self, path, name):
        """move a photo back from the trash of a folder; returns its restored name"""
        folder = self.get_fullpath(path)
        trash = os.path.join(folder, TRASH_DIR)
        source = os.path.join(trash, os.path.basename(name))
        if os.path.basename(name) != name or name.startswith('.') or not os.path.isfile(source):
            raise Exception(f'{name} not found in the trash')
        target = free_path(folder, name)
        os.rename(source, target)
        if not os.listdir(trash):
            os.rmdir(trash)
        return os.path.basename(target)

    def get_directories(self, f=None):
        return self.directories if f is None else [d for d in self.directories if f in d]

    def get_namings(self):
        results = []
        # video folders included: their files are renamed too
        for root, dirs, files in self.walk():
            files = [f for f in files if not f.startswith('.')]
            if root != self.path and len(files) > 0:
                results.append({'directory': self.get_link(root),
                                'prefix': {extract_prefix(f) for f in files},
                                'extension': {os.path.splitext(f)[1] for f in files},
                                'undated': sum(1 for f in files if extract_date(f) is None),
                                'size': len(files),
                                })
        return sorted(results, key=lambda x: x['directory'])

    def get_bursts(self, path, seconds=2):
        prev_date = datetime(1970, 1, 1)
        prev_file = None

        self.logger.info(f'Scanner:get_bursts from {path}')
        results = [[]]
        starred = self.get_favorites(path)
        files = sorted([[f, extract_date(f)] for f in self.list_photos(path)], key=lambda x: str(x[1]))
        for [file, date] in files:
            if date is None:
                print('WARN ' + file)
                continue
            if date - prev_date < timedelta(seconds=seconds):
                results[-1].append(prev_file)
                results[-1].append(file)
            elif len(results[-1]) > 0:
                results.append([])
            prev_date = date
            prev_file = file

        if len(results[-1]) == 0:
            del results[-1]

        # in the order the photos were taken
        bursts = []
        for i, burst in enumerate(results):
            burst = sorted(set(burst), key=lambda f: (extract_date(f), f))
            bursts.append({
                'id': i + 1,
                'files': [{
                    'name': os.path.basename(f),
                    'link': '/photo' + self.get_link(f),
                    'datetime_fmt': extract_date(f, '%d/%m/%Y %H:%M:%S'),
                    'datetime': extract_date(f, '%d/%m/%Y %H:%M:%S.%f'),
                    'time_ms': extract_date(f, '%H:%M:%S.%f')[:-3],
                    'favorite': os.path.basename(f) in starred,
                } for f in burst],
                'start': extract_date(burst[0]),
                'end': extract_date(burst[-1]),
                'size': len(burst)})
        return bursts

    def list_photos(self, path):
        """full paths of the jpeg photos of a folder, whatever the case of their extension"""
        folder = self.get_fullpath(path)
        if not os.path.isdir(folder):
            return []
        return sorted(os.path.join(folder, f) for f in os.listdir(folder)
                      if not f.startswith('.') and os.path.splitext(f)[1].lower() in PHOTO_EXTENSIONS)

    def get_folder(self, path):
        self.logger.info(f'Scanner:get_folder from {path}')
        return self.photo_infos(self.list_photos(path), self.get_favorites(path))

    def photo_infos(self, fullpaths, starred=()):
        """the photos of fullpaths, in the order they were taken, photos without a date last"""
        files = sorted([[f, extract_date(f)] for f in fullpaths],
                       key=lambda x: (x[1] is None, x[1] or datetime.min, x[0]))
        return [{
            'name': os.path.basename(f),
            'link': '/photo' + self.get_link(f),
            'date': date,
            'datetime_fmt': extract_date(f, '%d/%m/%Y %H:%M:%S'),
            'datetime': extract_date(f, '%d/%m/%Y %H:%M:%S.%f'),
            'time_ms': date.strftime('%H:%M:%S.%f')[:-3] if date else None,
            'favorite': os.path.basename(f) in starred,
        } for [f, date] in files]

    def get_favorites(self, path):
        """names of the photos starred in a folder that are still there (not renamed outside the app, nor trashed)"""
        folder = self.get_fullpath(path)
        return {name for name in favorites.read(folder)
                if is_photo_name(name) and os.path.isfile(os.path.join(folder, name))}

    def set_favorites(self, path, names, favorite, user=None):
        """star or unstar photos of a folder; returns (names done, [{name, error}])"""
        folder = self.get_fullpath(path)
        done, failed = [], []
        for name in names:
            if not isinstance(name, str) or os.path.basename(name) != name or not is_photo_name(name):
                failed.append({'name': name, 'error': f'{name} is not a photo name'})
            elif favorite and not os.path.isfile(os.path.join(folder, name)):
                failed.append({'name': name, 'error': f'{name} not found'})
            else:
                done.append(name)
        if done:
            favorites.set_favorite(folder, done, favorite, user)
        return done, failed

    def list_favorites(self):
        """the starred photos of every folder: [{'link': '/a', 'files': [...]}], folders in order"""
        groups = []
        for d in self.directories:
            starred = self.get_favorites(d['link'])
            if starred:
                folder = self.get_fullpath(d['link'])
                groups.append({'link': d['link'],
                               'files': self.photo_infos([os.path.join(folder, n) for n in starred], starred)})
        return groups

    def clear_favorites(self):
        for d in self.directories:
            favorites.clear(self.get_fullpath(d['link']))

    def get_folder_days(self, path):
        """the photos of a folder grouped by the day they were taken: [{'day': date or None, 'files': [...]}]"""
        days = []
        for file in self.get_folder(path):
            day = file['date'].date() if file['date'] else None
            if not days or days[-1]['day'] != day:
                days.append({'day': day, 'files': []})
            days[-1]['files'].append(file)
        return days


def is_photo_name(name):
    return not name.startswith('.') and os.path.splitext(name)[1].lower() in PHOTO_EXTENSIONS


def extract_date(s, dst_fmt=None):
    # _YYYYMMDD_HHMMSS followed by up to 3 optional digits of fractions of a second
    match = re.search(r'_(\d{8}_\d{6})(\d{0,3})', s)
    if not match:
        return None
    sdate = datetime.strptime(match.group(1), '%Y%m%d_%H%M%S')
    if match.group(2):
        sdate += timedelta(microseconds=int(match.group(2).ljust(6, '0')))
    return sdate.strftime(dst_fmt) if dst_fmt else sdate


def extract_prefix(s):
    match = os.path.basename(s).split('_')
    if len(match) == 0:
        return None
    return match[0]
