import React, { useEffect, useMemo, useRef, useState } from "react";
import { Alert, AppState, BackHandler, Platform, StatusBar, useWindowDimensions, Image, Pressable, ScrollView, StyleSheet, Text as NativeText, TextInput, View } from "react-native";
import { File } from "expo-file-system";
import { validApiOrigin } from "./config";
import { originalFor, supportedPassages } from "./review";
import { answer } from "./chat";
import { reportBody } from "./upload";
import * as FS from "expo-file-system/legacy";
import * as Picker from "expo-image-picker";
import * as Location from "expo-location";
import * as Crypto from "expo-crypto";
import { queue } from "./queue";

const {previewOrigin} = require("./preview.cjs");
// Explicitly scoped to a single phone.command export.
const previewHost = process.env.EXPO_PUBLIC_PREVIEW_HOST || "";
const preview = previewOrigin(previewHost, process.env.EXPO_PUBLIC_PREVIEW_PORT);
let base = (previewHost ? preview : process.env.EXPO_PUBLIC_FIELD_URL || "").replace(/\/$/, "");
const SERVER_FILE = FS.documentDirectory+"field/server.json";

async function saveServer(value) {
  const url=String(value||"").trim().replace(/\/+$/,"");
  if (preview) throw Error("The private preview server cannot be changed.");
  if (!validApiOrigin(url))
    throw Error("Enter the HTTPS server origin, such as https://api.example.org");
  await FS.makeDirectoryAsync(FS.documentDirectory+"field/",{intermediates:true});
  await FS.writeAsStringAsync(SERVER_FILE,JSON.stringify({url}));
  base=url;
  return url;
}

async function request(path, session, body, id) {
  if (!preview && !/^https:\/\/[^/]+$/.test(base) && !/^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(base))
    throw Error("Configure an HTTPS server or local simulator URL.");
  const headers = {};
  if (session) headers.Authorization = "Bearer " + session.token;
  if (id) headers["Idempotency-Key"] = id;
  if (path === "/login") headers["Content-Type"] = "application/json";
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 60000);
  try {
    const res = await fetch(base + "/v1" + path, {
      headers, method: body == null ? "GET" : "POST", body, signal: controller.signal
    });
    const value = await res.json().catch(() => ({}));
    if (!res.ok) throw Object.assign(Error(value.error || "HTTP " + res.status), {status: res.status});
    return value;
  } finally { clearTimeout(timer); }
}

const palette = {
  forest:"#103e2d", ink:"#102f24", leaf:"#137349", muted:"#50695d",
  mint:"#e3f4e9", line:"#d3e4da", paper:"#f5f9f5"
};
function Text({style,...props}) {
  return <NativeText {...props} style={[styles.body,style]}/>;
}

function Button({title, onPress, quiet}) {
  return <Pressable accessibilityRole="button" onPress={onPress} style={({pressed})=>[styles.button, quiet && styles.quiet, pressed && {opacity:0.75}]}>
    <Text style={{fontWeight:"700",color:quiet?palette.forest:"white",textAlign:"center"}}>{title}</Text>
  </Pressable>;
}

function Tabs({options,selected,onSelect}) {
  return <View style={styles.tabs}>{Object.entries(options).map(([id,title])=>
    <Pressable key={id} accessibilityRole="tab" accessibilityState={{selected:selected===id}}
      onPress={()=>onSelect(id)} style={[styles.tab,selected===id && styles.active]}>
      <Text style={[styles.small,{textAlign:"center",fontWeight:"700",color:selected===id?"white":palette.forest}]}>{title}</Text>
    </Pressable>)}</View>;
}

