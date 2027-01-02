"use strict";
const $ = (id) => document.getElementById(id);
const PHOTO = "Who's that man in the photo?", PHOTO_AGAIN = "Do I know that fella in the picture?";
// What to ask, and what to look for when it answers.
const SAMPLES = {
  change: [["Lovely, so I'll see Tom on Thursday then.", "She still has the old day"], ["Yes yes dear, fine.", "Polite, and proves nothing"],
           ["Who's driving me?", "She asks instead"], ["Friday at ten, and Tom's fetching me.", "She has it right"]],
  night: [["Is it today I go to the hospital?", "Ask it again and again"], [PHOTO, "Nobody has answered this yet"],
          ["I've got my coat on. Is Tom outside?", "This one wakes Ruth"], ["Where's Arthur?", "Answered in Ruth's own words"],
          ["What day is it?", "Answered from the clock"], ["I want to go home.", "Not a question, still answered"]],
};
// One ordinary bad night, for anyone who would rather watch.
const NIGHT = ["Is it today I go to the hospital?", "Where's Arthur?", "Is it today, the hospital?", PHOTO,
               "Oh, I'm sorry to keep asking.", "Is it today I go to the hospital?"];
const DAYS = ["Wednesday", "Thursday", "Friday"];
const TEXT = {
  change: { you: "You are Joan, 84. Say it back.", family: "What Ruth gets", lead: "AI listens, and is never told the right answer. Plain code compares what it heard with the plan.",
            empty: "Press Answer. Every step it takes will be shown here.", none: "Nothing yet. Ruth is Joan's daughter." },
  night: { you: "You are Joan, 84. Ask it anything, as often as you like.", family: "Her daughter Ruth is asleep", lead: "Joan’s family writes the replies. The phone can miss spoken or typed objections. Use Pause to stop a reply.",
           empty: "Nothing yet tonight. Ask one of these, and every step it takes will be shown here.",
           none: "She is only woken if Joan is hurt, is going out, or asks for her." },
};
const ENDINGS = {
  said_back: ["Joan has it right.", "She said it herself, in her own words. That is the only thing that ends the call well."],
  needs_family: ["The phone stopped asking.", "It doesn't keep testing her. It tells Ruth what Joan still has wrong, so a person can ring."],
  urgent: ["Everything else stops.", "The plan can wait. In this rehearsal nobody is contacted."],
};
let kind = "night", night = 0, call = null, busy = false, run = 0, voice = null, mic = null;
let ears = [], heardBy = "", chosen = -1;      // what heard each thing she said, and which one is open below
let nights = 0, last = "";                  // the rehearsal's own calendar, and the night before this one
let on = { voice: false, model: false }, voiceTrouble = false, trouble = "", checking = "";

// --- speaking ---------------------------------------------------------------
// Permission applies to one rehearsal and one transcriber, in memory only.
let permittedCall = "", servicesKnown = false;
function dataNote(challenge = false) {
  if (!servicesKnown) return "Service details unavailable. Microphone off. Use the fictional examples only. Text may be sent to providers and stored.";
  const parts = ["Use fictional details only. Nobody is contacted."];
  if (on.model) parts.push("Claude receives your words, topic labels and saved question cues.");
  if (on.pinecone) parts.push("Pinecone can match your words to saved questions.");
  if (on.box && !challenge) parts.push("The family book uses Box.");
  if (on.diary) parts.push("The conversation is saved as text for later calls.");
  if (on.voice) parts.push("Deepgram can speak the replies.");
  if (!Object.values(on).some(Boolean)) parts.push("Use examples or type here without voice recognition.");
  return parts.join(" ");
}
function allowMic(id, deepgram, challenge = false) {
  if (!id || !servicesKnown) return false;
  const key = id + (deepgram ? "/deepgram" : "/browser");
  if (permittedCall === key) return true;
  const who = deepgram ? "Deepgram will receive each recorded question."
    : "Your browser may send each spoken question to its speech service.";
  if (!window.confirm("Use the microphone for this call?\n\n" + who + " " + dataNote(challenge) + "\n\nCancel to keep the microphone off and use text.")) return false;
  permittedCall = key;
  return true;
}
const synth = window.speechSynthesis;
function pickVoice() {
  if (!synth) return;
  const all = synth.getVoices().filter((v) => v.lang.startsWith("en") && v.localService);
  voice = all.find((v) => v.lang === "en-GB") || all.find((v) => /Zira|Samantha|Female/.test(v.name)) || all[0] || null;
}
pickVoice();
if (synth) synth.addEventListener("voiceschanged", pickVoice);

// A button that can't be used for a moment keeps its place, so nobody using a keyboard is thrown back to the top.
const off = (button, is) => button.setAttribute("aria-disabled", String(is));
const isOff = (button) => button.getAttribute("aria-disabled") === "true";
const lights = (is) => document.body.classList.toggle("lights", is);
const quiet = () => EASE.voice === "off";
// For a screen reader, only when the phone itself isn't speaking: two voices at once help nobody.
const aloud = (text) => {
  const mine = run;
  $("aloud").textContent = "";
  setTimeout(() => { if (mine === run) $("aloud").textContent = text; }, 60);
};

const pause = (ms) => new Promise((done) => setTimeout(done, ms));
const reading = (line) => Math.max(1400, line.length * 62);
let playing = null;                       // the Deepgram sentence being said now
function hush() {
  if (synth) synth.cancel();
  if (playing) { playing.pause(); playing.dispatchEvent(new Event("ended")); playing = null; }
}

// Stays at least long enough to read, for a muted browser that "finishes" at once.
async function atLeast(line, began) {
  const spent = performance.now() - began;
  if (spent < reading(line) * 0.4) await pause(reading(line) - spent);
}

function play(sound) {
  return new Promise((done) => {
    let limit;
    const finish = (ok) => { clearTimeout(limit); done(ok); };
    playing = sound;
    if (EASE.voice === "slower") sound.playbackRate = 0.82;
    sound.onended = () => finish(true);
    sound.onerror = () => finish(false);
    limit = setTimeout(() => { if (!sound.currentTime) { sound.pause(); finish(false); } }, 9000);
    sound.play().catch(() => finish(false));
  });
}

