import os

import pytest

from photo_burst_detection import scanner


# scanner

def test_delete_photo_moves_it_to_the_trash(library):
    assert scanner.delete_photo('a/IMG_20230101_130000.jpg') == 'IMG_20230101_130000.jpg'
    assert not (library / 'root' / 'a' / 'IMG_20230101_130000.jpg').exists()
    assert (library / 'root' / 'a' / '.trash' / 'IMG_20230101_130000.jpg').exists()
    assert [f['name'] for f in scanner.list_trash('a')] == ['IMG_20230101_130000.jpg']
    assert scanner.list_trash('a')[0]['link'] == '/photo/a/.trash/IMG_20230101_130000.jpg'


def test_trash_keeps_photos_with_the_same_name(library):
    (library / 'root' / 'a' / '.trash').mkdir()
    (library / 'root' / 'a' / '.trash' / 'IMG_20230101_130000.jpg').touch()
    assert scanner.delete_photo('a/IMG_20230101_130000.jpg') == 'IMG_20230101_130000_1.jpg'


def test_photos_in_the_trash_cannot_be_trashed_again(library):
    scanner.delete_photo('a/IMG_20230101_130000.jpg')
    with pytest.raises(Exception, match='not found'):
        scanner.delete_photo('a/.trash/IMG_20230101_130000.jpg')


def test_restore_photo(library):
    scanner.delete_photo('a/IMG_20230101_130000.jpg')
    assert scanner.restore_photo('a', 'IMG_20230101_130000.jpg') == 'IMG_20230101_130000.jpg'
    assert (library / 'root' / 'a' / 'IMG_20230101_130000.jpg').exists()
    # the empty trash folder is removed
    assert not (library / 'root' / 'a' / '.trash').exists()


def test_restore_never_overwrites(library):
    scanner.delete_photo('a/IMG_20230101_130000.jpg')
    (library / 'root' / 'a' / 'IMG_20230101_130000.jpg').write_text('new')
    assert scanner.restore_photo('a', 'IMG_20230101_130000.jpg') == 'IMG_20230101_130000_1.jpg'
    assert (library / 'root' / 'a' / 'IMG_20230101_130000.jpg').read_text() == 'new'


@pytest.mark.parametrize('name', ['../../victim.txt', '../IMG_20230101_120000.jpg', 'missing.jpg', '.trash'])
def test_restore_only_photos_of_the_trash(library, name):
    scanner.delete_photo('a/IMG_20230101_130000.jpg')
    with pytest.raises(Exception):
        scanner.restore_photo('a', name)
    assert (library / 'victim.txt').exists()


def test_trash_is_not_a_photo_folder(library):
    scanner.delete_photo('a/IMG_20230101_130000.jpg')
    scanner.refresh()
    assert [d['link'] for d in scanner.get_directories()] == ['/a', '/b']
    assert '/a/.trash' not in [n['directory'] for n in scanner.get_namings()]


def test_bursts_are_chronological(library):
    for name in ('IMG_20230101_090000.jpg', 'IMG_20230101_090001.jpg', 'IMG_20230101_090002.jpg'):
        (library / 'root' / 'a' / name).touch()
    bursts = scanner.get_bursts('a')
    # the bigger burst is later in the day, so second
    assert [b['size'] for b in bursts] == [3, 2]
    assert [b['id'] for b in bursts] == [1, 2]
    assert bursts[0]['files'][0]['time_ms'] == '09:00:00.000'
    assert bursts[0]['end'].second == 2


def test_burst_photos_are_sorted_by_time_not_name(library):
    bursts = scanner.get_bursts('b')
    assert [f['name'] for f in bursts[0]['files']] == ['IMG_20230102_100000.jpg', 'DSC_20230102_100000123.jpg']
    assert bursts[0]['files'][1]['time_ms'] == '10:00:00.123'


# views

def test_trash_photos(logged_client, csrf_token, library):
    response = logged_client.post('/trash/a', json={'files': ['IMG_20230101_120000.jpg', 'missing.jpg', '../../victim.txt']},
                                  headers={'X-CSRFToken': csrf_token})
    assert response.status_code == 207
    assert response.json['trashed'] == [{'name': 'IMG_20230101_120000.jpg', 'trashed': 'IMG_20230101_120000.jpg'}]
    assert [f['name'] for f in response.json['failed']] == ['missing.jpg', '../../victim.txt']
    assert (library / 'root' / 'a' / '.trash' / 'IMG_20230101_120000.jpg').exists()
    assert (library / 'victim.txt').exists()