function Home({go}) {
  const [missing,setMissing]=useState(false);
  const [noImage,setNoImage]=useState(false);
  return <>
    <View style={{gap:15,paddingVertical:8}}>
      <Text style={styles.kicker}>●  FLOOD INTELLIGENCE FOR INDIA</Text>
      <Text style={styles.hero}>See the impact.{"\n"}<Text style={[styles.hero,{color:palette.leaf}]}>Respond with clarity.</Text></Text>
      <Text style={{color:palette.muted}}>Turn newly captured aerial flood images into inspectable segmentation maps and evidence-based assessments.</Text>
      <Button title="Analyze an image   →" onPress={()=>go("analysis")}/>
      {preview && <Button quiet title="Explore a sample" onPress={()=>go("sample")}/>}
      <Text style={styles.small}>Research prototype. No emergency dispatch or route-safety certification.</Text>
    </View>
    {preview && !noImage && <Pressable accessibilityRole="button" onPress={()=>go("sample")} style={styles.demo}>
      <View style={styles.row}><Text style={styles.tag}>●  IMAGE INTELLIGENCE</Text><Text style={styles.tag}>FLOODNET · 10169</Text></View>
      <View style={{flexDirection:"row",gap:3}}>
        {["Original image",missing?"Overlay unavailable":"Model overlay"].map((label,i)=>
          <View key={i} style={{flex:1,aspectRatio:1.03,overflow:"hidden",borderRadius:9}}>
            <Image source={{uri:base+"/sample.jpg"}} resizeMode="stretch" style={styles.crop} onError={()=>setNoImage(true)}/>
            {i===1 && !missing && <Image source={{uri:base+"/sample-mask.png"}} resizeMode="stretch"
              style={[styles.crop,{opacity:.55}]} onError={()=>setMissing(true)}/>}
            <Text style={styles.caption}>{label}</Text>
          </View>)}
      </View>
      <Text style={styles.tag}>Validation example  ·  Pilot skip decoder   ↗</Text>
    </Pressable>}
    {noImage && <Text>Validation image unavailable</Text>}
    <Text style={styles.heading}>One image. A clearer picture.</Text>
    {["Choose a photograph","Inspect the prediction","Record for review"].map((title,i)=>
      <View key={title} style={styles.row}><Text style={styles.kicker}>0{i+1}</Text>
        <View style={{flex:1}}><Text style={styles.label}>{title}</Text><Text style={styles.muted}>{[
          "Choose an aerial photograph from your library.",
          "Compare the original image with the predicted classes.",
          "Review the cited draft and reopen it in your case log."
        ][i]}</Text></View></View>)}
    <Button quiet title="Model evaluation   →" onPress={()=>go("research")}/>
  </>;
}

function Research(){
  return <>
    <Text style={styles.kicker}>RESEARCH  /  MODEL EVALUATION</Text>
    <Text style={styles.heading}>Local FloodNet pilot</Text>
    <View style={styles.grid}>{[["19.71%","Mean IoU"],["52.71%","Pixel accuracy"],["24","Test scenes"],["10","Semantic classes"]].map(([n,label])=>
      <View key={label} style={[styles.card,{width:"48%",gap:4}]}><Text style={styles.heading}>{n}</Text><Text style={styles.muted}>{label}</Text></View>)}</View>
    <Text>Skip decoder on the frozen local test split. These scores apply only to this pilot. The test scenes contain no labeled flooded building or flooded road pixels.</Text>
    <Text style={styles.note}>Performance on Indian street photos is unverified. The model cannot establish safe routes or water depth in metres.</Text>
  </>;
}

