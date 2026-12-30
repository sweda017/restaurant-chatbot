import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import cssInjectedByJsPlugin from 'vite-plugin-css-injected-by-js';

// Builds ONE self-contained script (CSS inlined) for embedding on the client's own site:
//   <script src=".../chatbot-widget.iife.js" data-project="restaurant" data-api-base="https://api.example.com/api/restaurant"></script>
export default defineConfig({
  plugins: [react(), cssInjectedByJsPlugin()],
  define: { 'process.env.NODE_ENV': '"production"' },
  build: {
    outDir: 'dist-embed',
    emptyOutDir: true,
    lib: { entry: 'src/embed.jsx', name: 'HuesChatbot', formats: ['iife'], fileName: () => 'chatbot-widget.iife.js' },
  },
});
