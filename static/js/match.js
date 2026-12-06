const board = document.getElementById('match-board');
const quizRound = document.getElementById('match-round');
const status = document.getElementById('match-status');
const stats = document.getElementById('match-stats');
const progress = document.getElementById('match-progress');
const timer = document.getElementById('match-timer');
const results = document.getElementById('match-results');
const resultsTitle = document.getElementById('match-results-title');
const finalTime = document.getElementById('match-final-time');
const bestTime = document.getElementById('match-best-time');
const replay = document.getElementById('match-replay');
const toast = document.getElementById('match-toast');
const toastMessage = document.getElementById('match-toast-message');

// Feedback function; displays toast on bottom right
function showToast(message) {
    toastMessage.textContent = message;
    window.bootstrap?.Toast.getOrCreateInstance(toast).show();
}

// Build lookup from each pair ID to title button
const titlesByPair = new Map(Array.from(board.querySelectorAll('[data-match-side="title"]'), button => [button.dataset.pair, button]));

const selected = { artwork: null, title: null };

// Config
const correctHighlightDuration = 100;
const incorrectPenaltyDuration = 1000;
// If not all images load by this time the unloaded images will be skipped and the game will start with the rest of the cards
const imageLoadTimeout = 10000;

// Artwork and title pairs whose images loaded successfully
let playablePairs = [];

let matched = 0;

// Blocks another selection while game is showing feedback
let checking = false;

// Timestamp to calculate elapsed time for the current round
let roundStartedAt;

// ID of the interval that updates the timer, so it can be stopped later
let timerInterval;

// Shuffle the cards using Fisher-Yates
function shuffled(buttons) {
    for (let i = buttons.length - 1; i > 0; i--) {
        // Random number between 0 and i (inclusive)
        const j = Math.floor(Math.random() * (i + 1));

        // Swap current index w/ random index that comes before it (or is the same index)
        [buttons[i], buttons[j]] = [buttons[j], buttons[i]];
    }
    return buttons;
}

// Remove user selection from card
function clearSelection() {
    for (const side of Object.keys(selected)) {
        selected[side]?.classList.remove('is-selected');
        selected[side] = null;
    }
}

// Format a time string from deciseconds (supplied by an interval)
function formatTime(elapsedDeciseconds) {
    const seconds = Math.floor(elapsedDeciseconds / 10);
    const tenths = elapsedDeciseconds % 10;
    return `${seconds}.${tenths}s`;
}

// Update the timer display
function updateTimer() {
    const elapsedDeciseconds = Math.floor((performance.now() - roundStartedAt) / 100);
    timer.textContent = formatTime(elapsedDeciseconds);
    return elapsedDeciseconds;
}

function finishMatching() {
    // Stop the timer and calculate the final time
    window.clearInterval(timerInterval);
    const elapsedDeciseconds = updateTimer();
    finalTime.textContent = formatTime(elapsedDeciseconds);

    // Save best time to localStorage and display it
    const storageKey = `artwise:matching:best:${board.dataset.setId}:${playablePairs.length}:deciseconds`;
    try {
        // Get previously saved best time
        const saved = Number(localStorage.getItem(storageKey) ?? Infinity);

        // See if new time is the best
        const newBest = !Number.isSafeInteger(saved) || saved < 0 || elapsedDeciseconds < saved;
        const best = newBest ? elapsedDeciseconds : saved;

        // Update best time
        if (newBest) localStorage.setItem(storageKey, String(best));

        if (newBest) {
            bestTime.textContent = 'New best time!';
        }
        else {
            bestTime.textContent = `Best time: ${formatTime(best)}`;
        }
    } catch {
        bestTime.textContent = 'Unknown';
    }

    // Show results after last match finishes
    window.setTimeout(() => {
        quizRound.hidden = true;
        results.hidden = false;
        resultsTitle.focus();
    }, correctHighlightDuration);
}