function Inspection({report,original}) {
  const [view,setView]=useState(original?"overlay":"mask");
  const [opacity,setOpacity]=useState(55);
  const [lost,setLost]=useState(false);
  const scene=report.visual.scene;
  const available=original && !lost;
  const mode=available?view:"mask";
  return <View style={styles.card}>
    <Text style={styles.kicker}>IMAGE INSPECTION</Text>
    <Text style={styles.heading}>Inspect the prediction</Text>
    <Text style={styles.muted}>{report.model_used} · 512 × 512 analysis grid</Text>
    {report.mask_uri && <>
      {available?<Tabs options={{original:"Original",overlay:"Overlay",mask:"Mask"}} selected={mode} onSelect={setView}/>:
        <Text style={styles.small}>Mask only. Original photos are not saved in case history.</Text>}
      <View style={styles.frame}>
        <View style={{aspectRatio:1}}>
          {available && <Image resizeMode="stretch" source={{uri:original}} style={StyleSheet.absoluteFill} onError={()=>setLost(true)}/>}
          <Image resizeMode="stretch" source={{uri:report.mask_uri}} style={[StyleSheet.absoluteFill,{opacity:mode==="mask"?1:mode==="overlay"?opacity/100:0}]}/>
        </View>
      </View>
      {mode==="overlay" && <View style={styles.row}>
        <Button quiet title="−" onPress={()=>setOpacity(n=>Math.max(0,n-5))}/>
        <Text style={styles.label}>Overlay opacity  {opacity}%</Text>
        <Button quiet title="+" onPress={()=>setOpacity(n=>Math.min(100,n+5))}/>
      </View>}
      <View style={styles.legend}>{report.legend.map(c=><Text key={c.label} style={[styles.small,{borderLeftWidth:10,borderLeftColor:"rgb("+c.color.join(",")+")",paddingLeft:6}]}>{c.label}</Text>)}</View>
    </>}
    <Text style={styles.label}>Water or flooded road pixels · {Number.isFinite(scene.water_fraction)?(scene.water_fraction*100).toFixed(2)+"%":"unavailable"}</Text>
    <Text>{preview?"Test coordinates · ":""}{report.latitude}, {report.longitude}</Text>
    <View style={styles.note}>
      <Text style={styles.label}>Severity · {scene.severity ?? "unavailable"}{"\n"}Confidence · {scene.confidence ?? "unavailable"}</Text>
      <Text style={styles.muted}>{scene.method}</Text>
    </View>
    <Text>Relative proximity over water pixels · {scene.median_water_proximity?.toFixed(3) ?? "unavailable"}</Text>
    <Text>Unvalidated water overlap heuristic · {report.visual.detections.contact_status ?? "unavailable"}</Text>
    {report.visual.detections.items.map((d,i)=><Text key={i}>{d.label} · {d.at_risk==null?"unavailable":d.at_risk?"possible contact":"below threshold"}</Text>)}
  </View>;
}

function ImageChat({report,go,turns,update}) {
  const [draft,setDraft]=useState("");
  if(!report) return <View style={styles.card}>
    <Text style={styles.heading}>Image chat</Text>
    <Text>Choose an analyzed image to start asking questions.</Text>
    <Button title="Open case log" onPress={()=>go("cases")}/>
    <Button quiet title="Analyze a new image" onPress={()=>go("analysis")}/>
  </View>;
  function ask(question){
    const text=question.trim();
    if(!text) return;
    update([{text,reply:answer(report,text)},...turns].slice(0,20));
    setDraft("");
  }
  return <>
    <View style={styles.card}>
      <View style={styles.row}>
        {report.mask_uri && <Image source={{uri:report.mask_uri}} style={{width:62,height:62,borderRadius:9}}/>}
        <View style={{flex:1}}>
          <Text style={styles.kicker}>IMAGE CHAT · {report.id.slice(0,8)}</Text>
          <Text style={styles.label}>{report.model_used}</Text>
          <Pressable accessibilityRole="button" onPress={()=>go("inspect")}><Text style={{color:palette.leaf}}>View analysis →</Text></Pressable>
        </View>
      </View>
      <Text style={styles.small}>Local, rule-based answers from this report. No fresh image analysis or emergency advice. Last 20 questions per case until sign-out.</Text>
      <TextInput style={styles.input} value={draft} onChangeText={setDraft} maxLength={400}
        placeholder="Ask about this flood image…" placeholderTextColor={palette.muted}
        accessibilityLabel="Question about this image" returnKeyType="send" onSubmitEditing={()=>ask(draft)}/>
      <Button title="Ask question   ↑" onPress={()=>ask(draft)}/>
      {!turns.length && ["What areas appear flooded?","Any people or vehicles detected?","How deep is the water?","Show cited guidance"].map(question=>
        <Button quiet key={question} title={question} onPress={()=>ask(question)}/>)}
    </View>
    {turns.map(({text,reply},i)=><View key={turns.length-i} style={styles.card}>
      <Text style={styles.label}>{text}</Text>
      <Text selectable accessibilityLiveRegion="polite" style={styles.note}>{reply}</Text>
    </View>)}
    {!!turns.length && <Button quiet title="Clear this chat" onPress={()=>update([])}/>}
  </>;
}