def test_trash_photos_requires_csrf_token(logged_client, library):
    assert logged_client.post('/trash/a', json={'files': ['IMG_20230101_120000.jpg']}).status_code == 400
    assert (library / 'root' / 'a' / 'IMG_20230101_120000.jpg').exists()


def test_trash_requires_login(client, library):
    assert client.post('/trash/a', json={'files': ['IMG_20230101_120000.jpg']}).status_code in (400, 401)
    assert client.get('/trash/a').status_code == 302
    assert (library / 'root' / 'a' / 'IMG_20230101_120000.jpg').exists()


@pytest.mark.parametrize('path', ['..', '../other/x', 'missing'])
def test_trash_outside_of_root(logged_client, csrf_token, library, path):
    response = logged_client.post(f'/trash/{path}', json={'files': ['x.jpg']}, headers={'X-CSRFToken': csrf_token})
    assert response.status_code == 404


def test_restore_json(logged_client, csrf_token, library):
    scanner.delete_photo('a/IMG_20230101_120000.jpg')
    response = logged_client.post('/trash/a/restore', json={'files': ['IMG_20230101_120000.jpg']},
                                  headers={'X-CSRFToken': csrf_token})
    assert response.status_code == 200
    assert (library / 'root' / 'a' / 'IMG_20230101_120000.jpg').exists()


def test_trash_page_and_restore_all(logged_client, csrf_token, library):
    scanner.delete_photo('a/IMG_20230101_120000.jpg')
    scanner.delete_photo('a/IMG_20230101_120001.jpg')
    page = logged_client.get('/trash/a').get_data(as_text=True)
    assert 'src="/photo/a/.trash/IMG_20230101_120000.jpg"' in page
    assert 'Restore all (2)' in page
    assert logged_client.get('/photo/a/.trash/IMG_20230101_120000.jpg').status_code == 200

    assert logged_client.post('/trash/a/restore', data={'csrf_token': csrf_token}).status_code == 302
    assert sorted(f for f in os.listdir(library / 'root' / 'a') if f.startswith('IMG_20230101_12')) == [
        'IMG_20230101_120000.jpg', 'IMG_20230101_120001.jpg', 'IMG_20230101_120004.jpg']
    assert 'The trash is empty' in logged_client.get('/trash/a').get_data(as_text=True)


def test_burst_page(logged_client, library):
    scanner.delete_photo('a/IMG_20230101_130000.jpg')
    page = logged_client.get('/burst/a').get_data(as_text=True)
    assert 'Burst 1 of 1' in page
    assert '12:00:00.000' in page
    assert 'aria-label="Move IMG_20230101_120000.jpg to trash"' in page
    assert 'alt="IMG_20230101_120000.jpg"' in page
    assert 'data-trash-url="/trash/a"' in page
    assert '<span class="badge text-bg-secondary" id="trash-count">1</span>' in page
    # /b is after /a and has a burst
    assert 'href="/burst/b?seconds=2" class="btn btn-outline-primary btn-sm"' in page


def test_burst_page_without_burst(logged_client, library):
    (library / 'root' / 'c').mkdir()
    (library / 'root' / 'c' / 'IMG_20230105_100000.jpg').touch()
    page = logged_client.get('/burst/c').get_data(as_text=True)
    assert 'No burst in this folder' in page


@pytest.mark.parametrize('seconds', ['abc', '-1'])
def test_burst_page_rejects_invalid_window(logged_client, seconds):
    assert logged_client.get('/burst/a', query_string={'seconds': seconds}).status_code == 400


def test_bursts_link_goes_to_the_overview_sorted_by_bursts(logged_client):
    response = logged_client.get('/burst/?seconds=5')
    assert response.status_code == 302
    assert response.headers['Location'] == '/?sort=bursts&seconds=5'
    page = logged_client.get('/?sort=bursts').get_data(as_text=True)
    assert 'aria-current=page\n                       href="/?sort=bursts&amp;seconds=2">Bursts' in page
