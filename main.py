
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi import WebSocket, WebSocketDisconnect
import uuid
import time
import asyncio

app = FastAPI(title="Network Panel")

clients = {}
connections = {}

HTML = """
<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Network Panel</title>
<style>
body{background:#101010;color:white;font-family:Arial;padding:25px}
h1{color:#ff3030}
.box{background:#202020;padding:20px;border-radius:10px;margin:15px 0}
button,input{padding:12px;margin:5px;border:0;border-radius:5px}
button{background:#d71920;color:white;cursor:pointer}
.user{background:#303030;padding:15px;margin:8px;border-radius:6px;cursor:pointer}
</style>
</head>
<body>
<h1>NETWORK CONTROL PANEL</h1>
<div class="box">
<h2>Çevrimiçi kullanıcılar</h2>
<div id="users">Yükleniyor...</div>
</div>
<div class="box">
<h2>Sayfa açma isteği</h2>
<p>Seçili kullanıcı: <span id="selected">Yok</span></p>
<input id="url" placeholder="https://example.com">
<button onclick="send()">İstek gönder</button>
<p id="status"></p>
</div>
<script>
let selected=null;
async function refresh(){
 const r=await fetch('/clients');
 const data=await r.json();
 document.getElementById('users').innerHTML=data.map(u=>
 `<div class="user" onclick="choose('${u.id}')">
 ${u.name} | ${u.ip}
 </div>`).join('') || 'Henüz ziyaretçi yok.';
}
function choose(id){
 selected=id;
 document.getElementById('selected').innerText=id;
}
async function send(){
 if(!selected)return alert('Kullanıcı seç!');
 const url=document.getElementById('url').value;
 if(!/^https?:\\/\\//i.test(url))return alert('Geçerli URL gir!');
 const r=await fetch('/request-open',{
 method:'POST',
 headers:{'Content-Type':'application/json'},
 body:JSON.stringify({id:selected,url})
 });
 document.getElementById('status').innerText=
 r.ok?'İstek gönderildi.':'İstek başarısız.';
}
refresh();
setInterval(refresh,3000);
</script>
</body>
</html>
"""

@app.get("/", response_class=HTMLResponse)
async def home():
    return HTML

@app.get("/clients")
async def get_clients():
    now = time.time()
    return [
        {"id": k, "name": v["name"], "ip": v["ip"]}
        for k, v in clients.items()
        if now - v["last_seen"] < 30
    ]

@app.post("/register")
async def register(request: Request):
    data = await request.json()
    client_id = str(uuid.uuid4())
    clients[client_id] = {
        "name": str(data.get("name", "Ziyaretçi"))[:50],
        "ip": request.client.host if request.client else "Bilinmiyor",
        "last_seen": time.time(),
        "pending_url": None
    }
    return {"id": client_id}

@app.post("/heartbeat/{client_id}")
async def heartbeat(client_id: str):
    if client_id not in clients:
        return {"error": "Kayıt bulunamadı"}
    clients[client_id]["last_seen"] = time.time()
    return {"status": "online"}

@app.get("/pending/{client_id}")
async def pending(client_id: str):
    if client_id not in clients:
        return {"url": None}
    url = clients[client_id]["pending_url"]
    clients[client_id]["pending_url"] = None
    return {"url": url}

@app.post("/request-open")
async def request_open(request: Request):
    data = await request.json()
    client_id = data.get("id")
    url = data.get("url", "")

    if client_id not in clients:
        return {"error": "Kullanıcı bulunamadı"}

    if not isinstance(url, str) or not url.startswith(("https://", "http://")):
        return {"error": "Geçersiz URL"}

    clients[client_id]["pending_url"] = url
    return {"status": "İstek gönderildi"}

@app.get("/visitor", response_class=HTMLResponse)
async def visitor():
    return """
    <!DOCTYPE html>
    <html lang="tr">
    <meta charset="UTF-8">
    <title>Bağlantı İstemcisi</title>
    <body style="background:#111;color:white;font-family:Arial;padding:30px">
    <h2>Bağlantı istemcisi</h2>
    <p id="status">Bağlanıyor...</p>
    <script>
    async function start(){
      const r=await fetch('/register',{
        method:'POST',
        headers:{'Content-Type':'application/json'},
        body:JSON.stringify({name:'Tarayıcı ziyaretçisi'})
      });
      const d=await r.json();
      const id=d.id;
      document.getElementById('status').innerText='Bağlandı: '+id;

      setInterval(async()=>{
        await fetch('/heartbeat/'+id,{method:'POST'});
        const p=await fetch('/pending/'+id);
        const result=await p.json();
        if(result.url && confirm('Bu sayfayı açmak istiyor musunuz?')){
          window.open(result.url,'_blank');
        }
      },3000);
    }
    start();
    </script>
    </body>
    </html>
    """
