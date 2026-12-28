import { PatchCableManager, createPortSocket } from '@abdsynths/shared/components/PatchCables/index.js';
import { t } from '../i18n/index.js';

const OUT_PORTS = [
  { port: 'osc1_out', idx: 1, label: 'OSC 1 OUT', signal: 'audio' },
  { port: 'osc2_out', idx: 2, label: 'OSC 2 OUT', signal: 'audio' },
  { port: 'mix_out', idx: 3, label: 'MIX OUT', signal: 'audio' },
  { port: 'lfo_out', idx: 4, label: 'LFO OUT', signal: 'cv' },
  { port: 'penv_out', idx: 5, label: 'P.ENV OUT', signal: 'cv' },
  { port: 'fenv_out', idx: 6, label: 'F.ENV OUT', signal: 'cv' },
  { port: 'aenv_out', idx: 7, label: 'A.ENV OUT', signal: 'cv' },
  { port: 'main_out', idx: 8, label: 'MAIN OUT', signal: 'audio' },
];

const IN_PORTS = [
  { port: 'osc1_sync_in', paramKey: 'jack_osc1_sync_in', label: 'O1 SYNC IN', signal: 'cv' },
  { port: 'ring_in', paramKey: 'jack_ring_in', label: 'RING IN', signal: 'audio' },
  { port: 'ext_in', paramKey: 'jack_ext_in', label: 'EXT IN', signal: 'audio' },
  { port: 'filter_lfo_in', paramKey: 'jack_filter_lfo_in', label: 'FLT LFO IN', signal: 'cv' },
  { port: 'filter_env_in', paramKey: 'jack_filter_env_in', label: 'FLT ENV IN', signal: 'cv' },
  { port: 'amp_env_in', paramKey: 'jack_amp_env_in', label: 'AMP ENV IN', signal: 'cv' },
  { port: 'lfo_sync_in', paramKey: 'jack_lfo_sync_in', label: 'LFO SYNC IN', signal: 'cv' },
];

const OUT_BY_PORT = new Map(OUT_PORTS.map((o) => [o.port, o]));
const OUT_BY_IDX = new Map(OUT_PORTS.map((o) => [o.idx, o]));
const IN_BY_PORT = new Map(IN_PORTS.map((i) => [i.port, i]));

