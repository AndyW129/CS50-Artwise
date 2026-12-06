form = {
    "title": "Famous Paintings",
    "cards[1][work_name]": "Mona Lisa",
    "cards[1][artist]": "Leonardo da Vinci",
    "cards[2][work_name]": "The Starry Night",
    "cards[2][artist]": "Vincent van Gogh",
}

# Design Choices
leaflet vs openstreetmap api directly
Photon vs nominatim
Leaving out set editing
CS50 SQL wrapper is bad but i didnt wanna rewrite so i did byte workaround

# AI Usage
I used AI heavily throughout the app design process as a lot of the development process was new to me and outside of the scope of the course. I manually reviewed all AI-generated code and referenced the appropiate docs to make sure the code was appropiate. I was also intentional and specific about my prompting (see below). I also did a lot of hand editing (especially of CSS and HTML) to meet my specifications, such as tweaking parameters, etc.

whats the best table schema for USERS?

For Artwise, I’d use this SQLite schema. It supports your **Username or Email** login and keeps the `hash` column your Flask code already expects.

```sql
CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL COLLATE NOCASE UNIQUE,
    email TEXT NOT NULL COLLATE NOCASE UNIQUE,
    hash TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

- Use `id` in the session and as the foreign key for anything a user owns. This lets users change their username or email without breaking those references.
- Store the result of Werkzeug’s `generate_password_hash()` in `hash`.
- `COLLATE NOCASE UNIQUE` makes `ArtFan` and `artfan` count as the same username. SQLite’s built-in case folding covers ASCII letters. [SQLite collation docs](https://www.sqlite.org/datatype3.html#collating_sequences)

Your `database.db` currently has no tables. To wire this up, registration needs an email field, and `login()` needs to read the form’s `identifier` field. I’d reserve `@` for email addresses so the login code can tell which column to look up.

make the credential error messages small red text below the input boxes that does not wrap so strictly