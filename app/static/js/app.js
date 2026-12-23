(() => {
  'use strict';

  const root = document.documentElement;
  const themeKey = 'kiosstok-theme';
  let i18n = {};
  try {
    const raw = document.getElementById('kiosstok-i18n')?.textContent;
    if (raw) i18n = JSON.parse(raw);
  } catch (_) { /* Fallback to defaults below. */ }

  const msg = (key, fallback, vars = {}) => {
    let text = i18n[key] || fallback;
    Object.entries(vars).forEach(([k, v]) => {
      text = text.replace(`{${k}}`, String(v));
    });
    return text;
  };

  function applyTheme(theme) {
    const nextTheme = theme === 'dark' ? 'dark' : 'light';
    root.setAttribute('data-theme', nextTheme);
    try { localStorage.setItem(themeKey, nextTheme); } catch (_) { /* Storage may be unavailable. */ }

    document.querySelectorAll('[data-theme-value]').forEach((button) => {
      const active = button.dataset.themeValue === nextTheme;
      button.classList.toggle('active', active);
      button.setAttribute('aria-pressed', active ? 'true' : 'false');
    });
    document.querySelectorAll('[data-theme-toggle]').forEach((button) => {
      const icon = button.querySelector('i');
      if (icon) icon.className = nextTheme === 'light' ? 'bi bi-moon-stars' : 'bi bi-sun';
      button.setAttribute(
        'aria-label',
        nextTheme === 'light'
          ? msg('switchToDark', 'Switch to dark mode')
          : msg('switchToLight', 'Switch to light mode')
      );
    });
  }

  applyTheme(root.getAttribute('data-theme'));
  document.addEventListener('click', (event) => {
    const themeChoice = event.target.closest('[data-theme-value]');
    if (themeChoice) applyTheme(themeChoice.dataset.themeValue);
    const themeToggle = event.target.closest('[data-theme-toggle]');
    if (themeToggle) applyTheme(root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark');

    const passwordToggle = event.target.closest('[data-password-toggle]');
    if (passwordToggle) {
      const input = document.getElementById(passwordToggle.dataset.passwordToggle);
      if (input) {
        const reveal = input.type === 'password';
        input.type = reveal ? 'text' : 'password';
        passwordToggle.innerHTML = `<i class="bi ${reveal ? 'bi-eye-slash' : 'bi-eye'}"></i>`;
        passwordToggle.setAttribute(
          'aria-label',
          reveal ? msg('hidePassword', 'Hide password') : msg('showPassword', 'Show password')
        );
      }
    }

    const addVariant = event.target.closest('[data-add-variant]');
    if (addVariant) addVariantRow();
    const removeNew = event.target.closest('[data-remove-new-variant]');
    if (removeNew) {
      const row = removeNew.closest('[data-variant-row]');
      if (row) row.remove();
      updateVariantSummary();
    }
  });

  document.addEventListener('change', (event) => {
    if (event.target.matches('[data-remove-variant]')) {
      const row = event.target.closest('[data-variant-row]');
      if (row) row.classList.toggle('marked-remove', event.target.checked);
      updateVariantSummary();
    }
    if (event.target.matches('[data-variant-select], input[name="update_type"], #adjustment_direction')) {
      updateStockPreview();
    }
  });

  document.addEventListener('input', (event) => {
    if (event.target.closest('[data-product-form]')) updateVariantSummary();
    if (event.target.matches('[data-stock-quantity]')) updateStockPreview();
  });

  const deleteModal = document.getElementById('deleteProductModal');
  if (deleteModal) {
    deleteModal.addEventListener('show.bs.modal', (event) => {
      const trigger = event.relatedTarget;
      if (!trigger) return;
      const url = trigger.getAttribute('data-delete-url') || '';
      const name = trigger.getAttribute('data-delete-name') || '';
      const form = document.getElementById('deleteProductForm');
      const body = deleteModal.querySelector('[data-delete-modal-body]');
      if (form) form.setAttribute('action', url);
      if (body) {
        const tpl = body.getAttribute('data-template') || '';
        body.textContent = tpl.replace('__NAME__', name);
      }
    });
  }

  function addVariantRow() {
    const template = document.getElementById('variant-row-template');
    const holder = document.getElementById('variant-rows');
    if (!template || !holder) return;
    holder.appendChild(template.content.cloneNode(true));
    updateVariantSummary();
    const newInput = holder.querySelector('[data-variant-row]:last-child input[name="variant_name[]"]');
    if (newInput) newInput.focus();
  }

  function updateVariantSummary() {
    const holder = document.getElementById('variant-rows');
    if (!holder) return;
    const rows = [...holder.querySelectorAll('[data-variant-row]')].filter((row) => {
      const remove = row.querySelector('[data-remove-variant]');
      return !remove || !remove.checked;
    });
    const countTarget = document.querySelector('[data-variant-count]');
    const stockTarget = document.querySelector('[data-opening-total]');
    if (countTarget) countTarget.textContent = String(rows.length);
    if (stockTarget) {
      const total = rows.reduce((sum, row) => {
        const id = row.querySelector('input[name="variant_id[]"]')?.value;
        if (id) return sum;
        const input = row.querySelector('input[name="opening_stock[]"]');
        const value = Number(input?.value || 0);
        return sum + (Number.isFinite(value) ? value : 0);
      }, 0);
      stockTarget.textContent = total.toLocaleString(undefined, { maximumFractionDigits: 2 });
    }
  }
  updateVariantSummary();

  function updateStockPreview() {
    const form = document.querySelector('[data-stock-form]');
    if (!form) return;
    const variantSelect = form.querySelector('[data-variant-select]');
    const selected = variantSelect?.selectedOptions[0];
    const type = form.querySelector('input[name="update_type"]:checked')?.value || 'STOCK_IN';
    const qty = Number(form.querySelector('[data-stock-quantity]')?.value || 0);
    const direction = form.querySelector('#adjustment_direction')?.value || 'increase';
    const adjustmentField = form.querySelector('[data-adjustment-field]');
    const noteRequired = form.querySelector('[data-note-required]');
    const noteInput = form.querySelector('#notes');
    const unit = selected?.dataset.unit || msg('unitDefault', 'unit(s)');
    const before = Number(selected?.dataset.current || 0);
    const product = selected?.dataset.product || msg('previewSelect', 'Select a variant');
    const variant = selected?.dataset.variant || msg('previewSelectDesc', 'Choose a product variant to see its stock.');

    if (adjustmentField) adjustmentField.hidden = type !== 'ADJUSTMENT';
    if (noteRequired) noteRequired.hidden = type !== 'ADJUSTMENT';
    if (noteInput) noteInput.required = type === 'ADJUSTMENT';
    const unitLabel = form.querySelector('[data-quantity-unit]');
    if (unitLabel) unitLabel.textContent = unit;

    let change = 0;
    if (qty > 0 && Number.isFinite(qty)) {
      if (type === 'SOLD') change = -qty;
      else if (type === 'ADJUSTMENT' && direction === 'decrease') change = -qty;
      else change = qty;
    }
    const after = before + change;
    const sign = change > 0 ? '+' : '';
    const fmt = (n) => Number.isInteger(n) ? String(n) : n.toFixed(2).replace(/0+$/, '').replace(/\.$/, '');
    const beforeTarget = form.querySelector('[data-preview-before]');
    const changeTarget = form.querySelector('[data-preview-change]');
    const afterTarget = form.querySelector('[data-preview-after]');
    const productTarget = form.querySelector('[data-preview-product]');
    const variantTarget = form.querySelector('[data-preview-variant]');
    const status = form.querySelector('[data-preview-status]');
    if (productTarget) productTarget.textContent = product;
    if (variantTarget) variantTarget.textContent = selected?.value ? `${variant} · ${unit}` : msg('previewSelectDesc', 'Choose a product variant to see its stock.');
    if (beforeTarget) beforeTarget.textContent = selected?.value ? `${fmt(before)} ${unit}` : '—';
    if (changeTarget) {
      changeTarget.textContent = selected?.value && qty > 0 ? `${sign}${fmt(change)} ${unit}` : '—';
      changeTarget.className = change > 0 ? 'amount-positive' : change < 0 ? 'amount-negative' : '';
    }
    if (afterTarget) afterTarget.textContent = selected?.value && qty > 0 ? `${fmt(after)} ${unit}` : '—';

    if (status) {
      status.classList.remove('invalid');
      let message = msg('previewHint', 'Complete the form to preview the stock change.');
      let icon = 'bi-info-circle';
      if (!selected?.value) {
        message = msg('previewSelectHint', 'Select a product variant to preview its stock.');
      } else if (type === 'INITIAL' && before !== 0) {
        message = msg('previewInitialInvalid', 'Initial stock can only be recorded once for a new variant.');
        icon = 'bi-exclamation-triangle';
        status.classList.add('invalid');
      } else if (qty > 0 && after < 0) {
        message = msg('previewInsufficient', 'Not enough stock. Available balance is {available} {unit}.', {
          available: fmt(before),
          unit,
        });
        icon = 'bi-exclamation-triangle';
        status.classList.add('invalid');
      } else if (qty > 0) {
        message = msg('previewValid', 'Preview looks valid. The stock balance and history will be saved together.');
        icon = 'bi-check-circle';
      }
      status.innerHTML = `<i class="bi ${icon}"></i><span>${message}</span>`;
    }
  }
  updateStockPreview();

  // Show platform-appropriate search shortcut (⌘ K on Apple devices, Ctrl K on Windows/Linux).
  const shortcutEl = document.querySelector('[data-search-shortcut]');
  if (shortcutEl) {
    const platform = (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || navigator.userAgent || '';
    const isApple = /mac|iphone|ipad|ipod/i.test(platform);
    shortcutEl.textContent = isApple ? '⌘ K' : 'Ctrl K';
  }

  // Ctrl/Command + K focuses the global product search.
  document.addEventListener('keydown', (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
      const search = document.querySelector('.global-search input');
      if (search) { event.preventDefault(); search.focus(); }
    }
  });
})();
