import pathlib
import re

from photo_burst_detection import i18n

TEMPLATES = pathlib.Path(i18n.__file__).parent / 'templates'
# a Jinja string literal, with adjacent literals joined as in Python ('a' 'b')
STRING = r"'(?:[^'\\]|\\.)*'(?:\s*'(?:[^'\\]|\\.)*')*"


def literal(text):
    return ''.join(part.replace("\\'", "'") for part in re.findall(r"'((?:[^'\\]|\\.)*)'", text))


def template_texts():
    """texts given to _() and ngettext() in the templates"""
    texts = set()
    for template in TEMPLATES.glob('*.html'):
        source = template.read_text()
        texts.update(literal(m) for m in re.findall(rf"\b_\(\s*({STRING})", source))
        texts.update((literal(s), literal(p)) for s, p in re.findall(rf"\bngettext\(\s*({STRING})\s*,\s*({STRING})", source))
    return texts


def placeholders(text):
    return set(re.findall(r'%\((\w+)\)s', ''.join(text) if isinstance(text, tuple) else text))


def test_every_text_is_translated():
    texts = template_texts() | set(i18n.JS_TEXTS.values())
    assert len(texts) > 50
    for lang, catalog in i18n.CATALOGS.items():
        if lang != 'en':
            assert texts - catalog.keys() == set(), f'missing {lang} translations'


def test_translations_keep_the_placeholders():
    for catalog in i18n.CATALOGS.values():
        for text, translated in catalog.items():
            assert isinstance(text, tuple) == isinstance(translated, tuple), text
            assert placeholders(text) == placeholders(translated), text


def test_english_by_default(logged_client):
    page = logged_client.get('/').get_data(as_text=True)
    assert '<html lang="en"' in page
    assert '>Overview</a>' in page
    assert '2 folders' in page


def test_language_of_the_browser(logged_client):
    page = logged_client.get('/', headers={'Accept-Language': 'fr-FR,fr;q=0.9,en;q=0.8'}).get_data(as_text=True)
    assert '<html lang="fr"' in page
    assert 'Vue d&#39;ensemble' in page
    assert '2 dossiers' in page
    assert '"lang": "fr"' in page


def test_unknown_browser_language_falls_back_to_english(logged_client):
    page = logged_client.get('/', headers={'Accept-Language': 'de'}).get_data(as_text=True)
    assert '<html lang="en"' in page


def test_chosen_language_wins_over_the_browser(logged_client):
    response = logged_client.get('/lang/fr', headers={'Referer': 'http://localhost/naming'})
    assert response.status_code == 302
    assert response.location.endswith('/naming')
    assert 'lang=fr' in response.headers['Set-Cookie']
    page = logged_client.get('/burst/a', headers={'Accept-Language': 'en'}).get_data(as_text=True)
    assert 'Rafale 1 sur' in page
    assert 'dimanche' in logged_client.get('/folder/a').get_data(as_text=True)  # 2023-01-01


def test_language_switch_does_not_redirect_elsewhere(logged_client):
    response = logged_client.get('/lang/xx', headers={'Referer': 'https://evil.example/'})
    assert response.location.endswith('/')
    assert 'lang=en' in response.headers['Set-Cookie']


def test_login_page_is_translated(client):
    page = client.get('/login', headers={'Accept-Language': 'fr'}).get_data(as_text=True)
    assert 'Veuillez vous connecter' in page
    assert 'value="Se connecter"' in page


def test_french_plural():
    with i18n.app.test_request_context(headers={'Accept-Language': 'fr'}):
        assert i18n.ngettext('%(n)s burst', '%(n)s bursts', 0) == '0 rafale'
        assert i18n.ngettext('%(n)s burst', '%(n)s bursts', 2) == '2 rafales'
    with i18n.app.test_request_context():
        assert i18n.ngettext('%(n)s burst', '%(n)s bursts', 0) == '0 bursts'
        assert i18n.ngettext('%(n)s burst', '%(n)s bursts', 1) == '1 burst'
