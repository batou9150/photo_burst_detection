"""Translations of the user interface.

The English text is the key: `_('Trash')` shows 'Trash' in English and CATALOGS['fr']['Trash'] in French.
Plurals are keyed by the (singular, plural) pair and translated to a (singular, plural) pair.
Placeholders use the %(name)s syntax, filled from the keyword arguments.

To add a language: add it to LANGUAGES, add its catalog to CATALOGS and its day names to WEEKDAYS.
A text missing from a catalog is shown in English.
"""
from flask import g, redirect, request, url_for

from photo_burst_detection import app

LANGUAGES = {'en': 'English', 'fr': 'Français'}
DEFAULT_LANGUAGE = 'en'
COOKIE = 'lang'

CATALOGS = {
    'en': {},
    'fr': {
        # layout
        'Overview': 'Vue d\'ensemble',
        'Bursts': 'Rafales',
        'Naming': 'Nommage',
        'Toggle navigation': 'Afficher la navigation',
        'Burst window': 'Fenêtre de rafale',
        'Burst window in seconds': 'Fenêtre de rafale en secondes',
        'Scan the folders again': 'Analyser les dossiers à nouveau',
        'Refresh': 'Actualiser',
        'Account': 'Compte',
        'Sign out': 'Se déconnecter',
        'Language': 'Langue',
        '%(n)s s': '%(n)s s',
        'Favorites': 'Favoris',
        # login
        'Login': 'Connexion',
        'Please sign in': 'Veuillez vous connecter',
        'Username': 'Identifiant',
        'Password': 'Mot de passe',
        'Remember me': 'Se souvenir de moi',
        'Sign in': 'Se connecter',
        # overview
        'Change': 'Changer',
        ('%(n)s folder', '%(n)s folders'): ('%(n)s dossier', '%(n)s dossiers'),
        ('%(n)s file', '%(n)s files'): ('%(n)s fichier', '%(n)s fichiers'),
        ('%(n)s burst', '%(n)s bursts'): ('%(n)s rafale', '%(n)s rafales'),
        '(window %(seconds)s s)': '(fenêtre de %(seconds)s s)',
        '%(n)s undated': '%(n)s sans date',
        'Filter folders': 'Filtrer les dossiers',
        'Folder': 'Dossier',
        'Files': 'Fichiers',
        'Groups of photos taken within %(seconds)s s': 'Groupes de photos prises en moins de %(seconds)s s',
        'Undated': 'Sans date',
        'Files without a date in their name': 'Fichiers sans date dans leur nom',
        'Actions': 'Actions',
        'See the bursts of %(name)s': 'Voir les rafales de %(name)s',
        'Rename the files of %(name)s': 'Renommer les fichiers de %(name)s',
        'Photos': 'Photos',
        'Rename': 'Renommer',
        'No folder matches.': 'Aucun dossier ne correspond.',
        'Starred photos': 'Photos mises en favori',
        'See the photos of %(name)s': 'Voir les photos de %(name)s',
        # burst and folder pages
        'Burst': 'Rafale',
        'Change folder': 'Changer de dossier',
        'All photos': 'Toutes les photos',
        'Trash': 'Corbeille',
        'Next folder with bursts': 'Dossier suivant avec des rafales',
        'Next folder with bursts: %(name)s': 'Dossier suivant avec des rafales : %(name)s',
        'Size': 'Taille',
        'of photos taken within %(seconds)s s, in the order they were taken.':
            'de photos prises en moins de %(seconds)s s, dans l\'ordre de prise de vue.',
        'Mark the photo(s) to keep in a burst': 'Marquez la ou les photos à garder dans une rafale',
        ', then delete the others.': ', puis supprimez les autres.',
        'Deleted photos go to the trash of the folder.': 'Les photos supprimées vont dans la corbeille du dossier.',
        'Burst %(id)s of %(total)s': 'Rafale %(id)s sur %(total)s',
        ('photo', 'photos'): ('photo', 'photos'),
        'Done': 'Terminé',
        'Delete the others': 'Supprimer les autres',
        'No burst in this folder with a window of %(seconds)s s.':
            'Aucune rafale dans ce dossier avec une fenêtre de %(seconds)s s.',
        ', in the order they were taken.': ', dans l\'ordre de prise de vue.',
        'Click a photo to see it full screen.': 'Cliquez sur une photo pour l\'afficher en plein écran.',
        'No date in the name': 'Pas de date dans le nom',
        'Rename them': 'Les renommer',
        'No photo in this folder.': 'Aucune photo dans ce dossier.',
        'Show only the favorites': 'N\'afficher que les favoris',
        'Star the best ones to add them to the favorites.': 'Mettez les meilleures en favori pour les ajouter à la sélection.',
        'Favorites are always kept.': 'Les favoris sont toujours gardés.',
        # photo cards and modals
        'Open %(name)s': 'Ouvrir %(name)s',
        'no date': 'sans date',
        'Keep (K)': 'Garder (K)',
        'Keep %(name)s': 'Garder %(name)s',
        'Move to trash': 'Mettre à la corbeille',
        'Move %(name)s to trash': 'Mettre %(name)s à la corbeille',
        'Move to trash?': 'Mettre à la corbeille ?',
        'Cancel': 'Annuler',
        'Keep': 'Garder',
        ', move these photos to the trash of the folder:': ', mettre ces photos dans la corbeille du dossier :',
        '← → browse · F favorite · K keep · Delete trash · Esc close':
            '← → parcourir · F favori · K garder · Suppr corbeille · Échap fermer',
        '← → browse · F favorite · Delete trash · Esc close': '← → parcourir · F favori · Suppr corbeille · Échap fermer',
        'Favorite': 'Favori',
        'Favorite (F)': 'Favori (F)',
        'Favorite %(name)s': 'Mettre %(name)s en favori',
        ('%(n)s favorite could not be saved', '%(n)s favorites could not be saved'):
            ('%(n)s favori n\'a pas pu être enregistré', '%(n)s favoris n\'ont pas pu être enregistrés'),
        ('Downloading %(n)s photo…', 'Downloading %(n)s photos…'):
            ('Téléchargement de %(n)s photo…', 'Téléchargement de %(n)s photos…'),
        # favorites
        'Download all': 'Tout télécharger',
        'Download': 'Télécharger',
        'Download the favorites of %(name)s': 'Télécharger les favoris de %(name)s',
        'Clear the selection': 'Vider la sélection',
        'Clear the selection?': 'Vider la sélection ?',
        'The photos starred in every folder, shared by everyone, to make prints, a calendar or a photo book.':
            'Les photos mises en favori dans tous les dossiers, partagées par tous, pour faire des tirages, '
            'un calendrier ou un livre photo.',
        'Downloads are one file per photo: your browser may ask you to allow several downloads.':
            'Un fichier est téléchargé par photo : votre navigateur peut vous demander d\'autoriser '
            'plusieurs téléchargements.',
        'No favorite yet. Star photos in a folder or a burst with': 'Aucun favori pour l\'instant. Mettez des photos '
            'en favori dans un dossier ou une rafale avec',
        'or the F key.': 'ou la touche F.',
        'Every photo is unstarred, for everyone. The photos themselves are not deleted.':
            'Toutes les photos sont retirées des favoris, pour tout le monde. Les photos elles-mêmes ne sont pas supprimées.',
        'Close': 'Fermer',
        'Previous photo': 'Photo précédente',
        'Next photo': 'Photo suivante',
        'Move to trash (Delete)': 'Mettre à la corbeille (Suppr)',
        'Undo': 'Annuler',
        ('Delete the other', 'Delete the %(n)s others'): ('Supprimer l\'autre', 'Supprimer les %(n)s autres'),
        ('%(n)s photo moved to the trash', '%(n)s photos moved to the trash'):
            ('%(n)s photo mise à la corbeille', '%(n)s photos mises à la corbeille'),
        ('%(n)s photo could not be moved to the trash', '%(n)s photos could not be moved to the trash'):
            ('%(n)s photo n\'a pas pu être mise à la corbeille', '%(n)s photos n\'ont pas pu être mises à la corbeille'),
        '%(shown)s / %(total)s folders': '%(shown)s / %(total)s dossiers',
        # trash
        'Trash of %(name)s': 'Corbeille de %(name)s',
        'Restore all (%(n)s)': 'Tout restaurer (%(n)s)',
        'Photos deleted from this folder. They stay here, in the hidden %(folder)s folder, '
        'until you delete that folder yourself.':
            'Photos supprimées de ce dossier. Elles restent ici, dans le dossier caché %(folder)s, '
            'jusqu\'à ce que vous supprimiez ce dossier vous-même.',
        'Restore': 'Restaurer',
        'Restore %(name)s': 'Restaurer %(name)s',
        'The trash is empty.': 'La corbeille est vide.',
        # naming and rename
        'Change Root': 'Changer de racine',
        'Directory': 'Répertoire',
        'Prefix': 'Préfixe',
        'Extension': 'Extension',
        'Photo prefix': 'Préfixe des photos',
        'Video prefix': 'Préfixe des vidéos',
        'Preview': 'Aperçu',
        'Dates in local time. Names that already have a date are kept unless you tick them.':
            'Dates en heure locale. Les noms qui ont déjà une date sont conservés, sauf si vous les cochez.',
        ('Last batch: %(n)s file renamed on %(date)s', 'Last batch: %(n)s files renamed on %(date)s'):
            ('Dernier lot : %(n)s fichier renommé le %(date)s', 'Dernier lot : %(n)s fichiers renommés le %(date)s'),
        'Undo last batch': 'Annuler le dernier lot',
        'Select all': 'Tout sélectionner',
        'Name': 'Nom',
        'New name': 'Nouveau nom',
        'Date': 'Date',
        'Source': 'Source',
        'Breadcrumb': 'Fil d\'Ariane',
        'EXIF': 'EXIF',
        'video metadata': 'métadonnées de la vidéo',
        'file name': 'nom du fichier',
        'not a photo or video': 'ni une photo ni une vidéo',
        'no date found': 'aucune date trouvée',
        'file modified date (check it)': 'date de modification du fichier (à vérifier)',
        'valid name, can be renamed from %(source)s': 'nom valide, peut être renommé d\'après %(source)s',
        'valid name': 'nom valide',
        'Rename selected files': 'Renommer les fichiers sélectionnés',
        ('Rename %(n)s selected file', 'Rename %(n)s selected files'):
            ('Renommer %(n)s fichier sélectionné', 'Renommer %(n)s fichiers sélectionnés'),
    },
}