async function speak(line, sound, mine) {
  const began = performance.now();
  if (sound) {
    const ok = await play(sound);
    playing = null;
    if (ok || mine !== run) return;
    voiceTrouble = true; notes();
  }
  if (mine !== run) return;
  if (quiet() || !synth || !voice) return pause(reading(line));
  await new Promise((done) => {
    const u = new SpeechSynthesisUtterance(line);
    u.voice = voice; u.lang = voice.lang; u.rate = EASE.voice === "slower" ? 0.65 : 0.82;
    const limit = setTimeout(done, reading(line) * 2 + 2500);   // a voice that never starts must not stop the call
    u.onend = u.onerror = () => { clearTimeout(limit); done(); };
    synth.speak(u);
  });
  if (mine === run) await atLeast(line, began);
}

// The whole night is offered until she has asked something herself. While it plays, the same button stops it.
const offer = () => { $("fast").hidden = kind !== "night" || nights > 0 || playingNight || Boolean(call && call.turns.length); $("whole").hidden = kind !== "night" || !playingNight && Boolean(call && call.turns.length); };

// The largest letters that fit between the top of the picture and the phone.
function fit() {
  const box = $("words"), wide = getComputedStyle(box.closest(".speaking")).position === "absolute", letters = box.textContent.length;
  if (!wide) return box.style.setProperty("--w", letters > 190 ? 1.75 : letters > 100 ? 2 : letters > 60 ? 2.5 : 3.1);
  const u = $("big").offsetWidth / 13.4, end = box.closest(".stage").getBoundingClientRect().top + 19.7 * u;
  for (const size of [3.25, 2.9, 2.6, 2.35, 2.1, 1.9, 1.7, 1.55, 1.4, 1.25, 1.1]) {
    box.style.setProperty("--w", size);
    if (box.getBoundingClientRect().bottom <= end) return;
  }
}
function put(lines, cls = "") {
  $("words").replaceChildren(...lines.map((line) => el("p", `now ${cls}`.trim(), line)));
  fit();
}
// A long answer is turned over like a page, so its letters stay large.
function pages(lines) {
  const out = [[]];
  for (const line of lines) {
    const page = out[out.length - 1];
    if (page.length && page.join(" ").length + line.length > 150) out.push([line]); else page.push(line);
  }
  return out;
}

async function sayAll(lines, addresses = []) {
  const mine = ++run;
  hush();
  lights(true);
  if (quiet() || (!voice && !addresses.length)) {        // words only: all of them at once, for as long as she likes
    put(lines);
    aloud(lines.join(" "));
    await pause(900);
    return mine === run;
  }
  // All asked for at once, so there is no gap between sentences.
  const sounds = voiceTrouble ? [] : addresses.map((a) => { const s = new Audio(a); s.preload = "auto"; return s; });
  let i = 0;
  for (const page of pages(lines)) {
    if (mine !== run) return false;
    put(page, "wait");
    for (const p of [...$("words").children]) {
      if (mine !== run) return false;
      p.className = "now";                                // what was said stays there to be read
      await speak(p.textContent, sounds[i], mine);
      await pause(sounds[i++] ? 450 : 220);
    }
  }
  return mine === run;
}

// --- talking to the local server --------------------------------------------
async function post(path, body) {
  const sound = body instanceof Blob;
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": sound ? body.type : "application/json" }, body: sound ? body : JSON.stringify(body) });
  const data = await r.json();
  if (!r.ok) throw new Error(data.error);
  return data;
}

// While the phone is speaking Joan can talk over it, as people do. Only the
// moment a reply is being worked out is she held back.
function hold(on) {
  busy = on;
  document.querySelectorAll("#samples button, #typed button, #answer-pauses button, #dawn").forEach((x) => off(x, on));
}

const face = (words, usable) => { $("big-words").textContent = words; off($("big"), !usable); };
function ready(status) {
  face(mic ? (kind === "night" ? "Press to ask" : "Press and talk") : "Joan's turn", Boolean(mic));
  $("status").textContent = status;
}

async function begin(greet = true) {
  $("phone").classList.remove("ringing");
  hold(true);
  $("ended").hidden = true;
  document.body.classList.remove("idle");
  const ask = () => post("/api/start", { kind, after: last, nights });
  try { call = await ask().catch((e) => { if (!last) throw e; last = ""; nights = 0; return ask(); }); }
  catch (e) {
    call = null; hold(false);
    $("status").textContent = "The phone isn't answering. Is the program still running?";
    aloud($("status").textContent);
    return;
  }
  checking = call.checking; trouble = call.trouble || ""; list(call.can_say); notes();
  hold(false);
  draw();
  $("you").hidden = false;
  ready("Speaking. You can talk over it.");
  if (greet && await sayAll(call.say, call.sounds)) $("status").textContent = kind === "night" ? "Press, and ask" : "Joan's turn to speak";
}

async function tell(text) {
  if (busy || !text.trim()) return;
  night++;                                  // she speaks for herself, so the whole night stops playing
  if (!call) await begin(false);
  document.querySelector(".speaking").scrollIntoView({ block: "nearest", behavior: EASE.movement === "off" ? "auto" : "smooth" });
  if (!call || call.over) return;
  if (mic) mic.abort();
  show(text.trim());
  await turn("/api/say", { id: call.id, said: text });
}

function show(words) {
  $("heard").hidden = !words;
  $("heard").textContent = words ? `\u201c${words.length > 90 ? `${words.slice(0, 88).trim()}\u2026` : words}\u201d` : "";
}

async function turn(path, body) {
  hold(true);
  run++;
  hush();
  const mine = call.id, before = call.turns.length;
  $("how").hidden = true;
  face("One moment", false); lights(true);
  let next;
  // An answer takes about three seconds to work out. Silence that long on a phone sounds like nobody is there.
  const spoken = path.startsWith("/api/hear") && checking && !voiceTrouble && !quiet();
  const filler = spoken ? play(new Audio(checking)) : Promise.resolve();
  if (spoken) put(["Let me check that."]);
  try { [next] = await Promise.all([post(path, body), filler]); }
  catch (e) {
    hold(false);
    if (call && call.id === mine) { ready(e.message); aloud(e.message); }
    return;
  }
  if (!call || call.id !== mine) return;      // the scene changed while waiting
  call = next;
  trouble = call.trouble || "";
  hold(false);
  notes();
  $("said").value = "";
  if (call.turns.length > before) ears[before] = path.startsWith("/api/hear") ? "Deepgram" : heardBy;
  heardBy = ""; chosen = -1;
  show(call.turns.length > before ? call.turns[call.turns.length - 1].said : "");
  draw();
  $("how").hidden = playingNight || call.turns.length === before;
  if (call.over) { $("you").hidden = true; face("Speaking", false); $("status").textContent = ""; }
  else ready("Speaking. You can talk over it.");
  if (!(await sayAll(call.say, call.sounds))) return;
  if (!call.over) {
    $("status").textContent = kind === "night" ? "Press, and ask again any time" : "Joan's turn to speak";
    if (kind === "night") darkSoon();
    return true;
  }
  lights(false);
  [$("ended-title").textContent, $("ended-text").textContent] = ENDINGS[call.outcome];
  $("ended").hidden = false;
  face("Call ended", false);
  $("ended-title").focus({ preventScroll: true });
}

