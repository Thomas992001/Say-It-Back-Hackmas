"use strict";
const el = id => document.getElementById(id);
const phone = el("phone"), consent = el("consent");
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
const initial = "Your glasses are in the kitchen drawer.";
// Only fixed, fictional lines have a sound. No input is encoded into a URL.
const recordings = new Map([
  [initial, "fae097c9b305fb75ceb93f7df2af6164dca8a2e65d66233f94056d0c592d7c5f"],
  ["I'll stop saying that.", "d896682f4b276bc06da051fd2fcc9c9dafb300eb23ace6350f55e261d6f2e5a1"],
  ["I'll ask Ruth to check.", "7da3a3c180315725390501cf1ee50047c0e87546700df23bd82d93994e173f65"],
  ["I don't know that one. I'll ask Ruth.", "c9c44a8de50833ce21b1f73fa9a0e750543cee1bb6835a092e8005addd18c6b8"]
]);
const clips = new Map();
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
  el("listen").textContent = "Stop";
  sound.onended = () => read(i + 1);
  sound.onerror = () => { if (player === sound) hush(); };
  sound.play().catch(() => { if (player === sound) hush(); });
}
function showTurn(words, answers) {
  hush();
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
  lines = [];
  for (const id of ["question","reply","g-state","g-q","g-a","s-state","s-q","s-a","notice"]) el(id).textContent = "";
  el("words").value = "";
  for (const id of ["turn","form","results","after","next","real","loading"]) el(id).hidden = true;
  phone.removeAttribute("data-stage");
}
function heading(text) {
  el("title").textContent = text;
  el("title").focus({preventScroll:true});
  phone.scrollTop = 0;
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
  heading("You’re Joan.");
  el("turn").hidden = el("form").hidden = false;
  el("mic").hidden = !Recognition;
  showTurn("Where are my glasses?", [initial]);
  el("notice").textContent = "Loading the rules into this tab…";
  try {
    const brain = session = new Worker("engine.js");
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
  el("listen").hidden = true;
  el("form").hidden = true;
  el("words").value = "";
  el("notice").textContent = "Checking your words in this tab…";
  phone.dataset.stage = "waiting";
  ask({action:"answer",words:text.trim()});
}
function result(answer) {
  if (!answer) return unavailable();
  el("turn").hidden = el("after").hidden = false;
  if (!answer.checks) {
    phone.dataset.stage = "unchanged";
    heading(answer.flagged ? "Practice alert." : "That reply stayed active.");
    showTurn(answer.words,answer.lines);
    el("notice").textContent = answer.flagged ? "The request took priority. This phone cannot make calls." :
      "The phone didn’t hear an objection to the glasses answer. Start over to try different words.";
    return;
  }
  const ok = answer.passed.length === 2 && answer.passed.every(x=>x===true);
  phone.dataset.stage = ok ? (answer.nextNight ? "tomorrow" : "paused") : "failed";
  el("date").textContent = answer.nextNight ? "Next night" : "Tonight";
  el("results").hidden = false;
  if (answer.nextNight) {
    el("turn").querySelector(".line").hidden = true;
  } else showTurn(answer.turn.words,answer.turn.lines);
  const names = ["g","s"], labels = ["Old reply withheld","Scarf still answered"];
  names.forEach((key,i) => {
    const t = answer.checks[i], label = el(key+"-state");
    label.textContent = answer.passed[i] ? labels[i] : "Check failed";
    label.parentElement.dataset.ok = String(answer.passed[i]);
    el(key+"-q").textContent = "“" + t.words + "”";
    el(key+"-a").textContent = "“" + t.lines.join(" ") + "”";
  });
  heading(ok ? (answer.nextNight ? "Still paused the next night." : "Joan stopped one reply.") : "We couldn’t verify both replies.");
  el("notice").textContent = answer.nextNight ?
    "A new call used the same fictional family book. End & clear discards this practice session." :
    "The phone tried both questions again. This is a rehearsal. Nobody was contacted.";
  el("next").hidden = !ok || answer.nextNight;
  el("real").hidden = !answer.nextNight;
}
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
el("form").onsubmit = e => { e.preventDefault(); submit(el("words").value); };
el("sample").onclick = () => submit("That's wrong.");
el("next").onclick = () => {
  hush();
  el("listen").hidden = el("next").hidden = true;
  el("notice").textContent = "Opening a fresh call with the same practice book…";
  ask({action:"tomorrow"});
};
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
