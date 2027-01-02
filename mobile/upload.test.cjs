const test = require("node:test");
const assert = require("node:assert/strict");
const {reportBody} = require("./upload");
const {ExpoForm,convertFormDataAsync}=require("./encode-fixture.cjs");
test("SDK rejects old URI-only photo before any HTTP request",async()=>{
  const body = new ExpoForm();
  body.append("image",{uri:"file:///queue/photo",name:"photo.jpg",type:"image/jpeg"});
  await assert.rejects(convertFormDataAsync(body),/Unsupported FormDataPart implementation/);
});
for (const [mime,ext] of [["image/jpeg","jpg"],["image/png","png"]]) {
  test("SDK encodes queued "+mime+" with exact bytes and location",async()=>{
    const data = new Uint8Array([255,0,99,128,13,10,80,23]);
    class FileFixture {
      constructor(uri){assert.equal(uri,"file:///queue/photo");}
      async bytes(){return data;}
    }
    const form=reportBody("file:///queue/photo",{latitude:0,longitude:-3.5,mime},FileFixture,ExpoForm);
    const {body,boundary}=await convertFormDataAsync(form);
    const parsed=await new Response(body,{headers:{"Content-Type":"multipart/form-data; boundary="+boundary}}).formData();
    assert.equal(parsed.get("image").name,"photo."+ext);
    assert.equal(parsed.get("image").type,mime);
    assert.deepEqual(new Uint8Array(await parsed.get("image").arrayBuffer()),data);
    assert.equal(parsed.get("latitude"),"0");
    assert.equal(parsed.get("longitude"),"-3.5");
  });
}
test("unreadable files fail without sending an empty photo",async()=>{
  const form=reportBody("file:///queue/photo",{latitude:0,longitude:0,mime:"image/jpeg"},
    class {async bytes(){throw Error("read failed");}},ExpoForm);
  await assert.rejects(convertFormDataAsync(form),/read failed/);
});
