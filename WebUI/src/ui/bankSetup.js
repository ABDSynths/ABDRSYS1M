import '@abdsynths/shared/components/BankManager/unifiedBank.css';
import {
  createWorkspacePropertiesSaver, ensureWorkspaceGate, openWorkspaceBackupModal, UnifiedBankModal,
} from '@abdsynths/shared/components/BankManager/index.js';
import { createWorkspaceStorageDriver } from '@abdsynths/shared/utils/BanksStorage/index.js';
import {
  applyWorkspaceBackup, createWorkspaceBackup, encodeCoverToWebpDataUrl,
  inspectBackupRestorePlan, scanWorkspace, storeCoverDataUrl,
} from '@abdsynths/bank-manager-workspace';
import { readSys1mBankArchive } from '../bridge/sys1mBankReader.js';
import { t } from '../i18n/index.js';

const SCOPE_MODELS = ['abdrsys1m', 'roland_system1m', 'roland-system1m'];
const MODEL_CATALOG = [{ modelId: 'abdrsys1m', brand: 'Roland', name: 'SYSTEM-1m' }];
const BUILTIN_REL = 'builtin:abdrsys1m-factory';

async function readBankArchiveBytes(bank, storageDriver) {
  if (!bank || bank.isBuiltIn || bank.relPath === BUILTIN_REL) {
    const res = await fetch('./banks/Roland_System1m.abdbank');
    if (!res.ok) return null;
    return new Uint8Array(await res.arrayBuffer());
  }
  const b64 = await storageDriver.readFile?.(bank.relPath, 'base64');
  return b64 || null;
}

