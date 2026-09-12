/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        night: "#0B0F19",
        primary: "#6366F1",
        secondary: "#8B5CF6",
        accent: "#06B6D4",
        success: "#22C55E",
      },
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
      },
      borderRadius: {
        luxury: "28px",
      },
      boxShadow: {
        glow: "0 0 45px rgba(99,102,241,.38)",
        glass: "0 24px 80px rgba(0,0,0,.35)",
        premium: "0 30px 110px rgba(0,0,0,.45)",
      },
      backgroundImage: {
        aurora: "radial-gradient(circle at 20% 20%, rgba(99,102,241,.32), transparent 32rem), radial-gradient(circle at 80% 15%, rgba(6,182,212,.24), transparent 30rem), radial-gradient(circle at 50% 100%, rgba(139,92,246,.22), transparent 36rem)",
      },
      animation: {
        float: "softFloat 7s ease-in-out infinite",
        pulseGlow: "glowPulse 3.5s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};
