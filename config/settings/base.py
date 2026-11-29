import sys
import os
import tempfile
import random
import logging
import re

try:
    import PIL.Image  # that monolithic package has been exploded in several packages now

    sys.modules["Image"] = PIL.Image  # WORKAROUND - prevents "AccessInit: hash collision: 3 for both 1 and 1"
except ImportError:
    raise

try:
    import pymysql

    pymysql.install_as_MySQLdb()  # drop-in replacement
    import MySQLdb as Database

    # PyMySQL hardcodes version_info=(1, 4, 0, ...) to advertise its mysqlclient-API compatibility
    # level (unrelated to its own package version). Django 4.2 raised its hard minimum check to
    # mysqlclient>=1.4.3, which now rejects that hardcoded value even though PyMySQL's DB-API shim
    # itself hasn't changed. Bumping the advertised tuple is the standard workaround.
    if Database.version_info < (1, 4, 3):
        Database.version_info = (1, 4, 3, "final", 0)
except ImportError:
    raise

from pychronia_common.relstorage_patches import apply_mariadb_patches

apply_mariadb_patches()  # RelStorage generates MySQL-8-only SQL on MariaDB servers

##################### SETTINGS TO BE OVERRIDDEN BY DEPLOYMENT-SPECIFIC CONF FILE ####################

SITE_ID = None
SECRET_KEY = None

SESSION_COOKIE_DOMAIN = None  # eg. ".mydomain.net"

SERVER_EMAIL = DEFAULT_FROM_EMAIL = "me@example.com"
EMAIL_SUBJECT_PREFIX = ""
MAILERS = {"default": {"BACKEND": "django.core.mail.backends.smtp.EmailBackend", "OPTIONS": {"host": "localhost", "port": 25}}}

ADMINS = (
    MANAGERS
) = ()  # admins are for 50 errors, managers for 404 errors with BrokenLinkEmailsMiddleware  - format : (('John', 'john@example.com'),)

ROOT_URLCONF = None

DEBUG = False

SITE_DOMAIN = None  # NO trailing slash, used to build absolute urls

FORCE_SCRIPT_NAME = None  # if not mounted at /

# HTTPS-only cookies, since production is served over HTTPS (dev/test settings turn them off)
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
# Django's default ("same-origin") sends no Referer to other sites, which makes embedded YouTube players
# fail with "Error 153" (they require the embedding page's origin); this still sends only the origin
# cross-site, and nothing when downgrading to http.
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
# If behind a TLS-terminating reverse proxy, also set eg. SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# (only if the proxy always sets this header), or CSRF_TRUSTED_ORIGINS = ["https://mydomain.net"], else Django's
# CSRF Origin checks reject POST requests. HSTS (SECURE_HSTS_SECONDS...) can be enabled here too.

######################################################################################################


gettext = lambda s: s  # dummy placeholder for makemessages

ROOT_PATH = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)  # root folder of the repository, where pychronia packages are stored

INTERNAL_IPS = ()  # used for debug output etc.

ALLOWED_HOSTS = ["*"]  # should be overridden by local settings

SESSION_COOKIE_NAME = "sessionid"  # DO NOT CHANGE - needed for phpbb integration

MEDIA_URL = "/media/"  # examples: "http://media.lawrence.com", "http://example.com/media/"
MEDIA_ROOT = os.path.join(ROOT_PATH, "media")  # for uploaded files, generated docs etc.

STATIC_URL = "/static/"  #### or https://chrysalis-games.diskover.me/static/resources/ for proper mime-types
ADMIN_MEDIA_PREFIX = STATIC_URL + "admin/"  # deprecated but required by djangocms
STATIC_ROOT = os.path.join(ROOT_PATH, "static")  # where collectstatic cmd will place files
STATICFILES_DIRS = ()

USE_ETAGS = False  # demandes heavy processing to compute response hashes

# in templates, use DATE_FORMAT, DATETIME_FORMAT, SHORT_DATE_FORMAT or SHORT_DATETIME_FORMAT as date formats!
USE_TZ = False  # we use naive datetimes ATM...
TIME_ZONE = "UTC"
USE_I18N = True
LANGUAGE_CODE = "en"
LANGUAGES = (
    ("fr", gettext("French")),
    ("en", gettext("English")),
)
LOCALE_PATHS = ()  # in addition to application-local "locale/" dirs

APPEND_SLASH = True  # so handy for mistyped urls...

IGNORABLE_404_URLS = (  # ONLY SOON IN 1.5
    re.compile(r"\.(php|cgi)$"),
)

# TEST_RUNNER = "" # override this to use another runner, eg. for pytest


