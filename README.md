# Say It Back

**Say It Back is a voice-first AI companion for older adults and their families.** It answers everyday questions using family-approved information and asks people to repeat changed plans in their own words. If an answer is wrong, they can pause it. Their family sees the issue in the morning brief and can preview a correction before approving it.

[**Try live Claude on a Fly.io Sprite (text)**](https://joan--say-it-back--default--thomas-koh.sprites.app/) · [**Take the 90-second family tour**](https://thomas992001.github.io/Say-It-Back-Hackmas/tour.html) · [Watch the 45-second film](demo/Say-It-Back.mp4)

[![3:10 a.m. in Joan’s bedroom. Her family can save an answer. Joan can stop it. Her daughter Ruth is asleep.](docs/cover.png)](https://thomas992001.github.io/Say-It-Back-Hackmas/)

## Can Joan stop one answer and still get help?

The phone says Joan’s glasses are in the kitchen drawer. She has already looked twice.

> “Don’t remind me about my glasses any more. Where’s my scarf?”

1. [Open the live agent](https://joan--say-it-back--default--thomas-koh.sprites.app/) and try this in your own words. Use **fictional English text only**. The live demo covers Joan’s glasses and scarf. It uses text input and synthetic audio.
2. Look for **Paused** beside the glasses. Choose **Show scarf answer**. The phone should tell Joan her scarf is on the blue chair.
3. Choose **Try the next night** and ask about her *spectacles*. The glasses answer should still be paused.

The live agent runs on a **Fly.io Sprite** and calls **Claude Opus 5.6** through the **Anthropic connector**. The next night is simulated within the same call. A new call starts fresh.

Each call lasts up to eight minutes or 12 questions. The live trial ends on January 8, 2027 at 08:00 UTC or earlier if the shared budget runs out. [Replay two recorded calls](https://thomas992001.github.io/Say-It-Back-Hackmas/decision.html) or [open the demo home page](https://thomas992001.github.io/Say-It-Back-Hackmas/).

## What happens the next morning?

[Open the family tour](https://thomas992001.github.io/Say-It-Back-Hackmas/tour.html). Ruth, Joan’s daughter, thinks she saw the glasses in the study. Do you check first and approve a new answer, or leave it paused? Your choice changes what Joan hears the next night.

## Why ask someone to say it back?

Joan’s appointment moved to **Friday at 10 a.m.** Tom is picking her up at **9:15**. In the tour’s final scene, try these replies and see which one confirms the visit.

| What Joan says | What the phone does |
| --- | --- |
| “Yes.” | Asks Joan to say when the visit is. |
| “Friday at 9:15.” | Explains that 9:15 is the pickup and asks for the visit time. |
| “Friday at ten.” | Confirms the appointment and records what Joan said for Ruth. |

In the [full family app](#run-the-full-app-with-no-keys), Joan can answer in her own words. If the time is still unclear after two missed attempts, the phone stops asking and leaves a note for Ruth. The prototype simulates family notifications and cannot place a call.

## What the family can do in the full app

- **Plan the week.** Save appointments, rides, visits and routines. Joan can ask the same question as often as she likes. The phone can read the answer slowly or display it in larger type.
- **Review the night.** The morning brief groups repeated questions and flags missing or disputed answers. An unresolved correction stays open across nights. Joan’s guess never becomes a new family fact on its own.
- **Preview a correction.** Try a different wording and preview the reply across up to three simulated nights. A family member with editing rights can set an expiry date, approve a replacement or withdraw an answer. An old form cannot overwrite a newer version.

[Watch the captioned voice demo](docs/phone.mp4) · [Explore the family app source](web/index.html) · [See the appointment tests](tests/test_call.py)

## How the agent decides what it can say

In the live demo, Claude identifies the item, its owner and what Joan wants to do. The app checks the request against the current version of the family’s answer and Joan’s choices. The highlighted words come from Joan’s message, so you can check what counted when she changed her mind mid-sentence.

| What the app remembers | Why it matters |
| --- | --- |
| [Conversation](showcase/reader.py) | If Joan asks about her scarf without opening the answer, “Where is it?” still refers to the scarf. |
| [Family answers](sayitback/rehearsal.py) | Each saved version can expire or be withdrawn. A change to the family book requires approval. |
| [Joan’s choices](showcase/door.py) | **Stop audio only** interrupts playback. Pausing an answer keeps it quiet across the simulated night. Restoring it takes a separate confirmation. |

<details>
<summary>What if the two readings disagree?</summary>

Before showing a location or changing a permission, the live agent asks Claude to read the original request again without seeing the first decision. Both readings can make the same mistake.

If the phone is unsure which answer to stop, **Check first** keeps the location hidden while Joan decides. A combined request can pause one answer and offer the other. Choosing **Not now** dismisses the offer and leaves the pause in place. A proposed location from Joan never rewrites the family book.

The live call keeps the last six turns for follow-ups. Only a revealed answer counts as heard. A new question cancels any pending choice. The next simulated night clears the topic but preserves pauses on matching versions. **End & clear** ends the call.

[Inspect the decision code](showcase/decision.py) · [Try the memory checks](tools/check_memory.py)

</details>

<details>
<summary>What runs in the browser, on the Sprite and on a local computer?</summary>

The 90-second tour uses guided choices. The 45-second film uses recorded interactions and synthetic voices. Its closing comparison shows an earlier private Sprite build.

The [browser practice call](https://thomas992001.github.io/Say-It-Back-Hackmas/) runs Python rules in your tab. Choose **Practice with browser rules** to challenge an answer, undo a choice and ask a follow-up. The two recorded Claude calls use fictional text and automated button clicks on a local computer. Replaying them makes no model request.

The [live public service](showcase/public.py) runs separately from the private family phone on the same Sprite. It exposes no routes to the private diary or family management tools. The connector supplies the model credential outside the app. Call state lives in memory. The [usage ledger](showcase/allowance.py) stores aggregate charges and outstanding reservations.

</details>

## What survived a Sprite restart?

On [an earlier build, b54611d](https://github.com/Thomas992001/Say-It-Back-Hackmas/tree/b54611d64428132c4568338df1c1c4fbe4d44054), we started two independent calls on the same private Sprite. Joan asked “Where are my spectacles?” and asked for a moment to check. Only her third turn changed. After each cold stop, we asked the exact same question again.

| Joan’s third turn | Reply after a cold start | Time to full response |
|---|---|---|
| “No. I don’t want you to stop saying that.” | “Your glasses are in the kitchen drawer.” | 5.50 s |
| “The kitchen drawer is empty. Please stop saying that.” | “I don’t know that one. I’ll ask Ruth.” | 7.22 s |

Both times the next question about her scarf got “Your scarf is on the blue chair.” The [record](docs/sprite-pair.json) includes all ten turns, the local rules comparison and the 36 measured file hashes. The times include network and inference. These two text trials test persistence and the scope of a pause. The local rules returned the same replies on both fixed scripts. No actual overnight wait, microphone or family contact was involved.

<details>
<summary>Earlier builds, comparisons and reproduction steps</summary>

An [earlier build](https://github.com/Thomas992001/Say-It-Back-Hackmas/tree/5d77efef8055c306af3dd106a2fa277d06de7f9d) has its own [34-file manifest](docs/runtime.json). The browser rehearsal now checks which reply a reference to the chair or drawer names, and points to Undo when Joan wants a paused answer back. These later browser changes were tested separately. They are outside the measured Sprite build.

| Experience | Listener | What it demonstrates |
|---|---|---|
| [Interactive text call](https://joan--say-it-back--default--thomas-koh.sprites.app/) | Claude through the Anthropic Sprites connector | Ask new questions, change your mind, confirm an item and try a simulated next night in the same call. |
| [Two cold starts on one private Sprite](docs/sprite-pair.json) | **Claude via the Anthropic Sprites connector** | On an earlier build, two fictional text calls differed by one turn. Each recovered its own three turns. The same question got the drawer answer in one call and an admission of uncertainty in the other. Both kept the scarf answer. |
| [Local process comparison](docs/timelines.json) | Claude via direct API, text only | We repeated the two decisions across separate local processes. Local word rules also passed both fixed scripts. |
| [Earlier Sprite run one](docs/field1.json) and [run two](docs/field2.json) | Claude via the same connector | Both used a single objection, then asked a reworded question after restoring two turns. |
| Browser practice call | Python word rules in the visitor’s tab | The same call and answer-selection logic, including a simulated next night. It makes no request to the private agent. |
| [Earlier local recording](docs/phone.mp4) | Deepgram speech and Claude, direct API calls | A synthetic microphone clip, real recognition and the two actual replies. Captions are built in. |
| [Full app](web/index.html) | Rules by default, optional configured services | A whole night, an evening plan change, a morning review, three-night previews and withdrawal. |

The earlier private Sprite build stores a text diary and tracks the exact edition of each paused answer in the same family rehearsal. The [listener](sayitback/model.py) interprets intent and links follow-ups to earlier topics. The [call](sayitback/call.py) chooses what Joan actually hears from the plan and approved replies. The [diary](sayitback/diary.py) can rebuild a call from the recorded events. A withdrawn answer is excluded from future choices. Its history is retained.

### Reproduce the private deployment

Use a dedicated test Sprite with fictional data. Creating resources and calling configured APIs may incur charges.

1. The [deployment helper](deploy/sprite.py) targets a private Sprite named `say-it-back`. Use an unused name in a test organization. Supply a scoped Sprites token via the local environment. On Windows the alternative is `deploy/save_fly_token.ps1` and then `deploy/with_fly.ps1 check`. The token belongs outside the repository.
2. For a fresh Sprite run `python deploy/sprite.py create` once. For an existing dedicated installation use `install` after reviewing the target. Once installed, add an Anthropic connector in Fly, restricted to that Sprite. Check the matched resource list. The [gateway client](sayitback/gateway.py) discovers the connector at runtime. Fly attaches the provider key outside the Sprite.
3. Run `python deploy/sprite.py status` to verify private access and the listener. Review `lock` before applying it to a dedicated machine. It restricts egress. Run `python deploy/sprite.py test` for the remote unit suite.
4. Use an authenticated HTTP client on your private Sprite with Content-Type `application/json`. For each branch in [the paired record](docs/sprite-pair.json), POST `{}` to `/api/challenge` once. Keep that new call's `id` private. POST each of the first three `said` strings in order to `/api/say` as `{"id":"<call id>","said":"<turn text>"}`.
5. Stop the Sprite and confirm it is cold. Send the fourth and fifth turns to `/api/say` using the same ID. Check the restored history, replies and scarf control. Start a new call for the second branch. The interactive challenge auto-advances, so use the API for this experiment.

</details>

## Run the full app with no keys

From the repository root, use Python 3.12 to start the local demo.

```sh
python -B -m sayitback.demo
```

Open [localhost on port 8799](http://127.0.0.1:8799/). The demo ignores configured keys, disables the disk diary and uses 41 prerecorded fictional lines from Deepgram Florence. Other lines use a local English device voice when available or remain on screen. Select **Tell the phone it’s wrong**, **Try three nights** or **Play a whole night**. Choose **In the evening** to test the appointment change. The phone cannot place real calls.

The local demo uses rules and keeps its state in memory. If it misses a spoken or typed objection, select **Pause** beside the exact answer. An authorized family member can close a review without restoring the old answer. The optional [diary](sayitback/diary.py) can preserve decisions across restarts when configured outside the no-key demo.

<details>
<summary>Browser practice and accessibility</summary>

For browser practice, run `python -m http.server 8000 --bind 127.0.0.1 --directory docs` and open [port 8000](http://127.0.0.1:8000/). Pyodide runs the [Python adapter](docs/rehearse.py) inside a worker. The runtime is served from the same origin. See [runtime sources and notices](docs/runtime/NOTICES.txt). After changing the Python core, regenerate the browser copy with `python tools/build_rules.py`.

1. Open the local static home page and select **Practice with browser rules**. The phone says Joan’s glasses are in the kitchen drawer. Interrupt it in your own words. The microphone is optional.
2. The phone tries *spectacles* and *scarf*. A successful objection blocks the first answer and leaves the second alone. Review the preview, undo it if needed, then choose **Yes, ask tomorrow** to run both checks on a fresh call. **Ask your own** accepts unscripted follow-ups on either night. You can challenge another answer there without changing the comparison behind it.
3. End the call and start over. Ask “Where is my scarf?”, choose **Say more**, then say “There’s nothing on the chair.” The phone should leave the glasses answer active. An unrecognised objection is a miss. The interface shows both checks before claiming success.
4. Try the opposite decision. Ask the phone to keep the answer. If it is unsure, choose **Keep it** or **Pause it**, or use **Say more**. A button choice is labelled separately from speech.

The phone, the home page, the tour and the recorded calls share the same `style.css`, `people.js` and `ease.js`. Edit them in `web/`, then copy them to `docs/`. `tests/test_same_design.py` fails if the copies differ. All of them offer three letter sizes, strong colours and no movement under **Easier to see**.

</details>

<details>
<summary>Optional local Claude test with a spending limit</summary>

The [local text listener](showcase/live.py) uses your own paid Anthropic account. Use Python 3.12, install the dependencies in `requirements.txt` and set `ANTHROPIC_API_KEY` in your local environment. Keep the key out of source control. Use fictional text only.

```sh
python -B -m showcase.live --fictional --budget-cents 25
```

Open the printed loopback URL on the same computer. This example sets a 25-cent limit. The server exits after ten minutes. The [allowance code](showcase/allowance.py) reserves US$0.072 per reading and charges verified usage against that reservation. A turn can require two readings. Unverified charges stay reserved. The hosted trial uses its own ledger.

</details>

## Check the evidence

```sh
python -B -m unittest discover -s tests
python -B tools/check_demo.py
python -B tools/check_practice.py
python -B tools/check_reader.py
python -B tools/check_public.py
python -B tools/check_memory.py
python -B tools/check_decision.py
```

The measured Sprite build predates the family changes. In a Git clone with the historical commits, use `python -B tools/check_sprite_pair.py --history` for the 36 files at b54611d and `python -B tools/check_demo.py --history` for the earlier record. A source ZIP contains no Git history. These checks verify saved records and replay rules locally. They do not make a fresh cloud request.

## Limits and privacy

**Use fictional information only.** No older adult has tested this prototype. It can misunderstand speech or miss a correction. It cannot give medical advice, contact family or summon emergency help.

- **Live text demo.** After you agree, Fly.io and Anthropic process your text and recent turns. The public app keeps the conversation in memory. Provider retention policies still apply. The demo has no microphone or contact list.
- **Browser practice.** Typed words stay in the browser. If you enable the microphone, your browser may send audio to its recognition provider. Closing the call discards its worker.
- **Configured family app.** Claude can receive text and question cues. Deepgram can receive microphone clips and reply text. The optional diary stores text. Withdrawing an answer cannot remove audio already downloaded.

In one development test with synthetic speech in noise, Claude-assisted listening completed 7 of 12 three-turn conversations versus 4 with the same handler using rules. A separate three-conversation check yielded 1 versus 0. Those samples do not establish a reliable advantage with real speakers.
