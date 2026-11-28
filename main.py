
import os
import time
import uuid
import platform
from urllib.parse import urlparse

from fastapi import FastAPI, Request, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

app = FastAPI(title="Universal WiFi Device Panel")

ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "change-this-token")
clients = {}

class RegisterData(BaseModel):
    id: str | None = None
    name: str = "Unknown device"
    os: str = "Unknown"

class OpenRequest(BaseModel):
    id: str
    url: str

def check_admin(token):
    if token != ADMIN_TOKEN:
        raise HTTPException(status_code=401, detail="Unauthorized")

PANEL = """
<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Universal Network Panel</title>
<style>
*{box-sizing:border-box}
body{background:#101010;color:#eee;font-family:Arial;padding:25px}
h1{color:#ff3030}
.box{background:#202020;padding:20px;border-radius:12px;margin:15px 0}
input,button{padding:12px;border:0;border-radius:6px;margin:5px}
input{background:#333;color:white}
button{background:#d71920;color:white;cursor:pointer}
.device{background:#303030;padding:15px;margin:10px 0;border-radius:8px;cursor:pointer}
.device.selected{border:2px solid #ff3030}
.small{color:#aaa;font-size:13px}
</style>
</head>
<body>
<h1>UNIVERSAL NETWORK PANEL</h1>

<div class="box">
<h2>Yönetici girişi</h2>
<input id="token" type="password" placeholder="ADMIN_TOKEN">
<button onclick="loadDevices()">Bağlan</button>
<p id="status">Yönetici anahtarını gir.</p>
</div>

<div class="box">
<h2>Bağlı cihazlar</h2>
<div id="devices">Giriş bekleniyor.</div>
</div>

<div class="box">
<h2>Sayfa açma isteği</h2>
<p>Seçilen cihaz: <b id="selected">Yok</b></p>
<input id="url" style="width:80%" placeholder="https://example.com">
<button onclick="sendRequest()">İstek gönder</button>
<p id="result"></p>
</div>

<script>
let selected = null;
let timer = null;

function headers(){
 return {
  "Content-Type":"application/json",
  "X-Admin-Token":document.getElementById("token").value
 };
}

async function loadDevices(){
 try{
  const r=await fetch("/clients",{headers:headers()});
  if(!r.ok) throw Error("Giriş başarısız: "+r.status);
  document.getElementById("status").innerText="Bağlantı başarılı.";
  await refresh();
  if(timer) clearInterval(timer);
  timer=setInterval(refresh,4000);
 }catch(e){
  document.getElementById("status").innerText=e.message;
 }
}

async function refresh(){
 try{
  const r=await fetch("/clients",{headers:headers()});
  if(!r.ok)return;
  const data=await r.json();
  const box=document.getElementById("devices");
  box.replaceChildren();

  if(!data.length){
   box.innerText="Henüz bağlanan cihaz yok. Cihazlarda /agent sayfasını açın.";
   return;
  }

  data.forEach(u=>{
   const div=document.createElement("div");
   div.className="device"+(selected===u.id?" selected":"");
   div.innerText=u.name+" | "+u.os+" | "+u.ip+" | Çevrimiçi";
   div.onclick=()=>{
    selected=u.id;
    document.getElementById("selected").innerText=u.name;
    refresh();
   };
   box.appendChild(div);
  });
 }catch(e){}
}

async function sendRequest(){
 if(!selected){
  alert("Önce cihaz seç!");
  return;
 }
 const url=document.getElementById("url").value.trim();
 try{
  const parsed=new URL(url);
  if(!["http:","https:"].includes(parsed.protocol))
   throw Error();
 }catch(e){
  alert("Geçerli bir HTTP veya HTTPS adresi gir.");
  return;
 }

 const r=await fetch("/request-open",{
  method:"POST",
  headers:headers(),
  body:JSON.stringify({id:selected,url:url})
 });
 const data=await r.json();
 document.getElementById("result").innerText=
  r.ok?"İstek cihaza gönderildi. Onay bekleniyor.":data.detail||"Hata";
}
</script>
</body>
</html>
"""

