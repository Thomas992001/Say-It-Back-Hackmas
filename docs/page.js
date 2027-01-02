"use strict";
const el = id => document.getElementById(id);
const phone = el("phone"), consent = el("consent");
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
const initial = "Your glasses are in the kitchen drawer.";
// Only fixed, fictional lines have a sound. No input is encoded into a URL.
const recordings = new Map([
  ["Your scarf is on the blue chair.", "7d98a710edb008cb815d858f64749c3aa6c190624970c61086c9a27d14deb0d5"],
  [initial, "fae097c9b305fb75ceb93f7df2af6164dca8a2e65d66233f94056d0c592d7c5f"],
  ["I'll stop saying that.", "d896682f4b276bc06da051fd2fcc9c9dafb300eb23ace6350f55e261d6f2e5a1"],
  ["I'll ask Ruth to check.", "7da3a3c180315725390501cf1ee50047c0e87546700df23bd82d93994e173f65"],
  ["I don't know that one. I'll ask Ruth.", "c9c44a8de50833ce21b1f73fa9a0e750543cee1bb6835a092e8005addd18c6b8"]
]);
const clips = new Map();
let speed = 1;
let player, session, recognition, timer, speechTimer, lines = [];
function hush() {
  if (player) {
    player.onended = player.onerror = null;
    player.pause();
    player.currentTime = 0;
    player = null;
  }
  el("listen").textContent = "Listen";
}
function read(i = 0) {
  hush();
  if (!phone.open || i >= lines.length || !clips.has(lines[i])) return;
  const sound = player = clips.get(lines[i]);
  sound.playbackRate = speed;
  el("listen").textContent = "Stop";
  sound.onended = () => read(i + 1);
  sound.onerror = () => { if (player === sound) hush(); };
  sound.play().catch(() => { if (player === sound) hush(); });
}
function showTurn(words, answers, slow = false) {
  hush();
  speed = slow ? 0.8 : 1;
  el("question").textContent = "Joan  ·  “" + words + "”";
  el("reply").textContent = "“" + answers.join(" ") + "”";
  lines = answers;
  el("listen").hidden = !answers.every(x => clips.has(x));
  if (!el("listen").hidden) read();
}
function endMic() {
  const old = recognition;
  recognition = null;
  clearTimeout(speechTimer);
  if (old) { try { old.abort(); } catch {} }
  el("mic").textContent = "Use my voice";
  el("mic").setAttribute("aria-pressed", "false");
}
function clearCall() {
  clearTimeout(timer);
  endMic();
  hush();
  if (session) session.terminate();
  session = null;
  // Release closures that could otherwise keep the last words after End & clear.
  for (const id of ["undo","ask-own","back"]) el(id).onclick = null;
  el("extra").hidden = true;
  el("free").hidden = false;
  lines = [];
  for (const id of ["question","reply","g-state","g-q","g-a","s-state","s-q","s-a","notice","probe-q","probe-a"]) el(id).textContent = "";
  el("custom").value = el("words").value = "";
  el("free").querySelector("button").disabled = false;
  for (const id of ["turn","form","results","after","next","real","loading","choice","retry","undo","probe","ask-own"]) el(id).hidden = true;
  phone.removeAttribute("data-stage");
}
function heading(text) {
  el("title").textContent = text;
  el("title").focus({preventScroll:true});
  phone.querySelector(".call").scrollTop = 0;
}
function unavailable() {
  if (!session && phone.dataset.stage === "offline") return;
  clearCall();
  phone.dataset.stage = "offline";
  heading("The phone couldn’t load.");
  el("loading").textContent = "The rehearsal needs a browser with WebAssembly. ";
  const link = document.createElement("a");
  link.href = "phone.mp4";
  link.textContent = "Watch the 23-second call instead.";
  el("loading").append(link);
  el("loading").hidden = el("after").hidden = el("real").hidden = false;
}
function ask(data) {
  if (!session) return;
  clearTimeout(timer);
  timer = setTimeout(unavailable, 35000);
  session.postMessage(data);
}
function start() {
  clearCall();
  el("film").querySelector("video").pause();
  if (!phone.open) phone.showModal();
  for (const [text,key] of recordings) {
    if (!clips.has(text)) clips.set(text,new Audio("voice/" + key + ".mp3"));
  }
  phone.dataset.stage = "opening";
  el("date").textContent = "Tonight";
  el("notice").hidden = false;
  heading("You’re Joan.");
  el("prompt").textContent = "The drawer is empty. Tell the phone in English.";
  el("sample").hidden = false;
  el("turn").hidden = el("form").hidden = false;
  el("mic").hidden = !Recognition;
  showTurn("Where are my glasses?", [initial]);
  el("notice").textContent = "Loading the rules into this tab…";
  try {
    const brain = session = new Worker("engine.js?v=28");
    brain.onerror = () => { if (session === brain) unavailable(); };
    let started = false;
    brain.onmessage = ({data}) => {
      if (session !== brain || data.ready) return;
      if (data.error) return unavailable();
      if (!started) {
        started = true;
        if (data.result?.lines?.join(" ") !== initial) return unavailable();
        if (phone.dataset.stage === "opening") {
          clearTimeout(timer);
          phone.dataset.stage = "ready";
          if (!recognition && el("notice").textContent.startsWith("Loading")) el("notice").textContent = "";
        }
        return;
      }
      clearTimeout(timer);
      result(data.result);
    };
    ask({action:"start"});
  } catch { unavailable(); }
}
function submit(text) {
  if (!session || el("form").hidden || !text.trim()) return;
  if (text.trim().length > 240) {
    el("notice").textContent = "That was long. Try a single sentence.";
    return;
  }
  endMic(); hush();
  el("choice").hidden = el("after").hidden = true;
  el("listen").hidden = true;
  el("form").hidden = true;
  el("words").value = "";
  el("notice").textContent = "Checking your words in this tab…";
  phone.dataset.stage = "waiting";
  ask({action:"answer",words:text.trim()});
}
function decide(action) {
  if (!session || phone.dataset.stage === "waiting") return;
  endMic(); hush();
  phone.dataset.stage = "waiting";
  for (const id of ["after","results","form","choice","listen"]) el(id).hidden = true;
  el("notice").textContent = "Checking both answers…";
  ask({action});
}
function sayMore() {
  hush();
  for (const id of ["results","choice","after","sample","listen"]) el(id).hidden = true;
  el("turn").querySelector(".line").hidden = true;
  el("prompt").textContent = "Ask about your glasses or scarf, or correct the last answer.";
  el("notice").textContent = "";
  heading("Go ahead, Joan.");
  el("form").hidden = false;
  phone.dataset.stage = "ready";
  el("words").focus();
}
function result(answer) {
  if (!answer) return unavailable();
  if (answer.back) return;
  if (answer.probe) {
    const reply = answer.probe;
    el("probe-q").textContent = "“" + reply.words + "”";
    el("probe-a").textContent = answer.suggest ? "Pause the " + answer.suggest + " answer for your follow-up questions?" : "“" + reply.lines.join(" ") + "”";
    el("free").hidden = !!answer.suggest;
    el("extra").hidden = !answer.suggest;
    el("free").querySelector("button").disabled = false;
    el("custom").value = "";
    el(answer.suggest ? "confirm" : "custom").focus();
    return;
  }
  el("turn").hidden = el("after").hidden = false;
  el("turn").querySelector(".line").hidden = !!answer.nextNight;
  for (const id of ["retry","undo","next","real","choice","results","probe","ask-own"]) el(id).hidden = true;
  if (!answer.checks) {
    phone.dataset.stage = "unchanged";
    const alert = answer.flagged;
    const wait = answer.waiting;
    const unclear = answer.decision === "uncertain";
    const subject = answer.subject || "glasses";
    el("clarify").textContent = "Should I stop giving the " + subject + " answer?";
    heading(alert ? "Practice alert." : answer.by ? "Ruth’s answer" : answer.query ? "Let’s check." : wait ? "Take your time." : unclear ? "You decide, Joan." : "That reply stayed active.");
    // Only a direct answer or a user choice should be presented as such.
    const line = unclear ? "I’m not sure what you want me to change." : "I’ve left the " + subject + " answer as it was.";
    showTurn(answer.words, alert || wait || answer.by || answer.query ? answer.lines : [line], answer.slow);
    el("notice").textContent = alert ? "This phone cannot make calls." :
      answer.slow && !el("listen").hidden ? "Slower replay · 0.8×" : "";
    el("choice").hidden = !!alert || !!wait || !!answer.by || (!!answer.query && !unclear);
    el("retry").hidden = false;
    el("retry").textContent = wait ? "Continue" : "Say more";
    return;
  }
  const ok = answer.passed.length === 2 && answer.passed.every(x=>x===true);
  const paused = answer.paused;
  const scarf = answer.subject === "scarf";
  phone.dataset.stage = ok ? (answer.nextNight ? "tomorrow" : paused ? "paused" : "kept") : "failed";
  el("date").textContent = answer.nextNight ? "Next night" : "Preview";
  el("results").hidden = false;
  if (!answer.nextNight) {
    showTurn(answer.turn.words,answer.turn.lines);
    if (answer.turn.choice) {
      el("question").textContent = "You chose “" + (paused ? "Pause it" : "Keep it") + "” for the " + answer.subject + ".";
    }
  }
  const names = ["g","s"], labels = [paused && !scarf ? "Glasses withheld" : "Glasses still answered",paused && scarf ? "Scarf withheld" : "Scarf still answered"];
  names.forEach((key,i) => {
    const t = answer.checks[i], label = el(key+"-state");
    label.textContent = answer.passed[i] ? labels[i] : "Check failed";
    label.parentElement.dataset.ok = String(answer.passed[i]);
    label.parentElement.classList.toggle("out", paused && scarf === (key === "s"));
    el(key+"-q").textContent = "“" + t.words + "”";
    el(key+"-a").textContent = "“" + t.lines.join(" ") + "”";
  });
  const now = (paused ? "Pause" : "Keep") + " the " + answer.subject + " answer?";
  const later = paused ? "Still paused the next night." : "Still active the next night.";
  heading(ok ? (answer.nextNight ? later : now) : "We couldn’t verify both replies.");
  el("notice").textContent = answer.nextNight ?
    "Simulated next night. End & clear discards this practice session." :
    "You can still change your mind.";
  el("next").hidden = !ok || answer.nextNight;
  el("next").textContent = "Yes, ask tomorrow";
  el("undo").hidden = !ok;
  el("undo").textContent = paused ? "Undo pause" : "Pause instead";
  el("undo").onclick = () => decide(paused ? "keep" : "pause");
  el("real").hidden = !answer.nextNight;
  el("ask-own").hidden = !ok;
  el("ask-own").textContent = "Ask your own";
  el("undo").setAttribute("aria-label", el("undo").textContent + " for the " + answer.subject);
  el("probe-q").textContent = el("probe-a").textContent = el("custom").value = "";
  el("ask-own").onclick = () => {
    hush();
    el("results").hidden = el("after").hidden = el("notice").hidden = true;
    el("turn").querySelector(".line").hidden = true;
    el("probe").hidden = false;
    heading(answer.nextNight ? "Next night" : "Tonight’s preview");
    el("custom").focus();
  };
  el("back").onclick = () => {
    ask({action:"back"});
    el("probe").hidden = true;
    el("free").hidden = false;
    el("extra").hidden = true;
    el("probe-q").textContent = el("probe-a").textContent = el("custom").value = "";
    el("notice").hidden = el("after").hidden = el("results").hidden = false;
    el("turn").querySelector(".line").hidden = !!answer.nextNight;
    heading(answer.nextNight ? later : now);
    el("ask-own").focus();
  };
}
for (const id of ["keep","pause"]) el(id).onclick = () => decide(id);
el("retry").onclick = sayMore;

