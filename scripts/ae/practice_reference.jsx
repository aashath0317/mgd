// practice_reference.jsx: put a lesson's reference clip into its practice project as the comp REFERENCE, and open the practice comp.
// Run with aectl.run_jsx; $.global.MVA = { log, aep, clip }. It only touches the practice project named in `aep`.
(function () {
var A = $.global.MVA, f = new File(A.log), NL = String.fromCharCode(10);
f.encoding = "UTF-8"; f.open("w"); f.close();
function log(s) { f.open("a"); f.write(s + NL); f.close(); }
try {
  app.beginSuppressDialogs();
  var aep = new File(A.aep), p = app.project, i, it, c, old = null, work = null;
  if (!(p.file && p.file.fsName == aep.fsName)) {
    if (p.dirty && (p.file || p.numItems > 0)) { log("ERROR the project open in After Effects has unsaved changes"); log("DONE"); return; }
    app.open(aep); p = app.project;
  }
  var clip = new File(A.clip);
  if (!clip.exists) { log("ERROR no reference clip at " + clip.fsName); log("DONE"); return; }
  for (i = 1; i <= p.numItems; i++) {
    it = p.item(i);
    if (it instanceof CompItem && it.name == "REFERENCE") old = it;
    if (it instanceof CompItem && it.name.indexOf("S01 ") == 0) work = it;
  }
  if (old) old.remove();
  it = p.importFile(new ImportOptions(clip));
  c = p.items.addComp("REFERENCE", it.width, it.height, 1, it.duration, it.frameRate);
  c.layers.add(it);
  if (work) work.openInViewer();
  p.save(aep);
  log("reference clip added: " + it.width + "x" + it.height + ", " + it.frameRate + " fps, " + it.duration + " s");
} catch (e) { log("ERROR " + e.toString() + " (line " + e.line + ")"); }
try { app.endSuppressDialogs(false); } catch (e2) {}
log("DONE");
})();