async function darkSoon() {
  const mine = run;
  await pause(3500);
  if (mine === run && !busy) lights(false);
}

// --- what the page shows ----------------------------------------------------
const WORDS = { right: "Said back correctly", partial: "Right day, visit time still unconfirmed", unclear: "Can't tell yet, so it asks again",
  question: "A question, answered from the plan", urgent: "Joan may be hurt", scam: "Someone may be after her money",
  medical: "Not for a computer to answer", wont_go: "Changes nothing, tells Ruth" };
const AWAKE = { urgent: "Ruth and Tom are woken", leaving: "Ruth is woken: Joan may be going out", ring: "Ruth is woken: Joan asked for her", scam: "Ruth is woken: someone may want Joan's money" };
const WRONG = { day: "Wrong day", time: "Wrong time", driver: "Wrong person for the lift", cancelled: "Thinks it's cancelled" };

function rows(turn, visit) {
  const h = turn.heard, out = [];
  const add = (name, values, ok) => values.forEach((v) => out.push([name, v, ok(v)]));
  add("Day", h.days, (v) => v === visit.day);
  add("Visit time", h.times, (v) => v === visit.time);
  for (const v of h.loose) {
    if (v === visit.pickup) out.push(["Pickup time", v, true]);
    else out.push(["Visit time", v, v === visit.time]);
  }
  add("Collected at", h.pickups, (v) => v === visit.pickup);
  add("Lift", h.drivers, (v) => v === visit.driver);
  if (h.cancelled) out.push(["Visit", "cancelled", false]);
  return out;
}

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

const many = (n) => (n === 1 ? "once" : n === 2 ? "twice" : `${n} times`);

// One lamp for each question. Lit: it was answered. Dark: nobody in the family has answered it yet.
const clarifying = turn => (turn.topic || "").startsWith("clarify:");
const lampOf = (turn) => (kind === "change" ? (turn.verdict === "right" ? "" : ["urgent", "scam"].includes(turn.verdict) ? "ring" : "off")
  : turn.woke ? "ring" : clarifying(turn) ? "off" : (turn.unknown || turn.disputed) && !turn.taught ? "off" : "");
function lamp(which) { const i = el("i", `lamp ${which}`.trim()); i.setAttribute("aria-hidden", "true"); return i; }
const STATE = { "": "answered", off: "nobody has answered this yet", ring: "Ruth was woken" };
function lamps(where, list) {
  $(where).replaceChildren(...list.map((turn) => {
    const li = el("li"); li.append(lamp(lampOf(turn)), el("span", "", turn.at), el("span", "sr", ` a.m., \u201c${turn.said}\u201d, ${turn.closed_review ? "answer still paused" : clarifying(turn) ? "the phone asked for clarification" : STATE[lampOf(turn)]}`)); return li;
  }));
}

const result = (turn) => (kind === "change"
  ? turn.verdict === "wrong" ? WRONG[turn.wrong_about] : turn.unknown ? "Not in the plan, so it says so and asks Ruth" : WORDS[turn.verdict]
  : turn.topic === "clarify:declined" ? "Joan did not confirm" : clarifying(turn) ? "Asked Joan to confirm" : turn.woke ? AWAKE[turn.verdict] || "Ruth is woken" : turn.disputed ? "Joan paused this answer" : turn.closed_review ? "The answer stayed paused" : turn.unknown ? "Nobody has answered this yet" : turn.by ? `Answered in ${turn.by.who}'s own words` : "Answered");

// What she means, for anyone reading. The listener only ever picks one of these, and writes no words of its own.
const MEANS = { day: "She wants to know which day the hospital is.", time: "She wants to know what time the hospital is.", place: "She wants to know where the hospital visit is.",
  driver: "She wants to know who is driving her.", pickup: "She wants to know when the car comes.", missed: "She is afraid she has missed it.", ready: "She thinks it is time to get ready.",
  now: "She wants to know what day or time it is.", where: "She isn't sure where she is.", go_home: "She wants to go home.", worry: "She is worried.", bother: "She is sorry to keep asking.",
  thanks: "She is saying thank you.", who: "She wants to know who is talking.", carer: "She is asking about her carer.", lunch: "She is asking about the lunch.", cat: "She is asking about the cat.",
  home: "She wants to know how she gets home from the hospital.", ring: "She wants someone rung.", leaving: "She may be going out.", urgent: "She may be hurt.", scam: "Someone may be after her money.",
  medical: "It is a question for the clinic.", someone: "She is asking about a person who isn't in the book.", other: "It isn't in the plan, or in the family's book.", lost: "The words weren't clear enough to be sure." };
const WEEK = { day: "Visit", missed: "Visit", ready: "Visit", time: "Visit", place: "Visit", driver: "Lift", pickup: "Lift", carer: "Carer", lunch: "Lunch", cat: "Cat" };
const TIMES = ["First", "Second", "Third", "Fourth", "Fifth", "Sixth", "Seventh", "Eighth", "Ninth", "Tenth"];
const sameAs = (turn) => (turn.by ? turn.by.asked : turn.unknown ? turn.said.toLowerCase() : turn.topic);

