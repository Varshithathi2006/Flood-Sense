// Accept only the already-authorized native packager socket passed by the launcher.
// No debugger, remote commands, filesystem operations or additional listening port.
const {Socket} = require("node:net");
const {Server} = require("ws");
const socket = new Socket({fd:Number(process.argv[2]),readable:true,writable:true});
const headers = JSON.parse(process.argv[3]);
const server = new Server({noServer:true, maxPayload:65536, perMessageDeflate:false});
server.handleUpgrade({method:"GET",url:"/message",headers},socket,Buffer.alloc(0),ws=>{
  process.stdout.write("Packager WebSocket connected (101)\n");
  ws.on("error",()=>ws.terminate());
  // ws handles ping/pong and close frames. Static bundles have no hot reload.
  let alive = true;
  ws.on("pong",()=>{alive=true;});
  const timer = setInterval(()=>{
    if(!alive) return ws.terminate();
    alive=false;
    if(ws.readyState===1) ws.ping();
  },30000);
  ws.on("close",()=>clearInterval(timer));
});
