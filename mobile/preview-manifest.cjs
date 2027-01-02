// Generate an offline Expo Go manifest using the CLI pinned by this project's lock.
// This app has no extra bundled assets. Do not run a Metro development listener.
const fs = require("node:fs");
const {ExpoGoManifestHandlerMiddleware} = require("./node_modules/expo/node_modules/@expo/cli/build/src/start/server/middleware/ExpoGoManifestHandlerMiddleware");
async function main() {
  const [host, out, platform="ios"] = process.argv.slice(2);
  if (!["ios","android"].includes(platform)) throw Error("Unsupported platform");
  const tool = new ExpoGoManifestHandlerMiddleware(process.cwd(), {
    mode: "production", constructUrl: ({scheme}) => (scheme ? scheme+"://" : "") + host
  });
  tool.mutateManifestWithAssetsAsync = async () => {};
  const response = await tool._getManifestResponseAsync({
    platform, hostname:host.split(":")[0], responseContentType:2
  });
  const manifest = await response.json();
  if (manifest.runtimeVersion !== "exposdk:58.0.0" || manifest.extra.expoClient.sdkVersion !== "58.0.0") throw Error("Recheck Expo Go compatibility.");
  if (process.env.FLOODSENSE_REQUIRE_EXPO_ACCOUNT && !manifest.extra.expoGo.username)
    throw Error("No verified Expo CLI account. Use your existing account in both Expo Go and Expo CLI.");
  delete manifest.extra.expoClient._internal;
  manifest.extra.expoGo.developer.projectRoot = "/floodsense-field";
  manifest.extra.scopeKey = "@anonymous/floodsense-field-"+manifest.id;
  manifest.launchAsset.url = "http://"+host+"/phone.bundle?platform="+platform+"&version="+manifest.id;
  fs.writeFileSync(out, JSON.stringify(manifest));
}
main().catch(e=>{console.error(e); process.exitCode=1;});