function steps(turn, n) {
  const out = [], add = (title, by, text, cls = "") => { const li = el("li", cls); li.append(el("b", "", title), " ", el("i", "", by), ...[].concat(text).map((t) => (typeof t === "string" ? el("p", "", t) : t))); out.push(li); return li; };
  const night = kind === "night", claude = turn.listener === "claude", said = `\u201c${turn.said}\u201d`, h = turn.heard;
  add("Heard her", ears[n] || "Picked or typed, so nothing to hear", turn.unsure ? [said, "A day or a number was hard to make out, so it can't count as right."] : said);
  if (night && turn.closed_review) {
    add("Kept the answer paused", "Family book", "The check was already closed. No new reminder was added.");
    add("Said it", "Bedside phone", turn.reply.join(" "));
    return out;
  }
  if (night && clarifying(turn)) {
    if (turn.topic === "clarify:declined") {
      add("Left the answer open", "Phone rules", turn.reply.join(" "));
      return out;
    }
    add("Checked the wording", "Phone rules", "The correction was unclear. The original words are still shown above.");
    add("Asked Joan to confirm", "One question", [turn.reply.join(" "), "Only an immediate confirmation can select the answer. Joan can also ask something else."]);
    return out;
  }
  const other = turn.by && turn.by.asked.toLowerCase() !== turn.said.toLowerCase();
  add("Worked out what she means", claude ? (night ? "Claude, which is never shown the answers" : "Claude, which is never told the right answer") : "Simple word rules, no AI",
    [turn.by ? (turn.by.about ? `She is asking about ${turn.by.about}.` : other ? `It means the same as \u201c${turn.by.asked}\u201d` : "Her family has answered exactly this.") : MEANS[turn.topic] || (night ? "She isn't asking for anything it can name." : rows(turn, call.visit).length ? "She is saying the plan back." : "She hasn't said the plan back."),
     ...(turn.close ? [`Nearest questions, found by Pinecone: ${turn.close.map((c) => `\u201c${c.asked}\u201d ${c.score.toFixed(2)}`).join(", ")}`] : [])]);
  if (night) {
    const today = DAYS[nights], visit = call.visit, wrong = h.days.filter((d) => d !== visit.day).pop(), line = call.week.split("\n").find((l) => l.startsWith(`${WEEK[turn.topic]}:`));
    if (turn.woke) add("Chose what to do", "Words written ahead", "Keep her safe first, then ring Ruth.");
    else if (turn.disputed) add("Paused this answer", "Joan’s own words", "Ruth can check it in the morning. No replacement was assumed.");
    else if (turn.by) add("Found the family's answer", on.box ? "Joan's book, kept in Box" : "Joan's book", `${turn.by.who} wrote it.`);
    else if (turn.unknown) add("Looked for an answer", on.box ? "Joan's book, kept in Box" : "Joan's book", "There isn't one yet.");
    else if (turn.topic === "now") add("Looked at the clock", "No AI", `${today}, ${turn.at} a.m.`);
    else if (line) add("Found it in Joan's week", on.box ? "Joan's book, kept in Box" : "Joan's book", line);
    else add("Chose an answer for the night", "Words written ahead", "The same ones every time, however often she asks.");
    add("Checked it", "Plain code, not AI", turn.woke ? `${MEANS[turn.verdict] || "She may need someone."} That is a reason to wake Ruth.`
      : [...(turn.unknown ? ["It doesn't guess. It keeps the question for the morning."] : wrong && WEEK[turn.topic] === "Visit" ? [`She said ${wrong}. The plan says ${visit.day}.`] : WEEK[turn.topic] === "Visit" ? [`Today is ${today}. The hospital is ${today === visit.day ? "today" : `on ${visit.day}`}.`] : []),
         "No reason to wake Ruth was detected on this turn."], "code");
  } else {
    const facts = turn.verdict === "question" ? [] : rows(turn, call.visit), dl = el("dl", "facts");
    for (const [name, value, ok] of facts) dl.append(el("dt", "", name), el("dd", "", value), el("dd", ok ? "ok" : "no", ok ? "matches" : "doesn't match"));
    add("Compared it with the plan", "Plain code, not AI", facts.length ? dl : turn.verdict === "question" ? "She asked something, so it answers, and then asks again." : "There is nothing in it to compare, so it can't count as right.", "code");
  }
  add("Said it", quiet() ? "Words only, the voice is off" : turn.recorded && !voiceTrouble ? "Recorded rehearsal line" : on.voice && !voiceTrouble ? "Deepgram's voice" : "Your browser's voice", turn.reply.join(" "));
  return out;
}

function why() {
  const n = chosen >= 0 ? chosen : call.turns.length - 1, turn = call.turns[n];
  // Leave a retired reply in the history, but only reopen it on an explicit click.
  $("why").hidden = !turn || (chosen < 0 && !!turn.by && !call.answers.some(a => a.edition === turn.by.edition));
  if ($("why").hidden) return;
  const before = call.turns.slice(0, n + 1).filter((t) => sameAs(t) === sameAs(turn)).length;
  const title = el("h3", "", kind === "change" ? result(turn) : turn.woke ? "Ruth was woken." : turn.disputed ? "Joan paused this answer." : turn.closed_review ? "The answer stayed paused." : turn.unknown ? "Nobody has answered this yet." : call.turns.slice(0, n).some((t) => t.woke) ? "Answered." : "Answered. Ruth left asleep."); title.id = "why-title";
  const head = el("div", "verdict"), words = el("div");
  words.append(title);
  if (kind === "night") words.append(el("p", "", turn.woke ? `${result(turn)}.`.replace("Ruth is woken: ", "") : turn.disputed ? "Ruth will see Joan’s objection in the morning." : turn.closed_review ? "No new check for Ruth." : turn.unknown ? "Ruth sees the question in the morning."
    : `${TIMES[before - 1] || `Time number ${before}`} time tonight.${before > 1 ? " Joan was not told that." : ""}`));
  head.append(lamp(lampOf(turn)), words);
  const list = el("ol", "steps"); list.append(...steps(turn, n));
  $("why").replaceChildren(head, list);
  document.querySelectorAll("#turns button").forEach((b) => b.setAttribute("aria-pressed", String(+b.dataset.n === n)));
}

function log() {
  $("turns").replaceChildren(...call.turns.map((turn, n) => {
    const li = el("li"), b = el("button"), words = el("span");
    b.type = "button"; b.dataset.n = n;
    words.append(el("b", "", `\u201c${turn.said}\u201d`), el("small", "", kind === "night" ? `${turn.at} a.m. ${result(turn)}` : result(turn)));
    b.append(lamp(lampOf(turn)), words);
    b.onclick = () => { chosen = n; why(); if ($("why").getBoundingClientRect().top > innerHeight * 0.8) $("why").scrollIntoView({ block: "start" }); };
    li.append(b); return li;
  }).reverse());
  why();
}

function draw() {
  $("turns-empty").hidden = call.turns.length > 0;
  log();
  if (kind === "night") return drawNight();
  document.body.classList.toggle("woken", call.family.some((m) => m.when === "now"));
  $("family-empty").hidden = call.family.length > 0;
  messages("family", call.family, { now: "Now, with a loud ring", soon: "A quiet message" });
}

