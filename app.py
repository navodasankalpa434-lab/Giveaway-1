import hmac, json, os, re, secrets, threading, time, urllib.error, urllib.parse, urllib.request
from flask import Flask, jsonify, request

API_KEY = os.environ.get('API_KEY', '')
ADMIN_USER = os.environ.get('ADMIN_USER', 'ShadowXcheatZz')
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', '')
PROXY = os.environ.get('TRUST_PROXY') == '1'
BASE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(os.environ.get('DATA_DIR', BASE), 'data.json')
if not API_KEY or len(ADMIN_PASSWORD) < 10:
    raise SystemExit('Set API_KEY, and ADMIN_PASSWORD with 10+ characters')

app = Flask(__name__, static_folder=None)
app.config['MAX_CONTENT_LENGTH'] = 2000
lock = threading.RLock()
busy, hits, fails, sessions = set(), {}, {}, {}
db = {'codes': {}, 'history': [], 'name': 'SHADOWXCHEATZZ'}
if os.path.exists(FILE):
    with open(FILE) as f:
        db = json.load(f)

class Fail(Exception):
    pass

def save():
    with lock:
        with open(FILE + '.tmp', 'w') as f:
            json.dump(db, f)
        os.replace(FILE + '.tmp', FILE)

def api(path, uid):
    url = f'https://fflikes.ucbot.net{path}?' + urllib.parse.urlencode({'api_key': API_KEY, 'uid': uid})
    req = urllib.request.Request(url, headers={'User-Agent': 'likes-site'})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)

def usable(code):
    item = db['codes'].get(code)
    if not item:
        raise Fail('That code does not exist.')
    if item['status'] != 'unused':
        raise Fail('That code is already used.' if item['status'] == 'used' else 'This code needs a check by the admin.')
    return item

def check_id(uid):
    if not re.fullmatch(r'[0-9]{7,15}', uid):
        raise Fail('The ID must be 7 to 15 digits.')
    _, body = api('/check-id', uid)
    if not body.get('success'):
        raise Fail('Could not check this ID. Please try again.')
    return body['data']

def send(code, uid):
    with lock:
        item = usable(code)
        if code in busy or uid in busy:
            raise Fail('Already sending. Please wait.')
        busy.update({code, uid})
    try:
        info, amount = check_id(uid), item['likes']
        if not info['eligible_now'] or info['remaining_likes_capacity'] < amount:
            raise Fail('This ID cannot receive that many likes today. Your code is still safe.')
        item.update(status='review', uid=uid)  # stays "review" if the result is unknown
        save()
        status, body = api('/like200' if amount == 200 else '/like', uid)
        d = body.get('data') or {}
        given = int(d.get('LikesGivenByAPI') or 0) if body.get('success') and d.get('status') == 1 else 0
        if not given:
            if status < 500 or d.get('status') == 2:
                item['status'] = 'unused'
                save()
                raise Fail('No likes were sent. Your code is still safe.')
            raise Fail('Result unknown. Contact the admin with your code.')
        left = max(amount - given, 0)
        out = dict(name=d.get('PlayerNickname'), uid=uid, region=d.get('server_name'),
                   before=d.get('LikesbeforeCommand'), after=d.get('LikesafterCommand'), given=given, left=left)
        with lock:
            item.update(status='unused' if left else 'used', likes=left or amount)
            db['history'].insert(0, dict(out, code=code, time=int(time.time() * 1000)))
            save()
        return out
    finally:
        with lock:
            busy.difference_update({code, uid})

def admin(b, ip):
    now, sid, cookie = time.time(), request.cookies.get('sid', ''), None
    if b.get('action') == 'logout':
        sessions.pop(sid, None)
        return {}, ('', 0)
    if sessions.get(sid, 0) < now:
        if not b.get('password'):
            raise Fail('Please log in.')
        with lock:
            n, until = fails.get(ip, (0, 0))
            if until < now:
                n, until = 0, now + 900
            if n >= 5:
                raise Fail('Too many wrong logins. Try again in 15 minutes.')
            ok_user = hmac.compare_digest(str(b.get('username')).encode(), ADMIN_USER.encode())
            ok_pass = hmac.compare_digest(str(b['password']).encode(), ADMIN_PASSWORD.encode())
            if not (ok_user and ok_pass):
                fails[ip] = (n + 1, until)
                raise Fail('Wrong username or password.')
            fails.pop(ip, None)
        sid = secrets.token_hex(32)
        sessions[sid] = now + 3600
        cookie = (sid, 3600)
    with lock:
        action, code = b.get('action'), str(b.get('code'))
        if action == 'create':
            for _ in range(min(max(int(b.get('count') or 1), 1), 100)):
                db['codes']['FF-' + secrets.token_hex(5).upper()] = {'likes': 200 if str(b.get('likes')) == '200' else 100, 'status': 'unused'}
        if code in db['codes'] and code not in busy:
            if action == 'delete':
                del db['codes'][code]
            elif action == 'reset' and db['codes'][code]['status'] == 'review':
                db['codes'][code]['status'] = 'unused'
        if action == 'name':
            db['name'] = str(b.get('name') or '').strip()[:20] or db['name']
        save()
        return json.loads(json.dumps(db)), cookie

