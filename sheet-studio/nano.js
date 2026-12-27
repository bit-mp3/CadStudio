"use strict";

// Each window can pin one selection. Only an opaque, temporary ticket leaves the service.
window.studioNano=(()=>{
  const tools=new Set(document.querySelector('meta[name="nano-tools"]').content.split(" "));
  const bars=new Set();
  const notify=()=>window.dispatchEvent(new Event("cad-selection-change"));
  const bound=new WeakMap();
  let active=null,busy=false;
  function paint(message="",error=false){
    for(const entry of bars){
      const {panel,pick,clear,note}=entry;
      if(!panel.isConnected){bars.delete(entry);continue;}
      pick.textContent=busy?"Завершите выбор в nanoCAD":active?"Выбрано объектов: "+active.count:"Выбрать в nanoCAD";
      pick.disabled=busy;
      clear.hidden=!active;
      clear.disabled=busy;
      note.hidden=!message;
      note.classList.toggle("nano-error",error);
      note.textContent=message;
    }
  }
  async function choose(after){
    if(busy)return;
    busy=true;
    notify();
    paint("Укажите объекты в чертеже и нажмите Enter. Для отмены нажмите Esc.");
    try{
      const current=await api("/api/cad");
      const data=await api("/api/nano/select",{document:current.document});
      if(!data.ticket||!(data.count>0))throw Error("Повторите выбор в nanoCAD.");
      active=data;
      busy=false;
      paint();
      notify();
      if(after)after();
    }catch(error){busy=false;notify();paint(error.message,true);}
  }
  function mount(anchor,after=null){
    if(!anchor||anchor.querySelector(".nano-pick"))return;
    const panel=document.createElement("div");
    panel.className="nano-pick";
    const pick=document.createElement("button"),clear=document.createElement("button");
    pick.type=clear.type="button";
    clear.textContent="×";
    clear.className="nano-clear";
    clear.title="Снять закреплённое выделение";
    clear.setAttribute("aria-label",clear.title);
    pick.title="Выбрать в nanoCAD";
    const note=document.createElement("span");
    note.className="nano-note";
    note.setAttribute("role","status");
    pick.onclick=()=>choose(after);
    clear.onclick=()=>{active=null;paint();notify();pick.focus();};
    panel.append(pick,clear,note);
    anchor.prepend(panel);
    bars.add({panel,pick,clear,note});
    paint();
  }
  function bind(session,ticket){
    if(session.bound)bound.set(session,ticket);
    paint();
  }
  function stale(session){
    if(busy)return true;
    if(!session?.bound||bound.get(session)===active?.ticket)return false;
    paint("Выделение изменилось. Нажмите «Считать DWG» перед вставкой.",true);
    return true;
  }
  return {mount,bind,stale,tools,get ticket(){return active?.ticket;},get busy(){return busy;}};
})();
