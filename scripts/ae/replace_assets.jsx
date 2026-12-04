// replace_assets.jsx: swap asset-slot placeholders for real images (and back).
// $.global.MVA = { log, lib, aep, items: [{name: "PHOTO_avatar_01", file: ".../assets/placed/PHOTO_avatar_01.png"}], restore: ["LOGO_main"] }
// Only the inside of each slot comp changes. Masks, rings, glows, shadows and keyframes sit on the layers that use the
// slot, so they are untouched. Run it again any time: it replaces the image it placed before.
(function () {
var A = $.global.MVA;
$.evalFile(new File(A.lib));
var L = $.global.MVAL; L.init(A.log);
try {
  app.beginSuppressDialogs();
  var aep = new File(A.aep), p = app.project, i, c, r, done = 0;
  var mine = p.file && p.file.fsName == aep.fsName;
  if (p.dirty && (p.file || p.numItems > 0)) { L.log("ABORT: the project open in After Effects has unsaved changes. Save or close it, then run again."); L.log("DONE"); return; }
  if (!mine) { if (!aep.exists) { L.log("ABORT: " + aep.fsName + " does not exist. Build the project first."); L.log("DONE"); return; } app.open(aep); }
  var folder = L.folder("04 Assets");
  for (i = 0; i < A.items.length; i++) {
    c = L.comp(A.items[i].name);
    if (!c) { L.log("  " + A.items[i].name + ": NO SUCH SLOT in the project"); continue; }
    r = L.placeImage(c, A.items[i].file, folder);
    L.log("  " + A.items[i].name + ": placed " + r.w + "x" + r.h + " at " + Math.round(r.scale * 10) / 10 + " % in a " + c.width + "x" + c.height + " slot, used by " + c.usedIn.length + " comp(s)");
    done++;
  }
  for (i = 0; A.restore && i < A.restore.length; i++) {
    c = L.comp(A.restore[i]);
    if (c) L.log("  " + A.restore[i] + ": back to the placeholder (" + L.clearImage(c) + " image removed)");
  }
  app.project.save();
  L.log("replaced " + done + " of " + A.items.length + ", project saved");
} catch (e) {
  L.log("ERROR " + e.toString() + " (line " + e.line + ")");
  try { app.project.close(CloseOptions.DO_NOT_SAVE_CHANGES); app.newProject(); } catch (e2) {}
}
try { app.endSuppressDialogs(false); } catch (e3) {}
L.log("DONE");
})();
