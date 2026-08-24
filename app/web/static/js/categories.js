/**
 * Módulo de Gestión de Categorías y Colores
 */

function openCategoriesModal() {
    fetch('/api/categories-detailed').then(r => r.json()).then(cats => {
        const container = document.getElementById('categories-list-container');
        if (!container) return;
        container.innerHTML = '';
        cats.forEach(c => {
            const row = document.createElement('div');
            row.className = 'flex items-center justify-between p-2.5 rounded-lg bg-slate-950 border border-slate-800 text-xs';
            const isProtected = (c.name === 'Sin categorizar');
            row.innerHTML = `
                <div class="flex items-center space-x-2">
                    <span class="w-2.5 h-2.5 rounded-full ${c.style.dot}"></span>
                    <span class="font-medium text-slate-200">${c.name}</span>
                </div>
                ${isProtected ? '<span class="text-[10px] text-slate-500 italic">Por defecto</span>' : `
                <div class="flex items-center space-x-1">
                    <button type="button" onclick="openEditCategoryModal('${c.name}', '${c.color}')" class="p-1 text-slate-400 hover:text-sky-400 transition" title="Editar nombre y color">
                        <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z"/></svg>
                    </button>
                    <form action="/web/categories/delete" method="POST" onsubmit="return confirm('¿Eliminar la categoría \\'${c.name}\\'?');" class="inline">
                        <input type="hidden" name="name" value="${c.name}">
                        <button type="submit" class="p-1 text-slate-400 hover:text-rose-400 transition" title="Eliminar">
                            <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/></svg>
                        </button>
                    </form>
                </div>`}
            `;
            container.appendChild(row);
        });
        document.getElementById('categories-modal').classList.remove('hidden');
    });
}

function closeCategoriesModal() {
    document.getElementById('categories-modal').classList.add('hidden');
}

function openEditCategoryModal(name, color) {
    document.getElementById('edit_old_name').value = name;
    document.getElementById('edit_new_name').value = name;
    const sel = document.getElementById('edit_color');
    if (sel) sel.value = color || 'sky';
    document.getElementById('edit-category-modal').classList.remove('hidden');
}

function closeEditCategoryModal() {
    document.getElementById('edit-category-modal').classList.add('hidden');
}
