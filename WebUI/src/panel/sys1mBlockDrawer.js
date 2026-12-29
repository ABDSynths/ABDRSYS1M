import { createBlockDrawer, registerUnitOverride } from '@abdsynths/shared/components/unit-kit';
import { t } from '../i18n/index.js';

export const SYS1M_UNIT_ID = 'abdrsys1m_standalone';

registerUnitOverride(SYS1M_UNIT_ID, {
  skin: 'aira',
  expandMode: 'drawer',
  instanceLayout: 'split',
  knobTicks: false,
  faderSizes: { sm: 84, md: 108, lg: 132 },
});

export function createSys1mBlockDrawer(bridge, getLocale = () => 'es', onParamChange = null) {
  return createBlockDrawer({
    id: 'sys1m-block-drawer',
    unitId: SYS1M_UNIT_ID,
    side: 'right',
    bridge,
    getLocale,
    t,
    onParamChange,
  });
}
