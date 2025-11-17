import csv

from flask import Blueprint, render_template, redirect, url_for, request, flash, session, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from . import db, login_manager
from .models import User, Book, Genre, CartItem, Order, OrderItem, Review
from sqlalchemy import func
from datetime import datetime, timedelta
from .forms import RegisterForm, LoginForm, ReviewForm
from werkzeug.security import generate_password_hash, check_password_hash


main_bp = Blueprint('main', __name__)
auth_bp = Blueprint('auth', __name__)


CSV_FILE = "book_catalog_sample.csv"


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


def load_books():
    books = []
    with open(CSV_FILE, newline='', encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            row["id"] = i + 1   # <-- генерируем book.id
            books.append(row)
    return books


# def get_genres(csv_file="./book_catalog_sample.csv"):
#     genres = set()
#     with open(csv_file, newline='', encoding='utf-8') as f:
#         reader = csv.DictReader(f)
#         for row in reader:
#             genres.add(row['genre'])
#     return sorted(genres)


def get_genres(books):
    """
    Возвращает словарь жанров с обложками.
    Берём обложку первой книги жанра.
    """
    genres = {}
    if not books:
        return genres

    for book in books:
        genre = book.get('genre')
        if genre and genre not in genres:
            genres[genre] = book.get("cover_url", "/static/images/default.jpg")
    return genres


def get_books_by_genre(genre):
    """Возвращает книги выбранного жанра"""
    books = load_books()
    return [book for book in books if book["genre"] == genre]


@main_bp.route('/')
def index():
    books = Book.query.all()
    # Получаем все жанры из базы
    genres = Genre.query.order_by(Genre.name).all()

    # ТОП-3 книги по продажам (если есть таблица OrderItem)
    top_books = (
        db.session.query(
            Book,
            func.sum(OrderItem.quantity).label('sold_count')
        )
        .join(OrderItem)
        .group_by(Book.id)
        .order_by(func.sum(OrderItem.quantity).desc())
        .limit(3)
        .all()
    )

    return render_template('index.html', genres=genres, books=None, top_books=top_books)


@main_bp.route("/genre/<int:genre_id>")
def show_genre(genre_id):
    books = Book.query.all()
    genre = Genre.query.get_or_404(genre_id)
    books_genre = genre.books  # все книги этого жанра

    genres = Genre.query.order_by(Genre.name).all()  # для меню

    return render_template(
        "genre.html",
        books=books_genre,
        top_books=[],  # скрываем ТОП-3
        genres=genres,
        selected_genre=genre
    )


@main_bp.route('/book/<int:book_id>', methods=['GET','POST'])
def book_detail(book_id):
    book = Book.query.get_or_404(book_id)
    form = ReviewForm()
    if form.validate_on_submit():
        if not current_user.is_authenticated:
            flash('Войдите, чтобы оставить отзыв')
            return redirect(url_for('auth.login'))
        review = Review(content=form.content.data, rating=int(form.rating.data), user_id=current_user.id, book_id=book.id)
        db.session.add(review)
        db.session.commit()
        flash('Отзыв добавлен')
        return redirect(url_for('main.book_detail', book_id=book.id))
    return render_template('book_detail.html', book=book, form=form)


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    form = RegisterForm()
    if 'step' not in session:
        session['step'] = 1

    if session['step'] == 1 and form.validate_on_submit():
        # Создаем пользователя, но не активируем пока SMS не подтвержден
        user = User(
            first_name=form.first_name.data,
            last_name=form.last_name.data,
            email=form.email.data,
            phone=form.phone.data,
            password=generate_password_hash(form.password.data)
        )
        db.session.add(user)
        db.session.commit()

        # Отправка СМС кода здесь (фейковый или через сервис)
        session['user_id'] = user.id
        session['mode'] = 'register'
        session['step'] = 2
        flash("Введите код из СМС для подтверждения регистрации")
        return redirect(url_for('auth.register'))

    step = session.get('step', 1)
    return render_template('register.html', form=form, step=step)


@auth_bp.route('/verify_sms', methods=['POST'])
def verify_sms():
    sms_code = request.form.get('sms_code')
    user_id = session.get('user_id')
    mode = session.get('mode')
    if not user_id or not mode:
        flash("Ошибка сессии")
        return redirect(url_for('auth.login'))

    if sms_code != '0000':
        flash('Неверный код')

        if mode == 'register':
            return redirect(url_for('auth.register'))
        else:
            return redirect(url_for('auth.login'))

    user = User.query.get(user_id)
    login_user(user)

    session.pop('mode', None)
    session.pop('user_id', None)
    session.pop('step', None)

    if mode == 'register':
        flash('Регистрация успешно завершена!')
    else:
        flash('Вход выполнен!')

    return redirect(url_for('main.index'))

    # Проверка кода (пока фейк)
    # if sms_code == "0000":
    #     user = User.query.get(user_id)
    #     login_user(user)
    #     session.pop('step', None)
    #     session.pop('user_id', None)
    #     flash("Регистрация успешно завершена")
    #     return redirect(url_for('main.index'))
    # else:
    #     flash("Неверный код")
    #     return redirect(url_for('auth.register'))


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    step = 1
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user and check_password_hash(user.password, form.password.data):
            # Сохраняем id пользователя во временной сессии для СМС
            session['user_id'] = user.id
            session['mode'] = 'login'
            return render_template('login.html', step=2)
        flash('Неверные данные', 'warning')
    elif request.method == 'POST':
        for field, errors in form.errors.items():
            for error in errors:
                flash(f'{getattr(form, field). label.text}: {error}', 'warning')
    return render_template('login.html', form=form, step=1)


@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Вы вышли из аккаунта')
    return redirect(url_for('main.index'))


@main_bp.route('/add_to_cart/<int:book_id>')
@login_required
def add_to_cart(book_id):
    book = Book.query.get_or_404(book_id)
    item = CartItem.query.filter_by(user_id=current_user.id, book_id=book.id).first()
    if item:
        item.quantity += 1
    else:
        item = CartItem(user_id=current_user.id, book_id=book.id, quantity=1)
        db.session.add(item)
    db.session.commit()
    flash('Добавлено в корзину')
    return redirect(request.referrer or url_for('main.index'))


@main_bp.route('/cart')
@login_required
def cart():
    items = CartItem.query.filter_by(user_id=current_user.id).all()
    total = sum(item.book.price * item.quantity for item in items)
    return render_template('cart.html', items=items, total=total)


# @main_bp.route('/remove_from_cart/<int:item_id>')
# @login_required
# def remove_from_cart(item_id):
#     item = CartItem.query.get_or_404(item_id)
#     if item.user_id != current_user.id:
#         flash('Нет доступа')
#         return redirect(url_for('main.cart'))
#     db.session.delete(item)
#     db.session.commit()
#     flash('Удалено')
#     return redirect(url_for('main.cart'))


@main_bp.route('/checkout', methods=['POST'])
@login_required
def checkout():
    # selected_items = [int(x) for x in request.form.getlist('selected_items') if x.isdigit()]
    raw_items = request.form.get('selected_items', '')
    selected_items = [int(i) for i in raw_items.split(',') if i]

    if not selected_items:
        flash("Вы не выбрали товары для оформления заказа", "warning")
        return redirect(url_for('main.cart'))

    # Загружаем данные товаров из БД
    items = CartItem.query.filter(
        CartItem.id.in_(selected_items),
        CartItem.user_id == current_user.id
    ).all()

    total_price = sum(item.book.price * item.quantity for item in items)

    return render_template('checkout.html', items=items, total_price=total_price)


@main_bp.route('/search')
def search():
    query = request.args.get('q', '')
    books = []
    if query:
        books = Book.query.filter(Book.title.ilike(f'%{query}%')).all()
    return render_template('search_results.html', books=books, query=query)


@main_bp.route('/orders')
@login_required
def orders():
    user_orders = Order.query.filter_by(user_id=current_user.id).order_by(Order.date.desc()).all()
    return render_template('orders.html', orders=user_orders)


@main_bp.route('/update_cart/<int:item_id>', methods=['POST'])
@login_required
def update_cart(item_id):
    item = CartItem.query.get_or_404(item_id)
    if item.user_id != current_user.id:
        return {"success": False, "message": "Нет доступа"}

    action = request.form.get("action")
    qty = request.form.get("quantity", type=int)

    if action == "increase":
        item.quantity += 1
    elif action == "decrease":
        item.quantity = max(1, item.quantity - 1)
    elif action == "set":
        if qty is None or qty < 1:
            return {"success": False, "message": "Неверное количество"}
        item.quantity = qty

    db.session.commit()
    return {"success": True, "quantity": item.quantity}


@main_bp.route('/remove_from_cart/<int:item_id>', methods=['POST'])
@login_required
def remove_from_cart_ajax(item_id):
    item = CartItem.query.get_or_404(item_id)
    if item.user_id != current_user.id:
        return jsonify({"success": False, "message": "Нет доступа"})
    db.session.delete(item)
    db.session.commit()
    return jsonify({"success": True})


@main_bp.route('/confirm_order', methods=['POST'])
@login_required
def confirm_order():
    raw_items = request.form.getlist('items_hidden')
    item_ids = [int(i) for i in raw_items if i]
    if not item_ids:
        flash('Вы не выбрали товары для оформления заказа', 'warning')
        return redirect(url_for('main.cart'))

    # Создание заказа
    full_name = request.form.get('full_name')
    phone = request.form.get('phone')
    delivery_type = request.form.get('delivery_type')
    if delivery_type == 'Самовывоз':
        address = request.form.get('pickup_point', '')
    elif delivery_type == 'До двери':
        address = request.form.get('address', '')
    else:
        address = ''
    delivery_date = request.form.get('delivery_date')
    payment_method = request.form.get('payment_method')

    cart_items = CartItem.query.filter(
        CartItem.id.in_(item_ids),
        CartItem.user_id == current_user.id
    ).all()

    if not cart_items:
        flash('Выбранные товары не найдены в корзине', 'warning')
        return redirect(url_for('main.cart'))

    total_price = sum(i.book.price * i.quantity for i in cart_items)

    order = Order(
        user_id=current_user.id,
        full_name=full_name,
        phone=phone,
        delivery_type=delivery_type,
        delivery_date=delivery_date,
        payment_method=payment_method,
        total_price=total_price
    )
    db.session.add(order)
    db.session.flush()

    # Удаляем только выбранные товары из корзины
    for i in cart_items:
        order_item = OrderItem(
            order_id=order.id,
            book_id=i.book_id,
            quantity=i.quantity,
            price=i.book.price
        )
        db.session.add(order_item)
        db.session.delete(i)

    db.session.commit()

    flash("Заказ успешно оформлен!", "success")
    return redirect(url_for('main.orders'))