# List of callables that know how to import templates from various sources
____TEMPLATE_LOADERS = ()

# Use Django templates using the new Django 1.8 TEMPLATES settings
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "OPTIONS": {
            "debug": False,
            "context_processors": [
                "django.contrib.auth.context_processors.auth",
                "django.template.context_processors.i18n",
                "django.template.context_processors.debug",
                "django.template.context_processors.media",
                "django.template.context_processors.request",
                "django.template.context_processors.static",
                "django.contrib.messages.context_processors.messages",
                # note that we use our own version in pychronia-game!  FIXME what ??
                "sekizai.context_processors.sekizai",
            ],
            "loaders": [
                "django.template.loaders.filesystem.Loader",
                "django.template.loaders.app_directories.Loader",
            ],
        },
    },
]

MIDDLEWARE = (
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.gzip.GZipMiddleware",
    "debug_toolbar.middleware.DebugToolbarMiddleware",
    "pychronia_common.middlewares.ReverseProxyFixer",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
)

# both sites frame some of their own pages: game item 3D views, django CMS toolbar's admin forms
# (Django's default "DENY" makes browsers block those, eg. NS_ERROR_XFO_VIOLATION in Firefox)
X_FRAME_OPTIONS = "SAMEORIGIN"

# to be extended in specific settings #
INSTALLED_APPS = [
    "pychronia_common",  # common templates, tags, static files etc. BEFORE OTHER APPS for overrides!
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",  # only these sessions are scalable for "sharding"
    "django.contrib.sites",
    "django.contrib.humanize",
    "django.contrib.staticfiles",
    "django.contrib.messages",  # for both game and cms now
    "templateaddons",  # assign and headers tags
    "django_select2",  # advanced select box
    "easy_thumbnails",
    "sekizai",
]

TEST_RUNNER = "django.test.runner.DiscoverRunner"

# use a basic in-process cache by default
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "pychronia-cache",
    }
}
# cache key prefix
KEY_PREFIX = "pychronia"

## activate django-sentry if present ##
try:
    import sentry.client

    INSTALLED_APPS.append("sentry.client")
except ImportError:
    pass  # sentry is optional

############# DJANGO-APP CONFS ############


## AUTHENTICATION CONF ##
LOGIN_REDIRECT_URL = "/"  # changed from /accounts/profile/
LOGIN_URL = "/admin/login/"
LOGOUT_URL = "/admin/logout/"
PASSWORD_RESET_TIMEOUT = 60 * 60 * 24 * 3

## DJANGO-SELECT2 CONF ##
AUTO_RENDER_SELECT2_STATICS = False
GENERATE_RANDOM_SELECT2_ID = False

## DJANGO CONTRIB MESSAGES CONF ##
from django.contrib.messages import constants as message_constants

MESSAGE_LEVEL = message_constants.DEBUG  # minimum recorded level
# Set MESSAGE_TAGS setting if needed, to control corresponding CSS classes


## DJANGO CONTRIB RST CONF ##

CMSPLUGIN_RST_CONTENT_PREFIX = """

.. |nbsp| unicode:: 0xA0 
   :trim:
    
.. |br| raw:: html

   <br />
   
"""

CMSPLUGIN_RST_SETTINGS_OVERRIDES = {
    "initial_header_level": 2,  # minimum "h2" when rendered to html
    "smart_quotes": "alt",
}
# "'language_code': "fr" ## SEEMS BROKEN!


## EASY-THUMBNAILS CONF ##
THUMBNAIL_PROCESSORS = (
    "easy_thumbnails.processors.colorspace",
    "easy_thumbnails.processors.autocrop",
    # 'easy_thumbnails.processors.scale_and_crop', # superseded by "scale_and_crop_with_subject_location"
    "filer.thumbnail_processors.scale_and_crop_with_subject_location",
    "easy_thumbnails.processors.filters",
)

# do not change THUMBNAIL_DEFAULT_STORAGE, THUMBNAIL_MEDIA_ROOT and THUMBNAIL_MEDIA_URL, by default
THUMBNAIL_DEBUG = False  # NOT used by custom game_file_img tag
THUMBNAIL_QUALITY = 85
THUMBNAIL_BASEDIR = "thumbs"  # prefix of relative path
THUMBNAIL_PREFIX = ""  # prefix subdirectory of image file itself
THUMBNAIL_EXTENSION = "jpg"
THUMBNAIL_TRANSPARENCY_EXTENSION = "png"
THUMBNAIL_PRESERVE_EXTENSIONS = True  # or a tuple like ('png',)
THUMBNAIL_CHECK_CACHE_MISS = True  # can regenerate SQL table from storage - unset it if everything works fine
