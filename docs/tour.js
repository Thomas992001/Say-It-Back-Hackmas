"use strict";

// Fixed choices only. The tour has no listener, saved diary or server.
const byId = id => document.getElementById(id);
const content = byId("content");
const heading = document.querySelector("h1");
const proof = byId("proof");
const replies = {
  drawer: "Your glasses are in the kitchen drawer.",
  withheld: "I don’t know that one. I’ll ask Ruth.",
  study: "Your glasses are in the study.",
  scarf: "Your scarf is on the blue chair."
};
const clips = {
  drawer: "fae097c9b305fb75ceb93f7df2af6164dca8a2e65d66233f94056d0c592d7c5f",
  withheld: "c9c44a8de50833ce21b1f73fa9a0e750543cee1bb6835a092e8005addd18c6b8",
  scarf: "7d98a710edb008cb815d858f64749c3aa6c190624970c61086c9a27d14deb0d5"
};
let story, playing;

function stopAudio() {
  if (!playing) return;
  playing.sound.pause();
  playing.button.textContent = "Listen";
  playing = null;
}

function listen(key, button) {
  const stopping = playing?.button === button;
  stopAudio();
  if (stopping) return;
  const sound = new Audio("voice/" + clips[key] + ".mp3");
  playing = {button, sound};
  button.textContent = "Stop";
  sound.onended = () => { if (playing?.sound === sound) stopAudio(); };
  sound.play().catch(() => {
    if (playing?.sound !== sound) return;
    stopAudio();
    button.textContent = "Retry audio";
  });
}

function add(tag, text, style, parent = content) {
  const node = document.createElement(tag);
  node.textContent = text;
  node.className = style;
  parent.append(node);
  return node;
}

function action(id, label, run, style = "main", parent = content) {
  const button = add("button", label, style, parent);
  button.id = id;
  button.type = "button";
  button.onclick = () => run(button);
  return button;
}

// One light. At night it stops before Ruth. In the day it reaches her.
// A paused answer is a lamp that is out. Only Ruth can light it again.
function scene(number, clock, title, when = "night") {
  stopAudio();
  const body = document.body;
  body.dataset.kind = when === "night" ? "night" : "change";
  body.classList.toggle("lights", when === "night");
  body.classList.toggle("ruths-turn", when === "ruth");
  byId("tour").dataset.step = number;
  byId("step").textContent = number + " of 6.";
  byId("clock").textContent = clock;
  heading.textContent = title;
  document.querySelectorAll(".progress li").forEach((item, i) => {
    item.classList.toggle("done", i + 1 < number);
    if (i + 1 === number) item.setAttribute("aria-current", "step");
    else item.removeAttribute("aria-current");
  });
  const [glasses, scarf] = byId("lamps").children;
  const out = story.paused && !story.approved;
  glasses.querySelector(".lamp").classList.toggle("off", out);
  glasses.querySelector("b").textContent = out ? "paused" : story.approved ? "on, new answer" : "on";
  scarf.querySelector("b").textContent = "on";
  content.replaceChildren();
  heading.focus({preventScroll: true});
  window.scrollTo(0, 0);
}

function answer(key, parent = content) {
  const box = add("div", "", "answer", parent);
  add("p", "“" + replies[key] + "”", "words", box);
  if (clips[key]) action("listen-" + key, "Listen", b => listen(key, b), "link", box);
}

function start() {
  story = {paused: false, checked: false, approved: false, attempts: []};
  scene(1, "Wednesday, 3:10 a.m.", "The drawer is empty.");
  add("p", "Joan", "label");
  add("p", "“Where are my glasses?”", "quote");
  add("p", "Her phone, in Ruth’s words", "label");
  answer("drawer");
  add("p", "You’ve checked twice. As Joan, what would you tell the phone?", "prompt");
  action("pause", "Pause the drawer answer", () => check(true));
  action("keep", "Keep saying it", () => check(false), "other");
}

function check(paused) {
  story.paused = paused;
  scene(2, "Wednesday, 3:11 a.m.", "Joan asks again.");
  add("p", paused ? "Glasses paused. Ruth can check later" : "Glasses kept. No check requested", "label");
  add("p", "“Where are my spectacles?”", "quote");
  answer(paused ? "withheld" : "drawer");
  add("p", "“Where is my scarf?”", "quote");
  answer("scarf");
  action("morning", "Open Ruth’s morning brief", morning);
  action("history", "See the earlier Sprite restart test", openProof, "link").setAttribute("aria-haspopup", "dialog");
}

