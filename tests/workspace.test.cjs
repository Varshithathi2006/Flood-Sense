const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

test("Review switches between original and overlay without losing opacity",async()=>{
  const source = fs.readFileSync("dashboard/workspace.html","utf8");
  const elements = {};
  for(const [,id] of source.matchAll(/id="([^"]+)"/g)){
    elements[id] = {style:{}, files:[], selectedOptions:[],setAttribute(k,v){this[k]=v;}};
  }
  elements.boxes.getContext=()=>({clearRect(){}});
  elements.opacity.value="50";
  const browser={
    document:{getElementById:id=>elements[id],querySelectorAll:()=>[]},
    fetch:async()=>({ok:true,json:async()=>({samples:[]})}),
  };
  vm.runInNewContext(fs.readFileSync("dashboard/workspace.js","utf8"),browser);
  await new Promise(r=>setImmediate(r));
  assert.ok(elements.run.disabled);
  elements.overlay.onclick();
  assert.equal(elements.mask.style.opacity,.5);
  elements.opacity.value="73";
  elements.opacity.oninput();
  elements.original.onclick();
  assert.equal(elements.mask.style.opacity,0);
  assert.ok(elements.boxes.hidden);
  assert.equal(elements.original["aria-pressed"],"true");
  elements.overlay.onclick();
  assert.equal(elements.mask.style.opacity,.73);
  assert.equal(elements.boxes.hidden,false);
  assert.equal(elements.overlay["aria-pressed"],"true");
});

test("Web and Expo share brand colors and the preview keeps the class palette",()=>{
  const css=fs.readFileSync("dashboard/theme.css","utf8");
  const expo=fs.readFileSync("mobile/App.js","utf8");
  for(const [,key,value] of css.matchAll(/--(forest|ink|leaf|muted|mint|line|paper):(#[0-9a-f]{6})/g))
    assert.ok(expo.includes(key+':"'+value+'"'),key);
  for(const page of ["dashboard/index.html","dashboard/workspace.html","mobile/try.html"]){
    const html=fs.readFileSync(page,"utf8");
    assert.ok(html.includes("theme.css") && html.includes('class="wordmark"'));
  }
  assert.ok(expo.includes('c.color.join'));
});