function Field({session, leave, page, go, serverVersion}) {
  const source=useRef(null);
  const [chats,setChats]=useState({});
  const [history,setHistory] = useState([]);
  const [report,setReport] = useState(null);
  const [pending,setPending] = useState([]);
  const [message,setMessage] = useState("");
  const [photo,setPhoto] = useState(null);
  const busy = useRef(false);
  const mounted = useRef(true);
  const q = useMemo(() => queue(FS, FS.documentDirectory+"field/"+encodeURIComponent(base)+"/"+session.owner+"/"),[session,serverVersion]);
  const refresh = async () => {
    if (busy.current || !mounted.current) return;
    busy.current=true;
    try {
      setPending(await q.ids());
      const errors = await q.flush(async (id, uri, loc) => {
        if (!mounted.current) throw Error("Signed out");
        setMessage("Uploading and analyzing saved photo…");
        const result = await request("/reports",session,reportBody(uri,loc,File),id);
        if (result.id !== id) throw Error("Mismatched receipt");
        if (mounted.current) { setReport(result); go("inspect"); }
        return result;
      });
      setPending(await q.ids());
      setHistory((await request("/reports",session)).reports);
      setMessage(errors.join("\n") || "Up to date");
    } catch(e) {
      if(e.status===401) leave();
      else setMessage(e.message+" · Unconfirmed uploads stay on this device.");
    } finally {
      if (mounted.current) await q.ids().then(setPending).catch(()=>{});
      busy.current=false;
    }
  };
  useEffect(() => {
    mounted.current=true;
    refresh();
    const timer=setInterval(refresh,30000);
    const sub=AppState.addEventListener("change",state=>{if(state==="active") refresh();});
    return ()=>{mounted.current=false;clearInterval(timer);sub.remove();};
  },[q]);
  async function choose() {
    try {
      const picked=await Picker.launchImageLibraryAsync({mediaTypes:["images"],quality:0.8});
      if(picked.canceled) return;
      const asset=picked.assets[0];
      if(!["image/jpeg","image/png"].includes(asset.mimeType)) throw Error("Choose JPEG or PNG.");
      if(asset.fileSize>=10000000 || asset.width*asset.height>20000000) throw Error("Choose a smaller photo.");
      if(!preview && !(await Location.requestForegroundPermissionsAsync()).granted) throw Error("Location permission required.");
      const {latitude,longitude}= preview ? {latitude:0,longitude:0} : (await Location.getCurrentPositionAsync({})).coords;
      setPhoto({uri:asset.uri,loc:{latitude,longitude,mime:asset.mimeType},id:Crypto.randomUUID()});
    } catch(e) { setMessage(e.message); }
  }
  async function example() {
    try {
      setMessage("Loading validation image…");
      const id=Crypto.randomUUID();
      const path=FS.cacheDirectory+id+".jpg";
      const res=await FS.downloadAsync(base+"/sample.jpg",path);
      if(res.status!==200) throw Error("Validation sample unavailable");
      setMessage("Sample ready");
      setPhoto({id,uri:path,loc:{latitude:0,longitude:0,mime:"image/jpeg"}});
    } catch(e) { setMessage(e.message); }
  }
  const saving=useRef(false);
  async function save() {
    if(saving.current) return;
    saving.current=true;
    try {
      source.current=photo;
      await q.enqueue(photo.id,photo.uri,photo.loc);
      setPhoto(null);
      setPending(await q.ids());
      setMessage("Saved locally");
      await refresh();
    } catch(e) { setMessage(e.message); }
    finally { saving.current=false; }
  }
  useEffect(()=>{
    if(page==="sample"){
      go("analysis");
      q.ids().then(ids=>{if(!ids.length) example();}).catch(e=>setMessage(e.message));
    }
  },[page]);
  const passages=report?supportedPassages(report):[];
  if(page==="home") return <Home go={go}/>;
  if(page==="research") return <Research/>;
  return <>
    <Text style={styles.kicker}>RESEARCH WORKSPACE   /   {session.owner}</Text>
    <Tabs options={{analysis:"Image analysis",chat:"Image chat",cases:"Case log"}} selected={page==="inspect"?"analysis":page} onSelect={go}/>
    {preview && <Text style={styles.small}>Private Wi-Fi · Unencrypted · Public photos only · GPS off</Text>}
    {page==="chat" && <ImageChat key={report?.id} report={report} go={go} turns={chats[report?.id]||[]}
      update={turns=>setChats(old=>({...old,[report.id]:turns}))}/>}
    {page==="analysis" && <>
      <Text style={styles.heading}>Assess a flood scene</Text>
      <Text style={styles.muted}>Use a recent aerial photo. No emergency response is dispatched from this system.</Text>
      {!pending.length && !photo && <View style={styles.card}>
        <Text style={styles.label}>Image source</Text>
        <Pressable accessibilityRole="button" onPress={choose} style={styles.drop}>
          <Text style={{fontSize:30,lineHeight:36,color:palette.leaf}}>↑</Text>
          <Text style={styles.label}>Upload photograph</Text>
          <Text style={styles.small}>JPEG or PNG · under 10 MB · up to 20 MP</Text>
          {!preview && <Text style={styles.small}>Uses your current location</Text>}
        </Pressable>
        {preview && <>
          <Text style={styles.label}>Dataset examples</Text>
          <Pressable accessibilityRole="button" onPress={example} style={styles.row}>
            <Image source={{uri:base+"/sample.jpg"}} style={{width:80,height:58,borderRadius:9}}/>
            <View style={{flex:1}}><Text style={styles.label}>Residential open ground</Text><Text style={styles.small}>FloodNet 10169 · validation</Text></View><Text>→</Text>
          </Pressable>
        </>}
      </View>}
    </>}
    {!!message && <Text accessibilityLiveRegion="polite" style={styles.muted}>{message}</Text>}
    {page==="analysis" && <>
    {photo && <View style={styles.card}>
      <Image source={{uri:photo.uri}} style={{height:190,borderRadius:12}}/>
      <Text>{preview ? "Test coordinates" : "Current location"} {photo.loc.latitude.toFixed(5)}, {photo.loc.longitude.toFixed(5)}</Text>
      <Text>Upload this photo and location to {base} when connected?</Text>
      <Text style={styles.small}>Saves to the upload queue and sends when connected.</Text>
      <Button title="Run segmentation   →" onPress={save}/>
      <Button quiet title="Cancel" onPress={()=>setPhoto(null)}/>
    </View>}
    {report && <Button quiet title="View last analysis" onPress={()=>go("inspect")}/>}
    </>}
    {(pending.length>0 || page==="cases") && <Text style={styles.label}>{pending.length} queued · Retry saved photos without selecting them again.</Text>}
    {(pending.length>0 || page==="cases") && <Button quiet title="Retry uploads and refresh" onPress={refresh}/>}
    {pending.map(id=><Button key={id} quiet title={"Discard pending "+id.slice(0,8)} onPress={()=>
      Alert.alert("Remove local copy?", "This cannot recall a received upload.", [
        {text:"Cancel"},{text:"Discard",onPress:async()=>{await q.discard(id);setPending(await q.ids());}}])}/>)}
    {page==="inspect" && report && <>
      <Button title="Ask about this image   →" onPress={()=>go("chat")}/>
      <Inspection key={report.id} report={report} original={originalFor(source.current,report)}/>
      <View style={styles.card}>
      <Text style={styles.heading}>Draft SITREP</Text>
      <Text selectable>{report.incident_report.severity_classification.triage_summary}</Text>
      <Text style={{fontWeight:"700"}}>General public guidance · cited paraphrases</Text>
      {passages.map(row=><Text style={styles.citation} selectable key={row.citation_tag+row.url}>
        {row.content}{"\n"}{row.citation_tag} {row.source_doc} · {row.section}{"\n"}{row.url}
      </Text>)}
      {!passages.length && <Text>No supported guidance available.</Text>}
      </View>
      <Button title="Analyze another image" onPress={()=>go("analysis")}/>
    </>}
    {page==="cases" && <>
      <Text style={styles.heading}>Case log &amp; review</Text>
      {!history.length && <Text style={styles.muted}>Your submitted reports will appear here.</Text>}
      {history.map(r=><Pressable key={r.id} accessibilityRole="button" style={[styles.card,styles.row]} onPress={()=>{setReport(r);go("inspect");}}>
        {r.mask_uri && <Image source={{uri:r.mask_uri}} style={{width:58,height:58,borderRadius:8}}/>}
        <View style={{flex:1}}><Text style={styles.label}>{r.incident_report.timestamp.slice(0,16).replace("T"," ")} UTC</Text>
          <Text style={styles.small}>{r.model_used} · {r.id.slice(0,8)}</Text></View><Text>→</Text>
      </Pressable>)}
    </>}
    <Button quiet title="Model evaluation" onPress={()=>go("research")}/>
    <Button quiet title="Sign out" onPress={()=>{request("/logout",session,"").catch(()=>{});leave();}}/>
  </>;
}

