// lib.jsx: helpers shared by the build scripts. ExtendScript is ES3: no JSON, no let/const, no arrow functions,
// no Array.map/indexOf, and `x.in` is a syntax error (write x["in"]).
// Never put a raw newline in a string (use NL), never show a dialog: everything goes to the log file.
$.global.MVAL = (function () {
var L = {};
L.NL = String.fromCharCode(10);
L.init = function (path) { L.logf = new File(path); L.logf.encoding = "UTF-8"; L.logf.open("w"); L.logf.close(); };
L.log = function (s) { var f = L.logf; f.encoding = "UTF-8"; f.open("a"); f.write(s + L.NL); f.close(); };

L.json = function (v) {
  var t = typeof v, i, a = [], k;
  if (v === null || v === undefined) return "null";
  if (t == "number") return isFinite(v) ? String(Math.round(v * 100000) / 100000) : "null";
  if (t == "boolean") return v ? "true" : "false";
  if (t == "string") {
    var s = "", c, n;
    for (i = 0; i < v.length; i++) { c = v.charAt(i); n = v.charCodeAt(i);
      if (c == '"' || c == "\\") s += "\\" + c; else if (n < 32 || n > 126) s += "\\u" + ("0000" + n.toString(16)).slice(-4); else s += c; }
    return '"' + s + '"';
  }
  if (v instanceof Array) { for (i = 0; i < v.length; i++) a.push(L.json(v[i])); return "[" + a.join(",") + "]"; }
  for (k in v) if (v.hasOwnProperty(k)) a.push(L.json(String(k)) + ":" + L.json(v[k]));
  return "{" + a.join(",") + "}";
};
L.write = function (path, text) { var f = new File(path); f.encoding = "UTF-8"; f.open("w"); f.write(text); f.close(); };

// ---------------------------------------------------------------- project items
L.findItem = function (name, kind, parent) {
  var p = app.project, i, it;
  for (i = 1; i <= p.numItems; i++) { it = p.item(i);
    if (it.name == name && (!kind || it instanceof kind) && (!parent || it.parentFolder == parent)) return it; }
  return null;
};
L.comp = function (name) { return L.findItem(name, CompItem); };
L.folder = function (name) { var f = L.findItem(name, FolderItem); return f ? f : app.project.items.addFolder(name); };
L.layer = function (comp, name) { try { return comp.layer(name); } catch (e) { return null; } };

// ---------------------------------------------------------------- properties
L.TR = function (l) { return l.property("ADBE Transform Group"); };
L.contents = function (l) { return l.property("ADBE Root Vectors Group").property(1).property("ADBE Vectors Group"); };
L.fx = function (l, match, name) {
  var par = l.property("ADBE Effect Parade"), i;
  for (i = 1; i <= par.numProperties; i++) if (par.property(i).name == name) return par.property(i);
  var e = par.addProperty(match); e.name = name; return par.property(name);
};
// the After Effects property behind one compiled property name, or null when the layer has none
L.prop = function (l, type, name) {
  var tr = L.TR(l), c, a;
  if (name == "x") return tr.property("ADBE Position_0");
  if (name == "y") return tr.property("ADBE Position_1");
  if (name == "anchor") return tr.property("ADBE Anchor Point");
  if (name == "scale") return tr.property("ADBE Scale");
  if (name == "rot") return tr.property("ADBE Rotate Z");
  if (name == "opacity") return tr.property("ADBE Opacity");
  if (name == "blur") return L.fx(l, "ADBE Gaussian Blur 2", "Blur").property("ADBE Gaussian Blur 2-0001");
  if (name == "value") return L.fx(l, "ADBE Slider Control", "Value").property(1);
  if (name == "chars") return L.fx(l, "ADBE Slider Control", "Chars").property(1);
  if (type == "text" && name == "fill") {
    a = l.property("ADBE Text Properties").property("ADBE Text Animators");
    if (!a.numProperties) { var an = a.addProperty("ADBE Text Animator"); an.name = "Fill colour"; an.property("ADBE Text Animator Properties").addProperty("ADBE Text Fill Color"); }
    return a.property(1).property("ADBE Text Animator Properties").property("ADBE Text Fill Color");
  }
  if (type == "rect" || type == "ellipse" || type == "path") {
    c = L.contents(l);
    if (name == "size") return type == "rect" ? c.property("ADBE Vector Shape - Rect").property("ADBE Vector Rect Size") : c.property("ADBE Vector Shape - Ellipse").property("ADBE Vector Ellipse Size");
    if (name == "radius") return c.property("ADBE Vector Shape - Rect").property("ADBE Vector Rect Roundness");
    if (name == "fill") return c.property("ADBE Vector Graphic - Fill") ? c.property("ADBE Vector Graphic - Fill").property("ADBE Vector Fill Color") : null;
    if (name == "stroke") return c.property("ADBE Vector Graphic - Stroke") ? c.property("ADBE Vector Graphic - Stroke").property("ADBE Vector Stroke Color") : null;
    if (name == "strokeWidth") return c.property("ADBE Vector Graphic - Stroke") ? c.property("ADBE Vector Graphic - Stroke").property("ADBE Vector Stroke Width") : null;
    if (name == "trimStart") return c.property("ADBE Vector Filter - Trim").property("ADBE Vector Trim Start");
    if (name == "trimEnd") return c.property("ADBE Vector Filter - Trim").property("ADBE Vector Trim End");
  }
  return null;
};
L.rgba = function (c) { return [c[0], c[1], c[2], 1]; };
L.conv = function (name) { return (name == "fill" || name == "stroke") ? L.rgba : null; };

// ---------------------------------------------------------------- keys with exact ease
// keys: [{f, v, e}] where e is the cubic-bezier [x1, y1, x2, y2] of the stretch that starts at that key (or "hold").
// A bezier maps to After Effects as: out influence = x1*100, out speed = (y1/x1)*avg; in influence = (1-x2)*100,
// in speed = ((1-y2)/(1-x2))*avg, with avg = change / seconds, per dimension.
L.clampInf = function (v) { return Math.max(0.1, Math.min(100, v)); };
L.setKeys = function (prop, keys, fps, conv, t0) {
  var n = keys.length, i, d, times = [], vals = [], isColor = prop.propertyValueType == PropertyValueType.COLOR;
  for (i = 0; i < n; i++) { times.push((keys[i].f + (t0 || 0)) / fps); vals.push(conv ? conv(keys[i].v) : keys[i].v); }
  prop.setValuesAtTimes(times, vals);
  var spatial = prop.isSpatial && !isColor, first = prop.keyValue(prop.nearestKeyIndex(times[0]));
  if (spatial && n > 1) L.log("  note: " + prop.name + " is a spatial property; its ease will not match the spec exactly (key 1-D properties instead)");
  var dims = (isColor || spatial || !(first instanceof Array)) ? 1 : first.length;
  function change(a, b, dim) {
    var va = prop.keyValue(a), vb = prop.keyValue(b), q, s = 0;
    if (!(va instanceof Array)) return vb - va;
    if (spatial) { for (q = 0; q < va.length; q++) s += (vb[q] - va[q]) * (vb[q] - va[q]); return Math.sqrt(s); }   // distance along the path
    return vb[dim] - va[dim];
  }
  for (i = 0; i < n; i++) {
    var k = prop.nearestKeyIndex(times[i]), inE = [], outE = [];
    for (d = 0; d < dims; d++) {
      var ie = new KeyframeEase(0, 16.667), oe = new KeyframeEase(0, 16.667), e, dt, dv;
      if (i > 0 && keys[i - 1].e != "hold") {
        e = keys[i - 1].e; dt = times[i] - times[i - 1]; dv = change(prop.nearestKeyIndex(times[i - 1]), k, d);
        ie = new KeyframeEase(isColor ? 0 : ((1 - e[3]) / Math.max(1 - e[2], 0.001)) * dv / dt, L.clampInf((1 - e[2]) * 100));
      }
      if (i < n - 1 && keys[i].e != "hold") {
        e = keys[i].e; dt = times[i + 1] - times[i]; dv = change(k, prop.nearestKeyIndex(times[i + 1]), d);
        oe = new KeyframeEase(isColor ? 0 : (e[1] / Math.max(e[0], 0.001)) * dv / dt, L.clampInf(e[0] * 100));
      }
      inE.push(ie); outE.push(oe);
    }
    prop.setTemporalEaseAtKey(k, inE, outE);
    if (spatial) {
      var z = first.length == 3 ? [0, 0, 0] : [0, 0];
      try { prop.setSpatialAutoBezierAtKey(k, false); prop.setSpatialContinuousAtKey(k, false); prop.setSpatialTangentsAtKey(k, z, z); prop.setRovingAtKey(k, false); } catch (er) {}
    }
    if (isColor) {
      // a colour key has no speed to set, so a straight-line change is asked for by type (a bezier with zero speed would ease it)
      var lin = function (e) { return e && e != "hold" && Math.abs(e[0] - e[1]) < 0.001 && Math.abs(e[2] - e[3]) < 0.001; };
      prop.setInterpolationTypeAtKey(k, (i > 0 && lin(keys[i - 1].e)) ? KeyframeInterpolationType.LINEAR : KeyframeInterpolationType.BEZIER,
        i < n - 1 ? (keys[i].e == "hold" ? KeyframeInterpolationType.HOLD : (lin(keys[i].e) ? KeyframeInterpolationType.LINEAR : KeyframeInterpolationType.BEZIER)) : KeyframeInterpolationType.BEZIER);
    } else if (i < n - 1 && keys[i].e == "hold") prop.setInterpolationTypeAtKey(k, KeyframeInterpolationType.BEZIER, KeyframeInterpolationType.HOLD);
  }
};
// {v} or {keys} -> the property
L.apply = function (prop, p, fps, conv, t0) {
  if (!prop || !p) return;
  if (p.keys) L.setKeys(prop, p.keys, fps, conv, t0); else prop.setValue(conv ? conv(p.v) : p.v);
};
// ---------------------------------------------------------------- real images in asset slots
// Put an image into a slot comp (PHOTO_..., LOGO_...). The file is already cropped to the slot's shape, so it is only
// fitted to the comp. The mask, ring, glow and motion live on the layers that use the slot comp, so they stay as they are.
L.placeImage = function (comp, path, folder) {
  var i, l, f = new File(path);
  if (!f.exists) throw new Error("image not found: " + path);
  for (i = comp.numLayers; i >= 1; i--) {
    l = comp.layer(i);
    if (l.name == "IMG") { var src = l.source; l.remove(); try { if (src.usedIn.length == 0) src.remove(); } catch (e) {} }
  }
  var it = app.project.importFile(new ImportOptions(f));
  if (folder) it.parentFolder = folder;
  l = comp.layers.add(it); l.name = "IMG";
  var s = Math.max(comp.width / it.width, comp.height / it.height) * 100;
  L.TR(l).property("ADBE Scale").setValue([s, s]); L.TR(l).property("ADBE Position").setValue([comp.width / 2, comp.height / 2]);
  l.moveToBeginning();
  for (i = 1; i <= comp.numLayers; i++) if (comp.layer(i).name.indexOf("PLACEHOLDER") == 0) comp.layer(i).enabled = false;
  return { w: it.width, h: it.height, scale: s };
};
// Back to the placeholder.
L.clearImage = function (comp) {
  var i, l, n = 0;
  for (i = comp.numLayers; i >= 1; i--) {
    l = comp.layer(i);
    if (l.name == "IMG") { var src = l.source; l.remove(); n++; try { if (src.usedIn.length == 0) src.remove(); } catch (e) {} }
    else if (l.name.indexOf("PLACEHOLDER") == 0) l.enabled = true;
  }
  return n;
};
return L;
})();
