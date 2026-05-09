html = '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>陈小全 YouTube 下载进度</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;background:#0f0f0f;color:#e0e0e0;padding:20px;line-height:1.6}
.container{max-width:1100px;margin:0 auto}
h1{font-size:26px;margin-bottom:6px;color:#fff}
.subtitle{color:#888;font-size:14px;margin-bottom:24px}
.card{background:#1a1a1a;border-radius:12px;padding:20px;margin-bottom:16px;border:1px solid #2a2a2a}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:16px}
.stat{text-align:center}
.stat-value{font-size:36px;font-weight:700;color:#4ade80}
.stat-label{font-size:12px;color:#888;margin-top:4px}
.progress-bar{width:100%;height:22px;background:#2a2a2a;border-radius:11px;overflow:hidden;margin-top:18px}
.progress-fill{height:100%;background:linear-gradient(90deg,#4ade80 0%,#22c55e 100%);transition:width .5s ease;border-radius:11px}
.status-row{display:flex;align-items:center;justify-content:space-between;margin-top:14px;font-size:14px}
.status-left{display:flex;align-items:center;gap:8px;color:#bbb}
.pulse{width:9px;height:9px;background:#4ade80;border-radius:50%;animation:pulse 2s infinite}
.pulse.error{background:#f87171;animation:none}
@keyframes pulse{0%{opacity:1}50%{opacity:.35}100%{opacity:1}}
.update-time{color:#666;font-size:12px}
.section-title{font-size:13px;font-weight:600;color:#fff;margin-bottom:12px;letter-spacing:.5px}
table{width:100%;border-collapse:collapse;font-size:13px}
th{text-align:left;padding:10px 8px;color:#888;font-weight:500;border-bottom:1px solid #2a2a2a;position:sticky;top:0;background:#1a1a1a}
td{padding:10px 8px;border-bottom:1px solid #222;vertical-align:middle}
tr:hover td{background:#222}
.badge{display:inline-block;padding:3px 10px;border-radius:12px;font-size:11px;font-weight:600}
.badge-completed{background:#14532d;color:#4ade80}
.badge-downloading{background:#1e3a8a;color:#60a5fa}
.badge-error{background:#450a0a;color:#f87171}
.badge-pending{background:#422006;color:#fbbf24}
.badge-processing{background:#3f1c64;color:#c084fc}
.pct-bar-wrap{width:100%;height:6px;background:#2a2a2a;border-radius:3px;overflow:hidden;margin-top:4px}
.pct-bar-fill{height:100%;background:#4ade80;border-radius:3px;transition:width .3s ease}
.title-cell{max-width:420px}
.title-text{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;display:block}
.small{font-size:11px;color:#666}
.empty{color:#555;font-style:italic;text-align:center;padding:24px}
.log-box{background:#0f0f0f;border-radius:8px;padding:12px;font-family:"SF Mono",Menlo,Monaco,Consolas,monospace;font-size:12px;color:#a0a0a0;max-height:200px;overflow-y:auto;white-space:pre-wrap;word-break:break-all}
.recent-files{font-size:12px;color:#a0a0a0}
.recent-files li{margin-bottom:6px;list-style:none;padding-left:14px;position:relative}
.recent-files li::before{content:"▸";position:absolute;left:0;color:#4ade80}
</style>
</head>
<body>
<div class="container">
<h1>🎬 陈小全 YouTube 下载进度</h1>
<div class="subtitle">AI 版陈小全项目 · 实时监控面板</div>

<div class="card">
<div class="stats">
<div class="stat"><div class="stat-value" id="done">-</div><div class="stat-label">已完成</div></div>
<div class="stat"><div class="stat-value" id="remain">-</div><div class="stat-label">剩余</div></div>
<div class="stat"><div class="stat-value" id="pct">-%</div><div class="stat-label">进度</div></div>
</div>
<div class="progress-bar"><div class="progress-fill" id="progressFill" style="width:0%"></div></div>
<div class="status-row">
<div class="status-left"><span class="pulse" id="pulse"></span><span id="statusText">加载中...</span></div>
<div class="update-time" id="updateTime">-</div>
</div>
</div>

<div class="card">
<div class="section-title">视频下载详情</div>
<div style="overflow-x:auto;max-height:520px;overflow-y:auto">
<table>
<thead><tr><th style="width:50%">标题</th><th style="width:90px">状态</th><th style="width:140px">进度</th><th style="width:100px">速度 / 剩余</th></tr></thead>
<tbody id="stateTableBody"><tr><td colspan="4" class="empty">加载中...</td></tr></tbody>
</table>
</div>
</div>

<div class="card">
<div class="section-title">最近完成文件</div>
<ul class="recent-files" id="recentFiles"><li class="empty">加载中...</li></ul>
</div>

<div class="card">
<div class="section-title">运行日志（最近 20 行）</div>
<div class="log-box" id="logBox"><span class="empty">加载中...</span></div>
</div>
</div>

<script>
let lastDone=null;
function fmtTime(d){return d.toLocaleTimeString('zh-CN',{hour12:false})}
function badgeClass(s){return{'completed':'badge-completed','downloading':'badge-downloading','error':'badge-error','pending':'badge-pending','processing':'badge-processing'}[s]||'badge-pending'}
function badgeText(s){return{'completed':'已完成','downloading':'下载中','error':'出错','pending':'等待中','processing':'处理中'}[s]||s}
function statusPulse(s){const p=document.getElementById('pulse');if(s.includes('错误')){p.classList.add('error')}else{p.classList.remove('error')}}
async function fetchAll(){
try{
const[pr,st]=await Promise.all([fetch('/api/progress').then(r=>r.json()),fetch('/api/state').then(r=>r.json())]);
document.getElementById('done').textContent=pr.done;
document.getElementById('remain').textContent=pr.remain;
document.getElementById('pct').textContent=pr.pct+'%';
document.getElementById('progressFill').style.width=pr.pct+'%';
document.getElementById('statusText').textContent=pr.status;
document.getElementById('updateTime').textContent='更新时间: '+fmtTime(new Date());
statusPulse(pr.status);

const order={'downloading':0,'error':1,'processing':2,'pending':3,'completed':4};
st.sort((a,b)=>(order[a.status]??5)-(order[b.status]??5));
const active=st.filter(x=>x.status!=='completed');
const completed=st.filter(x=>x.status==='completed').slice(-50);
const display=[...active,...completed].slice(0,200);

const tb=document.getElementById('stateTableBody');
if(display.length===0){tb.innerHTML='<tr><td colspan="4" class="empty">暂无数据</td></tr>';}
else{tb.innerHTML=display.map(row=>{
const prog=`<div class="pct-bar-wrap"><div class="pct-bar-fill" style="width:${row.pct||0}%"></div></div><div class="small">${row.pct||0}%</div>`