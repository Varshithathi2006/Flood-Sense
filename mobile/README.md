# Field API and device checklist

For private Expo Go tests on iPhone and Android, see [Phone previews](#phone-previews). This restricted HTTP preview uses test coordinates and a throwaway login. The regular deployment instructions below still require private HTTPS for real data.

Use ../start.command to serve the API and dashboard on loopback port 5051. The standalone API below remains available separately on the same port. Choose one launch method. It starts with zero users. Do not expose the development server or the unauthenticated web API publicly.

## Private configuration

For a managed deployment, generate a Werkzeug password hash using generate_password_hash on a trusted console with hidden input. Inject FIELD_USERS as a JSON object mapping unique usernames to these hashes through the deployment secret manager. Never put passwords or hashes in Git, mobile configuration or logs. Use stable usernames of 1–64 letters, digits, underscores or hyphens. Do not reassign names because they own history and queues. Set FIELD_DB to a private, persistent SQLite path with restricted filesystem access. Default .local/field.sqlite. Revoke existing sessions when rotating credentials. Deleting session rows invalidates tokens. Plan rate limiting, encrypted storage, retention, access review, TLS and backups before any real use.

Run from repository root with existing requirements and cached assets. No accounts were provisioned. Without configuration login returns 503.

```sh
HF_HUB_OFFLINE=1 FIELD_SEGMENT=.local/skip.pt FIELD_DEPTH=.local/depth python -m field.api
```

Without FIELD_SEGMENT, the method is classical CV. If a configured segmentation checkpoint fails, the request returns 503. FIELD_DEPTH and FIELD_YOLO are optional local directories or trusted weight paths respectively. Unconfigured components return unavailable. The native client never receives provider secrets.

## REST contract

All paths start with /v1. Login takes JSON. Other routes require Authorization with Bearer followed by the opaque token. Responses are JSON except logout and Flask request-size errors. Session tokens are held in app memory, stored as digests on the server and expire in one hour.

| Method and path | Body or headers | Success |
|---|---|---|
| POST /login | username, password | token, owner, expires_in |
| POST /reports | Idempotency-Key header with 16–80 letters, digits, underscores or hyphens. Multipart image JPEG/PNG up to 20 MP, latitude and longitude in decimal degrees. Request limit 10 MiB. | 200 with id, coordinates, model_used, visual, mask_uri (predicted PNG data URI), legend, grid, incident_report, markdown_rendered and retrieved_protocols |
| GET /reports | None | reports array, newest first, owner only |
| GET /reports/{id} | None | One owned result |
| POST /logout | None | 204 and token revocation |

400 invalid inputs, 401 invalid session or login, 404 missing or other owner's report, 409 same owner/key with changed bytes or location, 413 oversized, 503 unconfigured login or unavailable analysis. Retries with the same key and payload return the stored result. Concurrent duplicates may compute twice but only one row is stored. Server retains report and coordinates, not uploaded photo bytes.

## Client setup

Exact dependency pins are in [package.json](package.json), based on the [Expo SDK 58 compatibility list](https://github.com/expo/expo/blob/sdk-58/packages/expo/bundledNativeModules.json). Official packages on npm are [Expo](https://www.npmjs.com/package/expo), [React](https://www.npmjs.com/package/react), [React Native](https://www.npmjs.com/package/react-native), [FileSystem](https://www.npmjs.com/package/expo-file-system), [ImagePicker](https://www.npmjs.com/package/expo-image-picker), [Location](https://www.npmjs.com/package/expo-location) and [Crypto](https://www.npmjs.com/package/expo-crypto). Installed and locked locally. [Offline bundle tests and caveats](../evidence/PACKAGES.md).

For a clean reinstall run npm ci --ignore-scripts --no-audit --no-fund in mobile. For local development run EXPO_PUBLIC_FIELD_URL=http://127.0.0.1:5051 npm start -- --offline --localhost for an iOS simulator with a compatible SDK 58 client. On a physical device use a trusted private HTTPS origin without a path, accessible from the phone. No public tunnel. EXPO_PUBLIC_FIELD_URL is public configuration. Sign in online, select a JPEG/PNG, confirm the current device location and tap Run segmentation. This is the current position, not the photo's EXIF position. Use only authorized research material. The model was trained on aerial imagery.

Uploads stage photo bytes and coordinates in the app documents directory and publish by renaming. Queue namespaces include server and authenticated owner. Confirmed receipts remove the files. The app retries in the foreground every 30 seconds, on resume and manually. Permanent errors remain for manual discard. Offline sign-out drops the local token but server expiry may be required. After restarting, sign in online as the same user to resume. No background service, encrypted queue, offline login or offline history. Device backups, orphaned staging folders and device access need review.

Unverified device test: authenticate, disable connectivity, queue two photos, terminate and relaunch, restore connectivity, sign back in, check exactly two results, then check that a second account cannot see either report. Test permission denial, expired sessions, large photos and interrupted file moves. Node tests exercise a filesystem adapter, not native Expo APIs.

## Phone previews

Use compatible SDK 58 Expo Go on trusted private Wi-Fi. With an existing matching Expo account on the Mac CLI and phone, run one command per Terminal from the repository root. The launcher asks for the phone's Wi-Fi IPv4 address and a new temporary test password. Each process restricts access to that phone, exports for its OS and uses a separate temporary database. Keep the Mac awake. A running older launcher keeps its original bundle until restarted. Complete pending uploads first. Stopping the preview ends access to that session's case log.

| Phone | Command | Open |
|---|---|---|
| iPhone | `./phone.command --platform ios --expo-account` | Scan the printed QR in Camera |
| Android | `./phone.command --platform android --port 8083 --expo-account` | Scan that terminal's QR inside Expo Go |

Use **Open workspace**, sign in as **preview**, select **Residential open ground**, then **Run segmentation**. Check Original, Overlay and Mask, open Image chat and reopen the case from Case log. Preview HTTP is unencrypted. Use only public test images and disposable passwords. GPS is off. Never enter Expo credentials into FloodSense. Omitting --expo-account gives a limited browser preview without the native queue. See [detailed iPhone steps](IPHONE.md).

## Native builds

Both platforms use the same React Native screens and authenticated API. The provisional package and bundle identifier com.varshithathi2006.floodsense.field is unregistered here. Confirm ownership and availability before signing. For standalone use deploy the private HTTPS field API with its model assets, clear EXPO_PUBLIC_PREVIEW_HOST and EXPO_PUBLIC_PREVIEW_PORT and set EXPO_PUBLIC_FIELD_URL to its reachable HTTPS origin. The Expo preview server is temporary.

For [iOS installation](IPHONE.md#installing-on-your-own-iphone) use Xcode. Android requires a configured Android SDK, a compatible JDK and an authorized phone with USB debugging for local installation. After tool and dependency approvals, from mobile use `./node_modules/.bin/expo run:android --device --variant release` for local release-mode testing. This can generate native files and download build dependencies. Distribution requires release signing, an APK for direct installation or an AAB for Play. Keep signing keys out of Git. See [Expo local builds](https://docs.expo.dev/guides/local-app-development/) and [production signing](https://docs.expo.dev/guides/local-app-production/).

Native binaries, Android hardware, system Back behavior, keyboard, permissions and real network recovery remain unverified. [Offline and loopback checks](../evidence/application/dual-platform.txt) exercise exported code and API contracts without executing a phone runtime.
