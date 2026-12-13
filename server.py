#!/usr/bin/env python3
import json, os, random, secrets, socket, threading, time, sys, re
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit, parse_qs
import qrcode
ROOT=Path(__file__).resolve().parent
ALL=list(range(2,10))
BASE=[('apple','Sóc nhí hái táo','Chọn quả táo có đáp án đúng để thu hoạch.','squirrel','Chọn đáp án'),('race','Đường đua siêu tốc','Tính nhẩm chính xác để xe tiến về đích.','rabbit','Đường đua'),('treasure','Truy tìm kho báu','Thu thập chìa khóa bằng những phép nhân.','squirrel','Kho báu'),('balloon','Bắn bóng thần kỳ','Chạm quả bóng mang kết quả đúng.','rabbit','Phản xạ'),('space','Du hành vũ trụ','Điền kết quả để tiếp năng lượng cho tên lửa.','robot','Điền kết quả'),('puzzle','Mảnh ghép thông minh','Ghép phép nhân với kết quả để mở mảnh ghép.','bear','Ghép cặp'),('bridge','Vượt cầu thử thách','Chọn phiến đá đúng để vượt qua dòng sông.','rabbit','Vượt cầu'),('arena','Đấu trường bảng nhân','Chinh phục các phép nhân và giành cúp vàng.','robot','Thi đua')]
DEFAULT=[dict(id=k,name=n,desc=d,template=k,mascot=m,tag=t,icon=i,published=True,tables=ALL[:]) for i,(k,n,d,m,t) in enumerate(BASE)]
PUBLIC_URL=(os.environ.get('VQB_PUBLIC_URL') or os.environ.get('RENDER_EXTERNAL_URL') or '').rstrip('/')
DATA_DIR=Path(os.environ.get('VQB_DATA_DIR') or ROOT)
DATA_DIR.mkdir(parents=True,exist_ok=True)
DATA=DATA_DIR/'games.json'
try:GAMES=json.loads(DATA.read_text(encoding='utf-8'))
except (FileNotFoundError,ValueError):GAMES=DEFAULT
ROOMS={};LOCK=threading.RLock();ADMIN_PIN=os.environ.get('VQB_ADMIN_PIN') or f'{secrets.randbelow(100000000):08d}';ADMINS={};ATTEMPTS={};MAX=40;TTL=7200
if PUBLIC_URL and (not PUBLIC_URL.startswith('https://') or not os.environ.get('VQB_ADMIN_PIN') or len(ADMIN_PIN)<16):
 raise RuntimeError('Public mode requires HTTPS URL and VQB_ADMIN_PIN of at least 16 characters.')
AV={f'avatar{i}' for i in range(12)}|{f'animal{i}' for i in range(8)}
def ms():return int(time.time()*1000)
def lan_ip():
 try:
  with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:s.connect(('192.0.2.1',80));return s.getsockname()[0]
 except OSError:return '127.0.0.1'
LAN=os.environ.get('VQB_LAN_IP') or lan_ip()
class Err(Exception):
 def __init__(self,msg,code=400):super().__init__(msg);self.code=code

def make_questions(tables,count,level):
 pool=[(a,b) for a in tables for b in range(1,11)];out=[]
 while len(out)<count:
  rnd=random.sample(pool,len(pool))
  if out and rnd[0]==out[-1] and len(rnd)>1:rnd[0],rnd[1]=rnd[1],rnd[0]
  out+=rnd[:count-len(out)]
 qs=[]
 for i,(a,b) in enumerate(out):
  c=a*b;n=3 if level=='easy' else 4;opts={c};near=[c+a,c-a,c+b,c-b,c+1,c-1,c+2,c-2,c+3];random.shuffle(near)
  for x in near:
   if 0<=x<=100:opts.add(x)
   if len(opts)>=n:break
  while len(opts)<n:opts.add(random.randint(1,90))
  choices=list(opts);random.shuffle(choices);qs.append(dict(id=i,a=a,b=b,correct=c,choices=choices))
 return qs

