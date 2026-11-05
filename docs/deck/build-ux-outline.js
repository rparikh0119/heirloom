const pptxgen = require("pptxgenjs");
const path = require("path");
const { applyTheme } = require("/root/.claude/skills/synced/58eb1265-eee4-4c80-beb5-0983d3f0f783_49f77f24-fbfe-4ec6-b0b3-087bb61a33e6/pptx/scripts/apply_theme.js");

const DIR = __dirname;
const OUT = path.join(DIR, "Patina-UX-Outline.pptx");

// Patina palette (docs/patina-palette.md)
const P = {
  bg: "1C1F20", card: "262A2B", line: "3A3F40",
  copper: "E6BE85", copperMid: "B19063", bronze: "90774E",
  red: "944920", brown: "825934", dark: "414141", verd: "73CAB1",
  text: "EADCC6", muted: "9C8D78",
};
const STAGES = ["E6BE85", "944920", "9F7448", "414141", "90774E", "73CAB1"];
const STAGE_NAMES = ["New", "Weeks", "Months", "Years", "Turning", "Decades"];

const THEME = {
  name: "Patina",
  headFontFace: "Arial",
  bodyFontFace: "Arial",
  colors: {
    dk1: P.bg, lt1: P.text, dk2: P.card, lt2: P.copper,
    accent1: P.copper, accent2: P.verd, accent3: P.red, accent4: P.bronze, accent5: P.brown, accent6: P.dark,
    hlink: P.verd, folHlink: P.bronze,
  },
};

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9";          // 10 x 5.625 in
pres.author = "Riya Parikh";
pres.title = "Patina: UX Outline";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };

pres.defineSlideMaster({ title: "DARK", background: { color: P.bg }, objects: [] });

const MONO = "Courier New";
let page = 0;
const TOTAL_FEATURES = 10;

function slide(notes) {
  const s = pres.addSlide({ masterName: "DARK" });
  if (notes) s.addNotes(notes);
  page += 1;
  return s;
}

function title(s, t, sub, x = 0.5, w = 9.0) {
  s.addText(t.toUpperCase(), {
    x, y: 0.35, w, h: 0.6, fontFace: "Arial", fontSize: 32, bold: true, color: P.copper,
    charSpacing: 2, margin: 0, isTextBox: true, objectName: "title",
  });
  if (sub) s.addText(sub, {
    x, y: 0.95, w, h: 0.4, fontFace: "Arial", fontSize: 16, italic: true, color: P.muted,
    margin: 0, isTextBox: true, objectName: "subtitle",
  });
}

// The motif: a small six-stage patina strip, bottom right. The lit stage moves from copper to verdigris
// as the feature slides go on, so the deck itself ages.
function stageStrip(s, idx) {
  const x0 = 7.72, y = 5.2, d = 0.16, gap = 0.12;
  STAGES.forEach((c, i) => {
    const lit = i === idx;
    s.addShape(pres.shapes.OVAL, {
      x: x0 + i * (d + gap), y, w: d, h: d,
      fill: { color: c, transparency: lit ? 0 : 70 },
      line: { color: lit ? P.text : c, width: lit ? 1 : 0.5, transparency: lit ? 0 : 60 },
      objectName: `stage_${i}`,
    });
  });
}

// A clip frame: where Riya drops a video in Google Slides.
function clip(s, x, y, w, h, label, what) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, {
    x, y, w, h, rectRadius: 0.12, fill: { color: P.card }, line: { color: P.line, width: 1 },
    objectName: `clip_${label}`,
  });
  s.addText(`CLIP · ${label.toUpperCase()}`, {
    x: x + 0.2, y: y + 0.18, w: w - 0.4, h: 0.3, fontFace: MONO, fontSize: 12, bold: true,
    color: P.verd, margin: 0, isTextBox: true,
  });
  const t = 0.42;                          // a drawn play triangle, so it never turns into an emoji
  s.addShape(pres.shapes.ISOSCELES_TRIANGLE, { x: x + w / 2 - t / 2, y: y + h / 2 - 0.45, w: t, h: t, rotate: 90,
    fill: { color: P.bronze }, line: { width: 0, color: P.bronze }, objectName: `play_${label}` });
  s.addText(what, { x: x + 0.3, y: y + h / 2 + 0.1, w: w - 0.6, h: 0.6, align: "center", valign: "top",
    fontFace: "Arial", fontSize: 14, italic: true, color: P.muted, margin: 0, isTextBox: true });
}

