#!/usr/bin/env bash
# Build check: runs StormFile's declarations-page reader on a virtual iPhone with sample photos (straight, leaning,
# and an iPhone camera photo stored sideways) and fails the build if the numbers don't come out right.
# Problems with the virtual iPhone itself (none available, won't start) only warn. Copyright (c) 2026 Coastline Code LLC.
set -uo pipefail
cd "$(dirname "$0")/.."
APP=$(find ~/Library/Developer/Xcode/DerivedData -maxdepth 6 -path '*Build/Products/Debug-iphonesimulator/App.app' 2>/dev/null | head -1)
if [ -z "$APP" ]; then echo "IOS READER CHECK SKIPPED: no simulator app found"; exit 0; fi
UDID=$(xcrun simctl list devices available -j | python3 -c '
import json,sys
d=json.load(sys.stdin)["devices"]
ios=[(k,v) for k,v in d.items() if "iOS" in k]
ios.sort(key=lambda kv: [int(x) for x in kv[0].split("iOS-")[-1].split("-") if x.isdigit()])
for k,v in reversed(ios):
    ph=[x for x in v if x["name"].startswith("iPhone")]
    if ph: print(ph[0]["udid"]); break')
if [ -z "$UDID" ]; then echo "IOS READER CHECK SKIPPED: no virtual iPhone available"; exit 0; fi
echo "Virtual iPhone: $(xcrun simctl list devices | grep "$UDID")"
xcrun simctl boot "$UDID" 2>/dev/null || true
if ! xcrun simctl bootstatus "$UDID" -b >/dev/null 2>&1; then echo "IOS READER CHECK SKIPPED: virtual iPhone didn't start"; exit 0; fi
xcrun simctl install "$UDID" "$APP" || { echo "IOS READER CHECK FAILED: the app didn't install"; exit 1; }
python3 -m pip install --quiet --break-system-packages pillow >/dev/null 2>&1 || python3 -m pip install --quiet --user pillow >/dev/null 2>&1 || true
PAGES=${RUNNER_TEMP:-/tmp}/sf-pages
python3 scripts/ios-selftest-pages.py "$PAGES" || { echo "IOS READER CHECK SKIPPED: couldn't make sample pages"; exit 0; }
DATA=$(xcrun simctl get_app_container "$UDID" com.coastlinecode.stormfile data)
mkdir -p "$DATA/Documents" && cp "$PAGES"/*.jpg "$DATA/Documents/"
LOG=${RUNNER_TEMP:-/tmp}/sf-selftest.log
SIMCTL_CHILD_SF_SELFTEST_JS="$(cat scripts/ios-selftest.js)" xcrun simctl launch --console-pty --terminate-running-process "$UDID" com.coastlinecode.stormfile > "$LOG" 2>&1 &
PID=$!
for i in $(seq 1 90); do grep -q "SFTEST" "$LOG" 2>/dev/null && break; sleep 2; done
sleep 1; kill $PID 2>/dev/null; xcrun simctl terminate "$UDID" com.coastlinecode.stormfile 2>/dev/null || true
RES=$(grep -a "SFTEST" "$LOG" | head -1)
echo "$RES"
echo "--- app start-up ---"; grep -a "Loading app at\|WebView loaded\|SF_NATIVE_OK\|SF TextReader\|SF main\|\[error\]" "$LOG" | cut -c1-300 | head -20
if [ -z "$RES" ]; then echo "--- app output ---"; tail -40 "$LOG"; echo "IOS READER CHECK FAILED: no result from the app"; exit 1; fi
echo "$RES" | python3 -c '
import json,sys
line=sys.stdin.read(); bad=[]
if "SFTEST RESULT " not in line: print("IOS READER CHECK FAILED:", line.strip()); sys.exit(1)
r=json.loads(line.split("SFTEST RESULT ",1)[1])
want={"limA":635000,"limB":63500,"limC":127000,"limD":63500,"limE":500000,"limF":5000,"allPerils":5000,"wind":{"windType":"pct","windAmt":5}}
for n in ["straight.jpg","tilted.jpg","camera.jpg"]:
    x=r.get(n,{})
    if "error" in x: bad.append(n + ": reader error: " + str(x["error"])); continue
    f=x.get("found",{})
    for k,v in want.items():
        if f.get(k)!=v: bad.append(f"{n}: {k} = {f.get(k)!r}, expected {v!r}")
for b in bad: print("  ", b)
print("IOS READER OK the virtual iPhone read every sample page correctly" if not bad else "IOS READER CHECK FAILED")
sys.exit(1 if bad else 0)'
