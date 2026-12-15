import os

from flask import render_template, send_from_directory, redirect, url_for, request, abort, jsonify
from flask_ldap3_login.forms import LDAPLoginForm
from flask_login import current_user, login_user, logout_user

from photo_burst_detection import app, rename, scanner
from photo_burst_detection.i18n import gettext


@app.route('/login', methods=['GET', 'POST'])
def login():
    # Redirect users who are already logged in.
    if current_user and not current_user.is_anonymous:
        app.logger.info('user already logged in')
        return redirect('/')
    form = LDAPLoginForm()
    if form.validate_on_submit():
        app.logger.info(f'login success for {form.user}')
        login_user(form.user)
        return redirect('/')
    form.submit.label.text = gettext('Sign in')
    return render_template('login.html', form=form)


@app.route('/logout')
def logout():
    logout_user()
    return redirect('/')


@app.route('/')
def index():
    # Redirect users who are not logged in.
    if not current_user or current_user.is_anonymous:
        return redirect(url_for('login'))

    seconds = request.args.get('seconds', '2')
    if not seconds.isdigit():
        abort(400)
    directories = scanner.get_directories()
    if seconds != '2':
        # the bursts counted by the scan use the default window of 2 seconds
        directories = [{**d, 'bursts': len(scanner.get_bursts(d['link'], seconds=int(seconds)))}
                       for d in directories]
    # counted now, not by the scan: stars change at every click
    directories = [{**d, 'favorites': len(scanner.get_favorites(d['link']))} for d in directories]
    return render_template('index.html',
                           directories=directories,
                           path=scanner.path,
                           seconds=seconds,
                           )


@app.route('/burst/', defaults={'path': ''})
@app.route('/burst/<path:path>')
def burst(path):
    # Redirect users who are not logged in.
    if not current_user or current_user.is_anonymous:
        return redirect(url_for('login'))
    seconds = request.args.get('seconds', '2')
    if not seconds.isdigit():
        abort(400)
    if not path.strip('/'):
        # no folder: pick one in the overview, folders with most bursts first
        return redirect(url_for('index', sort='bursts', seconds=seconds))
    app.logger.info(f'get burst in {path}')
    try:
        bursts = scanner.get_bursts(path, seconds=int(seconds))
        trash = scanner.list_trash(path)
    except ValueError:
        abort(404)
    return render_template('burst.html',
                           current=path.strip('/'),
                           directories=scanner.get_directories(),
                           bursts=bursts,
                           seconds=seconds,
                           trash=trash,
                           )


@app.route('/folder/<path:path>')
def folder(path):
    # Redirect users who are not logged in.
    if not current_user or current_user.is_anonymous:
        return redirect(url_for('login'))
    app.logger.info(f'get folder {path}')
    try:
        days = scanner.get_folder_days(path)
        trash = scanner.list_trash(path)
    except ValueError:
        abort(404)
    return render_template('folder.html',
                           current=path.strip('/'),
                           directories=scanner.get_directories(),
                           days=days,
                           photos=sum(len(d['files']) for d in days),
                           trash=trash,
                           )


@app.route('/naming')
def naming():
    # Redirect users who are not logged in.
    if not current_user or current_user.is_anonymous:
        return redirect(url_for('login'))

    return render_template('naming.html',
                           namings=scanner.get_namings(),
                           )


def rename_folder(path):
    """full path of a folder to rename, 404 when it is not a folder of the root"""
    try:
        folder = scanner.get_fullpath(path)
    except ValueError:
        abort(404)
    if not path.strip('/') or not os.path.isdir(folder):
        abort(404)
    return folder


def rename_prefixes(values):
    # prefixes end up in file names: letters and digits only
    prefixes = []
    for key, default in (('photo_prefix', 'IMG'), ('video_prefix', 'VID')):
        prefix = values.get(key, default).strip()
        if not prefix.isalnum() or not prefix.isascii():
            abort(400)
        prefixes.append(prefix)
    return prefixes


@app.route('/rename/<path:path>')
def rename_preview(path):
    if not current_user or current_user.is_anonymous:
        return redirect(url_for('login'))
    folder = rename_folder(path)
    photo_prefix, video_prefix = rename_prefixes(request.args)
    return render_template('rename.html',
                           current=path.strip('/'),
                           plan=rename.plan_renames(folder, photo_prefix, video_prefix),
                           photo_prefix=photo_prefix,
                           video_prefix=video_prefix,
                           log=rename.read_log(folder),
                           )


@app.route('/rename/<path:path>', methods=['POST'])
def rename_apply(path):
    if not current_user or current_user.is_anonymous:
        return '', 401
    folder = rename_folder(path)
    photo_prefix, video_prefix = rename_prefixes(request.form)
    done = rename.apply_renames(folder, request.form.getlist('file'), photo_prefix, video_prefix)
    app.logger.info(f'renamed {len(done)} files in {path}')
    scanner.refresh()
    return redirect(url_for('rename_preview', path=path, photo_prefix=photo_prefix, video_prefix=video_prefix))


