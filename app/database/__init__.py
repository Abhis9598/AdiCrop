
from flask import Flask

from config import Config
from app.extensions import bcrypt, login_manager


def create_app():
    app = Flask(__name__)

    # Application configuration
    app.config.from_object(Config)

    # Initialize extensions
    bcrypt.init_app(app)
    login_manager.init_app(app)

    # Register Blueprints
    from app.auth.routes import auth_bp
    from app.admin.routes import admin_bp
    from app.owner.routes import owner_bp
    from app.renter.routes import renter_bp
    from app.bookings.routes import bookings_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(owner_bp)
    app.register_blueprint(renter_bp)
    app.register_blueprint(bookings_bp)

    return app
