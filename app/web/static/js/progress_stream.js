/**
 * Módulo de Streaming en Vivo (SSE) y Modal de Progreso de Comprobaciones
 */

let currentEventSource = null;

function openCheckProgressModal(title, subtitle) {
    document.getElementById('progress-modal-title').textContent = title || 'Comprobando Precios';
    document.getElementById('progress-modal-subtitle').textContent = subtitle || 'Consultando Steam Community Market...';
    document.getElementById('progress-status-label').textContent = 'Iniciando consulta...';
    document.getElementById('progress-percent-label').textContent = '0%';
    document.getElementById('progress-bar-fill').style.width = '0%';
    document.getElementById('progress-steps-log').innerHTML = '';
    
    document.getElementById('progress-active-spinner').classList.remove('hidden');
    document.getElementById('progress-finish-btn').classList.add('hidden');
    document.getElementById('progress-modal-close-btn').classList.add('hidden');
    
    document.getElementById('check-progress-modal').classList.remove('hidden');
}

function closeCheckProgressModal(refresh = false) {
    if (currentEventSource) {
        currentEventSource.close();
        currentEventSource = null;
    }
    document.getElementById('check-progress-modal').classList.add('hidden');
    if (refresh) {
        window.location.reload();
    }
}

function appendProgressStep(text, type = 'info') {
    const container = document.getElementById('progress-steps-log');
    if (!container) return;

    const step = document.createElement('div');
    step.className = 'flex items-start space-x-2 text-[11px] leading-relaxed';
    
    let icon = '🔹';
    let textColor = 'text-slate-300';
    if (type === 'success') {
        icon = '✅';
        textColor = 'text-emerald-400';
    } else if (type === 'error') {
        icon = '❌';
        textColor = 'text-rose-400';
    } else if (type === 'active') {
        icon = '⏳';
        textColor = 'text-sky-300 animate-pulse';
    }

    step.innerHTML = `<span class="flex-shrink-0">${icon}</span><span class="${textColor}">${text}</span>`;
    container.appendChild(step);
    container.scrollTop = container.scrollHeight;
}

// Comprobación Individual con Modal Paso a Paso
async function startCheckSingleItem(itemId, itemName) {
    openCheckProgressModal(`Comprobando "${itemName}"`, 'Consulta en vivo a Steam Community Market');
    appendProgressStep(`Conectando con la API oficial de Steam...`, 'active');
    
    document.getElementById('progress-bar-fill').style.width = '40%';
    document.getElementById('progress-percent-label').textContent = '40%';
    document.getElementById('progress-status-label').textContent = `Consultando ${itemName}...`;

    try {
        const response = await fetch(`/api/items/${itemId}/run`, { method: 'POST' });
        const data = await response.json();

        document.getElementById('progress-bar-fill').style.width = '100%';
        document.getElementById('progress-percent-label').textContent = '100%';

        if (data.success && data.result && data.result.data) {
            const d = data.result.data;
            const price = d.lowest_price || d.price;
            const curr = d.currency || 'EUR';
            const listings = d.listings_count ? ` (${d.listings_count} en venta)` : '';
            appendProgressStep(`Precio obtenido: ${Number(price).toFixed(2).replace('.', ',')} ${curr}${listings}`, 'success');
            appendProgressStep(`¡Comprobación finalizada! Actualizando página...`, 'success');
            document.getElementById('progress-status-label').textContent = 'Comprobación completada';
            setTimeout(() => { window.location.reload(); }, 1200);
        } else {
            appendProgressStep(`No se pudo obtener el precio en vivo: ${data.error || 'Error de respuesta'}`, 'error');
            document.getElementById('progress-status-label').textContent = 'Error en la comprobación';
        }
    } catch (err) {
        appendProgressStep(`Error de comunicación con el servidor: ${err.message}`, 'error');
        document.getElementById('progress-status-label').textContent = 'Error de red';
    } finally {
        document.getElementById('progress-active-spinner').classList.add('hidden');
        document.getElementById('progress-finish-btn').classList.remove('hidden');
        document.getElementById('progress-modal-close-btn').classList.remove('hidden');
    }
}

// Comprobación Masiva de Todos los Objetos con Streaming SSE
function startCheckAllProgress() {
    openCheckProgressModal('Comprobación Masiva de Precios', 'Comprobando todos los objetos en seguimiento');
    appendProgressStep('Iniciando proceso de comprobación secuencial...', 'info');

    if (currentEventSource) {
        currentEventSource.close();
    }

    currentEventSource = new EventSource('/api/items/check/all/stream');

    currentEventSource.onmessage = function(event) {
        try {
            const data = JSON.parse(event.data);
            
            if (data.type === 'init') {
                document.getElementById('progress-status-label').textContent = `Total a comprobar: ${data.total} objetos`;
            } else if (data.type === 'step_start') {
                const pct = Math.round(((data.current - 0.5) / data.total) * 100);
                document.getElementById('progress-bar-fill').style.width = pct + '%';
                document.getElementById('progress-percent-label').textContent = pct + '%';
                document.getElementById('progress-status-label').textContent = `[${data.current}/${data.total}] ${data.name}...`;
                appendProgressStep(`Consultando: ${data.name}`, 'active');
            } else if (data.type === 'step_done') {
                const pct = Math.round((data.current / data.total) * 100);
                document.getElementById('progress-bar-fill').style.width = pct + '%';
                document.getElementById('progress-percent-label').textContent = pct + '%';
                appendProgressStep(data.message, data.success ? 'success' : 'error');
            } else if (data.type === 'finished') {
                document.getElementById('progress-bar-fill').style.width = '100%';
                document.getElementById('progress-percent-label').textContent = '100%';
                document.getElementById('progress-status-label').textContent = '¡Comprobación masiva finalizada!';
                appendProgressStep(`¡Comprobación masiva completada! Actualizando panel...`, 'success');
                
                document.getElementById('progress-active-spinner').classList.add('hidden');
                document.getElementById('progress-finish-btn').classList.remove('hidden');
                document.getElementById('progress-modal-close-btn').classList.remove('hidden');
                
                currentEventSource.close();
                currentEventSource = null;
                setTimeout(() => { window.location.reload(); }, 1200);
            }
        } catch (e) {
            console.error('Error parseando SSE:', e);
        }
    };

    currentEventSource.onerror = function(err) {
        console.error('Error en SSE:', err);
        appendProgressStep('Finalizado el flujo de comprobaciones.', 'info');
        document.getElementById('progress-active-spinner').classList.add('hidden');
        document.getElementById('progress-finish-btn').classList.remove('hidden');
        document.getElementById('progress-modal-close-btn').classList.remove('hidden');
        if (currentEventSource) {
            currentEventSource.close();
            currentEventSource = null;
        }
    };
}
