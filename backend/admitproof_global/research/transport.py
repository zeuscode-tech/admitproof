"""No general-purpose URL endpoint: call only after looking up an approved institutional origin.
One HTTPS GET pinned to a numeric public DNS result, validated TLS hostname, no proxy/redirects.
The subprocess time limit also bounds blocking DNS or a server dripping response bytes.
"""
from __future__ import annotations
import http.client
import ipaddress
import multiprocessing as mp
import re
import socket
import ssl
from dataclasses import dataclass
from urllib.parse import urlsplit, urljoin, unquote

MAX_BYTES = 384 * 1024
ROBOTS_BYTES = 64 * 1024
USER_AGENT = 'AdmitProofResearch'
WALL_SECONDS = 4.0

class Refused(Exception):
    """Contains an enum, never a submitted URL or server error body."""

@dataclass(frozen=True)
class Reply:
    status: int
    body: bytes = b''
    reason: str = ''


def origin(url: str) -> str:
    if not isinstance(url,str) or not 1 < len(url) <= 640 or not url.isascii() or any(ord(c)<33 or ord(c)>126 for c in url):
        raise Refused('unsafe_url')
    try: p = urlsplit(url); host = p.hostname
    except ValueError: raise Refused('unsafe_url') from None
    if (p.scheme != 'https' or not host or p.netloc != host or not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?',host)
        or len(host)>253 or host.endswith(('.internal','.localhost','.local','.test','.invalid','.example','.onion'))
        or p.query or p.fragment or '?' in url or '#' in url or '\\' in url):
        raise Refused('unsafe_url')
    path = p.path or '/'
    if (not path.startswith('/') or path.startswith('//') or re.search(r'[^A-Za-z0-9_./~%+-]|%(?![0-9a-fA-F]{2})',path)
        or re.search(r'%(?:2f|5c|25|3f|23|0[0-9a-f]|1[0-9a-f]|7f)',path,re.I)
        or any(part in ('.','..') for part in unquote(path).split('/'))):
        raise Refused('unsafe_path')
    return 'https://'+host


def same_origin_admission_link(base: str, href: str) -> str | None:
    if (not isinstance(href,str) or len(href)>512 or '\\' in href or '?' in href or '#' in href or href.startswith('//')
        or any(ord(c)<33 for c in href) or '..' in href.split('/')): return None
    try:
        url=urljoin(base,href)
        if origin(url)!=origin(base): return None
    except (ValueError,Refused): return None
    path=urlsplit(url).path.lower()
    if not re.search(r'admi[st]|apply|applicat|entry-require|entry_require|undergraduate|postgraduate|international-student|scholarship|tuition|funding|study/',path): return None
    if re.search(r'(?:^|/)(?:admin|api|account|auth|login|logout|signin|register|payment|checkout|submit|upload|delete|unsubscribe|manage|wp-admin|wp-json)(?:/|$)',path): return None
    if re.search(r'\.[a-z0-9]{1,7}$',path) and not re.search(r'\.(?:s?html?|aspx?|php)$',path): return None
    return url


def addresses(host):
    try: answers=socket.getaddrinfo(host,443,type=socket.SOCK_STREAM,proto=socket.IPPROTO_TCP)
    except OSError: raise Refused('dns_unavailable') from None
    valid=[]
    for family,_,_,_,addr in answers:
        if family not in (socket.AF_INET,socket.AF_INET6): raise Refused('non_public_address')
        try: ip=ipaddress.ip_address(addr[0])
        except ValueError: raise Refused('non_public_address') from None
        if getattr(ip,'scope_id',None): raise Refused('non_public_address')
        if isinstance(ip,ipaddress.IPv6Address) and (ip.sixtofour or ip.teredo or ip.ipv4_mapped): raise Refused('non_public_address')
        if not ip.is_global or ip.is_reserved or ip.is_multicast or ip.is_loopback or ip.is_link_local or ip.is_unspecified: raise Refused('non_public_address')
        if (family,addr) not in valid: valid.append((family,addr))
    if not valid: raise Refused('dns_unavailable')
    return valid

class _Pinned(http.client.HTTPSConnection):
    def __init__(self,host,address):
        super().__init__(host,443,timeout=2.7,context=ssl.create_default_context()); self.address=address
    def connect(self):
        family,addr=self.address
        raw=socket.socket(family,socket.SOCK_STREAM,socket.IPPROTO_TCP)
        try:
            raw.settimeout(2.7); raw.connect(addr)
            if ipaddress.ip_address(raw.getpeername()[0])!=ipaddress.ip_address(addr[0]): raise Refused('peer_mismatch')
            self.sock=self._context.wrap_socket(raw,server_hostname=self.host)
        except BaseException:
            raw.close(); raise


def direct(url: str, allowed_origin: str, robots:bool=False) -> Reply:
    if origin(url)!=allowed_origin or robots and url!=allowed_origin+'/robots.txt': raise Refused('unapproved_origin')
    p=urlsplit(url); conn=_Pinned(p.hostname,addresses(p.hostname)[0]); cap=ROBOTS_BYTES if robots else MAX_BYTES
    try:
        conn.request('GET',p.path or '/',headers={'Host':p.hostname,'User-Agent':USER_AGENT+'/3.0 (public admission evidence research)','Accept':'text/plain' if robots else 'text/html,application/xhtml+xml','Accept-Encoding':'identity','Connection':'close'})
        res=conn.getresponse(); status=res.status
        if status!=200: return Reply(status,reason='redirect_not_followed' if 300<=status<400 else 'http_non_200')
        media=(res.getheader('Content-Type') or '').split(';')[0].strip().lower()
        if media not in (('text/plain',) if robots else ('text/html','application/xhtml+xml')): return Reply(status,reason='unsupported_media')
        if (res.getheader('Content-Encoding') or 'identity').lower().strip()!='identity': return Reply(status,reason='unsupported_encoding')
        length=res.getheader('Content-Length')
        if length is not None and (not length.isdecimal() or len(length)>9 or int(length)>cap): return Reply(status,reason='body_too_large_or_invalid')
        data=res.read(cap+1)
        if len(data)>cap or length is not None and len(data)!=int(length): return Reply(status,reason='body_too_large_or_invalid')
        return Reply(status,data)
    finally: conn.close()


def _worker(pipe,url,allowed,robots):
    try:
        try: result=direct(url,allowed,robots)
        except Refused as exc: result=Reply(0,reason=str(exc))
        except (ssl.CertificateError,ssl.SSLError): result=Reply(0,reason='tls_unverified')
        except (OSError,http.client.HTTPException): result=Reply(0,reason='network_unavailable')
        except Exception: result=Reply(0,reason='transport_failed')
        pipe.send(result)
    finally: pipe.close()


def fetch(url:str,allowed_origin:str,robots=False,timeout:float=WALL_SECONDS)->Reply:
    if origin(url)!=allowed_origin: return Reply(0,reason='unapproved_origin')
    ctx=mp.get_context('spawn'); read,write=ctx.Pipe(duplex=False)
    proc=ctx.Process(target=_worker,args=(write,url,allowed_origin,robots),daemon=True)
    try:
        proc.start(); write.close()
        if read.poll(max(0,min(timeout,WALL_SECONDS))):
            try:return read.recv()
            except (EOFError,OSError):return Reply(0,reason='transport_failed')
        return Reply(0,reason='time_budget_exhausted')
    finally:
        read.close(); write.close()
        if proc.pid is not None:
            proc.join(.08)
            if proc.is_alive():proc.terminate();proc.join(.2)
            if proc.is_alive():proc.kill();proc.join(.2)
            if not proc.is_alive():proc.close()
