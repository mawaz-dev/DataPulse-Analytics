"use strict";
const el = id => document.getElementById(id);
const labels = {last_value:"Last value",seasonal_naive:"Seasonal naive",linear_trend:"Linear trend"};
const statuses = {high:"High",low:"Low",within:"Within threshold",insufficient_history:"Warmup"};
const money = cents => cents === null ? "—" : new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(cents/100);
let snapshot;
function text(id,value){el(id).textContent=value;}
function row(values){
  const tr=document.createElement("tr");
  for(const value of values){const td=document.createElement("td");td.textContent=value;tr.append(td);}
  return tr;
}
function draw(){
  if(!snapshot || el("research").hidden)return;
  const history=snapshot.analytics.monthly, predictions=snapshot.forecast.predictions, model=el("model").value;
  const points=[...history.map(r=>({month:r.month,value:r.net_revenue_cents})),...predictions.map(r=>({month:r.month,value:r[model]}))];
  const canvas=el("forecast-chart"), rect=canvas.getBoundingClientRect(), dpr=Math.min(2,window.devicePixelRatio||1);
  if(rect.width<80 || rect.height<60)return;
  canvas.width=Math.round(rect.width*dpr);canvas.height=Math.round(rect.height*dpr);
  const ctx=canvas.getContext("2d");ctx.scale(dpr,dpr);
  const W=rect.width,H=rect.height,L=58,R=31,T=16,B=30,w=W-L-R,h=H-T-B;
  if(w<10 || h<10)return;
  const max=Math.max(100,...points.map(r=>r.value)),raw=max/4,unit=10**Math.floor(Math.log10(raw)),tick=Math.max(100,Math.ceil(raw/unit)*unit),top=Math.ceil(max/tick)*tick;
  const x=i=>L+w*i/(points.length-1),y=v=>T+h*(1-v/top);
  const fmt=new Intl.NumberFormat("en-US",{notation:"compact",style:"currency",currency:"USD",maximumFractionDigits:1});
  ctx.font="11px system-ui";ctx.textBaseline="middle";ctx.fillStyle="#5b6d7e";
  const start=x(history.length-1);
  ctx.fillStyle="#fff3e5";ctx.fillRect(start,T,W-R-start,h);
  for(let v=0;v<=top;v+=tick){const yy=y(v);ctx.strokeStyle="#dce5ed";ctx.beginPath();ctx.moveTo(L,yy);ctx.lineTo(W-R,yy);ctx.stroke();ctx.textAlign="right";ctx.fillStyle="#5b6d7e";ctx.fillText(fmt.format(v/100),L-8,yy);}
  const stride=Math.max(1,Math.ceil(points.length/Math.max(2,Math.floor(w/70))));
  const indices=points.map((_,i)=>i).filter(i=>i%stride===0 && i<points.length-1);
  if(indices.length && points.length-1-indices.at(-1)<stride/2)indices.pop();
  indices.push(points.length-1);
  ctx.textAlign="center";for(const i of indices)ctx.fillText(points[i].month,x(i),H-12);
  function line(first,last,color,dotted){
    ctx.strokeStyle=color;ctx.fillStyle=color;ctx.lineWidth=2.5;ctx.setLineDash(dotted?[5,4]:[]);
    ctx.beginPath();for(let i=first;i<=last;i++){if(i===first)ctx.moveTo(x(i),y(points[i].value));else ctx.lineTo(x(i),y(points[i].value));}ctx.stroke();ctx.setLineDash([]);
    for(let i=first;i<=last;i++){ctx.beginPath();ctx.arc(x(i),y(points[i].value),2.8,0,2*Math.PI);ctx.fill();}
  }
  line(0,history.length-1,"#2465b5",false);
  line(history.length-1,points.length-1,"#a65d18",true);
}
function forecasts(){
  const model=el("model").value;
  el("predictions").replaceChildren(...snapshot.forecast.predictions.map(r=>row([r.month,money(r[model])])));
  draw();
}
function evaluation(){
  const step=el("step").value;
  el("evaluation").replaceChildren(...snapshot.forecast.models.map(model=>{
    const metrics=snapshot.backtest.metrics[model];
    const m=step==="overall"?metrics.overall:metrics.by_step.find(r=>r.step===Number(step));
    return row([labels[model],m.observations,money(m.mae_cents),m.wape_percent===null?"Not defined":m.wape_percent.toFixed(2)+"%"]);
  }));
}
function anomalies(){
  const filter=el("anomaly-filter").value;
  const rows=snapshot.anomalies.months.filter(r=>filter==="all" || (filter==="flagged" ? ["high","low"].includes(r.status) : r.status===filter));
  const rendered=rows.map(r=>{
    const tr=row([r.month,money(r.observed_cents),money(r.baseline_cents),money(r.threshold_cents),money(r.deviation_cents),statuses[r.status]]);
    tr.dataset.status=r.status;return tr;
  });
  if(!rendered.length){const tr=row(["No matching months"]);tr.firstChild.colSpan=6;rendered.push(tr);}
  el("anomaly-rows").replaceChildren(...rendered);
  text("anomaly-count",rows.length+" of "+snapshot.anomalies.months.length+" months");
}
function show(data){
  snapshot=data;
  text("cutoff",data.forecast.training_cutoff);
  text("training",data.forecast.training_months+" complete months");
  text("horizon",data.parameters.horizon+" months");
  text("origins",data.backtest.origins);
  text("flagged",data.anomalies.counts.high+data.anomalies.counts.low);
  text("anomaly-note",`Trailing ${data.parameters.window} months; minimum threshold ${money(data.parameters.floor_cents)}. Warmup months are not classified.`);
  text("provenance","Startup snapshot • fictional dataset SHA-256 "+data.source_sha256+" • USD • forecasts are illustrative; anomaly flags are not findings of fraud.");
  for(let i=1;i<=data.parameters.horizon;i++)el("step").add(new Option("Step "+i,String(i)));
  el("research").hidden=false;
  forecasts();evaluation();anomalies();
  text("status","Verified startup snapshot");
}
el("model").addEventListener("change",forecasts);
el("step").addEventListener("change",evaluation);
el("anomaly-filter").addEventListener("change",anomalies);
new ResizeObserver(draw).observe(el("forecast-chart"));
(async()=>{
  try{
    const response=await fetch("/api/research",{cache:"no-store"});
    if(!response.ok)throw Error("Research snapshot unavailable");
    const data=await response.json();
    if(data.synthetic_only!==true || data.schema_version!==1)throw Error("Unsupported research snapshot");
    show(data);
  }catch(error){el("research").hidden=true;text("status",error.message);el("status").classList.add("error");}
})();
