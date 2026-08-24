/**
 * Módulo de Ficha de Objeto, Formulario de Añadir/Editar, Gráficos y Ordenación
 */

let modalChartInstance = null;
let initialModalFormValues = null;

/* --- Modal de Añadir Objeto --- */
function openAddItemModal() {
    document.getElementById('add-item-modal').classList.remove('hidden');
}

function closeAddItemModal() {
    document.getElementById('add-item-modal').classList.add('hidden');
}

function validateAndSubmitAddItem(event, form) {
    const steamUrl = (form.querySelector('[name="steam_url"]')?.value || '').trim();
    const targetPrice = (form.querySelector('[name="target_price"]')?.value || '').trim();
    const cronExpression = (form.querySelector('[name="cron_expression"]')?.value || '').trim();

    if (!steamUrl || !targetPrice || !cronExpression) {
        event.preventDefault();
        showToast('Faltan datos obligatorios: completa el enlace de Steam, precio objetivo y frecuencia.', 'error');
        return false;
    }

    sanitizePriceInput(form);
    return true;
}

function sanitizePriceInput(form) {
    const input = form.querySelector('[name="target_price"]');
    if (input && input.value) {
        input.value = input.value.replace(',', '.');
    }
    const action = form.getAttribute('action') || '';
    const isEdit = action.includes('/edit');
    if (isEdit) {
        showToastNextPage('¡Cambios guardados correctamente!', 'success', 3200);
    } else if (action.includes('/create') || action.includes('/add')) {
        showToastNextPage('¡Objeto añadido correctamente a la lista de seguimiento!', 'success', 3200);
    }
}

/* --- Modal Integral de Ficha y Edición de Objeto --- */
function captureModalInitialValues() {
    const form = document.getElementById('item-edit-form');
    if (!form) {
        initialModalFormValues = null;
        return;
    }
    initialModalFormValues = {
        name: (form.querySelector('[name="name"]')?.value || '').trim(),
        category: (form.querySelector('[name="category"]')?.value || '').trim(),
        cron_expression: (form.querySelector('[name="cron_expression"]')?.value || '').trim(),
        target_price: (form.querySelector('[name="target_price"]')?.value || '').trim().replace(',', '.'),
        target_price_condition: (form.querySelector('[name="target_price_condition"]')?.value || 'lte').trim(),
        telegram_notifications_enabled: form.querySelector('[name="telegram_notifications_enabled"]')?.checked || false,
        alert_cooldown: (form.querySelector('[name="alert_cooldown"]')?.value || '1d').trim()
    };
}

function hasModalPendingChanges() {
    const form = document.getElementById('item-edit-form');
    if (!form || !initialModalFormValues) return false;

    const currentValues = {
        name: (form.querySelector('[name="name"]')?.value || '').trim(),
        category: (form.querySelector('[name="category"]')?.value || '').trim(),
        cron_expression: (form.querySelector('[name="cron_expression"]')?.value || '').trim(),
        target_price: (form.querySelector('[name="target_price"]')?.value || '').trim().replace(',', '.'),
        target_price_condition: (form.querySelector('[name="target_price_condition"]')?.value || 'lte').trim(),
        telegram_notifications_enabled: form.querySelector('[name="telegram_notifications_enabled"]')?.checked || false,
        alert_cooldown: (form.querySelector('[name="alert_cooldown"]')?.value || '1d').trim()
    };

    return (
        currentValues.name !== initialModalFormValues.name ||
        currentValues.category !== initialModalFormValues.category ||
        currentValues.cron_expression !== initialModalFormValues.cron_expression ||
        currentValues.target_price !== initialModalFormValues.target_price ||
        currentValues.target_price_condition !== initialModalFormValues.target_price_condition ||
        currentValues.telegram_notifications_enabled !== initialModalFormValues.telegram_notifications_enabled ||
        currentValues.alert_cooldown !== initialModalFormValues.alert_cooldown
    );
}

function handleItemDetailModalBackdropClick(event) {
    if (event.target !== document.getElementById('item-detail-modal')) return;

    if (hasModalPendingChanges()) {
        showToast('Hay cambios pendientes sin guardar. Guarda los cambios o pulsa la X para descartarlos.', 'warning', 4000);
    } else {
        closeItemDetailModal(false);
    }
}

function openItemDetailModal(itemId) {
    initialModalFormValues = null;
    const modal = document.getElementById('item-detail-modal');
    const container = document.getElementById('item-detail-modal-content');
    modal.classList.remove('hidden');
    container.innerHTML = `
        <div class="py-12 text-center text-slate-400">
            <svg class="animate-spin h-8 w-8 text-sky-400 mx-auto mb-3" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path></svg>
            <p class="text-xs font-semibold">Cargando ficha del objeto...</p>
        </div>
    `;

    fetch(`/partials/items/${itemId}/modal`)
        .then(r => {
            if (!r.ok) throw new Error('Error al cargar la ficha');
            return r.text();
        })
        .then(html => {
            container.innerHTML = html;
            captureModalInitialValues();
            initModalChart();
        })
        .catch(err => {
            container.innerHTML = `
                <div class="p-6 text-center text-rose-400">
                    <p class="text-sm font-bold">No se pudo cargar la información del objeto.</p>
                    <button type="button" onclick="closeItemDetailModal(false)" class="mt-4 px-4 py-2 bg-slate-800 text-white rounded-lg text-xs font-semibold">Cerrar</button>
                </div>
            `;
        });
}

