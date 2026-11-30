import argparse, hashlib, hmac, json, os, secrets, sqlite3, time
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parent
DB=ROOT/'velogo.sqlite3'
DEMO={'admin':'admin123', 'staff':'staff123', 'viewer':'view123'}
SCHEMA="""
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, salt BLOB NOT NULL, digest BLOB NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin','staff','viewer')));
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, uid INTEGER NOT NULL REFERENCES users(id), csrf TEXT NOT NULL, expiry INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS vehicles(id INTEGER PRIMARY KEY, code TEXT UNIQUE NOT NULL, name TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('Ô tô','Xe máy')), rate INTEGER NOT NULL CHECK(rate>0), state TEXT NOT NULL CHECK(state IN ('ready','maintenance','inactive')));
CREATE TABLE IF NOT EXISTS customers(id INTEGER PRIMARY KEY, code TEXT UNIQUE NOT NULL, name TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('group','company','other')));
CREATE TABLE IF NOT EXISTS rentals(id INTEGER PRIMARY KEY, vid INTEGER NOT NULL REFERENCES vehicles(id), cid INTEGER NOT NULL REFERENCES customers(id), uid INTEGER NOT NULL REFERENCES users(id), start TEXT NOT NULL, end TEXT NOT NULL CHECK(start<end), rate INTEGER NOT NULL CHECK(rate>0), deposit INTEGER NOT NULL CHECK(deposit>=0), status TEXT NOT NULL CHECK(status IN ('booked','out','done','cancelled')), handed TEXT, returned TEXT, late INTEGER NOT NULL DEFAULT 0 CHECK(late>=0), extra INTEGER NOT NULL DEFAULT 0 CHECK(extra>=0), CHECK((status IN ('booked','cancelled') AND handed IS NULL AND returned IS NULL) OR (status='out' AND handed IS NOT NULL AND returned IS NULL) OR (status='done' AND handed IS NOT NULL AND returned IS NOT NULL)));
CREATE INDEX IF NOT EXISTS schedules ON rentals(vid,status,start,end);
CREATE UNIQUE INDEX IF NOT EXISTS one_handover ON rentals(vid) WHERE status='out';
"""
class Problem(Exception):
    def __init__(self,status,msg): super().__init__(msg); self.status=status

def today(): return datetime.now(timezone(timedelta(hours=7))).date()
def hash_pw(pw,salt): return hashlib.pbkdf2_hmac('sha256',pw.encode(),salt,600_000)

@contextmanager
def db(write=False):
    c=sqlite3.connect(DB,timeout=8)
    c.row_factory=sqlite3.Row
    try:
        c.execute('PRAGMA foreign_keys=ON')
        c.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
        with c: yield c
    finally: c.close()

def init(demo=False):
    c=sqlite3.connect(DB)
    try: c.execute('PRAGMA journal_mode=WAL'); c.executescript(SCHEMA)
    finally: c.close()
    with db(True) as c:
        if c.execute('SELECT 1 FROM users').fetchone(): return
        for role,pw in (DEMO if demo else {'admin':os.environ.get('VELOGO_ADMIN_PASSWORD','')}).items():
            if not 6<=len(pw)<=200: raise SystemExit('Dùng --demo hoặc đặt VELOGO_ADMIN_PASSWORD (6–200 ký tự).')
            salt=secrets.token_bytes(16)
            c.execute('INSERT INTO users(username,salt,digest,role) VALUES(?,?,?,?)',(role,salt,hash_pw(pw,salt),role))
        if not demo: return
        c.executemany('INSERT INTO vehicles(code,name,kind,rate,state) VALUES(?,?,?,?,?)',[
          ('XE-001','Toyota Vios','Ô tô',750000,'ready'),('XE-002','Hyundai Accent','Ô tô',800000,'ready'),
          ('XE-003','Honda Vision','Xe máy',130000,'ready'),('XE-004','Yamaha Janus','Xe máy',120000,'maintenance'),
          ('XE-005','Kia Seltos','Ô tô',1100000,'ready'),('XE-006','Honda Air Blade','Xe máy',180000,'ready'),
          ('XE-007','Mitsubishi Xpander','Ô tô',1050000,'ready'),('XE-008','Honda Lead','Xe máy',160000,'inactive')])
        c.executemany('INSERT INTO customers(code,name,kind) VALUES(?,?,?)',[
          ('KH-001','Nhóm demo A','group'),('KH-002','Đơn vị mô phỏng B','company'),('KH-003','Nhóm demo C','group'),
          ('KH-004','Hồ sơ thử D','other'),('KH-005','Đơn vị mô phỏng E','company')])
        d0=today()
        def d(n): return (d0+timedelta(days=n)).isoformat() if n is not None else None
        for v,k,a,b,rate,dep,s,h,r in [(1,1,-1,1,750000,300000,'out',-1,None),(2,2,0,2,800000,500000,'booked',None,None),(3,3,1,3,130000,100000,'booked',None,None),(1,2,2,4,750000,400000,'booked',None,None),(6,4,-6,-4,180000,100000,'done',-6,-4),(5,5,-3,-2,1100000,300000,'done',-3,-2),(3,1,-2,-1,130000,50000,'done',-2,-1),(7,4,-1,1,1050000,0,'cancelled',None,None)]:
            c.execute('INSERT INTO rentals(vid,cid,uid,start,end,rate,deposit,status,handed,returned) VALUES(?,?,1,?,?,?,?,?,?,?)',(v,k,d(a),d(b),rate,dep,s,d(h),d(r)))

