import type { Config } from "tailwindcss";
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "rgb(var(--ink) / <alpha-value>)",
        plum: "rgb(var(--plum) / <alpha-value>)",
        wine: "rgb(var(--wine) / <alpha-value>)",
        coral: "rgb(var(--coral) / <alpha-value>)",
        blush: "rgb(var(--blush) / <alpha-value>)",
        cream: "rgb(var(--cream) / <alpha-value>)",
        sage: "rgb(var(--sage) / <alpha-value>)",
      },
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
        display: ["Fraunces", "Georgia", "serif"],
      },
      boxShadow: {
        soft: "0 14px 45px rgba(71,31,47,.10)",
        lift: "0 20px 60px rgba(91,28,49,.16)",
      },
      borderRadius: { "4xl": "2rem" },
    },
  },
  plugins: [],
} satisfies Config;
