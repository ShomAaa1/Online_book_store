from app import create_app, db
from app.models import Book, Genre, Review, User
import csv
from sqlalchemy import text

app = create_app()

with app.app_context():
    # Очистка старых данных
    db.session.execute(text('DELETE FROM book_genres'))

    db.session.query(Review).delete()
    db.session.query(Book).delete()
    db.session.query(Genre).delete()
    db.session.commit()

    # Создаем фиктивного пользователя для оценок
    fake_user = User.query.filter_by(email="import@example.com").first()
    if not fake_user:
        fake_user = User(first_name="Импорт", last_name="CSV", email="import@example.com", password="fake")
        db.session.add(fake_user)
        db.session.commit()

    fake_user_id = fake_user.id

    with open("book_catalog_sample.csv", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            book = Book(
                title=row["title"],
                author=row["author"],
                year=int(row.get("year", 0)) if row.get("year") else None,
                price=float(row.get("price", 0)),
                cover=row.get("cover_url", "/static/images/default.jpg")
            )
            db.session.add(book)
            db.session.flush()

            # Жанры
            genres_list = [g.strip() for g in row["genre"].split(",")]
            for g_name in genres_list:
                if not g_name:
                    continue
                genre = Genre.query.filter_by(name=g_name).first()
                if not genre:
                    genre = Genre(name=g_name)
                    db.session.add(genre)
                    db.session.flush()
                book.genres.append(genre)

            # Оценка
            rating = float(row.get("rating", 0))
            if rating > 0:
                review = Review(book_id=book.id, user_id=fake_user_id, rating=rating, content="Импорт")
                db.session.add(review)

    db.session.commit()
    print("Импорт и перезагрузка книг завершены!")