export function mountSys1mPatchbayStrip(hostEl, bridge, getLocale = () => 'es') {
  const wrap = document.createElement('section');
  wrap.className = 'abd-kit-card sys1m-patchbay';
  wrap.dataset.monoActive = 'false';

  const head = document.createElement('div');
  head.className = 'sys1m-patchbay-head';
  const titleEl = document.createElement('span');
  titleEl.className = 'sys1m-patchbay-title';
  const actions = document.createElement('div');
  actions.className = 'sys1m-patchbay-actions';

  const monoBtn = document.createElement('button');
  monoBtn.type = 'button';
  monoBtn.className = 'abd-engine-btn sys1m-mono-pill';
  monoBtn.setAttribute('aria-pressed', 'false');
  monoBtn.addEventListener('click', () => {
    const cur = Math.round(bridge?.getParam?.('voice_mode') ?? 0);
    bridge?.beginGesture?.('voice_mode');
    bridge?.setParam?.('voice_mode', cur === 1 ? 0 : 1);
    bridge?.endGesture?.('voice_mode');
  });

  const clearBtn = document.createElement('button');
  clearBtn.type = 'button';
  clearBtn.className = 'abd-engine-btn';
  clearBtn.addEventListener('click', () => {
    for (const ip of IN_PORTS) {
      bridge?.beginGesture?.(ip.paramKey);
      bridge?.setParam?.(ip.paramKey, 0);
      bridge?.endGesture?.(ip.paramKey);
    }
  });

  const hideBtn = document.createElement('button');
  hideBtn.type = 'button';
  hideBtn.className = 'abd-engine-btn';
  actions.append(monoBtn, clearBtn, hideBtn);
  head.append(titleEl, actions);

  const rails = document.createElement('div');
  rails.className = 'sys1m-patchbay-rails';
  const outGroup = document.createElement('div');
  outGroup.className = 'sys1m-jack-group';
  const inGroup = document.createElement('div');
  inGroup.className = 'sys1m-jack-group';

  const portTypes = new Map();
  for (const o of OUT_PORTS) {
    const id = `sys1m.${o.port}`;
    portTypes.set(id, o.signal);
    outGroup.appendChild(createPortSocket({ id, direction: 'out', signal: o.signal, label: o.label, tag: 'button' }).el);
  }
  for (const ip of IN_PORTS) {
    const id = `sys1m.${ip.port}`;
    portTypes.set(id, ip.signal);
    inGroup.appendChild(createPortSocket({ id, direction: 'in', signal: ip.signal, label: ip.label, tag: 'button' }).el);
  }

  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('class', 'sys1m-patchbay-svg');
  svg.setAttribute('aria-hidden', 'true');
  rails.append(outGroup, inGroup, svg);
  wrap.append(head, rails);
  hostEl.appendChild(wrap);

  let syncing = false;
  const mgr = new PatchCableManager({
    svg,
    rackWrap: rails,
    onStateChange: () => {
      if (syncing) return;
      for (const ip of IN_PORTS) {
        const cable = mgr.findCableByTo(`sys1m.${ip.port}`);
        const outPort = cable ? OUT_BY_PORT.get(cable.from?.port) : null;
        const targetVal = outPort ? outPort.idx : 0;
        if (Math.round(bridge?.getParam?.(ip.paramKey) ?? 0) !== targetVal) {
          bridge?.beginGesture?.(ip.paramKey);
          bridge?.setParam?.(ip.paramKey, targetVal);
          bridge?.endGesture?.(ip.paramKey);
        }
      }
      mgr.render();
    },
  });
  mgr.portTypes = portTypes;
  mgr.attach();

  hideBtn.addEventListener('click', () => {
    const hidden = mgr.toggleCables();
    hideBtn.textContent = t(hidden ? 'patchbay.show' : 'patchbay.hide');
  });

  const refreshLabels = () => {
    void getLocale();
    titleEl.textContent = t('patchbay.title');
    monoBtn.textContent = t('patchbay.monoBtn');
    clearBtn.textContent = t('patchbay.clear');
    hideBtn.textContent = t(mgr.cablesHidden ? 'patchbay.show' : 'patchbay.hide');
  };

  const readParam = (key) => {
    const direct = bridge?.getParam?.(key);
    if (Number.isFinite(Number(direct))) return Number(direct);
    const st = bridge?.getState?.() || {};
    const fromParams = st.params?.[key] ?? st[key];
    return Number.isFinite(Number(fromParams)) ? Number(fromParams) : 0;
  };

  const syncFromBridge = () => {
    const isMono = Math.round(readParam('voice_mode')) === 1;
    wrap.dataset.monoActive = isMono ? 'true' : 'false';
    monoBtn.setAttribute('aria-pressed', isMono ? 'true' : 'false');
    monoBtn.title = t(isMono ? 'patchbay.monoHint' : 'patchbay.polyHint');

    syncing = true;
    mgr.cables.clear();
    for (const ip of IN_PORTS) {
      const idx = Math.round(readParam(ip.paramKey));
      const out = OUT_BY_IDX.get(idx);
      if (out) mgr.addCable('sys1m', out.port, 'sys1m', ip.port, null, false);
    }
    syncing = false;
    mgr.render();
  };

  const ro = typeof ResizeObserver === 'function' ? new ResizeObserver(() => mgr.render()) : null;
  ro?.observe(rails);
  if (typeof requestAnimationFrame === 'function') requestAnimationFrame(() => mgr.render());

  refreshLabels();
  syncFromBridge();

  return {
    el: wrap,
    syncFromBridge,
    setLocale: refreshLabels,
    destroy: () => { ro?.disconnect(); mgr.detach(); wrap.remove(); },
  };
}
