#!/usr/bin/env bash
# Tries a few ways to mount the Mac mini's share read-only as guest and says which works.
# Changes nothing permanent: each try mounts to a temporary folder and unmounts again.
#   sudo ./test-mount.sh
set -u
SHARE="${SHARE:-//100.87.181.107/ExtHDD-8TB}"
t="$(mktemp -d)"
trap 'umount "$t" 2>/dev/null; rmdir "$t"' EXIT

echo "== installed unit"; systemctl cat mnt-exthdd.mount 2>/dev/null | grep -E '^(What|Options)='
echo "== kernel $(uname -r), cifs module: $(lsmod | grep -c '^cifs ')"

try() {
  local opts="ro,$1,uid=photosite,gid=photosite,file_mode=0444,dir_mode=0555,iocharset=utf8"
  dmesg -C 2>/dev/null
  if timeout 30 mount -t cifs "$SHARE" "$t" -o "$opts" 2>/dev/null && ls "$t/Photography/Website" >/dev/null 2>&1; then
    echo "OK    $1"; umount "$t"; return 0
  fi
  echo "fail  $1  ($(dmesg 2>/dev/null | grep -i 'cifs' | grep -viE 'enabling force|Attempting' | tail -1 | sed 's/.*VFS: //'))"
  umount "$t" 2>/dev/null; return 1
}

echo "== tries"
ok=""
for o in \
  "guest,username=guest,password=,vers=3.02,sec=ntlmssp" \
  "guest,username=guest,password=,vers=3.0,sec=ntlmssp" \
  "guest,username=guest,password=,vers=2.1,sec=ntlmssp" \
  "guest,username=guest,password=,vers=2.0,sec=ntlmssp" \
  "username=Guest,password=,vers=3.02,sec=ntlmssp" \
  "guest,vers=3.02,sec=none"; do
  try "$o" && { ok="$o"; break; }
done
echo
if [ -n "$ok" ]; then echo "WORKS: $ok"; else echo "NONE WORKED"; fi