function messages(where, items, label) {
  $(where).replaceChildren(...items.map(({ when, text }) => {
    const li = el("li", when); li.append(el("b", "", label[when]), document.createTextNode(text)); return li;
  }));
}

function tally() {
  const asked = call.turns.length, kept = call.turns.filter((t) => t.unknown && !t.closed_review).length, woken = call.turns.filter((t) => t.woke).length;
  const closed = call.turns.filter(t => t.closed_review).length;
  const answered = asked === kept + closed ? "" : ` It answered ${many(asked - kept - closed)}`;
  const saved = kept ? `${answered ? ", and" : " It"} kept ${kept === 1 ? "one question" : `${kept} questions`} for Ruth.` : answered ? "." : "";
  const paused = closed ? ` It withheld a paused answer ${many(closed)}.` : "";
  return `Joan asked ${many(asked)}.${answered}${saved}${paused} ${woken ? `Ruth was woken ${many(woken)}.` : "Ruth slept."}`;
}

function drawNight() {
  const asked = call.turns.length, now = call.family.filter((m) => m.when === "now");
  $("tally").hidden = !asked;
  $("tally").textContent = tally().replace("Ruth slept.", "Ruth is still asleep.");
  document.body.classList.toggle("woken", now.length > 0);
  $("family-title").textContent = now.length ? "Ruth is awake" : TEXT.night.family;
  $("family-empty").hidden = now.length > 0;
  messages("family", now.slice(-1), { now: "Her phone rings loudly." });
  showLiveAnswer();
  $("toward").hidden = !asked;
  $("toward-title").textContent = now.length ? "Ruth is up. This is her night." : `Ruth will wake to ${asked === 1 ? "one lamp" : `${asked} lamps`}.`;
  lamps("lamps-now", call.turns); offer();
  $("clock").textContent = `${DAYS[nights]}, ${asked ? call.turns[asked - 1].at : "3:10"} a.m.`;
}

// --- the morning: one message, and the family's book --------------------------
function morning() {
  if (!call || !call.turns.length) return;
  night++; run++; hush(); lights(false);
  if (mic) mic.abort();
  document.body.dataset.kind = "morning";
  document.body.classList.remove("idle");
  $("you").hidden = $("can").hidden = true;
  $("toward").hidden = $("tally").hidden = true;
  $("turns-title").textContent = "How it decided last night";
  const asked = call.turns.length, woken = call.turns.filter((t) => t.woke).length;
  $("morning-clock").textContent = `${DAYS[nights]}, 7:30 a.m.`;
  $("morning-title").replaceChildren(`Joan asked ${many(asked)}.`, el("br"), woken ? `You were woken ${many(woken)}.` : "You slept.");
  $("morning-tally").textContent = tally().replace(/^Joan asked .*?\. ?/, "").replace(/ ?Ruth (slept|was woken .*?)\.$/, "");
  $("morning-text").textContent = call.morning;
  $("nights").hidden = !past.length;
  $("nights").replaceChildren(...past.map(({ day, turns }) => {
    const li = el("li"), dark = turns.filter((t) => t === "off").length;
    li.append(el("b", "", day), ...turns.map(lamp), el("span", "sr", `${turns.length} questions, ${dark ? `${dark} still dark` : "every lamp lit"}`)); return li;
  }));
  lamps("lamps", call.turns);
  $("teach").hidden = !call.reviews.length;
  $("teach-list").replaceChildren(...call.reviews.map(teachForm));
  reviewCount();
  $("next").textContent = nights < DAYS.length - 1 ? "Go to the next night" : "Spend that night again";
  $("week").value = call.week;
  book(); log();
  $("book").hidden = $("morning").hidden = false;
  $("morning-title").focus({ preventScroll: true });
  window.scrollTo({ top: 0 });
}

let past = [];                            // the lamps of the nights before this one
const writer = () => $("as").value || "Ruth";
const change = async (path, body) => {
  const id = call.id, updated = await post(path, { id, as: writer(), ...body });
  if (call?.id !== id) throw new Error("The call changed. Check the latest book.");
  call = { ...call, ...updated }; book(); return updated;
};

function reviewCount() {
  // Reconcile ordinary rows without rebuilding other drafts or saved-answer controls.
  const open = new Set(call.reviews.filter(r => !r.review).map(r => r.turn));
  for (const form of Array.from($("teach-list").children)) {
    if (form.sourceTurn === undefined || form.savedQuestion || open.has(form.sourceTurn)) continue;
    const draft = form.querySelector("textarea").value;
    if (draft.trim()) {
      const note = el("div", "notice");
      note.append(el("p", "", call.turns[form.sourceTurn].said), el("p", "", "This question no longer needs a reply. Your draft was not saved."), el("p", "quote", draft));
      form.replaceWith(note);
    } else form.remove();
  }
  messages("morning-list", call.family.filter((m) => m.when === "soon" && m.unanswered === undefined), { soon: "For you to look at" });
  const left = call.reviews.length;
  $("teach-title").textContent = left === 1 ? "One question needs your review." : left ? `${left} questions need your review.` : "No questions left to review.";
  $("teach-lead").textContent = left ? "Try a reply before you save it. Change the question to see where the phone will stay quiet." : "";
}

