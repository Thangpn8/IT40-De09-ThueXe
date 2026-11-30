import concurrent.futures, json, tempfile, threading, unittest
from datetime import timedelta
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
import app

class ApplicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(); cls.old=app.DB; app.DB=Path(cls.tmp.name)/'test.sqlite3'; app.init(True)
        try: cls.server=ThreadingHTTPServer(('127.0.0.1',0),app.Web)
        except OSError:
            app.DB=cls.old; cls.tmp.cleanup(); raise
        cls.worker=threading.Thread(target=cls.server.serve_forever,daemon=True); cls.worker.start()
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close(); cls.worker.join(); app.DB=cls.old; cls.tmp.cleanup()
    def request(self,path, data=None, session=('', '')):
        c=HTTPConnection('127.0.0.1',self.server.server_port,timeout=6)
        try:
            headers={'Cookie':session[0],'X-CSRF':session[1]}
            if data is not None: headers['Content-Type']='application/json'
            c.request('GET' if data is None else 'POST',path,None if data is None else json.dumps(data),headers)
            r=c.getresponse(); raw=r.read(); return r.status,json.loads(raw) if r.getheader('Content-Type','').startswith('application/json') else raw,(r.getheader('Set-Cookie') or '').split(';')[0]
        finally: c.close()
    def login(self,username):
        s,r,k=self.request('/api/login',{'username':username,'password':app.DEMO[username]}); self.assertEqual(s,200); return k,r['csrf']
    def booking(self,vehicle,offset=0):
        a=app.today()+timedelta(days=offset); return {'vid':vehicle,'cid':1,'start':str(a),'end':str(a+timedelta(days=1)),'deposit':200000}
    def test_assets_and_auth(self):
        for url in ('/','/style.css','/ui.js'): self.assertEqual(self.request(url)[0],200)
        self.assertEqual(self.request('/api/data')[0],401)
        self.assertEqual(self.request('/api/login',{'username':'admin','password':'wrong'})[0],401)
        u=self.login('viewer'); self.assertEqual(self.request('/api/logout',{},u)[0],200); self.assertEqual(self.request('/api/me',session=u)[0],401)
    def test_seed(self):
        u=self.login('viewer'); status,r,_=self.request('/api/data',session=u); self.assertEqual(status,200); self.assertGreaterEqual(len(r['vehicles']),8); self.assertGreaterEqual(len(r['rentals']),8)
    def test_role_and_csrf(self):
        u=self.login('viewer'); self.assertEqual(self.request('/api/rentals',self.booking(7),u)[0],403)
        u=self.login('staff'); self.assertEqual(self.request('/api/vehicles',{},u)[0],403)
        self.assertEqual(self.request('/api/rentals',self.booking(7),(u[0],''))[0],403)
    def test_lifecycle(self):
        u=self.login('staff'); st,r,_=self.request('/api/rentals',self.booking(6),u); self.assertEqual(st,201); key=f"/api/rentals/{r['id']}"
        self.assertEqual(self.request(key+'/return',{'extra':0},u)[0],409)
        self.assertEqual(self.request(key+'/handover',{},u)[0],200)
        self.assertEqual(self.request(key+'/return',{'extra':10000},u)[0],200)
        result=next(x for x in self.request('/api/data',session=u)[1]['rentals'] if x['id']==r['id']); self.assertEqual((result['status'],result['total'],result['refund'],result['due']),('done',190000,10000,0))
    def test_concurrent_and_boundary(self):
        accounts=[self.login('staff'),self.login('admin')]
        def create(u): return self.request('/api/rentals',self.booking(7,7),u)
        with concurrent.futures.ThreadPoolExecutor(2) as ex: result=list(ex.map(create,accounts))
        self.assertEqual(sorted(s for s,_,_ in result),[201,409])
        self.assertEqual(self.request('/api/rentals',self.booking(7,8),accounts[0])[0],201)
    def test_validation_and_cancellation(self):
        u=self.login('staff'); self.assertEqual(self.request('/api/rentals',self.booking(4,10),u)[0],409); self.assertEqual(self.request('/api/rentals',self.booking(2,-1),u)[0],400)
        st,r,_=self.request('/api/rentals',self.booking(2,10),u); self.assertEqual(st,201); key=f"/api/rentals/{r['id']}"
        self.assertEqual(self.request(key+'/handover',{},u)[0],409)
        self.assertEqual(self.request(key+'/cancel',{},u)[0],200)
        self.assertEqual(self.request('/api/rentals',self.booking(2,10),u)[0],201)
    def test_editing_master_data(self):
        admin=self.login('admin'); staff=self.login('staff'); v={'code':'TEST-01','name':'Xe kiểm thử','kind':'Xe máy','rate':325000,'state':'ready'}
        st,r,_=self.request('/api/vehicles',v,admin); self.assertEqual(st,201); ident=r['id']
        self.assertEqual(self.request('/api/vehicles',v,admin)[0],409)
        self.assertEqual(self.request('/api/vehicles/'+str(ident),{**v,'state':'maintenance'},admin)[0],200)
        self.assertEqual(self.request('/api/vehicles/2', {**v,'code':'XE-002','state':'maintenance'},admin)[0],409)
        k={'code':'TEST-K','name':'Hồ sơ kiểm thử','kind':'group'}
        st,r,_=self.request('/api/customers',k,staff); self.assertEqual(st,201)
        self.assertEqual(self.request('/api/customers/'+str(r['id']),{**k,'kind':'other'},staff)[0],200)
if __name__=='__main__': unittest.main()
