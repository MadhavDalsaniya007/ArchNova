/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        terracotta: {
          50: "#fff4ef",
          100: "#ffe6db",
          200: "#ffc8b3",
          400: "#f1916d",
          500: "#e8734a",
          600: "#d45a31",
          700: "#b14422",
        },
        slatebg: "#0f172a",
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