def new_player(d):
 n=str(d.get('name','')).strip()[:24] or 'Bạn nhỏ';a=d.get('avatar');return dict(id=secrets.token_hex(5),token=secrets.token_urlsafe(24),name=n,avatar=a if a in AV else 'animal0',index=0,correct=0,answers=[],started=None,qstart=None,finished=False,elapsed=None,left=False)
def cleanup():
 now=time.time()
 for token,expiry in list(ADMINS.items()):
  if expiry<now:ADMINS.pop(token,None)
 for ip,attempts in list(ATTEMPTS.items()):
  fresh=[x for x in attempts if now-x<60]
  if fresh:ATTEMPTS[ip]=fresh
  else:ATTEMPTS.pop(ip,None)
 for c,r in list(ROOMS.items()):
  if time.time()-r['updated']>TTL:ROOMS.pop(c,None)
def lookup(d):
 r=ROOMS.get(str(d.get('code','')))
 if not r:raise Err('Không tìm thấy phòng hoặc phòng đã hết hạn.',404)
 p=next((x for x in r['players'] if x['token']==d.get('token') and not x['left']),None)
 if not p:raise Err('Không có quyền vào phòng.',403)
 r['updated']=time.time();return r,p
def finalize(r):
 if r['status']=='playing' and all(p['finished'] or p['left'] for p in r['players']):r['status']='finished'
def answer(r,p,value):
 q=r['questions'][p['index']];ok=value==q['correct'];p['correct']+=int(ok);p['answers'].append(dict(a=q['a'],b=q['b'],id=q['id'],correct=q['correct'],answer=value,ok=ok));p['index']+=1;p['qstart']=None
 if p['index']>=r['count']:p['finished']=True;p['elapsed']=max(0,ms()-p['started']);finalize(r)
 return dict(ok=ok,answer=value,correct=q['correct'])
def state(r,p,base):
 players=[dict(id=x['id'],name=x['name'],avatar=x['avatar'],isHost=x['id']==r['host'],correct=x['correct'],index=x['index'],finished=x['finished'],elapsed=x['elapsed']) for x in r['players'] if not x['left']];q=None
 if r['status']=='playing' and not p['finished'] and p['index']<r['count']:
  src=r['questions'][p['index']];q={k:src[k] for k in ['id','a','b','choices']}
 me=dict(id=p['id'],correct=p['correct'],index=p['index'],finished=p['finished'],elapsed=p['elapsed'],question=q,deadline=(p['qstart']+r['limit']*1000 if p['qstart'] is not None and r['limit'] else None))
 if p['finished']:me['answers']=p['answers']
 return dict(code=r['code'],status=r['status'],host=p['id']==r['host'],gameId=r['game']['id'],game=r['game'],gameName=r['game']['name'],tables=r['tables'],count=r['count'],limit=r['limit'],level=r['level'],players=players,me=me,maxPlayers=MAX,joinUrl=base+'/?room='+r['code'])
def valid_game(g):
 if not isinstance(g,dict):raise Err('Dữ liệu trò chơi không hợp lệ.')
 t=next((x for x in DEFAULT if x['template']==g.get('template')),None)
 if not t:raise Err('Mẫu trò chơi không hợp lệ.')
 id=g.get('id','');name=str(g.get('name','')).strip();desc=str(g.get('desc','')).strip();tables=g.get('tables')
 if not isinstance(id,str) or not re.fullmatch(r'[A-Za-z0-9-]{1,70}',id) or not name or len(name)>70 or not desc or len(desc)>240 or not isinstance(tables,list) or not tables or any(type(x)!=int or x not in ALL for x in tables):raise Err('Kiểm tra tên, mô tả và bảng nhân.')
 return dict(**{k:t[k] for k in ('template','mascot','tag','icon')},id=id,name=name,desc=desc,tables=sorted(set(tables)),published=g.get('published') is True)