AGENT = """
<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Network Agent</title>
<style>
body{background:#101010;color:white;font-family:Arial;padding:30px}
.box{background:#222;padding:20px;border-radius:12px}
button,a{background:#d71920;color:white;padding:12px;border:0;
border-radius:6px;display:inline-block;margin:8px;text-decoration:none}
</style>
</head>
<body>
<div class="box">
<h2>Network Agent</h2>
<p id="status">Sunucuya bağlanılıyor...</p>
<div id="request"></div>
</div>
<script>
const statusBox=document.getElementById("status");
const requestBox=document.getElementById("request");
let id=localStorage.getItem("network_client_id");
if(!id){
 id=crypto.randomUUID();
 localStorage.setItem("network_client_id",id);
}

function detectOS(){
 const u=navigator.userAgent;
 if(/Windows/i.test(u))return "Windows";
 if(/Mac OS X|Macintosh/i.test(u))return "macOS";
 if(/CrOS/i.test(u))return "ChromeOS";
 if(/Android/i.test(u))return "Android";
 if(/iPhone|iPad|iPod/i.test(u))return "iOS";
 if(/Linux/i.test(u))return "Linux";
 return "Unknown";
}

async function post(url,data){
 return fetch(url,{
  method:"POST",
  headers:{"Content-Type":"application/json"},
  body:JSON.stringify(data)
 });
}

async function start(){
 try{
  const r=await post("/register",{
   id:id,
   name:navigator.platform || "Device",
   os:detectOS()
  });
  if(!r.ok)throw Error();
  statusBox.innerText="Bağlandınız. Cihazınız çevrimiçi.";
  poll();
  setInterval(heartbeat,10000);
  setInterval(poll,3000);
 }catch(e){
  statusBox.innerText="Bağlantı kurulamadı.";
 }
}

async function heartbeat(){
 try{
  await fetch("/heartbeat/"+encodeURIComponent(id),{method:"POST"});
 }catch(e){}
}

async function poll(){
 try{
  const r=await fetch("/pending/"+encodeURIComponent(id));
  const data=await r.json();
  if(!data.url || requestBox.dataset.url===data.url)return;

  requestBox.dataset.url=data.url;
  requestBox.replaceChildren();

  const p=document.createElement("p");
  p.innerText="Yönetici şu sayfayı açmanızı istiyor: "+data.url;
  requestBox.appendChild(p);

  const a=document.createElement("a");
  a.href=data.url;
  a.target="_blank";
  a.rel="noopener noreferrer";
  a.innerText="ONAYLA VE SAYFAYI AÇ";
  a.onclick=()=>{
   fetch("/complete/"+encodeURIComponent(id),{method:"POST"});
   requestBox.replaceChildren();
  };
  requestBox.appendChild(a);

  const reject=document.createElement("button");
  reject.innerText="Reddet";
  reject.onclick=async()=>{
   await fetch("/complete/"+encodeURIComponent(id),{method:"POST"});
   requestBox.replaceChildren();
  };
  requestBox.appendChild(reject);
 }catch(e){}
}
start();
</script>
</body>
</html>
"""

@app.get("/", response_class=HTMLResponse)
async def home():
    return PANEL

@app.get("/agent", response_class=HTMLResponse)
async def agent():
    return AGENT

@app.post("/register")
async def register(data: RegisterData, request: Request):
    client_id = data.id or str(uuid.uuid4())

    clients[client_id] = {
        "name": data.name[:80],
        "os": data.os[:80],
        "ip": request.client.host if request.client else "Unknown",
        "last_seen": time.time(),
        "pending_url": None
    }

    return {"id": client_id, "status": "registered"}

@app.post("/heartbeat/{client_id}")
async def heartbeat(client_id: str):
    if client_id not in clients:
        raise HTTPException(404, "Client not found")
    clients[client_id]["last_seen"] = time.time()
    return {"status": "online"}

@app.get("/clients")
async def get_clients(x_admin_token: str = Header(default="")):
    check_admin(x_admin_token)
    now = time.time()

    return [
        {
            "id": key,
            "name": value["name"],
            "os": value["os"],
            "ip": value["ip"]
        }
        for key, value in clients.items()
        if now - value["last_seen"] < 40
    ]

@app.post("/request-open")
async def request_open(
    data: OpenRequest,
    x_admin_token: str = Header(default="")
):
    check_admin(x_admin_token)

    if data.id not in clients:
        raise HTTPException(404, "Device not found")

    parsed = urlparse(data.url)

    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise HTTPException(400, "Invalid URL")

    if time.time() - clients[data.id]["last_seen"] > 40:
        raise HTTPException(409, "Device offline")

    clients[data.id]["pending_url"] = data.url

    return {"status": "request_sent"}

@app.get("/pending/{client_id}")
async def pending(client_id: str):
    if client_id not in clients:
        raise HTTPException(404, "Device not found")

    clients[client_id]["last_seen"] = time.time()

    return {"url": clients[client_id]["pending_url"]}

@app.post("/complete/{client_id}")
async def complete(client_id: str):
    if client_id not in clients:
        raise HTTPException(404, "Device not found")

    clients[client_id]["pending_url"] = None
    return {"status": "completed"}
