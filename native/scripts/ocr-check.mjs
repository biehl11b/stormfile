// Checks the declarations page reader on the virtual Android phone: draws a sample page inside the running test app,
// has the phone read it (Google ML Kit), and checks StormFile picks out the right numbers. Uses the test app's
// web debugger (only the test version allows it). Copyright (c) 2026 Coastline Code LLC.
import { execSync } from "child_process";
const sh = c => { try { return execSync(c, { encoding: "utf8" }).trim(); } catch (e) { return ""; } };
const sleep = ms => new Promise(r => setTimeout(r, ms));
const pid = sh("adb shell pidof com.coastlinecode.stormfile");
if (!pid) { console.log("OCR FAIL app not running"); process.exit(1); }
sh(`adb forward tcp:9333 localabstract:webview_devtools_remote_${pid.split(" ")[0]}`);
let pages = [];
for (let i = 0; i < 10 && !pages.length; i++) { try { pages = (await (await fetch("http://127.0.0.1:9333/json")).json()).filter(p => p.type === "page"); } catch (e) {} if (!pages.length) await sleep(2000); }
if (!pages.length) { console.log("OCR FAIL no web debugger"); process.exit(1); }
const ws = new WebSocket(pages[0].webSocketDebuggerUrl);
await new Promise((ok, no) => { ws.onopen = ok; ws.onerror = no; });
const send = (method, params) => new Promise(ok => { const id = Math.floor(Math.random() * 1e9);
  const on = e => { const m = JSON.parse(e.data); if (m.id === id) { ws.removeEventListener("message", on); ok(m); } }; ws.addEventListener("message", on);
  ws.send(JSON.stringify({ id, method, params })); });
// The page is read twice: straight, and turned 3 degrees like a photo taken by hand (the reader must straighten it).
const expr = deg => `(async()=>{ const c=document.createElement('canvas'); c.width=1240; c.height=1000; const g=c.getContext('2d');
  g.fillStyle='#fff'; g.fillRect(0,0,c.width,c.height); g.translate(620,500); g.rotate(${deg}*Math.PI/180); g.translate(-620,-500); g.fillStyle='#111'; g.font='34px sans-serif';
  [['GULF MUTUAL INSURANCE COMPANY',60,80],['HOMEOWNERS POLICY DECLARATIONS',60,135],['Policy Number: 912 345 678',60,200],['Policy Period: 06/01/2026 to 06/01/2027',60,255],
   ['Coverage A - Dwelling',60,360],['$335,000',820,360],['Coverage C - Personal Property',60,430],['$167,500',820,430],
   ['All Other Perils Deductible',60,540],['$2,500',820,540],['Hurricane Deductible',60,610],['5% of Coverage A',820,610]].forEach(([t,x,y])=>g.fillText(t,x,y));
  const r = await window.SF_NATIVE.readText(c.toDataURL('image/jpeg',0.92).split(',')[1]);
  const f = {}; window.SF_DEC.parseDec(window.SF_DEC.decRows(r.lines), 'home').forEach(x=>f[x.k]=x.val);
  return JSON.stringify({lines:r.lines.length, f}); })()`;
let ok = true;
for (const deg of [0, -3]) {
  const r = await send("Runtime.evaluate", { expression: expr(deg), awaitPromise: true, returnByValue: true });
  const v = r.result && r.result.result && r.result.result.value;
  console.log(`OCR RESULT (turned ${deg} degrees) ` + (v || JSON.stringify(r).slice(0, 400)));
  let f = {}; try { f = JSON.parse(v).f; } catch (e) {}
  ok = ok && f.limA === 335000 && f.limC === 167500 && f.allPerils === 2500 && f.wind && f.wind.windType === "pct" && f.wind.windAmt === 5 && f.renewal === "2027-06-01" && f.number === "912 345 678";
}
ws.close();
console.log(ok ? "OCR OK the phone read the sample declarations page correctly, straight and tilted" : "OCR FAIL the numbers didn't match");
process.exit(ok ? 0 : 1);
