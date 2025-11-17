from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_migrate import Migrate
from config import Config

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = 'auth.login'

migrate = Migrate()


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app,db)

    with app.app_context():
        from . import routes
        from .models import Genre
        app.register_blueprint(routes.main_bp)
        app.register_blueprint(routes.auth_bp)

        db.create_all()

        # --- добавляем жанры с обложками, если их ещё нет ---
        if not Genre.query.first():
            genres = [
                {"name": "Художественная литература", "cover": "fiction.jpg"},
                {"name": "Нехудожественная литература", "cover": "nonfiction.jpg"},
                {"name": "Детская литература", "cover": "children.jpg"},
                {"name": "Бизнес литература", "cover": "business.jpg"},
                {"name": "Учебная литература", "cover": "education.jpg"},
                {"name": "Книги на иностранном языке", "cover": "foreign.jpg"},
                {"name": "Комиксы, манга, артбуки", "cover": "comics.jpg"}
            ]
            for g in genres:
                genre = Genre(name=g["name"], cover=g["cover"])
                db.session.add(genre)
            db.session.commit()

    return app