function teachForm(check, n) {
  const form = el("form"), box = el("textarea"), name = `say-${n}`, said = el("p", "said"), care = el("p", "care"), save = el("button", "main", "Light it for tonight"), listen = el("button", "other", "Hear it");
  if (!check.review) form.sourceTurn = check.turn;
  const label = el("label", "", "What should it say?");
  label.htmlFor = box.id = name; box.rows = 2; box.maxLength = 200; said.setAttribute("role", "status"); care.setAttribute("role", "alert");
  save.type = "submit"; listen.type = "button"; care.hidden = listen.hidden = true;
  if (!check.review && check.question === PHOTO) box.value = "The man in the photo is your brother Jack, with you at Whitby. You both got sunburnt.";
  if (!check.review && check.question === DEMO_Q && !box.value) box.value = DEMO_A;
  const trial = controls(check, n, box, save, listen, said);
  const row = el("p", "play"); row.append(save, listen);
  const quote = el("p", "quote", `“${check.question}”`);
  form.append(quote, label, box, trial.panel, care, row, said);
  const close = el("button", "other", "Keep it paused and close this check");
  if (check.review) {
    const reason = check.manual ? `Paused by button on ${check.day}.` : `Paused on ${check.day} after Joan said “${check.objection}”`;
    form.prepend(el("p", "notice", reason + " Check the original question before writing a replacement."));
    close.type = "button";
    close.onclick = async () => {
      close.disabled = true;
      try {
        await change("/api/close-check", { review: check.review, turn: check.turn });
        reviewCount();
        said.className = "said"; said.textContent = "Check closed. This answer stays paused.";
        form.replaceChildren(quote, said);
      } catch (err) { said.className = "said no"; said.textContent = err.message; close.disabled = false; }
    };
    row.append(close);
  }
  form.rehearse = trial.refresh;
  let worried = "";
  box.oninput = () => { care.hidden = true; worried = ""; trial.reset(); };
  form.onsubmit = async (e) => {
    e.preventDefault(); said.className = "said"; said.textContent = "";
    try {
      if (!trial.current()) { await trial.refresh(); return; }
      const done = await change("/api/teach", { ...trial.payload(), anyway: worried === box.value });
      if (done.care) { care.textContent = done.care; care.hidden = false; worried = box.value; save.textContent = "Light it anyway"; return; }
      care.hidden = true; save.textContent = "Save changes";
      close.remove(); form.savedQuestion = check.question;
      said.textContent = `Saved by ${writer()}. Ready on the next call.`; trial.saved(done.saved); lamps("lamps", call.turns); log(); reviewCount();
      listen.hidden = !done.listen.length;
      listen.onclick = async () => { const mine = ++run; hush(); for (const a of done.listen) { if (mine === run) await play(new Audio(a)); } };
    } catch (err) { said.className = "said no"; said.textContent = err.message; }
  };
  return form;
}

function book() {
  $("book-where").textContent = on.box ? "Two files in the family's Box folder. Change them here or there." : "The phone says nothing that isn't put together from this.";
  $("who").hidden = on.workos; $("door").hidden = !on.workos;
  const name = $("as").value;
  $("as").replaceChildren(...Object.keys(call.people).map((n) => { const o = el("option", "", n); o.value = n; return o; }));
  $("as").value = name in call.people ? name : "Ruth";
  $("answers").replaceChildren(...call.answers.map((a) => {
    const li = el("li"), out = el("button", "other", "Withdraw answer");
    out.type = "button"; out.append(el("span", "sr", `: ${a.asked[0]}`));
    out.onclick = () => withdrawAnswer(a.asked[0], false, a.edition).catch(refused);
    const words = el("div");
    words.append(el("p", "asked", a.asked.map((q) => `\u201c${q}\u201d`).join(" ")), el("p", "quote", a.say), el("p", "asked", `From ${a.by}${a.until ? (a.expired ? " · Expired " : " · Through ") + a.until : ""}`), out);
    li.append(lamp(""), words);
    return li;
  }));
  const next = el("li"); next.append(lamp("off"), el("p", "asked", "This one is for the next thing she asks that nobody has answered yet."));
  $("answers").append(next);
  const can = { keeper: "can write, and decides who else can", helper: "can write", reader: "can read" };
  $("people").replaceChildren(...Object.entries(call.people).map(([who, right]) => {
    const li = el("li"); li.append(el("span", "", `${who} ${can[right]}.`));
    if (right !== "keeper" && !on.workos) {
      const b = el("button", "other", right === "helper" ? `Stop ${who} writing` : `Let ${who} write`); b.type = "button";
      b.onclick = () => change("/api/allow", { name: who, right: right === "helper" ? "reader" : "helper" }).then(() => {
        $("people-said").className = "said"; $("people-said").textContent = `Done. It counts from now, even if ${who} is in the middle of writing.`;
        [...document.querySelectorAll("#people button")].find((x) => x.textContent.includes(who)).focus();
      }, refused);
      li.append(b);
    }
    return li;
  }));
  week();
}

// The same lines the family types, laid out as seven days.
function week() {
  const names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"], found = Object.fromEntries(names.map((d) => [d, []]));
  const line = Object.fromEntries(call.week.split("\n").filter((l) => l.includes(":")).map((l) => [l.slice(0, l.indexOf(":")).trim(), l.slice(l.indexOf(":") + 1).trim()]));
  const place = (name, say) => { const day = names.find((d) => (line[name] || "").includes(d)); if (day) found[day].push(say((line[name].match(/\d+:\d\d [ap]m/) || [""])[0], line[name].split(",")[0])); return day; };
  const visit = place("Visit", (at) => `Hospital, ${at}`);
  if (visit && line.Lift) found[visit].push(`${line.Lift} picks her up`);
  place("Carer", (at, who) => `${who}, ${at}`); place("Lunch", (at, who) => `Lunch with ${who}, ${at}`); place("Cat", (at, who) => `${who} has the cat`);
  $("days").replaceChildren(...names.map((day) => {
    const li = el("li", day === visit ? "visit" : ""); li.append(el("b", "", day.slice(0, 3)), ...found[day].map((x) => el("p", "", x))); return li;
  }));
}
function refused(e) { $("people-said").className = "said no"; $("people-said").textContent = e.message; }

async function saveWeek(e) {
  e.preventDefault();
  const said = $("week-said"); said.textContent = "";
  try {
    await change("/api/week", { week: $("week").value });
    $("week").value = call.week;
    said.className = "said"; said.textContent = "Saved. At 6 p.m. Joan's phone rings to tell her, and she says it back.";
  } catch (err) { said.className = "said no"; said.textContent = err.message; }
}

function nextNight() {
  past.push({ day: DAYS[nights], turns: call.turns.map(lampOf) });
  last = call.id; nights = Math.min(nights + 1, DAYS.length - 1);
  taught = [...new Set([...call.turns.filter((t) => t.taught && !t.review).map((t) => t.said),
    ...Array.from($("teach-list").children, form => form.savedQuestion).filter(Boolean)])].map(q => q === PHOTO ? PHOTO_AGAIN : q);
  scene("night");
  $("big").focus({ preventScroll: true });
  window.scrollTo({ top: 0 });
}

// What she asks tonight: first of all, whatever Ruth answered this morning.
let taught = [];
const samples = () => (kind === "night" ? [...new Map([...taught.map((q) => [q, "Ruth answered this in the morning"]), ...SAMPLES.night])].filter(([q]) => !(taught.length && q === PHOTO)) : SAMPLES[kind]);

