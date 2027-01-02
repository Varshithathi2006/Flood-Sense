const {answer}=require("./chat");
const test=require("node:test");
const assert=require("node:assert/strict");
const fixture=(fraction)=>({
  visual:{scene:{water_fraction:fraction},detections:{status:"unavailable"}},
  incident_report:{damage_assessment:{flooded_road_pct:0},prioritized_actions:[]},retrieved_protocols:[]
});
test("questions stay with the active report, zero differs from missing",()=>{
  assert.match(answer(fixture(.123),"How much water?"),/12.30%/);
  assert.match(answer(fixture(0),"How much water?"),/0.00%/);
  assert.doesNotMatch(answer(fixture(null),"How much water?"),/%/);
  assert.match(answer(fixture(null),"How many people?"),/unavailable/);
  assert.match(answer(null,"Describe"),/select a case/);
});
test("no depth, safety or unsupported advice claims",()=>{
  const r=fixture(null);
  assert.match(answer(r,"Is the road safe?"),/cannot establish/);
  assert.match(answer(r,"How deep?"),/depth is unavailable/);
  assert.match(answer(r,"What should I do?"),/No supported/);
  assert.match(answer(r,"What is tomorrow's forecast?"),/can’t answer/);
  r.retrieved_protocols=[{citation_tag:"[1]",url:"https://example.org",content:"fixture",section:"test",source_doc:"example"}];
  r.incident_report.prioritized_actions=[{action_details:"fixture",citation:"[1] https://example.org"}];
  assert.match(answer(r,"Guidance"),/fixture\n\[1\] example · test\nhttps:\/\/example.org/);
});
