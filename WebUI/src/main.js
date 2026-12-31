import '@abdsynths/midi-keyb/keyboard.css';
import { createKeyboard } from '@abdsynths/midi-keyb';
import '@abdsynths/shared/styles';
import '@abdsynths/shared/rack-kit/styles/rack-tokens.css';
import '@abdsynths/shared/rack-kit/styles/module-chassis.css';
import './styles/abdrsys1m-standalone.css';

import { mountStandaloneSynthApp } from '@abdsynths/shared/standalone-host';
import rolandSystem1mContract from '@abdsynths/shared/contracts/roland_system1m.json';
import manifest from '../../synth.manifest.json';
import { PARAMETERS_SPEC } from './contracts/registry.gen.js';
import { createSys1mBridge } from './bridge/abdrsys1mBridge.js';
import { createSys1mBlockDrawer, SYS1M_UNIT_ID } from './panel/sys1mBlockDrawer.js';
import { createSys1mPanel } from './panel/createSys1mPanel.js';
import { createSys1mModularBayController } from './ui/sys1mModularBay.js';
import { createSys1mFxRackController } from './ui/sys1mFxRack.js';
import { attachPrmDropRouter, triggerPrmExportDownload, triggerPrmImportPicker } from './ui/prmIo.js';
import * as i18n from './i18n/index.js';

export async function mountStandaloneSys1m(rootEl, options = {}) {
  if (typeof localStorage !== 'undefined' && localStorage.getItem('abdrsys1m.themeFamily') === 'audiolab') {
    localStorage.removeItem('abdrsys1m.themeFamily');
  }
  let drawer = null;
  let detachDrop = null;
  let localeRef = 'es';
  const app = await mountStandaloneSynthApp(rootEl, {
    manifest,
    createBridge: createSys1mBridge,
    createPanel: (el, br, opts) => {
      localeRef = opts.locale || 'es';
      drawer = createSys1mBlockDrawer(br, () => localeRef, () => app?.panel?.syncFromBridge?.());
      detachDrop = attachPrmDropRouter(el, { bridge: br });
      return createSys1mPanel(el, br, {
        ...opts,
        unitId: SYS1M_UNIT_ID,
        onOpenDrawer: (spec, api, inst) => drawer.openBlock(spec, api, inst),
      });
    },
    createModularBay: createSys1mModularBayController,
    createFxRack: createSys1mFxRackController,
    openBankModal: (opts) => import('./ui/bankSetup.js').then((m) => m.openSys1mUnifiedBankModal(opts)),
    hardwareContract: rolandSystem1mContract,
    parameters: PARAMETERS_SPEC.parameters,
    i18n,
    maxVoices: 4,
    aboutRepo: 'ABDSynths/ABDRSYS1M',
    aboutVersion: '0.1.1',
    aboutImageSrc: './assets/models/roland-system1m.webp',
    keyboardSpecs: {
      footerClass: 'sys1m-keyboard-footer',
      createKeyboardFn: (o) => createKeyboard(o),
      tuneSpec: { key: 'transpose_st', label: 'Trans', labelEs: 'Trans', min: -24, max: 24, defaultValue: 0, bipolar: true },
      panSpec: { key: 'master_pan', label: 'Pan', labelEs: 'Pan', min: -100, max: 100, defaultValue: 0, bipolar: true },
      volumeSpec: { key: 'master_volume', label: 'Level', labelEs: 'Volumen', min: 0, max: 100, defaultValue: 78.7 },
    },
    randomizeParams: [
      { key: 'lpf_cutoff', min: 120, max: 14000, step: 1 },
      { key: 'lpf_res', min: 0, max: 85, step: 1 },
      { key: 'osc1_color', min: 0, max: 100, step: 1 },
      { key: 'filter_env_depth', min: -80, max: 80, step: 1 },
    ],
    customToolsItems: [
      { label: 'Semi-Modular Matrix...', labelEs: 'Matriz Semi-Modular...', action: 'openPatchMatrix', shortcut: 'Ctrl+Shift+X' },
      { label: 'Modular Bay (8 Slots)', labelEs: 'Bahía Modular (8 Slots)', action: 'toggleModularBay', shortcut: 'Ctrl+Shift+E' },
    ],
    extraActions: (action, _val, { bridge, panel }) => {
      if (action === 'openPatchMatrix') { panel?.openMatrix?.(); return true; }
      if (action === 'importSyx') { triggerPrmImportPicker({ bridge }); return true; }
      if (action === 'exportSyx') { void triggerPrmExportDownload({ bridge }); return true; }
      if (action === 'openWorkspaceBackup') {
        void import('./ui/bankSetup.js').then((m) => m.openSys1mUnifiedBankModal({ bridge, locale: localeRef, openBackupOnMount: true }));
        return true;
      }
      if (action === 'factoryReset') {
        void bridge.loadFactoryPreset?.(0);
        return true;
      }
      return false;
    },
    options,
  });
  document.getElementById('abd-boot-splash')?.remove();
  if (!app) return null;
  const origDestroy = app.destroy;
  app.destroy = () => { detachDrop?.(); drawer?.destroy?.(); origDestroy?.(); };
  return app;
}

if (typeof document !== 'undefined' && document.getElementById('app')) void mountStandaloneSys1m(document.getElementById('app'));
