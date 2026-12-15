"use strict";

// Layout and output language are independent of chrome and stored with the draft.
// The geometry supplied by the editor always uses canonical text for fixed cells.
let drawingConfig, drawingLayouts, uiCode, drawingPanel;
const drawingLanguages = {ru:"Русский",en:"English",de:"Deutsch",es:"Español",fr:"Français",
  pt:"Português",zh:"简体中文",hi:"हिन्दी",ar:"العربية",bn:"বাংলা",ur:"اردو"};
const builtInRoles = ["Разработал","Проверил","Нач. отд.","","Н. контр.","ГИП"];
const internationalRoles = ["Разработал","Проверил","Утвердил","","",""];
const drawingTerm = (s,lang=draft.drawing_locale) =>
  drawingConfig?.terms[lang] && Object.hasOwn(drawingConfig.terms[lang], s) ? drawingConfig.terms[lang][s] : s;
const drawingLayout = () => drawingLayouts?.[draft.form] || state;
const drawingWidth = () => drawingLayout().widths.reduce((sum,n)=>sum+n,0);
const drawingPrefix = c => c.prefix ? drawingTerm(c.prefix.trim())+" " : "";
const fixedDrawingText = c => c.language ? draft.drawing_locale.toUpperCase() : drawingTerm(c.text);
// Technical lettering is chosen for the drawing, independently from the controls.
function drawingFont(text="") {
  const language=draft.drawing_locale, profile=draft.drawing_profile;
  let family;
  if(/[\u3400-\u9fff\uf900-\ufaff]/u.test(text))family="FangSong";
  else if(/[\u0900-\u09ff]/u.test(text))family="Nirmala UI";
  else if(/[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff]/u.test(text))family="Arial";
  else if(/[\u0400-\u052f]/u.test(text))family="GOST 2.304 type A";
  else if(profile==="cn"&&/[^\x00-\x7f]/u.test(text))family="ISOCPEUR";
  else if(profile==="us"&&/[^\x00-\x7f]/u.test(text))family="Arial";
  else family=({zh:"FangSong",hi:"Nirmala UI",bn:"Nirmala UI",ur:"Arial",ar:"Arial"})[language]
    || ({iso:"ISOCPEUR",br:"ISOCPEUR",us:"RomanS",cn:"FangSong"})[profile] || "GOST 2.304 type A";
  return '"'+family+'", '+(family==="FangSong"?'"SimHei", ':"")+'Arial, sans-serif';
}
const autoFamily = lang => lang==="ru" ? "ru" : lang==="zh" ? "cn" : "iso";
function drawingMargins(width,height) {
  const edge = Math.min(width,height);
  if(draft.standard==="gost") return landscapeA4(width,height) ? [5,5,20,.5] : [20,5,5,.5];
  if(draft.drawing_profile==="cn") return edge>=419.95 ? [25,10,10,.7] : [25,5,5,.7];
  if(draft.drawing_profile==="us") return [12.7,12.7,12.7,.7];
  if(draft.drawing_profile==="ru") return [20,5,5,.35];
  return [20,10,10,draft.drawing_profile==="br" && edge>=593.95 ? 1 : .7];
}
function translateRoles(before,after,oldForm) {
  const known = [...new Set([...builtInRoles,...internationalRoles,...positionSets.flatMap(s=>s[1]),
    "Гл. констр.","Рецензент","Руководитель","Куратор"])];
  const source = oldForm>=7 ? internationalRoles : builtInRoles;
  const clean = draft.people.every((r,i)=>!r.name && !r.date && !r.signature && r.role===drawingTerm(source[i],before));
  const target = draft.form>=7 ? internationalRoles : builtInRoles;
  draft.people.forEach((row,i)=>{
    const original = known.find(k=>drawingTerm(k,before)===row.role);
    if(clean) row.role=drawingTerm(target[i],after);
    else if(original) row.role=drawingTerm(original,after);
  });
}
function useFamily(family, force=false) {
  if(!force && draft.drawing_profile===family) return;
  const previous = draft.drawing_profile;
  draft.drawing_profile=family;
  draft.form=family==="ru" ? (draft.form<7 ? draft.form : 3) : family==="cn" ? 8 : 7;
  if(draft.standard!=="manual") {
    draft.standard=family==="ru"?"gost":family==="us"?"ansi":"iso";
    if(previous!==family) draft.multiple=1;
    if(!Object.hasOwn(state.papers[draft.standard],draft.format))
      draft.format=family==="us"?"ANSI B":"A3";
  }
  draft.bottom_margin=family==="ru" ? 5 : family==="cn" && ["A4","A3"].includes(draft.format) ? 5 : 10;
}
function applyDrawingSettings() {
  const before=JSON.stringify(draft);
  const oldLang=draft.drawing_locale, oldForm=draft.form;
  const locale=draft.drawing_language==="auto" ? uiCode : draft.drawing_language;
  const family=draft.drawing_region==="auto" ? autoFamily(uiCode) : drawingConfig.regions[draft.drawing_region];
  useFamily(family);
  draft.drawing_locale=locale;
  translateRoles(oldLang,locale,oldForm);
  return before!==JSON.stringify(draft);
}
function profileTitle(region) {
  const names={ru:uiCode==="ru"?"СПДС":"SPDS",iso:"ISO 5457 / 7200",cn:"GB/T 14689",br:"NBR 16752",us:"ANSI A-E"};
  if(region==="auto") return drawingTerm("По умолчанию",uiCode)+" · "+names[autoFamily(uiCode)];
  if(region==="iso") return drawingTerm("Международный",uiCode)+" · "+names.iso;
  let country=region.toUpperCase();
  try {country=new Intl.DisplayNames([uiCode],{type:"region"}).of(country);}catch{}
  return country+" · "+(names[region] || "ISO");
}
function refreshDrawingControls() {
  if(!drawingPanel)return;
  const profile=byId("drawing-profile"), lang=byId("drawing-language");
  const auto=drawingTerm("По языку интерфейса",uiCode);
  profile.labels[0].textContent=drawingTerm("Стандарт чертежа",uiCode);
  lang.labels[0].textContent=drawingTerm("Язык чертежа",uiCode);
  profile.replaceChildren(...["auto",...Object.keys(drawingConfig.regions)].map(k=>new Option(profileTitle(k),k)));
  profile.value=draft.drawing_region;
  lang.replaceChildren(new Option(auto+" · "+uiCode.toUpperCase(),"auto"),
    ...Object.entries(drawingLanguages).map(([k,v])=>{
      try { v=new Intl.DisplayNames([uiCode],{type:"language"}).of(k); } catch{}
      return new Option(v,k);
    }));
  lang.value=draft.drawing_language;
  profile.title=profile.selectedOptions[0].text;
  lang.title=lang.selectedOptions[0].text;
  byId("form").value=String(draft.form);
  if(dialogContent!=="stamp") paperControls();
}
function updateDrawingControls() {
  const didChange=applyDrawingSettings();
  refreshDrawingControls();
  formControls();
  if(didChange)changed();
  else scheduleDraw();
}
function initDrawing() {
  drawingConfig=state.drawing;
  drawingLayouts=state.geometries;
  uiCode=window.studioLanguage.code || drawingConfig.ui || "ru";
  return applyDrawingSettings();
}
function mountDrawingControls() {
  if(!draft || !drawingConfig)return;
  if(!drawingPanel) {
    drawingPanel=document.createElement("div");
    drawingPanel.className="drawing-settings";
    drawingPanel.setAttribute("translate","no");
    for(const key of ["profile","language"]) {
      const label=document.createElement("label"), select=document.createElement("select");
      select.id="drawing-"+key;
      label.htmlFor=select.id;
      drawingPanel.append(label,select);
      select.onchange=()=>{
        if(key==="profile"){
          const old=draft.form;
          draft.drawing_region=select.value;
          useFamily(select.value==="auto"?autoFamily(uiCode):drawingConfig.regions[select.value],true);
          translateRoles(draft.drawing_locale,draft.drawing_locale,old);
        }else draft.drawing_language=select.value;
        applyDrawingSettings();
        refreshDrawingControls();
        formControls();
        configuredPreview=true;
        changed();
      };
    }
    document.addEventListener("studio-language",event=>{
      if(uiCode===event.detail.code)return;
      uiCode=event.detail.code;
      if(!busy && !readingStamp && !window.hybridSheetsBusy?.()) updateDrawingControls();
    });
  }
  const nav=document.querySelector("#hybrid .hy-nav");
  if(nav)nav.after(drawingPanel);
  else document.querySelector(".preview-card").before(drawingPanel);
  refreshDrawingControls();
}
