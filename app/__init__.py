
from flask import Flask, render_template, redirect, url_for
from flask_login import current_user

from config import Config
from app.extensions import bcrypt, login_manager


def create_app():
    app = Flask(__name__)

    app.config.from_object(Config)

    bcrypt.init_app(app)
    login_manager.init_app(app)

    from app.auth.user import load_user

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

    
    @app.route("/")
    def landing():

        if current_user.is_authenticated:

            if current_user.role == "owner":
                return redirect(url_for("owner.dashboard"))

            elif current_user.role == "renter":
                return redirect(url_for("renter.dashboard"))

        return render_template("landing.html")

    return app
