"use strict";
const byId = id => document.getElementById(id);
const form = byId("filters");
const status = byId("status");
const results = byId("results");
const money = cents => new Intl.NumberFormat("en-US", {style:"currency",currency:"USD"}).format(cents/100);
const count = n => new Intl.NumberFormat("en-US").format(n);
const percent = bps => bps === null ? "Not defined" : (bps/100).toFixed(2) + "%";
let options, currentReport, activeRequest;
function setStatus(message, error=false) {
  status.textContent = message;
  status.classList.toggle("error", error);
}
function setText(id,value){ byId(id).textContent=value; }
async function get(path, signal) {
  const res = await fetch(path,{signal,cache:"no-store"});
  const json = await res.json();
  if (!res.ok) throw Error(json.error || "Request failed");
  return json;
}
function fillOptions(data) {
  options = data;
  for (const [key, values] of Object.entries(data.dimensions)) {
    const select = form.elements.namedItem(key);
    for (const value of values) select.add(new Option(value,value));
  }
  for (const key of ["start","end"]) {
    const input=form.elements.namedItem(key);
    input.min=data.start; input.max=data.end; input.value=data[key];
  }
  byId("apply").disabled=false; byId("reset").disabled=false;
}
function populateMetrics(kpi) {
  setText("revenue",money(kpi.net_revenue_cents));
  setText("sales",count(kpi.sales_lines)+" fictional sales lines");
  setText("profit",money(kpi.gross_profit_cents));
  setText("margin","Gross margin: "+percent(kpi.gross_margin_bps));
  setText("units",count(kpi.net_units));
  setText("gross",count(kpi.gross_units)+" gross units");
  setText("returns",percent(kpi.return_rate_bps));
  setText("returned-units",count(kpi.returned_units)+" returned units");
}
function renderCategories(report) {
  const container=byId("categories"); container.replaceChildren();
  const dimension=byId("dimension").value;
  const rows=report.breakdowns[dimension].slice().sort((a,b)=>b.net_revenue_cents-a.net_revenue_cents);
  if (!rows.length) { const p=document.createElement("p"); p.textContent="No matching sales."; container.append(p); }
  for (const row of rows) {
    const group=document.createElement("div");group.className="category-row";
    const label=document.createElement("div");label.className="category-label";
    const name=document.createElement("button");name.type="button";name.className="drill";name.textContent=row.value;name.setAttribute("aria-label","Filter "+dimension+" to "+row.value);name.addEventListener("click",()=>{
      for(const [key,value] of Object.entries(report.filters))form.elements.namedItem(key).value=value??"";
      form.elements.namedItem(dimension).value=row.value;refresh();
    });
    const value=document.createElement("span");value.textContent=money(row.net_revenue_cents);
    label.append(name,value);
    const progress=document.createElement("progress");progress.max=1;
    const share=report.kpis.net_revenue_cents ? row.net_revenue_cents/report.kpis.net_revenue_cents : 0;
    progress.value=share; progress.setAttribute("aria-label",row.value+" revenue share "+(share*100).toFixed(1)+"%");
    group.append(label,progress);container.append(group);
  }
  setText("category-note", rows.length ? "Select a group to apply it as a filter." : "Change filters to explore other records.");
}
function renderTable(rows) {
  const tbody=byId("monthly");tbody.replaceChildren();
  for (const row of rows) {
    const tr=document.createElement("tr");
    for (const value of [row.month,count(row.sales_lines),count(row.net_units),money(row.net_revenue_cents),
        money(row.gross_profit_cents),percent(row.return_rate_bps),percent(row.gross_margin_bps)]) {
      const td=document.createElement("td");td.textContent=value;tr.append(td);
    }
    tbody.append(tr);
  }
}
function drawChart(){
  if(!currentReport || results.hidden)return;
  const canvas=byId("chart"), box=canvas.getBoundingClientRect(), dpr=Math.min(2,window.devicePixelRatio||1);
  if(box.width<10 || box.height<10)return;
  canvas.width=Math.round(box.width*dpr);canvas.height=Math.round(box.height*dpr);
  const ctx=canvas.getContext("2d");ctx.scale(dpr,dpr);
  const W=box.width,H=box.height, L=60,R=32,T=16,B=34,w=W-L-R,h=H-T-B;
  const rows=currentReport.monthly;
  const values=rows.flatMap(r=>[r.net_revenue_cents,r.gross_profit_cents]);
  const max=Math.max(0,...values),min=Math.min(0,...values);
  const rough=Math.max(100,(max-min)/4),unit=10**Math.floor(Math.log10(rough));
  const tick=Math.ceil(rough/unit)*unit;
  const lo=Math.floor(min/tick)*tick,hi=Math.max(tick,Math.ceil(max/tick)*tick);
  const x=i=>rows.length===1?L+w/2:L+w*i/(rows.length-1);
  const y=v=>T+h*(hi-v)/(hi-lo);
  ctx.font="11px system-ui";ctx.textBaseline="middle";ctx.fillStyle="#5b6d7e";
  const tickFormatter=new Intl.NumberFormat("en-US",{notation:"compact",style:"currency",currency:"USD",maximumFractionDigits:1});
  for(let v=lo;v<=hi;v+=tick){const yy=y(v);ctx.strokeStyle="#e4eaf0";ctx.beginPath();ctx.moveTo(L,yy);ctx.lineTo(W-R,yy);ctx.stroke();ctx.textAlign="right";ctx.fillText(tickFormatter.format(v/100),L-9,yy);}
  const stride=Math.max(1,Math.ceil(rows.length/Math.max(2,Math.floor(w/75))));
  const indices=new Set([...rows.keys()].filter(i=>i%stride===0));indices.add(rows.length-1);
  if(rows.length>1 && indices.has(rows.length-2) && stride>1)indices.delete(rows.length-2);
  for(const i of indices){ctx.textAlign="center";ctx.fillText(rows[i].month,x(i),H-14);}
  for(const [key,color] of [["net_revenue_cents","#2465b5"],["gross_profit_cents","#008575"]]){
    ctx.strokeStyle=color;ctx.fillStyle=color;ctx.lineWidth=2.5;ctx.beginPath();
    rows.forEach((r,i)=>{if(i===0)ctx.moveTo(x(i),y(r[key]));else ctx.lineTo(x(i),y(r[key]));});ctx.stroke();
    rows.forEach((r,i)=>{ctx.beginPath();ctx.arc(x(i),y(r[key]),2.6,0,2*Math.PI);ctx.fill();});
  }
}
function showReport(data){
  currentReport=data;populateMetrics(data.kpis);renderCategories(data);renderTable(data.monthly);
  setText("range",data.filters.start+" to "+data.filters.end);
  const exportQuery=new URLSearchParams(Object.entries(data.filters).filter(([,value])=>value!==null));
  byId("export").href="/api/export?"+exportQuery;
  setText("provenance","Verified synthetic source | SHA-256 "+data.source_sha256+" | Currency: USD cents | No real business or customer data.");
  results.hidden=false;drawChart();
}
async function refresh(){
  if(form.elements.start.value>form.elements.end.value){setStatus("Start date must be on or before end date.",true);return;}
  activeRequest?.abort();const controller=new AbortController();activeRequest=controller;
  results.setAttribute("aria-busy","true");setStatus("Loading selected period…");byId("apply").disabled=true;
  const query=new URLSearchParams();
  for(const [key,value] of new FormData(form))if(value)query.set(key,value);
  try{
    const data=await get("/api/report?"+query,controller.signal);
    if(activeRequest!==controller)return;
    showReport(data);setStatus("Verified dataset • "+count(data.kpis.sales_lines)+" sales lines");
  }catch(e){if(e.name!=="AbortError" && activeRequest===controller){results.hidden=true;setStatus("Unable to load analytics: "+e.message,true);}}
  finally{if(activeRequest===controller){byId("apply").disabled=false;results.setAttribute("aria-busy","false");}}
}
byId("dimension").addEventListener("change",()=>{if(currentReport)renderCategories(currentReport);});
form.addEventListener("submit",e=>{e.preventDefault();refresh();});
byId("reset").addEventListener("click",()=>{HTMLFormElement.prototype.reset.call(form);byId("dimension").value="category";form.elements.start.value=options.start;form.elements.end.value=options.end;refresh();});
new ResizeObserver(drawChart).observe(byId("chart"));
(async()=>{try{fillOptions(await get("/api/options"));await refresh();}catch(e){setStatus("Unable to connect: "+e.message,true);}})();
