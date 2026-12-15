# photo_burst_detection

[![pypi version](https://img.shields.io/pypi/v/photo_burst_detection.svg)](https://pypi.org/project/photo_burst_detection/)

## install

```shell
pip install photo_burst_detection
```

### install from sources

```shell
git clone https://github.com/batou9150/photo_burst_detection.git
cd photo_burst_detection
pip install .
```

## run

### Run with gunicorn (Unix)

```shell
pip3 install gunicorn

export PHOTO_BURST_DETECTION_PATH=<start path>
export SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex())')
export LDAP_HOST=ad.mydomain.com
export LDAP_BASE_DN=dc=mydomain,dc=com

gunicorn -b 0.0.0.0:8000 photo_burst_detection:app
```

### Run with waitress (Windows)

```shell
export PHOTO_BURST_DETECTION_PATH=<start path>
export SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex())')
export LDAP_HOST=ad.mydomain.com
export LDAP_BASE_DN=dc=mydomain,dc=com

waitress-serve --listen=*:8000 photo_burst_detection:app
```

### Run locally without LDAP

`PHOTO_BURST_DETECTION_AUTH=dev` disables authentication: every visitor is signed in as `dev@localhost`.
Never use it on a server reachable by others: anyone could view and delete photos.

```shell
PHOTO_BURST_DETECTION_AUTH=dev PHOTO_BURST_DETECTION_PATH=<start path> python photo_burst_detection_runner.py
```

## favorites

Star the best photos (☆ on a photo, or the F key in the full-screen viewer) to build a selection, e.g. for prints,
a calendar or a photo book. The selection is shared by every user. The Favorites page lists it across all folders
and downloads the photos one file each (the browser may ask to allow several downloads).

Each folder keeps its stars in a hidden `.favorites.json` file: the photos are never modified. A star follows its
photo when the app renames it, comes back when the photo is restored from the trash, and "Delete the others" on the
burst page never trashes a favorite.

## languages

The interface is in English and French. It follows the language of the browser; the language menu of the
top bar overrides it (remembered in a cookie). Texts and their translations are in
`photo_burst_detection/i18n.py`: to add a language, add it to `LANGUAGES`, `CATALOGS` and `WEEKDAYS`.
`tests/test_i18n.py` fails when a text of the templates has no translation.

## tests

```shell
pip install -e '.[test]'
pytest
```

## configuration

| variable                     | description                             |
|------------------------------|-----------------------------------------|
| PHOTO_BURST_DETECTION_CONFIG | config file (optional)                  |
| PHOTO_BURST_DETECTION_PATH   | start path                              |
| PHOTO_BURST_DETECTION_AUTH   | `ldap` (default) or `dev` (no login, local development only) |
| SECRET_KEY                   | required, random value                  |
| LDAP_HOST                    |                                         |
| LDAP_PORT                    | (default value = '389')                 |
| LDAP_BASE_DN                 |                                         |
| LDAP_USER_DN                 |                                         |
| LDAP_GROUP_DN                |                                         |
| LDAP_USER_RDN_ATTR           | (default value = 'uid')                 |
| LDAP_USER_LOGIN_ATTR         | (default value = 'uid')                 |
| LDAP_BIND_USER_DN            |                                         |
| LDAP_BIND_USER_PASSWORD      |                                         |
| LDAP_GROUP_OBJECT_FILTER     | (default value = '(objectclass=group)') |
