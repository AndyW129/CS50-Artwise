from dataclasses import fields
import re
from contextlib import contextmanager, suppress
from datetime import datetime
from itertools import chain
from pathlib import Path
from random import sample
from secrets import compare_digest, randbits, token_urlsafe
from string import capwords
from unicodedata import combining, normalize
from urllib.parse import urlsplit

from cachelib.file import FileSystemCache
from cs50 import SQL
from flask import Flask, abort, flash, jsonify, redirect, render_template, request, session, url_for
from flask_session import Session
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.security import check_password_hash, generate_password_hash

from helpers import (
    LOCATION_QUERY_LIMIT,
    LocationServiceError,
    login_required,
    parse_coordinates,
    search_locations,
    validate_location,
    validate_username,
)

# Configure application
app = Flask(__name__)
project_dir = Path(app.root_path)

# Maximum number of fields that can be sent in a single form submission; based on how set creation is implemented this allows a maximum of 200 flashcards per a set
app.config["MAX_FORM_PARTS"] = 2003

# Configure session to use filesystem (instead of signed cookies)
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_TYPE"] = "cachelib"
app.config["SESSION_CACHELIB"] = FileSystemCache(str(project_dir / "flask_session"))
Session(app)

# Configure CS50 Library to use SQLite database
database_path = project_dir / "database.db"
db = SQL(f"sqlite:///{database_path}")

# Standardized constants for flashcard fields and limits
FLASHCARD_FIELDS = { # Internal field names and corresponding labels
    "image": "Image",
    "work_name": "Name of work",
    "type": "Type",
    "date": "Date",
    "artist": "Artist",
    "culture": "Culture",
    "material": "Material",
    "location": "Location",
    "text": "Additional Information",
}

# Constant limits for flashcard set creation and matching quiz
CARD_DETAILS = ("type", "date", "artist", "culture", "material", "text") # Details that a card can have
SET_UPLOAD_LIMIT = 32 * 1024 * 1024 # Upload limit for a flashcard set (32 MB)
ADMIN_SET_UPLOAD_LIMIT = 1024 * 1024 * 1024 # Admin upload limit for a flashcard set (1 GB)
SET_TITLE_LIMIT = 75 # Maximum length for a flashcard set title (in characters)
SET_DESCRIPTION_LIMIT = 500 # Maximum length for a flashcard set description (in characters)
EMAIL_REGEX = r"(^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$)" # Email regex from https://emailregex.com/
MIN_CARDS_PER_SET = 1 # Minimum number of cards required to create a set
MIN_CARDS_FOR_MATCHING = 2 # Minimum number of cards required to play the matching quiz
MAX_CARDS_FOR_MATCHING = 10 # Maximum number of cards thatis  can be used in the matching quiz

SUGGESTION_QUERY_LIMIT = 100 # Maximum number of characters for an artist, culture, or material query

# Ensure responses aren't cached
@app.after_request
def after_request(response):
    if request.endpoint == "static" and response.status_code in (200, 304):
        response.headers["Cache-Control"] = "private, max-age=3600"
        return response

    if request.endpoint == "card_image" and response.status_code == 200:
        response.headers["Cache-Control"] = "private, no-cache"
        response.add_etag()
        return response.make_conditional(request)

    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Expires"] = 0
    response.headers["Pragma"] = "no-cache"
    return response

# Provides username for layout.html; called when render_template is called, so it can be used in any template
@app.context_processor
def navbar_context():
    user_id = session.get("user_id")
    if user_id is None:
        return {}

    users = db.execute("SELECT username FROM users WHERE id = ?", user_id)
    return {"navbar_username": users[0]["username"] if users else None}


# Format a timestamp; used on profile pages
@app.template_filter("format_timestamp")
def format_timestamp(timestamp):
    dt = datetime.fromisoformat(timestamp)
    return dt.strftime("%B %d, %Y")


# Artwork types are stored in lowercase in the database, these types are normalized to title case for the front end.
@app.template_filter("format_artwork_type")
def format_artwork_type(value):
    return capwords(value or "")


