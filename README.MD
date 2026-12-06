# Artwise
CS50 Final Project, Andy Wang

Artwise is a study/trivia app designed for art history enthusiasts. You can create your own set of cards or choose from a library of pre-created ones. There are three quiz modes: flashcards (self-explanatory), map, and match.

What makes Artwise different from a traditional flashcard app like Quizlet or Anki is that it is purpose built for art. Instead of writing whatever you want on the front and back of cards, you provide the name of a work, an image, and associated identifiers. The benefit of this is that you can study flashcards with just the dates of artworks or culture or name (via image stimulus) or any mix of attributes you want.

# Video
Coming Soon...

# Requirements
* Python 3.13 and pip
* Python dependencies.
* SQLite database. Keep the included `database.db` file, it is already configured and is needed for the project to run.
* Modern browser with JavaScript enabled and internet connection for Bootstrap, map tiles, location search, and external image links. 
* Mobile is technically supported, but use Desktop for the best experience!

# Setup
* `cd` to the project folder if you aren't already there
* Install python dependencies: run `python3 -m pip install -r requirements.txt` (This also includes gunicorn, which is used for production but not necessary when the project is run locally)

# Configuration
Everything in this project should be pre-configured/set-up. The app contacts APIs, however these APIs do not include API keys.

# Running
* Make sure everything is properly setup (see Setup)
* Start the application with `flask run` then open the URL that appears or navigate to http://127.0.0.1:9700. You should be taken to the homepage of the website that says "Welcome to Artwise"

# Using

## Homepage
Click the Artwise branding in the top-left corner of the page to get to the homepage. The homepage contains some sets to get you started. On a production app these sets would be specially curated, high quality sets.

## Community Sets
Allows you to browse all publically created sets created by anyone. The quality of these sets would not be guarenteed like the homepage sets.

### Profile Pages
You can click a user's name to get to their profile. Here you can see a list of all their public sets and their join date.

If you are logged in you can also click the profile button next to the logout button to view your own profile.

## My Sets (Must be logged in)
See the sets you have created and delete/change their visibilities

## Create Sets (Must be logged in)
Allows you to create a new sets. The input fields here are pretty self-explanatory. 

If you are using an image link for a work image make sure the link is a valid image, not merely a webpage containing an image. (ex: https://thumb.wikimedia.org/wikipedia/commons/thumb/e/ec/Mona_Lisa%2C_by_Leonardo_da_Vinci%2C_from_C2RMF_retouched.jpg/330px-Mona_Lisa%2C_by_Leonardo_da_Vinci%2C_from_C2RMF_retouched.jpg?utm_source=en.wikipedia.org&utm_campaign=parser&utm_content=thumbnail)

The location uses a geocoding API to allow you to search places (try Paris, or Harvard) and will autofill those coordinates for you.

## Importing/Exporting Sets

## Quiz Modes

# Flashcards

# Maps

# Matching

## Login / Register
Self-explanatory, allows you to login to your account or register one if you don't have one.
Registering requires an email, however, you can put whatever you want in that field for now (ex: abc@foo.bar)
Login supports both username/email.

# Troubleshooting

## Images not loading
Images that are uploaded directly to the server are guarenteed (hopefully) to load. If an image is not loading it is likely an error with an externally hosted image source. The pre-existing sets all use externally loaded images that should load on a stable connection. If images in these sets aren't loading turn off your VPN if you have one active.

## Location suggestions do not work in set creation
You are likely being rate limited. The app uses a free, keyless API which has strict limits. Suggestions will work on their own again after a while.