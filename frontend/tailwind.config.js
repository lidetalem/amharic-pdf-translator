/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "Noto Sans Ethiopic", "system-ui", "sans-serif"],
      },
      colors: {
        ink: "#172033",
        brand: { 50: "#eef5ff", 100: "#dceaff", 500: "#3478d4", 600: "#2465bd", 700: "#1d4f96" },
      },
      boxShadow: { soft: "0 16px 48px rgba(23, 32, 51, 0.08)" },
    },
  },
  plugins: [],
};
