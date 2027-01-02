# Standalone phone deployment

This file separates local verification from actual deployment. The green Expo app can build its SDK 58 JavaScript bundles on this Mac; a phone that works without the Mac also needs a reachable authenticated API and a native install package.

See the [reproducible local checks and bundle hashes](../evidence/deployment.md).

## Readiness

| Piece | Status | Evidence / blocker |
|---|---|---|
| iOS and Android app source | Implemented | Green website-style home, analysis, image chat, case log, Expo SDK 58 |
| Locked Expo dependencies | Verified locally | `mobile/package-lock.json` records resolved packages and integrity fields; `npm test` covers queue and HTTPS-origin validation |
| Expo build CLI | Installed in `.local/eas-cli` | Approved `eas-cli@28.5.0`; existing Expo login was verified with `eas whoami` |
| EAS project | Not linked | Personal owner selected. The bounded create/link request failed with `getaddrinfo ENOTFOUND api.expo.dev`; no project was created |
| Android APK | Not built | Free EAS build is available after linking the chosen project |
| Physical iPhone build | Blocked | No Apple Developer membership/team is confirmed. EAS physical-device signing needs an Apple team; no IPA was built |
| API container definition | Prepared, not built | [Dockerfile.field](../Dockerfile.field) runs the authenticated field API only |
| Public API deployment | Not done | The existing Render service belongs to this repository, but remains the legacy research dashboard service and was not modified |
| Durable report history | Blocked | No database exists in the inspected Render workspace. Local SQLite and free Render disks do not meet the persistence requirement |
| Production accounts and secrets | Not provisioned | `FIELD_USERS` and a PostgreSQL URL must be supplied privately by the user |

## Backend and report history

The container starts `field.api:create_app()` and binds Render's `PORT` (or 8080 locally). It does not serve the legacy dashboard. `/healthz` checks the API's configured database and responds without returning account details.

SQLite remains the local default. It is suitable for local development and tests only; a [free Render web instance has ephemeral storage](https://render.com/docs/free) and can discard local SQLite data. Render's free PostgreSQL expires after 30 days. The workspace did not contain another PostgreSQL service. Therefore no backend was deployed while preserving history.

The API has an optional PostgreSQL adapter. `FIELD_DATABASE_URL` must be private and include `sslmode=require`, `verify-ca`, or `verify-full`. PostgreSQL mode requires [`psycopg[binary]==3.3.11`](https://pypi.org/project/psycopg/3.3.11/) from PyPI (LGPL-3.0-only); the package is listed in [requirements-field-postgres.txt](../requirements-field-postgres.txt), but it has not been installed or used against a live database. A stub-driver contract test does not establish real PostgreSQL compatibility.

One possible free database is [Neon](https://neon.com/docs/introduction/plans). Its current free allowance is 100 compute-hours and 1 GB per project, but creating a database requires the user's provider account and acceptance of its current terms; neither was done. Before deployment, the user must choose and configure a durable provider. Then set `FIELD_DATABASE_URL` and `FIELD_USERS` privately in the API host. `FIELD_USERS` is a JSON map from usernames to Werkzeug password hashes. No users, passwords, or deployment secrets were created. Without `FIELD_USERS`, login correctly responds with 503.

The API runtime package versions are pinned in [requirements-field.txt](../requirements-field.txt). They are not installed in this workspace environment and no remote container build was started. Starting a remote image build installs those packages from PyPI and needs separate user approval under the project's install constraint.

To prepare the field API image after its dependencies and private configuration have been approved:

```sh
docker build -f Dockerfile.field --build-arg FIELD_REQUIREMENTS=requirements-field.txt -t floodsense-field-api .
```

## Android

The app id is `com.varshithathi2006.floodsense.field`. EAS profile `android-apk` produces a directly installable internal APK. Once EAS can reach Expo, the selected personal owner is linked, and the API has persistent storage and private configuration, run:

```sh
cd ~/Documents/Skydive/FloodSense/mobile
eas build --platform android --profile android-apk
```

Android may ask you to allow installation from the browser or file source used to open the APK. No APK has been generated yet. `android-store` is for an AAB; store publishing and Google Play enrollment are not configured.

## iPhone

The `ios-simulator` profile is for a simulator and is not installable on a physical iPhone. Expo's [internal iOS distribution](https://docs.expo.dev/build/internal-distribution/) needs a registered device and Apple signing team; no Apple Developer membership or team was confirmed, so the app cannot yet be installed from EAS on your iPhone. Apple's Developer Program currently costs $99 USD per year ([Apple membership](https://developer.apple.com/help/account/membership/program-enrollment/)). TestFlight and App Store distribution also need this membership.

The local Xcode Personal Team route is temporary and requires full Xcode on the Mac; its provisioning expires after seven days. Xcode is not installed as part of this task. Installing it and accepting Apple's license would require a separate approval.

## What to decide next

1. Retry EAS linking to the selected personal owner after this environment can resolve `api.expo.dev`.
2. Choose a free persistent PostgreSQL provider, or keep the API undeployed until one is available. A provider may require accepting new terms.
3. Approve a remote API image build, which will install the pinned Python packages listed above.
4. Provide production authentication configuration privately; do not put credentials in app code or Git.
5. For physical iPhone installation, confirm Apple signing access or separately approve the Xcode installation and license route.
6. Build Android after the API origin is available; test login, upload, analysis, history and image chat on device. Native device flows remain unverified.
