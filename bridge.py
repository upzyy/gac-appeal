import os, threading, time, secrets, json, re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class Queue:
    def __init__(self):
        self.lock=threading.Lock()
        self.last=None
        self.job=None
        self.status='Disconnected'

    def online(self):
        return self.last is not None and time.monotonic()-self.last<22

    def push(self,action,data=None):
        with self.lock:
            if not self.online():
                return 'PC offline. Start the Windows helper, then retry.'
            if self.job and time.monotonic()<self.job[0]:
                return 'A request is already pending.'
            self.job=(time.monotonic()+18,dict(action=action,data=data))
            return 'Request sent. Check your PC. Use /pc for status.'

    def cancel(self):
        with self.lock:
            self.job=None

    def poll(self,status):
        with self.lock:
            self.last=time.monotonic()
            self.status=status
            job,self.job=self.job,None
            return job[1] if job and job[0]>self.last else {}

queue=Queue()
STATES=('Ready','GAC opened','Sign in on PC','Check form on PC','Review draft on PC','Check Windows helper')

def serve(key,port):
    if not re.fullmatch('[a-f0-9]{64}',key):
        raise ValueError('Invalid PC_KEY')
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass
        def do_POST(self):
            if self.path!='/desktop/poll' or not secrets.compare_digest(
                    self.headers.get('Authorization','').encode(),('Bearer '+key).encode()):
                return self.send_error(403)
            state=self.headers.get('X-Status','')
            if state not in STATES or self.headers.get('Content-Length')!='0':
                return self.send_error(400)
            out=json.dumps(queue.poll(state)).encode()
            self.send_response(200)
            self.send_header('Content-Type','application/json')
            self.send_header('Cache-Control','no-store')
            self.send_header('Content-Length',str(len(out)))
            self.end_headers()
            self.wfile.write(out)
    server=ThreadingHTTPServer(('0.0.0.0',port),Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server
