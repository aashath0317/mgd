// add_audio.jsx: put the sound into every MAIN comp (replacing the layers from last time):
//   one layer per sound effect ("AUDIO sfx 03 f0072 whoosh") at its own time, so each can be moved or deleted by hand,
//   "AUDIO voice" and "AUDIO music" when there are any, and the finished mix as "AUDIO mix", muted while the parts play.
// $.global.MVA = { log, lib, aep, audio, parts: [{file, start_s}], voice, music }
(function () {
var A = $.global.MVA;
$.evalFile(new File(A.lib));
var L = $.global.MVAL; L.init(A.log);
try {
  app.beginSuppressDialogs();
  var aep = new File(A.aep), p = app.project, i, j, k, n = 0;
  var mine = p.file && p.file.fsName == aep.fsName;
  if (p.dirty && (p.file || p.numItems > 0)) { L.log("ABORT: the project open in After Effects has unsaved changes. Save or close it, then run again."); L.log("DONE"); return; }
  if (!mine) app.open(aep);
  p = app.project;
  var folder = L.folder("05 Audio"), old = [];
  for (i = 1; i <= p.numItems; i++) if (p.item(i) instanceof FootageItem && p.item(i).parentFolder == folder) old.push(p.item(i));
  function imp(path) { var f = new File(path); if (!f.exists) return null; var it = p.importFile(new ImportOptions(f)); it.parentFolder = folder; return it; }
  var mix = imp(A.audio), voice = A.voice ? imp(A.voice) : null, music = A.music ? imp(A.music) : null, parts = [];
  var P = A.parts || [];
  for (k = 0; k < P.length; k++) { var it = imp(P[k].file); if (it) parts.push({ it: it, t: P[k].start_s, name: decodeURI(new File(P[k].file).name).replace(/\.wav$/i, "") }); }
  var split = parts.length > 0 || voice || music;
  for (i = 1; i <= p.numItems; i++) {
    var c = p.item(i);
    if (!(c instanceof CompItem) || c.name.indexOf("MAIN") != 0) continue;
    for (j = c.numLayers; j >= 1; j--) if (c.layer(j).name.indexOf("AUDIO") == 0) c.layer(j).remove();
    var l;
    for (k = parts.length - 1; k >= 0; k--) { l = c.layers.add(parts[k].it); l.name = "AUDIO sfx " + parts[k].name; l.startTime = parts[k].t; l.moveToEnd(); }
    if (music) { l = c.layers.add(music); l.name = "AUDIO music"; l.startTime = 0; l.moveToEnd(); }
    if (voice) { l = c.layers.add(voice); l.name = "AUDIO voice"; l.startTime = 0; l.moveToEnd(); }
    if (mix) { l = c.layers.add(mix); l.name = split ? "AUDIO mix (muted: the parts above play)" : "AUDIO mix"; l.startTime = 0; if (split) l.audioEnabled = false; l.moveToEnd(); }
    n++;
  }
  for (i = 0; i < old.length; i++) { try { if (old[i].usedIn.length == 0) old[i].remove(); } catch (e1) {} }
  p.save();
  L.log("audio added to " + n + " MAIN comp(s): " + parts.length + " effect layer(s)" + (voice ? ", voice" : "") + (music ? ", music" : "") + ", mix; project saved");
} catch (e) {
  L.log("ERROR " + e.toString() + " (line " + e.line + ")");
  try { app.project.close(CloseOptions.DO_NOT_SAVE_CHANGES); app.newProject(); } catch (e2) {}
}
try { app.endSuppressDialogs(false); } catch (e3) {}
L.log("DONE");
})();
