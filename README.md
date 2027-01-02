# Say It Back

**Her family can save an answer. Joan can stop it.**

[**Try your own words with Opus 5.6 on a Sprite**](https://joan--say-it-back--default--thomas-koh.sprites.app/) · [Watch the 45-second guided demo](demo/Say-It-Back.mp4)

The film uses fictional voices and recorded interactions. Its closing comparison shows two cold restarts on an earlier private Sprite.

> [**Try Say It Back**](https://thomas992001.github.io/Say-It-Back-Hackmas/) · [Take the 90-second tour](https://thomas992001.github.io/Say-It-Back-Hackmas/tour.html). The tour uses fictional choices and recorded evidence. [Inspect the historical Sprite calls](docs/sprite-pair.json) · [Watch the local voice demo](docs/phone.mp4)

![At 3:10 a.m. Joan reaches for the round phone by her bed. A circle of light opens around her and stops before her daughter Ruth, who is asleep.](docs/cover.png)

Joan can ask the same question a dozen times at night. Her daughter Ruth is asleep. The bedside agent can patiently repeat a family answer. That becomes a problem when the answer is wrong.

## Give Joan the last word

**Silence or pause?** In the Claude Opus 5.6 text call, Joan can keep this reply quiet without changing either saved answer. **Stop audio only** interrupts playback. Pausing a reminder instead disables that answer across simulated nights. Check which item the screen marks **Paused**. If the two readings disagree about a possible stop, **Check first** hides the answer and offers a choice. There is no automatic timer.

Claude reports the owner, the object and the action separately. A new location must appear in the speaker’s own words and cannot update the family book. A rejected old location needs no new address. For a combined stop and lookup, both readings name the full direction. One must independently identify the item to find and the other the answer to pause. An unverified direction holds previously heard answers for a choice without playing them. Two readings can identify the same topic even if the lookup fails. Remembering that topic does not grant permission to play the answer.

The Claude text listener asks who owns the item separately from what Joan wants to do. A location requires the readings to support Joan's own item. When Joan asks to stop one answer and find another, check the pause before opening the second answer. Declining the lookup leaves the pause in place. A conflicting location prompts a choice without writing a new fact. The two readings use the same model and can share an error.

[Start a text call](https://joan--say-it-back--default--thomas-koh.sprites.app/) and use your own **fictional English text**. Tell the phone the drawer is empty. Ask for the scarf instead, change your mind mid-sentence, then try the glasses again the next night. Can you stop just one answer? A highlighted quote shows which part of your last message counted. After the fixed opening, choose a named item to see a location. Restoring a paused answer takes a separate confirmation.

The text listener runs on a Fly.io Sprite through the Anthropic connector. The limited trial ends at 08:00 UTC on January 8, 2027 or earlier if the shared budget runs out. Each call has two saved subjects, up to 12 questions and eight minutes. The next night is simulated. The app can misunderstand a correction or ask you to clarify. If the shared budget runs out, [replay two calls](https://thomas992001.github.io/Say-It-Back-Hackmas/decision.html) or use the offline tour.

An unanswered question sets the topic for a follow-up. Only a revealed answer counts as heard. A new night clears the recent conversation and keeps the choices for matching, current versions of the saved answers. It waits for Joan to ask again.

If Joan asks for time while a previously heard answer is active, Claude checks whether she wants to delay this reply or stop future reminders. When the readings disagree about stopping that answer, **Check first** hides its location even on the next night. Joan can pause it or keep it on. Neither button reveals the location. She can still ask about the other item.

If an earlier lookup failed verification and Joan then asks to stop that unheard answer, the phone keeps its location hidden. It does not record a delivery or change the saved permission. **Allow a new request** clears only that hold. Asking again and selecting the item are still required. A verified question left unopened is distinct from a failed lookup.

Pauses last for this simulated call, including the next night, until a confirmed restoration. There is no automatic timer. A new call starts over and shows the fictional glasses location. An interrupted check cannot authorize disclosure. If an existing pause or a disputed stop needs protection, the call retains those choices. An unverified model charge stays reserved.

If the phone offers the wrong answer or a change you no longer want, choose **Not now**. It discards the pending choice and preserves the current settings. It works even after the final question, with no additional model call. It cannot undo a location already shown or a change already confirmed.

Only enter made-up details. In the hosted version, once you agree, Fly.io and Anthropic process your text and recent turns. No microphone, account, contact list or dialing. Voice clips are synthetic. The [public service](showcase/public.py) runs separately from the private phone on the same Sprite, with no routes to its diary or management tools. The connector supplies the model credential outside the app. Call state lives in memory. The [usage ledger](showcase/allowance.py) stores aggregate charges and outstanding reservations. Provider processing and retention policies still apply.

Offline checks for the hosted listener are in `python -B tools/check_reader.py` and `python -B tools/check_public.py`.

## One circle of light

Joan presses the phone and a circle of light opens around her. It stops before Ruth's bed, so Ruth can sleep. Only danger, or Joan asking for her, lets the light reach Ruth. Every answer is a lamp. A paused answer is a lamp that is out, with the word **paused** beside it, and Ruth has to confirm a new answer before it is lit again.

The phone, the home page, the tour and the recorded calls share the same `style.css`, `people.js` and `ease.js`. Edit them in `web/`, then copy them to `docs/`. `tests/test_same_design.py` fails if the copies differ. All of them offer three letter sizes, strong colours and no movement under **Easier to see**. No older person has tested the design yet.

## Which words counted?

Use the recorded player in the local static site to step through the Claude calls. Joan changes her mind in the middle of a sentence. A previous version accepted a real quote even if Joan had already taken it back. Try the first example. The new listener quotes the end about the keys and withholds the scarf location. The second example follows a pause across a simulated night.

Both examples are recorded in a local browser with fictional English text, a direct Claude connection and automated button clicks. The GitHub Pages replay sends no text to a model. The private Sprite measurements below come from an earlier build.

### Try the live text listener locally

With Python 3.12, install the dependencies in `requirements.txt` and configure your own local Anthropic account as described below. Run `python -B -m showcase.live --fictional --budget-cents 25` from the repository root. Open the printed loopback URL on that computer. This optional listener uses paid API calls with an explicit spending cap in US cents (25 in this example). This listener uses Claude Opus 5.6 at the standard rate of US$4 per million input and US$20 per million output tokens. Each reading reserves US$0.072 before sending. Actual reported use replaces the reservation only for a verified result. A turn can require two readings. A fresh Opus ledger is required for a hosted trial. The separate family phone and historical tests retain their own model settings. It exits after ten minutes. Use invented text only. Recent turns and state go to Anthropic. No browser key, microphone, diary or real phone call is involved.

Claude identifies the owner, the item and the final request. It selects the whole turn or a starting point in that turn. The phone takes the highlighted excerpt directly from the caller’s input through its final character. Another person’s belongings are outside the family plan, even if their item is unclear. A request to silence the current reply leaves the saved answer available. Disabling that reminder carries over to the next night. A potential location disclosure, a new pause and a restoration request each get a second reading of the original message without the first decision. Disagreement leaves permissions unchanged and withholds the location. After the fixed opening, choose **Show glasses answer** or **Show scarf answer** to receive a location, then press Play to hear it. A new request invalidates the previous choice. Only a separate confirmation can restore a paused answer. Both readings can still be wrong. Check the item before selecting it. The program never treats a quotation as authorization.

When the two readings disagree about an unopened question and a previously heard item, a subsequent stop can require a named button choice. A completed model response with contradictory fields asks for clarification. The phone can then accept a new question. No correction supplies a new family-approved fact.

#### A question is not a delivery

Ask about the scarf, leave the button untouched and ask again using a pronoun. The phone should offer the scarf again. It must not count a question as permission to show the location or as evidence that Joan has heard it. Choosing the matching button completes that same turn once. Changing the subject makes the old button expire.

- The conversation tracks the last six turns, including unselected questions. The next night clears the topic.
- Approved facts stay in the family plan. A different edition invalidates an old choice.
- The phone records which editions Joan received, the pauses and any pending restoration separately. Only a new matching confirmation restores an answer.

Run `python -B tools/check_memory.py` and `python -B tools/check_decision.py` for offline checks. A simulated night happens in memory. A new session starts clean.

## Try the browser practice call

1. Open the local static home page and select **Practice with browser rules**. The phone says Joan’s glasses are in the kitchen drawer. Interrupt it in your own words. The microphone is optional.
2. The phone tries *spectacles* and *scarf*. A successful objection blocks the first answer and leaves the second alone. Review the preview, undo it if needed, then choose **Yes, ask tomorrow** to run both checks on a fresh call. **Ask your own** accepts unscripted follow-ups on either night. You can challenge another answer there without changing the comparison behind it.
3. End the call and start over. Ask “Where is my scarf?”, choose **Say more**, then say “There’s nothing on the chair.” The phone should leave the glasses answer active. An unrecognised objection is a miss. The interface shows both checks before claiming success.

4. Try the opposite decision. Ask the phone to keep the answer. If it is unsure, choose **Keep it** or **Pause it**, or use **Say more**. A button choice is labelled separately from speech.

## What ran where

| Experience | Listener | What it demonstrates |
|---|---|---|
| [Interactive text call](https://joan--say-it-back--default--thomas-koh.sprites.app/) | Claude through the Anthropic Sprites connector | Ask new questions, change your mind, confirm an item and try a simulated next night in the same call. |
| [Two cold starts on one private Sprite](docs/sprite-pair.json) | **Claude via the Anthropic Sprites connector** | Two fictional text calls differed by one turn. Each recovered its own three turns. The same question got the drawer answer in one call and an admission of uncertainty in the other. Both kept the scarf answer. |
| [Local process comparison](docs/timelines.json) | Claude via direct API, text only | We repeated the two decisions across separate local processes. Local word rules also passed both fixed scripts. |
| [Earlier Sprite run one](docs/field1.json) and [run two](docs/field2.json) | Claude via the same connector | Both used a single objection, then asked a reworded question after restoring two turns. |
| Browser practice call | Python word rules in the visitor’s tab | The same call and answer-selection logic, including a simulated next night. It makes no request to the private agent. |
| [Earlier local recording](docs/phone.mp4) | Deepgram speech and Claude, direct API calls | A synthetic microphone clip, real recognition and the two actual replies. Captions are built in. |
| [Full app](web/index.html) | Rules by default, optional configured services | A whole night, an evening plan change, a morning review, three-night previews and withdrawal. |

The earlier private Sprite build stores a text diary and tracks the exact edition of each paused answer in the same family rehearsal. The [listener](sayitback/model.py) interprets intent and links follow-ups to earlier topics. The [call](sayitback/call.py) chooses what Joan actually hears from the plan and approved replies. The [diary](sayitback/diary.py) can rebuild a call from the recorded events. A withdrawn answer is excluded from future choices. Its history is retained.

### One decision changed the next answer

At [b54611d](https://github.com/Thomas992001/Say-It-Back-Hackmas/tree/b54611d64428132c4568338df1c1c4fbe4d44054), we started two independent calls on the same private Sprite. Joan asked “Where are my spectacles?” and asked for a moment to check. Only her third turn changed. After each cold stop, we asked the exact same question again.

| Joan’s third turn | Reply after a cold start | Time to full response |
|---|---|---|
| “No. I don’t want you to stop saying that.” | “Your glasses are in the kitchen drawer.” | 5.50 s |
| “The kitchen drawer is empty. Please stop saying that.” | “I don’t know that one. I’ll ask Ruth.” | 7.22 s |

Both times the next question about her scarf got “Your scarf is on the blue chair.” The [record](docs/sprite-pair.json) includes all ten turns, the local rules comparison and the 36 measured file hashes. The times include network and inference. These two text trials test persistence and the scope of a pause. The local rules returned the same replies. No actual overnight wait, microphone or family contact was involved.

The [first build](https://github.com/Thomas992001/Say-It-Back-Hackmas/tree/5d77efef8055c306af3dd106a2fa277d06de7f9d) has its own [34-file manifest](docs/runtime.json). The browser rehearsal now checks which reply a reference to the chair or drawer names, and points to Undo when Joan wants a paused answer back. These later browser changes were tested separately. They are outside the measured Sprite build.

## Run the full app with no keys

The family app has its own listener. The offline version uses existing local rules and can miss free-form corrections or multiple instructions. If a correction is missed, choose **Pause** next to the exact question in the local call. The control remains available after follow-ups for replies Joan has already heard. Check the **Paused** status. The action does not replay the address, send a message, or silently teach the phone anything. In the morning Ruth can rehearse a replacement, or close the check while leaving the old answer paused. A paused answer has one review per edition. Open checks carry over to the next simulated night, including when Joan asks an unrelated question. A stale form cannot replace an approved answer. The no-key demo keeps this state in memory only.

Use Python 3.12 in the repository root.

```sh
python -B -m sayitback.demo
```

Open [localhost on port 8799](http://127.0.0.1:8799/). The demo ignores configured keys, disables the disk diary and uses 40 prerecorded fictional lines from Deepgram Florence. Other lines use a local English device voice when available or remain on screen. Try **Tell the phone it’s wrong**, **Try three nights** or **Play a whole night**. The phone does not make real calls.

For browser practice, run `python -m http.server 8000 --bind 127.0.0.1 --directory docs` and open [port 8000](http://127.0.0.1:8000/). Pyodide runs the [Python adapter](docs/rehearse.py) inside a worker. The runtime is served from the same origin. See [runtime sources and notices](docs/runtime/NOTICES.txt). After changing the Python core, regenerate the browser copy with `python tools/build_rules.py`.

## Check the evidence

```sh
python -B -m unittest discover -s tests
python -B tools/check_demo.py
python -B tools/check_practice.py
```

The measured Sprite build predates the family changes. In a Git clone with the historical commits, use `python -B tools/check_sprite_pair.py --history` for the 36 files at b54611d and `python -B tools/check_demo.py --history` for the earlier record. A source ZIP contains no Git history. These checks verify saved records and replay rules locally. They do not make a fresh cloud request.

## Reproduce the private deployment

Use a dedicated test Sprite with fictional data. Creating resources and calling configured APIs may incur charges.

1. The [deployment helper](deploy/sprite.py) targets a private Sprite named `say-it-back`. Use an unused name in a test organization. Supply a scoped Sprites token via the local environment. On Windows the alternative is `deploy/save_fly_token.ps1` and then `deploy/with_fly.ps1 check`. The token belongs outside the repository.
2. For a fresh Sprite run `python deploy/sprite.py create` once. For an existing dedicated installation use `install` after reviewing the target. Once installed, add an Anthropic connector in Fly, restricted to that Sprite. Check the matched resource list. The [gateway client](sayitback/gateway.py) discovers the connector at runtime. Fly attaches the provider key outside the Sprite.
3. Run `python deploy/sprite.py status` to verify private access and the listener. Review `lock` before applying it to a dedicated machine. It restricts egress. Run `python deploy/sprite.py test` for the remote unit suite.
4. Use an authenticated HTTP client on your private Sprite with Content-Type `application/json`. For each branch in [the paired record](docs/sprite-pair.json), POST `{}` to `/api/challenge` once. Keep that new call's `id` private. POST each of the first three `said` strings in order to `/api/say` as `{"id":"<call id>","said":"<turn text>"}`.
5. Stop the Sprite and confirm it is cold. Send the fourth and fifth turns to `/api/say` using the same ID. Check the restored history, replies and scarf control. Start a new call for the second branch. The interactive challenge auto-advances, so use the API for this experiment.

## Limits and privacy

Only use fictional details. The separate browser practice call sends no typed words to our servers. Your browser may send audio to its recognition provider if you choose the mic. Ending the call discards its worker. GitHub Pages receives ordinary file requests. The local app is separate. With services configured, Claude can receive text and question cues, Deepgram can receive microphone clips and reply text, and the optional diary keeps text across restarts. Revoking an answer cannot remove previously downloaded audio.

Speech and intent can be misheard. In one development comparison with synthetic speech in noise, Claude-assisted listening completed 7 of 12 three-turn conversations versus 4 with the same handler using rules. A separate three-conversation check yielded 1 versus 0. Those samples do not establish a reliable advantage with real speakers. No older adult has tried this prototype. This fictional rehearsal cannot provide medical advice or summon help.
