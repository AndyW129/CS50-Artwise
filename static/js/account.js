// Get page elements
const deleteAccountDialog = document.getElementById('delete-account-dialog');
const deleteAccountForm = deleteAccountDialog.querySelector('form');
const deleteAccountMessage = deleteAccountForm.elements.namedItem('confirm_message');
const deleteAccountPassword = deleteAccountForm.elements.namedItem('password');
const deleteAccountPasswordToggle = deleteAccountForm.querySelector('[data-box-id="delete-account-password"]');
const confirmDeleteAccount = deleteAccountForm.querySelector('button[type="submit"]');

// Validate account confirmation message and password before allowing form submission
function updateDeleteAccountConfirmation() {
    // Confirmation message is passed from data-expected attribute which is passed from server
    const canConfirm = deleteAccountMessage.value === deleteAccountMessage.dataset.expected && deleteAccountPassword.value !== '';
    // Gray out the submit button if the confirmation message and password are not valid
    confirmDeleteAccount.disabled = !canConfirm;
    return canConfirm;
}

// When user clicks "Delete my account" button show the account deletion screen
document.getElementById('open-delete-account-dialog').addEventListener('click', () => {
    // Reset form values in the dialog screen
    deleteAccountForm.reset();

    // Update the confirmation button state based on the reset values
    updateDeleteAccountConfirmation();

    // Show the account deletion dialog
    deleteAccountDialog.showModal();
});

// When user clicks "Cancel" button close the account deletion screen
document.getElementById('cancel-delete-account').addEventListener('click', () => {
    deleteAccountDialog.close();
});

// Reset screen back to default state when the account deletion dialog is closed
deleteAccountDialog.addEventListener('close', () => {
    deleteAccountForm.reset();
    if (deleteAccountPassword.type === 'text') {
        deleteAccountPasswordToggle.click();
    }
    updateDeleteAccountConfirmation();
});

// Validate account confirmation message and password before allowing form submission
deleteAccountForm.addEventListener('input', updateDeleteAccountConfirmation);

// Extra layer of validation to prevent form submission if the submit button is somehow pressed when the confirmation message and password are not valid
// Ex: user removes disabled attribute from the HTML; serverside validation still exists
deleteAccountForm.addEventListener('submit', event => {
    if (!updateDeleteAccountConfirmation()) {
        event.preventDefault();
    }
});
