"use strict";

const localKey=document.querySelector('meta[name="local-token"]').content;
let canceling=false;

async function api(path, body) {
  if(path==="/api/network/solve")body={...body,recover:true};
  const options={headers:{"X-Local-Token":localKey}};
  if(body!==undefined && window.studioNano?.ticket)options.headers["X-Cad-Selection"]=window.studioNano.ticket;
  if(body!==undefined){
    options.method="POST";
    options.headers["Content-Type"]="application/json";
    options.body=JSON.stringify(body);
  }
  let response;
  try { response=await fetch(path,options); }
  catch { throw Error("Открой окно «Вентиляция» заново."); }
  const data=await response.json();
  if(!response.ok)throw Object.assign(Error(data.error||"Не удалось выполнить действие."),{code:data.code});
  if(path==="/api/network/open")window.studioNano?.bind(data,options.headers["X-Cad-Selection"]);
  return data;
}

async function cancelCadCommand(){
  if(canceling)return;
  canceling=true;
  try{
    const current=await api("/api/cad");
    const result=await api("/api/cad/cancel",{document:current.document});
    notifyTool(result.cancelled?"Команда отменена.":"В AutoCAD нет активной команды.");
  }catch(e){notifyTool(e.message,true);}
  finally{canceling=false;}
}

function notifyTool(message,error){
  if(window.checkStatus)window.checkStatus(message,error);
  else if(window.roomStatus)window.roomStatus(message,error);
  else window.ductTools?.status(message,error);
}
const params=new URLSearchParams(location.search);
document.body.classList.toggle("cad-utility-host",params.get("host")==="1");
const utilityHost=params.get("host")==="1" ? window.chrome?.webview : null;
if(utilityHost){
  if(window.ductTools || window.openNetwork){
    utilityHost.addEventListener("message",async({data})=>{
      if(data?.action!=="prepare-tool-change")return;
      const ready=!window.studioNano?.busy && (window.openNetwork ? await window.networkCanClose() : await window.ductTools.prepareClose());
      utilityHost.postMessage({action:ready?"tool-change-ready":"tool-change-blocked",request:data.request});
    });
    utilityHost.postMessage({action:"tool-bridge-ready"});
  }
  window.openOwnedCheck=()=>utilityHost.postMessage({action:"open-tool",tool:"check"});
  window.openOwnedRoom=()=>utilityHost.postMessage({action:"open-tool",tool:"room"});
  window.closeUtility=()=>utilityHost.postMessage({action:"close-tool"});
}else{
  window.closeUtility=()=>window.close();
}
async function bootUtility(){
  // Captions in SVGs, read-only values and input defaults are built once.
  // Load the locale before drawing them. The generic DOM observer skips these fields.
  await window.studioLanguage?.initialized;
  if(window.openRoomArea){window.openRoomArea();return;}
  if(window.openVentCheck){await window.openVentCheck();return;}
  const tool=params.get("tool")||"node";
  const ticket=params.get("ticket");
  const source=ticket?await api("/api/window/source",{ticket}):{};
  if(window.openNetwork){
    const opening=window.openNetwork(source);
    const tools=document.querySelector("#network-root .net-head .net-tools");
    if(tools)window.studioNano?.mount(tools);
    await opening;
    return;
  }
  const start=()=>window.ductTools.open(tool,source);
  document.getElementById("open-vent").onclick=start;
  start();
}
void bootUtility().catch(e=>{document.body.textContent=e.message;});
const pulse=()=>api("/api/pulse").catch(e=>notifyTool(e.message,true));
pulse();
setInterval(pulse,25000);
document.addEventListener("visibilitychange",()=>{if(!document.hidden)pulse();});
