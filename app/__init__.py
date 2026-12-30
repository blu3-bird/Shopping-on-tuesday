#app/__init__.py
from flask import Flask, render_template, request, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, current_user
from flask_migrate import Migrate
from flask_wtf.csrf import CSRFProtect
from config import config
import os

db = SQLAlchemy()
login_manager = LoginManager()
migrate = Migrate()
csrf = CSRFProtect()

def create_app(config_name='default'):

    app = Flask(__name__)
    app.config.from_object(config[config_name])

    if config_name == 'production':
        from urllib.parse import urlparse

        from config import validate_production_config
        from werkzeug.middleware.proxy_fix import ProxyFix

        validate_production_config(app.config)
        if not app.config.get('TRUSTED_HOSTS'):
            app.config['TRUSTED_HOSTS'] = [
                urlparse(app.config['PUBLIC_BASE_URL']).hostname
            ]
        # Render terminates HTTPS and forwards the visitor address and scheme.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=0)

    app.config["INSTAGRAM_URL"] = "https://instagram.com/blu3_bird_"
   
    instance_path = os.path.join(app.root_path, '..', 'instance')
    if not os.path.exists(instance_path):
        os.makedirs(instance_path)

    
    upload_path = app.config.get('UPLOAD_FOLDER')
    if upload_path and not os.path.exists(upload_path):
        os.makedirs(upload_path)

    db.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)

    # Sessions in Redis when REDIS_URL is set; a cookie session otherwise.
    from app.extensions import init_session
    app.extensions['redis_session'] = init_session(app)

    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Please log in to access this page'
    # Send shoppers to the customer login, not the admin login.
    login_manager.blueprint_login_views = {'customer': 'auth.customer_login'}

    @login_manager.user_loader
    def load_user(user_id):
        """Load the user from `user_<id>_<password tag>`.

        A changed password gives a new tag, so old sessions return None here
        and the user is logged out.
        """
        from app.models import User, password_tag

        parts = (user_id or '').split('_')
        if len(parts) != 3 or parts[0] != 'user' or not parts[1].isdigit():
            return None
        user = db.session.get(User, int(parts[1]))
        if user is None or parts[2] != password_tag(user.password_hash):
            return None
        return user

    
    from app.main import main
    from app.auth import auth
    from app.admin import admin
    from app.customer import customer

    # Register blueprints
    app.register_blueprint(main)
    app.register_blueprint(admin, url_prefix='/admin')
    app.register_blueprint(auth, url_prefix='/auth')
    app.register_blueprint(customer)

    # `flask release-stale-orders`, run by the Release stale orders workflow.
    from app.cli import register_cli
    register_cli(app)

    @app.template_filter('inr')
    def inr(value):
        """Format a price as ₹199, or ₹199.50 when it has paise."""
        try:
            number = float(value)
        except (TypeError, ValueError):
            return value
        if number.is_integer():
            return f"₹{int(number):,}"
        return f"₹{number:,.2f}"

    @app.context_processor
    def inject_layout():
        """Cart count + Instagram URL for the shared header/footer."""
        from app.models import Cart

        count = 0
        try:
            # Match the cart route: logged-in users use their numeric id, guests
            # use the session cart.
            if current_user.is_authenticated:
                cart = Cart.query.filter_by(customer_id=current_user.id).first()
            else:
                sid = session.get('cart_session_id')
                cart = Cart.query.filter_by(session_id=sid).first() if sid else None
            if cart:
                count = sum(item.quantity for item in cart.items.all())
        except Exception:
            count = 0

        from app.utils import delivery_window

        return {
            'canonical_url': request.base_url,
            'owner_name': app.config.get('SITE_OWNER_NAME', 'Pardeep Singh'),
            'owner_email': app.config.get('SITE_OWNER_EMAIL', ''),
            'cart_count': count,
            'instagram_url': app.config['INSTAGRAM_URL'],
            'delivery': delivery_window(),
        }

    
    @app.errorhandler(500)
    def internal_server_error(error):
        return render_template("errors/500.html"), 500

    import redis as redis_lib

    @app.errorhandler(redis_lib.RedisError)
    def session_store_down(error):
        """A dead session store is a short pause, not a crash."""
        return render_template("errors/503.html"), 503
    
    
    @app.errorhandler(404)
    def not_found_error(error):
        return render_template('errors/404.html'), 404

    
    return app