import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // 말씀해주신 도메인을 허용 목록에 추가합니다.
    allowedHosts: ['tax.bluedeers.co.kr']
  }
})