function caption(s, lines, x, y, w, h) {
  s.addText(lines.map((t, i) => ({
    text: t, options: { bullet: { indent: 14 }, breakLine: i < lines.length - 1, paraSpaceAfter: 10 },
  })), {
    x, y, w, h, fontFace: "Arial", fontSize: 16, color: P.text, valign: "top", margin: 0, isTextBox: true,
  });
}

// ---------------------------------------------------------------- 1. Title
{
  const s = slide("Patina is a small desk droid that wears in with use and gets passed down. Everything in this deck runs on Heirloom, the brain I built, driving a virtual robot on my real desk in Quest 3 mixed reality.");
  s.addImage({ path: path.join(DIR, "patina_right.jpg"), x: 5.6, y: 0, w: 4.4, h: 5.625,
               sizing: { type: "cover", w: 4.4, h: 5.625 }, objectName: "title_image" });
  s.addText("PATINA", { x: 0.6, y: 1.55, w: 4.8, h: 1.1, fontFace: "Arial", fontSize: 60, bold: true,
                        color: P.copper, charSpacing: 6, margin: 0, isTextBox: true });
  s.addText("A desk droid that wears in with use", { x: 0.6, y: 2.65, w: 4.8, h: 0.5, fontFace: "Arial",
                        fontSize: 20, italic: true, color: P.text, margin: 0, isTextBox: true });
  s.addText("Riya Parikh  ·  ARVR 455  ·  Proof of concept", { x: 0.6, y: 4.6, w: 4.9, h: 0.35,
                        fontFace: MONO, fontSize: 12, color: P.muted, margin: 0, isTextBox: true });
}

// ---------------------------------------------------------------- 2. Meet Patina
{
  const s = slide("New since midterm: the system keeps the name Heirloom, and the droid itself is Patina. Copper ages through these stages on its own, and wherever hands touch it, it polishes back to bright copper. A worn Patina shows its owner's habits as bright patches.");
  title(s, "Meet Patina", "Named for what copper does when it's kept");
  const rows = [["HEIRLOOM", "The system: the brain, what it learns, and the personality file you keep"],
                ["PATINA", "The droid that carries it, in copper that ages as it's used"]];
  rows.forEach(([k, v], i) => {
    const y = 1.7 + i * 1.35;
    s.addText(k, { x: 0.5, y, w: 4.2, h: 0.4, fontFace: MONO, fontSize: 18, bold: true, color: P.verd, margin: 0, isTextBox: true });
    s.addText(v, { x: 0.5, y: y + 0.42, w: 4.2, h: 0.8, fontFace: "Arial", fontSize: 16, color: P.text, margin: 0, valign: "top", isTextBox: true });
  });
  // the six stages as tiles
  const x0 = 5.2, y0 = 1.6, tw = 1.35, th = 1.35, g = 0.15;
  STAGES.forEach((c, i) => {
    const col = i % 3, row = Math.floor(i / 3);
    const x = x0 + col * (tw + g), y = y0 + row * (th + 0.55);
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: tw, h: th, rectRadius: 0.1, fill: { color: c },
                line: { color: c, width: 0 }, objectName: `tile_${i}` });
    s.addText(STAGE_NAMES[i].toUpperCase(), { x, y: y + th + 0.06, w: tw, h: 0.3, fontFace: MONO, fontSize: 12,
                color: P.muted, margin: 0, isTextBox: true });
  });
  s.addText("Hands polish it back to bright copper", { x: 0.5, y: 4.75, w: 4.4, h: 0.35, fontFace: "Arial",
              fontSize: 14, italic: true, color: P.copperMid, margin: 0, isTextBox: true });
}

