import type { CapacitorConfig } from "@capacitor/cli";

// Android wrapper of the PWA (docs/08). Scaffold only: nothing here is published.
// - appId is a placeholder: the real id is permanent once on Play Store, so the owner must choose it.
// - webDir points at the static export of web/ (`next build` with output: "export" - not enabled yet).
const config: CapacitorConfig = {
  appId: "lk.example.agriadvisor", // TODO(owner): choose the permanent application id
  appName: "Lanka Agri Advisor",
  webDir: "../web/out",
  android: { allowMixedContent: false },
  server: { androidScheme: "https" },
};

export default config;