WEEKDAYS = {
    'en': ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'],
    'fr': ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche'],
}

# texts of static/photos.js, given to the page as window.I18N
JS_TEXTS = {
    'deleteOthers': 'Delete the others',
    'deleteOther': ('Delete the other', 'Delete the %(n)s others'),
    'trashed': ('%(n)s photo moved to the trash', '%(n)s photos moved to the trash'),
    'trashFailed': ('%(n)s photo could not be moved to the trash', '%(n)s photos could not be moved to the trash'),
    'helpNoKeep': '← → browse · F favorite · Delete trash · Esc close',
    'favoriteFailed': ('%(n)s favorite could not be saved', '%(n)s favorites could not be saved'),
    'downloading': ('Downloading %(n)s photo…', 'Downloading %(n)s photos…'),
}


def get_language():
    """language of the current request: the one chosen in the app, else the browser's, else English"""
    if 'lang' not in g:
        lang = request.cookies.get(COOKIE)
        if lang not in LANGUAGES:
            lang = request.accept_languages.best_match(LANGUAGES) or DEFAULT_LANGUAGE
        g.lang = lang
    return g.lang


def _plural_index(lang, n):
    # French uses the singular for 0 and 1, English only for 1
    return 0 if (n in (0, 1) if lang == 'fr' else n == 1) else 1


