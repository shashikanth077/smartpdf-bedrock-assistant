import { defineConfig, devices } from "@playwright/test";

// Servers are started by scripts/e2e.sh (moto S3 + FastAPI + vite preview).
export default defineConfig({
  testDir: "./e2e",
  timeout: 30_000,
  // One shared backend + database: run serially so tests do not delete each other's data.
  workers: 1,
  fullyParallel: false,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: process.env.E2E_BASE_URL || "http://localhost:5173",
    trace: "off",
    launchOptions: process.env.PW_CHROMIUM_PATH ? { executablePath: process.env.PW_CHROMIUM_PATH } : {},
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "mobile", use: { ...devices["Pixel 7"] } },
  ],
});
