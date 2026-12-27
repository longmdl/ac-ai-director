import json,sys,ctl
print(json.dumps(ctl.call(sys.argv[1],json.loads(sys.argv[2]) if len(sys.argv)>2 else {}))[:1500])
