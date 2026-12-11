"use strict";
const $ = id => document.getElementById(id);
const DAY_COLORS = ["#002FA7","#E4572E","#1B998B","#7B2D8B","#C49002","#2E6F4E","#B23A48"];
let lang = localStorage.getItem("lang") || "zh";
let plan = null, selectedTheme = null;
const interests = new Set();

const I18N = {
  zh:{title:"广州智能旅游路线推荐",subtitle:"大模型 × 高德/百度双地图 · Agent 原生",themes:"主题路线（一键套用）",
    query:"说说你的需求",days:"天数",budget:"预算（元）",rhythm:"节奏",transport:"交通",date:"出发日期",
    basemap:"地图底图",interests:"兴趣",accessible:"无障碍",stroller:"推车友好",pet:"宠物友好",cross:"双源验证",
    plan:"生成行程",share:"分享链接",png:"导出图片卡",md:"导出 Markdown",json:"导出 JSON",save:"保存对比",
    footer:"演示模式使用内置数据集；配置高德/百度 Key 后自动切换真实数据。百度底图为坐标转换近似对齐。",
    demo:"演示模式",live:"真实数据",planning:"规划中…",copied:"分享链接已复制",saved:"已保存到对比",day:"第",daySuffix:"天"},
  en:{title:"Guangzhou Smart Travel Planner",subtitle:"LLM × Amap/Baidu dual maps · Agent-native",themes:"Theme Routes",
    query:"Describe your trip",days:"Days",budget:"Budget (CNY)",rhythm:"Pace",transport:"Transport",date:"Date",
    basemap:"Basemap",interests:"Interests",accessible:"Accessible",stroller:"Stroller-friendly",pet:"Pet-friendly",
    cross:"Cross-validate",plan:"Plan Trip",share:"Share Link",png:"Export PNG Card",md:"Export Markdown",
    json:"Export JSON",save:"Save to Compare",
    footer:"Demo mode uses the built-in dataset; add Amap/Baidu keys for live data. Baidu basemap is approximate alignment.",
    demo:"Demo Mode",live:"Live Data",planning:"Planning…",copied:"Share link copied",saved:"Saved for comparison",
    day:"Day ",daySuffix:""}
};
function t(k){return I18N[lang][k]||k}
function applyLang(){
  document.querySelectorAll("[data-i18n]").forEach(el=>el.textContent=t(el.dataset.i18n));
  $("langBtn").textContent = lang==="zh"?"EN":"中文";
  localStorage.setItem("lang",lang);
  if(plan) renderPlan();
}
$("langBtn").onclick=()=>{lang=lang==="zh"?"en":"zh";applyLang()};

/* ---- 坐标转换：内部 GCJ-02 → 底图坐标系 ---- */
function gcjToBd(lat,lng){const x=Math.hypot(lng,lat)+0.00002*Math.sin(lat*Math.PI*3000/180);
  const th=Math.atan2(lat,lng)+0.000003*Math.cos(lng*Math.PI*3000/180);
  return [x*Math.sin(th)+0.006, x*Math.cos(th)+0.0065]}
function gcjToWgs(lat,lng){ // 近似反解（演示级精度）
  const dLat=lat-0.0028*Math.sin((lng-113.3)*2), dLng=lng-0.0055*Math.cos((lat-23.1)*2);
  return [dLat,dLng]}
function forBasemap(lat,lng){
  const b=$("basemap").value;
  if(b==="baidu")return gcjToBd(lat,lng);
  if(b==="osm")return gcjToWgs(lat,lng);
  return [lat,lng]; // 高德 GCJ-02 直通
}

/* ---- 地图 ---- */
const map=L.map("map").setView([23.125,113.28],12);
const TILES={
  osm:["https://tile.openstreetmap.org/{z}/{x}/{y}.png","© OpenStreetMap"],
  amap:["https://webrd01.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=8&x={x}&y={y}&z={z}","© 高德地图"],
  baidu:["https://online1.map.bdimg.com/tile/?qt=tile&x={x}&y={y}&z={z}&styles=pl&scaler=1","© 百度地图（近似对齐）"]
};
let tileLayer=null, overlays=[];
function setBasemap(){
  const [url,attr]=TILES[$("basemap").value];
  if(tileLayer)map.removeLayer(tileLayer);
  tileLayer=L.tileLayer(url,{attribution:attr,maxZoom:18}).addTo(map);
  if(plan)drawPlan();
}
$("basemap").onchange=setBasemap;

