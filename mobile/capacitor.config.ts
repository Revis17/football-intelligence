import type { CapacitorConfig } from '@capacitor/cli';

// The mobile apps load the deployed Streamlit service.
// Deploy first (e.g. free on Streamlit Community Cloud from your GitHub repo,
// see ../PLATFORMS.md), then set APP_URL, for example:
//   Windows PowerShell:  $env:APP_URL="https://your-app.streamlit.app"; npx cap sync
//   macOS/Linux:         APP_URL=https://your-app.streamlit.app npx cap sync
// If no APP_URL is set, the bundled start page (www/) lets the user paste
// their server URL in-app and it is remembered on the device.
const serverUrl = process.env.APP_URL?.trim();

const config: CapacitorConfig = {
  // Change this reverse-domain id before publishing to the stores.
  appId: 'com.footballintelligence.app',
  appName: 'Football Intelligence',
  webDir: 'www',
  server: {
    androidScheme: 'https',
    ...(serverUrl ? { url: serverUrl, cleartext: serverUrl.startsWith('http://') } : {}),
  },
};

export default config;
