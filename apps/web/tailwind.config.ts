import type { Config } from "tailwindcss";

export default {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#F6F5F1",       // warm editorial paper
        paper: "#EFECE5",        // sidebar & tinted editorial surface
        card: "#FFFFFF",         // crisp flat card
        line: "#E3E0D8",         // hairline borders & dividers
        edge: "#CBC6B8",         // control borders (clear contrast on paper/white)
        ink: "#14161A",          // deep charcoal ink
        muted: "#5F5C54",        // warm readable secondary text
        subtle: "#7A766D",       // metadata & axis labels
        brand: "#B85D0E",        // burnt ochre primary accent
        "brand-dark": "#9A4D0B", // ochre hover
        "brand-soft": "#F9EFE5", // soft ochre wash
        pass: "#166534",         // deep ledger green
        "pass-soft": "#E8F2EC",  // soft ledger wash
        fail: "#9F2D20",         // muted brick red
        "fail-soft": "#F9ECEA",  // soft brick wash
        warn: "#A8540D",         // warm amber warning
        "warn-soft": "#FBF1E3",  // soft amber wash
        info: "#1E4E68",         // slate registrar teal-blue
        "info-soft": "#EBF2F6",  // soft registrar wash
      },
      fontFamily: {
        sans: ["Inter Variable", "system-ui", "sans-serif"],
        mono: ["Inter Variable", "system-ui", "sans-serif"],
      },
    },
  },
} satisfies Config;
