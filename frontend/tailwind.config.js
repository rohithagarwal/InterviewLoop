/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
        serif: ["Newsreader", "Georgia", "serif"],
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
      },
      colors: {
        paper: "#FAF9F6",
        stonebg: "#F3F1EC",
        ink: {
          DEFAULT: "#18181B",
          muted: "#57534E",
          subtle: "#78716C",
        },
        line: "#E7E5E0",
        accent: {
          DEFAULT: "#0F5C52",
          hover: "#0B463E",
          tint: "#EAF3F1",
          border: "#C5DFDA",
        },
      },
    },
  },
  plugins: [],
};
