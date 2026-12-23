import os
from dotenv import load_dotenv

load_dotenv()



basedir = os.path.abspath(os.path.dirname(__file__))


def database_uri():
    """Return the database URL with the driver this project installs.

    Hosts hand out a plain `postgresql://` URL. SQLAlchemy would then try
    psycopg 3, which is not installed here. Name psycopg2. The local default
    is the Docker Postgres on port 5433 (see README).
    """
    url = os.environ.get('DATABASE_URL') or 'postgresql+psycopg2://shopping:shopping@127.0.0.1:5433/shopping_on_tuesday'
    if url.startswith('postgres://'):
        url = 'postgresql://' + url[len('postgres://'):]
    if url.startswith('postgresql://'):
        url = 'postgresql+psycopg2://' + url[len('postgresql://'):]
    return url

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
        SQLALCHEMY_DATABASE_URI = 'sqlite://'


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