# Returns public flashcard sets, optionally filtered by owner or "official" status.
# Query written by GPT-6.2 and modified to include the set's card count and user's public set count
def public_gallery_sets(*, official=None, user_id=None):
    return db.execute(
        """
        SELECT s.id, s.title, s.description, s.visibility,
            u.username AS author,
            COUNT(*) OVER() AS set_count,
            (SELECT COUNT(*) FROM flashcards WHERE set_id = s.id) AS card_count,
            first_image.id AS image_card_id,
            first_image.work_name AS image_work_name,
            first_image.image_url,
            first_image.image_file IS NOT NULL AS has_upload
        FROM flashcard_sets AS s
        JOIN users AS u ON u.id = s.user_id
        LEFT JOIN flashcards AS first_image ON first_image.id = (
            SELECT id FROM flashcards
            WHERE set_id = s.id AND (image_file IS NOT NULL OR image_url != '')
            ORDER BY position
            LIMIT 1
        )
        WHERE s.visibility = 'public'
            AND (:official IS NULL OR (u.username = :official_username) = :official)
            AND (:user_id IS NULL OR s.user_id = :user_id)
        ORDER BY s.id DESC
        """,
        official=official, official_username="Artwise", user_id=user_id,
    )


# Takes a set_id and returns the set information if the set is public or belongs to the user
def visible_set(set_id):
    sets = db.execute(
        """
        SELECT title, description, visibility
        FROM flashcard_sets
        WHERE id = ? AND (visibility = 'public' OR user_id = ?)
        """,
        set_id, session.get("user_id"),
    )
    if sets:
        return sets[0]
    return None


# Get the flashcards from a set, ordered by position. Returns a list of dictionaries with each card's details
def set_cards(set_id):
    return db.execute(
        """
        SELECT id, work_name, type, date, artist, culture, material, latitude, longitude,
               text, image_url, image_file IS NOT NULL AS has_upload
        FROM flashcards
        WHERE set_id = ?
        ORDER BY position
        """,
        set_id,
    )


# Rollback the transaction if an exception is raised, otherwise commit it; generated by GPT-6.2 to help with databse integrity
@contextmanager
def write_transaction():
    # CS50 tracks autocommit on the instance, so each transaction uses a dedicated instance.
    db = SQL(f"sqlite:///{database_path}")
    db.execute("BEGIN IMMEDIATE")
    try:
        yield db
        db.execute("COMMIT")
    except Exception:
        # CS50 closes the connection itself on some database errors.
        with suppress(RuntimeError):
            db.execute("ROLLBACK")
        raise


# Create the set and all its cards in one SQL transaction and return the set ID.
def save_flashcard_set(user_id, title, description, visibility, cards):
    with write_transaction() as db:
        # Add set information to database
        # Passes free-form text as UTF-8 bytes to preserve colons in text and URLs. Fix implemented by GPT-6.2
        set_id = db.execute(
            """
            INSERT INTO flashcard_sets (user_id, title, description, visibility)
            VALUES (?, CAST(? AS TEXT), CAST(? AS TEXT), ?)
            """,
            user_id, title.encode(), description.encode(), visibility,
        )

        # Add flashcards to the database; enumerate increments position without needing a helper variable
        for position, card in enumerate(cards, start=1):
            # Store artwork types in lowercase. The server formats them in title case for display.
            card["type"] = card["type"].lower()

            # Convert strings to bytes as a CS50 workaround for colons in text and URLs (see DESIGN.md). Fix implemented by GPT-6.2
            values = {
                key: value.encode() if isinstance(value, str) else value
                for key, value in card.items()
            }

            # The colons in the SQL query are named placeholders (equivalent to the positional ? placeholders)
            # CAST converts the bytes back to free-form text
            db.execute(
                """
                INSERT INTO flashcards (
                    set_id, position, work_name, type, date, artist, culture, material,
                    latitude, longitude, text, image_url, image_file, image_mime
                ) VALUES (
                    :set_id, :position, CAST(:work_name AS TEXT), CAST(:type AS TEXT),
                    CAST(:date AS TEXT), CAST(:artist AS TEXT), CAST(:culture AS TEXT),
                    CAST(:material AS TEXT), :latitude, :longitude, CAST(:text AS TEXT),
                    CAST(:image_url AS TEXT), :image_file, CAST(:image_mime AS TEXT)
                )
                """,
                set_id=set_id, position=position, **values,
            )
    # Return the id of the newly created set so the user can be redirected to it
    return set_id


# Decides which fields to show on one side of a flashcard
# params is a MultiDict of the user's selections
def selected_flashcard_fields(params, side, defaults=()):
    # Put all the selected fields for side in a non-duplicate set. If the user didn't select any fields, use the defaults instead.
    selected = set(params.getlist(side) if side in params else defaults)

    # Filter the selected fields through the valid flashcard fields (serverside validation in action!)
    return [field for field in FLASHCARD_FIELDS if field in selected]


