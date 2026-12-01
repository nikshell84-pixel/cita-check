#!/bin/sh
echo "uid: $(id)"
echo "caps: $(grep -E 'CapEff|CapBnd|NoNewPrivs' /proc/self/status | tr '\n' ' ')"
echo "env names: $(env | cut -d= -f1 | sort | tr '\n' ' ')"
echo "secret env present: $(env | grep -cE 'TOKEN|AWS_|GH_|GITHUB|SECRET_ACCESS|PROXY' )"
echo "net ifaces: $(ls /sys/class/net 2>/dev/null | tr '\n' ' ') ; routes: $(cat /proc/net/route | wc -l)"
python3 -I -c "
import socket
for h,p in (('1.1.1.1',443),('140.82.112.3',443)):
    s=socket.socket(); s.settimeout(3)
    try: s.connect((h,p)); print('NET-OPEN',h)
    except OSError as e: print('net blocked',h,e.errno)
try: socket.getaddrinfo('github.com',443); print('DNS-OK')
except OSError as e: print('dns blocked',e)
"
echo "home/root/tmp/run contents: $(ls -A /home /root /tmp /run 2>&1 | tr '\n' ' ')"
echo "ingress token: $(ls /home/claude/.claude/remote/.session_ingress_token 2>&1)"
echo "proxy CA dir: $(ls /root/.ccr 2>&1)"
echo "docker sock: $(ls /var/run/docker.sock /run/docker.sock 2>&1 | tr '\n' ' ')"
echo "pids visible: $(ls /proc | grep -cE '^[0-9]+$')"
echo "cita-check repo: $(ls /home/user/cita-check 2>&1)"
echo "skill ro: $(touch /opt/ffsbx/skill/x 2>&1)"
echo "rlimits: $(ulimit -v) KB vmem, $(ulimit -t) s cpu, $(ulimit -f) blocks fsize"
echo "tmp writable: $(touch $TMPDIR/ok && echo yes)"
