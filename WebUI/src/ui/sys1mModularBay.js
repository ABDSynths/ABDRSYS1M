import { createModularBayBar } from '@abdsynths/shared/modular-bay';
import turingSeq from '../../../../ABDModular/specs/modules/turing_seq.module.json';
import wavefolder from '../../../../ABDModular/specs/modules/wavefolder.module.json';
import sampleAndHold from '../../../../ABDModular/specs/modules/sample_and_hold.module.json';
import bbdDelay from '../../../../ABDModular/specs/modules/bbd_delay_mn3207.module.json';
import phaser4 from '../../../../ABDModular/specs/modules/phaser4.module.json';
import adsr from '../../../../ABDModular/specs/modules/adsr.module.json';
import envAd from '../../../../ABDModular/specs/modules/env_ad.module.json';
import ringMod from '../../../../ABDModular/specs/modules/ring_mod.module.json';
import mixer from '../../../../ABDModular/specs/modules/mixer.module.json';
import pinkNoise from '../../../../ABDModular/specs/modules/pink_noise.module.json';
import sys1mOsc from '../../../../ABDModular/specs/modules/sys1m_osc.module.json';
import sys1mNoise from '../../../../ABDModular/specs/modules/sys1m_noise.module.json';
import sys1mMixer from '../../../../ABDModular/specs/modules/sys1m_mixer.module.json';
import sys1mVcf from '../../../../ABDModular/specs/modules/sys1m_vcf.module.json';
import sys1mLfo from '../../../../ABDModular/specs/modules/sys1m_lfo.module.json';
import sys1mPitchEnv from '../../../../ABDModular/specs/modules/sys1m_pitch_env.module.json';
import sys1mEnv from '../../../../ABDModular/specs/modules/sys1m_env.module.json';
import sys1mVca from '../../../../ABDModular/specs/modules/sys1m_vca.module.json';
import sys1mScatter from '../../../../ABDModular/specs/modules/sys1m_scatter.module.json';

const STORAGE_KEY = 'abdrsys1m.modularBay.v2';

const CURATED_SPECS = [
  turingSeq, wavefolder, sampleAndHold, bbdDelay, phaser4,
  adsr, envAd, ringMod, mixer, pinkNoise,
  sys1mOsc, sys1mNoise, sys1mMixer, sys1mVcf, sys1mLfo,
  sys1mPitchEnv, sys1mEnv, sys1mVca, sys1mScatter,
];

const DEFAULT_BAY_STATE = {
  collapsed: true,
  bypassed: false,
  slots: [
    { slot: 0, moduleId: 'turing_seq', locked: false, params: {} },
    { slot: 1, moduleId: 'wavefolder', locked: false, params: {} },
  ],
  cables: [],
};

function loadBayState() {
  try {
    const raw = typeof localStorage !== 'undefined' ? localStorage.getItem(STORAGE_KEY) : null;
    if (!raw) return DEFAULT_BAY_STATE;
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === 'object' ? parsed : DEFAULT_BAY_STATE;
  } catch {
    return DEFAULT_BAY_STATE;
  }
}

function saveBayState(st) {
  try {
    if (typeof localStorage !== 'undefined') localStorage.setItem(STORAGE_KEY, JSON.stringify(st));
  } catch {}
}

export function createSys1mModularBayController(_bridge, getLocale = () => 'es') {
  return createModularBayBar({
    unitId: 'abdrsys1m',
    locale: getLocale(),
    maxSlots: 8,
    slotPolicy: 'curated',
    availableSpecs: CURATED_SPECS,
    initialState: loadBayState(),
    onStateChange: (next) => saveBayState(next),
  });
}
