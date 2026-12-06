const flashcardOptions = document.getElementById('flashcard-options');
const optionsForm = flashcardOptions.querySelector('form');

// When user clicks "Flashcard options" button show the flashcard options screen
document.getElementById('open-flashcard-options').addEventListener('click', () => {
    optionsForm.reset();
    flashcardOptions.showModal();
});

// We need JavaScript to close the dialog since the form uses GET method
document.getElementById('cancel-flashcard-options').addEventListener('click', () => {
    flashcardOptions.close();
});

optionsForm.addEventListener('submit', () => {
    // Reopening the form restores the last confirmed selections.
    for (const option of optionsForm.querySelectorAll('input[type="checkbox"]')) {
        option.defaultChecked = option.checked;
    }
});

// If Flask sends back a warning show the dialog w/ warning that disappears when user changes an option
const setupWarning = optionsForm.querySelector('[role="alert"]');
if (setupWarning) {
    flashcardOptions.showModal();
    setupWarning.focus();
    optionsForm.addEventListener('change', () => setupWarning.remove(), { once: true });
}

const exportDialog = document.getElementById('set-export-dialog');
const exportOutput = document.getElementById('set-export-json');
const textareaBorder = exportOutput.closest('.textarea-border');
const exportStatus = document.getElementById('set-export-status');

// Show the export dialog and populate it with the set data when user clicks "Export cards" button
document.querySelector('#set-export-actions button').addEventListener('click', () => {
    const data = JSON.parse(document.getElementById('set-export-data').textContent);
    exportOutput.value = JSON.stringify(data, null, 2);
    exportStatus.textContent = 'Set content';
    exportStatus.classList.remove('text-danger', 'text-primary');
    exportStatus.classList.add('text-body-secondary');
    exportDialog.showModal();
});

// Copy functionality
document.getElementById('set-export-copy').addEventListener('click', async () => {
    try {
        exportOutput.focus();
        exportOutput.select();
        await navigator.clipboard.writeText(exportOutput.value);
        exportStatus.textContent = 'Copied!';
        exportStatus.classList.remove('text-danger', 'text-body-secondary');
        exportStatus.classList.add('text-primary');
    } catch {
        exportOutput.focus();
        exportOutput.select();
        exportStatus.textContent = 'Failed to copy. Copy manually.';
        exportStatus.classList.remove('text-primary', 'text-body-secondary');
        exportStatus.classList.add('text-danger');
    }
});