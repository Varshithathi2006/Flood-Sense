'use client';
import React, { useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { Waves, ScanLine, ChartNoAxesCombined, ClipboardList, Camera, UploadCloud, ArrowUpRight, ChevronRight, Download, Layers3, MapPin, AlertTriangle, Eye, CheckCircle2, RefreshCw, ShieldCheck, LoaderCircle, X, Printer } from 'lucide-react';
import { BACKEND_URL } from '../../lib/api/client';
import { BackendReadiness } from '../../lib/api/backend-readiness';

type ClassStat = {id:number;name:string;pixels:number;percentage:number};
type Model = {id:string;name:string;ready:boolean;detail:string};
type Perf = {miou:number;macro_f1:number;pixel_accuracy:number;per_class:{id:number;name:string;iou:number|null}[]};
type Info = {models:Model[];classes:{id:number;name:string;color:string}[];reports:Record<string,{test?:Perf}>;runtime:{mode:string;max_megapixels:number;max_grid_side:number};dataset:{size:string;splits:{train:number;validation:number;test:number}}};
type Result = {model:string;sample_id:string|null;image_dimensions:[number,number];grid:{width:number;height:number;mode:string;tta?:boolean};latency_ms:number;classes:ClassStat[];coverage:{water_pct:number;flooded_road_pct:number;flooded_building_pct:number;flood_water_proxy_pct:number;pool_pct:number};confidence:{mean:number|null;low_confidence_pct:number|null;threshold:number;note:string};comparison:(Perf & {note:string})|null;note:string;artifacts:{classes:string;overlay:string;water_proxy:string;confidence:string|null;error:string|null}};
type LocalCase = {id:string;created:string;place:string;summary:string;model:string;coverage:number;lowConfidence:number|null;latitude?:number;longitude?:number;status:'unreviewed'|'reviewed'|'needs_information'|'closed';source:string};
type RemoteCase = {id:string;created_at:string;place:string;summary:string;model:string;coverage:number|null;status:LocalCase['status']};
type Tab = 'analysis'|'cases'|'evaluation';
type View = 'overlay'|'mask'|'confidence'|'errors'|'water';
const readiness = new BackendReadiness(BACKEND_URL);
const samples = [
 {id:'7434',title:'Inundated neighborhood',image:'/samples/flooded-demo.jpg',desc:'FloodNet training example'},
 {id:'10169',title:'Residential open ground',image:'/samples/studio-10169.jpg',desc:'FloodNet sample'},
 {id:'10815',title:'Roads and tree cover',image:'/samples/studio-10815.jpg',desc:'FloodNet sample'},
 {id:'6423',title:'Residential junction',image:'/samples/studio-6423.jpg',desc:'FloodNet sample'},
];
const defaultColors = ['#000000','#ff0000','#b47878','#a09614','#8c8c8c','#0284c7','#16a34a','#ff00f5','#ffeb00','#4ade80'];
const percent = (value:number|null|undefined) => typeof value==='number' && Number.isFinite(value) ? value.toFixed(1)+'%' : '—';
const metricPct = (value:number|null|undefined) => percent(value==null?null:value*100);
const nice = (value:string) => value.replace(/-/g,' ').replace(/^./,x=>x.toUpperCase());
const CASE_KEY='floodsense-local-cases-v2';
const translations={
 en:{heading:'Assess a flood scene',upload:'Upload photograph',camera:'Use camera',run:'Run segmentation',hint:'Use a recent aerial photo. For emergencies, contact your local emergency services directly.'},
 ta:{heading:'வெள்ளப் பகுதியை ஆய்வு செய்க',upload:'புகைப்படத்தைப் பதிவேற்றுக',camera:'கேமராவைப் பயன்படுத்துக',run:'பகுப்பாய்வு செய்க',hint:'சமீபத்திய வான்வழிப் படத்தைப் பயன்படுத்துங்கள். அவசர உதவிக்கு உள்ளூர் அவசர சேவைகளை நேரடியாகத் தொடர்புகொள்ளுங்கள்.'},
 hi:{heading:'बाढ़ क्षेत्र का विश्लेषण करें',upload:'फ़ोटो अपलोड करें',camera:'कैमरा उपयोग करें',run:'विश्लेषण करें',hint:'हाल की हवाई तस्वीर का उपयोग करें। आपातकाल में स्थानीय आपातकालीन सेवाओं से सीधे संपर्क करें।'},
};
function download(name:string,data:string,type='application/json'){
 const url=URL.createObjectURL(new Blob([data],{type}));const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function downloadImage(name:string,data:string){const a=document.createElement('a');a.href=data;a.download=name;a.click();}
async function request<T>(path:string, options:RequestInit={}, seconds=180):Promise<T>{
 const ctl=new AbortController(); const timer=setTimeout(()=>ctl.abort(),seconds*1000);
 try {
   const r=await fetch(BACKEND_URL+path,{...options,signal:ctl.signal,cache:'no-store'});
   const data=await r.json().catch(()=>null);
   if (!r.ok) throw new Error(r.status===429?'The AI server is busy. Retry in a moment.':data?.error||'Server request failed ('+r.status+').');
   if (!data) throw new Error('The server did not return a usable response. Please retry.');
   return data as T;
 } catch(e){ if(ctl.signal.aborted) throw new Error('The request timed out. Your image is still selected; retry when ready.'); throw e; }
 finally{clearTimeout(timer);}
}

export default function Studio(){
 const [tab,setTab]=useState<Tab>('analysis');
 const [lang,setLang]=useState<'en'|'ta'|'hi'>('en');
 const [info,setInfo]=useState<Info|null>(null);
 const [status,setStatus]=useState<'connecting'|'ready'|'offline'>('connecting');
 const [pilotEnabled,setPilotEnabled]=useState(false);
 const [sample,setSample]=useState<string|null>(null);
 const [file,setFile]=useState<File|null>(null);
 const [preview,setPreview]=useState('');
 const [source,setSource]=useState('');
 const [model,setModel]=useState('b2');
 const [detail,setDetail]=useState(false);
 const [tta,setTta]=useState(false);
 const [result,setResult]=useState<Result|null>(null);
 const [view,setView]=useState<View>('overlay');
 const [opacity,setOpacity]=useState(55);
 const [busy,setBusy]=useState('');
 const [error,setError]=useState('');
 const [drag,setDrag]=useState(false);
 const [cases,setCases]=useState<LocalCase[]>([]);
 const [place,setPlace]=useState('');
 const [summary,setSummary]=useState('');
 const [location,setLocation]=useState<{latitude:number;longitude:number}|null>(null);
 const [caseMessage,setCaseMessage]=useState('');
 const [showRecord,setShowRecord]=useState(false);
 const [intakeKey,setIntakeKey]=useState('');
 const [reviewKey,setReviewKey]=useState('');
 const [remote,setRemote]=useState<RemoteCase[]>([]);
 const [remoteMessage,setRemoteMessage]=useState('');
 const [reviewNote,setReviewNote]=useState('');
 const [selectedRemote,setSelectedRemote]=useState('');
 const [reviewStatus,setReviewStatus]=useState<LocalCase['status']>('reviewed');
 const [tracking,setTracking]=useState<{id:string;tracking_token:string;status:string}|null>(null);
 const [trackId,setTrackId]=useState('');
 const [trackToken,setTrackToken]=useState('');
 const [tracked,setTracked]=useState<RemoteCase|null>(null);
 const [caseBusy,setCaseBusy]=useState(false);
 const [storageError,setStorageError]=useState(false);
 const fileRef=useRef<HTMLInputElement>(null); const cameraRef=useRef<HTMLInputElement>(null);
 const running=useRef(false); const blobRef=useRef('');
 const langText=translations[lang];
 const connect=async()=>{
   setStatus('connecting');
   try{await readiness.ensureReady();const data=await request<Info>('/research/api/info',{},35);setInfo(data);setStatus('ready');
     void request<{enabled:boolean}>('/api/pilot/status',{},20).then(v=>setPilotEnabled(v.enabled)).catch(()=>setPilotEnabled(false));
   }catch{setStatus('offline');}
 };
 useEffect(()=>{
   const q=new URLSearchParams(window.location.search);
   const t=q.get('tab');if(t==='cases'||t==='evaluation')setTab(t);
   const s=samples.find(x=>x.id===q.get('sample'));if(s)chooseSample(s.id);
   try{const data=JSON.parse(localStorage.getItem(CASE_KEY)||'[]');if(Array.isArray(data))setCases(data.filter(x=>x&&typeof x.id==='string'&&typeof x.place==='string'&&typeof x.created==='string'&&typeof x.summary==='string'));}catch{setStorageError(true);}
   void connect();return ()=>{if(blobRef.current)URL.revokeObjectURL(blobRef.current);};
 },[]);
 function resetResult(){setResult(null);setError('');setCaseMessage('');setShowRecord(false);}
 function replacePreview(url:string,blob=false){if(blobRef.current)URL.revokeObjectURL(blobRef.current);blobRef.current=blob?url:'';setPreview(url);}
 function chooseSample(id:string){if(running.current)return;const item=samples.find(x=>x.id===id);if(!item)return;setFile(null);setSample(id);replacePreview(item.image);setSource(item.title+' · '+item.desc);resetResult();}
 function chooseFile(f?:File){if(!f||running.current)return;if(!['image/jpeg','image/png','image/webp'].includes(f.type)){setError('Choose a JPEG, PNG or WebP image.');return;}if(f.size>20*1024*1024){setError('The image exceeds the 20 MB upload limit.');return;}
   setFile(f);setSample(null);replacePreview(URL.createObjectURL(f),true);setSource(f.name);resetResult();}
 async function runAnalysis(){
   if(running.current||(!file&&!sample))return;running.current=true;setError('');setResult(null);setCaseMessage('');setShowRecord(false);setBusy('Connecting to AI server');
   try{await readiness.ensureReady();setStatus('ready');setBusy('Running segmentation and preparing visualization');
     const form=new FormData();if(sample)form.append('sample_id',sample);else if(file)form.append('image',file);
     form.append('model',model);form.append('detail',String(detail));form.append('tta',String(tta));
     const data=await request<Result>('/research/api/segment',{method:'POST',body:form});
     if(!data.artifacts?.classes||!Array.isArray(data.classes)||data.classes.length!==10)throw new Error('The server returned an invalid segmentation result.');
     setResult(data);setView('overlay');
   }catch(e){readiness.invalidate();setError(e instanceof Error?e.message:'Analysis failed. Retry when ready.');}finally{setBusy('');running.current=false;}
 }
 function updateCases(next:LocalCase[]){try{localStorage.setItem(CASE_KEY,JSON.stringify(next));setCases(next);setStorageError(false);return true;}catch{setStorageError(true);return false;}}
 function casePayload():LocalCase|null{if(!result||!place.trim()||!summary.trim()){setCaseMessage('Enter a location label and observation note.');return null;}
   return {id:crypto.randomUUID(),created:new Date().toISOString(),place:place.trim().slice(0,120),summary:summary.trim().slice(0,1200),model:result.model,coverage:result.coverage.flood_water_proxy_pct,lowConfidence:result.confidence.low_confidence_pct,status:'unreviewed',source:sample?'Dataset example (not an incident)':'Operator-uploaded image (unverified)',...(location||{})};
 }
 function saveLocal(){const item=casePayload();if(!item)return;if(updateCases([item,...cases].slice(0,100))){setCaseMessage('Saved to this browser. No government service was contacted.');setShowRecord(false);setPlace('');setSummary('');setLocation(null);setTab('cases');}}
 async function locate(){setCaseMessage('Requesting browser location…');if(!navigator.geolocation){setCaseMessage('Geolocation is unavailable. Type a location label instead.');return;}
   navigator.geolocation.getCurrentPosition(p=>{setLocation({latitude:Math.round(p.coords.latitude*1000)/1000,longitude:Math.round(p.coords.longitude*1000)/1000});setCaseMessage('Approximate coordinates attached. Remove them before saving if preferred.');},()=>setCaseMessage('Location unavailable. Enter a location label.'),{enableHighAccuracy:false,timeout:12000,maximumAge:60000});}
 async function submitRemote(){
   const item=casePayload();if(!item)return;if(sample){setCaseMessage('Dataset examples cannot be submitted as actual pilot observations. Save a local demonstration case.');return;}
   if(!pilotEnabled||!intakeKey){setCaseMessage('An authorized pilot intake key is required.');return;}
   setCaseBusy(true);setCaseMessage('Submitting unverified research observation…');
   try{const r=await request<{id:string;tracking_token:string;status:string}>('/api/pilot/cases',{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+intakeKey},body:JSON.stringify({place:item.place,summary:item.summary,model:item.model,coverage:item.coverage,location_consent:!!location,...(location||{})})});setTracking(r);setCaseMessage('Stored in the configured pilot database. Save the tracking token securely. No rescue dispatch.');setIntakeKey('');}catch(e){setCaseMessage(e instanceof Error?e.message:'Case submission failed.');}finally{setCaseBusy(false);}
 }
 async function loadRemote(){
   if(!reviewKey)return;setCaseBusy(true);setRemoteMessage('');
   try{const data=await request<{cases:RemoteCase[]}>('/api/pilot/cases',{headers:{Authorization:'Bearer '+reviewKey}},40);setRemote(data.cases);setRemoteMessage('Loaded '+data.cases.length+' authorized cases.');}catch(e){setRemote([]);setRemoteMessage(e instanceof Error?e.message:'Review request failed.');}finally{setCaseBusy(false);}
 }
 async function reviewRemote(){if(!selectedRemote||!reviewNote.trim())return;setCaseBusy(true);setRemoteMessage('');
   try{await request('/api/pilot/cases/'+encodeURIComponent(selectedRemote),{method:'PATCH',headers:{Authorization:'Bearer '+reviewKey,'Content-Type':'application/json'},body:JSON.stringify({status:reviewStatus,note:reviewNote})},40);setReviewNote('');await loadRemote();}catch(e){setRemoteMessage(e instanceof Error?e.message:'Review failed.');}finally{setCaseBusy(false);}
 }
 async function trackRemote(){setCaseBusy(true);setTracked(null);setRemoteMessage('');try{setTracked(await request<RemoteCase>('/api/pilot/cases/'+encodeURIComponent(trackId),{headers:{Authorization:'Bearer '+trackToken}},40));}catch(e){setRemoteMessage(e instanceof Error?e.message:'Tracking failed.');}finally{setCaseBusy(false);}}
 const classes=info?.classes;
 const b2=info?.reports.segformer_b2_metrics?.test;
 const selectedModel=info?.models.find(m=>m.id===model);
 const selectedClass=result?.classes.slice().sort((a,b)=>b.percentage-a.percentage);
 const visibleImage=result?(view==='confidence'?result.artifacts.confidence:view==='errors'?result.artifacts.error:view==='water'?result.artifacts.water_proxy:result.artifacts.overlay):null;
 const changeTab=(next:Tab)=>{setTab(next);setCaseMessage('');};
 return <div className="fs-studio">
   <aside className="fs-sidebar">
    <Link href="/" className="fs-brand"><span className="fs-mark"><Waves size={23}/></span>FloodSense<span className="fs-brand-dot">.</span></Link>
    <nav aria-label="Workspace">
     {([{id:'analysis',name:'Image analysis',Icon:ScanLine},{id:'cases',name:'Case log & review',Icon:ClipboardList},{id:'evaluation',name:'Model evaluation',Icon:ChartNoAxesCombined}] as const).map(({id,name,Icon})=><button key={id} onClick={()=>changeTab(id)} className={tab===id?'active':''}><Icon size={19}/><span>{name}</span>{tab===id&&<ChevronRight size={15}/>}</button>)}
     <div className="fs-side-sep"/>
     <Link href="/signin"><Layers3 size={19}/> Conversational studio <ArrowUpRight size={14}/></Link>
     <a href={BACKEND_URL+'/research'}><Eye size={19}/> Advanced tools <ArrowUpRight size={14}/></a>
     <Link href="/3d"><Waves size={19}/> 3D illustration <ArrowUpRight size={14}/></Link>
    </nav>
    <div className="fs-side-bottom"><ShieldCheck size={20}/><div><b>Research workspace</b><small>No emergency response is dispatched from this system.</small></div></div>
   </aside>
   <div className="fs-studio-main">
    <header className="fs-studio-top"><div><Link href="/" className="fs-mobile-brand"><Waves size={22}/> FloodSense</Link><span className="fs-path">Workspace <ChevronRight size={13}/> {tab==='analysis'?'Image analysis':tab==='cases'?'Case log':'Evaluation'}</span></div><div className="fs-top-controls"><label className="sr-only" htmlFor="fs-language">Language for capture controls</label><select id="fs-language" className="fs-field small" value={lang} onChange={e=>setLang(e.target.value as typeof lang)}><option value="en">English</option><option value="ta">தமிழ்</option><option value="hi">हिन्दी</option></select><button className={'fs-status '+status} onClick={()=>void connect()} title="Check backend connection"><i/>{status==='ready'?'AI ready':status==='connecting'?'Connecting':'Reconnect'}</button></div></header>
    <div className="fs-studio-content">
     {tab==='analysis'&&<>
       <div className="fs-studio-title"><div><h1>{langText.heading}</h1><p>{langText.hint}</p></div><button className="fs-button secondary" onClick={()=>fileRef.current?.click()} disabled={!!busy}><UploadCloud size={18}/> {langText.upload}</button></div>
       <div className="fs-work-grid">
        <section className="fs-panel fs-control-panel">
         <div className="fs-panel-title"><h2>Image source</h2><Camera size={18}/></div>
         <input ref={fileRef} type="file" accept="image/jpeg,image/png,image/webp" hidden onChange={e=>{chooseFile(e.target.files?.[0]);e.target.value='';}} />
         <input ref={cameraRef} type="file" accept="image/*" capture="environment" hidden onChange={e=>{chooseFile(e.target.files?.[0]);e.target.value='';}} />
         <button className={'fs-drop '+(drag?'drag':'')} onClick={()=>fileRef.current?.click()} onDragOver={e=>{e.preventDefault();setDrag(true);}} onDragLeave={()=>setDrag(false)} onDrop={e=>{e.preventDefault();setDrag(false);chooseFile(e.dataTransfer.files[0]);}} disabled={!!busy}><UploadCloud size={29}/><b>{langText.upload}</b><small>JPEG, PNG, WebP · up to 20 MB</small></button>
         <button className="fs-button secondary fs-wide" onClick={()=>cameraRef.current?.click()} disabled={!!busy}><Camera size={16}/>{langText.camera}</button>
         <p className="fs-selected">{source||'No image selected'}</p>
         <div className="fs-panel-sep"/>
         <h3>Dataset examples</h3>
         <div className="fs-sample-list">{samples.map(s=><button key={s.id} onClick={()=>chooseSample(s.id)} className={sample===s.id?'chosen':''} disabled={!!busy}><img src={s.image} alt=""/><span><b>{s.title}</b><small>{s.desc}</small></span>{sample===s.id&&<CheckCircle2 size={16}/>}</button>)}</div>
         <div className="fs-panel-sep"/>
         <label className="fs-control-label" htmlFor="fs-model">Segmentation model</label>
         <select id="fs-model" className="fs-field" value={model} disabled={!!busy} onChange={e=>{setModel(e.target.value);resetResult();}}>
          {(info?.models||[{id:'b2',name:'SegFormer-B2 (trained)',ready:true,detail:''}]).map(m=><option value={m.id} disabled={!m.ready} key={m.id}>{m.name}{m.ready?'':' · unavailable'}</option>)}
         </select>
         <label className="fs-toggle"><input type="checkbox" checked={detail} disabled={!!busy||model==='classical'} onChange={e=>setDetail(e.target.checked)}/><span>Detail tiles<small>Experimental, slower</small></span></label>
         <label className="fs-toggle"><input type="checkbox" checked={tta} disabled={!!busy||model==='classical'} onChange={e=>setTta(e.target.checked)}/><span>Flip augmentation<small>Experimental, slower</small></span></label>
         <button className="fs-button primary fs-wide" disabled={!!busy||(!file&&!sample)||selectedModel?.ready===false} onClick={()=>void runAnalysis()}>{busy?<LoaderCircle className="fs-spin" size={18}/>:<ScanLine size={18}/>} {busy?'Processing…':langText.run}</button>
         <small className="fs-muted">Images are sent to the analysis server. Use non-sensitive aerial images. Model accuracy on Indian street photos is unverified.</small>
        </section>
        <div className="fs-analysis-stack">
         <section className="fs-panel fs-viewer">
          <div className="fs-panel-title fs-viewer-title"><div><h2>Image inspection</h2><p>{result?result.grid.width+' × '+result.grid.height+' analysis grid · '+result.model.toUpperCase():'Original and segmentation visualization'}</p></div><div className="fs-view-modes">{(['overlay','mask','confidence','errors','water'] as View[]).map(v=><button key={v} className={view===v?'active':''} onClick={()=>setView(v)} disabled={!result||(v==='confidence'&&!result.artifacts.confidence)||(v==='errors'&&!result.artifacts.error)}>{v==='water'?'Water proxy':nice(v)}</button>)}</div></div>
          <div className="fs-image-pair">
           <figure><figcaption>Original image</figcaption>{preview?<img className="fs-visual-img" src={preview} alt="Selected image"/>:<div className="fs-empty"><Camera size={38}/><strong>Choose an image</strong><small>Upload a photograph or select an example.</small></div>}</figure>
           <figure><figcaption>{view==='overlay'?'Segmentation overlay':view==='mask'?'Color class mask':view==='water'?'Flood-related class mask':nice(view)+' map'}</figcaption><div className="fs-mask-frame">
            {result&&visibleImage?<div className="fs-overlay-inner" style={{aspectRatio:result.grid.width+'/'+result.grid.height}}>
             {view==='overlay'&&<img className="fs-base-image" src={preview} alt="Original under overlay"/>}
             <img className="fs-mask-image" src={visibleImage} alt={nice(view)+' visualization'} style={{opacity:view==='overlay'?opacity/100:1}}/>
            </div>:<div className="fs-empty"><ScanLine size={38}/><strong>{busy?'Analysis in progress':'Awaiting segmentation'}</strong><small>{busy?'The free server may need time to wake.':'Run segmentation to inspect the prediction.'}</small></div>}
            {busy&&<div className="fs-progress"><LoaderCircle size={22} className="fs-spin"/><span role="status">{busy}</span></div>}
           </div></figure>
          </div>
          <div className="fs-viewer-bottom"><label>Overlay opacity <input type="range" min="0" max="100" value={opacity} onChange={e=>setOpacity(+e.target.value)} disabled={!result||view!=='overlay'}/> {opacity}%</label><span>{result?(result.latency_ms/1000).toFixed(2)+'s model processing':'No result yet'}</span></div>
          {error&&<div role="alert" className="fs-error"><AlertTriangle size={17}/><span>{error}</span><button onClick={()=>void runAnalysis()} disabled={!!busy}><RefreshCw size={15}/> Retry</button></div>}
         </section>
         <div className="fs-stat-grid">
          {[['Water-class pixels',result?.coverage.water_pct,'May include permanent water'],['Flooded road pixels',result?.coverage.flooded_road_pct,'Share of image grid'],['Flooded building pixels',result?.coverage.flooded_building_pct,'Share of image grid'],['Low confidence',result?.confidence.low_confidence_pct,'Softmax below 0.60']].map(([name,v,note])=><div key={String(name)} className="fs-panel fs-stat"><span>{name}</span><strong>{percent(v as number|null|undefined)}</strong><small>{note}</small></div>)}
         </div>
         <section className="fs-panel fs-distribution">
          <div className="fs-panel-title"><div><h2>Predicted classes</h2><p>Share of the analyzed pixel grid</p></div>{result&&<button className="fs-button secondary" onClick={()=>download('floodsense-assessment.json',JSON.stringify({...result,artifacts:undefined,created_at:new Date().toISOString(),source},null,2))}><Download size={16}/> JSON report</button>}</div>
          {result?<><div className="fs-dist-track">{selectedClass?.filter(c=>c.percentage>0).map(c=><span key={c.id} title={c.name+' '+percent(c.percentage)} style={{width:c.percentage+'%',background:classes?.find(i=>i.id===c.id)?.color||defaultColors[c.id]}}/>)}</div><div className="fs-class-grid">{selectedClass?.map(c=><div key={c.id}><i className="fs-class-swatch" style={{background:classes?.find(i=>i.id===c.id)?.color||defaultColors[c.id]}}/><span>{nice(c.name)}</span><b>{percent(c.percentage)}</b></div>)}</div>
          {result.comparison&&<div className="fs-inline-note"><Eye size={17}/><span>Bundled label comparison: IoU <b>{metricPct(result.comparison.miou)}</b> · F1 <b>{metricPct(result.comparison.macro_f1)}</b>. Sample agreement only.</span></div>}
          <div className="fs-export-actions">
           <button className="fs-button secondary" onClick={()=>downloadImage('floodsense-class-ids.png',result.artifacts.classes)}><Download size={16}/> Class IDs</button>
           <button className="fs-button secondary" onClick={()=>downloadImage('floodsense-color-mask.png',result.artifacts.overlay)}><Download size={16}/> Color mask</button>
           <button className="fs-button secondary" onClick={()=>window.print()}><Printer size={16}/> Print report</button>
           <button className="fs-button primary" onClick={()=>{setShowRecord(true);setCaseMessage('');}}><ClipboardList size={16}/> Record observation</button>
          </div>
          <p className="fs-muted fs-disclaimer">{result.note} Max softmax is not a calibrated probability of correctness.</p>
          </>:<p className="fs-muted fs-placeholder">Class coverage and export options appear after a successful analysis.</p>}
         </section>
         {showRecord&&result&&<section className="fs-panel fs-record">
          <div className="fs-panel-title"><div><h2>Record an observation</h2><p>Do not include names, phone numbers or confidential details.</p></div><button onClick={()=>setShowRecord(false)} aria-label="Close observation form"><X size={20}/></button></div>
          <label className="fs-control-label">Locality or ward<input className="fs-field" value={place} maxLength={120} placeholder="e.g. Ward 12, district" onChange={e=>setPlace(e.target.value)}/></label>
          <label className="fs-control-label">Observation<textarea className="fs-field" rows={3} value={summary} maxLength={1200} placeholder="Describe what is seen and what should be independently checked." onChange={e=>setSummary(e.target.value)}/></label>
          <button className="fs-button secondary" onClick={()=>location?(setLocation(null),setCaseMessage('Location removed.')):void locate()}><MapPin size={16}/>{location?'Remove approximate location':'Attach approximate location (optional)'}</button>
          {location&&<p className="fs-muted">{location.latitude}, {location.longitude} · approx. 100 m rounding</p>}
          <div className="fs-actions"><button className="fs-button primary" onClick={saveLocal}>Save locally</button><button className="fs-button secondary" onClick={()=>download('floodsense-observation.json',JSON.stringify(casePayload(),null,2))} disabled={!place.trim()||!summary.trim()}>Export observation</button></div>
          {pilotEnabled&&!sample&&<div className="fs-inline-note block"><label>Authorized pilot intake key<input type="password" className="fs-field" value={intakeKey} onChange={e=>setIntakeKey(e.target.value)} autoComplete="off"/></label><button className="fs-button secondary" disabled={!intakeKey||caseBusy} onClick={()=>void submitRemote()}>Submit to configured pilot</button></div>}
          {caseMessage&&<p role="status" className="fs-muted">{caseMessage}</p>}
          {tracking&&<div className="fs-inline-note block"><b>Tracking ID</b><code>{tracking.id}</code><b>Tracking token (save privately)</b><code>{tracking.tracking_token}</code></div>}
         </section>}
        </div>
       </div>
     </>}
     {tab==='cases'&&<>
       <div className="fs-studio-title"><div><h1>Case log &amp; review</h1><p>Manage research observations and prepare evidence for authorized review.</p></div><button className="fs-button primary" onClick={()=>changeTab('analysis')}><ScanLine size={18}/> New analysis</button></div>
       <div className="fs-stat-grid case-stats">{[['Local observations',cases.length],['Awaiting local review',cases.filter(c=>c.status==='unreviewed').length],['Reviewed locally',cases.filter(c=>c.status==='reviewed').length],['Pilot intake',pilotEnabled?'Enabled':'Disabled']].map(([label,val])=><div className="fs-panel fs-stat" key={label}><span>{label}</span><strong>{val}</strong><small>{label==='Pilot intake'?'Requires configured credentials':'This browser only'}</small></div>)}</div>
       <section className="fs-panel fs-record"><div className="fs-panel-title"><div><h2>Local observations</h2><p>Stored in this browser. No photographs, names or emergency dispatch records.</p></div><button className="fs-button secondary" disabled={!cases.length} onClick={()=>download('floodsense-cases.json',JSON.stringify(cases,null,2))}><Download size={16}/> Export all</button></div>
        {storageError&&<div className="fs-error">Browser storage is unavailable. Export individual observations before leaving.</div>}
        {caseMessage&&<p className="fs-muted" role="status">{caseMessage}</p>}
        {!cases.length?<div className="fs-case-empty"><ClipboardList size={36}/><h3>No observations yet</h3><p>Analyze an image and select Record observation.</p><button className="fs-button secondary" onClick={()=>changeTab('analysis')}>Open analysis</button></div>:<div className="fs-case-list">{cases.map(c=><article key={c.id}><div><h3>{c.place}</h3><small>{new Date(c.created).toLocaleString()} · {c.source}</small><p>{c.summary}</p><p className="fs-muted">{c.model.toUpperCase()} · Flood-related class pixels {percent(c.coverage)} · {c.latitude!=null?c.latitude+', '+c.longitude:'No coordinates'}</p></div><div><label className="fs-muted">Local review<select className="fs-field" value={c.status} onChange={e=>updateCases(cases.map(x=>x.id===c.id?{...x,status:e.target.value as LocalCase['status']}:x))}><option value="unreviewed">Unreviewed</option><option value="reviewed">Reviewed</option><option value="needs_information">Needs information</option><option value="closed">Closed</option></select></label><button className="fs-button secondary" onClick={()=>download('case-'+c.id+'.json',JSON.stringify(c,null,2))}>Export</button></div></article>)}</div>}
       </section>
       <section className="fs-panel fs-record"><div className="fs-panel-title"><div><h2>Authorized pilot</h2><p>{pilotEnabled?'Review and track cases using assigned access credentials.':'The shared pilot database is disabled on this demonstration deployment.'}</p></div><ShieldCheck size={24}/></div>
        {!pilotEnabled?<div className="fs-inline-note"><ShieldCheck size={18}/> Local demo mode. The repository includes an opt-in API for persistent case intake, tracking and reviewer access.</div>:<>
          <label className="fs-control-label">Reviewer key<input type="password" className="fs-field" value={reviewKey} autoComplete="off" onChange={e=>setReviewKey(e.target.value)}/></label><button className="fs-button secondary" disabled={caseBusy||!reviewKey} onClick={()=>void loadRemote()}>Load authorized cases</button>
          {remote.length>0&&<div className="fs-case-list">{remote.map(c=><article key={c.id}><div><h3>{c.place}</h3><p>{c.summary}</p><small>{nice(c.status.replace(/_/g,' '))} · {percent(c.coverage)}</small></div><button className="fs-button secondary" onClick={()=>setSelectedRemote(c.id)}>Review</button></article>)}</div>}
          {selectedRemote&&<><label className="fs-control-label">Review status<select className="fs-field" value={reviewStatus} onChange={e=>setReviewStatus(e.target.value as LocalCase['status'])}><option value="reviewed">Reviewed</option><option value="needs_information">Needs information</option><option value="closed">Closed</option></select></label><label className="fs-control-label">Review note<textarea className="fs-field" value={reviewNote} onChange={e=>setReviewNote(e.target.value)} maxLength={1200}/></label><button className="fs-button primary" disabled={caseBusy||!reviewNote.trim()} onClick={()=>void reviewRemote()}>Save review</button></>}
          <div className="fs-panel-sep"/><h3>Track a submitted observation</h3><input className="fs-field" placeholder="Case ID" value={trackId} onChange={e=>setTrackId(e.target.value)}/><input className="fs-field" type="password" placeholder="Tracking token" value={trackToken} autoComplete="off" onChange={e=>setTrackToken(e.target.value)}/><button className="fs-button secondary" disabled={caseBusy||!trackId||!trackToken} onClick={()=>void trackRemote()}>Check status</button>{tracked&&<div className="fs-inline-note">Case {tracked.place} · {nice(tracked.status.replace(/_/g,' '))}</div>}
          {remoteMessage&&<p role="status">{remoteMessage}</p>}
        </>}
       </section>
     </>}
     {tab==='evaluation'&&<>
       <div className="fs-studio-title"><div><h1>Model evaluation</h1><p>Held-out FloodNet results, class-level performance and research limitations.</p></div><a className="fs-button secondary" href={BACKEND_URL+'/research'}>Advanced evaluation <ArrowUpRight size={17}/></a></div>
       <div className="fs-stat-grid">{[['Mean IoU',b2?metricPct(b2.miou):'67.96%'],['Macro F1',b2?metricPct(b2.macro_f1):'79.96%'],['Pixel accuracy',b2?metricPct(b2.pixel_accuracy):'90.67%'],['Test images',448]].map(([label,value])=><div className="fs-panel fs-stat" key={label}><span>{label}</span><strong>{value}</strong><small>SegFormer-B2 · compact FloodNet</small></div>)}</div>
       <section className="fs-panel fs-record"><div className="fs-panel-title"><div><h2>Segmentation precision improvement</h2><p>Same trained B2 checkpoint and 448 held-out images. Selection based on the separate 450-image validation split.</p></div></div><div className="fs-comparison-table"><table><thead><tr><th>Inference mode</th><th>Mean IoU</th><th>Pixel accuracy</th><th>Flooded-road IoU</th><th>Flooded-building IoU</th></tr></thead><tbody><tr><td>Legacy square resize</td><td>65.71%</td><td>89.73%</td><td>60.93%</td><td>62.77%</td></tr><tr className="selected"><td>Aspect preserving (default)</td><td>67.96%</td><td>90.67%</td><td>61.82%</td><td>66.24%</td></tr><tr><td>Optional flip averaging</td><td>68.96%</td><td>91.16%</td><td>62.11%</td><td>66.59%</td></tr></tbody></table></div><p>Aspect-preserving inference is the faster single-pass default. Flip averaging uses two model passes and may improve some classes, but is not a guarantee on individual images.</p><a href="https://github.com/Varshithathi2006/Flood-Sense/blob/main/research/artifacts/serving_comparison.json" target="_blank" rel="noreferrer" className="fs-button secondary">Full benchmark data <ArrowUpRight size={15}/></a></section>
       <section className="fs-panel fs-record"><div className="fs-panel-title"><div><h2>Per-class IoU</h2><p>Higher scores indicate greater overlap with the labeled pixels.</p></div></div>{b2?<div className="fs-eval-bars">{b2.per_class.map(c=><div key={c.id}><span>{nice(c.name)}</span><div><i style={{width:((c.iou||0)*100)+'%'}}/></div><b>{metricPct(c.iou)}</b></div>)}</div>:<p className="fs-muted">Connect to the backend for complete per-class results.</p>}</section>
       <section className="fs-panel fs-record"><h2>Dataset &amp; scope</h2><p>1,445 training, 450 validation and 448 test images. Original dataset depicts aerial post-flood scenes; model training uses a compact 256 × 192 mirror. Event-wise independence is unverified. Ground-level images from India are outside the validated domain.</p><p>Pixel coverage is not surveyed flood extent. The segmentation classes cannot establish physical water depth, structural safety, passable routes or emergency priority. The free hosted CPU processes individual images and may sleep when idle.</p><div className="fs-actions"><a className="fs-button secondary" href="https://github.com/BinaLab/FloodNet-Supervised_v1.0" target="_blank" rel="noreferrer">Original FloodNet <ArrowUpRight size={15}/></a><a className="fs-button secondary" href="https://github.com/Varshithathi2006/Flood-Sense" target="_blank" rel="noreferrer">Source &amp; notebooks <ArrowUpRight size={15}/></a></div></section>
     </>}
    </div>
    <footer className="fs-studio-footer">FloodSense · Academic research prototype · Review predictions independently.</footer>
   </div>
 </div>;
}
