// Shared layout, theme and helpers for the two study decks.
const pptxgen = require("pptxgenjs");
const fs = require("fs");
const path = require("path");
const JSZip = require("jszip");
const FIG = path.join(__dirname, "..", "figures") + path.sep;

/* pptxgenjs cannot write theme colours, so they are set in the saved file: every scheme colour and the theme name.
   Slides refer to scheme colours, so changing THEME below restyles the whole deck. */
async function applyTheme(file, theme) {
  const zip = await JSZip.loadAsync(fs.readFileSync(file));
  for (const name of Object.keys(zip.files).filter((f) => /^ppt\/theme\/theme\d+\.xml$/.test(f))) {
    let xml = await zip.file(name).async("string");
    for (const [key, hex] of Object.entries(theme.colors))
      xml = xml.replace(new RegExp("<a:" + key + ">[\\s\\S]*?</a:" + key + ">"), "<a:" + key + '><a:srgbClr val="' + hex + '"/></a:' + key + ">");
    xml = xml.replace(/(<a:theme\b[^>]*\bname=")[^"]*(")/, "$1" + theme.name + "$2").replace(/(<a:clrScheme\b[^>]*\bname=")[^"]*(")/, "$1" + theme.name + "$2");
    zip.file(name, xml);
  }
  fs.writeFileSync(file, await zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
}

const THEME = {
  name: "Triage Study",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "141A3C", lt1: "FFFFFF", dk2: "1B2150", lt2: "F3F4FD",
    accent1: "5563F5", accent2: "98A2B8", accent3: "DDE0FD", accent4: "C2410C", accent5: "2F3A8F", accent6: "6B7280",
    hlink: "5563F5", folHlink: "2F3A8F",
  },
};

const IMG = {
  fig_study_design: [1734, 891], fig_outcome_ranking: [2354, 836], fig_alert: [1887, 882], fig_temporal: [1912, 783],
  fig_region: [1271, 783], fig_ablation: [1749, 882], fig_confusion_matrix: [1575, 690], fig_calibration: [1950, 435],
  fig_outcome_calibration: [1260, 570], fig_decision_curve: [990, 585], fig_attribution: [990, 660],
  fig_cost_tradeoff: [960, 570], fig_shap_summary: [1026, 754], app_assess: [1440, 1100], app_performance: [1440, 1100], app_alert: [1440, 1100], app_about: [1440, 1100],
};

function make(footerLabel) {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_16x9";
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  pres.title = "Emergency Triage Priority Prediction using Machine Learning";
  pres.author = "[Author name]";
  const C = pres.SchemeColor;

  pres.defineSlideMaster({
    title: "TITLE_DARK",
    background: { color: "141A3C" },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.7, y: 0.8, w: 7.2, h: 1.6, fontFace: "Cambria", fontSize: 32, bold: true, color: "FFFFFF", valign: "top", align: "left", margin: 0 }, text: "" } },
      { placeholder: { options: { name: "subtitle", type: "body", x: 0.7, y: 2.6, w: 7.2, h: 0.5, fontFace: "Calibri", fontSize: 18, color: "C7CCFB", valign: "top", align: "left", margin: 0 }, text: "" } },
    ],
  });
  pres.defineSlideMaster({
    title: "CONTENT",
    background: { color: "FFFFFF" },
    objects: [
      { text: { text: footerLabel, options: { x: 0.5, y: 5.28, w: 7, h: 0.25, fontSize: 10, color: "6B7280", margin: 0, fontFace: "Calibri" } } },
      { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.3, w: 9.0, h: 0.75, fontFace: "Cambria", fontSize: 30, bold: true, color: "141A3C", valign: "middle", align: "left", margin: 0 }, text: "" } },
    ],
    slideNumber: { x: 9.0, y: 5.28, w: 0.5, h: 0.25, fontSize: 10, color: "6B7280", align: "right", fontFace: "Calibri" },
  });
  pres.defineSlideMaster({
    title: "CLOSING_DARK",
    background: { color: "141A3C" },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.7, y: 0.45, w: 8.6, h: 0.8, fontFace: "Cambria", fontSize: 32, bold: true, color: "FFFFFF", valign: "middle", align: "left", margin: 0 }, text: "" } },
    ],
    slideNumber: { x: 9.0, y: 5.28, w: 0.5, h: 0.25, fontSize: 10, color: "98A2B8", align: "right", fontFace: "Calibri" },
  });
  return { pres, C };
}

// Place an image inside a box, keeping its aspect ratio, centred.
function fit(slide, name, x, y, w, h, alt) {
  const [iw, ih] = IMG[name];
  const r = Math.min(w / iw, h / ih);
  const pw = iw * r, ph = ih * r;
  const isApp = name.startsWith("app_");
  slide.addImage({ path: FIG + name + ".png", x: x + (w - pw) / 2, y: y + (h - ph) / 2, w: pw, h: ph, altText: alt || name,
    ...(isApp ? { line: { color: "DDE0FD", width: 1 } } : {}) });
  return { w: pw, h: ph, x: x + (w - pw) / 2, y: y + (h - ph) / 2 };
}

function card(slide, C, x, y, w, h, name, opts = {}) {
  slide.addShape("roundRect", { x, y, w, h, rectRadius: 0.08, fill: { color: opts.fill || "F3F4FD" }, line: { color: opts.line || "F3F4FD", width: 0.75 },
    objectName: name });
}