export default function App() {
  useEffect(()=>{
    // Private preview only. Distinguish a mounted UI from a mere bundle download.
    if(preview) request("/preview-ready?build=configurable-server",null).catch(()=>{});
  },[]);
  const [page,setPage]=useState("home");
  const {width}=useWindowDimensions();
  const scroll=useRef(null);
  const go=(target)=>{setPage(target);scroll.current?.scrollTo({y:0,animated:false});};
  const [session,setSession]=useState(null);
  useEffect(()=>{
    if(Platform.OS!=="android" || page==="home") return;
    const sub=BackHandler.addEventListener("hardwareBackPress",()=>{
      go(session && ["chat","inspect","cases"].includes(page) ? "analysis" : "home");
      return true;
    });
    return ()=>sub.remove();
  },[page,session]);
  const [username,setName]=useState(preview ? "preview" : "");
  const [password,setPassword]=useState("");
  const [error,setError]=useState("");
  const [serverInput,setServerInput]=useState(base);
  const [serverSaved,setServerSaved]=useState("");
  const [serverVersion,setServerVersion]=useState(0);
  useEffect(()=>{
    if(preview || process.env.EXPO_PUBLIC_FIELD_URL) return;
    FS.readAsStringAsync(SERVER_FILE).then(raw=>{
      const {url}=JSON.parse(raw);
      if(validApiOrigin(url)){
        base=url;setServerInput(url);setServerVersion(v=>v+1);
      }
    }).catch(()=>{});
  },[]);
  async function login(){
    setError("");
    if(!preview && !base){setError("Enter and save your HTTPS API server address first.");return;}
    try { setSession(await request("/login",null,JSON.stringify({username,password}))); }
    catch(e){ setError(e.message); }
    finally {setPassword("");}
  }
  async function storeServer(){
    setServerSaved("");
    try{
      const saved=await saveServer(serverInput);
      setServerInput(saved);
      setServerVersion(v=>v+1);
      setServerSaved("Server address saved on this device.");
    }catch(e){setServerSaved(e.message);}
  }
  return <ScrollView automaticallyAdjustKeyboardInsets={Platform.OS==="ios"} ref={scroll}
    style={{backgroundColor:palette.paper}}
    contentContainerStyle={[styles.screen,{paddingHorizontal:width<370?12:18}]} keyboardShouldPersistTaps="handled">
    <StatusBar barStyle="dark-content"/>
    <View style={styles.row}>
    <Pressable accessibilityRole="button" onPress={()=>go("home")} style={styles.brand}>
      <View style={styles.mark}><Text style={styles.wave}>≋</Text></View>
      <Text style={styles.title}>FloodSense<Text style={[styles.title,{color:palette.leaf}]}>.</Text></Text>
    </Pressable>
    <Pressable accessibilityRole="button" onPress={()=>go(page==="home"?"analysis":"home")} style={styles.launch}>
      <Text style={styles.tag}>{page==="home"?"Open workspace →":"← Home"}</Text>
    </Pressable>
    </View>
    {page==="home" && <View style={styles.row}>
      <Pressable accessibilityRole="button" hitSlop={6} onPress={()=>scroll.current?.scrollToEnd()}><Text style={styles.label}>How it works</Text></Pressable>
      <Pressable accessibilityRole="button" hitSlop={5} onPress={()=>go("research")}><Text style={styles.label}>Research</Text></Pressable>
      <Pressable accessibilityRole="button" hitSlop={5} onPress={()=>go("chat")}><Text style={styles.label}>Image chat</Text></Pressable>
      <Pressable accessibilityRole="button" hitSlop={5} onPress={()=>go("cases")}><Text style={styles.label}>Case log</Text></Pressable>
    </View>}
    {session?<Field session={session} serverVersion={serverVersion} page={page} go={go} leave={()=>{setSession(null);setError("");go("analysis");}}/>:
      page==="home"?<Home go={go}/>:page==="research"?<Research/>:<View style={styles.card}>
      <Text style={styles.kicker}>RESEARCH WORKSPACE</Text>
      <Text style={styles.heading}>Sign in</Text>
      <Text>Review aerial images and draft situation reports.</Text>
      {!preview && !process.env.EXPO_PUBLIC_FIELD_URL && <View style={styles.note}>
        <Text style={styles.label}>Backend server</Text>
        <Text style={styles.small}>Enter the HTTPS address supplied by your FloodSense administrator. This address is public app configuration.</Text>
        <TextInput accessibilityLabel="HTTPS backend URL" autoCapitalize="none" autoCorrect={false}
          keyboardType="url" textContentType="URL" style={styles.input}
          placeholder="https://your-api.example" value={serverInput} onChangeText={setServerInput}/>
        <Button title="Save server address" onPress={storeServer}/>
        {!!serverSaved && <Text accessibilityLiveRegion="polite">{serverSaved}</Text>}
      </View>}
      <Text style={styles.label}>Username</Text>
      <TextInput accessibilityLabel="Username" style={styles.input} autoCapitalize="none" autoCorrect={false} value={username} onChangeText={setName}/>
      <Text style={styles.label}>{preview?"Temporary password":"Password"}</Text>
      <TextInput accessibilityLabel="Password" autoCapitalize="none" autoCorrect={false} returnKeyType="go" style={styles.input} secureTextEntry value={password} onChangeText={setPassword} onSubmitEditing={login}/>
      <Button title="Continue →" onPress={login}/>
      {!!error && <Text accessibilityRole="alert" style={{color:"#932b20"}}>{error}</Text>}
    </View>}
    {preview && !session && !["home","research"].includes(page) && <View style={styles.note}>
      <Text style={styles.label}>Private Wi-Fi test · {base}</Text>
      <Text style={styles.muted}>Unencrypted HTTP. Use a temporary password and public photo only. GPS is off. Test coordinates are 0, 0. Server history expires when stopped.</Text>
    </View>}
    {page==="research" && <Button title="Open workspace   →" onPress={()=>go("analysis")}/>}
  </ScrollView>;
}
const styles=StyleSheet.create({
  row:{flexDirection:"row",justifyContent:"space-between",alignItems:"center",gap:10,flexWrap:"wrap"},
  grid:{flexDirection:"row",flexWrap:"wrap",gap:10},
  hero:{fontWeight:"800",fontSize:36,lineHeight:41,letterSpacing:-1.6},
  small:{color:palette.muted,fontSize:13,lineHeight:19},
  launch:{backgroundColor:palette.forest,borderRadius:9,padding:11},
  tag:{color:"#e3f4e9",fontSize:11,lineHeight:17,fontWeight:"700"},
  demo:{backgroundColor:palette.forest,borderRadius:18,padding:12,gap:12},
  crop:{position:"absolute",height:"100%",aspectRatio:4/3,alignSelf:"center"},
  caption:{position:"absolute",bottom:7,left:6,color:"white",fontWeight:"700",fontSize:11,lineHeight:16,padding:5,borderRadius:5,overflow:"hidden",backgroundColor:"#103e2dd9"},
  drop:{backgroundColor:palette.paper,borderRadius:12,padding:18,borderWidth:1,borderStyle:"dashed",borderColor:palette.leaf,alignItems:"center",gap:4},
  tabs:{flexDirection:"row",backgroundColor:palette.mint,padding:4,borderRadius:12},
  tab:{flex:1,minHeight:48,alignItems:"center",justifyContent:"center",borderRadius:9},
  active:{backgroundColor:palette.forest},
  screen:{width:"100%",maxWidth:720,alignSelf:"center",paddingTop:Platform.OS==="android"?(StatusBar.currentHeight??32)+16:68,paddingBottom:64,gap:16,backgroundColor:palette.paper,flexGrow:1},
  brand:{flexDirection:"row",gap:10,alignItems:"center"},
  mark:{backgroundColor:palette.forest,width:33,height:33,borderRadius:13,justifyContent:"center",alignItems:"center"},
  wave:{fontSize:30,lineHeight:35,color:"#a7edc3",fontWeight:"800"},
  title:{fontSize:21,lineHeight:28,fontWeight:"800",letterSpacing:-1.2},
  body:{fontSize:16,lineHeight:23,color:palette.ink},
  muted:{fontSize:14,lineHeight:20,color:palette.muted},
  kicker:{color:palette.leaf,fontWeight:"800",letterSpacing:1.5,fontSize:11,lineHeight:16},
  heading:{fontSize:28,lineHeight:33,letterSpacing:-1.1,fontWeight:"800"},
  label:{fontSize:14,fontWeight:"700",lineHeight:20},
  button:{padding:13,minHeight:50,justifyContent:"center",alignItems:"center",backgroundColor:palette.forest,borderRadius:10},
  quiet:{backgroundColor:"white",borderWidth:1,borderColor:"#bfd5c6"},
  input:{backgroundColor:"white",color:palette.ink,borderWidth:1,borderColor:"#bfd5c6",borderRadius:10,padding:13,fontSize:16},
  card:{backgroundColor:"white",padding:18,gap:12,borderRadius:19,borderWidth:1,borderColor:palette.line},
  note:{backgroundColor:palette.mint,borderRadius:14,padding:14,gap:6},
  frame:{backgroundColor:palette.forest,padding:9,borderRadius:16},
  legend:{flexDirection:"row",flexWrap:"wrap",gap:10},
  citation:{fontSize:14,lineHeight:21,backgroundColor:palette.mint,padding:12,borderRadius:10,overflow:"hidden"}
});