// ---------------------------------------------------------------- feature slides
let f = 0;
function featureStage() { const i = Math.min(5, Math.floor(f * 6 / TOTAL_FEATURES)); f += 1; return i; }

// Layout A: big clip left, caption right
function featureA(t, sub, label, what, lines, notes) {
  const s = slide(notes);
  title(s, t, sub);
  clip(s, 0.5, 1.6, 6.0, 3.375, label, what);
  caption(s, lines, 6.85, 1.75, 2.65, 3.0);
  stageStrip(s, featureStage());
  return s;
}
// Layout B: caption left, big clip right
function featureB(t, sub, label, what, lines, notes) {
  const s = slide(notes);
  title(s, t, sub);
  caption(s, lines, 0.5, 1.75, 2.65, 3.0);
  clip(s, 3.5, 1.6, 6.0, 3.375, label, what);
  stageStrip(s, featureStage());
  return s;
}
// Layout C: two clips side by side, each with a label line
function featureC(t, sub, a, b, notes) {
  const s = slide(notes);
  title(s, t, sub);
  [a, b].forEach((c, i) => {
    const x = 0.5 + i * 4.65;
    clip(s, x, 1.6, 4.35, 2.45, c.label, c.what);
    s.addText(c.head, { x, y: 4.2, w: 4.35, h: 0.35, fontFace: "Arial", fontSize: 16, bold: true, color: P.copper, margin: 0, isTextBox: true });
    s.addText(c.line, { x, y: 4.55, w: 4.35, h: 0.35, fontFace: "Arial", fontSize: 14, color: P.text, margin: 0, isTextBox: true });
  });
  stageStrip(s, featureStage());
  return s;
}

featureA("It Notices You", "Presence", "presence", "Walk in, sit down, lean side to side",
  ["Turns to face you from about 2.7 m away", "Glances around when you leave"],
  "Section A shot 1. It notices you from across the room, follows you with its head and base, and looks around when you're gone.");

featureB("It Reads Your Hands", "Gestures", "gestures", "Wave, thumbs up, beckon, palm out, heart",
  ["Wave, thumbs up, beckon, heart, palm out", "New this week: pet its head or high five it"],
  "Section A shot 2. Every gesture maps to a reaction it already has. Petting and high fives came out of a dead-end audit this week.");

featureA("It Understands Any Phrasing", "Voice", "voice", "\"You're such a good little robot\"",
  ["Reads what you mean, not exact words", "Asks \"huh?\" instead of guessing wrong"],
  "Section A shots 3 to 5. Exact phrases work with no wake word up close. Other phrasings are understood by meaning. Things it doesn't know get a head tilt and a huh.");

featureB("It Learns Your Words", "Teaching", "teaching", "Say a new word, then wave",
  ["Say a new word, then show it what you mean", "Next time, it answers in kind"],
  "Section A shot 6. The new word gets a huh, I wave within six seconds, it plays the got-it chirp, and the next time I say the word it answers with hello.");

featureA("It Has Moods", "Sulking and sleep", "moods", "Middle finger, then \"I'm sorry\"",
  ["Sulks when insulted, forgives on its own", "Sleeps on \"good night\" and stirs if you nudge it"],
  "Section A shots 7 and 8. It turns away and sulks, ignores praise, and forgives on sorry, a heart, or after a few seconds. Asleep, it ignores praise but now stirs, and a second try wakes it.");

featureC("It Keeps Memories", "Voice memories and photos",
  { label: "voice memory", what: "\"Remember this\"", head: "Voice memories", line: "Plays back your real voice through a tape filter" },
  { label: "photos", what: "Two-hand frame, then \"show me a memory\"", head: "Photos", line: "Projected on the desk, retired with \"not now\"" },
  "Section A shots 9 and 10. It never speaks in a generated voice. It only replays real recordings, and only when asked.");

featureB("It Picks Up Your Routines", "Wear over time", "routines", "The same wave at 2 pm and at 10 am",
  ["A wave at its usual time gets a family chirp", "The panel shows how often and since when"],
  "Section B. The clock is faked so the routine can be filmed now, and the panel says demo clock. The same wave at 2 pm is just hello.");