PAGE = r'''<!doctype html><title>Free Likes</title>
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Orbitron:wght@700;900&family=Outfit:wght@300;500;700&display=swap"><meta charset="utf-8">
<style>
*{box-sizing:border-box}body{margin:0;font:16px system-ui,sans-serif;background:#241247;color:#fff}
main{max-width:420px;margin:auto;padding:32px 20px;text-align:center}
h1{font-size:2.2rem;margin:.3em 0}
input,select,button{width:100%;padding:14px;margin:6px 0;border:0;border-radius:10px;font:inherit}
button{background:#ffcc33;color:#241247;font-weight:700;cursor:pointer}button:disabled{opacity:.5}
dl{display:grid;grid-template-columns:auto auto;gap:10px;background:#fff;color:#241247;padding:18px;border-radius:14px;text-align:left}
dd{margin:0;text-align:right;font-weight:700;overflow-wrap:anywhere}
.heart{font-size:90px;color:#ff4d8d;animation:beat 1s infinite}
@keyframes beat{50%{transform:scale(1.25)}}
@media(prefers-reduced-motion:reduce){.heart{animation:none}}
[hidden]{display:none!important}
nav{display:flex;gap:8px;max-width:420px;margin:auto;padding:12px 20px}p{overflow-wrap:anywhere}
html{color-scheme:dark}body{min-height:100vh;background:radial-gradient(ellipse 70% 45% at 50% 0,#3d0009,transparent),#080203;color:#f8e9eb}
main{margin:24px auto;width:calc(100% - 40px);padding:32px 22px;background:#19080b;border:1px solid #3d1219;border-radius:22px;box-shadow:0 0 60px #9b001c40}
.brand{font-size:1.75rem;font-weight:700;letter-spacing:.04em;margin-bottom:8px}.brand b{color:#ff1b2d}
h1{font-size:1.1rem;font-weight:400;color:#c99aa1}
input,select{background:#0e0305;border:1px solid #3d1219;color:#fff}
button{background:linear-gradient(90deg,#8d0012,#ff1b2d);color:#fff;text-transform:uppercase}
nav button{font-size:.8rem;padding:8px}
dl{background:#0e0305;color:#f8e9eb;border:1px solid #3d1219}
footer{color:#7d555b;font-size:.85rem;margin-top:20px}.secret{display:inline-block;margin-top:6px;padding:8px;font-size:10px;color:#4a262c;text-decoration:none}
#cust{animation:glow 3s ease-in-out infinite}@keyframes glow{50%{box-shadow:0 0 90px #ff1b2d66;border-color:#8d1a26}}body,input,select,button{font-family:Outfit,system-ui,sans-serif}
.brand{font-family:Orbitron,sans-serif;font-weight:900;font-size:clamp(1.2rem,6vw,1.6rem);text-shadow:0 0 18px #ff1b2d80}
main{background:linear-gradient(160deg,#240a0f,#120508 60%);box-shadow:0 20px 60px #000,0 0 60px #9b001c55;animation:enter .7s ease-out,glow 3s ease-in-out .7s infinite}
#cust{animation:enter .7s ease-out,glow 3s ease-in-out .7s infinite}
section:not([hidden]){animation:enter .45s ease-out}@keyframes enter{from{opacity:0;transform:translateY(18px) scale(.97)}}
input{transition:border-color .2s,box-shadow .2s;text-align:center;letter-spacing:.06em}input:focus{outline:0;border-color:#ff1b2d;box-shadow:0 0 0 3px #ff1b2d40}
button{position:relative;overflow:hidden;letter-spacing:.08em;box-shadow:0 8px 24px #ff1b2d40;transition:transform .15s}button:active{transform:scale(.97)}button:focus-visible{outline:2px solid #fff}
button::after{content:'';position:absolute;inset:0;background:linear-gradient(110deg,transparent 35%,#fff5 50%,transparent 65%);transform:translateX(-100%);animation:shine 3.5s infinite}@keyframes shine{40%,100%{transform:translateX(100%)}}
.steps{display:flex;gap:6px;margin:18px 0}.steps i{flex:1;height:3px;border-radius:3px;background:#3d1219;transition:.4s}
#cust .steps i:first-child,#cust:has(#s3:not([hidden])) .steps i:nth-child(2),#cust:has(#s4:not([hidden])) .steps i{background:#ff1b2d;box-shadow:0 0 10px #ff1b2d}
dl:not([hidden]){animation:enter .5s ease-out}#result dd{font-family:Orbitron,sans-serif}
@media(prefers-reduced-motion:reduce){*,*::after{animation:none!important;transition:none!important}}.tabs{display:flex;gap:8px}.tabs button{font-size:.75rem}.card{border:1px solid #3d1219;border-radius:12px;padding:12px}.card button{width:auto;padding:6px 14px;margin:8px 6px 0 0;font-size:.7rem;border-radius:8px;box-shadow:none}.tabs button{padding:10px 4px;font-size:.68rem}
#info{grid-template-columns:1fr auto;border-color:#8d1a26;box-shadow:0 0 30px #ff1b2d33}#info dt:first-child{display:none}#info dd:nth-child(2){grid-column:1/-1;text-align:center;font:900 1.35rem Orbitron,sans-serif;padding-bottom:12px;border-bottom:1px solid #3d1219}#info dt{color:#c99aa1}</style>


<main id="cust">
<div class="brand">SHADOW<b>X</b>CHEATZZ</div>
<div class="steps" aria-hidden="true"><i></i><i></i><i></i></div>
<section id="s0" hidden><h1>Loading free likes…</h1></section>
<section id="s1" hidden><h1>Get free likes</h1><button onclick="show(2)">Redeem your code</button></section>
<section id="s2"><h1>Redeem your key and get free likes</h1><input id="code" placeholder="FF-XXXXXXXXXX"><button onclick="redeem(this)">Redeem</button></section>
<section id="s3" hidden><h1>Enter your ID</h1><p id="worth"></p><input id="uid" inputmode="numeric" placeholder="Player ID" oninput="info.hidden=sendBtn.hidden=true"><button onclick="checkId(this)">Check ID</button><dl id="info" hidden></dl><button id="sendBtn" hidden onclick="send(this)">Send likes</button></section>
<section id="s4" hidden><h1>Likes sent</h1><dl id="result"></dl><button onclick="location.reload()">Redeem another code</button></section>
<p id="msg" role="alert"></p><footer>© ShadowXcheatZz</footer><a class="secret" href="#" aria-label="Admin" onclick="cust.hidden=true;adm.hidden=false;return false">admin</a>
</main><main id="adm" hidden><div class="brand">SHADOW<b>X</b>CHEATZZ</div>
<div id="login"><h1>Admin login</h1><input id="user" placeholder="Username" autocomplete="off"><input id="pw" type="password" placeholder="Password"><button onclick="run('list')">Log in</button></div>
<div id="panel" hidden><div class="tabs"><button onclick="tab(0)">Generate keys</button><button onclick="tab(1)">History</button><button onclick="tab(2)">Site name</button></div>
<div id="gen"><select id="likes" aria-label="Likes per key"><option value="100">100 likes</option><option value="200">200 likes</option></select><input id="count" type="number" value="5" min="1" max="100" aria-label="How many keys"><button onclick="run('create')">Generate keys</button><div id="list"></div></div>
<div id="hist" hidden></div><div id="ren" hidden><input id="sname" maxlength="20" placeholder="New site name" aria-label="New site name"><button onclick="saveName()">Save name</button></div></div>
<p id="amsg" role="alert"></p><button onclick="logout()">Back</button></main>
<script>const show = n => { msg.textContent = ''; document.querySelectorAll('section').forEach((s, i) => s.hidden = i !== n); };

const rows = (el, data) => { el.replaceChildren(...data.flatMap(([k, v]) => ['dt', 'dd'].map((t, i) => Object.assign(document.createElement(t), { textContent: i ? v : k })))); el.hidden = false; };
async function call(btn, path, body) {
  const label = btn.textContent; btn.disabled = true; btn.textContent = 'Please wait…'; msg.textContent = '';
  try {
    const r = await fetch('/api/' + path, { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(body) }), d = await r.json();
    if (d.error) msg.textContent = d.error; else return d;
  } catch { msg.textContent = 'Connection problem. Please try again.'; }
  finally { btn.disabled = false; btn.textContent = label; }
}
const vals = () => ({ code: code.value, uid: uid.value.trim() });
async function redeem(b) { const d = await call(b, 'redeem', vals()); if (d) { show(3); worth.textContent = `Your code gives ${d.likes} likes.`; } }
async function checkId(b) {
  info.hidden = sendBtn.hidden = true;
  const d = await call(b, 'check', vals()); if (!d) return;
  rows(info, [['Name', d.name], ['ID', d.uid], ['Current likes', d.likes], ['Can receive today', d.capacity], ['Ready', d.eligible ? 'Yes' : 'Not yet' + (d.eligibleAt ? ', ' + d.eligibleAt : '')]]);
  sendBtn.hidden = !d.eligible;
}
async function send(b) {
  uid.disabled = true;
  const d = await call(b, 'send', vals()); uid.disabled = false; if (!d) return;
  show(4);
  rows(result, [['Name', d.name], ['ID', d.uid], ['Region', d.region], ['Likes before', d.before], ['Likes sent', d.given], ['Likes after', d.after], ['Left on your code', d.left]]);
}

const el=(t,text,fn)=>Object.assign(document.createElement(t),{textContent:text,onclick:fn});
const tab=n=>{gen.hidden=n!==0;hist.hidden=n!==1;ren.hidden=n!==2;run('list')};
function setName(n){document.querySelectorAll('.brand').forEach(e=>{const i=n.toUpperCase().indexOf('X'),u=n.toUpperCase();if(i<0)e.textContent=u;else e.replaceChildren(u.slice(0,i),Object.assign(document.createElement('b'),{textContent:'X'}),u.slice(i+1))});document.querySelector('footer').textContent='© '+n}
async function saveName(){if(!sname.value.trim()){amsg.textContent='Type a name first.';return}await run('name');if(!amsg.textContent)amsg.textContent='Name saved.'}
fetch('/api/name').then(r=>r.json()).then(d=>setName(d.name)).catch(()=>{});
function logout(){fetch('/api/admin',{method:'POST',headers:{'Content-Type':'application/json'},body:'{"action":"logout"}'});adm.hidden=true;cust.hidden=false;panel.hidden=true;login.hidden=false;user.value=pw.value='';list.replaceChildren();hist.replaceChildren();amsg.textContent=''}
async function run(action,code){
const d=await(await fetch('/api/admin',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:user.value,password:pw.value,action,code,likes:likes.value,count:count.value,name:sname.value})})).json();
amsg.textContent=d.error||'';if(d.error){if(d.error==='Please log in.'){panel.hidden=true;login.hidden=false}return}pw.value='';setName(d.name);login.hidden=true;panel.hidden=false;
const all=Object.entries(d.codes).reverse();
list.replaceChildren(...all.filter(([,x])=>x.status!=='used').map(([c,x])=>{const p=el('p',c+' | '+x.likes+' likes'+(x.status==='review'?' | needs check, ID '+x.uid:''));p.className='card';p.append(el('button','Copy',()=>navigator.clipboard.writeText(c)));if(x.status==='review')p.append(el('button','Make unused',()=>run('reset',c)));p.append(el('button','Delete',()=>run('delete',c)));return p}));
hist.replaceChildren(...(d.history.length?d.history.map(x=>{const l=el('dl','');rows(l,[['Name',x.name],['ID',x.uid],['Region',x.region],['Key',x.code],['Likes before',x.before],['Likes added',x.given],['Likes after',x.after],['Redeemed',new Date(x.time).toLocaleString()]]);return l}):[el('p','No redeems yet.')]))}
</script>'''