# Takes a card (in dictionary form) and returns the value for a given field, formatted for display (including images)
def flashcard_field_value(card, set_id, field):
    if field == "image":
        if card["has_upload"]:
            # Return the URL for the image endpoint, which serves the uploaded image file
            return url_for("card_image", set_id=set_id, card_id=card["id"])
        return (card["image_url"] or "").strip()
    if field == "location":
        latitude, longitude = card["latitude"], card["longitude"]
        if latitude is None or longitude is None:
            return ""
        return f"{latitude}, {longitude}"

    # If not image or location return the string with whitespace stripped
    value = (card[field] or "").strip()
    
    # If field is type then normalize it before returning value
    if field == "type":
        return format_artwork_type(value)
    else:
        return value


# Filter only the cards that have a value for every field selected on the front and back, used in flashcard mode. Generated by GPT-6.2
def matching_flashcards(cards, set_id, front_fields, back_fields):
    # Combines front and back and removes duplicates
    required_fields = set(front_fields) | set(back_fields)
    for card in cards:
        values = {field: flashcard_field_value(card, set_id, field) for field in required_fields}
        # Make sure all fields have a "truthy" value
        if all(values.values()):
            # Hands back one eligible card at a time which can be caught with list()
            yield values


# Homepage, pass in official sets for first time users to see
@app.route("/")
def index():
    return render_template("index.html", sets=public_gallery_sets(official=True))


# Community gallery, pass in all public sets for users to browse
@app.route("/community")
def community_sets():
    return render_template("community.html", sets=public_gallery_sets(official=False))


# Register a user, adapted from CS50 Finance
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        # If user is already logged in, redirect to index
        if session.get("user_id") is not None:
            return redirect(url_for("index"))

        # Otherwise serve register page
        return render_template("account/register.html")

    # Get field details
    username = request.form.get("username", "").strip()
    email = request.form.get("email", "").strip()
    password = request.form.get("password", "")

    # Validate all fields; error messages are passed to template for display
    if not username:
        error = "Enter a username."
    elif not validate_username(username):
        error = "Use 1–16 characters for your username, with only letters, numbers, and underscores."
    elif not re.fullmatch(EMAIL_REGEX, email):
        error = "Enter a valid email address."
    elif not password:
        error = "Enter a password."
    else:
        # Validation passed; hash the password and add the user to the database
        password_hash = generate_password_hash(password)
        # Avoid reusing a deleted account's ID while keeping IDs safe for JavaScript.
        new_user_id = (1 << 52) + randbits(52)
        try:
            user_id = db.execute(
                "INSERT INTO users (id, username, email, hash) VALUES (?, ?, ?, ?)",
                new_user_id, username, email, password_hash,
            )
        except ValueError:
            # ValueError means INSERT failed UNIQUE constraint
            error = "That username or email is already registered."
        else:
            # Try block finished without raising exception; log the user in and redirect to index
            session.clear()
            session["user_id"] = user_id
            # Regenerate the session ID to prevent session fixation attacks (security advice from GPT-6.2)
            app.session_interface.regenerate(session)
            return redirect(url_for("index"))

    # Registration failed; return to registration page with error message and pre-filled fields
    return render_template("account/register.html", error=error, username=username, email=email), 400


# Log a user in with their username or email, adapted from CS50 Finance
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        # If user is already logged in, redirect to index
        if session.get("user_id") is not None:
            return redirect(url_for("index"))

        # Otherwise serve login page
        return render_template("account/login.html")

    # Get field details
    identifier = request.form.get("identifier", "").strip()
    password = request.form.get("password", "")

    # Validate fields
    if not identifier:
        error = "Enter your username or email."
    elif not password:
        error = "Enter your password."
    else:
        # Check if the user exists and the password is correct
        rows = db.execute(
            "SELECT id, hash FROM users WHERE username = ? OR email = ?",
            identifier,
            identifier,
        )

        # Validate password
        if len(rows) == 1 and check_password_hash(rows[0]["hash"], password):
            # Log user in
            session.clear()
            session["user_id"] = rows[0]["id"]
            app.session_interface.regenerate(session)
            return redirect(url_for("index"))

        # No matching credentials
        error = "The username, email, or password is incorrect."

    # Login failed; return to login page with error message and pre-filled identifier (this refresh will reset password field)
    return render_template("account/login.html", error=error, identifier=identifier), 403


# From CS50 Finance distribution code
@app.post("/logout")
def logout():
    if session.get("user_id") is not None:
        session.clear()
    return redirect(url_for("index"))