def text(o,k,n=80):
    v=o.get(k)
    if not isinstance(v,str) or not 1<=len(v.strip())<=n: raise Problem(400,f'Trường {k} bắt buộc (tối đa {n} ký tự).')
    return v.strip()
def number(o,k,lo=0,hi=100_000_000):
    v=o.get(k)
    if type(v) is not int or not lo<=v<=hi: raise Problem(400,f'Trường {k} phải là số nguyên từ {lo} đến {hi}.')
    return v
def choice(o,k,allowed):
    v=text(o,k)
    if v not in allowed: raise Problem(400,f'Trường {k} không hợp lệ.')
    return v
def day(o,k):
    raw=text(o,k,10)
    try:
        d=date.fromisoformat(raw)
        if d.isoformat()!=raw: raise ValueError
        return d
    except ValueError: raise Problem(400,f'{k}: ngày phải theo định dạng YYYY-MM-DD.')
def get(c,table,i):
    r=c.execute(f'SELECT * FROM {table} WHERE id=?',(i,)).fetchone() # table is an internal constant
    if not r: raise Problem(404,'Không tìm thấy bản ghi.')
    return r

def save(c,table,o,i=None):
    code=text(o,'code',20).upper(); name=text(o,'name')
    if i is not None: get(c,table,i)
    if table=='vehicles':
        kind=choice(o,'kind',('Ô tô','Xe máy')); rate=number(o,'rate',1); state=choice(o,'state',('ready','maintenance','inactive'))
        if i is None: return c.execute('INSERT INTO vehicles(code,name,kind,rate,state) VALUES(?,?,?,?,?)',(code,name,kind,rate,state)).lastrowid
        if state!='ready' and c.execute("SELECT 1 FROM rentals WHERE vid=? AND status IN ('booked','out')",(i,)).fetchone(): raise Problem(409,'Xe còn phiếu đặt hoặc đang thuê.')
        c.execute('UPDATE vehicles SET code=?,name=?,kind=?,rate=?,state=? WHERE id=?',(code,name,kind,rate,state,i))
    else:
        kind=choice(o,'kind',('group','company','other'))
        if i is None: return c.execute('INSERT INTO customers(code,name,kind) VALUES(?,?,?)',(code,name,kind)).lastrowid
        c.execute('UPDATE customers SET code=?,name=?,kind=? WHERE id=?',(code,name,kind,i))
    return i

