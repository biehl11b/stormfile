// Runs inside StormFile on the virtual iPhone (build check only). Reads each sample photo the same way a photo
// chosen in the app is read (the file, then the phone's text reader), and returns what StormFile found.
// Copyright (c) 2026 Coastline Code LLC.
const out = {};
try {
  const FS = window.Capacitor.registerPlugin('Filesystem');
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
