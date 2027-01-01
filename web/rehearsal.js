// Each rehearsal uses a private copy of this family's real book on the server.
const DEMO_Q = "When is the coffee morning?";
const DEMO_A = "The coffee morning is tomorrow at eleven.";

async function quickTrial() {
  if (busy || playingNight) return;
  $("fast").disabled = true;
  try {
    await tell(DEMO_Q);
    if (!call || !call.turns.at(-1)?.unknown || call.turns.at(-1).said !== DEMO_Q) return;
    morning();
    const form = $("teach-list").lastElementChild;
    if (form?.rehearse) {
      await form.rehearse();
      form.querySelector("textarea").focus({preventScroll:true});
      form.scrollIntoView({block:"start"});
    }
  } finally { $("fast").disabled = false; }
}

function controls(n, box, save, listen, said) {
  const panel = el("div", "preview"), trial = el("input"), date = el("select");
  const options = el("details"), summary = el("summary", "", "Try different words or limit the date");
  const dateLabel = el("label", "", "Last day to say this"), queryLabel = el("label", "", "What else might Joan ask?");
  dateLabel.htmlFor = date.id = "life-" + n;
  queryLabel.htmlFor = trial.id = "variant-" + n;
  trial.maxLength = 600; trial.placeholder = "Type another question";
  const opt = el("option", "", "Use the day in my reply"); opt.value = ""; date.append(opt);
  for (let i = nights; i < DAYS.length; i++) {
    const option = el("option", "", DAYS[i] + ", " + (6+i) + " January");
    option.value = "2027-01-0" + (6+i); date.append(option);
  }
  options.append(summary, queryLabel, trial, dateLabel, date);
  const result = el("div", "proof");
  result.setAttribute("aria-live", "polite");
  panel.append(options, result);
  let version = 0, confirmed, stamp = "";
  const identity = () => JSON.stringify([box.value, date.value, trial.value, writer(), call?.id]);
  const payload = () => ({turn:n, say:box.value, through:date.value, try:trial.value, approved:confirmed});
  const current = () => Boolean(confirmed) && stamp === identity();
  function reset() {
    version++; confirmed = null; result.replaceChildren(); said.textContent = "";
    save.textContent = "Rehearse before saving";
    save.disabled = false; listen.hidden = true;
  }
  async function refresh() {
    reset();
    const mine = version, subject = identity();
    save.disabled = true;
    result.textContent = "Checking the nights…";
    try {
      const r = await post("/api/preview", {...payload(), as:writer(), id:call.id});
      if (mine !== version || subject !== identity()) return;
      confirmed = [r.lines, r.until]; stamp = subject;
      const days = el("ol", "three-nights");
      const title = el("p","",r.trial === r.question ? "If she asks again" : "If she asks “" + r.trial + "”");
      const names = {speaks:"Your words", expired:"Expired", withheld:"No match", other:"Another reply", wake:"Wake family"};
      for (const item of r.nights) {
        const li = el("li", "state-" + item.state);
        li.append(el("b", "", item.day.slice(0, 3) + " " + Number(item.date.slice(-2)) + " Jan"), el("span", "", names[item.state]));
        const reply = el("p", "", item.reply.join(" "));
        li.append(reply); days.append(li);
      }
      result.replaceChildren(el("small", "", "Local rehearsal · no call placed"), title, days,
        el("p", "exact", "Save these words · “" + r.lines.join(" ") + "”"),
        el("small", "", r.until ? "Last valid day · " + r.until : "Until withdrawn or challenged."));
      save.textContent = "Approve this reply";
    } catch (err) {
      if (mine === version) result.textContent = err.message;
    } finally { if (mine === version) save.disabled = false; }
  }
  function saved() {
    save.disabled = true;
    const again = el("button", "other", nights < 2 ? "Ask again next night" : "Ask again tonight");
    again.type = "button";
    again.onclick = async () => {
      if (!current() || busy) return;
      const q = trial.value.trim() || call.turns[n].disputed || call.turns[n].said;
      nextNight();
      await tell(q);
      if (!$("live-answer").hidden) $("live-answer").scrollIntoView({block:"center"});
    };
    result.append(again);
  }
  trial.oninput = date.onchange = reset;
  reset();
  return {panel, reset, refresh, payload, current, saved};
}

async function withdrawAnswer(asked, live) {
  if (busy || !call) return;
  stopNight(); run++; hush();
  const id = call.id;
  hold(true);
  try {
    const after = await post("/api/forget", {id, as:writer(), asked});
    if (!call || call.id !== id) return;
    call = after;
    taught = taught.filter(q => q !== asked);
    $("can").hidden = true; $("can-say").replaceChildren();
    $("words").replaceChildren();
    const message = "Withdrawn now. Earlier conversations stay in the history.";
    if (!live) {
      morning();
      $("people-said").textContent = message;
      $("book-title").focus(); return;
    }
    const box = $("live-answer"), retest = el("button", "other", "Ask the same question again");
    retest.type = "button";
    retest.onclick = () => tell(call.turns.at(-1).said);
    box.replaceChildren(el("p", "", message), retest); box.hidden = false;
    ready("Answer withdrawn");
  } finally { hold(false); }
}

function showLiveAnswer() {
  const lastTurn = call.turns.at(-1);
  const panel = $("live-answer");
  panel.hidden = true; panel.replaceChildren();
  if (lastTurn?.disputed) {
    $("can").hidden = true; $("can-say").replaceChildren();
    const again = el("button", "other", "Ask about it again");
    again.type = "button";
    again.onclick = () => tell(lastTurn.disputed);
    panel.append(el("p", "", "Joan paused this answer. Ruth can check it in the morning."), again);
    panel.hidden = false;
  }
  if (!lastTurn?.by || !call.answers.some(a => a.asked[0] === lastTurn.by.asked)) return;
  const withdraw = el("button", "other", "Withdraw this answer");
  const disagree = el("button", "other", "Joan says “That’s wrong”");
  withdraw.type = disagree.type = "button";
  withdraw.onclick = () => withdrawAnswer(lastTurn.by.asked, true).catch(e => { panel.append(el("p", "", e.message)); });
  disagree.onclick = () => tell("That's wrong.");
  panel.append(el("p", "", "From " + lastTurn.by.who + " · “" + lastTurn.reply.join(" ") + "”"), withdraw, disagree);
  panel.hidden = false;
}