# Fetches a logged-in user's profile
@app.route("/my-profile")
@login_required
def my_profile():
    # Get username from database to redirect to the user's profile page (which takes in usernames not user ids)
    username = db.execute("SELECT username FROM users WHERE id = ?", session["user_id"])[0]["username"]
    return redirect(url_for("user_profile", username=username))


# Update a logged-in user's email address
def update_account_email(user_id):
    # Get new email and validate
    email = request.form.get("email", "").strip()
    if not re.fullmatch(EMAIL_REGEX, email):
        return "Enter a valid email address."

    # Update email in database
    try:
        updated = db.execute("UPDATE users SET email = ? WHERE id = ?", email, user_id)
    except ValueError:
        return "That email is already registered."

    if not updated:
        return "Could not update your email address."
    return None


# Update a logged-in user's password
def update_account_password(user_id):
    # Get current and new password and validate
    current_password = request.form.get("current_password", "")
    new_password = request.form.get("new_password", "")
    if not current_password:
        return "Enter your current password."
    if not new_password:
        return "Enter a new password."

    users = db.execute("SELECT hash FROM users WHERE id = ?", user_id)
    if not users or not check_password_hash(users[0]["hash"], current_password):
        return "Your current password is incorrect."
    if new_password == current_password:
        return "Choose a password different from your current password."

    # Update password
    updated = db.execute(
        "UPDATE users SET hash = ? WHERE id = ? AND hash = ?",
        generate_password_hash(new_password), user_id, users[0]["hash"],
    )
    if not updated:
        return "Your password has changed. Try again with your current password."
    return None


# Permanently delete a user's account and associated flashcards
def delete_account(user_id):
    confirm_message = request.form.get("confirm_message", "")
    password = request.form.get("password", "")
    users = db.execute("SELECT username, hash FROM users WHERE id = ?", user_id)

    # Make sure user entered confirmation phrase
    if not users or confirm_message != f"delete {users[0]['username']}":
        return "Enter the exact confirmation phrase to delete your account."

    # Make sure user entered current password
    user = users[0]
    if not password:
        return "Enter your password to delete your account."
    if not check_password_hash(user["hash"], password):
        return "Deletion failed. Your password is incorrect."

    # Delete the user from the database, which cascades to their sets, flashcards, and roles
    try:
        # SQLite cascades this deletion to the account's sets, flashcards, and roles.
        deleted = db.execute(
            "DELETE FROM users WHERE id = ? AND username COLLATE BINARY = ? AND hash = ?",
            user_id, user["username"], user["hash"],
        )
    except (RuntimeError, ValueError):
        app.logger.exception("Could not delete account")
        return "Could not delete your account. Please try again."

    if not deleted:
        # Edge case where user changed password while on confirmation screen
        return "Your account details changed. Please try again."
    return None


# Endpoint which both serves the account.html page and handles account actions
@app.route("/account", methods=["GET", "POST"])
@login_required
def account_settings():
    user_id = session["user_id"]
    if request.method == "POST":
        # Validate CSRF token to prevent cross-site request forgery attacks
        token = session.get("account_csrf_token")
        submitted_token = request.form.get("csrf_token", "")
        action = request.form.get("q")

        if not token or not compare_digest(token.encode(), submitted_token.encode()):
            flash("Your account form expired. Please try again.", "warning")

        # Account actions
        elif action == "change_email":
            error = update_account_email(user_id)
            if error:
                flash(error, "account_email_error")
            else:
                flash("Email updated!", "success")
        elif action == "change_password":
            error = update_account_password(user_id)
            if error:
                flash(error, "account_password_error")
            else:
                # Log user out
                session.clear()
                flash("Password updated! Please log back in.", "success")
                app.session_interface.regenerate(session)
                return redirect(url_for("login"), code=303)
        elif action == "delete_account":
            error = delete_account(user_id)
            if error:
                flash(error, "warning")
            else:
                # Log user out
                session.clear()
                app.session_interface.regenerate(session)
                return redirect(url_for("index"), code=303)
        else:
            flash("This account action is unavailable.", "warning")

        return redirect(url_for("account_settings"), code=303)

    # Fetch user data
    users = db.execute("SELECT username, email, created_at FROM users WHERE id = ?", user_id)
    if not users:
        session.clear()
        return redirect(url_for("login"))

    if "account_csrf_token" not in session:
        session["account_csrf_token"] = token_urlsafe(32)
    return render_template("account/account.html", user=users[0], csrf_token=session["account_csrf_token"])


