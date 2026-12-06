# Overview

## Backend
The backend uses Flask. The entrypoint is `app.py`. It defines the routes for accounts, set creation, public galleries, and the three quiz modes, plus additional helper endpoints for serving images, and providing set creation suggestions. As part of this, the backend contacts the Photon Geocoding API to provide coordinates based off a location name, which is used in set creation. The backend is also responsible for interacting with the SQLite database using CS50's SQL wrapper.

## Database
The database is stored in a single file, `database.db` and contains several tables. Below is an overview of the tables and how they connect to each other:
- `users` - Table that contains user's usernames, emails, and hashed credentials. New registrations recieve a randomly generated integer ID, which is used by the other tables when a user is referenced.
- `flashcard_sets` - Table that contains a set's name, description, author (by user ID) and visibility. Each set is assigned a primary key ID, which flashcards references. This ID is also used in the set's URL on the website.
- `flashcards` - Table that contains every flashcard and its associated information. Each flashcard is associated with a set by the set's ID. Uploaded images are stored as BLOBs in `image_file`, while externally hosted image are stored in `image_url`.
- `special_roles` - Table which allows you to associate roles with a user_id. Right now this is only used to give a hardcoded admin badge on certain profiles, however, with a little code tweaking you could easily allow many different roles, all with unique abilities, to be assigned to any given user.
- Suggestion Tables - The following tables store suggestions that are served to the client during set creation. Each row contains the formatted value (casing + special characters) and a search_key with normalized search text to allow easy searching (ex. `May–Grünwald stain` would be associated with `may-grunwald stain`).
    - `materials`
    - `culture`
    - `artists`

## Frontend
The frontend is located in the `template/` and `static/` files. `template/` stores all the HTML files which use Jinja to provide dynamic information from the server. `template/` contains several HTML files for general purpose things such as the home page, 404 page, and profile pages. There are two subdirectories `flashcards` and `account` which group HTML files related to those areas (i.e. `login.html` and `register.html` belong under the account subdirectory). Within `template/` there are also some common HTML files that are used by several other files including `layout.html`, `confirmation_dialog.html` and `quiz_banner.html`.

Most HTML files are accompanied by a CSS and JavaScript file of the same name found in `static/css` and `static/js` respectively. Static media files (such as the website's branding) are kept in `static/media`. Bootstrap is used for  styling, along with the [Bootswatch United Theme](https://bootswatch.com/united/) (`static/theme.css`).

# Design Choices

## 1. Set Creation
I built the set creation page as essentially one giant form. As you add cards, you are really adding more form fields inside one big form, and clicking Create sends all that data to the server as one multipart POST request. I considered saving cards one-by-one as the user created the set, but that would have required the server to keep track of unfinished sets and handle partial updates. A single submission considerably simplified the logic, with the tradeoff being that creation requests are very large for big sets. Additionally, the form uses three parts for the title, description, and visibility, plus ten parts per card. Flask’s MAX_FORM_PARTS inherently caps the number of cards that can be sent in one request, even if that request is relatively small in size. I set MAX_FORM_PARTS to 2003 to allow 200 cards to be submitted, however, it is not feasible to continue to increase that setting to allow more cards to be added.

Example of form data sent to server:
```json
{
    "title": "Ancient Roman Architecture",
    "description": "Landmarks from ancient Rome.",
    "visibility": "public",
    "cards[1][work_name]": "Colosseum",
    "cards[1][type]": "amphitheater",
    "cards[1][image_source]": "link",
    "cards[1][image_url]": "https://upload.wikimedia.org/wikipedia/commons/3/32/Colosseum_-_Rome.jpg",
    "cards[1][date]": "70–80 CE",
    "cards[1][artist]": "",
    "cards[1][culture]": "Ancient Roman",
    "cards[1][material]": "Travertine, tuff, brick and concrete",
    "cards[1][location]": "41.890278, 12.492222",
    "cards[1][text]": ""
}
```

## 2. Clientside Quiz Modes
I chose to make the three quiz modes run entirely on the client after the card data was sent to the client from the server. This made the development process easier as I could focus entirely on the frontend (HTML + CSS + JavaScript) during quiz development. This also made sense since the map mode used [leaflet.js](https://leafletjs.com/) which runs entirely on the client. The one downside to this is if in the future I wanted to track a user's progress or create leaderboards for different modes, there would be no way to validate the user's performance on the serverside and I would have to trust the client to honestly report its performance.

## 3. Image Storage
I chose to store images directly in the flashcards table, associated with an existing flashcard. When I was first developing the set system this seemed the most simple approach. The tradeoff to this is that if someone wants to create a set with the same images those images need to be duplicated in the database. If there was a central images table which stored all media then images could be reused.

# A Challenge
A challenge I overcame was difficulty with browser caching behavior during development. The symptom was that when HTML/CSS code was updated, either the client did not register those changes or the CSS broke completely. This was because the browser was caching the old page and serving it instead of the new one. There were several solutions I thought of. The most obvious solution was to disable caching in the backend, as is done on the CS50 Finance PSET. Caching was important for images, however, as it considerably increased load times for second visits. I ultimately fixed it by manually updating the CSS style sheet version, a common approach known as cache busting.

Each time I updated the CSS, I would increase the version number to serve a new style sheet and prevent the old cached style sheet from being served:
`<link rel="stylesheet" href="{{ url_for('static', filename='css/match.css', v=5) }}">`

# Looking Back
I am pretty happy with how the project turned out. If I were to start over, however, I would probably be more intentional with the structure from the beginning, such as giving images a dedicated table. If I had more time I would have added more social features, such as users being able to like and comment on other sets and giving users more control over their profile such as a custom profile and profile picture.

# AI Disclosure
I used AI heavily throughout the app design process as a lot of the development process was new to me and outside of the scope of the course. The tools I mainly used were ChatGPT and Codex. I mainly used these tools for debugging and writing the skeleton/boilerplate for new features.

A lot of the CSS and HTML is substantially AI generated. The JavaScript for set creation is also substantially AI generated, including the logic for importing and exporting drafts and saving drafts to the indexedDB.

**Representative examples of AI**
1. After making a HTML skeleton of what I wanted for the Create Set page I asked Codex to code the JavaScript logic behind it to submit it as one giant form. I got back working code which did what I intended. After reviewing the code I was happy with the logic and left it as-is. I would build on top of it later when I added more features like suggestions and importing/exporting.
2. I asked Codex to generate the design for the account page. At first it gave me something too modern looking with rounded edges and excessive padding. I asked for a more compact design and then manually edited the HTML and CSS to look exactly how I wanted (ex: changing padding and unbolding fields that were previously bolded)
