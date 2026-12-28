import { defineConfig } from "vitest/config";
import { WxtVitest } from "wxt/testing/vitest-plugin";

export default defineConfig({
  plugins: [WxtVitest()],
  test: {
    environment: "jsdom",
    include: ["{lib,components,test}/**/*.test.{ts,tsx}"],
    setupFiles: ["test/setup.ts"],
  },
});