function closeItemDetailModal(discardWarning = false) {
    if (discardWarning && hasModalPendingChanges()) {
        showToast('Se han descartado los cambios sin guardar.', 'info', 3000);
    }
    initialModalFormValues = null;
    document.getElementById('item-detail-modal').classList.add('hidden');
    if (modalChartInstance) {
        modalChartInstance.destroy();
        modalChartInstance = null;
    }
}

// Guardar cambios del formulario del modal con Toast y actualización reactiva
async function submitModalItemEdit(event, itemId) {
    if (event) {
        event.preventDefault();
        event.stopPropagation();
    }
    const form = document.getElementById('item-edit-form');
    if (!form) return;

    const priceInput = form.querySelector('[name="target_price"]');
    if (priceInput && priceInput.value) {
        priceInput.value = priceInput.value.replace(',', '.');
    }

    const formData = new FormData(form);

    const submitBtn = form.querySelector('button[type="button"]') || form.querySelector('button[type="submit"]') || form.querySelector('button');
    const originalBtnContent = submitBtn ? submitBtn.innerHTML : '';
    if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.innerHTML = `
            <svg class="animate-spin h-3.5 w-3.5 text-sky-400 mr-1.5 inline-block" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path></svg>
            <span>Guardando...</span>
        `;
    }

    try {
        const res = await fetch(`/web/items/${itemId}/edit`, {
            method: 'POST',
            body: formData,
            headers: { 'X-Requested-With': 'XMLHttpRequest' }
        });

        const data = await res.json().catch(() => ({}));

        if (res.ok && data.success !== false) {
            initialModalFormValues = null;
            closeItemDetailModal(false);
            showToast('¡Cambios guardados correctamente!', 'success', 3200);

            if (window.htmx) {
                try {
                    htmx.ajax('GET', '/partials/items-list', { target: '#items-list', swap: 'innerHTML' });
                } catch(e) {
                    console.warn("HTMX ajax call:", e);
                }
                setTimeout(() => { applySavedSort(); }, 250);
            } else {
                setTimeout(() => { window.location.reload(); }, 400);
            }
        } else {
            showToast(data.error || 'Error al guardar los cambios.', 'error', 3500);
        }
    } catch (err) {
        console.error("Error al guardar:", err);
        showToast('Error al guardar los cambios: ' + err.message, 'error', 3500);
    } finally {
        if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.innerHTML = originalBtnContent;
        }
    }
}

// Eliminar objeto desde el modal con Toast y confirmación
async function deleteModalItem(itemId, itemName) {
    if (!confirm(`¿Eliminar "${itemName}" de la lista de seguimiento?`)) {
        return;
    }

    try {
        const res = await fetch(`/web/items/${itemId}/delete`, {
            method: 'POST',
            headers: { 'X-Requested-With': 'XMLHttpRequest' }
        });

        if (res.ok) {
            initialModalFormValues = null;
            closeItemDetailModal(false);
            showToastNextPage(`"${itemName}" ha sido eliminado de la lista de seguimiento.`, 'success', 3500);
            setTimeout(() => { window.location.reload(); }, 600);
        } else {
            showToast('No se pudo eliminar el objeto.', 'error', 3500);
        }
    } catch (err) {
        showToast('Error de conexión al eliminar el objeto.', 'error', 3500);
    }
}

