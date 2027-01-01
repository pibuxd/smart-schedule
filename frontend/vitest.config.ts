import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    // Style sheets read as empty in tests, but `tokens.test.ts` counts the contrasts from this one.
    css: { include: [/tokens\.css/] },
  },
})
