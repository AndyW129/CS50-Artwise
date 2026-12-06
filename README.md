# Artwise

CS50 Final Project
**By Andy Wang**

## Overview
Artwise is a study/trivia app designed for art history enthusiasts. You can create your own set of cards or choose from a library of pre-created ones. You can test your knowledge on a given set with three quiz modes: flashcards, map, and match.

What makes Artwise different from a traditional flashcard app like Quizlet or Anki is that it is purpose built for art.
Instead of cards with freeform text on either side, Artwise sets consist of artworks with concrete identifiers such as a name, date, location, an image, etc. The benefit of this is that you can study artworks different ways such as associating a name to an image or a date to a name.

## Video
https://www.youtube.com/watch?v=CLMbwvWnzE8

## Requirements
- Python 3.13 and pip
- Python dependencies (see `requirements.txt`)
- SQLite database. Keep the included `database.db` file, it is already configured and is needed for the project to run. It should be in the main project folder next to `app.py`.
- Modern **desktop** browser with JavaScript enabled and a stable internet connection for Bootstrap, map tiles, location search, and external image links. (Mobile is technically supported but desktop will provide the intended experience)

## Setup
1. Install the src zip and unzip the folder on your local machine. You can run the project on cs50.dev, however the project has not been thoroughly tested in this environment. For the best results run the project locally on your computer.
2. `cd` to the project folder if you aren't already there
3. Install Python dependencies: `python3 -m pip install -r requirements.txt`

## Configuration
Everything in this project should be pre-configured/set-up. The app contacts APIs, however these APIs do not include API keys. As long as `database.db` is already in the project folder, you are good to go.

## Running
1. Make sure everything is properly setup (see Setup)
2. Start the application with `flask run` then open the URL that appears. You should be taken to the homepage of the website that says "Welcome to Artwise"

## Using
Artwise is meant to be intuitive and user-friendly. Below is a brief walkthrough of its core features.

### Homepage
Click the Artwise branding in the top-left corner of the page to get to the homepage. The homepage contains some sets to get you started. On a production app these sets would be specially curated, high quality sets.

### Community Sets
Allows you to browse all sets whose owner's set the visibility to public. The quality of these sets would not be guaranteed, unlike the homepage sets.

### Profile Pages
You can click a user's name to get to their profile. Here you can see a list of all their public sets and their join date.

### My Sets (Must be logged in)
View a list of sets you have created and change their visibilities or delete them.

### Create Sets (Must be logged in)
Allows you to create a new set. A set must have a valid name and at least one card. Each card must have a work name and at least one other identifier.

**Additional Notes**
- Draft progress is saved to your local browser so you can come back to a draft later.
- If you are using an image link for a work image make sure the link is a valid image, not merely a webpage containing an image. (example: https://i.imgur.com/hEFcNDm.jpeg)
- The location uses a geocoding API to allow you to search places (try Paris, or Harvard) and will autofill those coordinates for you. The API does have strict limits, so location autofill is not guaranteed to always work.
- The artist, material, and culture field will autosuggest queries based on what you type.

### Importing/Exporting Sets
Sets can be exported from any set page and imported into the set creation editor.

The format for importing is a list of JSON objects as followed:

```json
[
  {
    "artist": "Unknown; commissioned by Vespasian and Titus",
    "culture": "Ancient Roman",
    "date": "70–80 CE",
    "image_url": "https://upload.wikimedia.org/wikipedia/commons/3/32/Colosseum_-_Rome.jpg",
    "latitude": 41.890278,
    "longitude": 12.492222,
    "material": "Travertine, tuff, brick and concrete",
    "text": "An elliptical amphitheater with stacked arcades, built for public spectacles under the Flavian emperors.\r\n\r\nLocation: Rome, Italy",
    "type": "amphitheater",
    "work_name": "Colosseum"
  },
  {
    "artist": "Gustave Eiffel and company; Maurice Koechlin, Émile Nouguier and Stephen Sauvestre",
    "culture": "French",
    "date": "1887–1889",
    "image_url": "https://upload.wikimedia.org/wikipedia/commons/b/b1/Eiffel_Tower.jpg",
    "latitude": 48.858222,
    "longitude": 2.2945,
    "material": "Puddled iron",
    "text": "An iron lattice tower built for the 1889 Exposition Universelle. Its open framework rises from four curved legs.\r\n\r\nLocation: Paris, France",
    "type": "tower",
    "work_name": "Eiffel Tower"
  }
]
```

### Quiz Modes

#### Flashcards
Custom flashcards which allow you to curate the exact content you want to appear on the front and back.

For example you could study:
- Image to name
- Name to date
- Image to name and artist
- Name to date
- *And any other combination...*

#### Map
If a set's card has geodata attached, you can quiz yourself on the work locations. This mode will ask you to select each artwork on a map, given a set of points.

#### Match
Match allows you to practice visual recall by matching work images to their names.

### Login / Register
Self-explanatory, allows you to login to your account or register one if you don't have one.
Registering requires an email, however, you can put whatever you want in that field for now (ex: abc@foo.bar)
Login supports both username/email.

### Account Page
The account page allows you to change your password and email and also delete your account. You can get to this page with the dropdown on the far-right of the navbar.

## Troubleshooting

### Images not loading
Images that are uploaded directly to the server will load reliably. If an image is not loading it is likely an error with an externally hosted image source. The pre-existing sets all use externally loaded images that should load on a stable connection. If images in these sets aren't loading turn off your VPN if you have one active.

Match mode for sets can also take a while to load if all their cards use external image links, since the client has to load all those external images before the game starts.
 
### Location suggestions do not work in set creation
You are likely being rate limited. The app uses a free, keyless API which has strict limits. Suggestions will work on their own again after a while.