# Fetches a user's profile by username, including their public flashcard sets and any special roles they may have
@app.route("/users/<username>")
def user_profile(username):
    # Get user info from database
    user = db.execute("SELECT id, username, created_at FROM users WHERE username = ?", username)
    
    # User does not exist, serve 404 page
    if not user:
        abort(404, description="User not found.")
    user_id = user[0]["id"]

    # Get the user's public sets
    sets = public_gallery_sets(user_id=user_id)

    # Check if user has a special role (e.g. Admin)
    roles = db.execute("SELECT role FROM special_roles WHERE user_id = ?", user_id)
    if roles:
        role = roles[0]["role"]
    else:
        role = None

    # Load profile page
    return render_template("user_profile.html", user=user[0], sets=sets, role=role)


# Displays the user's flashcard sets
@app.route("/my-sets")
@login_required
def my_sets():
    # Fetch the user's flashcard sets (uses a separate query from public_gallery_sets to include the user's private sets)
    sets = db.execute(
        """
        SELECT s.id, s.title, s.description, s.visibility,
            (SELECT COUNT(*) FROM flashcards WHERE set_id = s.id) AS card_count,
            first_image.id AS image_card_id,
            first_image.work_name AS image_work_name,
            first_image.image_url,
            first_image.image_file IS NOT NULL AS has_upload
        FROM flashcard_sets AS s
        LEFT JOIN flashcards AS first_image ON first_image.id = (
            SELECT id
            FROM flashcards
            WHERE set_id = s.id AND (image_file IS NOT NULL OR image_url != '')
            ORDER BY position
            LIMIT 1
        )
        WHERE s.user_id = ?
        ORDER BY s.id DESC
        """,
        session["user_id"],
    )
    return render_template("flashcards/my_sets.html", sets=sets)


# Everything set creation (handles both GET and POST requests); created with a lot of help from ChatGPT (for serverside validation, error handling, and image handling)
@app.route("/create-set", methods=["GET", "POST"])
@login_required
def create_set():
    # Give admins a higher upload limit than regular users
    admin = db.execute(
        "SELECT 1 FROM special_roles WHERE user_id = ? AND role = ? COLLATE NOCASE",
        session["user_id"], "admin",
    )
    upload_limit = ADMIN_SET_UPLOAD_LIMIT if admin else SET_UPLOAD_LIMIT

    if request.method == "GET":
        # The number of fields is limited by MAX_FORM_PARTS to prevent abuse of the server.
        max_parts = request.max_form_parts

        # The editor submits three set fields and ten multipart fields per card.
        import_config = {
            "maxCards": (max_parts - 3) // 10 if max_parts is not None else None,
            "maxBytes": upload_limit,
            "maxFieldBytes": request.max_form_memory_size,
            "imagePath": url_for("card_image", set_id=0, card_id=0),
        }

        return render_template(
            "flashcards/create_set.html", location_query_limit=LOCATION_QUERY_LIMIT, import_config=import_config,
            title_limit=SET_TITLE_LIMIT, description_limit=SET_DESCRIPTION_LIMIT,
            suggestion_query_limit=SUGGESTION_QUERY_LIMIT,
        )

    # Cap upload size
    request.max_content_length = upload_limit
    try:
        form = request.form
    except RequestEntityTooLarge:
        return jsonify(error="The set exceeds the upload limit."), 413

    # Validate set title
    title = form.get("title", "").strip()
    if not title:
        return jsonify(error="Enter a set title.", field="title"), 400
    if len(title) > SET_TITLE_LIMIT:
        return jsonify(error=f"Use {SET_TITLE_LIMIT} characters or fewer for the set title.", field="title"), 400

    # Normalize set description and validate
    description = form.get("description", "").replace("\r\n", "\n").replace("\r", "\n")
    if len(description) > SET_DESCRIPTION_LIMIT:
        return jsonify(
            error=f"Use {SET_DESCRIPTION_LIMIT} characters or fewer for the set description.",
            field="description",
        ), 400

    # Validate set visibility
    visibility = form.get("visibility")
    if visibility not in {"private", "public"}:
        return jsonify(error="Choose Public or Private for the set visibility."), 400

    # Collect unique card prefixes like "cards[1]" from form and upload field names. 
    card_prefixes = dict.fromkeys(
        match[1]
        for key in chain(form, request.files)
        if (match := re.fullmatch(r"(cards\[[0-9]+\])\[[a-z_]+\]", key))
    )
    if len(card_prefixes) < MIN_CARDS_PER_SET:
        return jsonify(error=f"A set must contain at least {MIN_CARDS_PER_SET} cards."), 400

    # List that will store card dictionaries
    cards = []

    # Iterate through each card and validate its fields, location, and image.
    for prefix in card_prefixes:
        # Validate name
        work_name = form.get(f"{prefix}[work_name]", "").strip()
        if not work_name:
            return jsonify(error="Enter the name of the work.", field=f"{prefix}[work_name]"), 400
        
        # Collect every field listed in CARD_DETAILS
        details = {
            name: form.get(f"{prefix}[{name}]", "").strip()
            for name in CARD_DETAILS
        }

        # Validate location
        location = form.get(f"{prefix}[location]", "").strip()
        try:
            latitude, longitude = validate_location(location) if location else (None, None)
        except ValueError as error:
            # Improper location sent through
            return jsonify(error=str(error), field=f"{prefix}[location]"), 400

        # Validate image input (either a link or an uploaded file)
        image_url = None
        image_file = None
        image_mime = None
        image_source = form.get(f"{prefix}[image_source]", "file")

        # Validate image URL
        if image_source == "link":
            image_url = form.get(f"{prefix}[image_url]", "").strip() or None
            if image_url:
                try:
                    url = urlsplit(image_url)
                    valid_url = url.scheme in {"http", "https"} and url.hostname
                except ValueError:
                    valid_url = False
                if not valid_url:
                    return jsonify(error="Enter a valid HTTP or HTTPS image link.",
                                   field=f"{prefix}[image_url]"), 400

        # Validate uploaded image
        elif image_source == "file":
            upload = request.files.get(f"{prefix}[image_file]")
            if upload:
                if upload.mimetype.startswith("image/"):
                    image_file, image_mime = upload.read(), upload.mimetype
                if not image_file:
                    return jsonify(error="Choose a nonempty image file.", field=f"{prefix}[image_file]"), 400
        else:
            return jsonify(error="Choose an image file or an image link."), 400

        # Make sure at least one detail is provided for the card
        if not (any(details.values()) or location or image_url or image_file):
            return jsonify(error="Add at least one detail for this work.", field=f"{prefix}[date]"), 400

        # Update the card details with the other validated information
        details.update(
            work_name=work_name, latitude=latitude, longitude=longitude, image_url=image_url,
            image_file=image_file, image_mime=image_mime,
        )

        # Add to list
        cards.append(details)

    try:
        # Try to save to database
        set_id = save_flashcard_set(session["user_id"], title, description.strip(), visibility, cards)
    except (OSError, RuntimeError, ValueError):
        app.logger.exception("Could not save flashcard set")
        return jsonify(error="Could not create the set. Try again."), 500

    # Redirect to the newly created set
    return jsonify(redirect=url_for("view_set", set_id=set_id)), 201


