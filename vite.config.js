import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import { createSynthViteConfig } from '../ABDShared/Components/StandaloneHost/createSynthViteConfig.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
export default defineConfig(createSynthViteConfig({
  synthRoot: __dirname,
  devPort: 5370,
  sharedAssets: ['models/roland-system1m.webp', 'models/thumbs/roland-system1m.webp'],
  extraBanks: [{ src: 'Tests/fixtures/Roland_System1m.abdbank', dest: 'Roland_System1m.abdbank' }],
}));
