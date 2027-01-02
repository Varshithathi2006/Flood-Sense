# Isolated project installations

The approved project-local installation completed. [Commands, verification, caveats and tests](detection/REPORT.md). Links below are package releases and declared licences. Redistribution and production use require separate licence review.

## YOLO training and evaluation

macOS arm64, CPython 3.14.6, 16 GiB Apple Silicon. [All 38 pinned wheels](yolo-macos-arm64.txt) installed under .local/yolo-env after SHA-256 verification. pip check passed. The original web environment retains its headless OpenCV build. MPS training and CPU scoring succeeded. The downloaded [YOLO11n weights](https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt) and derived checkpoint remain local. Review [Ultralytics licensing](https://www.ultralytics.com/license). No commercial licence was acquired.

| PyPI package | Version | Licence or declared expression |
|---|---|---|
| [anyio](https://pypi.org/project/anyio/4.17.0/) | 4.17.0 | MIT |
| [certifi](https://pypi.org/project/certifi/2026.11.20/) | 2026.11.20 | MPL-2.0 |
| [charset-normalizer](https://pypi.org/project/charset-normalizer/3.5.3/) | 3.5.3 | MIT |
| [contourpy](https://pypi.org/project/contourpy/1.4.0/) | 1.4.0 | BSD-3-Clause |
| [cycler](https://pypi.org/project/cycler/0.12.1/) | 0.12.1 | BSD-3-Clause |
| [filelock](https://pypi.org/project/filelock/4.7.0/) | 4.7.0 | MIT |
| [fonttools](https://pypi.org/project/fonttools/4.69.1/) | 4.69.1 | MIT |
| [fsspec](https://pypi.org/project/fsspec/2026.9.0/) | 2026.9.0 | BSD-3-Clause |
| [h11](https://pypi.org/project/h11/0.16.0/) | 0.16.0 | MIT |
| [httpcore2](https://pypi.org/project/httpcore2/2.18.4/) | 2.18.4 | BSD-3-Clause |
| [httpx2](https://pypi.org/project/httpx2/2.18.4/) | 2.18.4 | BSD-3-Clause AND MIT |
| [idna](https://pypi.org/project/idna/3.22/) | 3.22 | BSD-3-Clause |
| [jinja2](https://pypi.org/project/jinja2/3.1.6/) | 3.1.6 | BSD-3-Clause |
| [kiwisolver](https://pypi.org/project/kiwisolver/1.5.1/) | 1.5.1 | BSD-3-Clause |
| [markupsafe](https://pypi.org/project/markupsafe/3.0.4/) | 3.0.4 | BSD-3-Clause |
| [matplotlib](https://pypi.org/project/matplotlib/3.11.2/) | 3.11.2 | Matplotlib licence (PSF-derived) |
| [mpmath](https://pypi.org/project/mpmath/1.3.0/) | 1.3.0 | BSD-3-Clause |
| [networkx](https://pypi.org/project/networkx/3.7/) | 3.7 | BSD-3-Clause |
| [numpy](https://pypi.org/project/numpy/2.6.0/) | 2.6.0 | BSD-3-Clause AND 0BSD AND MIT AND CC0-1.0 |
| [opencv-python](https://pypi.org/project/opencv-python/5.1.0.95/) | 5.1.0.95 | Apache-2.0 metadata, MIT packaging and bundled third-party notices |
| [packaging](https://pypi.org/project/packaging/26.4/) | 26.4 | Apache-2.0 OR BSD-2-Clause |
| [pillow](https://pypi.org/project/pillow/13.0.0/) | 13.0.0 | MIT-CMU |
| [psutil](https://pypi.org/project/psutil/7.2.2/) | 7.2.2 | BSD-3-Clause |
| [pyparsing](https://pypi.org/project/pyparsing/3.3.4/) | 3.3.4 | MIT |
| [python-dateutil](https://pypi.org/project/python-dateutil/4.0.0/) | 4.0.0 | BSD-3-Clause |
| [requests](https://pypi.org/project/requests/2.32.5/) | 2.32.5 | Apache-2.0 |
| [scipy](https://pypi.org/project/scipy/1.18.1/) | 1.18.1 | BSD-3-Clause and bundled notices |
| [setuptools](https://pypi.org/project/setuptools/84.2.1/) | 84.2.1 | MIT |
| [sympy](https://pypi.org/project/sympy/1.14.0/) | 1.14.0 | BSD-3-Clause |
| [torch](https://pypi.org/project/torch/2.16.0/) | 2.16.0 | Apache-2.0 AND Apache-2.0 WITH LLVM-exception AND BSD-2-Clause AND BSD-3-Clause AND BSL-1.0 AND ISC AND MIT AND Zlib |
| [torchvision](https://pypi.org/project/torchvision/0.29.2/) | 0.29.2 | BSD-3-Clause |
| [truststore](https://pypi.org/project/truststore/0.10.5/) | 0.10.5 | MIT |
| [typing-extensions](https://pypi.org/project/typing-extensions/4.16.0/) | 4.16.0 | PSF-2.0 |
| [tzdata](https://pypi.org/project/tzdata/2026.6/) | 2026.6 | Apache-2.0 |
| [ultralytics](https://pypi.org/project/ultralytics/8.4.271/) | 8.4.271 | AGPL-3.0 |
| [ultralytics-platform](https://pypi.org/project/ultralytics-platform/0.2.28/) | 0.2.28 | AGPL-3.0-only |
| [ultralytics-thop](https://pypi.org/project/ultralytics-thop/2.2.7/) | 2.2.7 | AGPL-3.0 |
| [urllib3](https://pypi.org/project/urllib3/2.8.1/) | 2.8.1 | MIT |

## Expo SDK 58 upgrade

The historical SDK 54 installation, lock and inventory are preserved in commit 836af2f. The pre-install proposal's missing-lockfile statement was superseded at d55b950. The user's iPhone required 58.0.0. After explicit approval, Expo 58.1.5 was checked against SHA-512 from [official npm metadata](https://registry.npmjs.org/expo/58.1.5). Its bundledNativeModules.json supplied the compatibility ranges. Resolved direct versions were pinned exactly.

| Official npm package | Version | Declared licence |
|---|---|---|
| [expo](https://www.npmjs.com/package/expo/v/58.1.5) | 58.1.5 | MIT |
| [react](https://www.npmjs.com/package/react/v/19.3.0) | 19.3.0 | MIT |
| [react-native](https://www.npmjs.com/package/react-native/v/0.88.2) | 0.88.2 | MIT |
| [expo-crypto](https://www.npmjs.com/package/expo-crypto/v/58.0.9) | 58.0.9 | MIT |
| [expo-file-system](https://www.npmjs.com/package/expo-file-system/v/58.0.18) | 58.0.18 | MIT |
| [expo-image-picker](https://www.npmjs.com/package/expo-image-picker/v/58.0.10) | 58.0.10 | MIT |
| [expo-location](https://www.npmjs.com/package/expo-location/v/58.0.24) | 58.0.24 | MIT |

Existing Node 24.21.0 and npm 11.19.0. Resolution and testing used .local/sdk58 before promotion. The old installed dependency tree was moved to .local/sdk54-backup. Only app packages were changed. Reproduce the pinned install in an isolated copy with package.json and package-lock.json.

```sh
npm ci --ignore-scripts --no-audit --no-fund --registry=https://registry.npmjs.org --cache ../npm-cache --fetch-retries=1 --fetch-timeout=30000 --fetch-retry-mintimeout=1000
npm ls --all --offline
EXPO_NO_TELEMETRY=1 EXPO_NO_DOTENV=1 EXPO_OFFLINE=1 CI=1 node_modules/.bin/expo install --check
```

From repository root run `python3 -B -m evidence.check_mobile`. [Lock and cache audit](application/sdk58-audit.txt) and [all paths, declared licences, npm URLs and integrity values](mobile-packages.csv). All 469 installed package versions, manifest licence fields and cached SHA-512 hashes matched the v3 lock. 21 optional dependencies absent on this Mac were checked as metadata only. No publisher authentication, online advisory or independent licence audit. Expo reported current dependencies with a warning that offline validation is unreliable.

[Phone verification](../mobile/IPHONE.md) includes two isolated preview exports and regular platform builds. The CLI now returns a Response for manifest generation. Its QR printer replaces the removed qrcode-terminal module. The CLI output decoded to the expected fixture URL after excluding its trailing blank line. Native device compatibility remains unverified. Historical reports reflect the earlier installation.