# Update the visibility of an existing flashcard set
@app.post("/update-set-privacy")
@login_required
def update_set_privacy():
    # Get set_id and validate its a positive integer
    set_id = request.form.get("set_id", type=int)
    if set_id is None or set_id <= 0:
        abort(400, description="Invalid set ID.")

    # Get visibility and validate it
    visibility = request.form.get("visibility")
    if visibility not in {"private", "public"}:
        abort(400, description="Invalid visibility value.")

    # Update visibility with SQL validation to make sure user actually has access to that set
    updated = db.execute(
        "UPDATE flashcard_sets SET visibility = ? WHERE id = ? AND user_id = ?",
        visibility, set_id, session["user_id"],
    )

    if not updated:
        abort(404, description="Set not found.")

    return redirect(url_for("my_sets"), code=303)


@app.route("/delete-set", methods=["POST"])
def delete_set():
    # Get set_id and validate its a positive integer
    set_id = request.form.get("set_id", type=int)
    if set_id is None or set_id <= 0:
        abort(400, description="Invalid set ID.")

    # Make sure the set exists and belongs to the user before attempting deletion
    rows = db.execute(
        "SELECT id FROM flashcard_sets WHERE id = ? AND user_id = ?",
        set_id, session.get("user_id"),
    )
    if not rows:
        return jsonify(error="Set not found or you do not have permission to delete it."), 404

    # Delete the set and its associated flashcards in a single transaction to maintain database integrity.
    try:
        with write_transaction() as trans_db:
            # Remove flashcards
            trans_db.execute("DELETE FROM flashcards WHERE set_id = ?", set_id)
            # Remove set
            trans_db.execute("DELETE FROM flashcard_sets WHERE id = ?", set_id)
    except (OSError, RuntimeError):
        app.logger.exception("Could not delete flashcard set")
        return jsonify(error="Could not delete the set. Try again."), 500

    flash("Set deleted.", "success")
    return redirect(url_for("my_sets"), code=303)