def gettext(text, **params):
    translated = CATALOGS[get_language()].get(text, text)
    return translated % params if params else translated


def ngettext(singular, plural, n, /, **params):
    lang = get_language()
    forms = CATALOGS[lang].get((singular, plural), (singular, plural))
    return forms[_plural_index(lang, n)] % {'n': n, **params}


def js_texts():
    """the texts of the scripts: plurals as [singular, plural] in the current language"""
    lang = get_language()
    return {'lang': lang} | {key: list(CATALOGS[lang].get(text, text)) if isinstance(text, tuple) else CATALOGS[lang].get(text, text)
            for key, text in JS_TEXTS.items()}


@app.template_filter('weekday')
def weekday(date):
    return WEEKDAYS[get_language()][date.weekday()]


# globals, not a context processor: macros imported by the templates see them too
app.jinja_env.globals.update(_=gettext, ngettext=ngettext)


@app.context_processor
def inject_i18n():
    return {
        'lang': get_language(),
        'languages': LANGUAGES,
        'js_texts': js_texts,
    }


@app.route('/lang/<lang>')
def set_language(lang):
    """remember the chosen language in a cookie, then go back to the page"""
    if lang not in LANGUAGES:
        lang = DEFAULT_LANGUAGE
    target = request.referrer if request.referrer and request.referrer.startswith(request.host_url) else url_for('index')
    response = redirect(target)
    response.set_cookie(COOKIE, lang, max_age=365 * 24 * 3600, samesite='Lax')
    return response
