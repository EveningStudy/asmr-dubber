import { $, $$, guard } from './session.js';

let opener = null;

export function closeMenus() {
  $$('.menu').forEach((menu) => (menu.hidden = true));
  opener?.setAttribute('aria-expanded', 'false');
  opener = null;
}

// Below the button and inside the window; above it when there is no room.
export function openMenu(menu, button) {
  closeMenus();
  menu.hidden = false;
  const at = button.getBoundingClientRect();
  const box = menu.getBoundingClientRect();
  const left = at.left + box.width > window.innerWidth - 8 ? at.right - box.width : at.left;
  const below = at.bottom + 6 + box.height <= window.innerHeight - 8;
  menu.style.left = `${Math.max(8, left)}px`;
  menu.style.top = `${below ? at.bottom + 6 : Math.max(8, at.top - box.height - 6)}px`;
  opener = button;
  button.setAttribute('aria-expanded', 'true');
}

export function initializeMenus() {
  document.addEventListener(
    'click',
    (event) => {
      const button = event.target.closest('[data-menu]');
      if (!button) {
        // The chosen entry still receives this click; only the menu goes away.
        if (opener && (event.target.closest('.menu button') || !event.target.closest('.menu'))) closeMenus();
        return;
      }
      const again = opener === button;
      closeMenus();
      if (!again) openMenu($(`#${button.dataset.menu}`), button);
    },
    true,
  );
  document.addEventListener('click', (event) => {
    const button = event.target.closest('[data-segment] button');
    if (!button) return;
    for (const other of button.parentElement.children) {
      other.classList.toggle('on', other === button);
      other.setAttribute('aria-pressed', String(other === button));
    }
    button.parentElement.dispatchEvent(new Event('segment'));
  });
  document.addEventListener('keydown', (event) => {
    if (!opener) return;
    if (event.key === 'Escape') {
      const button = opener;
      closeMenus();
      button.focus();
      event.stopPropagation();
    }
    if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
    event.preventDefault();
    const items = $$('.menu:not([hidden]) button:not(:disabled, [hidden])');
    const step = event.key === 'ArrowDown' ? 1 : -1;
    items[(items.indexOf(document.activeElement) + step + items.length) % items.length]?.focus();
  }, true);
  window.addEventListener('blur', closeMenus);
  window.addEventListener('resize', closeMenus);
}

// A menu whose entries depend on the row it was opened from: [label, action, { danger }] or null for a line.
export function popup(button, entries) {
  let menu = $('#popup');
  if (!menu) {
    menu = document.createElement('div');
    menu.id = 'popup';
    menu.className = 'menu';
    document.body.append(menu);
  }
  menu.replaceChildren(
    ...entries.map((entry) => {
      if (!entry) return document.createElement('hr');
      const [label, action, { danger = false, disabled = false } = {}] = entry;
      const item = document.createElement('button');
      item.textContent = label;
      item.disabled = disabled;
      item.classList.toggle('danger', danger);
      item.onclick = guard(action);
      return item;
    }),
  );
  openMenu(menu, button);
}
