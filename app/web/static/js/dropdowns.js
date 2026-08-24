/**
 * Módulo de Controles de Interfaz y Selectores Personalizados
 */

function formatPriceWithComma(num) {
    return num.toFixed(2).replace('.', ',');
}

function updateCurrencyUI() {
    document.querySelectorAll('[data-price-val]').forEach(el => {
        const baseVal = parseFloat(el.getAttribute('data-price-val'));
        if (isNaN(baseVal)) return;

        const prefix = el.getAttribute('data-price-prefix') || '';
        el.innerText = prefix + formatPriceWithComma(baseVal) + ' €';
    });
}

// Funciones para Dropdown Personalizado
function toggleCustomDropdown(button) {
    const parent = button.closest('.custom-select-container');
    const menu = parent.querySelector('.options-menu');
    document.querySelectorAll('.custom-select-container .options-menu').forEach(m => {
        if (m !== menu) m.classList.add('hidden');
    });
    menu.classList.toggle('hidden');
}

function selectCustomOption(optionButton, val) {
    const parent = optionButton.closest('.custom-select-container');
    const input = parent.querySelector('input[type="hidden"]');
    const trigger = parent.querySelector('.trigger-btn');
    const labelContainer = trigger.querySelector('.label-container');
    
    labelContainer.innerHTML = optionButton.innerHTML;
    input.value = val;
    
    // Disparar eventos para que otros scripts lo detecten
    input.dispatchEvent(new Event('change'));
    input.dispatchEvent(new Event('input'));
    
    parent.querySelector('.options-menu').classList.add('hidden');
}

// Cerrar dropdown al hacer clic fuera
document.addEventListener('click', (e) => {
    if (!e.target.closest('.custom-select-container')) {
        document.querySelectorAll('.custom-select-container .options-menu').forEach(m => m.classList.add('hidden'));
    }
});
