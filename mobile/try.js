"use strict";
// FloodSense test client. No credentials or report data in browser storage.
const $ = id => document.getElementById(id);
let token, photo, key;
async function api(path, body, headers={}) {
  if(token) headers.Authorization = "Bearer "+token;
  const r = await fetch("/v1/"+path,{method:body===undefined?"GET":"POST",body,headers,redirect:"error"});
  if(!r.ok) throw Error((await r.json().catch(()=>({}))).error || "HTTP "+r.status);
  return r.status===204 ? null : r.json();
}
function bind(id,fn) {
  $(id).onclick = async () => {
    const buttons = document.querySelectorAll("button,input");
    buttons.forEach(b=>b.disabled=true);
    $("status").textContent="Working…";
    try { await fn(); $("status").textContent="Ready"; }
    catch(e) { $("status").textContent=e.message; }
    finally { buttons.forEach(b=>b.disabled=false); $("send").disabled=!photo; }
  };
}
function show(r) {
  $("results").hidden=false;
  $("method").textContent=r.model_used+" · Test coordinates 0, 0";
  $("mask").src=r.mask_uri;
  $("legend").replaceChildren();
  for (const c of r.legend || []) {
    const chip=document.createElement("span");
    chip.style.borderColor="rgb("+c.color.join(",")+")";
    chip.textContent=c.label;
    $("legend").append(chip);
  }
  $("text").textContent=r.incident_report.severity_classification.triage_summary;
  $("actions").replaceChildren();
  for(const a of r.incident_report.prioritized_actions) {
    const row=r.retrieved_protocols.find(v=>v.citation_tag+" "+v.url===a.citation && v.content===a.action_details);
    if(!row) continue;
    const passage=document.createElement("p");
    passage.textContent=row.content;
    const cite=document.createElement("small");
    cite.textContent=row.citation_tag+" "+row.source_doc+" · "+row.section+" · "+row.url;
    passage.append(cite);
    $("actions").append(passage);
  }
  if(!$("actions").childElementCount) $("actions").textContent="No supported guidance available.";
  $("results").scrollIntoView();
}
async function historyList() {
  const {reports}=await api("reports");
  $("list").replaceChildren();
  for(const r of reports) {
    const b=document.createElement("button");
    b.textContent=r.incident_report.timestamp.slice(0,16)+" UTC · "+r.id.slice(0,8);
    b.className="action secondary";
    b.onclick=()=>show(r);
    $("list").append(b);
  }
  $("history").hidden=!reports.length;
}
function select(file) {
  if(photo) URL.revokeObjectURL($("photo").src);
  photo=file;
  $("photo").hidden=!file;
  $("send").disabled=!file;
  if(file) {
    key=Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,"0")).join("");
    $("photo").src=URL.createObjectURL(file);
    $("results").hidden=true;
  }
}
bind("enter",async()=>{
  const password=$("password").value;
  $("password").value="";
  token=(await api("login",JSON.stringify({username:"preview",password}),{"Content-Type":"application/json"})).token;
  $("login").hidden=true;
  $("controls").hidden=false;
  await historyList();
});
bind("sample",async()=>{
  const r=await fetch("/sample.jpg");
  if(!r.ok) throw Error("Missing sample");
  $("file").value="";
  select(await r.blob());
});
$("file").onchange=()=>select($("file").files[0]);
bind("send",async()=>{
  if(photo.size>=10000000 || !["image/jpeg","image/png"].includes(photo.type)) throw Error("Choose JPEG or PNG under 10 MB");
  const data=new FormData();
  data.append("latitude","0");
  data.append("longitude","0");
  data.append("image",photo,"photo.jpg");
  show(await api("reports",data,{"Idempotency-Key":key}));
  select(null);
  $("file").value="";
  await historyList();
  $("results").scrollIntoView();
});
bind("exit",async()=>{
  await api("logout","");
  token=null;
  location.reload();
});