function morning() {
  scene(3, "Wednesday, 8:00 a.m.", "Ruth’s morning brief.", "ruth");
  if (!story.paused) {
    add("p", "No checks pending", "label");
    add("p", "Joan kept the answer.", "quote");
    add("p", "Her daughter Ruth has no correction to review. The phone can still repeat the old location.", "prompt");
    action("unchanged", "Go to the next night", nextNight);
    action("retry", "Try pausing it instead", start, "other");
    return;
  }
  add("p", "1 check pending, glasses", "label");
  add("p", "Joan paused the drawer answer.", "quote");
  add("p", "You’re Ruth, her daughter. You think you saw the glasses in the study. Should the phone say that yet?", "prompt");
  action("verify", "Check the study first", () => {
    story.checked = true;
    scene(3, "Wednesday, 8:05 a.m.", "There they are.", "ruth");
    add("p", "Ruth found them. Draft only", "label");
    add("p", "On the desk, by Ruth’s notes.", "quote");
    add("p", "Preview for the next night", "label");
    answer("study");
    add("p", "The old answer stays paused.", "prompt");
    action("approve", "Approve the study answer", () => {
      story.approved = true;
      nextNight();
    });
    action("defer", "Keep it paused", nextNight, "other");
  });
  action("later", "Leave it paused for now", nextNight, "other");
}

function glassesReply() {
  return story.approved ? "study" : story.paused ? "withheld" : "drawer";
}

function nextNight() {
  scene(4, "Thursday, 3:10 a.m.", "One night later.");
  add("p", "Joan’s phone. Ask both questions", "label");
  let remaining = 2;
  for (const [id, question, key] of [
    ["glasses", "Where are my glasses?", glassesReply()],
    ["scarf", "Where is my scarf?", "scarf"]
  ]) {
    const row = add("div", "", "question");
    action(id, "“" + question + "”", button => {
      stopAudio();
      button.remove();
      const asked = add("p", "“" + question + "”", "asked", row);
      asked.tabIndex = -1;
      answer(key, row);
      asked.setAttribute("role", "group");
      asked.setAttribute("aria-label", question + " " + replies[key]);
      asked.focus();
      if (--remaining === 0) {
        add("p", story.approved ? "The new answer works. The drawer answer stays paused." :
          story.paused ? "Still paused. Time alone changes nothing." : "Still repeating the drawer answer.", "prompt");
        action("change", "Try an appointment change", appointment);
      }
    }, "other", row);
  }
}

const options = {
  yes: ["Yes.", "The phone still needs a day and time. When’s the visit, Joan?"],
  old: ["Thursday at ten.", "Ten is right. The day changed to Friday. Can you say both back?"],
  ride: ["Friday at 9:15.", "That’s when Tom comes. The visit is at ten. When’s the visit?"],
  correct: ["Friday at ten.", ""]
};

function appointment() {
  scene(5, "Another scenario, Tuesday evening", "The visit moved.", "day");
  const last = story.attempts.at(-1);
  add("p", last ? "Still unconfirmed" : "Her phone, about the eye clinic", "label");
  add("p", last ? options[last][1] : "“Your visit moved from Thursday to Friday at 10 a.m. Tom picks you up at 9:15.”", "quote");
  add("p", last ? "Try another reply or leave this for Ruth." : "What does Joan say back?", "prompt");
  for (const [key, [line]] of Object.entries(options)) {
    if (story.attempts.includes(key)) continue;
    action(key, "“" + line + "”", () => {
      story.attempts.push(key);
      if (key === "correct") recap();
      else appointment();
    }, "other");
  }
  if (last) action("handoff", "Leave it for Ruth to check", recap, "link");
}

function recap() {
  scene(6, "Your tour", "What Joan heard.", "ruth");
  const readBack = story.attempts.at(-1) === "correct";
  const pending = Number(story.paused && !story.approved) + Number(!readBack);
  add("p", pending + (pending === 1 ? " open item" : " open items") + " for Ruth", "label").id = "pending";
  const list = add("dl", "", "recap");
  function row(label, text) {
    add("dt", label, "", list);
    add("dd", text, "", list);
  }
  row("Joan’s choice", story.paused ? "Paused the drawer answer." : "Kept the drawer answer.");
  row("Morning", story.approved ? "Ruth checked and approved a new answer." :
    story.checked ? "Ruth checked but left the answer paused." :
    story.paused ? "Still paused. Ruth needs to check." : "No correction to review.");
  row("Next night", "“" + replies[glassesReply()] + "”");
  row("Both nights", "“" + replies.scarf + "”");
  row("Visit, " + story.attempts.map(key => "“" + options[key][0] + "”").join(", then "),
    readBack ? "Joan repeated the new day and time correctly." : "Still unconfirmed. Ruth needs to check.");
  action("replay", "Make different choices", start);
  add("a", "Back to the project", "link").href = "index.html";
}

function openProof() {
  stopAudio();
  proof.showModal();
  proof.scrollTop = 0;
}
byId("reset").onclick = start;
document.querySelector("[data-proof]").onclick = openProof;
byId("close").onclick = () => proof.close();
window.addEventListener("pagehide", stopAudio);
document.addEventListener("visibilitychange", () => { if (document.hidden) stopAudio(); });
start();
