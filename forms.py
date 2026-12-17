"""WTForms used by the administrator interface. Every POST carries a CSRF token."""

from datetime import date

from flask_wtf import FlaskForm
from wtforms import (
    DateField,
    DecimalField,
    IntegerField,
    PasswordField,
    SelectField,
    StringField,
)
from wtforms.validators import (
    DataRequired,
    Email,
    Length,
    NumberRange,
    Optional,
    Regexp,
    ValidationError,
)


def _strip(value):
    if isinstance(value, str):
        return value.strip()
    return value


def _lower(value):
    if isinstance(value, str):
        return value.strip().lower()
    return value


def due_date_not_past(form, field):
    if field.data is not None and field.data < date.today():
        raise ValidationError("The due date cannot be earlier than today.")


class OptionalIntegerField(IntegerField):
    """Integer field that stores a blank input as NULL instead of an error."""

    def process_formdata(self, valuelist):
        if valuelist and str(valuelist[0]).strip() == "":
            self.data = None
            return
        super().process_formdata(valuelist)


class LoginForm(FlaskForm):
    username = StringField(
        "Username",
        filters=[_strip],
        validators=[DataRequired(), Length(min=3, max=50)],
        render_kw={"autocomplete": "username", "placeholder": "admin"},
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(), Length(max=128)],
        render_kw={"autocomplete": "current-password"},
    )


class CustomerForm(FlaskForm):
    full_name = StringField(
        "Full name",
        filters=[_strip],
        validators=[DataRequired(), Length(min=2, max=100)],
        render_kw={"autocomplete": "name"},
    )
    email = StringField(
        "Email",
        filters=[_lower],
        validators=[DataRequired(), Email(), Length(max=150)],
        render_kw={"autocomplete": "email"},
    )
    phone = StringField(
        "Phone",
        filters=[_strip],
        validators=[
            Optional(),
            Length(max=20),
            Regexp(r"^[0-9+\-() ]{7,20}$", message="Use 7 to 20 digits or phone symbols."),
        ],
        render_kw={"autocomplete": "tel"},
    )


class GameForm(FlaskForm):
    title = StringField(
        "Title",
        filters=[_strip],
        validators=[DataRequired(), Length(min=2, max=150)],
    )
    release_year = OptionalIntegerField(
        "Release year",
        validators=[Optional(), NumberRange(min=1970, max=2100)],
        render_kw={"placeholder": "Leave blank if unknown"},
    )
    genre_id = SelectField("Genre", coerce=int, validators=[DataRequired()])
    platform_id = SelectField("Platform", coerce=int, validators=[DataRequired()])


class CopyForm(FlaskForm):
    game_id = SelectField("Game", coerce=int, validators=[DataRequired()])
    copy_code = StringField(
        "Copy code",
        filters=[_strip],
        validators=[
            DataRequired(),
            Length(min=3, max=50),
            Regexp(r"^[A-Za-z0-9][A-Za-z0-9\-]{2,49}$", message="Use letters, numbers and hyphens."),
        ],
        render_kw={"placeholder": "CP-NR-01"},
    )
    condition_rating = SelectField(
        "Condition",
        choices=[
            ("Excellent", "Excellent"),
            ("Good", "Good"),
            ("Fair", "Fair"),
            ("Poor", "Poor"),
        ],
        validators=[DataRequired()],
    )
    operational_status = SelectField(
        "Operational status",
        choices=[
            ("Active", "Active"),
            ("Maintenance", "Maintenance"),
            ("Retired", "Retired"),
        ],
        validators=[DataRequired()],
    )


class CopyUpdateForm(FlaskForm):
    condition_rating = SelectField(
        "Condition",
        choices=[
            ("Excellent", "Excellent"),
            ("Good", "Good"),
            ("Fair", "Fair"),
            ("Poor", "Poor"),
        ],
        validators=[DataRequired()],
    )
    operational_status = SelectField(
        "Operational status",
        choices=[
            ("Active", "Active"),
            ("Maintenance", "Maintenance"),
            ("Retired", "Retired"),
        ],
        validators=[DataRequired()],
    )


class RentalForm(FlaskForm):
    customer_id = SelectField("Customer", coerce=int, validators=[DataRequired()])
    copy_id = SelectField("Physical copy", coerce=int, validators=[DataRequired()])
    due_date = DateField(
        "Due date",
        format="%Y-%m-%d",
        validators=[DataRequired(), due_date_not_past],
        render_kw={"type": "date"},
    )
    rental_fee = DecimalField(
        "Rental fee (₹)",
        places=2,
        validators=[DataRequired(), NumberRange(min=0.01, max=999999.99)],
        render_kw={"step": "0.01", "min": "0.01"},
    )


class GenreForm(FlaskForm):
    genre_name = StringField(
        "Genre name",
        filters=[_strip],
        validators=[
            DataRequired(),
            Length(min=2, max=60),
            Regexp(r"^[A-Za-z0-9][A-Za-z0-9 &+\-]{1,59}$", message="Use letters, numbers and simple punctuation."),
        ],
    )


class PlatformForm(FlaskForm):
    platform_name = StringField(
        "Platform name",
        filters=[_strip],
        validators=[
            DataRequired(),
            Length(min=2, max=60),
            Regexp(r"^[A-Za-z0-9][A-Za-z0-9 &+\-]{1,59}$", message="Use letters, numbers and simple punctuation."),
        ],
    )


class DeleteForm(FlaskForm):
    """Empty form. Its only job is the CSRF token on delete buttons."""
