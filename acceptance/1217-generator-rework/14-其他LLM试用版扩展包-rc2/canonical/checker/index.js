"use strict";
/**
 * 图面规范检查 - 立创EDA专业版扩展
 *
 * 检查项：
 *   1. 器件本体互相重叠          SYM-SYM   器件本体框相交
 *   2. 文字压器件符号            TXT-SYM   位号/型号/网络名文字框与器件本体相交
 *   3. 网络名称互相重叠          LBL-LBL   两个网络名文字框相交
 *   4. 游离导线                  WIRE-DANGLE 导线端点在空处，没接到任何引脚/导线/标签
 *
 * 几何来源（全部是"画出来的东西"，不做反推）：
 *   - 器件本体：SCH_SourcePin.getGeometry() 的 bodyBBox（官方权威，含旋转镜像，不含引脚伸出部分）
 *   - 文字框：getExportDocumentFile(...,'SVG') 导出的矢量图中每个 <text> 的
 *             x / y / font-size / text-anchor / rotate
 *   - 导线：sch_PrimitiveWire.line
 *
 * 全程只读：不修改任何图元、网表或工程数据。
 *
 * 入口契约与内建扩展一致：本文件求值后暴露 edaEsbuildExportName，
 * 其返回对象的方法名对应 extension.json 中 headerMenus[].registerFn。
 */