# Able to be called by both view_set and flashcards
def render_set_page(
    set_id, flashcard_set, cards, *, front_fields=("image",), back_fields=("work_name",), setup_warning=None,
):
    # Bundle cards to be served to client (used in set export)
    card_export = [
        {
            "work_name": card["work_name"],
            **{field: card[field] for field in CARD_DETAILS},
            "latitude": card["latitude"],
            "longitude": card["longitude"],
            "image_url": f"local://{set_id}/{card['id']}" if card["has_upload"] else card["image_url"],
        }
        for card in cards
    ]

    return render_template(
        "flashcards/view_set.html", flashcard_set=flashcard_set, set_id=set_id, cards=cards,
        flashcard_fields=FLASHCARD_FIELDS, front_fields=front_fields, back_fields=back_fields,
        setup_warning=setup_warning, card_export=card_export,
    )


# View a flashcard set, including its details and all its flashcards
@app.get("/sets/<int:set_id>")
def view_set(set_id):
    # Make sure user can view the set
    flashcard_set = visible_set(set_id)
    if not flashcard_set:
        abort(404)

    # Render the set page with the set's details and its flashcards
    return render_set_page(set_id, flashcard_set, set_cards(set_id))


# Flashcard mode, which shows one card at a time and allows the user to flip it over
@app.get("/sets/<int:set_id>/flashcards")
def flashcards(set_id):
    # Make sure user can view the set
    flashcard_set = visible_set(set_id)
    if not flashcard_set:
        abort(404)

    # Extract front and back fields from query string
    if "front" in request.args or "back" in request.args:
        front_fields = selected_flashcard_fields(request.args, "front")
        back_fields = selected_flashcard_fields(request.args, "back")
    else:
        # Default values for the front and back of the flashcards if no fields are selected
        front_fields, back_fields = ("image",), ("work_name",)
    
    all_cards = set_cards(set_id)
    cards = []
    setup_warning = None

    # Filter the cards to only include those that have values for all selected fields on both sides. If no cards match, return an error message.
    if not front_fields or not back_fields:
        setup_warning = "Choose at least one field for each side."
    else:
        cards = list(matching_flashcards(all_cards, set_id, front_fields, back_fields))
        if not cards:
            setup_warning = "No cards have all the selected fields. Change your selections and try again."

    # Return to the set page w/ dialogue open and display error
    if setup_warning:
        return render_set_page(
            set_id, flashcard_set, all_cards, front_fields=front_fields, back_fields=back_fields,
            setup_warning=setup_warning,
        ), 400

    # Alert that some cards were skipped due to missing fields, if applicable
    skipped = len(all_cards) - len(cards)
    if skipped:
        subject = "1 card was" if skipped == 1 else f"{skipped} cards were"
        flash(f"{subject} skipped because of missing selected fields.", "warning")

    # Render the flashcards page with the filtered cards and the selected fields for both sides
    return render_template(
        "flashcards/flashcards.html", flashcard_set=flashcard_set, set_id=set_id, cards=cards,
        flashcard_fields=FLASHCARD_FIELDS, front_fields=front_fields, back_fields=back_fields,
    )


# Map quiz
@app.get("/sets/<int:set_id>/map")
def map(set_id):
    # Make sure user can view the set
    flashcard_set = visible_set(set_id)
    if not flashcard_set:
        abort(404)

    # Fetch all cards in the set that have valid coordinates and a name
    cards = db.execute(
        """
        SELECT id, work_name, latitude, longitude,
               image_url, image_file IS NOT NULL AS has_upload
        FROM flashcards
        WHERE set_id = ?
          AND latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180
        ORDER BY position
        """,
        set_id,
    )

    # Assemble a list of card dictonaries which can be easily processed by the js
    map_cards = []
    for card in cards:
        name = card["work_name"]
        if not isinstance(name, str) or not name.strip():
            continue
        map_cards.append({
            "id": card["id"],
            "work_name": name.strip(),
            "latitude": card["latitude"],
            "longitude": card["longitude"],
            "image": flashcard_field_value(card, set_id, "image") or None,
        })

    # No cards are legible for map quiz
    if not map_cards:
        flash("The map quiz needs at least one artwork with a name and valid coordinates.", "warning")
        return redirect(url_for("view_set", set_id=set_id), code=303)

    # Render map quiz page with filtered cards
    return render_template("flashcards/map.html", flashcard_set=flashcard_set, map_cards=map_cards, set_id=set_id)


