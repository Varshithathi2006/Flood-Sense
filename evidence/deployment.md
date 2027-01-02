# Standalone deployment preparation evidence

This evidence records a local build and checks only. No Docker image, EAS cloud build, public API, database or production account was created.

## Expo app

From `mobile/`:

```sh
npm test
npm ls --depth=0
EXPO_OFFLINE=1 EXPO_NO_DOTENV=1 EXPO_NO_TELEMETRY=1 ./node_modules/.bin/expo config --json
EXPO_OFFLINE=1 EXPO_NO_DOTENV=1 EXPO_NO_TELEMETRY=1 ./node_modules/.bin/expo export --no-bytecode --platform ios --platform android --max-workers 2 --output-dir /private/tmp/floodsense-owner-export
```

`npm test`: 3 passed, 0 failed. The checks cover the durable upload queue, owner separation, retry/replay and HTTPS-origin validation.

The final Expo config reports owner `varshithathi006`. The Expo export completed offline after that config change. Both platform exports had zero additional assets and included the backend address editor and image chat UI.

| Platform | Bundle bytes | SHA-256 |
|---|---:|---|
| iOS | 1,039,865 | `bc2fd0c73a3991ad945b37bdb054d8851529ddf5b08df95be85fee5cdf789792` |
| Android | 1,044,644 | `43ab92428646e89a28a96191b11822bf66cbd9bb58ed451953b26c00de47b76d` |

The installed top-level packages matched `mobile/package.json`: Expo 58.1.5, React 19.3.0, React Native 0.88.2, Expo Crypto 58.0.9, FileSystem 58.0.18, ImagePicker 58.0.10 and Location 58.0.24. `mobile/package-lock.json` contains 490 package entries with SHA-512 integrity values; every recorded resolved URL was on `registry.npmjs.org`. No `npm install` was performed during these checks.

## Python checks and limitations

```sh
.local/yolo-env/bin/python -m unittest discover -s tests -p 'test_detect.py' -v
.local/yolo-env/bin/python -m unittest discover -s tests -p 'test_segment.py' -v
.local/yolo-env/bin/python -m unittest discover -s tests -p 'test_phone.py' -v
python3 -m compileall -q field/api.py tests/test_api.py tests/test_phone.py
python3 -c 'import ast, pathlib; files=[pathlib.Path("field/api.py"),pathlib.Path("tests/test_api.py"),pathlib.Path("tests/test_phone.py")]; [(ast.parse(p.read_text()),print("syntax ok:",p)) for p in files]'
git diff --check
```

- `test_detect.py`: 4 passed, 1 skipped. The skipped case needs the separately isolated local YOLO assets.
- An earlier focused `tests/test_api.py` run recorded 4 tests and `OK` in the local `.local/api-postgres-test.log`. Its PostgreSQL contract used a stub driver; it is not a live database test. A fresh full Python rerun remains blocked by the current interpreter environment.
- `test_segment.py`: the Python process aborted with `bad err=11 in Xbyak::Error` (exit 134); no segmentation test result is claimed.
- `test_phone.py`: could not import because Werkzeug is missing from the available `.local/yolo-env` (`ModuleNotFoundError`). No dependencies were installed to work around this.
- `compileall` could not write generated `.pyc` files under the restricted workspace (`PermissionError`). The read-only AST parse command immediately after it passed for the changed Python API and test files.
- AST syntax checks for the changed Python API and test files passed. `git diff --check` exited 0.
- A complete Python suite and a live PostgreSQL integration test remain unverified.
- After the user selected the personal Expo owner, the bounded `eas init --account varshithathi006 --non-interactive --json` attempt failed with `request to https://api.expo.dev/graphql failed, reason: getaddrinfo ENOTFOUND api.expo.dev`. No EAS project was created and no cloud build was submitted.

## Deployment boundaries

The selected personal EAS owner is not linked because Expo API DNS resolution failed. No EAS build was submitted. The inspected Render service points at this repository and was left unchanged; it remains the legacy research dashboard service. No PostgreSQL service or production credentials exist. The app still needs persistent database storage, private auth/database configuration, and a reachable HTTPS API before phone end-to-end use. Physical iPhone installation additionally needs Apple signing access.
