import json,urllib.request,time
def call(cmd,params=None,timeout=10):
    r=urllib.request.Request('http://127.0.0.1:9788/command',json.dumps({'cmd':cmd,'params':params or {}}).encode(),{'Content-Type':'application/json'})
    try: return json.load(urllib.request.urlopen(r,timeout=timeout))
    except urllib.error.HTTPError as e: return {'http':e.code,'body':e.read().decode()[:600]}
def events():
    return json.load(urllib.request.urlopen('http://127.0.0.1:9788/events',timeout=5))
