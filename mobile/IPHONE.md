# Expo Go on your iPhone

The private launcher defaults to Safari and keeps Expo networking disabled. Use it without an account to test login, upload, analysis and history. The Safari version has no offline queue. A second private preview can use `./phone.command --port 8082` while 8081 is occupied.

## Expo Go on a physical iPhone

SDK 58.0.0 matches this project, but [Expo also requires the same account on the phone and CLI](https://docs.expo.dev/troubleshooting/expo-go-sign-in-required/). An offline anonymous manifest cannot satisfy this. No account was provisioned. If you already have an account and choose to contact Expo, sign in to Expo Go and use the installed CLI from your own terminal. Do not send credentials to chat. Stop an old 8081 preview first with Control-C after finishing any uploads.

```sh
cd ~/Documents/Skydive/FloodSense
(cd mobile && ./node_modules/.bin/expo login)
./phone.command --expo-account
```

The login is managed by Expo CLI and can persist. To sign out afterward use `(cd mobile && ./node_modules/.bin/expo logout)`. The opt-in launcher exports locally, then allows the CLI to look up its signed-in account for the manifest. It does not publish the app. Restart the launcher after sign-in since this preview generates a static manifest once per launch. Scan the new QR. Signed-in execution on a physical phone remains unverified. Skip these steps if you do not want external authentication.

## First session

1. Put the Mac and iPhone on the same **trusted private Wi-Fi**. Avoid shared, campus, guest and public networks. The test is unencrypted HTTP, including the temporary password, session token and photo. Only use the supplied public sample or a non-sensitive test image without private metadata. Never reuse an account password.
2. On iPhone open **Settings → Wi-Fi → ⓘ** next to the active network. Find **IPv4 Address → IP Address**. Use the phone address, not Router or the Wi-Fi hardware address.
3. In Mac Terminal run this for Safari, or use the Expo Go command above instead

   ```sh
   cd ~/Documents/Skydive/FloodSense
   ./phone.command
   ```

4. Enter the iPhone IPv4 address, then choose a unique throwaway password of 12–128 characters. Typing is hidden. Wait for the QR code. Leave Terminal open. A new temporary server database is created each launch.
5. Scan the QR with iPhone Camera. The default opens Safari. The account-enabled launcher opens Expo Go. Alternatively open the exact **http://…:8081/check** address printed by Terminal in iPhone Safari and choose the matching client. If prompted, allow Expo Go local network access for this test. Do not use 127.0.0.1 on the iPhone.
6. Confirm the **Private Wi-Fi test** notice and the Mac address match Terminal. Username is **preview**. Enter the temporary password and tap **Continue**. An incorrect password should give Invalid credentials. Never paste passwords into chat.
7. In Expo Go tap **Residential open ground**. This downloads a cached validation photo from the Mac to the phone. Inspect the preview and tap **Run segmentation** to upload it through the real queue. Wait for results. In Expo Go check **0 queued** and **Up to date**. No photo library or GPS permission is needed. **0, 0 is a test fixture**. It is never the incident location. For the picker path use **Choose a non-sensitive test photo** and a JPEG or PNG under 10 MB and 20 MP. HEIC is unsupported.
8. Open **Image inspection** for the pilot mask, class legend, relative proximity and detector status, then **Draft SITREP** for the cited guidance. On the cached sample the API produced three passages, zero boxes and unavailable severity and confidence. These are experimental outputs. No field decisions or water depth estimates. Under **History** tap the report to reopen it. Sign out and back in before stopping to check session history.
9. Optional Expo Go retry check: after the sample preview loads, turn Wi-Fi off, save, then reconnect to the same network and tap **Retry uploads and refresh**. Keep the app open and the Mac server running. Check that only one new history entry appears. This physical-device scenario is unverified.
10. Finish or discard pending uploads, sign out and press **Control-C** in Terminal. Normal shutdown deletes the temporary server database, hash context and bundle. Device caches and pending copies can remain in Expo Go. A new launch uses a different preview scope, so do not count on recovering a pending upload after restarting the server.

## Connection checks

- **No QR** — use the Terminal error to check the phone IP, Mac Wi-Fi and whether 8081 is occupied. The launcher needs the existing local caches and Python environment on this Mac.
- **Safari cannot open /check** — check the full URL, Wi-Fi, local network permission and whether the network isolates devices. HTTP 403 means the allowed phone IP or Host did not match. Recheck the phone IP and relaunch. Do not disable the firewall or open public ports.
- **Safari succeeds but Expo Go fails** — confirm local network permission for Expo Go, scan the latest QR and check for a client SDK mismatch. If SDK 54 still appears, stop the old launcher. Scan the new QR after restarting. If an error persists, retain the exact message. From the printed /check page choose **Test in Safari** to use the same temporary login, upload, analysis and history. Safari has no offline queue. Neither client was tested on the physical phone after this upgrade.
- **Login fails** — use preview and this launch's password. A server restart ends the prior session and history. A 503 from the dashboard's unconfigured login indicates the wrong server.

## Implementation and verification

The launcher binds to one RFC1918 Wi-Fi IPv4 address. Flask checks the actual source IP, Host and browser origin. IP filtering is not encryption or device identity. Other LAN clients may see an open TCP port but should receive no app content. The authenticated API runs separately from the dashboard with temporary local storage. The login, photo, detector, segmentation, depth and extractive report are real. The test mode disables location capture. The ordinary client retains its original HTTPS or simulator URL policy.

The preview uses the installed Expo CLI manifest generator and an offline plain-JavaScript iOS export with --no-bytecode, with no live Metro debugger or hot reload. The adapter depends on this SDK's CLI internals. Each launch isolates Metro's temporary cache because a prior export reused a stale inlined hostname. [Cache checks](../evidence/application/phone-cache.txt) switch between two test networks and a normal simulator export. The [loopback HTTP test](../evidence/application/phone-http.txt) fetched the launch manifest and bundle and tested login without opening a Wi-Fi listener. The [Python checks](../evidence/application/phone-python.txt) exercise the actual bundle and the API via a Flask test client using simulated IPs. [Node checks](../evidence/application/phone-node.txt) cover address selection, queue persistence and retries. The physical iPhone reached the green UI, signed in and fetched history. After the encoder fix, the phone mounted the new build, signed in and received two successful report POST responses. Photo permissions and network transitions still need device confirmation.

From the repository root, reproduce with the installed tools.

```sh
~/Flood-Sense/.venv/bin/python -B -m evidence.phone_http
node --test tests/workspace.test.cjs mobile/*.test.cjs
~/Flood-Sense/.venv/bin/python -B -m evidence.phone_cache
RUN_PHONE=1 RUN_LOCAL_MODELS=1 RUN_KIOS=1 RUN_LOCAL_YOLO=1 HF_HUB_OFFLINE=1 ~/Flood-Sense/.venv/bin/python -B -m unittest discover -s tests -v
```

## Reading preview logs

A 200 for / or /phone.bundle confirms a download only. A 204 for /v1/preview-ready comes from the mounted Expo login screen in private preview mode. It carries no location, password or device identifier. Successful sign-in and submission are separate POST requests to /v1/login and /v1/reports. The /message packager WebSocket stays connected for transport control frames only. This preview has no remote debugger or hot reload.

The Mac-only temporary password page at 127.0.0.1:5099 is specific to the assistant-launched test session. Open it on that Mac. With phone.command you choose your own temporary password instead. No credential page is created for manual launches.

## Recovering an SDK 58 queued upload

The original iPhone session reached the mounted screen (204), login (200 after three 401s), report history (200) and sample (200). No report POST reached Flask. The installed Expo encoder reproduced the phone's “Unsupported FormDataPart implementation” error with a URI-only file. The client now reads the saved photo using Expo File.bytes() with an explicit JPEG or PNG filename and MIME type. It reuses the original ID and location and requires a matching receipt before deleting the queue entry.

For this in-place repair, reopen the same QR on trusted Wi-Fi, use the refreshed temporary password and wait for automatic retry. If a photo remains queued, tap **Retry uploads and refresh**. Avoid selecting the photo again. Standalone launcher restarts create a fresh storage scope and temporary database. Finish pending uploads before ending a session.

The commands above passed 15 Node and 37 Python tests after the Android preview update. The Node checks use the installed Expo FormData patch and multipart encoder with a file reader fixture. The Python phone test sends that encoder's FloodNet 10169 bytes to a Flask test client, checks real analysis, overlay, unavailable severity and three guidance items, then verifies replay returns one history item. Native file access and Wi-Fi transport are outside that test.

## Website-style workspace

The native home follows the public FloodSense landing page and /studio navigation. Tap **Explore a sample**, sign in, review FloodNet validation image 10169 and tap **Run segmentation**. For a new photo use **Analyze an image** and choose a public JPEG or PNG. Use **Original**, **Overlay** and **Mask** and adjust the overlay with + or −. The original is available only while its matching local file remains accessible in the active review. The case log stores predictions and reports without original photos. Sign out from Image analysis or Case log.

The restricted preview serves a fixed sample and a cached local skip-decoder mask for the comparison on the home screen. The authenticated Flask test checks that the sample mask matches the report. The Research screen uses the [local 24-image evaluation](../evidence/comparison.json). The hosted model, its scores, camera capture, translated controls, confidence and error maps, hosted AI chat and 3D tools are outside this native build. Physical layout and gestures on the redesigned screens still need iPhone verification.

## Image chat

Open **Case log**, select a case and tap **Ask about this image**. The **Image chat** tab uses the selected report. A new analysis selects the latest result. Ask about coverage, roads, buildings, detection counts, severity, depth, predicted classes or cited guidance. The rule-based matcher runs on the phone and reads the report only. It does not reinterpret the photo, handle general follow-ups or send questions to a language model. Each question should name its subject. It retains at most 20 exchanges per case in session memory. Clear a thread with **Clear this chat** or sign out to clear all threads.

## Installing on your own iPhone

Expo Go runs the temporary preview described above. Keep the Mac awake and on the same private network. A GitHub push alone does not install an app or host a Python API.

For an independent iOS app, first arrange a reachable, private HTTPS deployment of the [authenticated field API](README.md) and its local model assets. Set FIELD_USERS and FIELD_DB privately on the server. Verify /v1/reports rejects anonymous access. Keep the dashboard development server private. Disable the preview variables and set EXPO_PUBLIC_FIELD_URL to the HTTPS origin without /v1. This value is visible in the binary. Do not include secrets.

On a Mac with full Xcode, compatible CocoaPods and the locked npm dependencies, connect and trust the iPhone and enable Developer Mode if prompted. Verify the provisional ios.bundleIdentifier in mobile/app.json. Use your own signing team in Xcode. From the repository root, after approving the native tooling and any required downloads, use these commands with your actual origin.

```sh
cd mobile
unset EXPO_PUBLIC_PREVIEW_HOST EXPO_PUBLIC_PREVIEW_PORT
export EXPO_PUBLIC_FIELD_URL=https://api.example.invalid
./node_modules/.bin/expo run:ios --device --configuration Release
```

The command can generate native files and install dependencies. If automatic signing requires configuration, open the generated ios workspace in Xcode, select the app target and your team in Signing & Capabilities, then retry. Verify sign-in, submission, case history and chat with the Mac preview stopped. A release build still needs the API for login, analysis and syncing.

[Expo local builds](https://docs.expo.dev/guides/local-app-development/) · [Apple personal testing limits](https://developer.apple.com/help/account/basics/about-your-developer-account). Free Personal Team provisioning expires after seven days. TestFlight distribution requires Apple Developer Program membership. Native signing and distribution remain unverified.