@app.route('/rename/<path:path>/undo', methods=['POST'])
def rename_undo(path):
    if not current_user or current_user.is_anonymous:
        return '', 401
    folder = rename_folder(path)
    undone, failed = rename.undo_renames(folder)
    app.logger.info(f'undid {len(undone)} renames in {path}, {len(failed)} failed')
    scanner.refresh()
    return redirect(url_for('rename_preview', path=path))


@app.route('/refresh', methods=['POST'])
def refresh():
    if not current_user or current_user.is_anonymous:
        return '', 401
    scanner.refresh()
    return redirect(url_for('index'))


@app.route('/change-root')
def change_root_list_sibling():
    if not current_user or current_user.is_anonymous:
        return '', 401
    return render_template('change_root.html',
                           siblings=scanner.get_siblings(),
                           )


@app.route('/change-root', methods=['POST'])
def change_root():
    if not current_user or current_user.is_anonymous:
        return '', 401
    root = request.form.get('root')
    # only allow switching to one of the listed siblings, never an arbitrary path
    if root not in scanner.get_siblings():
        abort(400)
    scanner.set_path(scanner.parent, root)
    return redirect(url_for('index'))


@app.route('/photo/<path:path>')
def get_photo(path):
    if not current_user or current_user.is_anonymous:
        return '', 401
    return send_from_directory(scanner.path, path)


@app.route('/photo/<path:path>', methods=["DELETE"])
def delete_photo(path):
    if not current_user or current_user.is_anonymous:
        return '', 401
    try:
        scanner.delete_photo(path)
        return '', 204
    except Exception as e:
        return str(e), 500


def trash_folder(path):
    """the folder of a trash route, 404 when it is not a folder of the root"""
    try:
        folder = scanner.get_fullpath(path)
    except ValueError:
        abort(404)
    if not path.strip('/') or not os.path.isdir(folder):
        abort(404)
    return path.strip('/')


@app.route('/trash/<path:path>')
def trash(path):
    if not current_user or current_user.is_anonymous:
        return redirect(url_for('login'))
    path = trash_folder(path)
    return render_template('trash.html', current=path, trash=scanner.list_trash(path))


@app.route('/trash/<path:path>', methods=['POST'])
def trash_photos(path):
    """move photos of a folder to its trash: JSON {"files": [names]}"""
    if not current_user or current_user.is_anonymous:
        return '', 401
    path = trash_folder(path)
    names = (request.get_json(silent=True) or {}).get('files') or []
    trashed, failed = [], []
    for name in names:
        try:
            if not isinstance(name, str) or os.path.basename(name) != name:
                raise ValueError(f'{name} is not a file name')
            trashed.append({'name': name, 'trashed': scanner.delete_photo(f'{path}/{name}')})
        except Exception as e:
            failed.append({'name': name, 'error': str(e)})
    app.logger.info(f'trashed {len(trashed)} photos in {path}, {len(failed)} failed')
    return jsonify(trashed=trashed, failed=failed), 200 if not failed else 207


@app.route('/trash/<path:path>/restore', methods=['POST'])
def restore_photos(path):
    """move photos back from the trash: JSON {"files": [names]} or form files (all when none is given)"""
    if not current_user or current_user.is_anonymous:
        return '', 401
    path = trash_folder(path)
    if request.is_json:
        names = (request.get_json(silent=True) or {}).get('files') or []
    else:
        names = request.form.getlist('file') or [f['name'] for f in scanner.list_trash(path)]
    restored, failed = [], []
    for name in names:
        try:
            restored.append({'name': name, 'restored': scanner.restore_photo(path, name)})
        except Exception as e:
            failed.append({'name': name, 'error': str(e)})
    app.logger.info(f'restored {len(restored)} photos in {path}, {len(failed)} failed')
    if request.is_json:
        return jsonify(restored=restored, failed=failed), 200 if not failed else 207
    return redirect(url_for('trash', path=path))


@app.route('/favorites')
def favorites_page():
    if not current_user or current_user.is_anonymous:
        return redirect(url_for('login'))
    groups = scanner.list_favorites()
    return render_template('favorites.html',
                           groups=groups,
                           photos=sum(len(g['files']) for g in groups),
                           )


@app.route('/favorite/<path:path>', methods=['POST'])
def favorite_photos(path):
    """star or unstar photos of a folder: JSON {"files": [names], "favorite": true/false}"""
    if not current_user or current_user.is_anonymous:
        return '', 401
    path = trash_folder(path)
    data = request.get_json(silent=True) or {}
    names = data.get('files') or []
    favorite = data.get('favorite', True)
    if not isinstance(names, list) or not isinstance(favorite, bool):
        abort(400)
    done, failed = scanner.set_favorites(path, names, favorite, getattr(current_user, 'email', None))
    app.logger.info(f'{"starred" if favorite else "unstarred"} {len(done)} photos in {path}, {len(failed)} failed')
    return jsonify(done=done, failed=failed), 200 if not failed else 207


@app.route('/favorites/clear', methods=['POST'])
def clear_favorites():
    if not current_user or current_user.is_anonymous:
        return '', 401
    scanner.clear_favorites()
    app.logger.info('cleared the favorites')
    return redirect(url_for('favorites_page'))
