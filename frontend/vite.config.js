import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import process from 'node:process'
import tailwindcss from '@tailwindcss/vite'
import { fileURLToPath, URL } from 'node:url'

const flaskOrigin =
  process.env.ICARE_FLASK_ORIGIN || 'http://127.0.0.1:5000'

export default defineConfig(({ command }) => ({
  base: command === 'build' ? '/frontend-assets/' : '/',

  plugins: [
    react(),
    tailwindcss(),
  ],

  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },

  optimizeDeps: {
    include: ['recharts'],
  },

  server: {
    host: '127.0.0.1',
    proxy: {
      '/super_admin': { target: flaskOrigin },
      '/superadmin/archived_teachers': { target: flaskOrigin },
      '/superadmin/view_teacher': { target: flaskOrigin },
      '/superadmin/students/archived': { target: flaskOrigin },
      '/superadmin/students/': { target: flaskOrigin },
      '/admin_teachers': { target: flaskOrigin },
      '/admin/archived_teachers': { target: flaskOrigin },
      '/view_teacher/': { target: flaskOrigin },
      '/teacherdashboard': { target: flaskOrigin },
      '/Dashboard': { target: flaskOrigin },
      '/colors': { target: flaskOrigin },
      '^/(animals|bodyparts|daysmonths|fruitsveg|letters|numbers|opposites|shapes|weather)(?=/|\\?|$)': {
        target: flaskOrigin,
      },
      '/teacher': { target: flaskOrigin },
      '/admin_students_accounts': { target: flaskOrigin },
      '/admin_enrollment': { target: flaskOrigin },
      '/admin/view_enrollment': { target: flaskOrigin },
      '/admin/reports': { target: flaskOrigin },
      '/api': { target: flaskOrigin },
      '/superadmin/api': { target: flaskOrigin },
      '/login': { target: flaskOrigin },
      '^/enroll(?=\\?|$)': { target: flaskOrigin },
      '/enroll/assisted': { target: flaskOrigin },
      '/enroll/follow-up': { target: flaskOrigin },
      '^/privacy-notice(?=\\?|$)': { target: flaskOrigin },
      '/logout': { target: flaskOrigin },
      '/static': { target: flaskOrigin },
    },
  },
}))
