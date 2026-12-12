import json
import os
import struct
from datetime import datetime, timezone

import pytest
from PIL import Image

from photo_burst_detection import rename, scanner
from photo_burst_detection.rename import QUICKTIME_EPOCH_OFFSET


def make_jpeg(path, taken=None, subsec=None):
    exif = Image.Exif()
    if taken:
        details = exif.get_ifd(rename.EXIF_IFD)
        details[rename.EXIF_DATETIME_ORIGINAL] = taken
        if subsec:
            details[rename.EXIF_SUBSEC_ORIGINAL] = subsec
    Image.new('RGB', (4, 4)).save(path, 'JPEG', exif=exif)


def atom(kind, payload):
    return struct.pack('>I4s', 8 + len(payload), kind) + payload


def make_video(path, created=None, version=0, moov_last=False):
    """a minimal MP4: ftyp, moov/mvhd with the creation time (UTC), mdat"""
    seconds = int(created.timestamp()) + QUICKTIME_EPOCH_OFFSET if created else 0
    if version == 1:
        mvhd = bytes([1, 0, 0, 0]) + struct.pack('>QQ', seconds, seconds) + bytes(80)
    else:
        mvhd = bytes(4) + struct.pack('>II', seconds, seconds) + bytes(80)
    parts = [atom(b'ftyp', b'isom' + bytes(4)), atom(b'moov', atom(b'mvhd', mvhd)), atom(b'mdat', bytes(32))]
    if moov_last:
        parts = [parts[0], parts[2], parts[1]]
    path.write_bytes(b''.join(parts))


def local(utc):
    return utc.astimezone().replace(tzinfo=None)


@pytest.fixture
def folder(library):
    folder = library / 'root' / 'r'
    folder.mkdir()
    return folder


def plan_by_name(folder, **kwargs):
    return {e['name']: e for e in rename.plan_renames(str(folder), **kwargs)}


def test_exif_date(folder):
    make_jpeg(folder / 'A33B0009-0000.jpg', '2026:10:13 19:21:53', '899')
    entry = plan_by_name(folder)['A33B0009-0000.jpg']
    assert entry['status'] == rename.STATUS_RENAME
    assert entry['source'] == rename.SOURCE_EXIF
    assert entry['new_name'] == 'IMG_20261013_192153899.jpg'
    assert entry['selected']


@pytest.mark.parametrize('version', [0, 1])
@pytest.mark.parametrize('moov_last', [False, True])
def test_video_date_is_local_time(folder, version, moov_last):
    created = datetime(2026, 8, 20, 16, 50, 33, tzinfo=timezone.utc)
    make_video(folder / 'IMG_8003.MOV', created, version=version, moov_last=moov_last)
    entry = plan_by_name(folder)['IMG_8003.MOV']
    assert entry['source'] == rename.SOURCE_VIDEO
    assert entry['new_name'] == f'VID_{local(created):%Y%m%d_%H%M%S}000.mov'


def test_whatsapp_names(folder):
    make_jpeg(folder / 'WhatsApp Image 2026-09-12 at 15.11.18.jpeg')
    make_jpeg(folder / 'WhatsApp Image 2026-09-12 at 15.11.18 (1).jpeg')
    make_video(folder / 'VID-20260609-WA0005.mp4')
    plan = plan_by_name(folder)
    assert plan['WhatsApp Image 2026-09-12 at 15.11.18 (1).jpeg']['new_name'] == 'IMG_20260912_151118000.jpg'
    # same second: the next millisecond, so that both names have the same size
    assert plan['WhatsApp Image 2026-09-12 at 15.11.18.jpeg']['new_name'] == 'IMG_20260912_151118001.jpg'
    assert plan['VID-20260609-WA0005.mp4']['new_name'] == 'VID_20260609_000000000.mp4'
    assert all(e['source'] == rename.SOURCE_NAME and e['selected'] for e in plan.values())


def test_modified_date_is_not_selected(folder):
    make_jpeg(folder / 'photo.jpg')
    os.utime(folder / 'photo.jpg', (0, datetime(2026, 11, 6, 11, 33, 54).timestamp()))
    entry = plan_by_name(folder)['photo.jpg']
    assert entry['source'] == rename.SOURCE_MODIFIED
    assert entry['new_name'] == 'IMG_20261106_113354000.jpg'
    assert not entry['selected']