function drawPlan(){
  overlays.forEach(o=>map.removeLayer(o));overlays=[];
  const bounds=[];
  plan.days.forEach((d,i)=>{
    const color=DAY_COLORS[i%DAY_COLORS.length];
    const pts=d.polyline.map(([lat,lng])=>forBasemap(lat,lng));
    overlays.push(L.polyline(pts,{color,weight:4,opacity:.85}).addTo(map));
    d.pois.forEach((p,j)=>{
      const [lat,lng]=forBasemap(p.lat,p.lng);bounds.push([lat,lng]);
      const name=lang==="en"?(p.name_en||p.name):p.name;
      overlays.push(L.circleMarker([lat,lng],{radius:9,color:"#fff",weight:2,fillColor:color,fillOpacity:1})
        .addTo(map).bindPopup(`<b>${d.day}-${j+1} ${name}</b><br>★${p.rating} · ${p.metro||""}<br>${p.description}`));
    });
  });
  if(bounds.length)map.fitBounds(bounds,{padding:[30,30]});
}

/* ---- 收藏 / 保存对比（localStorage） ---- */
const favs=new Set(JSON.parse(localStorage.getItem("favs")||"[]"));
function toggleFav(id){favs.has(id)?favs.delete(id):favs.add(id);
  localStorage.setItem("favs",JSON.stringify([...favs]));renderPlan();renderFavs()}
function renderFavs(){
  $("favBox").innerHTML=favs.size?`<div class="card">♥ ${[...favs].join("、")}</div>`:"";
}
function renderCompare(){
  const saved=JSON.parse(localStorage.getItem("savedPlans")||"[]");
  if(!saved.length){$("compareBox").innerHTML="";return}
  $("compareBox").innerHTML=`<div class="card"><table><tr><th>#</th><th>¥</th><th>POI</th><th>km</th></tr>${
    saved.map((s,i)=>`<tr><td>${i+1}</td><td>${s.total}</td><td>${s.pois}</td><td>${s.km}</td></tr>`).join("")}</table></div>`;
}

/* ---- 渲染行程 ---- */
function renderPlan(){
  if(!plan)return;
  $("resultMeta").hidden=false;
  const w=plan.weather;
  $("weatherBox").innerHTML=`🌤 ${w.condition} ${w.temp_low}~${w.temp_high}℃ ${w.wind}<br>${w.tip}`+
    (plan.events?.length?`<br>🎉 ${plan.events.join("；")}`:"")+
    (plan.notes?.length?`<br><span class="warn">${plan.notes.join("；")}</span>`:"");
  $("narrativeBox").textContent=plan.narrative;
  const b=plan.budget;
  $("budgetBox").innerHTML=`💰 ¥${b.total}（门票 ¥${b.tickets} / 交通 ¥${b.transport} / 餐饮 ¥${b.meals}）`+
    (b.budget?` · 预算 ¥${b.budget} ${b.within_budget?"✅":"⚠️超支"}`:"");
  $("timeline").innerHTML=plan.days.map((d,i)=>`
    <div class="day"><h3><span class="day-dot" style="background:${DAY_COLORS[i%7]}"></span>
    ${t("day")}${d.day}${t("daySuffix")} · ${d.theme}（${d.distance_km} km · ¥${d.cost}）</h3>
    ${d.timeline.map(it=>`<div class="titem"><div class="time">${it.start}–${it.end}</div>
      <div><b>${it.title}</b> ${it.crowd?`<span class="crowd ${it.crowd}">${it.crowd}</span>`:""}
      ${it.poi_id?`<button class="fav ${favs.has(it.poi_id)?"on":""}" onclick="toggleFav('${it.poi_id}')">♥</button>`:""}
      <div class="detail">${it.detail}${it.cost?` · ¥${it.cost}`:""}</div>
      ${it.warning?`<div class="warn">⚠️ ${it.warning}</div>`:""}</div></div>`).join("")}
    </div>`).join("");
  drawPlan();renderFavs();renderCompare();
  localStorage.setItem("lastPlan",JSON.stringify(plan)); // PWA 离线可看
}

/* ---- 生成 ---- */
async function doPlan(extra={}){
  $("planBtn").textContent=t("planning");$("planBtn").disabled=true;
  const body={query:$("query").value,days:+$("days").value||null,
    budget:+$("budget").value||null,interests:[...interests],
    rhythm:$("rhythm").value,transport:$("transport").value,
    theme_id:selectedTheme,travel_date:$("travelDate").value||null,
    accessible_only:$("accessibleOnly").checked,stroller_only:$("strollerOnly").checked,
    pet_only:$("petOnly").checked,cross_validate:$("crossValidate").checked,...extra};
  try{
    const r=await fetch("/api/plan",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify(body)});
    plan=await r.json();renderPlan();
  }finally{$("planBtn").textContent=t("plan");$("planBtn").disabled=false}
}
$("planBtn").onclick=()=>doPlan();

