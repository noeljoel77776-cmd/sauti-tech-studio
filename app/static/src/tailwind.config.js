// Tailwind v3.4.17 config for Sauti Studio's dashboard. Built by ../build.sh (no runtime CDN).
const path = require("path");

module.exports = {
  darkMode: "class",
  content: [path.join(__dirname, "template.html"), path.join(__dirname, "app.js")],
  theme: {
    extend: {
      colors: {
        navy: { DEFAULT: "#061f52", 950: "#030f2b", 900: "#061f52", 800: "#0a2a6b" },
        brand: { DEFAULT: "#0a3d91", 400: "#5b8ef0", 500: "#2563d6", 600: "#0a3d91", 700: "#08327a" },
        sun: { DEFAULT: "#ffcc00", 300: "#ffe066", 400: "#ffd633", 500: "#ffcc00", 600: "#e6b800" },
        ink: { 950: "#070b16", 900: "#0d1324", 850: "#111a2f", 800: "#18223b", 700: "#24314f" },
      },
      fontFamily: {
        sans: ["-apple-system", "BlinkMacSystemFont", "Inter", '"SF Pro Text"', '"Segoe UI"', "Roboto", '"Helvetica Neue"', "Arial", "sans-serif"],
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "Monaco", "Consolas", "monospace"],
      },
      boxShadow: {
        soft: "0 1px 2px rgba(16,24,40,.04), 0 1px 3px rgba(16,24,40,.03)",
        lift: "0 10px 30px -12px rgba(6,31,82,.25)",
      },
    },
  },
  plugins: [],
};
