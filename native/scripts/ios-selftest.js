// Runs inside StormFile on the virtual iPhone (build check only). Reads each sample photo the same way a photo
// chosen in the app is read (the file, then the phone's text reader), and returns what StormFile found.
// Copyright (c) 2026 Coastline Code LLC.
const out = {};
try {
  // wait until the app has finished starting (up to 30 seconds)
  for (let i = 0; i < 60 && !(window.SF_DEC && window.SF_NATIVE && window.Capacitor); i++) await new Promise(r => setTimeout(r, 500));
  const C = window.Capacitor;
  out.app = { native: !!window.SF_NATIVE, reader: !!(window.SF_NATIVE && window.SF_NATIVE.readText), registerPlugin: typeof (C && C.registerPlugin),
    plugins: Object.keys((C && C.Plugins) || {}).sort().join(',') };
  // the same way the app reaches the phone's features (native.js)
  const FS = C.registerPlugin ? C.registerPlugin('Filesystem') : C.Plugins.Filesystem;
  for (const name of ['straight.jpg', 'tilted.jpg', 'camera.jpg']) {
    try {
      const r = await FS.readFile({ path: name, directory: 'DOCUMENTS' });
      const bin = atob(r.data), u = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i);
      const f = new File([u], name, { type: 'image/jpeg' });
      const lines = await window.SF_DEC.decReadFiles([f], () => {});
      const found = {};
      window.SF_DEC.parseDec(window.SF_DEC.decRows(lines), 'home', '').forEach(x => { found[x.k] = x.alt ? 'TWO VALUES' : x.val; });
      out[name] = { bytes: u.length, lines: lines.length, found };
    } catch (e) { out[name] = { error: String((e && (e.detail || e.message)) || e) }; }
  }
} catch (e) { out.error = String((e && e.message) || e); }
return JSON.stringify(out);