async function wholeNight() {
  if (playingNight) return stopNight("Stopped. Press to ask, any time.");
  if (busy) return;
  scene("night");
  const mine = ++night;
  playingNight = true; $("whole").textContent = "Stop the night"; $("how").hidden = true;
  await begin();
  for (const line of nights ? ["What day is it?", ...taught, "Is it today I go to the hospital?"] : NIGHT) {
    if (mine !== night || !call) return;
    show(line); lights(true); $("status").textContent = "Joan presses the button";
    await pause(1300);
    if (mine !== night) return;
    if (!(await turn("/api/say", { id: call.id, said: line }))) return;
    if (quiet()) await pause(Math.min(9000, reading(call.say.join(" ")) * 0.7));
    if (mine !== night) return;
    lights(false); $("words").replaceChildren(); show(""); $("status").textContent = "Dark again";
    await pause(1500);
  }
  if (mine === night) { playingNight = false; morning(); }
}
let playingNight = false;
function stopNight(status) {
  if (!playingNight) return;
  playingNight = false; night++;
  $("whole").textContent = "Play a whole night";
  if (document.activeElement === $("whole")) $("big").focus({ preventScroll: true });
  offer(); $("how").hidden = !(call && call.turns.length);
  if (status) { run++; hush(); lights(false); ready(status); }
}

function list(lines) {
  $("can-say-title").textContent = `Every sentence it has ready for this call (${lines.length})`;
  $("can-say").replaceChildren(...lines.map((line) => el("li", "", line)));
  $("can").hidden = false;
}

function scene(next) {
  kind = next; call = null; run++; stopNight(); night++; hold(false); trouble = "";
  hush(); lights(false);
  if (mic) mic.abort();
  document.body.dataset.kind = kind;
  document.body.classList.remove("woken"); document.body.classList.add("idle");
  $("phone").classList.toggle("ringing", kind === "change");
  document.querySelectorAll("[data-scene]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.scene === kind)));
  $("clock").textContent = kind === "change" ? "Tuesday, 6:00 p.m." : `${DAYS[nights]}, 3:10 a.m.`;
  put(kind === "change" ? ["The family's helper is calling."] : []);
  face(kind === "change" ? "Answer" : "Press to ask", true);
  $("status").textContent = kind === "change" ? (quiet() ? "Words only. The voice is off." : "Turn your sound on") : "Press it, or anywhere in the picture.";
  show(""); $("you").hidden = kind === "change"; $("ended").hidden = $("can").hidden = $("morning").hidden = $("book").hidden = $("toward").hidden = $("how").hidden = true;
  ears = []; chosen = -1;
  const text = TEXT[kind];
  [["you-title", text.you], ["turns-title", "See how it decided"], ["turns-lead", text.lead], ["family-title", text.family], ["turns-empty", text.empty], ["family-empty", text.none]]
    .forEach(([id, words]) => { $(id).textContent = words; });
  offer(); $("tally").hidden = true;
  $("live-answer").hidden = true;
  $("answer-pauses").hidden = true;
  $("answer-pauses").replaceChildren();
  $("whole").textContent = nights ? `Play ${DAYS[nights]} night` : "Play a whole night";
  $("turns").replaceChildren(); $("family").replaceChildren(); $("why").hidden = true;
  $("turns-empty").hidden = $("family-empty").hidden = false;
  $("samples").replaceChildren(...samples().map(([text, look]) => {
    const b = el("button", "", text); b.type = "button"; b.append(el("small", "", look)); b.onclick = () => tell(text); return b;
  }));
}

// --- talking ----------------------------------------------------------------
const MIC_WORDS = {
  "not-allowed": "The microphone is off for this page. Pick or type an answer instead.",
  "no-speech": "I didn't hear anything. Press and try again.",
  other: "This browser can't listen here. Pick or type an answer instead.",
};
function listening(is) {
  $("big").classList.toggle("listening", is);
  if (is) { lights(true); face("Listening", true); $("status").textContent = "Speak now. Press again when you've finished."; }
}

// Two soft notes up: it is listening. Two down: it has stopped. For anyone who can't see the light.
function notesFor(ears, up) {
  if (quiet()) return;
  (up ? [440, 587] : [587, 440]).forEach((pitch, i) => {
    const note = ears.createOscillator(), soft = ears.createGain(), at = ears.currentTime + i * 0.13;
    note.frequency.value = pitch; soft.gain.setValueAtTime(0.0001, at);
    soft.gain.exponentialRampToValueAtTime(0.12, at + 0.03); soft.gain.exponentialRampToValueAtTime(0.0001, at + 0.16);
    note.connect(soft).connect(ears.destination); note.start(at); note.stop(at + 0.18);
  });
}

// Deepgram: record her answer here, stop when she goes quiet, send that one clip.
function deepgramMic() {
  return clipMic({
    current: () => call && !call.over && call.id,
    listening,
    send: (clip) => turn(`/api/hear/${call.id}`, clip),
    fail: (why) => {
      if (why !== "no-speech") mic = null;
      ready(MIC_WORDS[why] || MIC_WORDS.other);
    },
  });
}

// One clip at a time. A cancelled permission prompt must never join the next call.
function clipMic({current, listening, send, fail}) {
  const QUIET = { short: 2200, long: 6000, press: Infinity }, NOTHING = { short: 9000, long: 15000, press: Infinity };
  let session;
  function release(s) {
    clearInterval(s.watch);
    s.stream?.getTracks().forEach(track => track.stop());
    if (s.ears) {
      if (s.recording) notesFor(s.ears, false);
      setTimeout(() => s.ears.close(), 500);
    }
    if (s === session) { session = null; listening(false); }
  }
  function cancel() {
    if (!session) return;
    const s = session;
    if (s.recorder?.state === "recording") s.recorder.stop();
    release(s);
  }
  return {
    async start() {
      if (session) {
        if (session.recorder?.state === "recording") { session.manual = true; session.recorder.stop(); }
        return;
      }
      const s = session = {id: current()};
      try {
        s.stream = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: true, noiseSuppression: true}});
        if (s !== session || !s.id || s.id !== current()) return release(s);
        const parts = [], ears = s.ears = new AudioContext(), meter = ears.createAnalyser(), level = new Float32Array(1024);
        ears.createMediaStreamSource(s.stream).connect(meter);
        notesFor(ears, true);
        await pause(quiet() ? 0 : 330);
        if (s !== session) return;
        if (s.id !== current()) return release(s);
        const recorder = s.recorder = new MediaRecorder(s.stream), began = performance.now();
        let heard = 0;
        recorder.ondataavailable = e => parts.push(e.data);
        recorder.onerror = () => { if (s === session) { release(s); fail("other"); } };
        recorder.onstop = () => {
          if (s !== session) return;
          release(s);
          if (s.id !== current()) return;
          if (!heard && !s.manual) return fail("no-speech");
          send(new Blob(parts, {type: recorder.mimeType}));
        };
        recorder.start();
        s.recording = true;
        listening(true);
        s.watch = setInterval(() => {
          if (recorder.state !== "recording") return;
          meter.getFloatTimeDomainData(level);
          const now = performance.now(), loud = Math.sqrt(level.reduce((sum, x) => sum + x * x, 0) / level.length);
          if (loud > 0.015) heard = now;
          if ((heard && now - heard > QUIET[EASE.wait]) || (!heard && now - began > NOTHING[EASE.wait]) || now - began > 60000) recorder.stop();
        }, 100);
      } catch (e) {
        if (s !== session) return;
        release(s);
        fail(e.name === "NotAllowedError" ? "not-allowed" : "other");
      }
    },
    abort: cancel,
  };
}