featureA("It Gets Passed Down", "The core question", "passed down", "A new keeper waves at 10 am",
  ["A new keeper inherits the old one's habits", "The cartridge keeps the lineage"],
  "Section C. Same droid, handed to a new keeper today. The routines are marked with the first keeper, and the family chirp plays as passed down.");

featureC("Fresh vs Worn", "Twelve years apart, side by side",
  { label: "fresh", what: "Wave, thumbs up", head: "Fresh", line: "Stiff, answers with its designed moves" },
  { label: "worn", what: "Same wave, same thumbs up", head: "Worn for 12 years", line: "Quicker, bigger, answers a wave with a wiggle" },
  "Section D. The worn droid came from a simulated household over twelve years. It learned to answer a wave with the happy wiggle and picked up its family's quicker, bigger way of moving.");

featureB("It Learns What Lands", "Reinforcement learning", "learning", "Thumbs up only for the wiggle",
  ["A thumbs up teaches, \"no\" steers it away", "The wiggle wins after about 20 waves"],
  "Section F. Thompson sampling over authored moves, so it only ever picks from moves I designed. Recorded with a shorter quiet spell after a no, which the real droid holds for two minutes.");

// ---------------------------------------------------------------- Built for strangers
{
  const s = slide("This week I ran every input through every state, 200 combinations, and counted the ones that got no response at all, because silence reads as broken. 106 did before the fixes, 66 after. The fixes: petting, high fives, stirring when asleep, a bashful tilt when you lean in, answers to what's your name, and hints when you're stuck.");
  title(s, "Built for Strangers", "Every input should get an answer");
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.5, y: 1.6, w: 3.6, h: 3.3, rectRadius: 0.12, fill: { color: P.card }, line: { color: P.line, width: 1 }, objectName: "stat_card" });
  s.addText([{ text: "106", options: { color: P.muted } }, { text: " → ", options: { color: P.bronze } }, { text: "66", options: { color: P.verd } }],
    { x: 0.6, y: 1.95, w: 3.4, h: 1.2, fontFace: "Arial", fontSize: 46, bold: true, align: "center", margin: 0, isTextBox: true });
  s.addText("inputs that got no response, out of 200 input and state combinations", { x: 0.8, y: 3.25, w: 3.0, h: 0.8, fontFace: "Arial", fontSize: 14, color: P.text, align: "center", margin: 0, isTextBox: true });
  s.addText("most of the rest are on purpose", { x: 0.8, y: 4.2, w: 3.0, h: 0.4, fontFace: "Arial", fontSize: 12, italic: true, color: P.muted, align: "center", margin: 0, isTextBox: true });
  const items = [["PET", "Leans into your hand with a purr"], ["STIR", "Stirs when you nudge it asleep"],
                 ["LEAN", "Gets bashful when you lean in"], ["HINT", "Suggests what to try if you're stuck"]];
  items.forEach(([k, v], i) => {
    const y = 1.65 + i * 0.82;
    s.addShape(pres.shapes.OVAL, { x: 4.5, y, w: 0.6, h: 0.6, fill: { color: STAGES[i + 1 > 5 ? 5 : [0, 2, 4, 5][i]] }, line: { width: 0, color: P.bg }, objectName: `icon_${k}` });
    s.addText(k, { x: 5.3, y: y - 0.02, w: 1.0, h: 0.32, fontFace: MONO, fontSize: 14, bold: true, color: P.verd, margin: 0, isTextBox: true });
    s.addText(v, { x: 5.3, y: y + 0.28, w: 4.2, h: 0.32, fontFace: "Arial", fontSize: 16, color: P.text, margin: 0, isTextBox: true });
  });
  stageStrip(s, 5);
}

