import { describe, expect, it } from 'vitest';
import fs from 'node:fs';
import path from 'node:path';

const ROOT = path.resolve(import.meta.dirname, '..');
const protocol = JSON.parse(fs.readFileSync(path.join(ROOT, 'WebUI', 'contracts', 'bridge-protocol.json'), 'utf8'));
const rpcCpp = fs.readFileSync(path.resolve(ROOT, '..', 'ABDShared', 'Code', 'PluginWrapper', 'StandaloneSynthRpc.h'), 'utf8')
  + '\n' + fs.readFileSync(path.join(ROOT, 'Source', 'Plugin', 'Abdrsys1mPluginRpc.cpp'), 'utf8');
const implemented = new Set([...rpcCpp.matchAll(/(?:method|m)\s*==\s*"([A-Za-z0-9_]+)"/g)].map((m) => m[1]));

describe('bridge-protocol.json contract', () => {
  it('dispatches all declared RPC methods', () => {
    expect(protocol.rpcMethods.filter((m) => !implemented.has(m))).toEqual([]);
    expect(rpcCpp).toContain('unknown_method');
  });
});
