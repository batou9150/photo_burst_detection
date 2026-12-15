import json
import os

import pytest

from photo_burst_detection import favorites, rename, scanner


def star(*names, folder='a'):
    done, failed = scanner.set_favorites(folder, list(names), True, 'user@example.com')
    assert not failed
    return done


# storage

def test_favorites_file(library):
    star('IMG_20230101_120000.jpg')
    data = json.loads((library / 'root' / 'a' / favorites.FILE_NAME).read_text())
    assert data['files']['IMG_20230101_120000.jpg']['by'] == 'user@example.com'
    assert scanner.get_favorites('a') == {'IMG_20230101_120000.jpg'}


def test_unstar_the_last_removes_the_file(library):
    star('IMG_20230101_120000.jpg')
    scanner.set_favorites('a', ['IMG_20230101_120000.jpg'], False)
    assert scanner.get_favorites('a') == set()
    assert not (library / 'root' / 'a' / favorites.FILE_NAME).exists()


def test_star_twice_keeps_the_first_star(library):
    star('IMG_20230101_120000.jpg')
    first = favorites.read(str(library / 'root' / 'a'))
    scanner.set_favorites('a', ['IMG_20230101_120000.jpg'], True, 'other@example.com')
    assert favorites.read(str(library / 'root' / 'a')) == first


@pytest.mark.parametrize('content', ['not json', '[]', '{"files": []}'])
def test_broken_favorites_file(library, content):
    (library / 'root' / 'a' / favorites.FILE_NAME).write_text(content)
    assert scanner.get_favorites('a') == set()
    star('IMG_20230101_120000.jpg')
    assert scanner.get_favorites('a') == {'IMG_20230101_120000.jpg'}


@pytest.mark.parametrize('name', ['../../victim.txt', '../b/IMG_20230102_100000.jpg', 'missing.jpg', 'notes.txt',
                                  '.favorites.json', 42])
def test_only_photos_of_the_folder_can_be_starred(library, name):
    folder = 'b' if name == 'notes.txt' else 'a'
    done, failed = scanner.set_favorites(folder, [name], True)
    assert done == [] and len(failed) == 1


def test_favorites_is_not_a_photo(library):
    star('IMG_20230101_120000.jpg')
    scanner.refresh()
    assert [d['size'] for d in scanner.get_directories()] == [5, 3]


# photos renamed, trashed

def test_star_follows_a_rename_and_its_undo(library):
    folder = library / 'root' / 'c'
    folder.mkdir()
    (folder / 'photo.jpg').touch()
    os.utime(folder / 'photo.jpg', (1700000000, 1700000000))
    favorites.set_favorite(str(folder), ['photo.jpg'], True)
    done = rename.apply_renames(str(folder), ['photo.jpg'])
    assert favorites.read(str(folder)).keys() == {done[0]['to']}
    rename.undo_renames(str(folder))
    assert favorites.read(str(folder)).keys() == {'photo.jpg'}


def test_star_comes_back_with_a_restore(library):
    star('IMG_20230101_120000.jpg')
    scanner.delete_photo('a/IMG_20230101_120000.jpg')
    assert scanner.get_favorites('a') == set()
    scanner.restore_photo('a', 'IMG_20230101_120000.jpg')
    assert scanner.get_favorites('a') == {'IMG_20230101_120000.jpg'}


# scanner

def test_photos_say_if_they_are_favorites(library):
    star('IMG_20230101_120001.jpg')
    files = scanner.get_bursts('a')[0]['files']
    assert [f['favorite'] for f in files] == [False, True]
    assert [f['favorite'] for f in scanner.get_folder('a')] == [False, True, False, False, False]


def test_list_favorites(library):
    star('IMG_20230101_130000.jpg', 'IMG_20230101_120000.jpg')
    star('DSC_20230102_100000123.jpg', folder='b')
    groups = scanner.list_favorites()
    assert [g['link'] for g in groups] == ['/a', '/b']
    # in the order they were taken
    assert [f['name'] for f in groups[0]['files']] == ['IMG_20230101_120000.jpg', 'IMG_20230101_130000.jpg']
    assert groups[1]['files'][0]['link'] == '/photo/b/DSC_20230102_100000123.jpg'
    scanner.clear_favorites()
    assert scanner.list_favorites() == []


