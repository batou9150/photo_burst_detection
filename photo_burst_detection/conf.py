import os

__envvars = [
    'PHOTO_BURST_DETECTION_PATH',
    'PHOTO_BURST_DETECTION_AUTH',
    'SECRET_KEY',
    'LDAP_HOST',
    'LDAP_PORT',
    'LDAP_BASE_DN',
    'LDAP_USER_DN',
    'LDAP_GROUP_DN',
    'LDAP_USER_RDN_ATTR',
    'LDAP_USER_LOGIN_ATTR',
    'LDAP_BIND_USER_DN',
    'LDAP_BIND_USER_PASSWORD',
    'LDAP_GROUP_OBJECT_FILTER',
]

config = {
    # ldap: sign in against LDAP; dev: no login, every visitor is a local user (local development only)
    'PHOTO_BURST_DETECTION_AUTH': 'ldap',
    'SESSION_COOKIE_SAMESITE': 'Lax',
    'REMEMBER_COOKIE_SAMESITE': 'Lax',
    # CSRF tokens stay valid for the whole session, so a page left open does not break deletes
    'WTF_CSRF_TIME_LIMIT': None,
}

if 'PHOTO_BURST_DETECTION_CONFIG' in os.environ:
    with open(os.environ['PHOTO_BURST_DETECTION_CONFIG'], 'r') as f:
        for line in f:
            if line.startswith('#'):
                continue
            try:
                key, value = line.strip().split('=', 1)
                config[key] = value
            except Exception as e:
                print(f'error : {e} on {line}')

for var in __envvars:
    if var in os.environ:
        config[var] = os.environ[var]

if 'LDAP_PORT' in config:
    config['LDAP_PORT'] = int(config['LDAP_PORT'])

config['PHOTO_BURST_DETECTION_AUTH'] = config['PHOTO_BURST_DETECTION_AUTH'].strip().lower()
if config['PHOTO_BURST_DETECTION_AUTH'] not in ('ldap', 'dev'):
    raise RuntimeError(f"PHOTO_BURST_DETECTION_AUTH must be 'ldap' or 'dev', "
                       f"not {config['PHOTO_BURST_DETECTION_AUTH']!r}")

if not config.get('SECRET_KEY') or config['SECRET_KEY'] == 'secret':
    raise RuntimeError('SECRET_KEY must be set to a random value, '
                       'e.g. python3 -c "import secrets; print(secrets.token_hex())"')


def __is_secret(key):
    return 'PASSWORD' in key or 'SECRET' in key


print('#####################')
print('### configuration ###')
for k, v in config.items():
    print(f'{k}={"********" if __is_secret(k) else v}')
print('#####################')

if config['PHOTO_BURST_DETECTION_AUTH'] == 'dev':
    print('!!! PHOTO_BURST_DETECTION_AUTH=dev: authentication is disabled, '
          'anyone who can reach this server can view and delete photos. Local development only. !!!')