function requestVoice() {
  if (!session || el("form").hidden) return;
  const ear = recognition = new Recognition();
  ear.lang = "en-GB";
  ear.continuous = false;
  ear.interimResults = false;
  const failed = () => {
    if (ear !== recognition) return;
    endMic();
    el("notice").textContent = "Voice input didn’t work. Try typing or use the example.";
  };
  ear.onstart = () => {
    if (ear !== recognition) return;
    el("notice").textContent = "Listening in English. Tap Cancel to stop.";
  };
  ear.onresult = event => {
    if (ear !== recognition) return;
    const text = Array.from(event.results, r => r[0].transcript).join(" ").trim();
    if (!text) return failed();
    endMic();
    submit(text);
  };
  ear.onerror = ear.onend = failed;
  el("mic").setAttribute("aria-pressed","true");
  el("mic").textContent = "Cancel mic";
  el("notice").textContent = "Waiting for your browser…";
  speechTimer = setTimeout(failed,22000);
  try { ear.start(); } catch { failed(); }
}
function restart() { el("turn").querySelector(".line").hidden = false; start(); }
for (const id of ["start","again","reset"]) el(id).onclick = restart;
el("close").onclick = () => { clearCall(); phone.close(); };
phone.onclose = () => { if (!phone.open) clearCall(); };
el("real").onclick = () => { clearCall(); phone.close(); };
el("listen").onclick = () => {
  if (recognition) endMic();
  if (player) hush(); else read();
};
for (const action of ["confirm","dismiss"]) el(action).onclick = () => {
  if (el("extra").hidden) return;
  el("extra").hidden = true;
  ask({action});
};
el("free").onsubmit = e => {
  e.preventDefault();
  const words = el("custom").value.trim();
  const button = el("free").querySelector("button");
  if (!words || button.disabled) return;
  button.disabled = true;
  ask({action:"probe",words});
};
el("form").onsubmit = e => { e.preventDefault(); submit(el("words").value); };
el("sample").onclick = () => submit("That's wrong.");
el("next").onclick = () => decide("tomorrow");

el("mic").onclick = () => {
  hush();
  if (!recognition) return consent.showModal();
  endMic();
  el("notice").textContent = "Microphone off. Type or try the example.";
};
el("allow").onclick = () => { consent.close(); requestVoice(); };
el("decline").onclick = () => { consent.close(); el("words").focus(); };
function leave() {
  if (consent.open) consent.close();
  clearCall();
  if (phone.open) phone.close();
}
window.addEventListener("pagehide",leave);
document.addEventListener("visibilitychange",()=>{
  if (document.hidden) {
    hush();
    if (recognition) { endMic(); el("notice").textContent = "Microphone off."; }
  }
});
