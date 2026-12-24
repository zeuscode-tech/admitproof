"""V3-only request-size and rate bounds. No identifiers sent to tracing or providers."""
from __future__ import annotations
from collections import OrderedDict
import hashlib,os,time,threading
from starlette.responses import JSONResponse

BODY_LIMIT=96*1024
RATE_WINDOW=60
READ_LIMIT=300
WRITE_LIMIT=120

class V3Safety:
    def __init__(self,app):
        self.app=app
        self.salt=os.urandom(32)
        self.windows=OrderedDict()
        self.lock=threading.Lock()
    def allowed(self,scope,mutating):
        now=time.monotonic();client=(scope.get("client") or ("local",0))[0]
        # Ephemeral salted key only, independent from profile/session data; no logging.
        key=(hashlib.blake2b(str(client).encode(),key=self.salt,digest_size=12).digest(),mutating)
        threshold=WRITE_LIMIT if mutating else READ_LIMIT
        with self.lock:
            old,count=self.windows.pop(key,(now,0))
            if now-old>=RATE_WINDOW:old,count=now,0
            self.windows[key]=(old,count+1)
            while len(self.windows)>4096:self.windows.popitem(last=False)
            return count<threshold
    async def fail(self,scope,receive,send,status,message,headers=None):
        response=JSONResponse({"detail":message},status_code=status,headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff",**(headers or {})})
        await response(scope,receive,send)
    async def __call__(self,scope,receive,send):
        if scope["type"]!="http" or not (scope["path"]=="/v3" or scope["path"].startswith("/v3/")):
            await self.app(scope,receive,send);return
        method=scope.get("method","GET")
        mutating=method not in ("GET","HEAD","OPTIONS")
        headers={k.lower():v for k,v in scope.get("headers",())}
        if mutating and headers.get(b"sec-fetch-site",b"").lower()==b"cross-site":
            await self.fail(scope,receive,send,403,"Cross-site mutation is not permitted.");return
        if not self.allowed(scope,mutating):
            await self.fail(scope,receive,send,429,"Too many requests. Please retry shortly.",{"Retry-After":str(RATE_WINDOW)});return
        if not mutating:
            await self.app(scope,receive,send);return
        if b"content-length" in headers:
            try:n=int(headers[b"content-length"])
            except ValueError:
                await self.fail(scope,receive,send,400,"Invalid request length.");return
            if n<0 or n>BODY_LIMIT:
                await self.fail(scope,receive,send,413,"Request body exceeds the permitted size.");return
        # Read the stream itself, not just the potentially absent or false Content-Length.
        chunks=[];size=0
        while True:
            msg=await receive()
            if msg["type"]=="http.disconnect":return
            b=msg.get("body",b"");size+=len(b)
            if size>BODY_LIMIT:
                await self.fail(scope,receive,send,413,"Request body exceeds the permitted size.");return
            if b:chunks.append(b)
            if not msg.get("more_body",False):break
        body=b"".join(chunks);replayed=False
        async def replay():
            nonlocal replayed
            if not replayed:
                replayed=True
                return {"type":"http.request","body":body,"more_body":False}
            return await receive()
        await self.app(scope,replay,send)
