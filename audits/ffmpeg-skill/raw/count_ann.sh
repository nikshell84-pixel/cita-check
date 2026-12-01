#!/bin/sh
cd /opt/ffsbx/work/root
printf '%s\n%s\n' '{"jsonrpc":"2.0","id":0,"method":"initialize","params":{}}' '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | FFMPEG_SKILL_MCP_FULL=1 python3 /opt/ffsbx/skill/mcp/server.py | python3 -I -c "
import sys,json
for l in sys.stdin:
    d=json.loads(l)
    if d.get('id')==1:
        t=d['result']['tools'];ro=[x['name'] for x in t if x['annotations']['readOnlyHint']]
        print('total',len(t),'readOnly',len(ro),ro,'destructive',sum(x['annotations']['destructiveHint'] for x in t))
"
