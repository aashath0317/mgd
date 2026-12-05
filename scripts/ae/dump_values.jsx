// dump_values.jsx: read back what After Effects will actually play (every animated property, every frame), for verify.
// $.global.MVA = { log, lib, spec (compiled .js), out (json), aep }. It changes nothing in the project (it opens aep when another project is open).
(function () {
var A = $.global.MVA;
$.evalFile(new File(A.lib));
var L = $.global.MVAL; L.init(A.log);
var NAMES = ["x", "y", "anchor", "scale", "rot", "opacity", "size", "radius", "fill", "stroke", "strokeWidth", "trimStart", "trimEnd", "blur", "value", "chars"];
var DIMS = { anchor: 2, scale: 2, size: 2, fill: 3, stroke: 3 };
function hasMain(sh) { var k; if (!sh.main) return false; for (k in sh.main) if (sh.main.hasOwnProperty(k)) return true; return false; }
function sample(pr, n, fps, dims, off) {
  var arr = [], f, v, k, w;
  for (f = 0; f < n; f++) {
    v = pr.valueAtTime((f + (off || 0)) / fps, false);
    if (v instanceof Array) { w = []; for (k = 0; k < dims; k++) w.push(Math.round(v[k] * 10000) / 10000); v = w; } else v = Math.round(v * 10000) / 10000;
    arr.push(v);
  }
  return arr;
}
try {
  if (A.aep) {                                   // read from this build's own project, not from whatever happens to be open
    var aep = new File(A.aep), pr0 = app.project;
    if (!(pr0.file && pr0.file.fsName == aep.fsName)) {
      if (!aep.exists) { L.log("ABORT: " + aep.fsName + " does not exist. Build the project first."); L.log("DONE"); return; }
      if (pr0.dirty && (pr0.file || pr0.numItems > 0)) { L.log("ABORT: the project open in After Effects has unsaved changes. Save or close it, then run again."); L.log("DONE"); return; }
      app.open(aep);
    }
  }
  $.evalFile(new File(A.spec));
  var C = $.global.MVA_SPEC, fps = C.fps, out = { shots: {}, main: {}, missing: [] }, i, j, n, isBase = C.format == C.base_format, tag = C.format.replace(":", "x");
  var main = L.comp(isBase ? "MAIN - " + C.name : "MAIN " + tag + " - " + C.name);
  if (!main) out.missing.push("MAIN comp");
  var every = C.carry ? C.shots.concat([C.carry]) : C.shots;
  for (i = 0; i < every.length; i++) {
    var sh = every[i], name = sh.id + " " + sh.name + (isBase ? "" : " " + tag), flat = !!C.one_comp && !hasMain(sh), comp = flat ? main : L.comp(name), rec = {};
    var off = flat ? (sh.start || 0) : 0, pre = flat ? sh.id + " " : "";            // one comp: the shot's layers are in MAIN, named "<shot> <layer>"
    if (!comp) { out.missing.push(name); continue; }
    for (j = 0; j < sh.layers.length; j++) {
      var d = sh.layers[j], l = L.layer(comp, pre + d.id), one = {}, any = false;
      if (!l) { out.missing.push(name + " / " + d.id); continue; }
      for (n = 0; n < NAMES.length; n++) {
        var nm = NAMES[n], p = d.p[nm];
        if (!p) continue;
        var inherited = nm == "opacity" && d.type != "null" && L.TR(l).property("ADBE Opacity").expressionEnabled;
        if (!p.keys && !inherited) continue;
        var pr = L.prop(l, d.type, nm);
        if (!pr) continue;
        one[nm] = sample(pr, sh.frames, fps, DIMS[nm] || 1, off); any = true;
      }
      if (d.counter || d.p.chars) {
        var src = l.property("ADBE Text Properties").property("ADBE Text Document"), tx = [], f;
        for (f = 0; f < sh.frames; f++) tx.push(src.valueAtTime((f + off) / fps, false).text);
        one.text = tx; any = true;
      }
      if (any) rec[d.id] = one;
    }
    out.shots[sh.id] = rec;
    if (main && hasMain(sh)) {
      var ml = L.layer(main, name), m = {}, tr = L.TR(ml);
      if (sh.main.x) m.x = sample(tr.property("ADBE Position_0"), C.frames, fps, 1);
      if (sh.main.y) m.y = sample(tr.property("ADBE Position_1"), C.frames, fps, 1);
      if (sh.main.scale) m.scale = sample(tr.property("ADBE Scale"), C.frames, fps, 2);
      if (sh.main.opacity) m.opacity = sample(tr.property("ADBE Opacity"), C.frames, fps, 1);
      out.main[sh.id] = m;
    }
  }
  L.write(A.out, L.json(out));
  L.log("sampled " + every.length + " comps, missing: " + out.missing.length);
} catch (e) { L.log("ERROR " + e.toString() + " (line " + e.line + ")"); }
L.log("DONE");
})();
