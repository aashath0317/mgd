// build_from_spec.jsx: compiled motion spec -> After Effects project (comps, layers, exact-ease keys, photo slots, markers).
// Run with aectl.run_jsx; $.global.MVA = { log, lib, specs: [compiled .js, base format first], aep, placed (folder), shots: [ids] or null }.
// It builds into its own project file and never touches another project: it stops if the open project has unsaved changes.
(function () {
var A = $.global.MVA;
$.evalFile(new File(A.lib));
var L = $.global.MVAL; L.init(A.log);
var log = L.log;
var K = 0.5523;                                  // circle from four bezier points
var LABEL = { rig: 1, group: 2, shape: 8, text: 5, slot: 9, matte: 11, bg: 0 };

function addRig(comp, name) {                    // an empty shape layer works as a null and adds no "Null 12" item to the project
  var l = comp.layers.addShape(); l.name = name; l.label = LABEL.group; return l;
}
function shapeLayer(comp, name) {
  var l = comp.layers.addShape(); l.name = name;
  l.property("ADBE Root Vectors Group").addProperty("ADBE Vector Group").name = "Shape";
  return l;
}
function stroke(l, col, w, cap) {
  L.contents(l).addProperty("ADBE Vector Graphic - Stroke");
  var s = L.contents(l).property("ADBE Vector Graphic - Stroke");
  s.property("ADBE Vector Stroke Color").setValue(L.rgba(col)); s.property("ADBE Vector Stroke Width").setValue(w);
  try { s.property("ADBE Vector Stroke Line Cap").setValue(cap == "butt" ? 1 : 2); s.property("ADBE Vector Stroke Line Join").setValue(2); } catch (e) {}
}
function fill(l, col) {
  L.contents(l).addProperty("ADBE Vector Graphic - Fill");
  L.contents(l).property("ADBE Vector Graphic - Fill").property("ADBE Vector Fill Color").setValue(L.rgba(col));
}
function first(p) { return p.keys ? p.keys[0].v : p.v; }
function textLayer(comp, name, str, ps, size, col, align, tracking) {
  var l = comp.layers.addText(str.length ? str : " "); l.name = name;
  var tp = l.property("ADBE Text Properties").property("ADBE Text Document"), td = tp.value;
  td.font = ps; td.fontSize = size; td.applyFill = true; td.fillColor = col; td.applyStroke = false; td.tracking = tracking || 0;
  // Japanese, Chinese, Korean: After Effects' metrics kerning pulls the characters together, the prototype sets them on their full width
  if (/[\u3000-\u9fff\uac00-\ud7af\uff00-\uffef]/.test(str)) { try { td.autoKernType = AutoKernType.NO_AUTO_KERN; } catch (eK) {} }
  td.justification = align == "center" ? ParagraphJustification.CENTER_JUSTIFY : (align == "right" ? ParagraphJustification.RIGHT_JUSTIFY : ParagraphJustification.LEFT_JUSTIFY);
  tp.setValue(td);
  if (tp.value.font != ps) log("  warning: font " + ps + " not applied on " + name + " (After Effects used " + tp.value.font + ")");
  return l;
}

// ---------------------------------------------------------------- asset slots: one comp per slot, shared by every shot and format
function buildSlot(S, C, folder, assets) {
  var c = L.comp(S.name), i, q, l;
  if (c) return c;                               // it may already hold a real image: leave it alone
  c = app.project.items.addComp(S.name, S.px[0], S.px[1], 1, Math.max(10, C.frames / C.fps + 1), C.fps); c.parentFolder = folder;
  for (i = 0; i < S.placeholder.length; i++) {
    q = S.placeholder[i];
    if (q.t == "text") {
      l = textLayer(c, "PLACEHOLDER label " + (i + 1), q.text, C.fonts[q.font].ps, q.size, q.fill, "center", 0);
      L.TR(l).property("ADBE Position").setValue([q.x, q.y]);
    } else {
      l = shapeLayer(c, "PLACEHOLDER " + (i + 1));
      if (q.t == "rect") { L.contents(l).addProperty("ADBE Vector Shape - Rect"); var r = L.contents(l).property("ADBE Vector Shape - Rect"); r.property("ADBE Vector Rect Size").setValue([q.w, q.h]); r.property("ADBE Vector Rect Roundness").setValue(q.r || 0); }
      else { L.contents(l).addProperty("ADBE Vector Shape - Ellipse"); L.contents(l).property("ADBE Vector Shape - Ellipse").property("ADBE Vector Ellipse Size").setValue([q.w, q.h]); }
      if (q.stroke) stroke(l, q.stroke, q.sw, "round");
      if (q.fill) fill(l, q.fill);
      L.TR(l).property("ADBE Position").setValue([q.x, q.y]);
    }
  }
  if (S.placed) { L.placeImage(c, A.placed + "/" + S.placed, assets); log("  " + S.name + ": placed " + S.placed); }
  return c;
}

// ---------------------------------------------------------------- one compiled layer -> one After Effects layer
function make(comp, d, C, sh) {
  var l, p = d.p, sp, v;
  if (d.type == "null") { l = addRig(comp, d.id); if (d.rig || d.cam) l.label = LABEL.rig; return l; }
  if (d.type == "slot") {
    var S = C.slots[d.slot], sc = L.comp(S.name), pw = S.px[0], ph = S.px[1];
    l = comp.layers.add(sc); l.name = d.id; l.label = LABEL.slot;
    if (d.mask.shape != "none") {
      var m = l.property("ADBE Mask Parade").addProperty("ADBE Mask Atom"), s = new Shape();
      if (d.mask.shape == "circle") {
        var rx = pw / 2, ry = ph / 2;
        s.vertices = [[rx, 0], [pw, ry], [rx, ph], [0, ry]];
        s.inTangents = [[-K * rx, 0], [0, -K * ry], [K * rx, 0], [0, K * ry]]; s.outTangents = [[K * rx, 0], [0, K * ry], [-K * rx, 0], [0, -K * ry]];
      } else {
        var r = Math.min(d.mask.radius * pw / d.w, pw / 2, ph / 2), k = K * r;
        s.vertices = [[r, 0], [pw - r, 0], [pw, r], [pw, ph - r], [pw - r, ph], [r, ph], [0, ph - r], [0, r]];
        s.inTangents = [[-k, 0], [0, 0], [0, -k], [0, 0], [k, 0], [0, 0], [0, k], [0, 0]];
        s.outTangents = [[0, 0], [k, 0], [0, 0], [0, k], [0, 0], [-k, 0], [0, 0], [0, -k]];
      }
      s.closed = true; m.property("ADBE Mask Shape").setValue(s); m.name = "Slot mask";
    }
    return l;
  }
  if (d.type == "text") {
    l = textLayer(comp, d.id, d.text.text, d.text.ps, d.text.size, first(p.fill), d.text.align, d.text.tracking); l.label = LABEL.text;
    var src = l.property("ADBE Text Properties").property("ADBE Text Document");
    if (d.counter) {
      L.prop(l, "text", "value");
      src.expression = "var v = effect(\"Value\")(1).value; var s = v.toFixed(" + d.counter.decimals + "); var p = s.split(\".\"); " +
        (d.counter.thousands ? "p[0] = p[0].replace(/\\B(?=(\\d{3})+(?!\\d))/g, " + L.json(d.counter.thousands) + "); " : "") +
        L.json(d.counter.prefix) + " + p.join(\".\") + " + L.json(d.counter.suffix) + ";";
    } else if (p.chars) {
      L.prop(l, "text", "chars");
      src.expression = "var s = " + L.json(d.text.text) + "; s.substr(0, Math.floor(effect(\"Chars\")(1).value + 0.37));";
    }
    return l;
  }
  l = shapeLayer(comp, d.id); l.label = d.matteOnly ? LABEL.matte : (d.bgfill ? LABEL.bg : (d.link ? LABEL.rig : LABEL.shape));
  if (d.type == "rect") L.contents(l).addProperty("ADBE Vector Shape - Rect");
  else if (d.type == "ellipse") L.contents(l).addProperty("ADBE Vector Shape - Ellipse");
  else {
    L.contents(l).addProperty("ADBE Vector Shape - Group");
    sp = new Shape(); sp.vertices = d.path.v; sp.inTangents = d.path.i; sp.outTangents = d.path.o; sp.closed = d.path.closed;
    L.contents(l).property("ADBE Vector Shape - Group").property("ADBE Vector Shape").setValue(sp);
    if (p.trimEnd) L.contents(l).addProperty("ADBE Vector Filter - Trim");
  }
  if (p.stroke) stroke(l, first(p.stroke), first(p.strokeWidth), d.cap);
  if (p.fill) fill(l, first(p.fill));
  return l;
}

function paletteLink(prop, name, C) {
  try { prop.expression = "comp(" + L.json(C.main_base) + ").layer(\"CONTROL\").effect(" + L.json(name) + ")(\"Color\")"; } catch (e) {}
}

function hasMain(sh) { var k; if (!sh.main) return false; for (k in sh.main) if (sh.main.hasOwnProperty(k)) return true; return false; }

// One shot's layers. In its own comp (flat = false), or straight into MAIN (flat = true): every layer is then named
// "<shot id> <layer id>", its keys are shifted to the shot's start, and it lives only for the length of the shot.
function buildShot(C, sh, comp, flat) {
  var fps = C.fps, i, d, l, by = {}, defs = {}, tr, names = ["size", "radius", "fill", "stroke", "strokeWidth", "trimStart", "trimEnd", "blur", "value", "chars"], n, pr;
  var t0 = flat ? (sh.start || 0) : 0, pre = flat ? sh.id + " " : "";
  function AP(prop, pp, conv) { L.apply(prop, pp, fps, conv, t0); }
  function span(layer, a, b) { layer.outPoint = (t0 + b) / fps; layer.inPoint = (t0 + a) / fps; layer.outPoint = (t0 + b) / fps; }
  if (!flat) {
    for (i = comp.numLayers; i >= 1; i--) comp.layer(i).remove();
    comp.duration = sh.frames / fps; if (sh.bg) comp.bgColor = sh.bg;
  }
  if (!sh.overlay) {                             // carried elements, and a shot that overlaps the one before it, have no fixed background of their own
    var bg = shapeLayer(comp, pre + "BG"); bg.label = LABEL.bg;
    L.contents(bg).addProperty("ADBE Vector Shape - Rect"); L.contents(bg).property("ADBE Vector Shape - Rect").property("ADBE Vector Rect Size").setValue([C.W, C.H]);
    fill(bg, sh.bg); L.TR(bg).property("ADBE Position").setValue([C.W / 2, C.H / 2]); bg.locked = false;
    if (flat) span(bg, 0, sh.frames);
  }
  for (i = 0; i < sh.layers.length; i++) { d = sh.layers[i]; by[d.id] = make(comp, d, C, sh); if (flat) by[d.id].name = pre + d.id; defs[d.id] = d; }
  for (i = 0; i < sh.layers.length; i++) {
    d = sh.layers[i]; l = by[d.id]; tr = L.TR(l);
    if (d.parent) l.setParentWithJump(by[d.parent]);
    tr.property("ADBE Position").dimensionsSeparated = true;
    if (d.type != "slot") AP(tr.property("ADBE Anchor Point"), d.p.anchor);
    AP(L.prop(l, d.type, "x"), d.p.x); AP(L.prop(l, d.type, "y"), d.p.y);
    if (d.type == "slot") { var k = d.w / C.slots[d.slot].px[0] * 100; tr.property("ADBE Scale").setValue([k, k]); }
    else AP(tr.property("ADBE Scale"), d.p.scale);
    AP(tr.property("ADBE Rotate Z"), d.p.rot);
    AP(tr.property("ADBE Opacity"), d.p.opacity);
    for (n = 0; n < names.length; n++) {
      var nm = names[n], p = d.p[nm];
      if (!p) continue;
      if (d.type == "text" && nm == "fill" && !p.keys) continue;               // a still colour sits in the text itself
      pr = L.prop(l, d.type, nm);
      if (d.type == "slot" && nm == "blur") { pr.setValue(p.v * C.slots[d.slot].px[0] / d.w); continue; }   // an effect works in the slot's own pixels
      AP(pr, p, L.conv(nm));
      if (!p.keys && p.pal && (nm == "fill" || nm == "stroke") && C.palette_controls) paletteLink(pr, p.pal, C);
    }
    if (d.p.blur) { try { L.fx(l, "ADBE Gaussian Blur 2", "Blur").property("ADBE Gaussian Blur 2-0003").setValue(0); } catch (e1) {} }
    if (d.shadow) {
      var fx = L.fx(l, "ADBE Drop Shadow", "Shadow"), op = fx.property("ADBE Drop Shadow-0002");
      fx.property("ADBE Drop Shadow-0001").setValue(L.rgba(d.shadow.color));
      op.setValue(d.shadow.opacity * (op.maxValue > 100 ? 2.55 : 1));
      fx.property("ADBE Drop Shadow-0003").setValue(Math.atan2(d.shadow.x, -d.shadow.y) * 180 / Math.PI);
      fx.property("ADBE Drop Shadow-0004").setValue(Math.sqrt(d.shadow.x * d.shadow.x + d.shadow.y * d.shadow.y));
      fx.property("ADBE Drop Shadow-0005").setValue(d.shadow.blur);
    }
    if (flat) span(l, Math.max(0, d["in"] || 0), Math.min(d.out, sh.frames));
    else {
      if (d["in"] > 0) l.inPoint = d["in"] / fps;
      if (d.out < sh.frames) l.outPoint = d.out / fps;
    }
    if (C.motion_blur && d.type != "null") l.motionBlur = true;
  }
  // a group's opacity does not carry to its children in After Effects: multiply it in with an expression
  for (i = 0; i < sh.layers.length; i++) {
    d = sh.layers[i];
    if (d.type == "null") continue;
    var ex = "", a = d.parent;
    while (a) { var o = defs[a].p.opacity; if (o.keys || o.v != 100) ex += "o *= thisComp.layer(" + L.json(pre + a) + ").transform.opacity / 100; "; a = defs[a].parent; }
    if (ex) L.TR(by[d.id]).property("ADBE Opacity").expression = "var o = value; " + ex + "o;";
  }
  for (i = 0; i < sh.layers.length; i++) { d = sh.layers[i]; if (d.matte) by[d.id].setTrackMatte(by[d.matte], TrackMatteType.ALPHA); }
  comp.motionBlur = !!C.motion_blur;
  if (C.motion_blur) { comp.shutterAngle = 180; comp.shutterPhase = 0; }           // opens on the frame, like the prototype's blur
  return sh.layers.length;
}

function buildMain(C, main, shotComps) {
  var fps = C.fps, i, l, sh, m, keep = null;
  for (i = main.numLayers; i >= 1; i--) { if (main.layer(i).name == "CONTROL" || main.layer(i).name.indexOf("AUDIO") == 0) continue; main.layer(i).remove(); }
  main.duration = C.frames / fps; main.bgColor = C.bg;
  for (i = main.markerProperty.numKeys; i >= 1; i--) main.markerProperty.removeKey(i);
  var made = 0;
  for (i = 0; i < C.shots.length; i++) {
    sh = C.shots[i];
    var mk = new MarkerValue(sh.id + " " + sh.name); mk.label = 9; main.markerProperty.setValueAtTime(sh.start / fps, mk);
    if (!shotComps[sh.id]) { made += buildShot(C, sh, main, true); continue; }      // one comp: this shot's layers sit in MAIN itself
    l = main.layers.add(shotComps[sh.id]); l.startTime = sh.start / fps; l.name = shotComps[sh.id].name;
    m = sh.main;
    if (m) {
      var tr = L.TR(l);
      if (m.x || m.y) { tr.property("ADBE Position").dimensionsSeparated = true; L.apply(tr.property("ADBE Position_0"), m.x, fps); L.apply(tr.property("ADBE Position_1"), m.y, fps); }
      L.apply(tr.property("ADBE Scale"), m.scale, fps); L.apply(tr.property("ADBE Opacity"), m.opacity, fps);
    }
  }
  if (C.carry) {                                                                    // above every shot
    if (!shotComps[C.carry.id]) made += buildShot(C, C.carry, main, true);
    else { l = main.layers.add(shotComps[C.carry.id]); l.startTime = 0; l.name = shotComps[C.carry.id].name; l.label = 10; }
  }
  if (C.fx) for (i = 0; i < C.fx.length; i++) {                                    // whole-frame blur of a "blur" scene change, above everything
    var fxd = C.fx[i], adj = main.layers.addSolid([1, 1, 1], fxd.id, main.width, main.height, 1);
    adj.adjustmentLayer = true; adj.label = 11;
    var gb = L.fx(adj, "ADBE Gaussian Blur 2", "Blur");
    L.apply(gb.property("ADBE Gaussian Blur 2-0001"), fxd.p.blur, fps);
    try { L.fx(adj, "ADBE Gaussian Blur 2", "Blur").property("ADBE Gaussian Blur 2-0003").setValue(1); } catch (e3) {}
    adj.outPoint = fxd.out / fps; adj.inPoint = fxd["in"] / fps; adj.outPoint = fxd.out / fps;
  }
  for (i = 0; i < C.script.length; i++) {
    var s = C.script[i], mv = new MarkerValue(s.id + ": " + s.text); mv.duration = s.dur / fps; mv.label = 3;
    try { main.markerProperty.setValueAtTime(s.at / fps + (main.markerProperty.numKeys && Math.abs(main.markerProperty.keyTime(main.markerProperty.nearestKeyIndex(s.at / fps)) - s.at / fps) < 0.001 ? 1 / fps : 0), mv); } catch (e) {}
  }
  var cues = addRig(main, "CUES (sound)"); cues.guideLayer = true; cues.label = 14;
  for (i = 0; i < C.cues.length; i++) { try { cues.property("ADBE Marker").setValueAtTime(C.cues[i].f / fps, new MarkerValue(C.cues[i].type + ": " + C.cues[i].desc)); } catch (e2) {} }
  var ctl = L.layer(main, "CONTROL");
  if (ctl) ctl.moveToBeginning();
  for (i = main.numLayers; i >= 1; i--) if (main.layer(i).name.indexOf("AUDIO") == 0) { main.layer(i).moveToEnd(); break; }
  return made;
}

try {
  app.beginSuppressDialogs();
  var patch = A.shots && A.shots.length ? A.shots : null, aep = new File(A.aep), p = app.project, i, j;
  var mine = p.file && p.file.fsName == aep.fsName, busy = p.dirty && (p.file || p.numItems > 0);
  if (busy) { log("ABORT: the project open in After Effects has unsaved changes" + (mine ? " (it is this build's project: save your hand edits, or close it without saving)" : "") + ". Save or close it, then run again."); log("DONE"); return; }
  if (patch) {
    if (!aep.exists) { log("ABORT: asked to rebuild some shots, but " + aep.fsName + " does not exist yet. Run a full build first."); log("DONE"); return; }
    if (!mine) app.open(aep);
  } else {
    if (p.file || p.numItems > 0) p.close(CloseOptions.DO_NOT_SAVE_CHANGES);
    app.newProject();
  }
  p = app.project;
  var specs = [];
  for (i = 0; i < A.specs.length; i++) { $.evalFile(new File(A.specs[i])); specs.push($.global.MVA_SPEC); }
  var base = specs[0], fMain = L.folder("01 MAIN"), fShots = L.folder("02 Shots"), fSlots = L.folder("03 Asset slots"), fAssets = L.folder("04 Assets"); L.folder("05 Audio");
  var mainBase = "MAIN - " + base.name, total = 0, sid;
  for (sid in base.slots) if (base.slots.hasOwnProperty(sid)) buildSlot(base.slots[sid], base, fSlots, fAssets);
  // the master control layer first, so colour links in the shots have something to point at
  var mb = L.comp(mainBase);
  if (!mb) { mb = p.items.addComp(mainBase, base.W, base.H, 1, base.frames / base.fps, base.fps); mb.parentFolder = fMain; }
  if (!L.layer(mb, "CONTROL")) {
    var ctl = addRig(mb, "CONTROL"); ctl.guideLayer = true; ctl.label = 13; var pk;
    for (pk in base.palette) if (base.palette.hasOwnProperty(pk)) L.fx(ctl, "ADBE Color Control", pk).property(1).setValue(L.rgba(base.palette[pk]));
  }
  for (j = 0; j < specs.length; j++) {
    var C = specs[j], isBase = C.format == C.base_format, tag = C.format.replace(":", "x"), comps = {}, built = 0;
    C.main_base = mainBase;
    var every = C.carry ? C.shots.concat([C.carry]) : C.shots;
    for (i = 0; i < every.length; i++) {
      var sh = every[i], name = sh.id + " " + sh.name + (isBase ? "" : " " + tag), c = L.comp(name), want = !patch;
      // One comp (the default): a shot gets a comp of its own only when the comp itself has to move or fade as one piece
      // (push, whip, zoom, overlap). Every other shot is built straight into MAIN.
      if (C.one_comp && !hasMain(sh)) { comps[sh.id] = null; continue; }
      if (patch) for (var q = 0; q < patch.length; q++) if (patch[q] == sh.id) want = true;
      if (!c) { c = p.items.addComp(name, C.W, C.H, 1, sh.frames / C.fps, C.fps); c.parentFolder = fShots; want = true; }
      if (want) { total += buildShot(C, sh, c); built++; log("  " + name + ": " + sh.layers.length + " layers, " + sh.frames + " frames"); }
      comps[sh.id] = c;
    }
    var mname = isBase ? mainBase : "MAIN " + tag + " - " + C.name, main = L.comp(mname), fresh = !main || main.numLayers < 2;
    if (!main) { main = p.items.addComp(mname, C.W, C.H, 1, C.frames / C.fps, C.fps); main.parentFolder = fMain; }
    // rebuilding some shots leaves MAIN alone (the shot comps are rebuilt in place) unless the timing changed
    if (!patch || fresh || A.main || C.one_comp) { var inMain = buildMain(C, main, comps); total += inMain; if (inMain) log("  " + mname + ": " + inMain + " layers built in the main comp itself"); }
    log(mname + ": " + C.shots.length + " shots (" + built + " built), " + C.frames + " frames at " + C.fps + " fps, " + C.W + "x" + C.H);
  }
  p.save(aep);
  log("saved " + aep.fsName + " (" + total + " layers built)");
} catch (e) {
  log("ERROR " + e.toString() + " (line " + e.line + ")");
  try { if (!patch) { app.project.close(CloseOptions.DO_NOT_SAVE_CHANGES); app.newProject(); } } catch (e3) {}
}
try { app.endSuppressDialogs(false); } catch (e4) {}
log("DONE");
})();
