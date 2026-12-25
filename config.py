import os
from dotenv import load_dotenv

load_dotenv()



basedir = os.path.abspath(os.path.dirname(__file__))


LOCAL_DATABASE_URL = 'postgresql+psycopg2://shopping:shopping@127.0.0.1:5433/shopping_on_tuesday'
LOCAL_TEST_DATABASE_URL = 'postgresql+psycopg2://shopping:shopping@127.0.0.1:5433/shopping_on_tuesday_test'


def _driver_url(url):
    """Name psycopg2 in a Postgres URL. Hosts hand out plain postgres URLs."""
    if url.startswith('postgres://'):
        url = 'postgresql://' + url[len('postgres://'):]
    if url.startswith('postgresql://'):
        url = 'postgresql+psycopg2://' + url[len('postgresql://'):]
    return url


def database_uri():
    """Return the app database URL.

    SQLAlchemy would try psycopg 3 for a plain `postgresql://` URL, which is
    not installed here. The local default is the Docker Postgres on port 5433
    (see README).
    """
    return _driver_url(os.environ.get('DATABASE_URL') or LOCAL_DATABASE_URL)


def test_database_uri():
    """Return the test database URL. Tests wipe it, so keep it separate."""
    return _driver_url(os.environ.get('TEST_DATABASE_URL') or LOCAL_TEST_DATABASE_URL)

class Config:

        SECRET_KEY = os.environ.get('SECRET_KEY')

        SQLALCHEMY_DATABASE_URI = database_uri()

        SQLALCHEMY_TRACK_MODIFICATIONS = False

        # A hosted Postgres on a free plan drops idle connections when it
        # sleeps. Check the connection before each use, and swap out any
        # connection older than five minutes.
        SQLALCHEMY_ENGINE_OPTIONS = {
            'pool_pre_ping': True,
            'pool_recycle': 300,
        }

        # Name and email in the footer, the About box and the bug report.
        # Set them in the environment to change them without a code edit.
        SITE_OWNER_NAME = os.environ.get('SITE_OWNER_NAME') or 'Pardeep Singh'
        SITE_OWNER_EMAIL = os.environ.get('SITE_OWNER_EMAIL') or 'youaregifted@myyahoo.com'

        # Public site origin for links in emails, for example
        # https://shopping-on-tuesday.onrender.com. Empty uses the request host.
        PUBLIC_BASE_URL = (os.environ.get('PUBLIC_BASE_URL') or '').strip().rstrip('/')

        UPLOAD_FOLDER = os.path.join(basedir,'app','static','uploads')

        MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5mb

        ALLOWED_EXTENSIONS = {
        'png','jpg','jpeg','gif', 'webp'
        }

class DevelopmentConfig(Config):
            DEBUG = True

            if not Config.SECRET_KEY:
                    import warnings
                    warnings.warn(
                            "SECRET_KEY not set! Using insecure development key. "
                            "DO NOT use this in production!"
                    )
                    SECRET_KEY = 'dev-only-insecure-key-never-use-in-production'

class TestingConfig(Config):
        TESTING = True
        WTF_CSRF_ENABLED = False
        SECRET_KEY = 'test-only-key'
        SQLALCHEMY_DATABASE_URI = test_database_uri()


class ProductionConfig(Config):
            DEBUG = False

            if not Config.SECRET_KEY:
                    raise ValueError(
                           " \n\n"
                        "========================================\n"
                        "ERROR: SECRET_KEY is not set!\n"
                        "..."
                    )


config ={
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production' : ProductionConfig,
    'default': DevelopmentConfig
}


INSTAGRAM_URL = "https://instagram.com/blu3_bird_"