// Big number callout: card with number and label.
function stat(slide, C, x, y, w, h, num, label, opts = {}) {
  const dark = !!opts.dark;
  slide.addShape("roundRect", { x, y, w, h, rectRadius: 0.08, fill: { color: dark ? "1B2150" : "F3F4FD" }, line: { color: dark ? "1B2150" : "F3F4FD", width: 0.75 }, objectName: "stat-card " + label });
  slide.addText(num, { x: x + 0.1, y: y + 0.08, w: w - 0.2, h: h * 0.5, fontFace: "Cambria", bold: true, fontSize: opts.numSize || 32,
    color: dark ? "FFFFFF" : "5563F5", align: "left", valign: "middle", margin: 0, fit: "shrink", isTextBox: true, objectName: "stat-number" });
  slide.addText(label, { x: x + 0.1, y: y + h * 0.55, w: w - 0.2, h: h * 0.4, fontSize: opts.labelSize || 13,
    color: dark ? "DDE0FD" : "141A3C", align: "left", valign: "top", margin: 0, isTextBox: true, objectName: "stat-label" });
}

function bullets(slide, items, x, y, w, h, opts = {}) {
  const runs = items.map((t, i) => {
    if (typeof t === "string") return { text: t, options: { bullet: true, breakLine: i < items.length - 1, paraSpaceAfter: opts.gap ?? 6 } };
    return { text: t.text, options: { bullet: true, breakLine: i < items.length - 1, paraSpaceAfter: opts.gap ?? 6, ...t.options } };
  });
  slide.addText(runs, { x, y, w, h, fontSize: opts.size || 14, color: opts.color || "141A3C", valign: "top", margin: 0, isTextBox: true, objectName: opts.name || "bullets" });
}

function caption(slide, text, x, y, w, h = 0.3, opts = {}) {
  slide.addText(text, { x, y, w, h, fontSize: opts.size || 11, color: opts.color || "6B7280", italic: !!opts.italic, align: opts.align || "left", valign: "top", margin: 0, isTextBox: true, objectName: "caption" });
}

function iconCircle(slide, C, x, y, d, label, fill, tc) {
  slide.addShape("ellipse", { x, y, w: d, h: d, fill: { color: fill || "5563F5" }, line: { color: fill || "5563F5", width: 0 }, objectName: "badge " + label });
  slide.addText(label, { x, y, w: d, h: d, fontFace: "Cambria", bold: true, fontSize: Math.round(d * 30), color: tc || "FFFFFF", align: "center", valign: "middle", margin: 0, isTextBox: true, objectName: "badge-text" });
}

// Table with header row in navy, light banding.
function tbl(slide, header, rows, x, y, w, colW, opts = {}) {
  const fs = opts.size || 12;
  const hdr = header.map((t, i) => ({ text: t, options: { bold: true, color: "FFFFFF", fill: { color: "2F3A8F" }, fontSize: fs, align: i === 0 || opts.leftAll ? "left" : (opts.align || "center"), valign: "middle" } }));
  const body = rows.map((r, ri) => r.map((t, i) => {
    let o = { fontSize: fs, color: "141A3C", fill: { color: ri % 2 ? "F3F4FD" : "FFFFFF" }, align: i === 0 || opts.leftAll ? "left" : (opts.align || "center"), valign: "middle" };
    if (typeof t === "object") { o = { ...o, ...t.options }; t = t.text; }
    return { text: t, options: o };
  }));
  slide.addTable([hdr, ...body], { x, y, w, colW, rowH: opts.rowH || 0.32, border: { type: "solid", pt: 0.5, color: "DDE0FD" }, margin: [0.03, 0.08, 0.03, 0.08], fontFace: "Calibri", autoPage: false, objectName: opts.name || "table" });
}

async function finish(pres, file) {
  await pres.writeFile({ fileName: file });
  await applyTheme(file, THEME);
}

module.exports = { make, fit, card, stat, bullets, caption, iconCircle, tbl, finish, THEME };

// Dark title slide with the five-level motif on the right.
function titleSlide(pres, sub, notes) {
  pres.addSection({ title: "Title" });
  const s = pres.addSlide({ masterName: "TITLE_DARK", sectionTitle: "Title" });
  s.addText("Emergency Triage Priority Prediction using Machine Learning", { placeholder: "title" });
  s.addText(sub, { placeholder: "subtitle" });
  s.addText([
    { text: "[Author name]   |   [Roll number]", options: { breakLine: true, paraSpaceAfter: 4 } },
    { text: "Guide: [Guide name]", options: { breakLine: true, paraSpaceAfter: 4 } },
    { text: "[Department]", options: { breakLine: true, paraSpaceAfter: 4 } },
    { text: "[Institute]" },
  ], { x: 0.7, y: 3.55, w: 7.0, h: 1.4, fontSize: 16, color: "FFFFFF", valign: "top", margin: 0, isTextBox: true, objectName: "author-block" });
  const cols = ["5563F5", "6F7BF7", "8993F9", "A3ABFB", "BDC3FC"];
  for (let i = 0; i < 5; i++) {
    const y = 0.75 + i * 0.85;
    s.addShape("ellipse", { x: 8.35, y, w: 0.7, h: 0.7, fill: { color: cols[i] }, line: { color: cols[i], width: 0 }, objectName: "level-circle " + (i + 1) });
    s.addText(String(i + 1), { x: 8.35, y, w: 0.7, h: 0.7, fontFace: "Cambria", bold: true, fontSize: 24, color: i < 3 ? "FFFFFF" : "141A3C", align: "center", valign: "middle", margin: 0, isTextBox: true, objectName: "level-number" });
  }
  s.addNotes(notes);
  return s;
}
module.exports.titleSlide = titleSlide;
