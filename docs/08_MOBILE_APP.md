# 08 — Mobile App (Android)

## 1. Strategy
1. **Phase 2–4: PWA only.** The Next.js app is installable ("Add to Home screen"), works offline, and needs no store approval. Fastest way to get to farmers.
2. **Phase 5: Android app via Capacitor**, wrapping the same web build, to get: Play Store presence (trust & discoverability), reliable **push notifications** (weather alerts, fertilizer reminders), better background sync, and optional SMS/USSD-free OTP auto-read.
3. iOS: low priority (small share among Sri Lankan farmers); Capacitor makes it possible later.

Why Capacitor instead of React Native/Flutter: one codebase, one set of translations, one design — the team stays small. Revisit only if performance on low-end devices is unacceptable (record the decision).

## 2. Capacitor setup
```
mobile/
├── capacitor.config.ts   # appId: lk.<org>.agri, webDir: ../web/out (static export) OR server.url for hosted
├── android/
└── README.md
```
- Prefer **bundled static assets** (Next.js static export for farmer routes) so the app opens instantly offline; API calls go to the hosted API.
- Plugins: `@capacitor/push-notifications` (FCM), `@capacitor/geolocation`, `@capacitor/network`, `@capacitor/preferences`, `@capacitor/local-notifications` (fertilizer reminders without server), `@capacitor/share`, `@capacitor/app` (back button handling).
- Min SDK: Android 8 (API 26) or as low as Capacitor supports; test on a 2 GB RAM device.
- App size target < 15 MB.

## 3. Native-specific features
| Feature | How |
|---|---|
| Weather & disaster alerts | Server sends FCM topic messages per DS division (`loc_<pcode>`) when a severe alert is created; user subscribes to their location topic. |
| Fertilizer / activity reminders | Local notifications scheduled from the crop calendar when a user adds a crop with a sowing date. |
| Price change alerts | Opt-in topic per crop × nearest market; daily digest, not real-time spam. |
| Offline reports | Same Dexie queue as the PWA + `@capacitor/network` listener to flush on reconnect. |
| Location | GPS once to find DS division; never stored as coordinates. Permission prompt explained in user's language first. |
| Low data mode | Setting that disables charts' history fetch and images. |

## 4. Store release
- Google Play developer account (one-time fee 💰 — ask the human).
- Privacy policy URL (required; see `docs/09`), Data safety form (declare: phone number, approximate location, farm data; purposes; encryption in transit; deletion available).
- Store listing in Sinhala, Tamil, English with screenshots per language.
- Internal testing track → closed testing with pilot farmers & extension officers → production.
- Versioning: semver; version code auto-increment in CI.

## 5. Other channels (later, optional)
- **WhatsApp** (Business Platform) bot for alerts & simple price queries, and for reporting prices by message — 💰 per-conversation costs.
- **SMS** alerts for feature-phone users via a local SMS gateway — 💰.
- **Officer mode**: extension officers enter reports for multiple farmers (each farmer must still consent; officer ID recorded on the report).

## 6. Testing
- Physical low-end Android device + emulators (API 26, 30, 34).
- Test push delivery, offline queue flush, back-button behaviour, deep links from notifications to crop/alert screens, Sinhala/Tamil font rendering on older Android versions (bundle Noto fonts).
