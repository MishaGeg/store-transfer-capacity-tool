from getpass import getpass

import click
from flask import Blueprint, current_app, render_template, request, session
from flask_login import login_user, logout_user
from sqlalchemy.exc import SQLAlchemyError

from catalog import BRAND_SCOPES
from extensions import limiter
from models import User, db
from permissions import MANAGEMENT_ROLES

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET"])
def login_page():
    return render_template("login.html")


@auth_bp.route("/login", methods=["POST"])
@limiter.limit("10 per minute")
def login():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return {"error": "JSON body must be an object"}, 400

    username = data.get("username")
    password = data.get("password")

    if not isinstance(username, str) or not isinstance(password, str):
        return {"error": "Username and password must be strings"}, 400

    if not username or not password:
        return {"error": "Username and password are required"}, 400
    if len(username) > 120:
        return {"error": "Username cannot exceed 120 characters"}, 400

    user = db.session.execute(
        db.select(User).where(User.username == username)
    ).scalar_one_or_none()


    if user is None or not user.check_password(password):
        return {"error": "Invalid username or password"}, 401

    login_user(user)
    session["password_fingerprint"] = user.password_fingerprint()
    session.permanent = True

    if user.role in MANAGEMENT_ROLES:
        next_page = "/transfers-page"
    else:
        next_page = "/public-transfers"

    return {"message": "Login successful", "next_page": next_page}, 200


@auth_bp.route("/logout", methods=["POST"])
def logout():
    logout_user()
    session.pop("password_fingerprint", None)
    return {"message": "Logout successful"}, 200


def prompt_password():
    password = getpass("Password: ", echo_char="*")
    if not password:
        raise click.ClickException("Password cannot be empty.")

    confirmation = getpass("Repeat for confirmation: ", echo_char="*")
    if password != confirmation:
        raise click.ClickException("Passwords do not match.")

    return password


@auth_bp.cli.command("create-user")
@click.argument("username")
@click.option(
    "--role",
    required=True,
    type=click.Choice(["admin", "supply_chain", "store_manager"]),
)
@click.option("--brand-scope", type=click.Choice(sorted(BRAND_SCOPES)))
def create_user(username, role, brand_scope):
    username = username.strip()

    if brand_scope and role != "supply_chain":
        raise click.ClickException("Only supply_chain accounts can have a brand scope.")

    if not username or len(username) > 120:
        raise click.ClickException("Username must contain 1–120 characters.")

    existing_user = User.query.filter_by(username=username).first()

    if existing_user:
        raise click.ClickException("Username already exists.")

    password = prompt_password()
    user = User(username=username, role=role, brand_scope=brand_scope)
    user.set_password(password)
    db.session.add(user)

    try:
        db.session.commit()
    except SQLAlchemyError:
        current_app.logger.exception("Could not save the account")
        db.session.rollback()
        raise click.ClickException("Could not save the account.") from None

    click.echo(f"Created user: {username}, role: {role}")


@auth_bp.cli.command("reset-password")
@click.argument("username")
def reset_password(username):
    user = User.query.filter_by(username=username.strip()).first()

    if user is None:
        raise click.ClickException("Username does not exist.")

    password = prompt_password()
    user.set_password(password)

    try:
        db.session.commit()
    except SQLAlchemyError:
        current_app.logger.exception("Could not reset the password")
        db.session.rollback()
        raise click.ClickException("Could not reset the password.") from None

    click.echo(f"Updated password for: {user.username}")


@auth_bp.cli.command("set-brand-scope")
@click.argument("username")
@click.argument("brand_scope", type=click.Choice([*sorted(BRAND_SCOPES), "ALL"]))
def set_brand_scope(username, brand_scope):
    user = User.query.filter_by(username=username.strip()).first()

    if user is None:
        raise click.ClickException("Username does not exist.")
    if brand_scope != "ALL" and user.role != "supply_chain":
        raise click.ClickException("Only supply_chain accounts can have a brand scope.")

    user.brand_scope = None if brand_scope == "ALL" else brand_scope

    try:
        db.session.commit()
    except SQLAlchemyError:
        current_app.logger.exception("Could not save the brand scope")
        db.session.rollback()
        raise click.ClickException("Could not save the brand scope.") from None

    click.echo(f"Brand scope for {user.username}: {brand_scope}")
