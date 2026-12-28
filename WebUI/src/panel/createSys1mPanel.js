import { mountFaceplatePatchOverlay, mountKitBlockGroup, UnitBindingScope } from '@abdsynths/shared/components/unit-kit';
import { SYS1M_BLOCK_ROWS, SYS1M_IN_PORTS, SYS1M_OUT_PORTS } from './sys1mBlocks.js';
import { SYS1M_UNIT_ID } from './sys1mBlockDrawer.js';
import { t } from '../i18n/index.js';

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
        <button type="button" class="abd-engine-btn sys1m-mono-pill" data-action="toggle-mono" aria-pressed="false"></button>
        <button type="button" class="abd-engine-btn" data-action="clear-cables"></button>
        <button type="button" class="abd-engine-btn" data-action="hide-cables"></button>
        <button type="button" class="abd-engine-btn sys1m-faceplate-toggle" data-action="toggle-faceplate" aria-pressed="false">FRONTAL</button>
      </div>
    </header>
    <div class="sys1m-faceplate-banner" hidden>
      <img class="sys1m-faceplate-hero" src="./assets/models/roland-system1m.webp" alt="Roland SYSTEM-1m Faceplate" />
    </div>`;
  container.appendChild(faceplate);

  const monoBtn = faceplate.querySelector('[data-action="toggle-mono"]');
  const clearBtn = faceplate.querySelector('[data-action="clear-cables"]');
  const hideBtn = faceplate.querySelector('[data-action="hide-cables"]');
  const toggleBtn = faceplate.querySelector('[data-action="toggle-faceplate"]');
  const bannerEl = faceplate.querySelector('.sys1m-faceplate-banner');

  const blockGroups = [];
  for (const row of SYS1M_BLOCK_ROWS) {
    const grid = document.createElement('div');
    grid.className = 'abd-kit-grid abd-kit-grid--blocks sys1m-blocks-grid';
    grid.dataset.row = row.row;
    faceplate.appendChild(grid);
    const grp = mountKitBlockGroup(grid, scope, bridge, row.sections, {
      unitId: options.unitId || SYS1M_UNIT_ID,
      patchInstanceId: 'sys1m',
      locale,
      onOpenDrawer: options.onOpenDrawer,
    });
    grp.evaluateConditions(bridge?.getState?.() || {});
    blockGroups.push(grp);
  }

  const patchOverlay = mountFaceplatePatchOverlay(faceplate, bridge, {
    instanceId: 'sys1m',
    outPorts: SYS1M_OUT_PORTS,
    inPorts: SYS1M_IN_PORTS,
  });

  const updateLabels = () => {
    void locale;
    if (toggleBtn) toggleBtn.textContent = locale === 'en' ? 'FACEPLATE' : 'FRONTAL';
    if (monoBtn) monoBtn.textContent = t('patchbay.monoBtn');
    if (clearBtn) clearBtn.textContent = t('patchbay.clear');
    if (hideBtn) hideBtn.textContent = t(patchOverlay.mgr.cablesHidden ? 'patchbay.show' : 'patchbay.hide');
  };

  toggleBtn?.addEventListener('click', () => {
    if (!bannerEl) return;
    bannerEl.hidden = !bannerEl.hidden;
    toggleBtn.setAttribute('aria-pressed', String(!bannerEl.hidden));
  });
  monoBtn?.addEventListener('click', () => {
    const cur = Math.round(bridge?.getParam?.('voice_mode') ?? 0);
    bridge?.beginGesture?.('voice_mode');
    bridge?.setParam?.('voice_mode', cur === 1 ? 0 : 1);
    bridge?.endGesture?.('voice_mode');
  });
  clearBtn?.addEventListener('click', () => patchOverlay.clearCables());
  hideBtn?.addEventListener('click', () => {
    const hidden = patchOverlay.toggleCables();
    if (hideBtn) hideBtn.textContent = t(hidden ? 'patchbay.show' : 'patchbay.hide');
  });

  const syncFromBridge = () => {
    const st = bridge?.getState?.() || {};
    scope.sync(st, bridge);
    for (const grp of blockGroups) grp.evaluateConditions(st);
    patchOverlay.syncFromBridge();
    const isMono = faceplate.dataset.monoActive === 'true';
    monoBtn?.setAttribute('aria-pressed', isMono ? 'true' : 'false');
    if (monoBtn) monoBtn.title = t(isMono ? 'patchbay.monoHint' : 'patchbay.polyHint');
  };

  updateLabels();
  syncFromBridge();
  const unsub = bridge?.onStateChange?.(() => syncFromBridge());

  return {
    el: faceplate,
    blockGroups,
    patchOverlay,
    syncFromBridge,
    setLocale: (nextLoc) => {
      locale = nextLoc === 'en' ? 'en' : 'es';
      updateLabels();
      for (const grp of blockGroups) grp.setLocale?.(locale);
    },
    destroy: () => {
      unsub?.();
      patchOverlay.destroy();
      for (const grp of blockGroups) grp.destroy?.();
      scope.destroy();
      faceplate.remove();
    },
  };
}
