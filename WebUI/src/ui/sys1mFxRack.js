import { FxFaceplateModal, FxRackChassisPanel, MultiBusFxRackModal } from '@abdsynths/shared/components';

const clamp01 = (v) => Math.max(0, Math.min(1, Number(v) || 0));

export function createSys1mFxRackController(bridge, getLocale) {
  let panel = null;
  let faceplate = null;
  let topoModal = null;
  const saved = [{ tone: 64, crusher: 0 }, 45, 45];
  const bypassed = [false, false, false];
  const num = (k, def = 0) => {
    const v = Number(bridge.getParam?.(k));
    return Number.isFinite(v) ? v : def;
  };

  const getBays = () => [
    { algoId: 'roland_sys1m_tone_crusher', engine: 96, name: 'Roland SYSTEM-1m Tone / Crusher', p1Key: 'amp_tone', p2Key: 'amp_crusher' },
    { algoId: 'roland_sys1m_delay', engine: 97, name: 'Roland SYSTEM-1m ACB Delay', mixKey: 'delay_level', p1Key: 'delay_type', p2Key: 'delay_time' },
    { algoId: 'roland_sys1m_reverb', engine: 98, name: 'Roland SYSTEM-1m ACB Reverb', mixKey: 'reverb_level', p1Key: 'reverb_type', p2Key: 'reverb_predelay' },
  ];

  const readSlots = () => [
    {
      slot: 0, engine: 96, algoId: 'roland_sys1m_tone_crusher', name: 'Roland SYSTEM-1m Tone / Crusher',
      bypass: bypassed[0], mix: bypassed[0] ? 0 : 1,
      p1: num('amp_tone', 64) / 127, p2: num('amp_crusher', 0) / 127, chainTarget: -1,
    },
    {
      slot: 1, engine: 97, algoId: 'roland_sys1m_delay', name: 'Roland SYSTEM-1m ACB Delay',
      bypass: bypassed[1], mix: num('delay_level', 0) / 127,
      p1: num('delay_type', 2) / 2, p2: (num('delay_time', 214) - 15) / 785, chainTarget: -1,
    },
    {
      slot: 2, engine: 98, algoId: 'roland_sys1m_reverb', name: 'Roland SYSTEM-1m ACB Reverb',
      bypass: bypassed[2], mix: num('reverb_level', 0) / 127,
      p1: num('reverb_type', 2) / 4, p2: num('reverb_predelay', 12) / 100, chainTarget: -1,
    },
  ];

  const MAPS = [
    {
      tone: ['amp_tone', 0, 127, 64, true],
      crusher: ['amp_crusher', 0, 127, 0, true],
    },
    {
      delayType: ['delay_type', 0, 2, 2, true],
      delayTime: ['delay_time', 15, 785, 214, true],
      delayLpf: ['delay_lpf', 400, 2600, 2200, true],
      delayLevel: ['delay_level', 0, 127, 0, true],
    },
    {
      reverbType: ['reverb_type', 0, 4, 2, true],
      preDelay: ['reverb_predelay', 0, 100, 12, true],
      reverbLevel: ['reverb_level', 0, 127, 0, true],
    },
  ];

  function buildFaceplateBridge(bayIdx, b) {
    const map = MAPS[bayIdx] || {};
    const readNorm = (key) => {
      const d = map[key];
      if (!d) return bypassed[bayIdx] ? 0 : 1;
      return clamp01((num(d[0], d[3]) - d[1]) / d[2]);
    };
    const writeNorm = (key, val) => {
      const d = map[key];
      if (!d) return;
      const raw = d[1] + clamp01(val) * d[2];
      bridge.setParam?.(d[0], d[4] ? Math.round(raw) : raw);
    };
    return {
      getDescriptor: () => ({ algoId: b.algoId, name: b.name }),
      getSlotAlgoId: () => b.algoId,
      getParam: readNorm,
      setParam: writeNorm,
      getSlotParam: (_idx, key) => readNorm(key),
      setSlotParam: (_idx, key, val) => writeNorm(key, val),
      isBypassed: () => bypassed[bayIdx],
      muteSendBus: (_idx, muted) => toggleBypass(bayIdx, muted),
    };
  }

  const openFaceplate = (bayIdx) => {
    const b = getBays()[bayIdx];
    if (!b) return;
    if (!faceplate) faceplate = new FxFaceplateModal({ locale: getLocale() });
    faceplate.open(bayIdx, b.algoId, b.name, buildFaceplateBridge(bayIdx, b));
  };

  const toggleBypass = (bayIdx, nextBypass) => {
    const b = getBays()[bayIdx];
    if (!b) return;
    bridge.beginGesture?.(`fx-bay-${bayIdx}`);
    bypassed[bayIdx] = Boolean(nextBypass);
    if (b.mixKey) {
      if (bypassed[bayIdx]) { saved[bayIdx] = num(b.mixKey, 45); bridge.setParam?.(b.mixKey, 0); }
      else bridge.setParam?.(b.mixKey, saved[bayIdx] > 1 ? saved[bayIdx] : 45);
    } else if (bayIdx === 0) {
      if (bypassed[0]) {
        saved[0] = { tone: num('amp_tone', 64), crusher: num('amp_crusher', 0) };
        bridge.setParam?.('amp_tone', 64); bridge.setParam?.('amp_crusher', 0);
      } else {
        bridge.setParam?.('amp_tone', saved[0]?.tone ?? 64);
        bridge.setParam?.('amp_crusher', saved[0]?.crusher ?? 0);
      }
    }
    bridge.endGesture?.(`fx-bay-${bayIdx}`);
    sync();
  };

  const openTopology = () => {
    if (!topoModal) {
      topoModal = new MultiBusFxRackModal({
        inputMode: 'single', enableSidechainConfig: false, locale: getLocale(),
        initialTopology: 0, initialSendTargets: [0, 1, 2, -1],
        getRackSlots: readSlots, onOpenFaceplate: openFaceplate,
        bridge: { setTopology: () => {}, setBusMute: (i, m) => toggleBypass(i, m) },
      });
    }
    topoModal.toggle();
  };

  function mount(hostEl) {
    if (!hostEl) return;
    panel = new FxRackChassisPanel(hostEl, {
      orientation: 'horizontal', slotCount: 3, collapsible: true, initialCollapsed: true,
      inputMode: 'single', lockedSlots: true, showTopology: true,
      collapsedLabel: 'ROLAND SYSTEM-1m FX RACK (TONE/CRUSHER · DELAY · REVERB)',
      locale: getLocale(), getSlots: readSlots,
      onOpenTopology: openTopology,
      onOpenFaceplate: openFaceplate,
      onToggleBypass: toggleBypass,
      onChangeSlotMix: (bayIdx, mix01) => {
        const b = getBays()[bayIdx];
        if (!b?.mixKey) return;
        bypassed[bayIdx] = false;
        const val = Math.round(clamp01(mix01) * 127);
        saved[bayIdx] = val;
        bridge.setParam?.(b.mixKey, val);
      },
    });
  }

  function sync() { panel?.setSlots?.(readSlots()); }
  function toggle() { panel?.toggle?.(); }
  function setLocale(loc) { panel?.setLocale?.(loc); faceplate?.setLocale?.(loc); topoModal?.setLocale?.(loc); }
  function destroy() { topoModal?.destroy?.(); topoModal = null; faceplate?.destroy?.(); faceplate = null; panel?.destroy?.(); panel = null; }
  return { mount, sync, openTopology, toggle, setLocale, destroy };
}