def test_valid_names_are_kept(folder):
    for name in ('PXL_20261013_172153899.jpg', 'PXL_20260101_182601855.NIGHT.jpg', 'PXL_20260424_163602706~2.mp4',
                 'IMG_20260101_120000.JPEG', 'VID_20260504_131535000.mp4'):
        (folder / name).touch()
    plan = plan_by_name(folder)
    assert all(e['status'] == rename.STATUS_KEEP and not e['selected'] for e in plan.values())
    # no metadata: the rename offered comes from the date of the name, with 3 digits of milliseconds
    assert plan['PXL_20261013_172153899.jpg']['new_name'] == 'IMG_20261013_172153899.jpg'
    assert plan['PXL_20260101_182601855.NIGHT.jpg']['new_name'] == 'IMG_20260101_182601855.jpg'
    assert plan['IMG_20260101_120000.JPEG']['new_name'] == 'IMG_20260101_120000000.jpg'
    assert plan['PXL_20261013_172153899.jpg']['source'] == rename.SOURCE_NAME
    # already in the target format: nothing to offer
    assert not plan['VID_20260504_131535000.mp4']['changed']


def test_valid_names_can_be_renamed_from_metadata(folder):
    # Pixel names are in UTC, EXIF in local time
    make_jpeg(folder / 'PXL_20261013_172153899.jpg', '2026:10:13 19:21:53', '899')
    created = datetime(2026, 5, 19, 17, 11, 47, tzinfo=timezone.utc)
    make_video(folder / 'PXL_20260519_171147072.LS.mp4', created)
    plan = plan_by_name(folder)
    assert plan['PXL_20261013_172153899.jpg']['new_name'] == 'IMG_20261013_192153899.jpg'
    assert plan['PXL_20261013_172153899.jpg']['source'] == rename.SOURCE_EXIF
    assert plan['PXL_20260519_171147072.LS.mp4']['new_name'] == f'VID_{local(created):%Y%m%d_%H%M%S}000.mp4'
    assert not any(e['selected'] for e in plan.values())

    # renamed only when the user ticks them
    done = rename.apply_renames(str(folder), ['PXL_20261013_172153899.jpg'])
    assert done == [{'from': 'PXL_20261013_172153899.jpg', 'to': 'IMG_20261013_192153899.jpg'}]


def test_renames_of_names_without_date_come_first(folder):
    # the optional rename of the valid name must not take the name of the file that needs one
    make_jpeg(folder / 'PXL_20260102_020405000.jpg', '2026:01:02 03:04:05')
    make_jpeg(folder / 'b.jpg', '2026:01:02 03:04:05')
    plan = plan_by_name(folder)
    assert plan['b.jpg']['new_name'] == 'IMG_20260102_030405000.jpg'
    assert plan['PXL_20260102_020405000.jpg']['new_name'] == 'IMG_20260102_030405001.jpg'


def test_other_files_are_skipped(folder):
    (folder / 'notes.txt').touch()
    (folder / '.hidden.jpg').touch()
    plan = plan_by_name(folder)
    assert plan['notes.txt']['status'] == rename.STATUS_SKIP
    assert not plan['notes.txt']['changed']
    assert '.hidden.jpg' not in plan


def test_never_overwrites_an_existing_file(folder):
    (folder / 'IMG_20260912_151118000.jpg').touch()
    make_jpeg(folder / 'WhatsApp Image 2026-09-12 at 15.11.18.jpeg')
    assert plan_by_name(folder)['WhatsApp Image 2026-09-12 at 15.11.18.jpeg']['new_name'] == 'IMG_20260912_151118001.jpg'


@pytest.mark.parametrize('subsec, millis', [(None, '000'), ('8', '800'), ('89', '890'), ('899', '899'), ('8991', '899')])
def test_names_always_have_3_digits_of_milliseconds(folder, subsec, millis):
    make_jpeg(folder / 'a.jpg', '2026:01:02 03:04:05', subsec)
    assert plan_by_name(folder)['a.jpg']['new_name'] == f'IMG_20260102_030405{millis}.jpg'


def test_same_size_names(folder):
    make_jpeg(folder / 'a.jpg', '2026:01:02 03:04:05', '7')
    make_jpeg(folder / 'b.jpg', '2026:01:02 03:04:05')
    make_jpeg(folder / 'WhatsApp Image 2026-01-02 at 03.04.05.jpeg')
    make_video(folder / 'c.mp4', datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc))
    names = [e['new_name'] for e in rename.plan_renames(str(folder))]
    assert len(set(names)) == 4
    assert len({len(n) for n in names}) == 1


def test_prefixes(folder):
    make_jpeg(folder / 'a.jpg', '2026:01:02 03:04:05')
    make_video(folder / 'b.mp4', datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc))
    plan = plan_by_name(folder, photo_prefix='PXL', video_prefix='MOV')
    assert plan['a.jpg']['new_name'].startswith('PXL_')
    assert plan['b.mp4']['new_name'].startswith('MOV_')