// Without Deepgram: the browser's own speech recognition, where there is one.
function browserMic() {
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Recognition) return null;
  const ear = new Recognition();
  ear.lang = "en-GB"; ear.interimResults = false; ear.maxAlternatives = 1;
  let got = "";
  ear.onstart = () => { got = ""; listening(true); };
  ear.onresult = (e) => { got = [...e.results].map((r) => r[0].transcript).join(" "); };
  ear.onerror = (e) => {
    if (e.error === "aborted") { got = ""; return; }
    $("status").textContent = MIC_WORDS[e.error] || MIC_WORDS.other;
    if (e.error !== "no-speech") mic = null;
  };
  ear.onend = () => {
    listening(false);
    if (!call || call.over || busy) return;
    if (got) { heardBy = "Your browser"; return tell(got); }
    ready($("status").textContent);
  };
  return ear;
}

// What is really switched on, said plainly.
function notes() {
  const parts = [`Rehearsal on ${on.sprite ? "a Sprite" : "this computer"}. Joan and her family are invented, and nobody is contacted.`];
  if (on.box) parts.push("The family's book is two files in Box.");
  if (on.diary) parts.push("This rehearsal saves the conversation as text to resume it later.");
  $("data-note").textContent = dataNote();
  parts.push(call?.recorded && !voiceTrouble ? "This reply uses a prerecorded example. Other lines may use your device’s voice." : on.voice && !voiceTrouble ? "The voice is Deepgram's, made ahead of time." : on.voice ? "Deepgram's voice didn't answer, so this is your browser's." : "The voice is your browser's.");
  if (on.voice) parts.push("If you press and talk, the recording goes to Deepgram and isn't kept here.");
  else if (mic) parts.push("Speech is optional. Your browser may send audio to its speech service.");
  parts.push(on.model ? `A small Claude model writes down what Joan's words show, and ${on.pinecone ? "picks from the nearest questions Pinecone finds" : "which answered question they match"}.` : "Simple word rules do the listening.");
  if (trouble) parts.push(trouble);
  $("note").textContent = servicesKnown ? parts.join(" ") : dataNote();
  $("under-title").textContent = on.sprite ? "One Sprite, asleep until she presses" : "Running on this computer";
  $("parts").replaceChildren(...[[on.voice && !voiceTrouble, "Deepgram hears and speaks"], [on.model, "Claude listens"], [on.box, "Box keeps the book"], [on.pinecone, "Pinecone finds the question"], [on.workos, "WorkOS checks who may write"]]
    .filter(([is]) => is).map(([, name]) => el("li", "", name)));
}

$("whole").onclick = wholeNight;
$("dawn").onclick = () => { if (!busy) morning(); };
$("big").onclick = () => {
  if (busy || isOff($("big"))) return;
  stopNight(); night++;
  if (!call) return begin();
  if (!call.over && mic) {
    if (!allowMic(call.id, !!(on.voice && navigator.mediaDevices && window.MediaRecorder))) {
      $("status").textContent = "Microphone off. Type or use an example.";
      return;
    }
    run++; hush(); try { mic.start(); } catch (e) { mic.stop(); /* already listening: she has finished */ } }
};
// Nobody has to hit the button: anywhere on the phone will do.
$("phone").onclick = (e) => { if (!e.target.closest("button, a, #ruth") && !String(getSelection())) $("big").click(); };
$("how").onclick = (e) => { e.preventDefault(); $("turns-title").focus({ preventScroll: true }); (innerWidth > 900 ? document.querySelector(".log") : $("why")).scrollIntoView({ block: "start", behavior: EASE.movement === "off" ? "auto" : "smooth" }); };
window.addEventListener("resize", fit);
document.addEventListener("eased", fit);
$("typed").onsubmit = (e) => { e.preventDefault(); tell($("said").value); };
$("again").onclick = () => { scene(kind); $("big").focus({ preventScroll: true }); };
$("fast").onclick = quickTrial;
$("next").onclick = nextNight;
$("fresh").onclick = () => { last = ""; nights = 0; taught = []; past = []; scene("night"); $("big").focus({ preventScroll: true }); window.scrollTo({ top: 0 }); };
$("week-form").onsubmit = saveWeek;
document.querySelectorAll("[data-scene]").forEach((b) => { b.onclick = () => { if (call && kind === "night") last = call.id; scene(b.dataset.scene); }; });
document.addEventListener("keydown", (e) => {          // Escape always means: be quiet
  if (e.key !== "Escape") return;
  if ($("ease").open) { $("ease").open = false; $("ease").querySelector("summary").focus(); return; }
  if (playingNight) return stopNight("Stopped. Press to ask, any time.");
  hush();
});
document.addEventListener("eased", (e) => { if (e.detail === "voice") hush(); });
scene("night");
(async () => {
  try {
    const response = await fetch("/api/status");
    const info = await response.json();
    if (response.ok && ["voice", "model", "sprite", "pinecone", "box", "workos"].every(k => typeof info[k] === "boolean")) {
      on = info;
      servicesKnown = true;
    }
  } catch { /* A fictional example still works if the status check fails. */ }
  if (!servicesKnown) { notes(); return; }
  mic = on.voice && navigator.mediaDevices && window.MediaRecorder ? deepgramMic() : browserMic();
  notes();
})();
