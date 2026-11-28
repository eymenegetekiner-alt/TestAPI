
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import uuid
import time

app = FastAPI(title="Network Control Panel")

clients = {}

HTML = """
<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<title>Network Control</title>
<style>
body {
    background:#101010;
    color:white;
    font-family:Arial;
    padding:30px;
}
h1 {color:#ff3030}
.box {
    background:#202020;
    padding:20px;
    border-radius:10px;
    margin:15px 0;
}
input,button {
    padding:12px;
    margin:5px;
    border:0;
    border-radius:5px;
}
button {
    background:#d71920;
    color:white;
    cursor:pointer;
}
.client {
    padding:12px;
    background:#292929;
    margin:8px 0;
    cursor:pointer;
}
</style>
</head>
<body>
<h1>NETWORK CONTROL PANEL</h1>
<div class="box">
<h2>Bağlı kullanıcılar</h2>
<div id="users">Yükleniyor...</div>
</div>
<div class="box">
<h2>Sayfa açma isteği</h2>
<p>Seçilen kullanıcı: <b id="selected">Yok</b></p>
<input id="url" placeholder="https://example.com">
<button onclick="send()">İstek gönder</button>
<p id="status"></p>
</div>
<script>
let selected = null;

async function refresh() {
    let r = await fetch('/clients');
    let data = await r.json();
    document.getElementById('users').innerHTML =
        data.map(u => `
        <div class="client" onclick="choose('${u.id}')">
        ${u.name} — ${u.ip}
        </div>`).join('') || 'Henüz bağlanan kullanıcı yok.';
}

function choose(id) {
    selected = id;
    document.getElementById('selected').innerText = id;
}

async function send() {
    if (!selected) return alert('Önce kullanıcı seç!');
    let url = document.getElementById('url').value;
    if (!url.startsWith('https://') && !url.startsWith('http://'))
        return alert('Geçerli bir URL gir!');

    let r = await fetch('/request-open', {
        method:'POST',
        headers:{'Content-Type':'application/json'},
        body:JSON.stringify({id:selected,url:url})
    });
    document.getElementById('status').innerText =
        r.ok ? 'İstek gönderildi.' : 'İstek gönderilemedi.';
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
        if now - v["last_seen"] < 15
    ]

@app.post("/register")
async def register(request: Request):
    data = await request.json()
    client_id = data.get("id") or str(uuid.uuid4())
    clients[client_id] = {
        "name": data.get("name", "Kullanıcı"),
        "ip": request.client.host,
        "last_seen": time.time()
    }
    return {"id": client_id}

@app.post("/request-open")
async def request_open(request: Request):
    data = await request.json()
    client_id = data.get("id")
    url = data.get("url", "")

    if client_id not in clients:
        return {"error": "Kullanıcı bulunamadı"}

    if not url.startswith(("https://", "http://")):
        return {"error": "Geçersiz URL"}

    clients[client_id]["pending_url"] = url
    return {"status": "İstek kaydedildi"}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
