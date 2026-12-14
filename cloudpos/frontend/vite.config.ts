import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import legacy from '@vitejs/plugin-legacy'

export default defineConfig({
  plugins: [
    react(),
    // Las televisiones (Tizen, webOS, Android TV antiguas) suelen traer un Chromium de 2017-2019.
    // Solo se genera el paquete "legacy" (ES5 + polyfills): así todos los dispositivos ejecutan el mismo código.
    legacy({
      targets: ['chrome >= 53', 'safari >= 10', 'firefox >= 60'],
      renderModernChunks: false,
    }),
  ],
  build: { cssTarget: 'chrome53' },
})
