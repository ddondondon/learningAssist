import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    // 純粋関数のみを対象とする(CLAUDE.md テスト戦略)。DOM環境は不要
    environment: "node",
    include: ["tests/**/*.test.ts"],
  },
});
