/**
 * Módulo de Notificaciones Toast y Persistencia Temporal
 */

// Función Global para mostrar Toasts Elegantes con Tamaño Uniforme e Iconos SVG de Tailwind
function showToast(message, type = 'info', duration = 3200) {
    const container = document.getElementById('toast-container');
    if (!container) return;

    const toast = document.createElement('div');
    toast.className = 'pointer-events-auto transform transition-all duration-300 ease-out translate-y-4 opacity-0 flex items-center space-x-3 rounded-xl shadow-2xl border backdrop-blur-md w-[360px] min-w-[360px] max-w-[360px]';
    toast.style.width = '360px';
    toast.style.minWidth = '360px';
    toast.style.maxWidth = '360px';
    toast.style.padding = '12px 20px';
    toast.style.boxSizing = 'border-box';

    let iconSvg = '';
    if (type === 'success') {
        toast.classList.add('bg-slate-900/95', 'text-emerald-200', 'border-emerald-500/50', 'shadow-[0_8px_30px_rgba(16,185,129,0.2)]');
        iconSvg = `<svg class="w-4 h-4 text-emerald-400 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M5 13l4 4L19 7"/></svg>`;
    } else if (type === 'error') {
        toast.classList.add('bg-slate-900/95', 'text-rose-200', 'border-rose-500/50', 'shadow-[0_8px_30px_rgba(244,63,94,0.2)]');
        iconSvg = `<svg class="w-4 h-4 text-rose-400 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M6 18L18 6M6 6l12 12"/></svg>`;
    } else if (type === 'warning') {
        toast.classList.add('bg-slate-900/95', 'text-amber-200', 'border-amber-500/50', 'shadow-[0_8px_30px_rgba(245,158,11,0.2)]');
        iconSvg = `<svg class="w-4 h-4 text-amber-400 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"/></svg>`;
    } else {
        toast.classList.add('bg-slate-900/95', 'text-sky-200', 'border-sky-500/50', 'shadow-[0_8px_30px_rgba(56,189,248,0.2)]');
        iconSvg = `<svg class="w-4 h-4 text-sky-400 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>`;
    }

    toast.innerHTML = `<span class="flex-shrink-0 flex items-center justify-center">${iconSvg}</span><span class="flex-1 leading-snug break-words text-xs font-semibold text-slate-200 tracking-wide">${message}</span>`;
    container.appendChild(toast);

    // Animar entrada
    requestAnimationFrame(() => {
        toast.classList.remove('translate-y-4', 'opacity-0');
        toast.classList.add('translate-y-0', 'opacity-100');
    });

    // Animar salida y eliminar
    setTimeout(() => {
        toast.classList.remove('translate-y-0', 'opacity-100');
        toast.classList.add('translate-y-4', 'opacity-0');
        setTimeout(() => {
            if (toast.parentNode) toast.parentNode.removeChild(toast);
        }, 300);
    }, duration);
}

// Guardar Toast en sessionStorage para mostrarlo tras la recarga
function showToastNextPage(message, type = 'info', duration = 3200) {
    sessionStorage.setItem('pending_toast', JSON.stringify({ message, type, duration }));
}

// Comprobar si hay toasts pendientes al cargar la página
function initPendingToast() {
    const pendingToast = sessionStorage.getItem('pending_toast');
    if (pendingToast) {
        try {
            const data = JSON.parse(pendingToast);
            showToast(data.message, data.type, data.duration);
        } catch (e) {
            console.error("Error al analizar toast pendiente:", e);
        }
        sessionStorage.removeItem('pending_toast');
    }
}