@app.get('/')
def home():
    return PAGE

@app.get('/api/name')
def site_name():
    return jsonify(name=db['name'])

@app.post('/api/<route>')
def handle(route):
    ip = request.remote_addr
    if PROXY:
        ip = request.headers.get('X-Forwarded-For', ip).split(',')[-1].strip()
    try:
        with lock:
            minute = int(time.time() // 60)
            last, n = hits.get(ip, (minute, 0))
            n = n + 1 if last == minute else 1
            hits[ip] = (minute, n)
        if n > 40:
            raise Fail('Too many tries. Wait one minute.')
        b = request.get_json()
        code, uid = str(b.get('code', '')).strip().upper(), str(b.get('uid', ''))
        cookie = None
        if route == 'redeem':
            out = {'likes': usable(code)['likes']}
        elif route == 'check':
            usable(code)
            d = check_id(uid)
            out = dict(name=d['name'], uid=d['uid'], likes=d['current_likes'], capacity=d['remaining_likes_capacity'],
                       eligible=d['eligible_now'], eligibleAt=d.get('eligible_at'))
        elif route == 'send':
            out = send(code, uid)
        elif route == 'admin':
            out, cookie = admin(b, ip)
        else:
            raise Fail('Not found.')
        res = jsonify(out)
        if cookie:
            secure = PROXY and request.headers.get('X-Forwarded-Proto') == 'https'
            res.set_cookie('sid', cookie[0], max_age=cookie[1], httponly=True, samesite='Strict', secure=secure)
        return res
    except Fail as e:
        return jsonify(error=str(e)), 400
    except Exception:
        app.logger.error('Request failed on %s', route)
        return jsonify(error='Something went wrong. Please try again.'), 400

@app.after_request
def headers(res):
    res.headers.update({
        'X-Content-Type-Options': 'nosniff', 'X-Frame-Options': 'DENY',
        'Referrer-Policy': 'no-referrer', 'Cache-Control': 'no-store',
        'Content-Security-Policy': "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; frame-ancestors 'none'; base-uri 'none'"})
    return res