def book(c,o,user):
    v=get(c,'vehicles',number(o,'vid',1)); k=get(c,'customers',number(o,'cid',1)); a=day(o,'start'); b=day(o,'end'); t=today()
    if a<t or not 1<=(b-a).days<=365: raise Problem(400,'Ngày nhận không được ở quá khứ; thời hạn thuê từ 1 đến 365 ngày.')
    if v['state']!='ready': raise Problem(409,'Xe không sẵn sàng để đặt.')
    if c.execute("SELECT 1 FROM rentals WHERE vid=? AND status IN ('booked','out') AND start<? AND end>?",(v['id'],str(b),str(a))).fetchone(): raise Problem(409,'Xe đã có lịch trùng khoảng ngày này.')
    if c.execute("SELECT 1 FROM rentals WHERE vid=? AND status='out' AND end<?",(v['id'],str(t))).fetchone(): raise Problem(409,'Xe đang quá hạn trả.')
    return c.execute("INSERT INTO rentals(vid,cid,uid,start,end,rate,deposit,status) VALUES(?,?,?,?,?,?,?,'booked')",(v['id'],k['id'],user['id'],str(a),str(b),v['rate'],number(o,'deposit'))).lastrowid

def move(c,i,action,o):
    r=get(c,'rentals',i); d=str(today())
    if action=='handover' and r['status']=='booked':
        if not r['start']<=d<r['end']: raise Problem(409,'Chỉ giao xe trong khoảng đã đặt, không gồm ngày kết thúc.')
        if get(c,'vehicles',r['vid'])['state']!='ready' or c.execute("SELECT 1 FROM rentals WHERE vid=? AND status='out'",(r['vid'],)).fetchone(): raise Problem(409,'Xe chưa thể bàn giao.')
        c.execute("UPDATE rentals SET status='out',handed=? WHERE id=?",(d,i))
    elif action=='return' and r['status']=='out':
        late=max(0,(date.fromisoformat(d)-date.fromisoformat(r['end'])).days)*r['rate']
        c.execute("UPDATE rentals SET status='done',returned=?,late=?,extra=? WHERE id=?",(d,late,number(o,'extra'),i))
    elif action=='cancel' and r['status']=='booked': c.execute("UPDATE rentals SET status='cancelled' WHERE id=?",(i,))
    else: raise Problem(409,'Thao tác không phù hợp với trạng thái phiếu.')
    return i

def all_data(c):
    out={t:[dict(r) for r in c.execute(f'SELECT * FROM {t} ORDER BY code')] for t in ('vehicles','customers')}
    out.update(today=str(today()),rentals=[])
    for row in c.execute("""SELECT r.*,v.name AS vehicle,v.code AS vehicle_code,k.name AS customer,k.code AS customer_code,u.username AS operator FROM rentals r JOIN vehicles v ON r.vid=v.id JOIN customers k ON r.cid=k.id JOIN users u ON r.uid=u.id ORDER BY r.id DESC"""):
        r=dict(row); r['days']=(date.fromisoformat(r['end'])-date.fromisoformat(r['start'])).days
        r['base']=r['days']*r['rate']; r['total']=r['base']+r['late']+r['extra']; r['due']=max(0,r['total']-r['deposit']); r['refund']=max(0,r['deposit']-r['total'])
        r['overdue']=r['status']=='out' and r['end']<out['today']; out['rentals'].append(r)
    return out