class Handler(BaseHTTPRequestHandler):
 protocol_version='HTTP/1.1'
 def send(self,body,content='application/json; charset=utf-8',code=200):
  if isinstance(body,(dict,list)):body=json.dumps(body,ensure_ascii=False,separators=(',',':')).encode('utf-8')
  elif isinstance(body,str):body=body.encode('utf-8')
  self.send_response(code);self.send_header('Content-Type',content);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('X-Robots-Tag','noindex, nofollow');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Frame-Options','DENY');self.send_header('Permissions-Policy','camera=(self), microphone=(), geolocation=()');self.end_headers();self.wfile.write(body)
 def base(self):return PUBLIC_URL or f'http://{LAN}:{self.server.server_port}'
 def do_GET(self):
  try:
   path=urlsplit(self.path)
   if path.path in ('/','/index.html'):return self.send((ROOT/'index.html').read_bytes(),'text/html; charset=utf-8')
   if path.path=='/healthz':return self.send(dict(ok=True))
   if path.path=='/api/info':
    with LOCK:return self.send(dict(app='vqb',games=[g for g in GAMES if g['published']],public=bool(PUBLIC_URL)))
   if path.path=='/api/qr':
    code=parse_qs(path.query).get('code',[''])[0]
    with LOCK:
     if code not in ROOMS:raise Err('Phòng không tồn tại.',404)
    qr=qrcode.QRCode(border=4,box_size=1);qr.add_data(self.base()+'/?room='+code);qr.make(fit=True);m=qr.get_matrix();n=len(m);p=''.join(f'M{x} {y}h1v1h-1z' for y,row in enumerate(m) for x,v in enumerate(row) if v);return self.send(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" shape-rendering="crispEdges"><rect width="{n}" height="{n}" fill="white"/><path d="{p}" fill="black"/></svg>','image/svg+xml')
   if path.path=='/favicon.ico':return self.send(b'','image/x-icon',204)
   raise Err('Không tìm thấy.',404)
  except Err as e:self.send(dict(error=str(e)),code=e.code)
  except (BrokenPipeError,ConnectionResetError):pass
  except Exception as e:print('GET:',e,file=sys.stderr);self.send(dict(error='Lỗi máy chủ.'),code=500)
 def do_POST(self):
  global GAMES
  try:
   if not self.headers.get('Content-Type','').startswith('application/json'):raise Err('Yêu cầu JSON.',415)
   length=int(self.headers.get('Content-Length','0'))
   if not 0<length<=256000:raise Err('Dữ liệu không hợp lệ.',413)
   d=json.loads(self.rfile.read(length))
   if not isinstance(d,dict):raise Err('Yêu cầu không hợp lệ.')
   path=urlsplit(self.path).path;base=self.base()
   with LOCK:
    cleanup()
    if path=='/api/admin/login':
     ip=self.client_address[0];a=[x for x in ATTEMPTS.get(ip,[]) if time.time()-x<60]
     if len(a)>=8:raise Err('Thử lại sau một phút.',429)
     if not secrets.compare_digest(str(d.get('pin','')),ADMIN_PIN):ATTEMPTS[ip]=a+[time.time()];raise Err('Mã quản trị chưa đúng.',403)
     token=secrets.token_urlsafe(32);ADMINS[token]=time.time()+8*3600;return self.send(dict(token=token,games=GAMES))
    if path=='/api/admin/games':
     if ADMINS.get(d.get('token'),0)<time.time():raise Err('Vui lòng đăng nhập lại.',403)
     arr=d.get('games')
     if not isinstance(arr,list) or len(arr)>100:raise Err('Danh sách trò chơi không hợp lệ.')
     next_games=[valid_game(x) for x in arr]
     if len({x['id'] for x in next_games})!=len(next_games) or not any(x['published'] for x in next_games):raise Err('Cần ít nhất một trò chơi đang hiển thị và ID không trùng.')
     tmp=DATA.with_suffix('.tmp');tmp.write_text(json.dumps(next_games,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(DATA);GAMES=next_games;return self.send(dict(games=GAMES))
    if path=='/api/room/create':
     if len(ROOMS)>=150:raise Err('Máy chủ đang có nhiều phòng, thử lại sau.',429)
     g=next((g for g in GAMES if g['id']==d.get('gameId') and g['published']),None)
     if not g:raise Err('Trò chơi không khả dụng.')
     ts=d.get('tables');count=d.get('count');level=d.get('level');limit=d.get('limit')
     if not isinstance(ts,list) or not ts or any(type(x)!=int or x not in g['tables'] for x in ts) or count not in (5,10,15,20) or level not in ('easy','normal','hard') or limit not in (0,15,20,30,60):raise Err('Cài đặt phòng không hợp lệ.')
     ts=sorted(set(ts));code=f'{secrets.randbelow(900000)+100000}'
     while code in ROOMS:code=f'{secrets.randbelow(900000)+100000}'
     p=new_player(d);r=dict(code=code,game=g.copy(),tables=ts,count=count,level=level,limit=limit,players=[p],host=p['id'],questions=make_questions(ts,count,level),status='waiting',updated=time.time());ROOMS[code]=r;return self.send(dict(token=p['token'],room=state(r,p,base)))
    if path=='/api/room/join':
     r=ROOMS.get(str(d.get('code','')))
     if not r:raise Err('Không tìm thấy phòng. Kiểm tra mã 6 chữ số.',404)
     if r['status']!='waiting':raise Err('Phòng đã bắt đầu hoặc kết thúc.')
     if len(r['players'])>=MAX:raise Err('Phòng đã đủ người.')
     p=new_player(d);r['players'].append(p);r['updated']=time.time();return self.send(dict(token=p['token'],room=state(r,p,base)))
    if path.startswith('/api/room/'):
     r,p=lookup(d)
     if path=='/api/room/state':return self.send(state(r,p,base))
     if path=='/api/room/start':
      if p['id']!=r['host']:raise Err('Chỉ chủ phòng được bắt đầu.',403)
      if r['status']!='waiting':raise Err('Phòng đã bắt đầu.')
      if len([x for x in r['players'] if not x['left']])<2:raise Err('Cần ít nhất 2 người chơi.')
      r['status']='playing';stamp=ms()
      for x in r['players']:x['started']=stamp;x['qstart']=stamp
      return self.send(state(r,p,base))
     if path=='/api/room/ready':
      if r['status']=='playing' and not p['finished'] and p['qstart'] is None:p['qstart']=ms()
      return self.send(state(r,p,base))
     if path=='/api/room/answer':
      if r['status']!='playing' or p['finished'] or p['qstart'] is None:raise Err('Câu hỏi không còn hiệu lực.')
      if d.get('question')!=p['index']:raise Err('Câu hỏi đã thay đổi.')
      v=d.get('answer')
      if v is not None and (type(v)!=int or not 0<=v<=100):raise Err('Đáp án không hợp lệ.')
      if r['limit'] and ms()>p['qstart']+r['limit']*1000:v=None
      f=answer(r,p,v);return self.send(dict(room=state(r,p,base),feedback=f))
     if path=='/api/room/leave':
      p['left']=True
      if r['status']=='waiting':
       r['players']=[x for x in r['players'] if not x['left']]
       if not r['players']:ROOMS.pop(r['code'],None)
       elif r['host']==p['id']:r['host']=r['players'][0]['id']
      finalize(r);return self.send(dict(ok=True))
    raise Err('Không tìm thấy.',404)
  except Err as e:self.send(dict(error=str(e)),code=e.code)
  except (ValueError,TypeError,KeyError):self.send(dict(error='Dữ liệu không hợp lệ.'),code=400)
  except (BrokenPipeError,ConnectionResetError):pass
  except Exception as e:print('POST:',e,file=sys.stderr);self.send(dict(error='Lỗi máy chủ.'),code=500)
class QuietServer(ThreadingHTTPServer):
 def handle_error(self,request,client_address):
  if isinstance(sys.exc_info()[1],(BrokenPipeError,ConnectionResetError)):return
  super().handle_error(request,client_address)

def main():
 port=int(os.environ.get('PORT') or os.environ.get('VQB_PORT','8765'));srv=QuietServer(('0.0.0.0',port),Handler)
 print('VUONG QUOC BANG NHAN - '+('PUBLIC HTTPS' if PUBLIC_URL else 'LOCAL PREVIEW'),flush=True)
 if PUBLIC_URL:print('Public URL: '+PUBLIC_URL,flush=True)
 else:print(f'Local: http://127.0.0.1:{port}; admin: {ADMIN_PIN}',flush=True)
 try:srv.serve_forever()
 except KeyboardInterrupt:pass
 finally:srv.server_close()
if __name__=='__main__':main()
