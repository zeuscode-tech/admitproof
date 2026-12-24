"""Conservative robots rules for our public GETs. No arbitrary regex from the remote file."""
from urllib.parse import urlsplit
from .transport import USER_AGENT

def _match(path,rule):
    # Match literal characters and '*' using bounded backtracking (no regex evaluation).
    anchored=rule.endswith('$')
    pat=rule[:-1] if anchored else rule+'*'
    i=j=0;star=-1;checkpoint=0
    while i<len(path):
        if j<len(pat) and pat[j]=='*':star=j;j+=1;checkpoint=i
        elif j<len(pat) and pat[j]==path[i]:i+=1;j+=1
        elif star>=0:checkpoint+=1;i=checkpoint;j=star+1
        else:return False
    return all(c=='*' for c in pat[j:])

def permission(txt,url):
    groups=[];agents=[];rules=[];had_directive=False
    def emit():
        if agents:groups.append((tuple(agents),tuple(rules)))
    for n,line in enumerate(txt.splitlines()):
        if n>3000 or len(line)>2048:return 'robots_too_complex'
        line=line.split('#',1)[0].strip()
        if not line or ':' not in line:continue
        key,value=line.split(':',1);key=key.strip().lower();value=value.strip()
        if key=='user-agent':
            if had_directive:emit();agents=[];rules=[];had_directive=False
            agents.append(value.lower())
        elif agents:
            had_directive=True
            if key in ('allow','disallow','crawl-delay','request-rate'):
                if len(rules)>400 or len(value)>512 or value.count('*')>24:return 'robots_too_complex'
                rules.append((key,value))
    emit()
    token=USER_AGENT.lower();applicable=[]
    for agents,rules in groups:
        strengths=[0 if a=='*' else len(a) for a in agents if a=='*' or a and a in token]
        if strengths:applicable.append((max(strengths),rules))
    if not applicable:return 'allowed'
    strength=max(n for n,_ in applicable);matches=[]
    for n,rules in applicable:
        if n!=strength:continue
        for k,v in rules:
            if k in ('crawl-delay','request-rate'):
                if k=='request-rate' or v not in ('','0','0.0'):return 'robots_rate_limit_requires_operator'
                continue
            if not v:continue
            if not v.startswith(('/','*')):return 'robots_unreadable'
            path=urlsplit(url).path or '/'
            if _match(path,v):matches.append((len(v.replace('*','').rstrip('$')),k=='allow'))
    return 'allowed' if not matches or max(matches)[1] else 'robots_disallowed'