class Web(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def respond(self,status,obj,ctype='application/json',cookie=None):
        raw=json.dumps(obj,ensure_ascii=False).encode() if ctype=='application/json' else obj
        self.send_response(status); self.send_header('Content-Type',ctype+'; charset=utf-8'); self.send_header('Content-Length',str(len(raw)))
        self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        if cookie: self.send_header('Set-Cookie',cookie)
        self.end_headers(); self.wfile.write(raw)
    def token(self):
        c=SimpleCookie(); c.load(self.headers.get('Cookie','')); return c['velogo'].value if 'velogo' in c else ''
    def json_body(self):
        if self.headers.get_content_type()!='application/json': raise Problem(415,'Yêu cầu dữ liệu JSON.')
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=16000: raise Problem(413,'Kích thước dữ liệu không hợp lệ.')
            o=json.loads(self.rfile.read(n))
            if not isinstance(o,dict): raise ValueError
            return o
        except (ValueError,UnicodeError,RecursionError): raise Problem(400,'JSON không hợp lệ.')
    def do_GET(self): self.run(False)
    def do_POST(self): self.run(True)
    def run(self,write):
        try: self.route(write,urlsplit(self.path).path)
        except Problem as e: self.respond(e.status,{'error':str(e)})
        except sqlite3.IntegrityError: self.respond(409,{'error':'Mã đã tồn tại hoặc dữ liệu xung đột.'})
        except sqlite3.OperationalError: self.respond(503,{'error':'Không thể truy cập dữ liệu lúc này. Hãy thử lại.'})
        except (BrokenPipeError,ConnectionResetError): pass
    def route(self,write,path):
        assets={'/':('index.html','text/html'),'/style.css':('style.css','text/css'),'/ui.js':('ui.js','text/javascript')}
        if not write and path in assets:
            file,ctype=assets[path]; return self.respond(200,(ROOT/file).read_bytes(),ctype)
        if not path.startswith('/api/'): raise Problem(404,'Không tìm thấy trang.')
        o=self.json_body() if write else {}; token=self.token(); now=int(time.time()); cookie=None; status=200
        if write and path=='/api/login':
            name=text(o,'username',40); pw=o.get('password')
            if not isinstance(pw,str) or not 1<=len(pw)<=200: raise Problem(400,'Mật khẩu không hợp lệ.')
            with db() as c: row=c.execute('SELECT * FROM users WHERE username=?',(name,)).fetchone()
            check=hash_pw(pw,row['salt'] if row else bytes(16))
            if not row or not hmac.compare_digest(check,row['digest']): raise Problem(401,'Sai tài khoản hoặc mật khẩu.')
            new=secrets.token_urlsafe(32); csrf=secrets.token_urlsafe(24)
            with db(True) as c:
                c.execute('DELETE FROM sessions WHERE expiry<=? OR token=?',(now,token)); c.execute('INSERT INTO sessions VALUES(?,?,?,?)',(new,row['id'],csrf,now+28800))
            cookie=f'velogo={new}; Path=/; HttpOnly; SameSite=Strict; Max-Age=28800'; out={'username':name,'role':row['role'],'csrf':csrf}
        else:
            with db(write) as c:
                u=c.execute('SELECT u.id,u.username,u.role,s.csrf FROM sessions s JOIN users u ON s.uid=u.id WHERE token=? AND expiry>?',(token,now)).fetchone()
                if not u: raise Problem(401,'Vui lòng đăng nhập.')
                if write and self.headers.get('X-CSRF','')!=u['csrf']: raise Problem(403,'Phiên gửi không hợp lệ.')
                parts=path[5:].split('/'); key=parts[0]
                if not write and parts==['me']: out=dict(u)
                elif not write and parts==['data']: out=all_data(c)
                elif write and parts==['logout']:
                    c.execute('DELETE FROM sessions WHERE token=?',(token,)); cookie='velogo=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0'; out={'ok':True}
                elif write and key in ('vehicles','customers','rentals'):
                    if u['role']=='viewer' or key=='vehicles' and u['role']!='admin': raise Problem(403,'Tài khoản không có quyền ghi.')
                    i=None
                    if len(parts)>1:
                        if not parts[1].isascii() or not parts[1].isdigit() or len(parts[1])>9: raise Problem(404,'Mã đường dẫn không hợp lệ.')
                        i=int(parts[1])
                    if key in ('vehicles','customers') and len(parts)<=2: out={'id':save(c,key,o,i)}; status=201 if i is None else 200
                    elif parts==['rentals']: out={'id':book(c,o,u)}; status=201
                    elif key=='rentals' and len(parts)==3 and parts[2] in ('handover','return','cancel'): out={'id':move(c,i,parts[2],o)}
                    else: raise Problem(404,'Không tìm thấy chức năng.')
                else: raise Problem(404,'Không tìm thấy chức năng.')
        self.respond(status,out,cookie=cookie)

def main():
    ap=argparse.ArgumentParser(description='VeloGo – demo quản lý cho thuê phương tiện')
    ap.add_argument('--demo',action='store_true'); ap.add_argument('--host',default='127.0.0.1'); ap.add_argument('--port',type=int,default=8000)
    a=ap.parse_args(); init(a.demo)
    with ThreadingHTTPServer((a.host,a.port),Web) as server:
        print(f'VeloGo: http://{a.host}:{a.port}',flush=True)
        try: server.serve_forever()
        except KeyboardInterrupt: pass
if __name__=='__main__': main()
