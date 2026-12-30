"use strict";
const $=id=>document.getElementById(id);
let info, imageFile=null, sampleId=null, result=null, imageURL=null, view="overlay", busy=false, editing=false, editIds=null, undoStack=[], editW=0, editH=0;
const samples=[["7434","Flooded neighborhood (training example)"],["10169","Homes beside open ground"],["10815","Homes, roads and trees"],["6423","Road junction"]];
function pct(n){return n==null?"—":Number(n).toFixed(1)+"%"}
function metric(n){return n==null?"—":(n*100).toFixed(2)+"%"}
function error(s){$("error").textContent=s||""}
function download(uri,name){const a=document.createElement("a");a.href=uri;a.download=name;document.body.append(a);a.click();a.remove()}
function setPage(page){document.querySelectorAll(".page").forEach(p=>p.classList.toggle("hidden",p.id!==page));document.querySelectorAll(".nav").forEach(b=>b.classList.toggle("active",b.dataset.page===page));}
document.querySelectorAll(".nav").forEach(b=>b.onclick=()=>setPage(b.dataset.page));
function clearResults(){
 stopEdit();$("refine").disabled=true;
 result=null;$("distribution").textContent="No results yet."; $("comparison").replaceChildren();
 ["water","roads","buildings","uncertain"].forEach(id=>$(id).textContent="—");$("resultStatus").textContent="Ready for inference";
 $("saveReport").disabled=true;$("exportCSV").disabled=true;$("printReport").disabled=true;document.querySelectorAll("[data-download]").forEach(b=>b.disabled=true);renderView();
}
function selectImage(url,label){
 if(imageURL?.startsWith("blob:"))URL.revokeObjectURL(imageURL);imageURL=url;
 $("original").src=url;$("original").classList.add("show");$("empty").classList.add("hidden");$("selection").textContent=label;$("imageMeta").textContent=label;
 document.querySelectorAll(".sample").forEach(b=>b.classList.toggle("active",b.dataset.id===sampleId));clearResults();refreshRun();error();
}
for(const [id,caption] of samples){
 const button=document.createElement("button");button.className="sample";button.dataset.id=id;
 const img=document.createElement("img");img.src="/research/sample/"+id+".jpg";img.alt="Aerial sample "+id;
 const labels=document.createElement("div");const b=document.createElement("b");b.textContent=id;const small=document.createElement("small");small.textContent=caption;labels.append(b,small);button.append(img,labels);
 button.onclick=()=>{if(busy||editing)return;sampleId=id;imageFile=null;$("upload").value="";selectImage(img.src,"FloodNet sample "+id)};
 $("samples").append(button);
}
function loadFile(file){
 if(busy||editing||!file)return;
 if(!["image/jpeg","image/png","image/webp"].includes(file.type)||file.size>25*1024*1024){error("Choose a JPEG, PNG or WebP image under 25 MB.");return}
 imageFile=file;sampleId=null;selectImage(URL.createObjectURL(file),file.name);
}
$("upload").onchange=e=>loadFile(e.target.files[0]);
$("drop").ondragover=e=>{e.preventDefault();};
$("drop").ondrop=e=>{e.preventDefault();loadFile(e.dataTransfer.files[0]);};
function refreshRun(){$("run").disabled=busy||editing||!imageURL||!info?.models.some(m=>m.id===$("model").value&&m.ready)}
function modelChanged(){
 const m=info?.models.find(m=>m.id===$("model").value);$("modelNote").textContent=m?.detail||"";
 const isClassical=m?.id==="classical";$("detail").disabled=isClassical;$("tta").disabled=isClassical;refreshRun();
}
$("model").onchange=modelChanged;
function renderView(){
 $("opacity").disabled=view!=="overlay";
 let src=null,opacity=1;
 if(view==="ground"&&sampleId)src="/research/sample/"+sampleId+"_mask.png";
 else if(result){
  if(view==="overlay"){src=result.artifacts.overlay;opacity=Number($("opacity").value)/100;}
  else if(view==="classes")src=result.artifacts.overlay;
  else src=result.artifacts[view];
 }
 const layer=$("layer");layer.classList.toggle("show",!!src);if(src)layer.src=src;else layer.removeAttribute("src");
 layer.style.opacity=opacity;
 layer.style.imageRendering=view==="classes"?"pixelated":"auto";
 document.querySelectorAll("[data-view]").forEach(b=>{
   b.classList.toggle("active",b.dataset.view===view);
   b.disabled=b.dataset.view==="ground"?!sampleId:b.dataset.view==="overlay"?false:b.dataset.view==="classes"?!result:!result?.artifacts[b.dataset.view];
 });
}
document.querySelectorAll("[data-view]").forEach(b=>b.onclick=()=>{view=b.dataset.view;renderView()});
$("opacity").oninput=renderView;
function row(label,color,amount,display){
 const el=document.createElement("div");el.className="distrow";const name=document.createElement("div");name.className="classname";
 const swatch=document.createElement("span");swatch.className="swatch";swatch.style.background=color;name.append(swatch,document.createTextNode(label.replaceAll("-"," ")));
 const track=document.createElement("div");track.className="track";const bar=document.createElement("div");bar.className="bar";bar.style.background=color;bar.style.width=Math.max(0,Math.min(100,amount))+"%";track.append(bar);
 const val=document.createElement("span");val.className="pct";val.textContent=display;el.append(name,track,val);return el;
}
function displayResult(){
 const c=result.coverage; $("water").textContent=pct(c.water_pct);$("roads").textContent=pct(c.flooded_road_pct);$("buildings").textContent=pct(c.flooded_building_pct);$("uncertain").textContent=pct(result.confidence.low_confidence_pct);
 $("resultStatus").textContent=result.grid.width+" × "+result.grid.height+" · "+(result.latency_ms/1000).toFixed(2)+" s";
 $("distribution").replaceChildren();
 result.classes.forEach(c=>$("distribution").append(row(c.name,info.classes[c.id].color,c.percentage,pct(c.percentage))));
 if(result.comparison){
  const div=document.createElement("div");div.className="compare";const m=result.comparison;
  const strong=document.createElement("strong");strong.textContent="Annotation agreement · mIoU "+metric(m.miou)+" · pixel accuracy "+metric(m.pixel_accuracy);
  const p=document.createElement("p");p.textContent=m.note+" Error view: green = agreement, red = disagreement.";
  div.append(strong,p);$("comparison").replaceChildren(div);
 }
 $("refine").disabled=false;$("saveReport").disabled=false;$("exportCSV").disabled=false;$("printReport").disabled=false;
 document.querySelectorAll("[data-download]").forEach(b=>b.disabled=!result.artifacts[b.dataset.download]);
 view="overlay";renderView();
}
$("run").onclick=async()=>{
 if(busy||!imageURL)return;busy=true;refreshRun();error();$("busy").classList.remove("hidden");
 const form=new FormData();form.append("model",$("model").value);if(sampleId)form.append("sample_id",sampleId);else form.append("image",imageFile);
 form.append("detail",String($("detail").checked&&!$("detail").disabled));form.append("tta",String($("tta").checked&&!$("tta").disabled));
 try{const res=await fetch("/research/api/segment",{method:"POST",body:form});const data=await res.json(); if(!res.ok)throw new Error(data.error||"Inference unsuccessful");result=data;displayResult();}
 catch(e){error(e.message||"Analysis failed. Try again.");}
 finally{busy=false;$("busy").classList.add("hidden");refreshRun();}
};
$("saveReport").onclick=()=>{if(result){const {artifacts,...report}=result;const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:"application/json"}));download(url,"floodsense-assessment.json");setTimeout(()=>URL.revokeObjectURL(url),1000);}};
$("exportCSV").onclick=()=>{if(result){const rows=["class_id,class_name,pixels,percentage",...result.classes.map(c=>[c.id,c.name,c.pixels,c.percentage].join(","))];const url=URL.createObjectURL(new Blob([rows.join("\n")],{type:"text/csv"}));download(url,"floodsense-classes.csv");setTimeout(()=>URL.revokeObjectURL(url),1000);}};
$("printReport").onclick=()=>window.print();
document.querySelectorAll("[data-download]").forEach(b=>b.onclick=()=>{const key=b.dataset.download;if(result?.artifacts[key])download(result.artifacts[key],"floodsense-"+key+".png")});
function benchmark(name,r){
 const score=r.test||r, card=document.createElement("div");card.className="card benchmark";
 const h=document.createElement("h2");h.textContent=r.architecture||name.replaceAll("_"," ");card.append(h);
 let meta=document.createElement("p");meta.className="meta";meta.textContent=(r.status||r.provenance||"Evaluation artifact")+(r.evaluation_size?" · Label grid "+r.evaluation_size.join(" × ")+" · Input "+r.input_size.join(" × "):r.split?" · Native 256 × 192 label grid, "+r.split+" split":r.input_size?" · Model input "+r.input_size.join(" × ")+" (see native-grid report for comparison)":"");card.append(meta);
 if(score.miou==null){card.append(document.createTextNode("No completed evaluation."));return card}
 const stats=document.createElement("div");stats.className="stats";
 const metrics=[["Mean IoU",metric(score.miou)],["Macro F1",metric(score.macro_f1)],["Pixel accuracy",metric(score.pixel_accuracy)],["Evaluation images",String(r.samples||r.split_counts?.test||"—")]];
 if(r.boundary_evaluation)metrics.push(["Boundary F1 · 2 px",metric(r.boundary_evaluation.macro_boundary_f1)]);
 for(const [label,value] of metrics){
  const el=document.createElement("div");el.className="stat";const sm=document.createElement("small");sm.textContent=label;const st=document.createElement("strong");st.textContent=value;el.append(sm,st);stats.append(el)
 }
 card.append(stats);
 for(const c of score.per_class||[])card.append(row(c.name,info.classes[c.id].color,100*(c.iou||0),metric(c.iou)));
 if(r.boundary_evaluation){
  const h=document.createElement("h3");h.textContent="Class-specific boundary F1 (2 native pixels)";card.append(h);
  for(const c of r.boundary_evaluation.per_class)card.append(row(c.name,info.classes[c.id].color,100*(c.boundary_f1||0),metric(c.boundary_f1)));
  const p=document.createElement("p");p.className="meta";p.textContent=r.boundary_evaluation.note;card.append(p);
 }
 if(r.history?.length&&r.architecture?.startsWith("SegFormer-B2")){
  const h=document.createElement("h3");h.textContent="Validation learning curve";card.append(h);
  for(const e of r.history)card.append(row("Epoch "+e.epoch+(e.epoch===r.best_epoch?" (selected)":""),"#32a9c5",100*e.validation.miou,metric(e.validation.miou)));
 }
 return card;
}
function fitEditor(){
 if(!editing)return;
 const display=$("canvas"),scale=Math.min(display.clientWidth/editW,display.clientHeight/editH);
 $("editCanvas").style.width=(editW*scale)+"px";$("editCanvas").style.height=(editH*scale)+"px";$("editCanvas").style.opacity=.75;
}
function drawEditor(){
 const canvas=$("editCanvas"),ctx=canvas.getContext("2d"),im=ctx.createImageData(editW,editH);
 const colors=info.classes.map(c=>[parseInt(c.color.slice(1,3),16),parseInt(c.color.slice(3,5),16),parseInt(c.color.slice(5,7),16)]);
 for(let i=0;i<editIds.length;i++){const rgb=colors[editIds[i]];const j=i*4;im.data[j]=rgb[0];im.data[j+1]=rgb[1];im.data[j+2]=rgb[2];im.data[j+3]=255}
 ctx.putImageData(im,0,0);
}
function stopEdit(){
 editing=false;editIds=null;undoStack=[];$("editCanvas").classList.add("hidden");$("editbar").classList.add("hidden");$("refine").textContent="Refine mask";document.querySelectorAll("[data-view]").forEach(b=>b.disabled=false);refreshRun();
}
$("refine").onclick=async()=>{
 if(!result||editing)return;
 try{
  const img=new Image();img.src=result.artifacts.classes;await img.decode();
  editing=true;editW=img.width;editH=img.height;undoStack=[];
  const canvas=$("editCanvas");canvas.width=editW;canvas.height=editH;
  const c=canvas.getContext("2d");c.drawImage(img,0,0);const pixels=c.getImageData(0,0,editW,editH).data;
  editIds=new Uint8Array(editW*editH);for(let i=0;i<editIds.length;i++){editIds[i]=pixels[i*4];if(editIds[i]>9)throw new Error("Invalid class-ID encoding.")}
  $("layer").classList.remove("show");canvas.classList.remove("hidden");$("editbar").classList.remove("hidden");$("refine").disabled=true;$("opacity").disabled=true;
  document.querySelectorAll("[data-view]").forEach(b=>b.disabled=true);refreshRun();fitEditor();drawEditor();
 }catch(e){stopEdit();renderView();error(e.message)}
};
let drawing=false,lastPoint=null;
function paint(event){
 const rect=$("editCanvas").getBoundingClientRect(),x=(event.clientX-rect.left)*editW/rect.width,y=(event.clientY-rect.top)*editH/rect.height,r=Number($("brushSize").value)/2,cls=Number($("brushClass").value);
 const old=lastPoint||[x,y], n=Math.max(1,Math.ceil(Math.hypot(x-old[0],y-old[1])/Math.max(1,r*.7)));
 for(let step=0;step<=n;step++){const cx=old[0]+(x-old[0])*step/n,cy=old[1]+(y-old[1])*step/n;
  for(let yy=Math.max(0,Math.floor(cy-r));yy<Math.min(editH,Math.ceil(cy+r));yy++)
   for(let xx=Math.max(0,Math.floor(cx-r));xx<Math.min(editW,Math.ceil(cx+r));xx++)
    if((xx-cx)**2+(yy-cy)**2<=r*r)editIds[yy*editW+xx]=cls;
 }lastPoint=[x,y];drawEditor();
}
$("editCanvas").onpointerdown=e=>{if(!editing)return;undoStack.push(editIds.slice());if(undoStack.length>10)undoStack.shift();drawing=true;lastPoint=null;e.target.setPointerCapture(e.pointerId);paint(e)};
$("editCanvas").onpointermove=e=>{if(editing&&drawing)paint(e)};
$("editCanvas").onpointerup=$("editCanvas").onpointercancel=()=>{drawing=false;lastPoint=null};
$("undoEdit").onclick=()=>{if(undoStack.length){editIds=undoStack.pop();drawEditor()}};
$("cancelEdit").onclick=()=>{stopEdit();$("refine").disabled=false;renderView()};
$("applyEdit").onclick=()=>{
 if(!editing||!result)return;
 const canvas=$("editCanvas"),c=canvas.getContext("2d");
 // Draw the corrected class map and binary water proxy as separate exact PNGs.
 drawEditor();const colorMask=canvas.toDataURL("image/png"),idImage=c.createImageData(editW,editH),binary=c.createImageData(editW,editH),counts=Array(10).fill(0);
 for(let i=0;i<editIds.length;i++){const v=editIds[i];counts[v]++;idImage.data.set([v,v,v,255],4*i);const b=[1,3,5].includes(v)?255:0;binary.data.set([b,b,b,255],4*i)}
 c.putImageData(idImage,0,0);const ids=canvas.toDataURL("image/png");c.putImageData(binary,0,0);const flood=canvas.toDataURL("image/png");
 const n=editIds.length;
 result={...result,manual_review:true,manual_mask_encoding:"RGBA PNG, all RGB channels equal class ID 0–9; alpha 255.",original_prediction:result.original_prediction||{classes:result.classes,coverage:result.coverage,comparison:result.comparison,confidence:result.confidence},comparison:null,
  classes:result.classes.map((cl,i)=>({...cl,pixels:counts[i],percentage:100*counts[i]/n})),
  coverage:{water_pct:100*counts[5]/n,flooded_road_pct:100*counts[3]/n,flooded_building_pct:100*counts[1]/n,pool_pct:100*counts[8]/n,flood_water_proxy_pct:100*(counts[1]+counts[3]+counts[5])/n},
  confidence:{mean:null,low_confidence_pct:null,note:"Manual corrections; model confidence is not applicable."},
  artifacts:{classes:ids,overlay:colorMask,water_proxy:flood,confidence:null,error:null}};
 stopEdit();displayResult();$("comparison").textContent="Manually reviewed mask — measurements reflect your edits, not model predictions. The original model metrics are retained in the JSON export.";
 $("resultStatus").textContent="Manual review · "+editW+" × "+editH;
};
window.addEventListener("resize",fitEditor);
async function init(){
 try{
  const res=await fetch("/research/api/info");if(!res.ok)throw new Error("Backend unavailable");info=await res.json();
  $("status").textContent=info.runtime?.mode==="onnx_cpu"?"Hosted · FP32 ONNX CPU":"Backend connected";
  if(info.runtime?.mode==="onnx_cpu")document.querySelector("#drop small").textContent="JPEG, PNG or WebP · 25 MB · 12 megapixels max";
  for(const m of info.models){const opt=document.createElement("option");opt.value=m.id;opt.textContent=m.name+(m.ready?"":" (not configured)");opt.disabled=!m.ready;$("model").append(opt);}
  $("model").value=info.models.find(m=>m.ready)?.id||"";modelChanged();
  for(const c of info.classes){const option=document.createElement("option");option.value=c.id;option.textContent=c.name.replaceAll("-"," ");$("brushClass").append(option);const el=document.createElement("div"),sw=document.createElement("span");sw.className="swatch";sw.style.background=c.color;el.append(sw,document.createTextNode("  "+c.name.replaceAll("-"," ")));$("taxonomy").append(el);}
  for(const [name,r] of Object.entries(info.reports).sort(([a],[b])=>(a==="segformer_b2_metrics"?-1:b==="segformer_b2_metrics"?1:a.localeCompare(b))))$("benchmarks").append(benchmark(name,r));
  if(!Object.keys(info.reports).length)$("benchmarks").textContent="No completed benchmark records.";
 }catch(e){$("status").textContent="Backend unavailable";error(e.message);}
 renderView();
}
init();
