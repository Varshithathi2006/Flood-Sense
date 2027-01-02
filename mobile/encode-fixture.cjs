// Load actual SDK 58 JS without native bindings. Node requires an explicit .js
// extension for the encoder's relative ESM import.
const {registerHooks} = require("node:module");
const hooks = registerHooks({resolve(name,context,next) {
  if (name==="../../utils/blobUtils" && context.parentURL.endsWith("/convertFormData.js"))
    return next(name+".js",context);
  return next(name,context);
}});
const {installFormDataPatch}=require("./node_modules/expo/build/winter/FormData.js");
const {convertFormDataAsync}=require("./node_modules/expo/build/winter/fetch/convertFormData.js");
hooks.deregister();
const ExpoForm=installFormDataPatch(class { constructor(){ this._parts=[]; } });
module.exports={ExpoForm,convertFormDataAsync};

if (require.main===module) {
  const {reportBody}=require("./upload");
  const data=require("node:fs").readFileSync(0);
  const form=reportBody("file:///queue/photo",{latitude:0,longitude:0,mime:"image/jpeg"},
    class {async bytes(){return data;}},ExpoForm);
  convertFormDataAsync(form,"FloodSenseFixture").then(({body})=>process.stdout.write(body));
}
