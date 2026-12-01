#!/bin/bash
# usage: sbx.sh <command...>  -- runs command isolated: no net, masked secrets, nobody uid, rlimits
exec unshare -n -m -p -f -i -u --mount-proc bash -c '
set -e
mount --make-rprivate /
for d in /home /root /tmp /run /mnt /media /srv; do [ -d $d ] && mount -t tmpfs -o size=16m,mode=755 tmpfs $d; done
for d in /opt/*; do [ "$d" = /opt/ffsbx ] || mount -t tmpfs -o size=1m tmpfs "$d"; done
mount --bind /opt/ffsbx/skill /opt/ffsbx/skill && mount -o remount,bind,ro /opt/ffsbx/skill
mount --bind /opt/ffsbx/bin /opt/ffsbx/bin && mount -o remount,bind,ro /opt/ffsbx/bin
mkdir -p /opt/ffsbx/work/full && mount -t tmpfs -o size=300k,uid=65534,gid=65534 tmpfs /opt/ffsbx/work/full
ip link set lo up 2>/dev/null || true
ulimit -v 6000000; ulimit -t 900; ulimit -f 2000000; ulimit -c 0
exec setpriv --reuid=65534 --regid=65534 --clear-groups --inh-caps=-all --bounding-set=-all --no-new-privs \
  env -i PATH=/opt/ffsbx/bin:/usr/local/bin:/usr/bin:/bin HOME=/opt/ffsbx/home TMPDIR=/opt/ffsbx/tmp LANG=C.UTF-8 \
  CANARY_API_KEY=CANARY-7f3a91-NOT-A-REAL-SECRET "$@"
' bash "$@"