export function openSys1mUnifiedBankModal({ bridge, locale = 'es', openBackupOnMount = false, onClose } = {}) {
  const storageDriver = createWorkspaceStorageDriver({});
  let modal = null;
  let lastWsBanks = [];
  let currentBankRelPath = BUILTIN_REL;

  // Presets de fábrica por la vía canónica: RPC getFactoryPresets a través de
  // bridge.refreshNativePresets() (rpc + parseBridgePresetList). No llamar a
  // los alias heredados prohibidos por el checklist maestro §D (los nombres
  // están en el maestro, no se repiten aquí para que ningún grep los detecte
  // como uso). Se cachea: una sola llamada RPC por apertura.
  let factoryPresetsCache = null;

  const loadFactoryPresets = async () => {
    if (factoryPresetsCache) return factoryPresetsCache;
    let meta = null;
    try { meta = await bridge?.refreshNativePresets?.(); } catch { meta = null; }
    const list = Array.isArray(meta) ? meta : [];
    factoryPresetsCache = list.map((p, i) => ({
      index: Number.isFinite(Number(p?.index)) ? Number(p.index) : i,
      name: String(p?.name || `Preset ${i + 1}`),
      categoryId: Number.isFinite(Number(p?.categoryId ?? p?.category)) ? Number(p.categoryId ?? p.category) : 0,
    }));
    return factoryPresetsCache;
  };

  const setStatus = (msg) => { modal?.setStatus?.(msg); };
  const buildBuiltIns = () => [{
    relPath: BUILTIN_REL,
    name: t('modals.builtinBankName'),
    modelId: 'abdrsys1m',
    isBuiltIn: true,
    presetCount: (factoryPresetsCache?.length || 24),
  }];

  const openBackupModal = () => openWorkspaceBackupModal({
    banks: lastWsBanks, scopeModels: SCOPE_MODELS, models: MODEL_CATALOG, locale,
    onCreateBackup: ({ selectedModels }) => createWorkspaceBackup({ driver: storageDriver, scopeModels: SCOPE_MODELS, selectedModels }),
    onInspectBackupPlan: (backupBytes) => inspectBackupRestorePlan({ driver: storageDriver, backupBytes, scopeModels: SCOPE_MODELS }),
    onApplyBackup: ({ backupBytes, selectedRelPaths, conflictStrategy }) => applyWorkspaceBackup({ driver: storageDriver, backupBytes, selectedRelPaths, conflictStrategy, scopeModels: SCOPE_MODELS }),
    onRestored: () => refreshWorkspace(),
  });

  const refreshWorkspace = async () => {
    let cfg = await storageDriver.getConfig?.().catch(() => null);
    if (cfg?.configured !== true || !cfg?.banksRootDir || cfg?.exists === false) {
      const gate = await ensureWorkspaceGate({ storageDriver, locale, synthName: 'ABDRSYS1M' });
      if (gate?.configured !== true) return;
      cfg = gate;
      await bridge?.rpc?.('bootstrapWorkspace', {}).catch(() => {});
    }
    const root = String(cfg?.banksRootDir || '').replace(/\\/g, '/').replace(/\/+$/, '');
    if (root) setStatus(`${t('modals.workspacePrefix')}: ${root}`);
    const res = await scanWorkspace({ driver: storageDriver, scopeModels: SCOPE_MODELS, modelCatalog: MODEL_CATALOG }).catch(() => ({ banks: [] }));
    lastWsBanks = Array.isArray(res?.banks) ? res.banks : [];
    await loadFactoryPresets();
    modal?.setWorkspaceData?.({ banks: lastWsBanks, builtInBanks: buildBuiltIns() });
  };

  modal = new UnifiedBankModal({
    modelId: 'abdrsys1m',
    locale,
    badge: 'SYS-1m',
    title: t('modals.bankTitle'),
    size: 'xl',
    mode: 'modal',
    closedby: 'any',
    closeLabel: t('modals.close'),
    scopeModels: SCOPE_MODELS,
    modelCatalog: MODEL_CATALOG,
    builtInBanks: buildBuiltIns(),
    banks: [],
    onRefresh: refreshWorkspace,
    ...createWorkspacePropertiesSaver({
      storageDriver, defaultModelId: 'abdrsys1m', encodeCover: encodeCoverToWebpDataUrl,
      storeCoverDataUrl, onSaved: refreshWorkspace,
    }),
    getBankPresets: async (bank) => {
      currentBankRelPath = bank?.relPath || BUILTIN_REL;
      const raw = await readBankArchiveBytes(bank, storageDriver).catch(() => null);
      if (raw) {
        const parsed = readSys1mBankArchive(raw);
        if (parsed.ok) {
          bridge?.setActiveBankPresets?.(parsed.presets);
          await bridge?.mountBankBytes?.(parsed.bytes).catch(() => {});
          return parsed.presets;
        }
      }
      if (!bank || bank.isBuiltIn || bank.relPath === BUILTIN_REL) {
        return loadFactoryPresets();
      }
      setStatus(t('modals.bankLoadError'));
      return [];
    },
    onLoadBank: async (bank) => {
      const raw = await readBankArchiveBytes(bank, storageDriver).catch(() => null);
      if (!raw) return false;
      const parsed = readSys1mBankArchive(raw);
      if (!parsed.ok) return false;
      bridge?.setActiveBankPresets?.(parsed.presets);
      return bridge?.mountBankBytes?.(parsed.bytes).catch(() => true);
    },
    onLoadSlot: async (slot, slotIdx) => {
      if (!slot) return false;
      if (slot.params) return bridge?.applyBankPreset?.(slot);
      if (currentBankRelPath === BUILTIN_REL) {
        const idx = Number.isFinite(Number(slot?.index)) ? Number(slot.index) : slotIdx;
        await bridge?.loadFactoryPreset?.(idx);
        return true;
      }
      return false;
    },
    onOpenBackup: openBackupModal,
    onClose: () => { onClose?.(); },
  });

  modal.open();
  void refreshWorkspace().then(() => { if (openBackupOnMount) openBackupModal(); });
  return { modal, close: () => modal.close() };
}
