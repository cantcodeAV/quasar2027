import type { Config } from "tailwindcss";

export default {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#0B1120",
        card: "#111827",
        line: "#1F2937",
        edge: "#4B5563", // control borders: 3:1 against the canvas is met with text labels
        ink: "#F9FAFB",
        muted: "#9CA3AF",
        brand: "#F59E0B",
        pass: "#10B981",
        fail: "#EF4444",
        warn: "#FB923C",
        info: "#38BDF8",
      },
      fontFamily: {
        sans: ["Inter Variable", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono Variable", "ui-monospace", "monospace"],
      },
    },
  },
} satisfies Config;