def test_apply_and_undo(folder):
    make_jpeg(folder / 'a.jpg', '2026:01:02 03:04:05')
    make_jpeg(folder / 'b.jpg')
    done = rename.apply_renames(str(folder), ['a.jpg', 'missing.jpg', '../victim.txt'])
    assert done == [{'from': 'a.jpg', 'to': 'IMG_20260102_030405000.jpg'}]
    assert sorted(os.listdir(folder)) == ['.rename-log.json', 'IMG_20260102_030405000.jpg', 'b.jpg']
    assert json.loads((folder / '.rename-log.json').read_text())['renames'] == done

    undone, failed = rename.undo_renames(str(folder))
    assert (undone, failed) == (done, [])
    assert sorted(os.listdir(folder)) == ['a.jpg', 'b.jpg']


def test_undo_leaves_files_changed_since_alone(folder):
    make_jpeg(folder / 'a.jpg', '2026:01:02 03:04:05')
    rename.apply_renames(str(folder), ['a.jpg'])
    (folder / 'IMG_20260102_030405000.jpg').unlink()
    undone, failed = rename.undo_renames(str(folder))
    assert undone == [] and len(failed) == 1
    assert rename.read_log(str(folder))['renames'] == [{'from': 'a.jpg', 'to': 'IMG_20260102_030405000.jpg'}]


def test_extension_case_only_rename(folder):
    (folder / 'IMG_20260101_120000000.JPG').write_bytes(b'x')
    rename.apply_renames(str(folder), ['IMG_20260101_120000000.JPG'])
    assert 'IMG_20260101_120000000.jpg' in os.listdir(folder)
    assert (folder / 'IMG_20260101_120000000.jpg').read_bytes() == b'x'


# views

def test_rename_preview(logged_client, folder):
    make_jpeg(folder / 'WhatsApp Image 2026-09-12 at 15.11.18.jpeg')
    page = logged_client.get('/rename/r').get_data(as_text=True)
    assert 'IMG_20260912_151118000.jpg' in page
    assert os.listdir(folder) == ['WhatsApp Image 2026-09-12 at 15.11.18.jpeg']


def test_rename_preview_requires_login(client, folder):
    assert client.get('/rename/r').status_code == 302


@pytest.mark.parametrize('path', ['..', '../other', 'missing', '%2E%2E'])
def test_rename_outside_of_root(logged_client, folder, path):
    assert logged_client.get(f'/rename/{path}').status_code == 404


@pytest.mark.parametrize('prefix', ['../x', 'a b', 'é', ''])
def test_rename_rejects_unsafe_prefix(logged_client, folder, prefix):
    assert logged_client.get('/rename/r', query_string={'photo_prefix': prefix}).status_code == 400


def test_rename_apply_and_undo(logged_client, csrf_token, folder):
    make_jpeg(folder / 'WhatsApp Image 2026-09-12 at 15.11.18.jpeg')
    response = logged_client.post('/rename/r', data={'csrf_token': csrf_token, 'photo_prefix': 'IMG',
                                                     'video_prefix': 'VID',
                                                     'file': 'WhatsApp Image 2026-09-12 at 15.11.18.jpeg'})
    assert response.status_code == 302
    assert 'IMG_20260912_151118000.jpg' in os.listdir(folder)
    # the renamed photo is now in the burst scan
    assert [f['name'] for f in scanner.get_folder('r')] == ['IMG_20260912_151118000.jpg']
    assert 'Undo last batch' in logged_client.get('/rename/r').get_data(as_text=True)

    assert logged_client.post('/rename/r/undo', data={'csrf_token': csrf_token}).status_code == 302
    assert os.listdir(folder) == ['WhatsApp Image 2026-09-12 at 15.11.18.jpeg']


def test_rename_requires_csrf_token(logged_client, folder):
    make_jpeg(folder / 'a.jpg', '2026:01:02 03:04:05')
    assert logged_client.post('/rename/r', data={'file': 'a.jpg'}).status_code == 400
    assert logged_client.post('/rename/r/undo').status_code == 400
    assert os.listdir(folder) == ['a.jpg']


def test_naming_page_links_to_rename(logged_client, library):
    (library / 'root' / 'a' / 'Video').mkdir()
    (library / 'root' / 'a' / 'Video' / 'IMG_8003.MOV').touch()
    scanner.refresh()
    page = logged_client.get('/naming').get_data(as_text=True)
    assert 'href="/rename/a"' in page
    # video folders are listed too
    assert 'href="/rename/a/Video"' in page


def test_jpeg_photos_are_in_bursts(library):
    (library / 'root' / 'a' / 'IMG_20230101_120002.JPEG').touch()
    names = [f['name'] for f in scanner.get_folder('a')]
    assert 'IMG_20230101_120002.JPEG' in names
