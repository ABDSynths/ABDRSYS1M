import { mountKitBlockGroup, UnitBindingScope } from '@abdsynths/shared/components/unit-kit';
import { SYS1M_BLOCK_ROWS } from './sys1mBlocks.js';
import { SYS1M_UNIT_ID } from './sys1mBlockDrawer.js';
import { mountSys1mPatchbayStrip } from './sys1mPatchbayStrip.js';

export function createSys1mPanel(container, bridge, options = {}) {
  const scope = new UnitBindingScope();
  let locale = options.locale === 'en' ? 'en' : 'es';

  const faceplate = document.createElement('section');
  faceplate.className = 'sys1m-faceplate';
  faceplate.innerHTML = `
    <header class="sys1m-faceplate-header">
      <div class="sys1m-faceplate-title-group">
        <img class="sys1m-faceplate-thumb" src="./assets/models/thumbs/roland-system1m.webp" alt="Roland SYSTEM-1m" />
        <span class="sys1m-faceplate-badge">SYSTEM-1m</span>
        <span class="sys1m-faceplate-sub">4-VOICE ACB PLUG-OUT // SEMI-MODULAR SYNTHESIZER</span>
      </div>
      <div class="sys1m-faceplate-meta">
        <span class="sys1m-faceplate-flow">PATCHBAY (MONO) -&gt; OSC 1/2 + SUB -&gt; 24/12dB ZDF VCF -&gt; AMP + FX</span>
        <button type="button" class="abd-engine-btn sys1m-faceplate-toggle" data-action="toggle-faceplate" aria-pressed="false">FRONTAL</button>
      </div>
    </header>
    <div class="sys1m-faceplate-banner" hidden>
      <img class="sys1m-faceplate-hero" src="./assets/models/roland-system1m.webp" alt="Roland SYSTEM-1m Faceplate" />
    </div>`;
  container.appendChild(faceplate);
  const toggleBtn = faceplate.querySelector('[data-action="toggle-faceplate"]');
  const bannerEl = faceplate.querySelector('.sys1m-faceplate-banner');
  const updateToggleLabel = () => {
    if (toggleBtn) toggleBtn.textContent = locale === 'en' ? 'FACEPLATE' : 'FRONTAL';
  };
  updateToggleLabel();
  toggleBtn?.addEventListener('click', () => {
    if (!bannerEl) return;
    bannerEl.hidden = !bannerEl.hidden;
    toggleBtn.setAttribute('aria-pressed', String(!bannerEl.hidden));
  });

  const blockGroups = [];
  let lastGrid = faceplate;

  for (const row of SYS1M_BLOCK_ROWS) {
    const grid = document.createElement('div');
    grid.className = 'abd-kit-grid abd-kit-grid--blocks sys1m-blocks-grid';
    grid.dataset.row = row.row;
    faceplate.appendChild(grid);
    lastGrid = grid;
    const grp = mountKitBlockGroup(grid, scope, bridge, row.sections, {
      unitId: options.unitId || SYS1M_UNIT_ID,
      locale,
      onOpenDrawer: options.onOpenDrawer,
    });
    grp.evaluateConditions(bridge?.getState?.() || {});
    blockGroups.push(grp);
  }

  const patchbay = mountSys1mPatchbayStrip(lastGrid, bridge, () => locale);

  const syncFromBridge = () => {
    const st = bridge?.getState?.() || {};
    scope.sync(st, bridge);
    for (const grp of blockGroups) grp.evaluateConditions(st);
    patchbay.syncFromBridge();
  };

  syncFromBridge();
  const unsub = bridge?.onStateChange?.(() => syncFromBridge());

  return {
    el: faceplate,
    blockGroups,
    patchbay,
    syncFromBridge,
    setLocale: (nextLoc) => {
      locale = nextLoc === 'en' ? 'en' : 'es';
      updateToggleLabel();
      for (const grp of blockGroups) grp.setLocale?.(locale);
      patchbay.setLocale(locale);
    },
    destroy: () => {
      unsub?.();
      patchbay.destroy();
      for (const grp of blockGroups) grp.destroy?.();
      scope.destroy();
      faceplate.remove();
    },
  };
}
