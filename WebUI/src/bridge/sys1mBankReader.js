import { parseSys1mPrmText } from './sys1mPrmCodec.js';
import { isSys1mKoaBin, parseSys1mKoaBin } from './sys1mBinCodec.js';

function toUint8Array(input) {
  if (input instanceof Uint8Array) return input;
  if (input instanceof ArrayBuffer) return new Uint8Array(input);
  if (typeof input === 'string') {
    const bin = atob(input.replace(/\s+/g, ''));
    const out = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i += 1) out[i] = bin.charCodeAt(i);
    return out;
  }
  return new Uint8Array(0);
}

function extractStoredZipEntry(bytes, targetName) {
  if (bytes.length < 30) return null;
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  let off = 0;
  while (off + 30 <= bytes.length) {
    if (view.getUint32(off, true) !== 0x04034b50) break;
    const method = view.getUint16(off + 8, true);
    const compSize = view.getUint32(off + 18, true);
    const nameLen = view.getUint16(off + 26, true);
    const extraLen = view.getUint16(off + 28, true);
    const hdrEnd = off + 30 + nameLen + extraLen;
    if (hdrEnd > bytes.length || compSize > bytes.length - hdrEnd) break;
    const name = new TextDecoder('utf-8').decode(bytes.subarray(off + 30, off + 30 + nameLen));
    if (name === targetName && method === 0) {
      return bytes.subarray(hdrEnd, hdrEnd + compSize);
    }
    off = hdrEnd + compSize;
  }
  return null;
}

function normalizePresets(rawPresets) {
  return rawPresets.map((p, i) => ({
    index: Number.isFinite(Number(p?.index)) ? Number(p.index) : i,
    name: String(p?.name || `Preset ${i + 1}`),
    categoryId: Number.isFinite(Number(p?.categoryId)) ? Number(p.categoryId) : 0,
    params: p?.params && typeof p.params === 'object' ? p.params : null,
  }));
}

export function readSys1mBankArchive(input) {
  const bytes = toUint8Array(input);
  if (bytes.length < 16) return { ok: false, presets: [], bytes };

  const bankEntry = extractStoredZipEntry(bytes, 'patches/bank.json');
  if (bankEntry) {
    try {
      const parsed = JSON.parse(new TextDecoder('utf-8').decode(bankEntry));
      if (Array.isArray(parsed?.presets)) {
        return { ok: true, presets: normalizePresets(parsed.presets), bytes };
      }
    } catch {
      return { ok: false, presets: [], bytes };
    }
  }

  if (isSys1mKoaBin(bytes)) {
    const koa = parseSys1mKoaBin(bytes);
    if (koa.ok) return { ok: true, presets: koa.presets, bytes };
  }

  const text = new TextDecoder('utf-8').decode(bytes);
  if (text.trimStart().startsWith('{')) {
    try {
      const parsed = JSON.parse(text);
      if (Array.isArray(parsed?.presets)) {
        return { ok: true, presets: normalizePresets(parsed.presets), bytes };
      }
    } catch {
      return { ok: false, presets: [], bytes };
    }
  }

  const prm = parseSys1mPrmText(text);
  if (prm.ok) {
    return {
      ok: true,
      presets: [{ index: 0, name: prm.patchName || 'PRM Patch', categoryId: 0, params: prm.state }],
      bytes,
    };
  }
  return { ok: false, presets: [], bytes };
}
