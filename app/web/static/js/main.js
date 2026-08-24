/**
 * Punto de Entrada Principal de JavaScript
 */

document.addEventListener('DOMContentLoaded', () => {
    updateCurrencyUI();
    applySavedSort();
    initPendingToast();
});

document.addEventListener('htmx:afterSwap', () => {
    updateCurrencyUI();
    applySavedSort();
});