function initModalChart() {
    const canvas = document.getElementById('modalPriceChart');
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    if (modalChartInstance) {
        modalChartInstance.destroy();
    }

    const rawPrices = JSON.parse(canvas.getAttribute('data-prices') || '[]');
    const rawLabels = JSON.parse(canvas.getAttribute('data-labels') || '[]');
    const targetPriceAttr = canvas.getAttribute('data-target-price');
    const targetP = (targetPriceAttr !== 'null' && targetPriceAttr !== '' && targetPriceAttr !== undefined) ? parseFloat(targetPriceAttr) : null;
    const cond = canvas.getAttribute('data-condition') || 'lte';

    const currentPrice = rawPrices.length > 0 ? rawPrices[rawPrices.length - 1] : null;
    let isGood = true;
    if (targetP !== null && !isNaN(targetP) && currentPrice !== null) {
        isGood = (cond === 'gte' ? (currentPrice >= targetP) : (currentPrice <= targetP));
    }

    const lineColor = isGood ? '#38bdf8' : '#f43f5e';
    const fillBg = isGood ? 'rgba(56, 189, 248, 0.18)' : 'rgba(244, 63, 94, 0.18)';
    const pointBg = isGood ? '#38bdf8' : '#f43f5e';

    const datasets = [{
        label: 'Precio',
        data: rawPrices,
        borderColor: lineColor,
        backgroundColor: fillBg,
        borderWidth: 2.5,
        fill: true,
        tension: 0.2,
        pointRadius: 5,
        pointHoverRadius: 7,
        pointBackgroundColor: pointBg,
        pointBorderColor: '#ffffff',
        pointBorderWidth: 2,
        pointHitRadius: 10
    }];

    let chartLabels = [...rawLabels];
    if (targetP !== null && !isNaN(targetP)) {
        if (chartLabels.length === 0) {
            chartLabels = ['Objetivo'];
        }
        const targetLineData = new Array(chartLabels.length).fill(targetP);
        datasets.push({
            label: 'Objetivo',
            data: targetLineData,
            borderColor: '#10b981',
            borderWidth: 2,
            borderDash: [6, 4],
            pointRadius: 0,
            fill: false,
            tension: 0
        });
    }

    let allVals = [...rawPrices];
    if (targetP !== null && !isNaN(targetP)) allVals.push(targetP);

    let yMin = undefined;
    let yMax = undefined;
    if (allVals.length > 0) {
        const minVal = Math.min(...allVals);
        const maxVal = Math.max(...allVals);
        const diff = maxVal - minVal;
        const padding = (diff > 0.001) ? Math.max(diff * 0.25, 0.02) : Math.max(minVal * 0.35, 0.02);
        yMin = Math.max(0, parseFloat((minVal - padding).toFixed(3)));
        yMax = parseFloat((maxVal + padding).toFixed(3));
    }

    modalChartInstance = new Chart(ctx, {
        type: 'line',
        data: {
            labels: chartLabels,
            datasets: datasets
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            elements: {
                point: {
                    radius: 5,
                    hoverRadius: 8,
                    backgroundColor: pointBg,
                    borderColor: '#ffffff',
                    borderWidth: 2
                }
            },
            interaction: {
                mode: 'index',
                intersect: false
            },
            plugins: {
                legend: { display: false },
                tooltip: {
                    backgroundColor: 'rgba(15, 23, 42, 0.95)',
                    titleColor: '#94a3b8',
                    bodyColor: '#ffffff',
                    borderColor: '#334155',
                    borderWidth: 1,
                    padding: 10,
                    boxPadding: 4,
                    callbacks: {
                        label: function(context) {
                            return context.dataset.label + ': ' + Number(context.parsed.y).toFixed(2).replace('.', ',') + ' €';
                        }
                    }
                }
            },
            scales: {
                x: {
                    grid: { display: false },
                    ticks: {
                        color: '#64748b',
                        font: { size: 9 },
                        maxRotation: 0,
                        autoSkip: true,
                        maxTicksLimit: 6
                    }
                },
                y: {
                    min: yMin,
                    max: yMax,
                    grid: { color: 'rgba(51, 65, 85, 0.3)' },
                    ticks: {
                        color: '#94a3b8',
                        font: { size: 10 },
                        callback: val => val.toFixed(2).replace('.', ',') + ' €'
                    }
                }
            }
        }
    });
}

// Ordenación Reactiva de Tarjetas de Objetos
function changeItemsSortOrder(sortType) {
    localStorage.setItem('steamtrack_sort_pref', sortType);
    applySavedSort();
}

function applySavedSort() {
    const sortSelect = document.getElementById('sort-items-select');
    const sortType = localStorage.getItem('steamtrack_sort_pref') || 'category';
    if (sortSelect) {
        sortSelect.value = sortType;
    }

    const grid = document.getElementById('items-cards-grid');
    if (!grid) return;
    const cards = Array.from(grid.querySelectorAll('[data-item-card]'));
    if (cards.length === 0) return;

    cards.sort((a, b) => {
        const onTargetA = parseInt(a.getAttribute('data-on-target') || '0', 10);
        const onTargetB = parseInt(b.getAttribute('data-on-target') || '0', 10);

        if (onTargetA !== onTargetB) {
            return onTargetB - onTargetA;
        }

        const nameA = (a.getAttribute('data-name') || '').toLowerCase();
        const nameB = (b.getAttribute('data-name') || '').toLowerCase();
        const catA = (a.getAttribute('data-category') || '').toLowerCase();
        const catB = (b.getAttribute('data-category') || '').toLowerCase();

        if (sortType === 'name') {
            return nameA.localeCompare(nameB);
        } else {
            const catCmp = catA.localeCompare(catB);
            if (catCmp !== 0) return catCmp;
            return nameA.localeCompare(nameB);
        }
    });

    cards.forEach(card => grid.appendChild(card));
}
