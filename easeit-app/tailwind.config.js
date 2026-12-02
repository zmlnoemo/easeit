/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        // ---- 主色（蓝）----
        primary: {
          DEFAULT: '#3081EC',
          light: '#99C2F9',
          pale: '#CBE1FF',
          dark: '#042E5A',
          // 蓝底上的可读文字：#2A6FCC 在白底 4.95:1，但在 primary-pale 上仅 3.71:1，
          // 故正文蓝字统一用 #1F63B8（白底 5.94:1 / pale 4.46:1）。
          ink: '#1F63B8',
          // 浅蓝底（primary-pale）上的蓝字需更深 → #1B5CA6（pale 5.04:1 / 白底 6.71:1）
          onPale: '#1B5CA6',
          // 蓝底（#3081EC）上的文字需要更深 → 用 dark #042E5A，比例 3.55:1（仅用于大号粗体）
          onBlue: '#042E5A',
        },
        // ---- 辅助色（黄）----
        accent: {
          DEFAULT: '#F0E487',
          pale: '#FFF8D3',
          light: '#FFF7B7',
          strong: '#FECC4A',
          muted: '#D7C751',
          // 黄底上的文字：#857E44 在白底仅 4.15:1 → 用 #7A7339（白底 4.84:1）
          ink: '#7A7339',
        },
        // ---- 语义色 ----
        success: { DEFAULT: '#91B309', ink: '#5A7000' }, // ink 用于白底小字
        warning: { DEFAULT: '#FFC25B', ink: '#8A5A00' },
        danger: { DEFAULT: '#FE754A', ink: '#A63A18' },
        // ---- 中性色 ----
        ink: {
          DEFAULT: '#333333',
          soft: '#345684',
          // 浅灰辅助文字：#8A93A5 仅 3.09:1（白底）/ 2.82:1（浅灰底），不达标
          // → 改用 #5A6172（白底 6.20:1 / surface-subtle 5.73:1 / primary-pale 4.65:1）
          faint: '#5A6172',
        },
        surface: {
          DEFAULT: '#FFFFFF',
          subtle: '#F5F4F8',
          tint: '#F9FCFD',
        },
      },
      fontFamily: {
        sans: [
          '"PingFang SC"',
          '"Hiragino Sans GB"',
          '"Microsoft YaHei"',
          'system-ui',
          '-apple-system',
          'sans-serif',
        ],
      },
      fontSize: {
        // 苹方体系字号阶梯
        'title': ['32px', { lineHeight: '32px', fontWeight: '600' }],
        'section': ['20px', { lineHeight: '28px', fontWeight: '600' }],
        'body': ['16px', { lineHeight: '24px' }],
        'label': ['12px', { lineHeight: '16px' }],
      },
      borderRadius: {
        card: '16px',
        pill: '999px',
      },
      spacing: {
        'safe-b': 'env(safe-area-inset-bottom)',
      },
      boxShadow: {
        card: '0 2px 12px rgba(4, 46, 90, 0.08)',
        float: '0 8px 28px rgba(4, 46, 90, 0.14)',
      },
    },
  },
  plugins: [],
}