// ---------------------------------------------------------------- Toward the real droid
{
  const s = slide("Hardware is planned and checked with a hardware professor. The industrial design collaborator is rendering a round and a rectangular version, and the parts list will decide which one wins.");
  title(s, "Toward the Real Droid", "Two forms in progress, parts list checked");
  [["round", "Round form"], ["rectangular", "Rectangular form"]].forEach(([k, lab], i) => {
    const x = 0.5 + i * 2.6;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.6, w: 2.4, h: 3.0, rectRadius: 0.12, fill: { color: P.card }, line: { color: P.line, width: 1 }, objectName: `render_${k}` });
    s.addText(`RENDER · ${k.toUpperCase()}`, { x: x + 0.15, y: 1.75, w: 2.1, h: 0.3, fontFace: MONO, fontSize: 12, bold: true, color: P.verd, margin: 0, isTextBox: true });
    s.addText(lab, { x, y: 4.7, w: 2.4, h: 0.35, fontFace: "Arial", fontSize: 14, italic: true, color: P.muted, align: "center", margin: 0, isTextBox: true });
  });
  caption(s, ["10 to 12 in tall, copper body", "Pi 5 brain, 4-mic array, wired camera",
              "Head turns and tilts on a neck", "Core parts about $368"], 5.85, 1.75, 3.65, 3.0);
}

// ---------------------------------------------------------------- What's left
{
  const s = slide("The next two weeks finish the proof of concept: tools to run playtests, a dry run with someone new, then a three-person handoff chain where a cartridge passes from one tester to the next. Winter moves the brain onto real hardware. Spring tests a fresh droid against a worn one and the transfer between bodies.");
  title(s, "What's Left", "Proof of concept in two weeks, the real droid by spring");
  const cols = [
    ["NEXT 2 WEEKS", P.copper, ["Playtest log and handoff tool", "Dry run with someone new", "Three-person handoff playtest", "Proof of concept video"]],
    ["WINTER", P.bronze, ["Brain running on the Pi 5", "Camera hand tracking", "Model, print and wire Patina"]],
    ["SPRING", P.verd, ["Fresh vs worn playtest", "Transfer between bodies", "Write-up and exhibition"]],
  ];
  cols.forEach(([h, c, items], i) => {
    const x = 0.5 + i * 3.05;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.6, w: 2.85, h: 3.35, rectRadius: 0.12, fill: { color: P.card }, line: { color: P.line, width: 1 }, objectName: `col_${i}` });
    s.addShape(pres.shapes.OVAL, { x: x + 0.2, y: 1.82, w: 0.22, h: 0.22, fill: { color: c }, line: { width: 0, color: c } });
    s.addText(h, { x: x + 0.55, y: 1.77, w: 2.2, h: 0.32, fontFace: MONO, fontSize: 14, bold: true, color: c, margin: 0, isTextBox: true });
    s.addText(items.map((t, j) => ({ text: t, options: { bullet: { indent: 12 }, breakLine: j < items.length - 1, paraSpaceAfter: 9 } })),
      { x: x + 0.2, y: 2.3, w: 2.5, h: 2.5, fontFace: "Arial", fontSize: 14, color: P.text, valign: "top", margin: 0, isTextBox: true });
  });
}

// ---------------------------------------------------------------- Thank you
{
  const s = slide("");
  s.addText("THANK YOU", { x: 0.5, y: 1.9, w: 9.0, h: 1.0, fontFace: "Arial", fontSize: 54, bold: true, color: P.copper, align: "center", charSpacing: 6, margin: 0, isTextBox: true });
  s.addText("Riya Parikh  ·  @rpstudiio", { x: 0.5, y: 2.95, w: 9.0, h: 0.4, fontFace: MONO, fontSize: 14, color: P.muted, align: "center", margin: 0, isTextBox: true });
  const d = 0.32, g = 0.22, w = STAGES.length * d + (STAGES.length - 1) * g, x0 = 5 - w / 2;
  STAGES.forEach((c, i) => s.addShape(pres.shapes.OVAL, { x: x0 + i * (d + g), y: 3.9, w: d, h: d, fill: { color: c }, line: { width: 0, color: c }, objectName: `end_${i}` }));
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT, "slides:", page);
})();