function startMatching() {
    matched = 0;
    clearSelection();

    // Turn each pair into two buttons then shuffle them
    const tiles = shuffled(playablePairs.flatMap(({ artwork, title }) => [artwork, title]));

    // If the shuffle produced the same order as the current board, swap the first two buttons so the order changes.
    if (tiles.every((tile, index) => tile === board.children[index])) {
        [tiles[0], tiles[1]] = [tiles[1], tiles[0]];
    }

    // Reset all tiles to default states
    for (const tile of tiles) {
        tile.disabled = false;
        tile.classList.remove('is-correct');
    }
    // Show the new board
    board.replaceChildren(...tiles);
    results.hidden = true;
    quizRound.hidden = false;
    board.hidden = false;
    stats.hidden = false;
    status.textContent = '';

    // Reset the timer
    window.clearInterval(timerInterval);
    roundStartedAt = performance.now();
    updateTimer();
    timerInterval = window.setInterval(updateTimer, 100);
}

// Click handler for the board that checks if a match was made and provides feedback
board.addEventListener('click', event => {
    // Find the tile that was clicked (even if the click landed on the image inside it)
    const button = event.target.closest('button[data-match-side]');
    if (!button || button.disabled || checking) return;

    // Get the side of the clicked tile (artwork or title) and its previous selection
    const side = button.dataset.matchSide;
    const previous = selected[side];

    // Remove the highlight from the previous selection on this side
    previous?.classList.remove('is-selected');

    // Click the same tile again to unselect it, or select the new tile
    selected[side] = previous === button ? null : button;
    button.classList.toggle('is-selected', selected[side] === button);

    // Wait until the user has selected both an artwork and a title before doing any checking
    const { artwork, title } = selected;
    if (!artwork || !title) return;

    // Clear the selection highlights and look up the title for this artwork
    clearSelection();
    const correctTitle = titlesByPair.get(artwork.dataset.pair).textContent.trim();

    // Compare title text so either copy of an identical title counts
    if (title.textContent.trim() === correctTitle) {
        // Temporarily highlight the match (via is-correct CSS tag) and disable both tiles for the rest of the round
        artwork.classList.add('is-correct');
        title.classList.add('is-correct');
        artwork.disabled = true;
        title.disabled = true;
        window.setTimeout(() => {
            artwork.classList.remove('is-correct');
            title.classList.remove('is-correct');
        }, correctHighlightDuration);

        // Finish after the last match, or move focus to an unmatched artwork
        matched++;
        if (matched === playablePairs.length) {
            finishMatching();
        } else {
            board.querySelector('[data-match-side="artwork"]:enabled')?.focus({ preventScroll: true });
        }
    } else {
        // Highlight the wrong pair and block new selections until the feedback clears
        artwork.classList.add('is-incorrect');
        title.classList.add('is-incorrect');
        checking = true;
        window.setTimeout(() => {
            artwork.classList.remove('is-incorrect');
            title.classList.remove('is-incorrect');
            checking = false;
        }, incorrectPenaltyDuration);
    }
});

replay?.addEventListener('click', () => {
    startMatching();
    board.firstElementChild.focus();
});

/* Function to preload images before game starts
Known error: if external links take too long to load it will hold up whole game
Easiest fix for this is uploading all images in set creation
Generated by GPT-6.2 and edited to have a failsafe timeout */
async function prepareMatching() {
    // Find every artwork button and turn it into a pair object
    const pairs = Array.from(board.querySelectorAll('[data-match-side="artwork"]'), artwork => ({
        artwork,
        title: titlesByPair.get(artwork.dataset.pair),
    }));

    let timeoutId;
    const deadline = new Promise(resolve => {
        // If all images fail to load by this time the promise is resolved and game will start
        timeoutId = window.setTimeout(() => resolve(false), imageLoadTimeout);
    });

    // Wait for one true/false result per pair, in the same order as pairs
    const loaded = await Promise.all(pairs.map(({ artwork }) => {
        // Wait for the image to be ready to display. Use true for success and false for failure
        const decoded = artwork.querySelector('img').decode().then(() => true, () => false);

        // Use whichever finishes first for this image, the decode or the deadline.
        return Promise.race([decoded, deadline]);
    }));

    window.clearTimeout(timeoutId);
    playablePairs = pairs.filter((_, index) => loaded[index]);

    if (playablePairs.length < 2) {
        status.textContent = 'Matching needs at least two artwork images that can load.';
        return;
    }

    startMatching();
    if (playablePairs.length < pairs.length) {
        showToast('Skipped cards whose images could not load.');
    }
}

prepareMatching();
