import { defineConfig, devices } from "@playwright/test";
const port = 5181;
const useExternalBaseURL = process.env.NIMBUS_E2E_ALLOW_EXTERNAL_BASE_URL === "true" && Boolean(process.env.NIMBUS_E2E_BASE_URL);
const baseURL = useExternalBaseURL ? process.env.NIMBUS_E2E_BASE_URL! : ("http://127.0.0.1:" + port);
export default defineConfig({
  testDir: "./e2e", fullyParallel: true, reporter: [["list"]], timeout: 30000,
  expect: { timeout: 8000 },
  use: {
    baseURL,
    ...devices["Desktop Chrome"],
    launchOptions: process.env.CI ? {} : { executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" }
  },
  webServer: useExternalBaseURL ? undefined : {
    command: "NIMBUS_VITE_PORT=" + port + " npm run dev -- --host 127.0.0.1 --port " + port,
    url: "http://127.0.0.1:" + port,
    reuseExistingServer: false,
    timeout: 30000,
    env: process.env.NIMBUS_API_TARGET ? { NIMBUS_API_TARGET: process.env.NIMBUS_API_TARGET } : {}
  }
});