var edaEsbuildExportName = (function () {
  // Reported by lint()/describe() so a caller can tell whether the RUNNING module
  // is the one that was just installed. EasyEDA does not hot-reload extension JS.
  var EXT_VERSION = "9.16.1";
  // One colour per rule. A glance at the canvas then tells you WHICH rule fired,
  // not merely that something is wrong.
  var MARK_COLORS = {
    "SYM-SYM": { r: 220, g: 32, b: 32, alpha: 255 },     // red    - blockers
    "SYM-WIRE": { r: 235, g: 90, b: 20, alpha: 255 },     // orange-red
    "TXT-SYM": { r: 150, g: 60, b: 200, alpha: 255 },     // purple
    "TXT-NET": { r: 200, g: 40, b: 160, alpha: 255 },     // magenta
    "LBL-LBL": { r: 40, g: 90, b: 220, alpha: 255 },      // blue
    "TXT-TXT": { r: 40, g: 150, b: 200, alpha: 255 },     // cyan-blue
    "WIRE-DANGLE": { r: 240, g: 140, b: 0, alpha: 255 },  // amber
    "LBL-SYM": { r: 120, g: 20, b: 160, alpha: 255 },     // deep purple
    "LBL-PIN": { r: 160, g: 70, b: 0, alpha: 255 },       // brown
    "ATTR-PIN": { r: 180, g: 150, b: 0, alpha: 255 },     // dark yellow
    "LBL-GND": { r: 0, g: 140, b: 120, alpha: 255 },      // teal
    "LBL-ATTR": { r: 140, g: 60, b: 140, alpha: 255 },    // plum
    "LBL-NET": { r: 0, g: 100, b: 200, alpha: 255 },      // blue
    "LBL-NETSYM": { r: 190, g: 0, b: 60, alpha: 255 },    // crimson
    "FLAG-WIRE": { r: 220, g: 110, b: 0, alpha: 255 },    // orange
    "WIRE-PIN-STUB": { r: 150, g: 0, b: 0, alpha: 255 },
    "ORPHAN-WIRE": { r: 255, g: 0, b: 255, alpha: 255 },
    "NET-NAME-OVER-NET": { r: 0, g: 90, b: 90, alpha: 255 }, // dark teal
  };

  // 网络名离「自己器件的引脚」多近算正常（1 单位 = 10mil）
  var SELF_LABEL_RADIUS = 45;

  var PIN_TOL = 1.5;        // wire endpoint this close to a pin counts as connected
  var WIRE_TOL = 1.5;       // endpoint this close to another wire counts as connected
  var SHRINK = 0.5;         // ignore hairline touching when comparing boxes
  // Silkscreen-over-wire is off: text extents are estimated (chars x font-size x
  // CHAR_W), and at this precision it fires on pin names drawn beside the body.
  // Flip to true once text boxes come from real metrics.
  var ENABLE_TEXT_WIRE = false;
  // A symbol this small has no room for value text inside it. IC symbols are
  // bigger than this and legitimately carry their part number inside.
  var SMALL_PART_AREA = 1200;
  var ASC = 0.72;           // cap height above the baseline
  var DESC = 0.02;          // ideographic baseline: glyphs do not hang below it

  /**
   * Per-character advance widths for Arial/Helvetica, in 1/1000 em (the public
   * AFM values). Arial is metrically compatible with Helvetica, so these are the
   * real advances the renderer uses — no more "chars x average width" guesses,
   * which were the single largest source of text-box error.
   */
  var ARIAL_W = {
    " ": 278, "!": 278, '"': 355, "#": 556, "$": 556, "%": 889, "&": 667,
    "'": 191, "(": 333, ")": 333, "*": 389, "+": 584, ",": 278, "-": 333,
    ".": 278, "/": 278, ":": 278, ";": 278, "<": 584, "=": 584, ">": 584,
    "?": 556, "@": 1015, "[": 278, "\\": 278, "]": 278, "^": 469, "_": 556,
    "`": 333, "{": 334, "|": 260, "}": 334, "~": 584,
    "0": 556, "1": 556, "2": 556, "3": 556, "4": 556, "5": 556, "6": 556,
    "7": 556, "8": 556, "9": 556,
    "A": 667, "B": 667, "C": 722, "D": 722, "E": 667, "F": 611, "G": 778,
    "H": 722, "I": 278, "J": 500, "K": 667, "L": 556, "M": 833, "N": 722,
    "O": 778, "P": 667, "Q": 778, "R": 722, "S": 667, "T": 611, "U": 722,
    "V": 667, "W": 944, "X": 667, "Y": 667, "Z": 611,
    "a": 556, "b": 556, "c": 500, "d": 556, "e": 556, "f": 278, "g": 556,
    "h": 556, "i": 222, "j": 222, "k": 500, "l": 222, "m": 833, "n": 556,
    "o": 556, "p": 556, "q": 556, "r": 333, "s": 500, "t": 278, "u": 556,
    "v": 500, "w": 722, "x": 500, "y": 500, "z": 500
  };
  var FULLWIDTH = 1000;     // CJK and other full-width glyphs

  /** Advance width of a string at a given font size, in drawing units. */
  function textWidth(text, fs) {
    var total = 0;
    for (var i = 0; i < text.length; i++) {
      var ch = text.charAt(i);
      var w = ARIAL_W[ch];
      if (w === undefined) {
        // Anything outside the Latin table is treated as full-width. That covers
        // CJK, which is what shows up in Chinese schematics ("插件电容").
        w = (ch.charCodeAt(0) > 0x2e80) ? FULLWIDTH : 556;
      }
      total += w;
    }
    return (total / 1000) * fs;
  }

  // Text inside these groups belongs to the drawing frame, not the circuit.
  // ---------------------------------------------------------------- 开关
  // 文字类规则（网络名压器件/压端口图形/压引脚编号/互压）**默认关闭**。
  //
  // 原因（实测结论）：这类「文字与图形靠得近」的判定高度依赖个人画风。
  // 在真实参考设计页上，未关闭时共报出 208 条，经用户逐条确认**全部是正常画法**：
  //   - 网络名就写在端口旗标里面/边上（立创默认渲染）
  //   - 名字比旗标长，必然超出边框
  //   - 网络名贴着引脚编号
  // 属于合规画法的差异，不是错误。留着只会制造噪音。
  //
  // 用户裁决：**重叠一点没关系，重叠太多才是问题**。
  // 因此不再一刀切关闭，而是用「重叠面积占文字框的比例」判定：
  //   小比例（贴边、碰到一点）-> 放过
  //   大比例（文字压在符号上）-> 报
  // 阈值取 0.35（实测：贴边类通常 < 0.15，压在符号上通常 > 0.5）。
  var TEXT_RULES_ENABLED = true;
  var TEXT_OVERLAP_RATIO = 0.20;

  var FRAME_OWNERS = { sheet: 1, table: 1 };
  // Text that may legitimately sit over a symbol (pin numbers/names).
  var PIN_TEXT_OWNERS = { part_pin: 1 };

  // ---------------------------------------------------------------- geometry

  function boxOverlap(a, b, s) {
    var p = s || 0;
    return !(a[2] - p <= b[0] + p || b[2] - p <= a[0] + p ||
             a[3] - p <= b[1] + p || b[3] - p <= a[1] + p);
  }

  function nearPoint(pt, list, tol) {
    for (var i = 0; i < list.length; i++) {
      var dx = pt[0] - list[i][0], dy = pt[1] - list[i][1];
      if (dx * dx + dy * dy <= tol * tol) return true;
    }
    return false;
  }

  /** Overlapping part of two boxes, or null. */
  function intersect(a, b) {
    var r = [Math.max(a[0], b[0]), Math.max(a[1], b[1]),
             Math.min(a[2], b[2]), Math.min(a[3], b[3])];
    return (r[2] > r[0] && r[3] > r[1]) ? r : null;
  }

  /** Grow (positive) or shrink (negative) a box on every side. */
  // 文字类规则的统一容差：文字框先内缩这么多再判定。
  // 依据用户明确要求：「贴得近、碰到一点点都不算问题，只有真的压进去才算」。
  // 实测未加容差时，一个正常参考设计页会报出 208 条全是噪音。
  var TEXT_TOUCH_TOL = 1.5;

  /**
   * 取一个「用于碰撞判定的文字框」：按文字自身尺寸自适应内缩。
   * 固定内缩会把窄文字（竖排、小字号）整个吃掉，所以取
   *   min(TEXT_TOUCH_TOL, 短边的 30%)
   * 既排掉「贴边/碰到一点」的噪音，又保留真正的深度重叠。
   */
  function probeBoxOf(t) {
    var w = t.box[2] - t.box[0], h = t.box[3] - t.box[1];
    var short = Math.min(w, h);
    // 内缩不得超过短边的 20%，否则窄文字（竖排网络名宽度常只有 5 单位）
    // 会被缩得只剩一条线，把 70% 的重叠压到 27%，真正的压盖反而被漏掉。
    var d = Math.min(TEXT_TOUCH_TOL, short * 0.2);
    if (d <= 0) return t.box.slice();
    var b = shrinkBox(t.box, d);
    if (b[2] <= b[0] || b[3] <= b[1]) return t.box.slice();
    return b;
  }

  function shrinkBox(b, d) {
    return [b[0] + d, b[1] + d, b[2] - d, b[3] - d];
  }

  /** Liang-Barsky: does segment a-b pass through rect? */
  function segHitsRect(a, b, r, shrink) {
    var s = shrink || 0;
    var x0 = r[0] + s, y0 = r[1] + s, x1 = r[2] - s, y1 = r[3] - s;
    if (x1 <= x0 || y1 <= y0) return false;
    var dx = b[0] - a[0], dy = b[1] - a[1];
    var t0 = 0, t1 = 1;
    var edges = [[-dx, a[0] - x0], [dx, x1 - a[0]], [-dy, a[1] - y0], [dy, y1 - a[1]]];
    for (var i = 0; i < edges.length; i++) {
      var p = edges[i][0], q = edges[i][1];
      if (p === 0) {
        if (q < 0) return false;
      } else {
        var t = q / p;
        if (p < 0) {
          if (t > t1) return false;
          if (t > t0) t0 = t;
        } else {
          if (t < t0) return false;
          if (t < t1) t1 = t;
        }
      }
    }
    return t0 <= t1;
  }

  function pointOnSegment(p, a, b, tol) {
    var dx = b[0] - a[0], dy = b[1] - a[1];
    var L2 = dx * dx + dy * dy;
    if (L2 === 0) return nearPoint(p, [a], tol);
    var t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2;
    if (t < -0.005 || t > 1.005) return false;
    var px = a[0] + t * dx, py = a[1] + t * dy;
    return (p[0] - px) * (p[0] - px) + (p[1] - py) * (p[1] - py) <= tol * tol;
  }

  // ---------------------------------------------------------------- identity

  /**
   * 判定当前图页身份（projectId / schematicName / pageName）。
   *
   * 优先用 dmt_Schematic.getCurrentSchematicPageInfo() 直接取权威值 ——
   * 早期版本靠「拿采样器件的引脚几何去各候选页试探」，在**层级页/无引脚页**
   * 上必然失败（实测 1_Sheet_1：166 个对象、62 器件，但采样对象无引脚，
   * 于是被判为「无法定位图页身份」）。几何试探只保留为兜底。
   */
  async function resolveIdentity(info, sampleIds) {
    try {
      var pi = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
      if (pi && pi.name) {
        var schName = pi.parentSchematicName || pi.name;
        // 确认该页确实在工程树里（避免拿到别的文档的身份）
        var data0 = info.data || [];
        for (var b0 = 0; b0 < data0.length; b0++) {
          var bb = data0[b0];
          if (bb.itemType !== "Board" || !bb.schematic) continue;
          var pgs = bb.schematic.page || [];
          for (var q0 = 0; q0 < pgs.length; q0++) {
            if (pgs[q0].uuid === pi.uuid || (pgs[q0].name === pi.name && bb.schematic.name === schName)) {
              return { projectId: info.uuid, schematicName: bb.schematic.name, pageName: pgs[q0].name };
            }
          }
        }
      }
    } catch (e) { /* fall through to geometry probing */ }

    var candidates = [];
    var data = info.data || [];
    for (var i = 0; i < data.length; i++) {
      var b = data[i];
      if (b.itemType !== "Board" || !b.schematic) continue;
      var pages = b.schematic.page || [];
      for (var j = 0; j < pages.length; j++) {
        candidates.push({
          projectId: info.uuid,
          schematicName: b.schematic.name,
          pageName: pages[j].name,
        });
      }
    }
    for (var c = 0; c < candidates.length; c++) {
      for (var k = 0; k < sampleIds.length; k++) {
        try {
          var r = await eda.sch_SourcePin.getGeometry(
            Object.assign({}, candidates[c], { primitiveId: sampleIds[k] }));
          if (r && r.ok && Array.isArray(r.value) && r.value.length > 0) return candidates[c];
        } catch (e) { /* next */ }
      }
    }
    return null;
  }

  // ---------------------------------------------------------------- collect

  async function collectBodies() {
    var info = await eda.dmt_Project.getCurrentProjectInfo();
    if (!info) throw new Error("没有打开的工程");

    var comps = (await eda.sch_PrimitiveComponent.getAll()) || [];
    var parts = [];
    for (var i = 0; i < comps.length; i++) {
      if (comps[i].componentType === "part" && comps[i].designator) parts.push(comps[i]);
    }
    if (!parts.length) {
      // 空页/纯图框页：合法状态，返回空集合，由上层报「0 器件」
      return { bodies: [], noBody: [], allPins: [], allStubs: [],
               allParts: [], hasGndSymbol: false, emptyPage: true };
    }

    var sampleIds = parts.slice(0, 3).map(function (p) { return p.primitiveId; });
    var identity = await resolveIdentity(info, sampleIds);
    if (!identity) throw new Error("无法定位当前图页身份（projectId/schematicName/pageName）。请确认工程已加载完再试。");

    var bodies = [];
    var noBody = [];
    var allPins = [];
    var allStubs = [];
    var allParts = [];

    // Net ports, ground symbols and other non-part primitives terminate wires
    // too. Without their positions every wire attached to one looked dangling.
    var hasGndSymbol = false;
    for (var oi = 0; oi < comps.length; oi++) {
      var oc = comps[oi];
      if (oc.componentType === "part") continue;
      if (typeof oc.x === "number" && typeof oc.y === "number") allPins.push([oc.x, oc.y]);
      if (String(oc.net || "").toUpperCase() === "GND") hasGndSymbol = true;
    }

    for (var n = 0; n < parts.length; n++) {
      var p = parts[n];
      var pins = [];
      var body = null;
      try {
        var r = await eda.sch_SourcePin.getGeometry(
          Object.assign({}, identity, { primitiveId: p.primitiveId }));
        if (r && r.ok && Array.isArray(r.value)) {
          for (var q = 0; q < r.value.length; q++) {
            var pin = r.value[q];
            pins.push([pin.x, pin.y]);
            if (!body && pin.bodyBBox) {
              body = [pin.bodyBBox.minX, pin.bodyBBox.minY, pin.bodyBBox.maxX, pin.bodyBBox.maxY];
            }
          }
        }
      } catch (e) { /* no body */ }

      // Pin POSITIONS must come from the primitive API, not from the source
      // geometry API. They disagree on rotated parts: for a 180°-rotated header
      // the source layer reported x=712 while the wires actually terminate at
      // x=739 — 27 units apart. Using the wrong set makes every wire attached to
      // such a part look dangling.
      var primPins = [];
      var primStubs = [];
      try {
        var prim = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(p.primitiveId)) || [];
        for (var pq = 0; pq < prim.length; pq++) {
          if (typeof prim[pq].x !== "number" || typeof prim[pq].y !== "number") continue;
          primPins.push([prim[pq].x, prim[pq].y]);
          // Record the pin's drawn stub: connection point -> body-side end.
          // A wire may legitimately start at the body edge and cover the stub
          // (measured: U1 pin 5 connects at (-120,105) with length 10, and a wire
          // endpoint sat exactly at (-110,105), the body-side end). Testing only
          // the connection point reports such a wire as dangling.
          var rad = ((prim[pq].rotation || 0) * Math.PI) / 180;
          var len = Number(prim[pq].pinLength) || 0;
          if (len > 0) {
            primStubs.push([
              [prim[pq].x, prim[pq].y],
              [prim[pq].x - Math.cos(rad) * len, prim[pq].y - Math.sin(rad) * len],
            ]);
          }
        }
      } catch (e2) { /* keep the source-derived pins */ }
      if (primPins.length) pins = primPins;
      for (var ps = 0; ps < primStubs.length; ps++) allStubs.push(primStubs[ps]);

      // Pins are collected even when the body is unknown: a multi-part symbol
      // with no bodyBBox still terminates wires, and dropping its pins made
      // every wire attached to it look dangling.
      for (var pi = 0; pi < pins.length; pi++) allPins.push(pins[pi]);

      if (body) bodies.push({ ref: p.designator, rect: body, pins: pins });
      else noBody.push(p.designator);
    }
    for (var ap = 0; ap < parts.length; ap++) {
      allParts.push({ ref: parts[ap].designator, x: parts[ap].x, y: parts[ap].y });
    }
    return { bodies: bodies, noBody: noBody, allPins: allPins,
             allStubs: allStubs, allParts: allParts, hasGndSymbol: hasGndSymbol };
  }

  /**
   * sch_PrimitiveWire.line 的真实格式（4.1.128 实测）：
   *   getAll(): 扁平数字数组，每 4 个数是一段 [x1,y1,x2,y2]（后一段并不接前一段）；
   *   create(): 返回 [[x1,y1,x2,y2], ...] 的嵌套数组。
   * 9.16.0 的旧解析按「折线点链」每 2 个数滑动，会把相邻两段的端点误连成
   * 斜线段 —— 多段实体导线（v9.16.1 生成器首次使用）因此被误报 SYM-WIRE。
   * 这里按「段列表」解析，两种返回形状都兼容；不改任何电气判断。
   */
  function wireLineSegments(line) {
    var out = [];
    if (!line || !line.length) return out;
    var chunks = [];
    if (Array.isArray(line[0])) chunks = line;
    else if (line.length % 4 === 0) { for (var k = 0; k + 3 < line.length; k += 4) chunks.push(line.slice(k, k + 4)); }
    else chunks.push(line);
    for (var c = 0; c < chunks.length; c++) {
      var arr = chunks[c];
      if (!arr || arr.length < 4) continue;
      for (var k2 = 0; k2 + 3 < arr.length; k2 += 4) out.push([arr[k2], arr[k2 + 1], arr[k2 + 2], arr[k2 + 3]]);
    }
    return out;
  }

  async function collectWires() {
    var raw = (await eda.sch_PrimitiveWire.getAll()) || [];
    var segs = [];
    for (var i = 0; i < raw.length; i++) {
      var parts = wireLineSegments(raw[i].line || []);
      for (var k = 0; k < parts.length; k++) {
        var a = [parts[k][0], parts[k][1]];
        var b = [parts[k][2], parts[k][3]];
        if (Math.abs(a[0] - b[0]) < 1e-9 && Math.abs(a[1] - b[1]) < 1e-9) continue;
        segs.push({ a: a, b: b, net: raw[i].net || "" });
      }
    }
    return segs;
  }

  /** Net-label attach points, from attributes not owned by a component. */
  async function collectLabelAnchors() {
    var attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
    var comps = (await eda.sch_PrimitiveComponent.getAll()) || [];
    var byId = {};
    for (var i = 0; i < comps.length; i++) byId[comps[i].primitiveId] = 1;
    var out = [];
    for (var j = 0; j < attrs.length; j++) {
      var a = attrs[j];
      if (a.key !== "Name" || !a.value) continue;
      if (a.parentPrimitiveId && byId[a.parentPrimitiveId]) continue;
      out.push([a.x, a.y]);
    }
    return out;
  }

  // ---------------------------------------------------------------- SVG text

  /** Parse every <text> of the exported SVG with the group that owns it. */
  function parseSvgTexts(svg) {
    var out = [];
    var tagRe = /<(\/?)(g|text)\b([^>]*)>/g;
    var stack = [];
    var m;
    while ((m = tagRe.exec(svg))) {
      var closing = m[1] === "/";
      var name = m[2];
      var attrsStr = m[3];

      if (name === "g") {
        if (closing) { if (stack.length) stack.pop(); continue; }
        var pm = /c_partid="([^"]*)"/.exec(attrsStr);
        stack.push(pm ? pm[1] : undefined);
        if (/\/\s*$/.test(attrsStr) && stack.length) stack.pop();
        continue;
      }
      if (closing) continue;

      var end = svg.indexOf("</text>", tagRe.lastIndex);
      if (end < 0) break;
      var body = svg.slice(tagRe.lastIndex, end);
      var tsp = /<tspan[^>]*>([\s\S]*?)<\/tspan>/.exec(body);
      var text = (tsp ? tsp[1] : body).replace(/<[^>]+>/g, "").trim();

      if (text) {
        var attr = function (nm) {
          var mm = new RegExp("\\b" + nm + '="([^"]*)"').exec(attrsStr);
          return mm ? mm[1] : null;
        };
        var fsMatch = /font-size:\s*([\d.]+)/.exec(attrsStr);
        var rot = /rotate\(\s*(-?[\d.]+)/.exec(attr("transform") || "");
        // EasyEDA writes c_partid on the <text> element itself, but a pin name
        // nests inside <g c_partid="part_pin"> while still carrying
        // c_partid="part_attr". The element attribute alone therefore cannot tell
        // a pin name from a designator; the enclosing group can.
        var owner = attr("c_partid");
        var inPinGroup = false;
        var inPartGroup = false;
        var inNetGroup = false;
        for (var s3 = 0; s3 < stack.length; s3++) {
          if (stack[s3] === "part_pin") inPinGroup = true;
          else if (stack[s3] === "part") inPartGroup = true;
          else if (stack[s3] === "netport" || stack[s3] === "netflag") inNetGroup = true;
        }
        if (!owner) {
          for (var s2 = stack.length - 1; s2 >= 0; s2--) {
            if (stack[s2]) { owner = stack[s2]; break; }
          }
        }
        out.push({
          svgId: attr("id"),
          text: text,
          x: Number(attr("x") || 0),
          y: Number(attr("y") || 0),
          fs: fsMatch ? Number(fsMatch[1]) : 7,
          anchor: attr("text-anchor") || "start",
          angle: rot ? Number(rot[1]) : 0,
          owner: owner,
          inPinGroup: inPinGroup,
          inPartGroup: inPartGroup,
          inNetGroup: inNetGroup,
        });
      }
      tagRe.lastIndex = end + 7;
    }
    return out;
  }

  /** Axis-aligned EDA box for one drawn text element. */
  function textBox(t) {
    var w = textWidth(t.text, t.fs);
    var asc = t.fs * ASC;
    var desc = t.fs * DESC;
    var left = t.anchor === "middle" ? t.x - w / 2 : t.anchor === "end" ? t.x - w : t.x;
    var top = t.y - asc;
    var bottom = t.y + desc;

    var corners = [[left, top], [left + w, top], [left + w, bottom], [left, bottom]];
    var rad = (t.angle * Math.PI) / 180;
    var cos = Math.cos(rad), sin = Math.sin(rad);
    var minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    for (var i = 0; i < corners.length; i++) {
      var dx = corners[i][0] - t.x, dy = corners[i][1] - t.y;
      var rx = t.x + cos * dx - sin * dy;
      var ry = t.y + sin * dx + cos * dy;
      if (rx < minX) minX = rx;
      if (rx > maxX) maxX = rx;
      if (ry < minY) minY = ry;
      if (ry > maxY) maxY = ry;
    }
    // SVG y grows downward; EDA y grows upward.
    return [minX, -maxY, maxX, -minY];
  }

  async function collectTexts() {
    var f = await eda.sch_ManufactureData.getExportDocumentFile(
      "figcheck", "SVG", {}, "Current Schematic Page");
    if (!f) return null;
    var svg = await f.text();
    var raw = parseSvgTexts(svg);
    // The exporter can emit the same label twice at identical coordinates (a
    // visible and a hidden copy of a net flag's name). Counting both makes a
    // label "overlap itself" and doubles every wire contact, so dedupe by
    // position + content before anything else looks at them.
    var texts = [];
    var seen = {};
    for (var si = 0; si < raw.length; si++) {
      var key = raw[si].text + "@" + Math.round(raw[si].x * 10) + "," + Math.round(raw[si].y * 10) +
                "," + Math.round((raw[si].angle || 0));
      if (seen[key]) continue;
      seen[key] = 1;
      texts.push(raw[si]);
    }
    for (var i = 0; i < texts.length; i++) texts[i].box = textBox(texts[i]);
    var extra = parsePartsAndWires(svg);
    return { texts: texts, netSyms: parseNetSymbolBoxes(svg),
             partGroups: extra.groups, wires: extra.wires };
  }

  /**
   * Part outlines and wire segments taken from the exported drawing.
   *
   * Used as the fallback body for parts whose bodyBBox is unavailable, and as
   * the only wire source for the "component lying on a wire" check.
   */
  function parsePartsAndWires(svg) {
    var DESIGNATOR = /^[A-Z]{1,3}\d+$/;
    var tagRe = /<(\/?)(g|text|polyline|polygon|path|rect|line)\b([^>]*?)\/?>/g;
    var stack = [], parts = {}, wires = [], pid = 0, m;
    while ((m = tagRe.exec(svg))) {
      var closing = m[1] === "/", tag = m[2], at = m[3];
      if (tag === "g") {
        if (closing) { if (stack.length) stack.pop(); continue; }
        var pm = /c_partid="([^"]*)"/.exec(at);
        var kind = pm ? pm[1] : null;
        var e = { kind: kind, id: null };
        if (kind === "part") { pid += 1; e.id = pid; parts[pid] = { ref: null, pts: [] }; }
        stack.push(e);
        if (/\/\s*$/.test(at) && stack.length) stack.pop();
        continue;
      }
      if (closing) continue;

      if (tag === "text") {
        var end = svg.indexOf("</text>", tagRe.lastIndex);
        var body = end > 0 ? svg.slice(tagRe.lastIndex, end) : "";
        var tsp = /<tspan[^>]*>([\s\S]*?)<\/tspan>/.exec(body);
        var txt = (tsp ? tsp[1] : body).replace(/<[^>]+>/g, "").trim();
        if (txt && DESIGNATOR.test(txt)) {
          for (var s0 = stack.length - 1; s0 >= 0; s0--) {
            if (stack[s0].id) {
              if (!parts[stack[s0].id].ref) parts[stack[s0].id].ref = txt;
              break;
            }
          }
        }
        tagRe.lastIndex = end + 7;
        continue;
      }

      var inPart = null, innermost = null, isWire = false;
      for (var s = stack.length - 1; s >= 0; s--) {
        if (stack[s].id && !inPart) inPart = stack[s].id;
        if (stack[s].kind && !innermost) innermost = stack[s].kind;
      }
      if (innermost === "wire") isWire = true;
      var own = /c_partid="([^"]*)"/.exec(at);
      if (own && own[1] === "wire") isWire = true;

      var num = function (k) { var mm = new RegExp("\\b" + k + '="(-?[\\d.]+)"').exec(at); return mm ? Number(mm[1]) : null; };
      var pts = [];
      if (tag === "polyline" || tag === "polygon") {
        var pmm = /points="([^"]*)"/.exec(at);
        if (pmm) {
          var ns = pmm[1].match(/-?\d+(?:\.\d+)?/g) || [];
          for (var i = 0; i + 1 < ns.length; i += 2) pts.push([Number(ns[i]), Number(ns[i + 1])]);
        }
      } else if (tag === "rect") {
        var x = num("x"), y = num("y"), w = num("width"), h = num("height");
        if (x !== null) pts = [[x, y], [x + w, y], [x + w, y + h], [x, y + h]];
      } else if (tag === "line") {
        pts = [[num("x1"), num("y1")], [num("x2"), num("y2")]];
      } else {
        var dm = /\bd="([^"]*)"/.exec(at);
        if (dm) {
          var pe = pathExtent(dm[1]);
          if (pe) pts = [[pe[0], pe[1]], [pe[2], pe[3]]];
        }
      }
      pts = pts.filter(function (p) { return isFinite(p[0]) && isFinite(p[1]); });
      if (!pts.length) continue;

      if (isWire) {
        for (var w1 = 0; w1 + 1 < pts.length; w1++) {
          wires.push({ a: [pts[w1][0], -pts[w1][1]], b: [pts[w1 + 1][0], -pts[w1 + 1][1]] });
        }
        continue;
      }
      if (inPart && innermost !== "part_pin" && innermost !== "part_attr") {
        // Large symbols draw their pin stubs inline in the part group instead of
        // wrapping them in <g c_partid="part_pin">. Those carry class="pin-bar";
        // including them inflates the body box by the pin length on every side.
        var isPinBar = /class="pin-bar"/.test(at);
        if (!isPinBar) {
          for (var q = 0; q < pts.length; q++) parts[inPart].pts.push(pts[q]);
        }
      }
    }

    // Part groups are returned anonymously. Mapping them by the designator text
    // inside the group is unreliable: a big IC also contains pin names such as
    // "CC1" / "D1" / "G1" that match the designator pattern, and whichever comes
    // first wins — which is exactly why U2/Q1/Q2 never resolved. The caller
    // instead pairs a group with a component whose anchor point falls inside it.
    var groups = [];
    for (var k in parts) {
      var rec = parts[k];
      if (rec.pts.length < 2) continue;
      var x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
      for (var p2 = 0; p2 < rec.pts.length; p2++) {
        var pp = rec.pts[p2];
        if (pp[0] < x0) x0 = pp[0];
        if (pp[0] > x1) x1 = pp[0];
        if (pp[1] < y0) y0 = pp[1];
        if (pp[1] > y1) y1 = pp[1];
      }
      if (x1 <= x0 || y1 <= y0) continue;
      groups.push({ rect: [x0, -y1, x1, -y0] });
    }
    return { groups: groups, wires: wires };
  }

  /**
   * Bounding boxes of net symbols (net ports and net flags).
   *
   * EasyEDA puts c_partid="netport" / "netflag" on the enclosing <g>, not on the
   * individual shapes, so the geometry has to be attributed through the group
   * stack. One box per net-symbol group.
   */
  function parseNetSymbolBoxes(svg) {
    var groups = {};
    var order = [];
    var stack = [];
    var gid = 0;

    var tagRe = /<(\/?)(g|polyline|polygon|path|rect|line)\b([^>]*?)\/?>/g;
    var m;
    while ((m = tagRe.exec(svg))) {
      var closing = m[1] === "/";
      var tag = m[2];
      var at = m[3];

      if (tag === "g") {
        if (closing) { if (stack.length) stack.pop(); continue; }
        var pm = /c_partid="([^"]*)"/.exec(at);
        var kind = pm ? pm[1] : null;
        var entry = { kind: kind, id: null };
        if (kind === "netport" || kind === "netflag") {
          gid += 1;
          entry.id = gid;
          groups[gid] = { kind: kind, pts: [] };
          order.push(gid);
        }
        stack.push(entry);
        if (/\/\s*$/.test(at) && stack.length) stack.pop();
        continue;
      }
      if (closing) continue;

      // which net-symbol group (if any) encloses this shape?
      var owner = null;
      for (var s = stack.length - 1; s >= 0; s--) {
        if (stack[s].id) { owner = stack[s].id; break; }
      }
      if (!owner) continue;

      var num = function (k) {
        var mm = new RegExp("\\b" + k + '="(-?[\\d.]+)"').exec(at);
        return mm ? Number(mm[1]) : null;
      };
      var pts = [];

      if (tag === "polyline" || tag === "polygon") {
        var pmm = /points="([^"]*)"/.exec(at);
        if (pmm) {
          var nums = pmm[1].match(/-?\d+(?:\.\d+)?(?:e-?\d+)?/g) || [];
          for (var i = 0; i + 1 < nums.length; i += 2) pts.push([Number(nums[i]), Number(nums[i + 1])]);
        }
      } else if (tag === "rect") {
        var x = num("x"), y = num("y"), w = num("width"), h = num("height");
        if (x !== null && y !== null && w !== null && h !== null) {
          pts = [[x, y], [x + w, y + h]];
        }
      } else if (tag === "line") {
        var x1 = num("x1"), y1 = num("y1"), x2 = num("x2"), y2 = num("y2");
        if (x1 !== null && y1 !== null && x2 !== null && y2 !== null) pts = [[x1, y1], [x2, y2]];
      } else {
        var dm = /\bd="([^"]*)"/.exec(at);
        if (dm) {
          var pe2 = pathExtent(dm[1]);
          if (pe2) pts = [[pe2[0], pe2[1]], [pe2[2], pe2[3]]];
        }
      }
      for (var p = 0; p < pts.length; p++) groups[owner].pts.push(pts[p]);
    }

    var out = [];
    for (var o = 0; o < order.length; o++) {
      var g = groups[order[o]];
      if (g.pts.length < 2) continue;
      var minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
      for (var q = 0; q < g.pts.length; q++) {
        if (g.pts[q][0] < minX) minX = g.pts[q][0];
        if (g.pts[q][0] > maxX) maxX = g.pts[q][0];
        if (g.pts[q][1] < minY) minY = g.pts[q][1];
        if (g.pts[q][1] > maxY) maxY = g.pts[q][1];
      }
      if (maxX <= minX || maxY <= minY) continue;
      var segs = [];
      for (var s2 = 0; s2 + 1 < g.pts.length; s2++) {
        segs.push([g.pts[s2], g.pts[s2 + 1]]);
      }
      out.push({ kind: g.kind, rect: [minX, -maxY, maxX, -minY], segs: segs.map(function (sg) {
        return [[sg[0][0], -sg[0][1]], [sg[1][0], -sg[1][1]]];
      }) });
    }
    return out;
  }

  /**
   * Designator / part value text sitting on a wire.
   *
   * Net labels are excluded on purpose: a net label attaches to a wire, so its
   * text belongs there. This is about a part's own silkscreen text landing on
   * a wire, which is what the rule is for.
   */
  function checkTextOverWire(texts, wires, bodies) {
    var out = [];
    if (!wires || !wires.length) return out;
    for (var i = 0; i < texts.length; i++) {
      var t = texts[i];
      if (t.owner !== "part_attr") continue;   // net labels are not silkscreen
      // Pin names and pin numbers are drawn beside the pins, on the very wires
      // they name. `inPinGroup` is the reliable signal: the text element itself
      // always claims c_partid="part_attr".
      if (t.inPinGroup) continue;
      if (t.text.length < 3) continue;

      // Text tucked against a symbol is a pin name or a designator on its own
      // part. Those legitimately sit next to the pin wires; this rule is about
      // text left out in open space on top of a wire.
      var nearBody = false;
      for (var b = 0; b < bodies.length && !nearBody; b++) {
        if (boxOverlap(t.box, bodies[b].rect, 1.5)) nearBody = true;
      }
      if (nearBody) continue;

      for (var j = 0; j < wires.length; j++) {
        // no shrink: a text box is only ~5 units tall and the wire usually runs\n        // along its baseline edge, which a shrink would hide\n        if (!segHitsRect(wires[j].a, wires[j].b, t.box, 0)) continue;
        out.push({
          kind: "TXT-WIRE",
          refs: [t.text, wires[j].net || "?"],
          rect: t.box,
          msg: '丝印压导线："' + t.text + '" 被导线从中间穿过' +
               (wires[j].net ? "（网络 " + wires[j].net + "）" : "") +
               " " + fmt(t.box),
        });
        break;
      }
    }
    return out;
  }

  /** How much of segment a-b lies inside rect, in units. */
  function segRectOverlapLength(a, b, r, shrink) {
    var s = shrink || 0;
    var rect = [r[0] + s, r[1] + s, r[2] - s, r[3] - s];
    if (rect[2] <= rect[0] || rect[3] <= rect[1]) return 0;
    var t = clipSeg(a, b, rect);
    if (!t) return 0;
    var len = Math.hypot(b[0] - a[0], b[1] - a[1]);
    return (t[1] - t[0]) * len;
  }

  function clipSeg(a, b, rect) {
    var x0 = rect[0], y0 = rect[1], x1 = rect[2], y1 = rect[3];
    var dx = b[0] - a[0], dy = b[1] - a[1];
    var t0 = 0, t1 = 1;
    var edges = [[-dx, a[0] - x0], [dx, x1 - a[0]], [-dy, a[1] - y0], [dy, y1 - a[1]]];
    for (var i = 0; i < edges.length; i++) {
      var p = edges[i][0], q = edges[i][1];
      if (p === 0) {
        if (q < 0) return null;
      } else {
        var t = q / p;
        if (p < 0) { if (t > t1) return null; if (t > t0) t0 = t; }
        else { if (t < t0) return null; if (t < t1) t1 = t; }
      }
    }
    return t0 <= t1 ? [t0, t1] : null;
  }

  /**
   * A wire running through a component body — the component is drawn lying on
   * top of the wire.
   *
   * Wires come from the exported vector drawing, not from
   * sch_PrimitiveWire.line: those two disagree on some nets (the API reported
   * (873,626)-(812,682) where the page renders (873,626)-(812,626)), and this
   * check has to judge what is actually drawn.
   */
  function checkWireThroughSymbol(svgWires, bodies) {
    var out = [];
    if (!svgWires || !svgWires.length) return out;
    var MIN_INTRUSION = 3;   // ignore a wire that only grazes an edge
    for (var i = 0; i < bodies.length; i++) {
      var body = bodies[i];
      // A single-terminal part (test point, probe pad, mounting hole) is a pad ON
      // the net: the wire is supposed to run into its symbol. That is not a
      // component lying on a wire.
      if (body.pins && body.pins.length <= 1) continue;
      for (var j = 0; j < svgWires.length; j++) {
        var w = svgWires[j];
        var inside = segRectOverlapLength(w.a, w.b, body.rect, 1.0);
        if (inside < MIN_INTRUSION) continue;
        // 「接在引脚上」不能无条件放过：
        // 实测有导线从引脚**往本体内部**画进去 5 单位（端点正好在引脚上），
        // 无条件放过就漏报。改为按**扎入深度**判定：
        //   扎入 < max(3, 本体短边 20%)  -> 视为接引脚，放过
        //   扎入更深                    -> 报
        var bw = body.rect[2] - body.rect[0];
        var bh = body.rect[3] - body.rect[1];
        var deepLimit = Math.max(MIN_INTRUSION, Math.min(bw, bh) * 0.20);
        if (inside < deepLimit) continue;
        out.push({
          kind: "SYM-WIRE",
          refs: [body.ref],
          rect: body.rect,
          msg: "器件压导线：" + body.ref + " 本体被一段导线穿过 " + fmt(body.rect) +
               "（落入 " + inside.toFixed(1) + " 单位）",
        });
        break;
      }
    }
    return out;
  }

  /**
   * Any two drawn texts overlapping each other.
   *
   * Distinct from the net-name rule: this covers designators and part values
   * too, which is where the familiar "R21" sitting on "0R" clutter comes from.
   * Pin names are excluded — they are packed by the symbol author on purpose.
   */
  function checkTextOverlap(texts) {
    var out = [];
    // 只报涉及网络名的互压；位号/型号/引脚名之间的贴靠不属于可读性缺陷
    var _netOnly = true;
    var list = [];
    for (var i = 0; i < texts.length; i++) {
      var t = texts[i];
      if (t.inPinGroup) continue;
      if (t.owner && FRAME_OWNERS[t.owner]) continue;
      if (t.text.length < 2) continue;
      list.push(t);
    }
    for (var a = 0; a < list.length; a++) {
      for (var b = a + 1; b < list.length; b++) {
        var pa = probeBoxOf(list[a]), pb = probeBoxOf(list[b]);
        if (!pa || !pb) continue;
        var it = intersect(pa, pb);
        if (!it) continue;
        var ia = (it[2] - it[0]) * (it[3] - it[1]);
        var aa = (list[a].box[2] - list[a].box[0]) * (list[a].box[3] - list[a].box[1]);
        var ba = (list[b].box[2] - list[b].box[0]) * (list[b].box[3] - list[b].box[1]);
        if (aa <= 0 || ba <= 0) continue;
        var ratio = ia / Math.min(aa, ba);
        if (ratio < 0.35) continue;   // a corner clip is not "unreadable"
        // 同一字符串重合 = 同一次渲染被采样两次，或端口名+自动标签同名
        // 只有「同一位置」才算重复渲染；同名但错开 = 重影，要报
        if (String(list[a].text) === String(list[b].text) && nearlySamePos(list[a].box, list[b].box)) continue;
        // 引脚文字之间的贴靠是符号自身排版，跳过；其余（位号/型号/网络名）都算
        if (isPinText(list[a]) && isPinText(list[b])) continue;
        out.push({
          kind: "TXT-TXT",
          refs: [list[a].text, list[b].text],
          rect: it,
          msg: '文字互相重叠："' + list[a].text + '" 与 "' + list[b].text +
               '" 重叠 ' + Math.round(ratio * 100) + "% " + fmt(it),
        });
      }
    }
    return out;
  }

  /**
   * Parse an SVG path `d` attribute into an extent.
   *
   * Handles absolute AND relative commands. Treating the numbers of a relative
   * command as absolute coordinates inflates the bounding box enormously — a
   * test-point symbol whose path used `l`/`v` came out as large as the page and
   * produced a false "device overlap".
   */
  function pathExtent(d) {
    var tok = /([MmLlHhVvCcSsQqTtAaZz])|(-?\d*\.?\d+(?:[eE][-+]?\d+)?)/g;
    var x = 0, y = 0;          // current point
    var sx = 0, sy = 0;        // subpath start
    var minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    var cmd = null;
    var nums = [];

    function note(px, py) {
      if (px < minX) minX = px;
      if (px > maxX) maxX = px;
      if (py < minY) minY = py;
      if (py > maxY) maxY = py;
    }

    var m;
    while ((m = tok.exec(d))) {
      if (m[1]) {
        cmd = m[1];
        nums = [];
        if (cmd === "Z" || cmd === "z") { x = sx; y = sy; note(x, y); }
        continue;
      }
      nums.push(Number(m[2]));
      if (!cmd) continue;

      var rel = cmd === cmd.toLowerCase();
      var C = cmd.toUpperCase();

      // consume complete parameter groups as they arrive
      var need = { M: 2, L: 2, T: 2, H: 1, V: 1, C: 6, S: 4, Q: 4, A: 7 }[C];
      if (!need || nums.length < need) continue;

      var a = nums.slice(0, need);
      nums = nums.slice(need);

      if (C === "H") {
        x = rel ? x + a[0] : a[0];
        note(x, y);
      } else if (C === "V") {
        y = rel ? y + a[0] : a[0];
        note(x, y);
      } else if (C === "M" || C === "L" || C === "T") {
        x = rel ? x + a[0] : a[0];
        y = rel ? y + a[1] : a[1];
        if (C === "M") { sx = x; sy = y; }
        note(x, y);
      } else if (C === "C") {
        var c1x = rel ? x + a[0] : a[0], c1y = rel ? y + a[1] : a[1];
        var c2x = rel ? x + a[2] : a[2], c2y = rel ? y + a[3] : a[3];
        var ex = rel ? x + a[4] : a[4], ey = rel ? y + a[5] : a[5];
        note(c1x, c1y); note(c2x, c2y); note(ex, ey);
        x = ex; y = ey;
      } else if (C === "S" || C === "Q") {
        var qx = rel ? x + a[0] : a[0], qy = rel ? y + a[1] : a[1];
        var xe = rel ? x + a[2] : a[2], ye = rel ? y + a[3] : a[3];
        note(qx, qy); note(xe, ye);
        x = xe; y = ye;
      } else if (C === "A") {
        var ax = rel ? x + a[5] : a[5], ay = rel ? y + a[6] : a[6];
        note(ax, ay);
        x = ax; y = ay;
      }

      // an M followed by more pairs behaves like L
      if (C === "M") cmd = rel ? "l" : "L";
    }

    if (minX === Infinity) return null;
    return [minX, minY, maxX, maxY];
  }

  /**
   * Merge the two body sources into the list the checks use.
   *
   * The DRAWN outline wins over `bodyBBox`. `bodyBBox` is derived from source
   * data and drifts on some symbols: a test point whose drawn shape sits at
   * y 635..648 was reported by bodyBBox at y 616..635, which made it "overlap"
   * a resistor 20 units away. Since the rule is about what the drawing LOOKS
   * like, the drawing is the authority.
   *
   * Pins always come from bodyBBox (the SVG carries no pin semantics), so a part
   * whose body came from the drawing keeps its pin positions.
   */
  function buildBodies(collected, svgData) {
    var drawn = svgData ? bodyFromGroups(collected.allParts, svgData.partGroups) : {};
    var byBodyBBox = {};
    for (var i = 0; i < collected.bodies.length; i++) {
      byBodyBBox[collected.bodies[i].ref] = collected.bodies[i];
    }

    var out = [];
    var seen = {};
    for (var ap = 0; ap < collected.allParts.length; ap++) {
      var ref = collected.allParts[ap].ref;
      if (seen[ref]) continue;
      seen[ref] = 1;
      var pins = byBodyBBox[ref] ? byBodyBBox[ref].pins : [];
      if (drawn[ref]) {
        out.push({ ref: ref, rect: drawn[ref], pins: pins,
                   from: byBodyBBox[ref] ? "drawn" : "drawn-only" });
      } else if (byBodyBBox[ref]) {
        out.push({ ref: ref, rect: byBodyBBox[ref].rect, pins: pins, from: "bodyBBox" });
      }
    }
    return out;
  }

  /**
   * Text touching a net symbol (net port or net flag).
   * A net symbol's own name is skipped; anything else landing on the shape is
   * reported, which is the "value text must not touch the net symbol" rule.
   */
  /** 文字（内缩后）与目标矩形的重叠面积占文字框的比例。 */
  function overlapRatioOf(t, rect) {
    var b = probeBoxOf(t);
    if (!b) return 0;
    var it = intersect(b, rect);
    if (!it) return 0;
    var ta = (b[2] - b[0]) * (b[3] - b[1]);
    if (ta <= 0) return 0;
    return ((it[2] - it[0]) * (it[3] - it[1])) / ta;
  }

  /**
   * 两个文字框是否「几乎完全重合」= 同一处重复渲染（应当忽略）。
   *
   * 早期我用「文字内容相同」作判据，判错了：真实图纸里存在**同名但带偏移**的
   * 两个网络名（端口自带名 + 另一处标签），画面上是明显的重影，属于缺陷。
   * 现在改为按几何判断：中心距离 < 2 单位才算同一处。
   */
  function nearlySamePos(a, b) {
    var ax = (a[0] + a[2]) / 2, ay = (a[1] + a[3]) / 2;
    var bx = (b[0] + b[2]) / 2, by = (b[1] + b[3]) / 2;
    return Math.hypot(ax - bx, ay - by) < 2.0;
  }

  /** 文字中心落在这个符号框内 -> 它就是该符号自己的名字（自己压自己不算缺陷）。 */
  function isOwnNetSym(t, rect) {
    if (!t || !rect) return false;
    var cx = (t.box[0] + t.box[2]) / 2, cy = (t.box[1] + t.box[3]) / 2;
    return (cx >= rect[0] - 2 && cx <= rect[2] + 2 && cy >= rect[1] - 2 && cy <= rect[3] + 2);
  }

  function checkTextOverNetSymbol(texts, netSyms) {
    var out = [];
    if (!netSyms || !netSyms.length) return out;
    for (var i = 0; i < texts.length; i++) {
      var t = texts[i];
      if (t.owner && FRAME_OWNERS[t.owner]) continue;
      if (t.text.length < 2) continue;
      if (!isNetLabelText(t) && !isNetSymNameText(t)) continue;
      for (var j = 0; j < netSyms.length; j++) {
        var it = intersect(t.box, netSyms[j].rect);
        if (!it) continue;

        // A symbol's name drawn INSIDE its shape is the normal rendering.
        var ta = (t.box[2] - t.box[0]) * (t.box[3] - t.box[1]);
        var ia = (it[2] - it[0]) * (it[3] - it[1]);
        if (ta > 0 && ia / ta >= 0.9) continue;

        // The bounding box of a net symbol is mostly empty space, so test the
        // 端口/旗标自己的名字压自己的图形是必然的，跳过（实测 37/37 都属此）
        if (isOwnNetSym(t, netSyms[j].rect)) continue;
        // DRAWN segments: text crossing an outline is the defect.
        var touches = false;
        var segs = netSyms[j].segs || [];
        for (var k3 = 0; k3 < segs.length; k3++) {
          if (segHitsRect(segs[k3][0], segs[k3][1], t.box, 0)) { touches = true; break; }
        }
        if (!touches) continue;

        // A corner clip is not "text on the symbol". Measured on a real page:
        //   VC1          overlaps 1 x 3 units of a 10 x 40 port  -> noise
        //   400nF/...    overlaps 10 x 5.2 units, spanning the port width -> real
        // So require the text to cut ACROSS the symbol and to go in deep enough.
        var symW = netSyms[j].rect[2] - netSyms[j].rect[0];
        var symH = netSyms[j].rect[3] - netSyms[j].rect[1];
        var ow = it[2] - it[0], oh = it[3] - it[1];
        var crossesAcross = (ow >= symW * 0.8) || (oh >= symH * 0.8);
        var deepEnough = (ow >= 2) && (oh >= 1.5);
        if (!crossesAcross || !deepEnough) continue;
        out.push({
          kind: "TXT-NET",
          refs: [t.text, netSyms[j].kind],
          textId: t.svgId,
          rect: t.box,
          msg: '文字压网络符号："' + t.text + '" 碰到 ' +
               (netSyms[j].kind === "netport" ? "网络端口" : "网络标识") +
               " 图形 " + fmt(netSyms[j].rect),
        });
        break;
      }
    }
    return out;
  }

  /**
   * Pair each component with the drawn part group that contains its anchor.
   * The smallest containing group wins, so a nested symbol does not steal a
   * large neighbour's box.
   */
  function bodyFromGroups(allParts, groups) {
    var byRef = {};
    if (!groups || !groups.length) return byRef;
    for (var i = 0; i < allParts.length; i++) {
      var part = allParts[i];
      var best = null;
      var bestArea = Infinity;
      for (var g = 0; g < groups.length; g++) {
        var r = groups[g].rect;
        if (!(part.x >= r[0] - 1 && part.x <= r[2] + 1 &&
              part.y >= r[1] - 1 && part.y <= r[3] + 1)) continue;
        var a = (r[2] - r[0]) * (r[3] - r[1]);
        if (a < bestArea) { bestArea = a; best = r; }
      }
      if (best) byRef[part.ref] = best;
    }
    return byRef;
  }
  // ---------------------------------------------------------------- checks

  function checkBodies(bodies) {
    var out = [];
    for (var i = 0; i < bodies.length; i++) {
      for (var j = i + 1; j < bodies.length; j++) {
        // Two single-terminal pads (test points, probe pads) placed on adjacent
        // grid steps have overlapping symbol loops by construction: the loop is
        // ~17 units across while the grid pitch is 10. Their pads are distinct,
        // so "bodies overlap" is not a defect between them.
        var pi = bodies[i].pins ? bodies[i].pins.length : 0;
        var pj = bodies[j].pins ? bodies[j].pins.length : 0;
        if (pi <= 1 && pj <= 1) continue;
        if (boxOverlap(bodies[i].rect, bodies[j].rect, SHRINK)) {
          out.push({ kind: "SYM-SYM", refs: [bodies[i].ref, bodies[j].ref],
                     rect: bodies[i].rect,
                     msg: "器件重叠：" + bodies[i].ref + " 与 " + bodies[j].ref });
        }
      }
    }
    return out;
  }

  /**
   * Text drawn across a symbol body.
   *
   * Calibrated against a real page (83 raw box overlaps, nearly all legitimate):
   *   pin names   D1/D2/G1/S1   widthRatio 1.00  -> text fits inside the body
   *   designators C18/R13       heightRatio 0.20 -> grazing the body edge
   *   real defect LED1          widthRatio 0.62, heightRatio 1.00 -> the text is
   *                             WIDER than the symbol and passes through it
   *
   * So the signature is "sticks out along the text direction AND overlaps deeply
   * across it". That keeps pin names and edge-sitting designators out.
   */
  function checkTextOverSymbol(texts, bodies) {
    var out = [];
    for (var i = 0; i < texts.length; i++) {
      var t = texts[i];
      if (t.owner && FRAME_OWNERS[t.owner]) continue;

      // 引脚名/编号画在符号内部是设计使然，跳过。
      if (isPinText(t)) continue;
      // 位号/型号一律参与判定（用户裁决：贴边可以，压上去不行）。
      // 短文本（R7）也要查，所以不再用「长度 ≥ 5」挡掉。
      if (t.text.length < 2) continue;
      var vertical = Math.abs(((t.angle % 180) + 180) % 180 - 90) < 1;
      // 注意：判定几何必须用**原始**文字框。内缩只用于「贴边是否算碰到」的初筛，
      // 拿内缩后的框去算穿透深度会把 2 单位压成 1 单位，长文字横穿窄器件就漏报了。
      for (var j = 0; j < bodies.length; j++) {
        var it = intersect(t.box, bodies[j].rect);
        if (!it) continue;

        var tw = t.box[2] - t.box[0], th = t.box[3] - t.box[1];
        var iw = it[2] - it[0], ih = it[3] - it[1];
        if (tw <= 0 || th <= 0) continue;

        var bodyW = bodies[j].rect[2] - bodies[j].rect[0];
        var bodyH = bodies[j].rect[3] - bodies[j].rect[1];

        // along = direction the text runs; cross = perpendicular
        var alongRatio = vertical ? (ih / th) : (iw / tw);
        var crossRatio = vertical ? (iw / tw) : (ih / th);

        // Case A: the text cuts ACROSS the symbol.
        //
        // Three conditions, all needed. Measured cases:
        //   "NCD0603R1" over an LED  : overlap spans the whole symbol width, deep
        //   "BAT_STAT1" beside its own symbol : overlap is 8 of 22 units wide,
        //        i.e. the designator merely touches the edge — normal drawing
        // So the overlap must reach most of the symbol's extent, not just clip it.
        // 判定「压住」的两条路径（满足其一即可）：
        //   A. 重叠面积占文字框比例够大（短文字压在符号上）
        //   B. 文字**完整横跨**符号本体（长文字穿过窄器件，面积占比低但视觉上就是横穿）
        var areaRatio = (iw * ih) / (tw * th);
        var bw0 = bodies[j].rect[2] - bodies[j].rect[0];
        var bh0 = bodies[j].rect[3] - bodies[j].rect[1];
        var crossesFully = (bw0 > 0 && iw >= bw0 * 0.85) || (bh0 > 0 && ih >= bh0 * 0.85);
        if (areaRatio < TEXT_OVERLAP_RATIO && !crossesFully) continue;

        var spanAlong = vertical ? bodyH : bodyW;
        var extentAlong = vertical ? ih : iw;
        var coversSymbol = spanAlong > 0 && (extentAlong / spanAlong) >= 0.6;
        // 完整横跨本体时，只要扎进去有 1.5 单位以上就算压住；
        // 否则仍要求穿透半个文字厚度（避免把贴边当成压住）。
        var penetrate = crossesFully
          ? ((iw >= 1.5) && (ih >= 1.5))
          : (crossRatio >= 0.5);
        if (alongRatio < 0.85 && penetrate && coversSymbol) {
          out.push({
            kind: "TXT-SYM",
            refs: [t.text, bodies[j].ref],
            textId: t.svgId,
            rect: t.box,
            msg: '文字压器件："' + t.text + '" 穿过 ' + bodies[j].ref +
                 " 本体 " + fmt(t.box) +
                 "（文字伸出符号 " + Math.round((1 - alongRatio) * 100) + "%）",
          });
          break;
        }

        // Case B: the text sits entirely inside the body of a SMALL part, where
        // squeezing it in is what makes the drawing unreadable (a value such as
        // "100K" dropped into a resistor rectangle).
        //
        // Measured on this page: an IC part number inside a 50x50 symbol covers
        // 87% of its width, while pin names cover 22%. Ratio alone therefore
        // cannot separate them — body SIZE can: a big symbol has room for its
        // part number, a passive does not.
        var contained = (iw * ih) / (tw * th);
        var textW = vertical ? th : tw;
        var textH = vertical ? tw : th;
        var spanW = vertical ? bodyH : bodyW;
        var spanH = vertical ? bodyW : bodyH;
        var smallPart = (bodyW * bodyH) <= SMALL_PART_AREA;
        if (smallPart && contained >= 0.9 &&
            (textW / (spanW || 1) >= 0.5 || textH / (spanH || 1) >= 0.5)) {
          out.push({
            kind: "TXT-SYM",
            refs: [t.text, bodies[j].ref],
            textId: t.svgId,
            rect: t.box,
            msg: '文字压器件："' + t.text + '" 完整落在 ' + bodies[j].ref +
                 " 本体内部 " + fmt(t.box),
          });
          break;
        }
      }
    }
    return out;
  }

  /** Two net names drawn on top of each other. */
  function checkLabelOverlap(texts) {
    var labels = [];
    for (var i = 0; i < texts.length; i++) {
      var o = texts[i].owner;
      if (o && PIN_TEXT_OWNERS[o]) continue;
      if (o && FRAME_OWNERS[o]) continue;
      if (o === "part" || o === "part_attr") continue;
      labels.push(texts[i]);
    }
    var out = [];
    for (var a = 0; a < labels.length; a++) {
      for (var b = a + 1; b < labels.length; b++) {
        if (!boxOverlap(labels[a].box, labels[b].box, SHRINK)) continue;
        out.push({ kind: "LBL-LBL", refs: [labels[a].text, labels[b].text],
                   rect: labels[a].box,
                   msg: '网络名重叠："' + labels[a].text + '" 与 "' + labels[b].text +
                        '" ' + fmt(labels[a].box) });
      }
    }
    return out;
  }

  /**
   * A wire end that reaches nothing.
   *
   * A wire that carries a net name is NOT dangling: naming it is exactly how a
   * net is declared, whether the connection is a connector, an off-page port or
   * an implicit same-name net elsewhere. Only a wire with no net AND no
   * physical attachment is a real stray.
   */
  /**
   * A free text that NAMES A NET.
   *
   * EasyEDA renders a net label for every wire that carries a net name, and those
   * labels are plain free text. They must never touch a symbol body, a pin name,
   * a pin number, or another net label — touching is already a defect, unlike
   * value text inside an IC where a partial overlap is normal.
   */
  function isNetLabelText(t) {
    if (!t || !t.text) return false;
    // 明确的网络标签（属性层判定），优先于 SVG 分组推断
    if (t.isNetLabelAttr) return true;
    if (t.inPinGroup || t.inPartGroup || t.inNetGroup) return false;
    var s = String(t.text).trim();
    if (!s || s.length > 20) return false;
    if (/^\d+$/.test(s)) return false;              // page / sheet frame numbers
    return /^[A-Za-z0-9_+#\-\/.$]+$/.test(s);       // net names: no spaces, no CJK
  }

  /**
   * 由「重叠几何」直接算出最小逃逸位移，而不是盲扫方向。
   *
   * 用户提的思路（实测更准）：算出两者的重叠矩形，沿**重叠更薄的轴**把文字推到
   * 对方外侧。例如文字右半边压在符号左边上 -> 文字只需向右挪「重叠宽 + 余量」。
   *
   * 比起「±step 扫 9 个方向」，这样一步就能得到恰好够用的位移：
   * 候选少、命中率高，也不会把标签推得太远。
   */
  function escapeVec(tb, ob, pad) {
    var it = intersect(tb, ob);
    if (!it) return null;
    var p = (pad === undefined) ? 3 : pad;
    var tcx = (tb[0] + tb[2]) / 2, tcy = (tb[1] + tb[3]) / 2;
    var thw = (tb[2] - tb[0]) / 2, thh = (tb[3] - tb[1]) / 2;

    // 情形一：文字整体落在障碍内部（典型：标签写在 IC 本体里）。
    // 只推「重叠宽度」推不出去，必须推到最近的那条边之外。
    var inside = tcx > ob[0] && tcx < ob[2] && tcy > ob[1] && tcy < ob[3];
    if (inside) {
      var dl = tcx - ob[0], dr = ob[2] - tcx;
      var db = tcy - ob[1], dt = ob[3] - tcy;
      var m = Math.min(dl, dr, db, dt);
      if (m === dl) return [-(dl + thw + p), 0];
      if (m === dr) return [(dr + thw + p), 0];
      if (m === db) return [0, -(db + thh + p)];
      return [0, (dt + thh + p)];
    }

    // 情形二：部分重叠 —— 沿重叠更薄的轴推到对方外侧
    var ox = it[2] - it[0], oy = it[3] - it[1];
    if (ox <= oy) {
      return [tcx <= (ob[0] + ob[2]) / 2 ? -(ox + p) : (ox + p), 0];
    }
    return [0, tcy <= (ob[1] + ob[3]) / 2 ? -(oy + p) : (oy + p)];
  }

  /** 网络符号（端口/旗标）自带的名字文字 */
  function isNetSymNameText(t) {
    if (!t) return false;
    var own = t.owner;
    return !!(t.inNetGroup || own === "netsym" || own === "netflag" || own === "netport");
  }

  function isPinText(t) {
    return !!(t && (t.inPinGroup || t.owner === "pin"));
  }

  /** Part designator / value text (not pin text, not net symbol text). */
  function isPartAttrText(t) {
    if (!t || !t.text) return false;
    if (isPinText(t) || t.inNetGroup) return false;
    return !!(t.inPartGroup || t.owner === "part");
  }

  /**
   * Net-label legibility. Zero tolerance on purpose:
   *  - LBL-SYM  net name touching a symbol body
   *  - LBL-PIN  net name touching a pin name or pin number
   *  - LBL-LBL  two net names overlapping
   *
   * The general text rules use a "covered enough to matter" threshold, which is
   * right for value text inside an IC but wrong for a net name: a net name that
   * clips the corner of a body or a pin number is already misread.
   */
  /** Do two segments cross at an interior point of both? */
  function segCrossesStrict(a, b, c, d, tol) {
    var t = tol || 0.5;
    function ccw(p, q, r) {
      return (r[1] - p[1]) * (q[0] - p[0]) - (q[1] - p[1]) * (r[0] - p[0]);
    }
    var d1 = ccw(c, d, a), d2 = ccw(c, d, b), d3 = ccw(a, b, c), d4 = ccw(a, b, d);
    var proper = ((d1 > 0) !== (d2 > 0)) && ((d3 > 0) !== (d4 > 0));
    if (!proper) return false;
    function near(p, q) {
      return Math.abs(p[0] - q[0]) <= t && Math.abs(p[1] - q[1]) <= t;
    }
    if (near(a, c) || near(a, d) || near(b, c) || near(b, d)) return false;
    return true;
  }

  /**
   * Net symbol (ground / power flag) drawn geometry crossing a wire.
   *
   * A flag must point AWAY from the wire that feeds it. When the orientation is
   * wrong its bars sit across the wire and the wire appears to run through the
   * symbol - which is also what happens when a flag is dropped on top of a wire.
   */
  function checkNetSymbolOverWire(netSyms, svgWires) {
    var out = [];
    if (!netSyms || !netSyms.length || !svgWires || !svgWires.length) return out;
    for (var i = 0; i < netSyms.length; i++) {
      var segs = netSyms[i].segs || [];
      for (var s1 = 0; s1 < segs.length; s1++) {
        for (var w = 0; w < svgWires.length; w++) {
          if (segCrossesStrict(segs[s1][0], segs[s1][1],
                               svgWires[w].a, svgWires[w].b, 0.5)) {
            out.push({
              kind: "FLAG-WIRE",
              refs: [netSyms[i].kind],
              rect: netSyms[i].rect,
              msg: "网络符号图形压导线：" + netSyms[i].kind + " 的线条穿过导线 " +
                   fmt([svgWires[w].a[0], svgWires[w].a[1], svgWires[w].b[0], svgWires[w].b[1]]) +
                   "（符号朝向应与导线方向一致、向外延伸）",
            });
            s1 = segs.length;   // one report per symbol is enough
            break;
          }
        }
      }
    }
    return out;
  }

  function checkNetLabelLegibility(texts, bodies, netSyms) {
    var out = [];
    var labels = [];
    for (var i = 0; i < texts.length; i++) {
      // 网络标签 与 网络符号(电源/地)自带的名字 都要纳入：
      // 用户实测「VCC 电源符号的名字压住引脚编号」属于必须报的缺陷，
      // 早期只收 isNetLabelText 会把符号名整类漏掉。
      if (isNetLabelText(texts[i]) || isNetSymNameText(texts[i])) labels.push(texts[i]);
    }
    if (!labels.length) return out;

    var TOUCH = 0.6;   // ignore sub-pixel adjacency only

    for (var a = 0; a < labels.length; a++) {
      var la = labels[a];
      var boxA = shrinkBox(la.box, -TOUCH);

      for (var b = 0; b < (bodies || []).length; b++) {
        if (!intersect(boxA, bodies[b].rect)) continue;
        // 重叠占比不够就放过：贴着符号边是正常画法
        if (overlapRatioOf(la, bodies[b].rect) < TEXT_OVERLAP_RATIO) continue;
        // 网络名就挂在这个器件自己的引脚旁边 -> 正常画法，不报。
        // 判定：标签中心离该器件任一引脚足够近（同一器件、自身网络名）。
        var ownPart = false;
        var bx = (la.box[0] + la.box[2]) / 2, by = (la.box[1] + la.box[3]) / 2;
        var pinsOfBody = bodies[b].pins || [];
        for (var pb = 0; pb < pinsOfBody.length; pb++) {
          var dx = pinsOfBody[pb][0] - bx, dy = pinsOfBody[pb][1] - by;
          if (dx * dx + dy * dy <= SELF_LABEL_RADIUS * SELF_LABEL_RADIUS) { ownPart = true; break; }
        }
        if (ownPart) continue;
        out.push({
          kind: "LBL-SYM", refs: [la.text, bodies[b].ref], rect: la.box,
          msg: "网络名压器件：" + la.text + " 碰到 " + bodies[b].ref + " 本体 " + fmt(la.box),
        });
      }

      for (var p = 0; p < texts.length; p++) {
        if (!isPinText(texts[p])) continue;
        var itp = intersect(boxA, texts[p].box);
        if (!itp) continue;
        // 引脚编号/引脚名是很小的字，用「占标签的比例」会几乎永远是 0，漏判。
        // 改为两个判据满足其一即报：
        //   A. 覆盖引脚文字面积 >= 10%
        //   B. 在任一轴上占引脚文字长度 >= 35%（细长竖压也算压住）
        var pw = texts[p].box[2] - texts[p].box[0];
        var ph = texts[p].box[3] - texts[p].box[1];
        var coverPin = (pw > 0 && ph > 0) ? ((itp[2] - itp[0]) * (itp[3] - itp[1])) / (pw * ph) : 0;
        var spanPin = Math.max(ph > 0 ? (itp[3] - itp[1]) / ph : 0, pw > 0 ? (itp[2] - itp[0]) / pw : 0);
        if (coverPin < 0.10 && spanPin < 0.35) continue;
        out.push({
          kind: "LBL-PIN", refs: [la.text, texts[p].text], rect: la.box,
          msg: "网络名压引脚编号：" + la.text + " 碰到引脚文字 \"" + texts[p].text +
               "\" " + fmt(texts[p].box),
        });
      }

      for (var r2 = 0; r2 < texts.length; r2++) {
        if (!isPartAttrText(texts[r2])) continue;
        if (!intersect(boxA, texts[r2].box)) continue;
        out.push({
          kind: "LBL-ATTR", refs: [la.text, texts[r2].text], rect: la.box,
          msg: "网络名压位号/参数：\"" + la.text + "\" 碰到文字 \"" + texts[r2].text +
               "\" " + fmt(texts[r2].box),
        });
      }

      for (var ns = 0; ns < (netSyms || []).length; ns++) {
        // 这是它自己那个符号的名字，压自己的图形是必然且正常的（实测 86/86 都属此）
        if (isOwnNetSym(la, netSyms[ns].rect)) continue;
        var segs = netSyms[ns].segs || [];
        var hitSym = false;
        for (var sk = 0; sk < segs.length && !hitSym; sk++) {
          if (segHitsRect(segs[sk][0], segs[sk][1], boxA, 0)) hitSym = true;
        }
        if (!hitSym) continue;
        if (overlapRatioOf(la, netSyms[ns].rect) < TEXT_OVERLAP_RATIO) continue;
        out.push({
          kind: "LBL-NETSYM", refs: [la.text], rect: la.box,
          msg: "网络名压网络符号图形：\"" + la.text + "\" 碰到 " + netSyms[ns].kind +
               " 的线条 " + fmt(la.box),
        });
      }

      for (var n2 = 0; n2 < texts.length; n2++) {
        // the raw owner is the SVG c_partid ("netflag"/"netport"); describe()
        // normalises those to "netsym", lint() sees the raw value
        var nOwn = texts[n2].owner;
        if (!texts[n2].inNetGroup &&
            nOwn !== "netsym" && nOwn !== "netflag" && nOwn !== "netport") continue;
        var itA2 = intersect(boxA, texts[n2].box);
        if (!itA2) continue;
        // 文字框自带留白，仅仅相交不代表字形相压（实测「150kΩ / GND」框相交但画面明显分开）。
        // 要求：占较小文字面积 >= 20%，或在两个轴上都真正压进去 >= 2 单位。
        var aa2 = (boxA[2] - boxA[0]) * (boxA[3] - boxA[1]);
        var bb2 = (texts[n2].box[2] - texts[n2].box[0]) * (texts[n2].box[3] - texts[n2].box[1]);
        var oo2 = (itA2[2] - itA2[0]) * (itA2[3] - itA2[1]);
        var deep2 = ((itA2[2] - itA2[0]) >= 2) && ((itA2[3] - itA2[1]) >= 2);
        if (oo2 / Math.max(Math.min(aa2, bb2), 1) < 0.20 && !deep2) continue;
        if (String(la.text).trim() === String(texts[n2].text).trim() &&
            nearlySamePos(la.box, texts[n2].box)) continue;
        out.push({
          kind: "LBL-NET", refs: [la.text, texts[n2].text], rect: la.box,
          msg: "网络名压网络符号名：\"" + la.text + "\" 碰到 \"" + texts[n2].text +
               "\" " + fmt(texts[n2].box),
        });
      }

      for (var q = a + 1; q < labels.length; q++) {
        var lb = labels[q];
        if (la.text === lb.text && (Math.abs(la.x - lb.x) > 2 || Math.abs(la.y - lb.y) > 2)) {
          // same name far apart is fine (one label per wire end)
        }
        if (!intersect(boxA, lb.box)) continue;
        // 同一个网络名被画两次（网络端口自身名字 + 导线自动标签）是渲染重复，
        // 不是布局缺陷 —— 实测在大量使用端口符号的页面上会淹没真正的问题。
        if (String(la.text) === String(lb.text) && nearlySamePos(la.box, lb.box)) continue;
        out.push({
          kind: "LBL-LBL", refs: [la.text, lb.text], rect: la.box,
          msg: "网络名互相重叠：\"" + la.text + "\" 与 \"" + lb.text + "\" " + fmt(lb.box),
        });
      }
    }
    return out;
  }

  /**
   * A part's own designator / value text overlapping a pin name or pin number.
   * Measured case: a module's value string ran across its GND pin and its GND
   * net label, making both unreadable.
   */
  /**
   * Net-symbol name text over another net symbol's drawing (e.g. two ground
   * flags placed close, so one "GND" lands on the other's bars).
   */
  function checkNetSymNameOverSymbol(texts, netSyms) {
    var out = [];
    if (!netSyms || !netSyms.length) return out;
    for (var i = 0; i < texts.length; i++) {
      var t = texts[i];
      var own = t.owner;
      if (!t.inNetGroup && own !== "netsym" && own !== "netflag" && own !== "netport") continue;
      if (!t.text || t.text.length < 2) continue;
      // 容差：文字框先内缩 TOUCH_TOL 再判定。
      // 用户明确要求「贴得近但没挨到的不算问题」，只有真的压进去才报。
      var probeBox = probeBoxOf(t);
      if (!probeBox) continue;
      if (probeBox[2] <= probeBox[0] || probeBox[3] <= probeBox[1]) continue;
      for (var j = 0; j < netSyms.length; j++) {
        var segs = netSyms[j].segs || [];
        var hit = false;
        for (var k = 0; k < segs.length; k++) {
          if (segHitsRect(segs[k][0], segs[k][1], probeBox, 0)) { hit = true; break; }
        }
        if (!hit) continue;
        // 名字比符号长时它必然穿过自己符号的边线 —— 那是正常现象，不是缺陷。
        // 判据：文字中心落在该符号的框内，就认定是这个符号自己的名字，跳过。
        // （早期这里用「文字上边」当线段去撞符号框，逻辑写错，导致自己压自己
        //   被当成压别人，实测固定产生 62 条永远修不掉的误报。）
        var tcx = (t.box[0] + t.box[2]) / 2;
        var tcy = (t.box[1] + t.box[3]) / 2;
        var sr = netSyms[j].rect;
        if (tcx >= sr[0] - 2 && tcx <= sr[2] + 2 && tcy >= sr[1] - 2 && tcy <= sr[3] + 2) continue;
        out.push({
          kind: "NET-NAME-OVER-NET", refs: [t.text], rect: t.box,
          msg: "接地符号名压到另一个网络符号图形：\"" + t.text + "\" " + fmt(t.box),
        });
      }
    }
    return out;
  }

  /**
   * 网络端口名超出自己的旗标轮廓（标语压到旗标外）。
   *
   * 用户最终裁决：**这是问题** —— 名字整段跑到旗标外面、压住旗标边框，
   * 读图时会误认为是另一个网络。但要放过「轻微溢出」：
   * 只报超出量 > max(4 单位, 旗标长度的 25%) 的情况。
   *
   * 注意与另外几类的区别（它们不是问题）：
   *   - 名字放在旗标里面/边上：正常
   *   - 名字离导线、引脚编号很近：正常
   *   - **GND 旗标（netflag）**：方框很小，名字必然在框外 —— 整类跳过
   *
   * 与 NET-NAME-OVER-NET 的区别：
   *   - 那条查的是「压到别人」；
   *   - 这条查「自己撑破了旗标」，靠移动名字解决。
   */
  function checkNetNameOutOfFlag(texts, netSyms) {
    var out = [];
    if (!texts || !netSyms || !netSyms.length) return out;
    var pad = 1.5;
    for (var i = 0; i < texts.length; i++) {
      var t = texts[i];
      if (!isNetSymNameText(t)) continue;
      if (!t.text || String(t.text).length < 1) continue;
      // 找包含该名字中心（或距其最近）的符号
      var cx = (t.box[0] + t.box[2]) / 2, cy = (t.box[1] + t.box[3]) / 2;
      var best = null, bestD = 1e9;
      for (var j = 0; j < netSyms.length; j++) {
        var r = netSyms[j].rect;
        if (!r) continue;
        // GND 旗标（netflag）的方框很小，名字必然写在框外/压框，
        // 那是立创 GND 符号的固定画法，用户确认「没问题」，一律不报。
        if (String(netSyms[j].kind) === "netflag") continue;
        var d = Math.hypot((r[0] + r[2]) / 2 - cx, (r[1] + r[3]) / 2 - cy);
        if (d < bestD) { bestD = d; best = r; }
      }
      if (!best || bestD > 40) continue;
      var over = 0;
      if (t.box[0] < best[0] - pad) over += (best[0] - t.box[0]);
      if (t.box[2] > best[2] + pad) over += (t.box[2] - best[2]);
      if (t.box[1] < best[1] - pad) over += (best[1] - t.box[1]);
      if (t.box[3] > best[3] + pad) over += (t.box[3] - best[3]);
      // 轻微溢出放过；明显跑出去才报
      var flagLen = Math.max(best[2] - best[0], best[3] - best[1]);
      var limit = Math.max(4, flagLen * 0.25);
      if (over <= limit) continue;
      out.push({
        kind: "NET-NAME-OUT-OF-FLAG", refs: [String(t.text)], rect: t.box,
        msg: "\u7f51\u7edc\u540d\u8d85\u51fa\u81ea\u5df1\u7684\u65d7\u6807\uff1a\"" + String(t.text) +
             "\" \u8d85\u51fa " + Math.round(over) + " \u5355\u4f4d " + fmt(t.box),
      });
    }
    return out;
  }

  function checkAttrOverPinText(texts) {
    var out = [];
    var attrs = [];
    for (var i = 0; i < texts.length; i++) {
      if (isPartAttrText(texts[i])) attrs.push(texts[i]);
    }
    if (!attrs.length) return out;

    for (var a = 0; a < attrs.length; a++) {
      var boxA = shrinkBox(attrs[a].box, -0.6);
      for (var p = 0; p < texts.length; p++) {
        if (!isPinText(texts[p])) continue;
        if (!intersect(boxA, texts[p].box)) continue;
        out.push({
          kind: "ATTR-PIN", refs: [attrs[a].text, texts[p].text], rect: attrs[a].box,
          msg: "位号/参数压引脚文字：\"" + attrs[a].text + "\" 碰到引脚文字 \"" +
               texts[p].text + "\" " + fmt(texts[p].box),
        });
      }
    }
    return out;
  }

  /**
   * A GND net label next to a ground symbol is redundant.
   *
   * A ground flag already declares the net, so EasyEDA drawing "GND" on top of it
   * adds nothing and is what makes the label collide with pin numbers and other
   * text. Ground wires therefore get no net name.
   */
  function checkRedundantGndLabel(texts, hasGroundSymbol) {
    var out = [];
    if (!hasGroundSymbol) return out;
    for (var t = 0; t < texts.length; t++) {
      if (!isNetLabelText(texts[t])) continue;
      if (String(texts[t].text).trim().toUpperCase() !== "GND") continue;
      out.push({
        kind: "LBL-GND", refs: ["GND"], rect: texts[t].box,
        msg: "多余的 GND 网络名：该处已有接地符号，不需要再标 GND " + fmt(texts[t].box),
      });
    }
    return out;
  }

  /**
   * A wire that lands in the MIDDLE of a pin's drawn stub, or that crosses it.
   *
   * A pin has a connection point at its outer end and a short stub toward the
   * body. Wiring must approach end-on, at the connection point, along the pin
   * axis. Anything else produces the "T sitting on the pin" look: the wire's end
   * appears to hang on the pin's stub instead of terminating on the pin.
   */
  /**
   * 【已停用】导线搭在引脚引出线上。
   *
   * 停用原因：实测该页 5 条全部是误报——导线接在引脚连接点、或从别的元件
   * 引脚旁经过，都被判成「横穿引线」。改了两个版本（端点豁免、中段判定）
   * 仍不准。而且它想抓的问题 DRC 本身就会报，属于重复实现，违反
   * 「先 DRC，后画法检查」的既有原则。函数保留，不再加入检查。
   */

  /** 两线段交点（不含平行/共线情形），返回 [x,y] 或 null。 */
  function segIntersection(p1, p2, p3, p4) {
    var d1x = p2[0] - p1[0], d1y = p2[1] - p1[1];
    var d2x = p4[0] - p3[0], d2y = p4[1] - p3[1];
    var den = d1x * d2y - d1y * d2x;
    if (Math.abs(den) < 1e-9) return null;
    var t = ((p3[0] - p1[0]) * d2y - (p3[1] - p1[1]) * d2x) / den;
    var u = ((p3[0] - p1[0]) * d1y - (p3[1] - p1[1]) * d1x) / den;
    if (t < -1e-9 || t > 1 + 1e-9 || u < -1e-9 || u > 1 + 1e-9) return null;
    return [p1[0] + t * d1x, p1[1] + t * d1y];
  }

  /**
   * 游离导线（ORPHAN-WIRE）：整根导线两端都没有落在引脚上，也没有与其它导线相接。
   *
   * 与 WIRE-DANGLE 的区别（用户明确要求）：
   *   WIRE-DANGLE  只看端点是否接引脚；挂了网络名的会被放过
   *   ORPHAN-WIRE  挂着网络名也不放过 —— 没有物理碰到引脚就是游离物
   *
   * 只有「两端都悬空」才报；一端接引脚的就是正常连线。
   */
  function checkOrphanWires(segs, allPins) {
    var out = [];
    if (!segs || !segs.length) return out;
    var TOL = 2.5;

    function nearPin(pt) {
      for (var q = 0; q < allPins.length; q++) {
        var p = allPins[q];
        var px = Array.isArray(p) ? p[0] : p.x;
        var py = Array.isArray(p) ? p[1] : p.y;
        if (px === undefined || py === undefined) continue;
        if (Math.hypot(pt[0] - px, pt[1] - py) <= TOL) return true;
      }
      return false;
    }
    /** 点是否落在某条「别的」线段上（端点或线身） */
    function onOtherSeg(pt, selfIdx) {
      for (var i = 0; i < segs.length; i++) {
        if (i === selfIdx) continue;
        var a = segs[i].a, b = segs[i].b;
        if (!a || !b) continue;
        // 端点到线段距离
        var dx = b[0] - a[0], dy = b[1] - a[1];
        var L2 = dx * dx + dy * dy;
        var t = L2 > 0 ? ((pt[0] - a[0]) * dx + (pt[1] - a[1]) * dy) / L2 : 0;
        if (t < 0) t = 0; else if (t > 1) t = 1;
        var px = a[0] + t * dx, py = a[1] + t * dy;
        if (Math.hypot(pt[0] - px, pt[1] - py) <= TOL) return true;
      }
      return false;
    }

    for (var k = 0; k < segs.length; k++) {
      var sg = segs[k];
      if (!sg.a || !sg.b) continue;
      var cA = nearPin(sg.a) || onOtherSeg(sg.a, k);
      var cB = nearPin(sg.b) || onOtherSeg(sg.b, k);
      if (cA || cB) continue;   // 至少一端有物理连接 -> 正常
      out.push({
        kind: "ORPHAN-WIRE",
        refs: [fmt([sg.a[0], sg.a[1], sg.b[0], sg.b[1]])],
        rect: [Math.min(sg.a[0], sg.b[0]), Math.min(sg.a[1], sg.b[1]),
               Math.max(sg.a[0], sg.b[0]), Math.max(sg.a[1], sg.b[1])],
        msg: "游离导线：两端 " + fmt([sg.a[0], sg.a[1], sg.b[0], sg.b[1]]) +
             " 都没有接到引脚，也没有与其它导线相连（可直接删除）",
      });
    }
    return out;
  }


  function checkWireOnPinStub(wires, allStubs) {
    var out = [];
    var stubs = allStubs || [];
    if (!stubs.length) return out;
    var TOL = 1.5;

    function eq(p, q) {
      return Math.abs(p[0] - q[0]) <= TOL && Math.abs(p[1] - q[1]) <= TOL;
    }
    function strictlyInside(p, a, b) {
      // p on segment a-b, but not within TOL of either end
      if (eq(p, a) || eq(p, b)) return false;
      var dx = b[0] - a[0], dy = b[1] - a[1];
      var L2 = dx * dx + dy * dy;
      if (L2 === 0) return false;
      var t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2;
      if (t <= 0 || t >= 1) return false;
      var px = a[0] + t * dx, py = a[1] + t * dy;
      return (p[0] - px) * (p[0] - px) + (p[1] - py) * (p[1] - py) <= TOL * TOL;
    }

    for (var w = 0; w < wires.length; w++) {
      var seg = wires[w];
      var ends = [seg.a, seg.b];
      for (var s1 = 0; s1 < stubs.length; s1++) {
        var A = stubs[s1][0], B = stubs[s1][1];
        var bad = false;
        for (var e = 0; e < 2 && !bad; e++) {
          if (strictlyInside(ends[e], A, B)) bad = true;
        }
        if (!bad) {
          // 导线横穿引脚引线才算问题；但若交点就在引脚两端附近，
          // 那是「导线接在引脚连接点上」的正常画法（实测 5 条里 4 条属此），
          // 必须排除，否则整板所有正常连接都会被报成缺陷。
          var MARGIN = 3.0;
          if (segCrossesStrict(seg.a, seg.b, A, B, 1.0)) {
            var ip = segIntersection(seg.a, seg.b, A, B);
            if (ip) {
              var dA = Math.hypot(ip[0] - A[0], ip[1] - A[1]);
              var dB = Math.hypot(ip[0] - B[0], ip[1] - B[1]);
              if (dA > MARGIN && dB > MARGIN) bad = true;
            } else {
              bad = true;
            }
          }
        }
        if (!bad) continue;
        out.push({
          kind: "WIRE-PIN-STUB", refs: ["pin"], rect: [A[0] - 6, A[1] - 6, A[0] + 6, A[1] + 6],
          msg: "导线搭在引脚引出线上：导线 " +
               fmt([seg.a[0], seg.a[1], seg.b[0], seg.b[1]]) +
               " 与引脚引出线 " + fmt([A[0], A[1], B[0], B[1]]) +
               " 相交（应从引脚连接点沿引脚轴向引出）",
        });
        break;
      }
    }
    return out;
  }

  function checkDanglingWires(wires, allPins, labelAnchors, allStubs) {
    var out = [];
    var stubs = allStubs || [];
    for (var w = 0; w < wires.length; w++) {
      var seg = wires[w];
      if (seg.net) continue;              // named net -> not stray
      var ends = [seg.a, seg.b];
      for (var e = 0; e < 2; e++) {
        var p = ends[e];
        if (nearPoint(p, allPins, PIN_TOL)) continue;
        // A wire may start at the pin's body-side end and cover the pin stub.
        // That is still an attached wire: the pin's connection point carries the
        // electrical contact. Accept any point along the drawn stub.
        var onStub = false;
        for (var st = 0; st < stubs.length && !onStub; st++) {
          if (pointOnSegment(p, stubs[st][0], stubs[st][1], PIN_TOL)) onStub = true;
        }
        if (onStub) continue;
        if (nearPoint(p, labelAnchors, PIN_TOL)) continue;
        var connected = false;
        for (var o = 0; o < wires.length && !connected; o++) {
          if (o === w) continue;
          if (pointOnSegment(p, wires[o].a, wires[o].b, WIRE_TOL)) connected = true;
        }
        if (!connected) {
          out.push({ kind: "WIRE-DANGLE", refs: ["?"],
                     rect: [p[0] - 4, p[1] - 4, p[0] + 4, p[1] + 4],
                     msg: "游离导线：端点 (" + p[0].toFixed(1) + "," + p[1].toFixed(1) +
                          ") 既没有网络名，也没接到任何引脚、导线或标签" });
        }
      }
    }
    return out;
  }

  // ---------------------------------------------------------------- report

  function fmt(r) {
    return "(" + r[0].toFixed(1) + "," + r[1].toFixed(1) + ")-(" +
           r[2].toFixed(1) + "," + r[3].toFixed(1) + ")";
  }

  /**
   * Markers grouped by rule colour.
   *
   * The rectangle drawn is the COLLISION REGION, not the whole object: a full
   * body box hides where the actual contact is, which is the only thing a person
   * needs to see.
   */
  function markersFor(findings) {
    var byColor = {};
    var seen = {};
    for (var i = 0; i < findings.length; i++) {
      var f = findings[i];
      var key = f.kind + "|" + f.rect.join(",");
      if (seen[key]) continue;
      seen[key] = 1;
      if (!byColor[f.kind]) byColor[f.kind] = [];
      if (f.kind === "WIRE-DANGLE") {
        byColor[f.kind].push({ type: "circle", x: f.rect[0] + 4, y: f.rect[1] + 4, r: 8 });
      } else {
        byColor[f.kind].push({
          type: "rectangle",
          left: f.rect[0], bottom: f.rect[1], right: f.rect[2], top: f.rect[3],
        });
      }
    }
    return byColor;
  }

  var GROUPS = [
    ["SYM-SYM", "器件重叠"],
    ["SYM-WIRE", "器件压导线"],
    ["TXT-SYM", "文字压器件"],
    ["TXT-NET", "文字压网络符号"],
    ["TXT-WIRE", "丝印压导线"],
    ["LBL-LBL", "网络名重叠"],
    ["TXT-TXT", "文字互相重叠"],
    ["WIRE-DANGLE", "游离导线"],
  ];

  function summarize(stats, findings, noBody, textSkipped) {
    var lines = [];
    lines.push("检查器件 " + stats.bodies + " 个" +
               (stats.wires ? "，导线 " + stats.wires + " 段" : "") +
               (stats.texts ? "，文字 " + stats.texts + " 处" : ""));
    lines.push("");

    if (!findings.length) {
      lines.push("未发现问题。");
    } else {
      lines.push("发现 " + findings.length + " 处问题：");
      var shown = 0;
      for (var g = 0; g < GROUPS.length; g++) {
        var kind = GROUPS[g][0];
        var n = 0;
        for (var i = 0; i < findings.length; i++) if (findings[i].kind === kind) n++;
        if (!n) continue;
        lines.push("");
        lines.push("【" + GROUPS[g][1] + "】" + n + " 处");
        for (var j = 0; j < findings.length && shown < 30; j++) {
          if (findings[j].kind !== kind) continue;
          lines.push("  · " + findings[j].msg);
          shown++;
        }
      }
      if (findings.length > shown) {
        lines.push("");
        lines.push("… 另有 " + (findings.length - shown) + " 处，已全部在画布上标出");
      }
    }

    if (textSkipped) {
      lines.push("");
      lines.push("注意：未能导出 SVG 矢量图，文字类检查（文字压器件、网络名重叠）本次跳过。");
    }
    if (noBody.length) {
      lines.push("");
      lines.push("注意：以下 " + noBody.length + " 个器件取不到本体框（多为多子部件符号），本次未参与检查：");
      lines.push("  " + noBody.slice(0, 20).join("、") + (noBody.length > 20 ? " …" : ""));
    }
    return lines.join("\n");
  }

  // ---------------------------------------------------------------- run

  async function runChecks() {
    var collected = await collectBodies();
    var wires = await collectWires();
    var anchors = await collectLabelAnchors();

    var svgData = null;
    try { svgData = await collectTexts(); } catch (e) { svgData = null; }
    var texts = svgData ? svgData.texts : null;

    // The drawn outline is the authority for every body; bodyBBox is only the
    // fallback when a symbol has no SVG group.
    var bodies = buildBodies(collected, svgData);
    var fromSvg = 0;
    for (var bb2 = 0; bb2 < bodies.length; bb2++) {
      if (bodies[bb2].from !== "bodyBBox") fromSvg += 1;
    }
    var svgBodies = svgData ? bodyFromGroups(collected.allParts, svgData.partGroups) : {};
    // Parts that neither source could supply.
    var trulyMissing = collected.noBody.filter(function (rf) { return !svgBodies[rf]; });

    var findings = [];
    findings = findings.concat(checkBodies(bodies));
    if (svgData && svgData.wires) {
      findings = findings.concat(checkWireThroughSymbol(svgData.wires, bodies));
    }
    // SVG 导出的线段有时不含某些导线（实测：扎进器件本体的那一段就不在里面），
    // 因此再用 API 导线补判一遍，两者结果由后续去重合并。
    var apiSegs = [];
    for (var aw = 0; aw < wires.length; aw++) {
      var wobj = wires[aw];
      if (wobj && wobj.line && wobj.line.length >= 4) {
        var wl = wireLineSegments(wobj.line);
        for (var lk = 0; lk < wl.length; lk++) {
          apiSegs.push({ a: [wl[lk][0], wl[lk][1]], b: [wl[lk][2], wl[lk][3]] });
        }
      } else if (wobj && wobj.a && wobj.b) {
        apiSegs.push({ a: wobj.a, b: wobj.b });
      }
    }
    if (apiSegs.length) {
      findings = findings.concat(checkWireThroughSymbol(apiSegs, bodies));
    }
    if (texts && TEXT_RULES_ENABLED) {
      findings = findings.concat(checkNetNameOutOfFlag(texts, svgData.netSyms));
      findings = findings.concat(checkTextOverSymbol(texts, bodies));
      findings = findings.concat(checkTextOverNetSymbol(texts, svgData.netSyms));
      if (ENABLE_TEXT_WIRE) {
        findings = findings.concat(checkTextOverWire(texts, wires, bodies));
      }
      findings = findings.concat(checkLabelOverlap(texts));
      findings = findings.concat(checkTextOverlap(texts));
      findings = findings.concat(checkNetLabelLegibility(texts, bodies, svgData.netSyms));
      findings = findings.concat(checkAttrOverPinText(texts));
      findings = findings.concat(checkRedundantGndLabel(texts, collected.hasGndSymbol));
      findings = findings.concat(checkNetSymNameOverSymbol(texts, svgData.netSyms));
      findings = findings.concat(checkNetSymbolOverWire(svgData.netSyms, svgData.wires));
    }
    findings = findings.concat(checkOrphanWires(wires, collected.allPins));
    findings = findings.concat(checkDanglingWires(wires, collected.allPins, anchors, collected.allStubs));

    var marks = markersFor(findings);
    try { await eda.dmt_EditorControl.removeIndicatorMarkers(); } catch (e) {}
    for (var mk in marks) {
      var colour = MARK_COLORS[mk] || { r: 200, g: 60, b: 60, alpha: 255 };
      var width = (mk === "SYM-SYM" || mk === "SYM-WIRE") ? 2 : 1.5;
      await eda.dmt_EditorControl.generateIndicatorMarkers(marks[mk], colour, width, false);
    }

    return {
      findings: findings,
      textSkipped: !texts,
      stats: {
        bodies: bodies.length,
        bodiesFromSvg: fromSvg,
        // refs that neither bodyBBox nor the drawn outline could supply
        bodiesMissing: collected.noBody.filter(function (rf) {
          return !svgBodies[rf];
        }).length,
        missingRefs: collected.noBody.filter(function (rf) {
          return !svgBodies[rf];
        }),
        wires: wires.length,
        texts: texts ? texts.length : 0,
      },
      msg: summarize(
        { bodies: bodies.length, wires: wires.length, texts: texts ? texts.length : 0, fromSvg: fromSvg },
        findings, trulyMissing, !texts),
    };
  }

  /**
   * What an agent needs per rule: how bad it is. No suggestion, no fix.
   */
  var RULE_META = {
    "SYM-SYM": { severity: "BLOCKER" },
    "ORPHAN-WIRE": { severity: "WARN" },
    "SYM-WIRE": { severity: "BLOCKER" },
    "TXT-SYM": { severity: "WARN" },
    "TXT-NET": { severity: "WARN" },
    "LBL-LBL": { severity: "WARN" },
    "TXT-TXT": { severity: "WARN" },
    "WIRE-DANGLE": { severity: "WARN" },
    "TXT-WIRE": { severity: "WARN" },
  };
  /** Machine-readable rule set. Share it instead of re-deriving thresholds. */
  var RULES = {
    version: 3,
    checks: {
      "SYM-SYM": "器件本体重叠",
      "SYM-WIRE": "器件压导线",
      "TXT-SYM": "文字压器件",
      "TXT-NET": "文字压网络符号",
      "LBL-LBL": "网络名重叠",
      "TXT-TXT": "任意两段文字重叠",
      "WIRE-DANGLE": "游离导线",
      "LBL-SYM": "网络名压器件本体",
      "LBL-PIN": "网络名压引脚编号/引脚名",
      "ATTR-PIN": "位号或参数压引脚文字",
      "LBL-GND": "多余的 GND 网络名",
      "LBL-ATTR": "网络名压位号或参数",
      "LBL-NET": "网络名压网络符号名",
      "LBL-NETSYM": "网络名压网络符号图形",
      "FLAG-WIRE": "网络符号图形压导线（朝向错误或重复放置）",
      "WIRE-PIN-STUB": "导线搭在引脚引出线上（未沿引脚轴向）",
      "NET-NAME-OVER-NET": "接地符号名压其他网络符号",
    },
    thresholds: {
      boxShrink: SHRINK,
      pinTolerance: PIN_TOL,
      wireTolerance: WIRE_TOL,
      smallPartArea: SMALL_PART_AREA,
      textCrossOutRatio: 0.85,
      textCrossDepthRatio: 0.5,
      textInsideContainRatio: 0.9,
      textInsideSpanRatio: 0.5,
      netSymbolSelfContainRatio: 0.9,
      netSymbolCrossRatio: 0.8,
      netSymbolMinDepth: 1.5,
      wireIntrusionMin: 3,
      textWireEnabled: ENABLE_TEXT_WIRE,
    },
    notes: [
      "器件外框优先 bodyBBox，缺失时用 SVG 器件轮廓兜底",
      "导线压器件判定用 SVG 中画出的线，不用 sch_PrimitiveWire.line",
      "文字宽度用 Arial/Helvetica AFM advance（CJK 按全宽 1000/em）",
      "网络符号用真实线段判定，不用矩形包围盒",
      "导线有网络名即不算游离",
    ],
  };

  /** Structured findings for agents. No dialog, no markers. */
  async function lintJSON() {
    var r = await runChecks();
    var counts = {};
    for (var i = 0; i < r.findings.length; i++) {
      var k = r.findings[i].kind;
      counts[k] = (counts[k] || 0) + 1;
    }
    var sevOrder = { BLOCKER: 0, WARN: 1 };
    var list = r.findings.map(function (f, i) {
      var meta = RULE_META[f.kind] || { severity: "WARN" };
      return {
        id: f.kind + "#" + (i + 1),
        rule: f.kind,
        severity: meta.severity,
        message: f.msg,
        refs: f.refs,
        box: f.rect.map(function (v) { return Math.round(v * 10) / 10; }),
        anchor: [Math.round((f.rect[0] + f.rect[2]) / 2 * 10) / 10,
                 Math.round((f.rect[1] + f.rect[3]) / 2 * 10) / 10],
        textId: f.textId || null,
      };
    });
    // Deterministic order: blockers first, then by top-left position. Re-running
    // the check on an unchanged page must produce an identical list.
    list.sort(function (a, b) {
      var d = (sevOrder[a.severity] || 9) - (sevOrder[b.severity] || 9);
      if (d !== 0) return d;
      if (a.box[1] !== b.box[1]) return b.box[1] - a.box[1];
      if (a.box[0] !== b.box[0]) return a.box[0] - b.box[0];
      return a.rule < b.rule ? -1 : 1;
    });
    return {
      ok: true,
      version: EXT_VERSION,
      summary: (list.length ? list.length + " 处问题" : "未发现问题") +
               "（器件 " + r.stats.bodies + " / 导线 " + r.stats.wires +
               " / 文字 " + r.stats.texts + "）",
      counts: counts,
      findings: list,
      stats: r.stats,
      textSkipped: r.textSkipped,
      rules: RULES,
    };
  }


  /** 一次性把整页读进内存模型。 */
  async function collectScene() {
    var collected = await collectBodies();
    var wires = await collectWires();
    var anchors = await collectLabelAnchors();
    var svgData = null;
    try { svgData = await collectTexts(); } catch (e) { svgData = null; }
    var bodies = buildBodies(collected, svgData);
    // 标记网络标签：属性 key 为 "Name" 且父对象不是器件（器件属性旋转/位置不同）
    // 早期只靠 SVG 分组判断，标签放在引脚上时会落进器件组而被漏判（实测 EN/VIN 压引脚编号报不出）
    try {
      if (svgData && svgData.texts) {
        var partIds = {};
        var cs0 = (await eda.sch_PrimitiveComponent.getAll()) || [];
        for (var c0 = 0; c0 < cs0.length; c0++) {
          if (String(cs0[c0].componentType) === "part") partIds[cs0[c0].primitiveId] = 1;
        }
        var at0 = (await eda.sch_PrimitiveAttribute.getAll()) || [];
        var byId0 = {};
        for (var a1 = 0; a1 < at0.length; a1++) byId0[at0[a1].primitiveId] = at0[a1];
        for (var t0 = 0; t0 < svgData.texts.length; t0++) {
          var tx0 = svgData.texts[t0];
          var src0 = tx0.svgId ? byId0[tx0.svgId] : null;
          if (!src0) continue;
          var par0 = src0.parentPrimitiveId;
          if (String(src0.key) === "Name" && !(par0 && partIds[par0])) {
            tx0.isNetLabelAttr = true;
          }
        }
      }
    } catch (e0) {}

    return {
      collected: collected,
      wires: wires,
      anchors: anchors,
      svgData: svgData,
      bodies: bodies,
      texts: svgData ? svgData.texts : null,
      netSyms: svgData ? svgData.netSyms : [],
    };
  }

  /** 页面结构快照（给外部分析用，只读）。 */
  async function snapshot() {
    var scene = await collectScene();
    return {
      bodies: scene.bodies.map(function (b) {
        return { ref: b.ref, box: b.rect.map(function (v) { return Math.round(v * 10) / 10; }),
                 from: b.from, pins: b.pins.length };
      }),
      wires: scene.wires.length,
      texts: (scene.texts || []).map(function (t) {
        return { id: t.svgId, text: t.text,
                 box: t.box.map(function (v) { return Math.round(v * 10) / 10; }),
                 angle: t.angle, owner: t.owner };
      }),
      netSyms: scene.netSyms.length,
    };
  }

  async function runCheck() {
    try {
      var r = await runChecks();
      eda.sys_Dialog.showInformationMessage(r.msg, "图面规范检查", "知道了");
      var counts = {};
      for (var i = 0; i < r.findings.length; i++) {
        counts[r.findings[i].kind] = (counts[r.findings[i].kind] || 0) + 1;
      }
      counts.textSkipped = r.textSkipped;
      counts.stats = r.stats;
      return counts;
    } catch (e) {
      var detail = (e && (e.message || e.msg)) || String(e);
      try { eda.sys_Dialog.showInformationMessage("检查失败：\n" + detail, "图面规范检查", "知道了"); } catch (e2) {}
      return { error: detail };
    }
  }

  async function clearMarkers() {
    try {
      await eda.dmt_EditorControl.removeIndicatorMarkers();
      return true;
    } catch (e) {
      return false;
    }
  }

  /**
   * A compact description of the page an agent can read instead of looking at a
   * picture: parts, wire count, net names and the current findings.
   */
  /** Texts on the page with id and box, so a caller can reason about placement. */
  function textsOf(svgData) {
    if (!svgData || !svgData.texts) return [];
    var out = [];
    for (var i = 0; i < svgData.texts.length; i++) {
      var t = svgData.texts[i];
      out.push({
        textId: t.svgId,
        text: t.text,
        box: [Math.round(t.box[0]), Math.round(t.box[1]), Math.round(t.box[2]), Math.round(t.box[3])],
        fontSize: t.fs,
        rotation: t.angle,
        owner: t.inPinGroup ? "pin" : (t.inPartGroup ? "part" : (t.inNetGroup ? "netsym" : "free")),
      });
    }
    return out;
  }

  async function describePage() {

    var collected = await collectBodies();
    var wires = await collectWires();
    var svgData = null;
    try { svgData = await collectTexts(); } catch (e) { svgData = null; }

    var bodies = buildBodies(collected, svgData);
    var svgBodies2 = svgData ? bodyFromGroups(collected.allParts, svgData.partGroups) : {};

    var nets = {};
    for (var w = 0; w < wires.length; w++) {
      var n = wires[w].net || "";
      if (n) nets[n] = (nets[n] || 0) + 1;
    }

    var parts = bodies.map(function (b) {
      return {
        ref: b.ref,
        box: b.rect.map(function (v) { return Math.round(v * 10) / 10; }),
        bodyFrom: b.from,
        pins: b.pins.length,
      };
    }).sort(function (x, y) { return x.ref.localeCompare(y.ref); });

    return {
      version: EXT_VERSION,
      stats: {
        parts: bodies.length,
        wires: wires.length,
        texts: svgData ? svgData.texts.length : 0,
        netSyms: svgData ? svgData.netSyms.length : 0,
      },
      parts: parts,
      nets: Object.keys(nets).sort().map(function (k) { return { name: k, segments: nets[k] }; }),
      // Every text with its id and box. This is DATA, not advice: a caller can
      // reason about where a label belongs using schematic conventions, which the
      // tool does not model. No candidate positions are offered on purpose —
      // geometric guesses would steer a model towards non-standard placement.
      texts: textsOf(svgData),
      missingBody: collected.noBody.filter(function (rf) {
        return !(svgBodies2[rf]);
      }),
    };
  }

  return {
    runCheck: runCheck,
    snapshot: snapshot,
    clearMarkers: clearMarkers,
    lintJSON: lintJSON,
    describePage: describePage,
    getRules: function () { return RULES; },
    getVersion: function () { return EXT_VERSION; },
  };
})();

