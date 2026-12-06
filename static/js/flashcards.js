const container = document.getElementById("flashcardContainer");
const carousel = document.getElementById("flashcardCarousel");
const counter = document.getElementById("cardCounter");
const cards = container.querySelectorAll(".flashcard");

// Add click event listener to each flashcard to toggle the "flipped" class when clicked which toggles the front & back w/ CSS
for (const card of cards) {
    card.addEventListener("click", () => card.classList.toggle("flipped"));
}

// Initialize Bootstrap carousel
const instance = new bootstrap.Carousel(carousel, {
    interval: false,
    ride: false,
    wrap: true,
    keyboard: false,
    touch: true
});

carousel.addEventListener("mousedown", event => {
    // Keep the study shortcuts active after clicking a navigation button.
    if (event.target.closest("[data-bs-slide]")) event.preventDefault();
});

// Keyboard shortcuts
document.addEventListener("keydown", event => {
    const target = event.target instanceof Element ? event.target : null;
    if (event.defaultPrevented || event.isComposing || event.altKey || event.ctrlKey || event.metaKey ||
        event.shiftKey || target?.closest("input, select, textarea, [contenteditable]")) return;

    if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
        event.preventDefault();
        if (event.key === "ArrowLeft") instance.prev();
        else instance.next();
    } else if (event.key === " " && !target?.closest("a[href], button, summary")) {
        event.preventDefault();
        // Flip only once per spacebar press
        if (!event.repeat) container.querySelector(".carousel-item.active .flashcard")?.click();
    }
});

// Reset incoming flashcard before displaying it
carousel.addEventListener("slide.bs.carousel", event => {
    // Show front of the incoming card
    const flashcard = event.relatedTarget.querySelector(".flashcard");
    flashcard.classList.remove("flipped");

    // Move focus to the new flashcard
    if (container.contains(document.activeElement)) {
        carousel.addEventListener("slid.bs.carousel", () => {
            if (document.activeElement === document.body || container.contains(document.activeElement)) {
                flashcard.focus({ preventScroll: true });
            }
        }, { once: true });
    }

    // Update counter
    counter.textContent = `${event.to + 1} / ${cards.length}`;
});
