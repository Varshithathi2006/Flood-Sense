const {supportedPassages}=require("./review");

// Use only the open report. No raw photo, network request or generated advice.
function answer(report,question) {
  if (!report) return "Analyze a photo or select a case first.";
  const q=question.trim().toLowerCase();
  const {scene, detections}=report.visual;
  const damage=report.incident_report.damage_assessment;
  const out=[];
  const percent=n=>Number.isFinite(n)?n.toFixed(2)+"%":"unavailable";
  const summary=/\b(summary|summari[sz]e|overview|describe|sitrep|damage|impact)\b|what (do you see|.*show|areas|.*flooded)/.test(q);
  if (/\b(safe|safety|passable|evacuate|rescue|drive|cross|trapped|injured|dead|deaths|survive|route|danger)\b/.test(q))
    out.push("This image cannot establish safety, casualties, rescue needs or a usable route.");
  if (/\b(deep|depth|height|level|metres?|meters?|feet|cm)\b/.test(q))
    out.push("Water depth is unavailable. "+(scene.depth==="relative_scene_proximity"
      ?"The depth model only estimates relative scene proximity, without physical units."
      :"Relative scene proximity is also unavailable."));
  if (summary || /\b(water|flood|flooding|inundation|coverage|submerged)\b/.test(q))
    out.push("Image pixels classified as water or flooded road: "+percent(Number.isFinite(scene.water_fraction)?100*scene.water_fraction:null)+". This includes ordinary water.");
  if (summary || /\b(roads?|streets?|highways?)\b/.test(q))
    out.push("Predicted flooded road pixels: "+percent(damage.flooded_road_pct)+" of the whole image.");
  if (summary || /\b(houses?|buildings?|structures?|homes?)\b/.test(q))
    out.push("Predicted flooded building regions: "+(damage.flooded_buildings_count??"unavailable")+". Regions are not a verified building count.");
  if (/\b(severity|severe|confidence|certain|serious|bad)\b/.test(q))
    out.push("Severity: "+(scene.severity??"unavailable")+". Confidence: "+(scene.confidence??"unavailable")+". These estimates require reliable references and are unvalidated.");
  if (/\b(people|persons?|humans?|pedestrians?|vehicles?|cars?|boats?|trucks?|buses|bus|motorcycles?|bicycles?|objects?|detected|detections?|risk|contact)\b/.test(q)){
    if(detections.status!=="ok") out.push("Object detection is unavailable for this case.");
    else {
      const counts=(detections.classes||[]).map(name=>name+" × "+detections.items.filter(d=>d.label===name).length);
      out.push("Detector counts: "+(counts.join(", ")||"unavailable")+". Missed detections are possible.");
      const flags=detections.items.filter(d=>d.at_risk===true).map(d=>d.label);
      out.push("Possible water contact: "+(!["heuristic","partial"].includes(detections.contact_status)?"unavailable":flags.join(", ")||"none flagged among assessed objects")+". Unvalidated overlap only.");
    }
  }
  if (/\b(classes|legend|mask|colors|colours|segmentation|model)\b/.test(q))
    out.push("Method: "+report.model_used+". Predicted classes: "+(report.legend.map(c=>c.label).join(", ")||"unavailable")+".");
  if (/\b(guidance|advice|recommendations?|sources?|protocols?|precautions?|sop|what should|what to do)\b/.test(q)){
    const rows=supportedPassages(report);
    out.push(rows.length?"General guidance from this report only, not a site-specific assessment.\n\n"+
      rows.map(r=>r.content+"\n"+r.citation_tag+" "+r.source_doc+" · "+r.section+"\n"+r.url).join("\n\n")
      :"No supported guidance is available for this case.");
  }
  return out.join("\n\n") || "I can’t answer that from this report. Ask about water coverage, buildings, roads, detections, depth, severity or cited guidance.";
}
module.exports={answer};
