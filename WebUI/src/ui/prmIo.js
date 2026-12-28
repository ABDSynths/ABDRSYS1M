import { t } from '../i18n/index.js';

export function triggerPrmImportPicker({ bridge, onImported } = {}) {
  if (typeof document === 'undefined') return;
  const input = document.createElement('input');
  input.type = 'file';
  input.accept = '.prm,.PRM,.bin,.BIN,text/plain,application/octet-stream';
  input.addEventListener('change', async () => {
    const file = input.files?.[0];
    if (!file) return;
    if (/\.bin$/i.test(file.name)) {
      const bytes = new Uint8Array(await file.arrayBuffer());
      const res = await bridge?.importKoaBinBytes?.(bytes, file.name).catch(() => null);
      onImported?.(Boolean(res?.ok), file.name);
      return;
    }
    const text = await file.text();
    const res = await bridge?.importPrmText?.(text).catch(() => null);
    onImported?.(Boolean(res?.ok ?? res), file.name);
  });
  input.click();
}

export async function triggerPrmExportDownload({ bridge } = {}) {
  const res = await bridge?.exportPrmText?.().catch(() => null);
  const parsed = typeof res === 'string' ? JSON.parse(res) : res;
  if (!parsed?.ok || !parsed?.text || typeof document === 'undefined') return false;
  const blob = new Blob([parsed.text], { type: 'text/plain;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `${(bridge?.getPresetName?.() || 'sys1m_patch').replace(/[^A-Za-z0-9_-]/g, '_')}.PRM`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  return true;
}

export function attachPrmDropRouter(targetEl, { bridge } = {}) {
  if (!targetEl) return () => {};
  const onDragOver = (e) => { e.preventDefault(); };
  const onDrop = async (e) => {
    e.preventDefault();
    const file = e.dataTransfer?.files?.[0];
    if (!file || !/\.(prm|bin)$/i.test(file.name)) return;
    if (/\.bin$/i.test(file.name)) {
      const bytes = new Uint8Array(await file.arrayBuffer());
      await bridge?.importKoaBinBytes?.(bytes, file.name).catch(() => null);
      return;
    }
    const text = await file.text();
    await bridge?.importPrmText?.(text).catch(() => null);
  };
  targetEl.addEventListener('dragover', onDragOver);
  targetEl.addEventListener('drop', onDrop);
  return () => {
    targetEl.removeEventListener('dragover', onDragOver);
    targetEl.removeEventListener('drop', onDrop);
    void t;
  };
}