# views

def test_favorite_photos(logged_client, csrf_token, library):
    response = logged_client.post('/favorite/a', json={'files': ['IMG_20230101_120000.jpg', 'missing.jpg']},
                                  headers={'X-CSRFToken': csrf_token})
    assert response.status_code == 207
    assert response.json['done'] == ['IMG_20230101_120000.jpg']
    assert favorites.read(str(library / 'root' / 'a'))['IMG_20230101_120000.jpg']['by'] == 'user@example.com'

    response = logged_client.post('/favorite/a', json={'files': ['IMG_20230101_120000.jpg'], 'favorite': False},
                                  headers={'X-CSRFToken': csrf_token})
    assert response.status_code == 200
    assert scanner.get_favorites('a') == set()


@pytest.mark.parametrize('data', [{'files': 'IMG_20230101_120000.jpg'}, {'files': [], 'favorite': 'yes'}])
def test_favorite_photos_rejects_bad_requests(logged_client, csrf_token, data):
    assert logged_client.post('/favorite/a', json=data, headers={'X-CSRFToken': csrf_token}).status_code == 400


@pytest.mark.parametrize('path', ['..', '../other/x', 'missing'])
def test_favorite_outside_of_root(logged_client, csrf_token, library, path):
    response = logged_client.post(f'/favorite/{path}', json={'files': ['x.jpg']}, headers={'X-CSRFToken': csrf_token})
    assert response.status_code == 404


def test_favorites_require_csrf_token(logged_client, library):
    assert logged_client.post('/favorite/a', json={'files': ['IMG_20230101_120000.jpg']}).status_code == 400
    assert logged_client.post('/favorites/clear').status_code == 400
    assert scanner.get_favorites('a') == set()


def test_favorites_anonymous(library):
    from photo_burst_detection import app
    anonymous = app.test_client()
    assert anonymous.get('/favorites').status_code == 302
    assert anonymous.post('/favorite/a', json={'files': ['IMG_20230101_120000.jpg']}).status_code in (400, 401)
    assert scanner.get_favorites('a') == set()


def test_favorites_page(logged_client, csrf_token, library):
    assert 'No favorite yet' in logged_client.get('/favorites').get_data(as_text=True)
    star('IMG_20230101_120001.jpg')
    page = logged_client.get('/favorites').get_data(as_text=True)
    assert 'src="/photo/a/IMG_20230101_120001.jpg"' in page
    assert 'src="/photo/a/IMG_20230101_120000.jpg"' not in page
    assert 'data-favorite-url="/favorite/a"' in page
    assert '<span class="badge text-bg-light" id="favorite-count">1</span>' in page

    assert logged_client.post('/favorites/clear', data={'csrf_token': csrf_token}).status_code == 302
    assert scanner.list_favorites() == []
    assert (library / 'root' / 'a' / 'IMG_20230101_120001.jpg').exists()


def test_cards_show_the_stars(logged_client, library):
    star('IMG_20230101_120001.jpg')
    for url in ('/folder/a', '/burst/a'):
        page = logged_client.get(url).get_data(as_text=True)
        assert page.count('class="card photo-card m-0 favorite"') == 1
        assert 'aria-label="Favorite IMG_20230101_120000.jpg"' in page
    assert '<span class="badge text-bg-warning" id="favorite-count">1</span>' in logged_client.get('/folder/a').get_data(as_text=True)


def test_overview_counts_the_favorites(logged_client, library):
    star('IMG_20230101_120001.jpg', 'IMG_20230101_130000.jpg')
    page = logged_client.get('/').get_data(as_text=True)
    assert 'data-value="2" class="text-end">' in page
    assert 'href="/favorites">Favorites</a>' in page
