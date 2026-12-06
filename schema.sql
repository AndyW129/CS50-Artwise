/* 
List of all the table schemas
The database is intended to already have all the tables created. 
This file is for reference and not used by the program.

!! Any edits will not effect the actual database. !!
*/


-- Stores user data and hashed credentials
CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL COLLATE NOCASE UNIQUE, -- COLLATE NOCASE make values case-insensitive
    email TEXT NOT NULL COLLATE NOCASE UNIQUE,
    hash TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- Table of flashcard sets (does not include the actual flashcards)
CREATE TABLE flashcard_sets (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, -- ON DELETE CASCADE makes it so if a user is deleted, their sets are also deleted
    title TEXT NOT NULL,
    description TEXT NOT NULL
, visibility TEXT NOT NULL DEFAULT 'public' CHECK (visibility IN ('private', 'public')));


-- Table of all flashcards (tied to their set by set_id)
CREATE TABLE flashcards (
    id INTEGER PRIMARY KEY,
    set_id INTEGER NOT NULL REFERENCES flashcard_sets(id) ON DELETE CASCADE,
    position INTEGER NOT NULL, -- Order of the flashcard in the set
    work_name TEXT NOT NULL,
    type TEXT NOT NULL,
    date TEXT NOT NULL,
    artist TEXT NOT NULL,
    culture TEXT NOT NULL,
    material TEXT NOT NULL,
    latitude REAL,
    longitude REAL,
    text TEXT NOT NULL,
    image_url TEXT,
    image_file BLOB,
    image_mime TEXT, -- The type of image
    UNIQUE (set_id, position),
    CHECK (
        (latitude IS NULL AND longitude IS NULL)
        OR (latitude IS NOT NULL AND longitude IS NOT NULL
            AND latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180)
    ) -- Ensures a relation between longitude and latitude, and that they are within valid ranges
);


-- Table which stores a special role for a user that is displayed when you visit their profile
CREATE TABLE special_roles (
    user_id INTEGER PRIMARY KEY,
    role TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);


-- Material names and their normalized search text for set creation suggestions
CREATE TABLE materials (
    material TEXT NOT NULL PRIMARY KEY,
    search_key TEXT NOT NULL
) WITHOUT ROWID;


-- Artist names and their normalized search text for set creation suggestions
CREATE TABLE artists (
    artist TEXT NOT NULL PRIMARY KEY,
    search_key TEXT NOT NULL
) WITHOUT ROWID;


-- Culture names and their normalized search text for set creation suggestions
CREATE TABLE culture (
    culture TEXT NOT NULL PRIMARY KEY,
    search_key TEXT NOT NULL
) WITHOUT ROWID;