# Match quiz
@app.get("/sets/<int:set_id>/match")
def match(set_id):
    # Make sure user can view the set
    flashcard_set = visible_set(set_id)
    if not flashcard_set:
        abort(404)

    # Fetch all cards in the set that have both a name and an image
    pairs = list(matching_flashcards(set_cards(set_id), set_id, ("image",), ("work_name",)))

    # Make sure there are at least 2 valid cards
    if len(pairs) < MIN_CARDS_FOR_MATCHING:
        flash("Matching needs at least two artworks with both a name and an image.", "warning")
        return redirect(url_for("view_set", set_id=set_id), code=303)


    # If there are more than MAX_CARDS_FOR_MATCHING valid cards, randomly sample a subset
    resample_on_replay = len(pairs) > MAX_CARDS_FOR_MATCHING
    if resample_on_replay:
        pairs = sample(pairs, MAX_CARDS_FOR_MATCHING)

    # Render match quiz page with filtered pairs
    return render_template(
        "flashcards/match.html", flashcard_set=flashcard_set, set_id=set_id, pairs=pairs,
        resample_on_replay=resample_on_replay,
    )


# Endpoint to serve uploaded images for flashcards.
@app.get("/sets/<int:set_id>/cards/<int:card_id>/image")
def card_image(set_id, card_id):
    if not visible_set(set_id):
        abort(404)
    rows = db.execute(
        "SELECT image_file, image_mime FROM flashcards WHERE id = ? AND set_id = ? AND image_file IS NOT NULL",
        card_id, set_id,
    )

    # Image does not exist
    if not rows:
        abort(404)

    # Return custom response with the image; code generated by GPT-6.2
    return app.response_class(
        rows[0]["image_file"],
        mimetype=rows[0]["image_mime"],
        headers={"X-Content-Type-Options": "nosniff", "Content-Security-Policy": "default-src 'none'; sandbox"},
    )


# Fetches location suggestions from the location service, used for autocomplete in the set creation form
@app.get("/locations/suggestions")
@login_required
def location_suggestions():
    query = request.args.get("q", "").strip()

    # Make sure query is between 3 and LOCATION_QUERY_LIMIT characters long
    if not 3 <= len(query) <= LOCATION_QUERY_LIMIT:
        return jsonify([])

    # Try to return results but return empty list if the query is invalid or the location service is down
    try:
        if parse_coordinates(query) is not None:
            return jsonify([])
        return jsonify(search_locations(query))
    except ValueError:
        return jsonify([])
    except LocationServiceError as error:
        return jsonify(error=str(error)), 503


# SQLite's built-in case folding only covers ASCII. Store a normalized key for matching.
def suggestion_search_key(text):
    text = normalize("NFKD", text.casefold().replace("’", "'"))
    return "".join(character for character in text if not combining(character))


@app.get("/materials/suggestions")
@login_required
def material_suggestions():
    return field_suggestions("materials", "material")


@app.get("/artists/suggestions")
@login_required
def artist_suggestions():
    return field_suggestions("artists", "artist")


@app.get("/culture/suggestions")
@login_required
def culture_suggestions():
    return field_suggestions("culture", "culture")


# Fetch a suggestion list form the database for a given table and column
def field_suggestions(table, column):
    # User supplied query
    query = request.args.get("q", "").strip()

    # Validate query 
    if not 1 <= len(query) <= SUGGESTION_QUERY_LIMIT:
        return jsonify([])

    # Normalize key for searching database; the database has a normalized key accompanying formatted values
    key = suggestion_search_key(query)
    if not key:
        return jsonify([])

    # Routes supply the table and column names. Match the query literally and rank prefixes first.
    rows = db.execute(
        f"""
        SELECT {column} AS suggestion
        FROM {table}
        WHERE INSTR(search_key, CAST(:query AS TEXT)) > 0
        ORDER BY INSTR(search_key, CAST(:query AS TEXT)) != 1,
                 LENGTH(search_key), search_key, {column}
        LIMIT 8
        """,
        query=key.encode(),
    )
    return jsonify([row["suggestion"] for row in rows])


# Validation ran when you click off a location box
@app.get("/locations/resolve")
@login_required
def location_coordinates():
    try:
        latitude, longitude = validate_location(request.args.get("q", "").strip())
    except ValueError as error:
        return jsonify(error=str(error)), 400
    return jsonify(latitude=latitude, longitude=longitude)


# Directs 404 errors to a custom page
@app.errorhandler(404)
def page_not_found(error):
    return render_template('404.html'), 404
