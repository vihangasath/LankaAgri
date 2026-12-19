# Mobile (Android via Capacitor): scaffold only

Not built, not published. Needs from the owner (docs/08): permanent `appId`, a Google Play developer account
(one-time fee), a Firebase project for push (FCM), and a signing key kept outside the repo.

Steps once those exist:
1. In `web/`, enable static export (`output: "export"`) and `npm run build`. Not tried yet: the dynamic route
   `app/crops/[cropId]` will need `generateStaticParams` (the 5 pilot crops) or a query-string page instead.
2. `cd mobile && npm install && npx cap add android && npx cap sync android`.
3. Add FCM (`@capacitor/push-notifications`) and the offline report queue (IndexedDB) per docs/08.
4. Internal test track first; never publish without the owner's explicit go-ahead.
