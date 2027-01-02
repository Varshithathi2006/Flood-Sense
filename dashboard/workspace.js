"use strict";
const el = id => document.getElementById(id);
const ctx = el("boxes").getContext("2d");
let result, url;
function notice(text) { el("notice").textContent = text; }
function item(parent, tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  parent.append(node);
  return node;
}
function reset() {
  result = null;
  el("estimates").hidden = true;
  el("image-name").textContent = el("photo").files.length ? "Upload" : "FloodNet · "+el("sample").value;
  el("layers").hidden = el("mask").hidden = el("report").hidden = true;
  el("metrics").textContent = "Select Analyze scene to run the models locally.";
  el("objects").textContent = "";
  ctx.clearRect(0,0,512,512);
}
function preview() {
  reset();
  if (url) URL.revokeObjectURL(url);
  const file = el("photo").files[0];
  url = file ? URL.createObjectURL(file) : null;
  const src = url || el("sample").selectedOptions[0]?.dataset.src;
  el("run").disabled = !src;
  if (src) el("source").src = src;
  notice(file ? "Using your local photo." : src ? "Ready · Validation image " + el("sample").value : "Choose a photo to begin.");
}
el("sample").onchange = () => { el("photo").value = ""; preview(); };
el("photo").onchange = preview;
el("model").onchange = preview;
function showOverlay(enabled) {
  el("original").setAttribute("aria-pressed",String(!enabled));
  el("overlay").setAttribute("aria-pressed",String(enabled));
  el("boxes").hidden = !enabled;
  el("mask").style.opacity = enabled ? el("opacity").value/100 : 0;
}
el("original").onclick = () => showOverlay(false);
el("overlay").onclick = () => showOverlay(true);
el("opacity").oninput = () => showOverlay(true);
async function request(path, options) {
  const res = await fetch("/api/"+path, options);
  if (!res.ok) throw Error((await res.json().catch(()=>({}))).error || "Local request failed · "+res.status);
  return res;
}
function render(d) {
  const {scene, detections} = d.visual;
  el("mask").src = d.overlay_base64;
  el("estimates").hidden = false;
  showOverlay(true);
  el("layers").hidden = el("mask").hidden = el("report").hidden = false;
  el("legend").replaceChildren();
  for (const c of d.legend) item(el("legend"),"span",c.label).style.borderColor = "rgb("+c.color+")";
  el("metrics").replaceChildren();
  const metric = (name,value) => item(item(el("metrics"),"div",name),"b",value ?? "unavailable");
  metric("Water + flooded road",scene.water_fraction == null ? null : (100*scene.water_fraction).toFixed(2)+"%");
  metric("Proximity over mask",scene.median_water_proximity?.toFixed(3));
  metric("Severity",scene.severity);
  metric("Confidence",scene.confidence);
  metric("Detections",detections.status==="ok" ? detections.items.length : null);
  metric("Contact heuristic",detections.contact_status);
  el("objects").textContent = [detections.classes?.join(", "), ...detections.items.map(o=>{
    const [x,y,r,b] = o.xyxy;
    ctx.strokeStyle = o.at_risk ? "#ff9021" : "#fff";
    ctx.lineWidth = 2;
    ctx.strokeRect(x,y,r-x,b-y);
    ctx.fillStyle = "#103e2d";
    ctx.fillRect(x,Math.max(0,y-15),68,15);
    ctx.fillStyle = "white";
    ctx.fillText(o.label,x+2,Math.max(11,y-4));
    return o.label+" · "+o.contact_status.replaceAll("_"," ");
  })].filter(Boolean).join("\n");
  const report = d.sitrep_report;
  el("summary").textContent = report.severity_classification.triage_summary;
  el("actions").replaceChildren();
  for (const a of report.prioritized_actions) {
    const p = item(el("actions"),"p",a.action_details+" ");
    const row = d.retrieved_protocols.find(r=>r.citation_tag+" "+r.url===a.citation);
    const link = item(p,"a",row ? row.citation_tag+" "+row.source_doc+" · "+row.section+" ↗" : a.citation);
    link.href = a.citation.split(" ").pop();
    link.target = "_blank";
    link.rel = "noreferrer";
  }
  if (!report.prioritized_actions.length) item(el("actions"),"p","No supported guidance available.");
  notice("Used "+d.model_display_name+" · requested "+d.model_requested+" · "+(d.fallback_reason || "no fallback")+" · "+d.timings.total_latency_ms+" ms");
}
el("controls").onsubmit = async e => {
  e.preventDefault();
  reset();
  const body = new FormData();
  const file = el("photo").files[0];
  if (file && el("model").value==="ground_truth") return notice("Annotations require a validation sample. Choose a prediction model.");
  if (file) body.append("image", file);
  else body.append("sample_id",el("sample").value);
  body.append("model",el("model").value);
  body.append("input_type","photo");
  const inputs = [...e.target.elements];
  inputs.forEach(i=>i.disabled=true);
  notice("Running local segmentation, detection, scene depth and retrieval…");
  try {
    result = await (await request("analyze",{method:"POST",body})).json();
    render(result);
  } catch(e) { reset(); notice("Analysis unavailable · "+e.message); }
  finally { inputs.forEach(i=>i.disabled=false); }
};
for (const btn of document.querySelectorAll("[data-export]")) btn.onclick = async () => {
  const ext = btn.dataset.export;
  try {
    const {sitrep_report,retrieved_protocols,visual,model_used,model_requested,fallback_reason} = result;
    const res = await request("export_"+ext,{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({sitrep_report,retrieved_protocols,visual,model_used,model_requested,fallback_reason})});
    const a = document.createElement("a");
    a.href = URL.createObjectURL(await res.blob());
    a.download = "FloodSense-"+sitrep_report.report_id+"."+ext;
    a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),30000);
  } catch(e) { notice(e.message); }
};
request("samples").then(r=>r.json()).then(({samples})=>{
  for (const s of samples) {
    const option = new Option("FloodNet · "+s.id,s.id);
    option.dataset.src = s.image_url;
    el("sample").add(option);
  }
  preview();
}).catch(()=>notice("Samples unavailable · choose a photo."));
