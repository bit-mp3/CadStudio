"use strict";

// Translate presentation strings only. Keep command IDs, selected option values,
// sheet contents, drawing geometry, block and layer names in the source language.
window.studioLanguage = (() => {
  const locales = {
    ru:"Русский", en:"English", de:"Deutsch", es:"Español", fr:"Français",
    pt:"Português", zh:"简体中文", hi:"हिन्दी", ar:"العربية", bn:"বাংলা", ur:"اردو"
  };
  const rtl = code => code === "ar" || code === "ur";
  const attributes = ["aria-label","aria-description","aria-valuetext","title","placeholder","alt"];
  const protectedContent = [
    "script","style","textarea","datalist","[contenteditable]","[translate=no]",
    "#hy-grid","#hy-drawing","#hs-drawing","#hs-list label","#book-rows","#book-drawing",
    "#operation-drawing","#sheet-preview","#drawing","#room-drawing","#review-document",
    "#review-list small","#review-walls option:not([value=''])",
    "#vent-block option:not([value=''])","#vent-end-block option:not([value=''])",
    ".hyt-chip[data-personal]","option[data-personal]","#signature-presets option[data-personal]"
  ].join(",");
  const catalogue = new WeakMap();
  let ready;
  const initialized=new Promise(resolve=>{ready=resolve;});
  const hostKey = document.querySelector('meta[name="local-token"]').content;
  let language = "", labels = {}, templates = [], picker, trigger, saving=false, sequence=0;
  let syncChannel;
  const normalize = value => value.trim().replace(/\s+/g," ");
  const own = (map, key) => Object.prototype.hasOwnProperty.call(map,key);
  const marker = /\{(\d+)\}/g;

  // Match a bounded set of literal fragments. Avoid generating regular expressions
  // from translation files or from the name of a user's drawing.
  function compile(table) {
    return Object.keys(table).filter(k => k.includes("{0}")).map(key => {
      const parts = key.split(marker);
      return {key, parts, weight: key.replace(marker,"").length};
    }).sort((a,b) => b.weight-a.weight);
  }
  function translate(source, air=false, depth=0) {
    if (!language || language==="ru" || !source || !/[А-Яа-яЁё№]/.test(source)) return source;
    const key=normalize(source);
    if (!key || key.length>1600) return source;
    if (air && own(labels,"air/"+key)) return labels["air/"+key];
    if (own(labels,key)) return labels[key];
    if (depth>=2) return source;
    for (const {key:pattern,parts} of templates) {
      if (!key.startsWith(parts[0]) || !key.endsWith(parts.at(-1))) continue;
      let start=parts[0].length, valid=true;
      const args=[];
      for(let i=1;i<parts.length;i+=2) {
        const end = i+2===parts.length ? key.length-parts[i+1].length : key.indexOf(parts[i+1],start+1);
        if(end<=start){valid=false;break;}
        args[+parts[i]]=key.slice(start,end);
        start=end+parts[i+1].length;
      }
      if(valid) return labels[pattern].replace(marker, (m,n) => {
        if(args[n]===undefined) return m;
        const drawingName=(n==="1" && pattern.startsWith("Выход {0} · {1}")) ||
          /слое \{\d\}|лист \{0\}$/i.test(pattern);
        return drawingName ? args[n] : translate(args[n],air,depth+1);
      });
    }
    const chunks=source.split(/( · |\n| \| | \/ )/);
    if(chunks.length>1) return chunks.map((c,i)=>i%2 ? c : translate(c,air,depth+1)).join("");
    return source;
  }
  function present(node, attr, rendered, air) {
    const cache=catalogue.get(node);
    const prev=cache?.[attr];
    const raw=prev && prev.rendered===rendered ? prev.raw : rendered;
    if(!raw || !/[А-Яа-яЁё№]/.test(raw)) return;
    let text=translate(raw,air);
    if(window.studioNano && raw.includes("AutoCAD") && (attr || /^(Команды|Объекты|Передаём|Открой|Ждём|AutoCAD|Укажи|Вставка|В AutoCAD|Выдел|Выбери|Считай|Проверь|Снять|Дождис)/.test(raw.trim()))){
      text=text.replaceAll("AutoCAD","nanoCAD");
    }
    const next=text===raw ? raw : raw.match(/^\s*/)[0]+text+raw.match(/\s*$/)[0];
    if(next===rendered) return;
    if(!cache) catalogue.set(node,{});
    catalogue.get(node)[attr]={raw,rendered:next};
    if(attr) node.setAttribute(attr,next);
    else {
      const parent=node.parentElement;
      if(parent?.tagName==="OPTION" && !parent.hasAttribute("value")) parent.value=parent.value;
      node.data=next;
    }
  }
  function render(node) {
    if(node.nodeType!==1 && node.nodeType!==3) return;
    const el=node.nodeType===3 ? node.parentElement : node;
    if(!el || !el.isConnected || el.closest(protectedContent)) return;
    const air=!!el.closest(".vent-window,#vent-panel,#room-root,#vent-detail");
    if(node.nodeType===3) present(node,"",node.data,air);
    else {
      for(const attr of attributes) if(el.hasAttribute(attr)) present(el,attr,el.getAttribute(attr),air);
      for(const child of el.childNodes) render(child);
    }
  }
  const observer=new MutationObserver(records=>{
    for(const rec of records) {
      if(rec.type==="childList") for(const child of rec.addedNodes) render(child);
      else if(rec.type==="attributes") {
        const el=rec.target;
        if(el.isConnected && !el.closest(protectedContent))
          present(el,rec.attributeName,el.getAttribute(rec.attributeName),!!el.closest(".vent-window,#vent-panel,#room-root"));
      } else render(rec.target);
    }
  });
  function original(el) {
    const child=el?.firstChild;
    const prev=child && catalogue.get(child)?.[""];
    return prev && el.textContent===prev.rendered ? prev.raw : el?.textContent;
  }
  function apply(data) {
    if(data.unchanged) return;
    const old=language;
    language=data.language;
    labels=data.messages || {};
    templates=compile(labels);
    const code=language || "ru";
    document.documentElement.lang=code;
    document.documentElement.dir=rtl(code) ? "rtl" : "ltr";
    observer.disconnect();
    if(window.studioNano || code!=="ru" || old && old!=="ru") render(document.documentElement);
    if(window.studioNano || code!=="ru") observer.observe(document.documentElement,{
      subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:attributes
    });
    if(trigger) {
      trigger.querySelector("span").textContent=code.toUpperCase();
      trigger.title=translate("Язык интерфейса")+" · "+locales[code];
      trigger.setAttribute("aria-label",trigger.title);
    }
    document.dispatchEvent(new CustomEvent("studio-language",{detail:{code}}));
  }

  async function request(code) {
    const options={headers:{"X-Local-Token":hostKey},cache:"no-store"};
    if(code) {
      options.method="POST";
      options.headers["Content-Type"]="application/json";
      options.body=JSON.stringify({language:code});
    }
    const suffix=!code && language ? "?known="+encodeURIComponent(language) : "";
    const response=await fetch("/api/language"+suffix,options);
    if(!response.ok) throw Error("language");
    const data=await response.json();
    if(data.language!=="" && !own(locales,data.language)) throw Error("language");
    return data;
  }

  function chooser() {
    if(picker.open || saving) return;
    const current=language || navigator.language?.split("-")[0];
    const initial=!language;
    const title=picker.querySelector("h2");
    title.textContent=initial ? "Выберите язык / Language" : translate("Выберите язык");
    picker.querySelector(".cs-lang-hint").textContent=initial ?
      "CadStudio" : translate("Можно изменить в палитре.");
    picker.querySelector(".cs-lang-alert").textContent="";
    for(const b of picker.querySelectorAll("[data-lang]")) {
      b.setAttribute("aria-pressed",String(b.dataset.lang===language));
      b.toggleAttribute("autofocus",b.dataset.lang===(own(locales,current)?current:"ru"));
    }
    picker.querySelector(".cs-lang-close").setAttribute("aria-label",initial?"Закрыть / Close":translate("Закрыть"));
    picker.showModal();
  }
  async function save(code) {
    if(saving) return;
    if(code===language){picker.close();return;}
    ++sequence;
    saving=true;
    picker.setAttribute("aria-busy","true");
    try {
      apply(await request(code));
      picker.close();
      syncChannel?.postMessage("refresh");
    } catch {
      picker.querySelector(".cs-lang-alert").textContent=language ?
        translate("Не удалось сохранить язык. Повторите попытку.") : "Не удалось сохранить. / Could not save. Try again.";
    } finally { saving=false; picker.removeAttribute("aria-busy"); }
  }
  async function refresh() {
    if(saving) return;
    const id=++sequence;
    try {
      const data=await request();
      if(id!==sequence || saving) return;
      if(data.language && picker.open && !language) picker.close();
      apply(data);
      if(!data.language && !picker.open && !dismissed) chooser();
    } catch {
      // Keep Russian usable when the local preference store is unavailable.
      if(!language && id===sequence) apply({language:""});
    }
  }
  let dismissed=false;
  function mount() {
    picker=document.createElement("dialog");
    picker.id="cs-languages";
    picker.setAttribute("translate","no");
    picker.setAttribute("aria-labelledby","cs-lang-title");
    picker.innerHTML='<header><div><div class="cs-lang-hint"></div><h2 id="cs-lang-title"></h2></div>'+
      '<button class="cs-lang-close" type="button">×</button></header>'+
      '<div class="cs-lang-options"></div><div class="cs-lang-alert" role="alert" aria-live="polite"></div>';
    for(const [code,name] of Object.entries(locales)){
      const button=document.createElement("button");
      button.type="button"; button.dataset.lang=code;
      const badge=document.createElement("span");
      badge.textContent=code.toUpperCase(); badge.setAttribute("aria-hidden","true"); badge.dir="ltr";
      const label=document.createElement("bdi");
      label.textContent=name; label.lang=code;
      button.append(badge,label);
      button.addEventListener("click",()=>save(code));
      picker.querySelector(".cs-lang-options").append(button);
    }
    picker.querySelector(".cs-lang-close").onclick=()=>{if(!saving) picker.close();};
    // A tool may also listen for Escape at document level. Only close this dialog.
    picker.addEventListener("keydown",event=>{
      event.stopPropagation();
      if(event.key==="Escape"){
        event.preventDefault();
        if(!saving) picker.close();
      }
    });
    picker.oncancel=event=>{if(saving) event.preventDefault();};
    picker.onclose=()=>{dismissed=true;};
    document.body.append(picker);
    trigger=document.createElement("button");
    trigger.type="button"; trigger.id="cs-language";
    trigger.setAttribute("translate","no");
    trigger.setAttribute("aria-label","Язык интерфейса / Language");
    trigger.setAttribute("aria-haspopup","dialog");
    trigger.setAttribute("aria-controls",picker.id);
    trigger.innerHTML='<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/></svg><span>RU</span>';
    trigger.onclick=chooser;
    const compact=document.body.classList.contains("compact-mode");
    const host=document.querySelector(compact ? ".compact-search-box" : ".top-tools");
    if(host) host.append(trigger);
    try {
      syncChannel=new BroadcastChannel("cadstudio.language");
      syncChannel.onmessage=()=>void refresh();
    } catch { /* Older WebViews refresh on focus. */ }
    window.addEventListener("focus",()=>void refresh());
    void refresh().finally(ready);
  }
  document.addEventListener("DOMContentLoaded",mount,{once:true});
  const terminalName=item=>item.kind==="custom"?item.name:translate(item.name);
  return {translate,terminalName,original,initialized,get code(){return language;}};
})();