// Expose the same results to other extensions and to scripted callers, so any
// agent can drive the check without a dialog.
try {
  if (typeof eda !== "undefined" && eda.sys_ExternalApi &&
      typeof eda.sys_ExternalApi.register === "function") {
    eda.sys_ExternalApi.register(
      "figureCheck", "lint", function () { return edaEsbuildExportName.lintJSON(); },
      {
        title: "图面规范检查",
        description: "检查当前原理图页并返回结构化问题清单（不弹窗、不标记）",
        returns: { type: "Promise<{ok,counts,findings,stats,rules}>", description: "问题清单与判定规则" },
      });
    eda.sys_ExternalApi.register(
      "figureCheck", "snapshot", function () { return edaEsbuildExportName.snapshot(); },
      {
        title: "页面结构快照",
        description: "返回器件本体框、文字包围盒等纯数据，供外部分析与本地求解",
        returns: { type: "Promise<{bodies,wires,texts,netSyms}>", description: "图页结构数据" },
      });
    eda.sys_ExternalApi.register(
      "figureCheck", "describe", function () { return edaEsbuildExportName.describePage(); },
      {
        title: "读取当前图页结构",
        description: "返回当前页的器件、网络、文字统计，供 agent 理解图纸",
        returns: { type: "Promise<{stats,parts,nets,missingBody}>", description: "图页结构摘要" },
      });
  }
} catch (e) { /* external API is optional */ }








































