from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, IntegerField, TextAreaField, SelectField
from wtforms.validators import DataRequired, Email, Length, EqualTo


class RegisterForm(FlaskForm):
    first_name = StringField('Имя', validators=[DataRequired(), Length(1,100)])
    last_name = StringField('Фамилия', validators=[DataRequired(), Length(1,100)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    phone = StringField('Телефон')
    password = PasswordField('Пароль', validators=[DataRequired(), Length(6, 128)])
    confirm_password = PasswordField('Повторите пароль', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Зарегистрироваться')


class LoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Пароль', validators=[DataRequired()])
    submit = SubmitField('Войти')


class ReviewForm(FlaskForm):
    rating = SelectField('Оценка', choices=[(str(i), i) for i in range(1,6)], validators=[DataRequired()])
    content = TextAreaField('Отзыв', validators=[DataRequired(), Length(1,1000)])
    submit = SubmitField('Отправить')
