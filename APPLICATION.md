# Run FloodSense on this Mac

For a temporary iPhone test on trusted Wi-Fi, see [Expo Go preview](mobile/IPHONE.md). This restricted HTTP preview uses test coordinates and a throwaway login. The regular deployment instructions below still require private HTTPS for real data.

Open [Scene review](http://127.0.0.1:5051/) on the same Mac. If the server has stopped, run these commands once in Terminal and leave the window open.

```sh
cd ~/Documents/Skydive/FloodSense
./start.command
```

Double-clicking start.command in Finder also invokes the launcher if macOS permits. Stop a Terminal launch with Control-C. Use a free port with FIELD_PORT=5052 if needed and change the client URL to match. The classic dashboard is at [/index.html](http://127.0.0.1:5051/index.html). Use the launcher for local work. The original cloud entry point has different binding and CORS settings.

1. Leave FloodNet **10169** and **Pilot skip decoder** selected. Click **Analyze scene**. Or choose an authorized JPEG or PNG before analyzing. Web limits are 25 MiB per request and 25 MP per upload.
2. Check the method and fallback line. Adjust mask opacity. The sample annotation option displays known labels, never a model prediction. RGB detection and relative scene inference can still run for a labelled sample.
3. Read the draft and download PDF or Word. Source links open external sites only on click. IDs locate local paraphrases in [the corpus](knowledge_base/reviewed.json). MH numbers are reading snapshot identifiers, not official clause numbers. NIDM links to page 5. General guidance has no operational validation.
4. Web analysis runs without login and does not populate authenticated history. Temporary mask files can remain on disk. New exports stream from memory. SQLite history includes predicted masks, coordinates and results. Queued photos remain in app storage until confirmation or discard. Use non-sensitive research inputs only.

## What runs

The launcher uses the existing ~/Flood-Sense/.venv/bin/python interpreter. Set FLOODSENSE_PYTHON to override it. Data, models and the separate YOLO interpreter live in the current checkout under .local and are not included with a fresh Git clone. No automatic installation. Defaults use cached FloodNet validation photos, skip.pt, ade, depth and generic yolo11n.pt. FIELD_DATA, FIELD_SEGMENT, FIELD_ADE, FIELD_DEPTH and FIELD_YOLO override those paths with trusted local assets. The two-class KIOS fine-tune remains experimental and opt-in. Inference runs serially on loopback. The server rejects foreign origins and hosts. No deployment server or real accounts were configured.

The skip mask is predicted at 160 square and nearest-resized to the shared 512 square analysis grid. Counts refer to connected image regions. Water plus flooded road fraction excludes buildings and pools. The labelled broader mask proxy in the documents includes both. Relative proximity is normalized per scene. It cannot measure water depth. Contact flags use the lower third of a detection and have no risk labels. Missing references mean unavailable severity and confidence and a null severity score. No active route substitutes a default tier or estimated physical area. The legacy dashboard contains static historical comparisons. No mocked inference drives Scene review.

## Expo and authentication

Follow [mobile setup](mobile/README.md) to supply FIELD_USERS as a private JSON mapping of usernames to Werkzeug password hashes before starting the server. No default login. An unconfigured server returns 503 for login. Do not add credentials to client configuration. From a second terminal with a compatible Expo SDK 58 client on an iOS simulator use

```sh
cd ~/Documents/Skydive/FloodSense/mobile
EXPO_PUBLIC_FIELD_URL=http://127.0.0.1:5051 EXPO_NO_TELEMETRY=1 EXPO_NO_DOTENV=1 npm start -- --offline --localhost
```

An actual phone's loopback is the phone itself. Private HTTPS and native device setup remain future work. Only Apple Command Line Tools were present. xcodebuild -version reported that Xcode was required. adb and the usual Android SDK directory were absent. Both Hermes bundles built offline, without a signed app, simulator or device run. Only approved app dependencies were upgraded. No paid builds or tunnels.

## Verification

From the repository root with the dashboard running, use the same caches and installed environments.

```sh
node --check dashboard/workspace.js
bash evidence/recheck.sh
~/Flood-Sense/.venv/bin/python -B evidence/app_smoke.py
~/Flood-Sense/.venv/bin/python -B -m evidence.mobile_smoke
```

- [Live HTTP test](evidence/application/smoke.txt) used validation 10169 via sample selection and upload. Both used skip without fallback. The detector ran and returned zero boxes. That does not establish absence of people. Both documents preserved severity abstention, all three passages, their IDs, sources, sections and URLs. The PDF check reads text operators for these ReportLab files, without a visual layout review. The user verified the analysis in Safari before the exporter restart. The final restart was checked over HTTP.
- [Mobile HTTP test](evidence/application/mobile-smoke.txt) used temporary credentials, a temporary database and fixture coordinates on a separate ephemeral loopback port. It exercised real models, mask, cited report, retry, history, logout and token rejection. The [queue tests](evidence/application/recheck-node.txt) use simulated network and storage.
- [30 Python tests](evidence/application/recheck-python.txt), [bundle build](evidence/application/recheck-build.txt), [offline warning](evidence/application/recheck-expo.txt) and [integrity checks](evidence/application/app-check.txt). Offline Expo dependency validation is limited. No new performance study. The initial launcher indentation error was fixed. The live test harness uses installed Werkzeug and standard HTTP after requests was absent and the first builder invocation needed explicit closing.
- **Credential action required.** Revoke or rotate the potentially exposed Groq key; rotation has not been performed. An earlier local history contained a fallback, which was removed from the working tree before the unpublished local history was consolidated with the user's explicit authorization. The sanitized integration branch is published for review, and the target repository's `main` history was not rewritten. The pull request has not been merged.
