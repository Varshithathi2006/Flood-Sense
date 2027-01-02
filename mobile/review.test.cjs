const test=require("node:test");
const assert=require("node:assert/strict");
const {originalFor,supportedPassages}=require("./review");

test("case log never overlays a different upload or a missing original",()=>{
  const local={id:"one",uri:"file:///photo"};
  assert.equal(originalFor(local,{id:"one"}),local.uri);
  assert.equal(originalFor(local,{id:"two"}),null);
  assert.equal(originalFor(null,{id:"one"}),null);
});
test("draft abstains when the passage or citation differs",()=>{
  const row={content:"example",citation_tag:"[1]",url:"https://example.org"};
  const action={citation:"[1] https://example.org",action_details:"example"};
  const report={retrieved_protocols:[row],incident_report:{prioritized_actions:[action]}};
  assert.deepEqual(supportedPassages(report),[row]);
  action.action_details="other";
  assert.deepEqual(supportedPassages(report),[]);
  action.action_details="example";
  action.citation="[2] https://example.org";
  assert.deepEqual(supportedPassages(report),[]);
});
test("native research cards match the local pilot evidence",()=>{
  const {splits,results}=require("../evidence/comparison.json");
  const code=require("node:fs").readFileSync(__dirname+"/App.js","utf8");
  for (const [key,label] of [["miou","Mean IoU"],["accuracy","Pixel accuracy"]])
    assert.ok(code.includes(JSON.stringify([(results.skip.test[key]*100).toFixed(2)+"%",label])));
  assert.ok(code.includes(JSON.stringify([String(splits.test.length),"Test scenes"])));
});