/* ---- 导出 / 分享 ---- */
function download(name,content,type="text/plain"){
  const a=document.createElement("a");
  a.href=URL.createObjectURL(new Blob([content],{type}));a.download=name;a.click();
}
$("mdBtn").onclick=()=>{if(!plan)return;
  let md=`# 广州行程\n\n${plan.narrative}\n`;
  plan.days.forEach(d=>{md+=`\n## 第${d.day}天 ${d.theme}\n`+
    d.timeline.map(i=>`- ${i.start}–${i.end} **${i.title}** ${i.detail}`).join("\n")+"\n"});
  md+=`\n**合计 ¥${plan.budget.total}**\n`;download("guangzhou-trip.md",md)};
$("jsonBtn").onclick=()=>plan&&download("guangzhou-trip.json",JSON.stringify(plan,null,2),"application/json");
$("shareBtn").onclick=async()=>{if(!plan)return;
  const code=btoa(unescape(encodeURIComponent(JSON.stringify(plan.preferences))))
    .replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,"");
  const url=`${location.origin}${location.pathname}?share=${code}`;
  await navigator.clipboard.writeText(url);alert(t("copied")+": "+url)};
$("saveBtn").onclick=()=>{if(!plan)return;
  const saved=JSON.parse(localStorage.getItem("savedPlans")||"[]");
  saved.push({total:plan.budget.total,pois:plan.days.reduce((s,d)=>s+d.pois.length,0),
    km:plan.days.reduce((s,d)=>s+d.distance_km,0).toFixed(1)});
  localStorage.setItem("savedPlans",JSON.stringify(saved));renderCompare();alert(t("saved"))};
$("pngBtn").onclick=()=>{if(!plan)return; // Canvas 行程卡
  const c=document.createElement("canvas");c.width=900;
  const lines=[];plan.days.forEach(d=>{lines.push(`第${d.day}天 ${d.theme}`);
    d.pois.forEach(p=>lines.push(`  · ${p.name} ★${p.rating}`))});
  c.height=180+lines.length*34;
  const x=c.getContext("2d");x.fillStyle="#F7F3EA";x.fillRect(0,0,c.width,c.height);
  x.fillStyle="#002FA7";x.fillRect(0,0,c.width,110);
  x.fillStyle="#fff";x.font="bold 38px sans-serif";x.fillText("广州智能旅游行程",40,58);
  x.font="22px sans-serif";x.fillText(`合计 ¥${plan.budget.total} · ${plan.weather.condition} ${plan.weather.temp_low}~${plan.weather.temp_high}℃`,40,92);
  x.fillStyle="#1C2333";x.font="24px sans-serif";
  lines.forEach((s,i)=>x.fillText(s,40,160+i*34));
  const a=document.createElement("a");a.href=c.toDataURL("image/png");
  a.download="guangzhou-trip-card.png";a.click()};

/* ---- 初始化 ---- */
async function init(){
  applyLang();setBasemap();
  const h=await (await fetch("/api/health")).json();
  $("modeBadge").textContent=(h.mode==="demo"?t("demo"):t("live"))+` · ${h.provider}`;
  const themes=(await (await fetch("/api/themes")).json()).themes;
  $("themeGrid").innerHTML=themes.map(th=>
    `<button class="chip" data-theme="${th.id}" title="${th.description}">${lang==="en"?th.name_en:th.name}</button>`).join("");
  document.querySelectorAll("[data-theme]").forEach(b=>b.onclick=()=>{
    selectedTheme=b.dataset.theme;
    document.querySelectorAll("[data-theme]").forEach(x=>x.classList.toggle("on",x===b));
    doPlan()});
  const pois=await (await fetch("/api/pois?limit=1")).json();
  $("interestChips").innerHTML=pois.interests.map(i=>`<button class="chip" data-int="${i}">${i}</button>`).join("");
  document.querySelectorAll("[data-int]").forEach(b=>b.onclick=()=>{
    interests.has(b.dataset.int)?interests.delete(b.dataset.int):interests.add(b.dataset.int);
    b.classList.toggle("on")});
  const share=new URLSearchParams(location.search).get("share");
  if(share){ // 分享链接还原偏好并生成
    const prefs=JSON.parse(decodeURIComponent(escape(atob(share.replace(/-/g,"+").replace(/_/g,"/")))));
    $("days").value=prefs.days;if(prefs.budget)$("budget").value=prefs.budget;
    prefs.interests.forEach(i=>interests.add(i));
    doPlan({days:prefs.days,budget:prefs.budget,interests:prefs.interests,
            rhythm:prefs.rhythm,transport:prefs.transport});
  }else{
    const last=localStorage.getItem("lastPlan");
    if(last){plan=JSON.parse(last);renderPlan()} // 离线/回访恢复
    else doPlan();
  }
  if("serviceWorker" in navigator)navigator.serviceWorker.register("/static/sw.js");
}
init();
