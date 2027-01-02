"use strict";
// Flat shapes, no patterns. Every colour is a variable, so one drawing can be dark, half lit or lit.
const JOAN = `<g class="far">
<path d="M300 640V250a230 230 0 0 1 460 0v390z" fill="var(--board)"/>
<path d="M338 640V262a192 192 0 0 1 384 0v378z" fill="var(--board2)"/>
<rect x="352" y="268" width="330" height="200" rx="84" fill="var(--sheet2)"/><rect x="362" y="258" width="330" height="190" rx="84" fill="var(--sheet)"/>
<g>
 <circle cx="530" cy="104" r="40" fill="var(--hair2)"/><path d="M500 96a40 40 0 0 1 66-20a44 44 0 0 0-50 58a40 40 0 0 1-16-38z" fill="var(--hair)"/>
 <path d="M414 214c0-66 42-104 98-104s96 40 96 104c0 44-12 74-34 92H446c-22-20-32-50-32-92z" fill="var(--hair2)"/>
 <path d="M484 282h54v70h-54z" fill="var(--skin2)"/>
 <path d="M436 212c0-50 30-80 70-80s74 30 74 82c0 56-34 94-74 94s-70-40-70-96z" fill="var(--skin)"/>
 <path d="M580 214c0 56-34 94-74 94c-6 0-12-1-18-3c44-8 68-46 66-96c-1-22-6-40-14-54c24 12 40 32 40 59z" fill="var(--skin2)"/>
 <path d="M420 226c-10-74 34-122 94-122c58 0 100 40 96 112c-4 10-10 16-18 18c2-36-16-62-44-76c-30 28-74 38-106 36c-10 6-14 18-14 32z" fill="var(--hair)"/>
 <circle cx="586" cy="236" r="13" fill="var(--skin2)"/><circle cx="588" cy="258" r="6" fill="var(--gold)"/>
 <circle cx="452" cy="256" r="14" fill="var(--blush)"/><circle cx="532" cy="256" r="14" fill="var(--blush)"/>
 <g fill="none" stroke="var(--ink)" stroke-width="5" stroke-linecap="round"><circle cx="460" cy="222" r="24"/><circle cx="520" cy="222" r="24"/><path d="M484 218q6-5 12 0M544 218l34 2"/><path d="M484 230q-12 18 2 24M466 278q22 16 42-2"/><path d="M446 190q12-9 26-3M508 187q13-6 26 3" stroke-width="4" opacity=".55"/></g>
 <circle cx="455" cy="223" r="6" fill="var(--ink)"/><circle cx="514" cy="223" r="6" fill="var(--ink)"/>
</g>
<path d="M388 560c-8-130 30-226 122-230c94 2 138 96 132 230z" fill="var(--knit)"/>
<path d="M560 340c58 26 86 110 82 220h-60c8-90 2-164-22-220z" fill="var(--knit2)"/>
<path d="M466 334l44 66 46-64c-10-7-22-10-18-12q-28 20-54 0c0 2-10 4-18 10z" fill="var(--sheet)"/><path d="M466 334l44 66-8 30-50-84zM556 336l-46 64 8 30 52-82z" fill="var(--knit3)"/>
<circle cx="512" cy="446" r="7" fill="var(--gold)"/><circle cx="512" cy="480" r="7" fill="var(--gold)"/>
</g>
<g class="short"><path d="M418 392C380 440 340 440 300 398" fill="none" stroke="var(--knit)" stroke-width="58" stroke-linecap="round"/><path d="M414 424c-38 26-76 20-112-16" fill="none" stroke="var(--knit2)" stroke-width="12" stroke-linecap="round" opacity=".7"/></g>
<g class="long"><path d="M552 392C500 452 400 456 306 402" fill="none" stroke="var(--knit)" stroke-width="58" stroke-linecap="round"/><path d="M540 432c-60 30-150 26-226-16" fill="none" stroke="var(--knit2)" stroke-width="12" stroke-linecap="round" opacity=".7"/></g>
<path d="M312 428c-18 0-34-10-44-26l-24-26c-8-9 4-21 14-13l20 15c-2-14 10-24 24-20l26 14z" fill="var(--skin)"/>
<g class="far"><path d="M262 640V520c80-50 170-62 260-58c100 2 180 22 238 54v124z" fill="var(--wool)"/>
<path d="M262 520c80-50 170-62 260-58c100 2 180 22 238 54v46c-64-30-140-46-238-48c-94-2-180 12-260 56z" fill="var(--sheet)"/>
<path d="M262 640v-20c70-34 150-46 214-34c-18 16-30 34-36 54zM610 640c4-34 20-58 48-74c38 4 72 12 102 24v50z" fill="var(--wool2)"/>
<g><path d="M566 560c0-40 34-62 76-60c44 2 74 26 72 60c-2 14-148 16-148 0z" fill="var(--cat)"/><path d="M574 528l-4-34 24 14q14-6 28-2l20-18 4 34c6 28-10 44-36 44s-40-14-36-38z" fill="var(--cat)"/><path d="M700 540c10 26-30 34-84 30" fill="none" stroke="var(--cat2)" stroke-width="15" stroke-linecap="round"/><path d="M588 530q7 6 14 0M616 530q7 6 14 0M606 541l4 4 4-4" fill="none" stroke="var(--ink)" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/></g>
</g><path d="M0 470h292v20H0z" fill="var(--wood)"/><path d="M18 490h256v150H18z" fill="var(--wood2)"/>
<path d="M84 470c6-34 30-52 62-52s56 18 62 52z" fill="var(--base)"/>
<path d="M240 470l-6-58h44l-6 58z" fill="var(--glass)"/><path d="M237 438h38l-3 32h-32z" fill="var(--water)"/>
<path d="M30 470v-9h46v9zM34 461v-9h40v9z" fill="var(--wool)"/><path d="M34 461h40v-9H34z" fill="var(--knit)"/>`;

// Ruth asleep, Ruth woken with the phone in her hand, and Ruth up with her mug.
const alcove = `<path d="M0 560V300a200 200 0 0 1 400 0v260z" fill="var(--alcove)"/>`;
const RUTH_ASLEEP = alcove + `
<rect x="28" y="318" width="250" height="120" rx="56" fill="var(--sheet)" transform="rotate(-5 150 380)"/>
<path d="M78 366c-4-62 42-100 92-98c54 2 86 42 80 92c-4 40-30 62-50 66c-50 12-116 0-122-60z" fill="var(--hairR)"/>
<path d="M116 372c0-44 28-66 62-64c34 2 56 28 54 62c-2 36-28 58-60 56c-34-2-56-22-56-54z" fill="var(--skin)"/>
<path d="M108 376c-8-52 26-90 74-86c30 2 52 20 58 46c-44 4-82-4-100-20c-4 24-14 44-32 60z" fill="var(--hairR)"/>
<circle cx="146" cy="390" r="12" fill="var(--blush)"/><circle cx="212" cy="388" r="12" fill="var(--blush)"/>
<path d="M138 366q12 11 26 2M194 366q12 10 24-1M180 374q-6 12 4 15M168 404q12 8 24-1" fill="none" stroke="var(--ink)" stroke-width="5" stroke-linecap="round"/>
<path d="M0 560V450c60-30 120-34 176-26c60-40 150-46 224-8v144z" fill="var(--wool)"/><path d="M0 450c60-30 120-34 176-26c60-40 150-46 224-8v34c-80-34-160-28-216 10c-62-12-124-6-184 26z" fill="var(--sheet)"/>
<path d="M118 452c-6-16 10-30 32-28c26 2 52 8 70 20l-14 20c-30-6-74 6-88-12z" fill="var(--skin)"/><path d="M250 560c6-60 50-96 150-92v92z" fill="var(--wool2)"/>`;
const RUTH_AWAKE = alcove + `
<rect x="70" y="280" width="260" height="160" rx="70" fill="var(--sheet)"/>
<path d="M112 250c-6-70 34-114 90-114s96 44 88 114c-2 46-4 84-30 112H142c-24-28-28-66-30-112z" fill="var(--hairR)"/>
<path d="M178 300h46v60h-46z" fill="var(--skin2)"/><path d="M138 236c0-46 26-72 62-72s64 26 64 72c0 50-28 82-64 82s-62-32-62-82z" fill="var(--skin)"/>
<path d="M130 246c-8-60 24-96 72-96c46 0 78 34 70 96c-14-14-24-34-28-54c-26 20-62 28-92 24c-10 8-16 18-22 30z" fill="var(--hairR)"/>
<circle cx="158" cy="262" r="12" fill="var(--blush)"/><circle cx="242" cy="262" r="12" fill="var(--blush)"/><g fill="var(--ink)"><circle cx="176" cy="238" r="7"/><circle cx="226" cy="238" r="7"/></g>
<path d="M164 216q12-10 24-4M214 212q12-6 24 4M202 246q-8 12 2 16M190 284q11-7 22 0" fill="none" stroke="var(--ink)" stroke-width="5" stroke-linecap="round"/>
<path d="M92 560c-6-120 28-212 108-214c82 2 116 94 110 214z" fill="var(--shirt)"/><path d="M168 350q32 34 66 0l-12-6q-22 14-42 0z" fill="var(--skin2)"/>
<path d="M116 430c-10 46 10 72 52 62" fill="none" stroke="var(--shirt2)" stroke-width="44" stroke-linecap="round"/><rect x="150" y="396" width="62" height="104" rx="13" fill="var(--ink)"/><rect x="158" y="406" width="46" height="80" rx="6" fill="var(--gold)"/><path d="M146 470c10-12 30-12 40 0l10 22c-8 16-30 20-46 10z" fill="var(--skin)"/>
<path d="M0 560v-36c70-36 300-40 400-6v42z" fill="var(--wool)"/>`;

const RUTH_UP = `
<path d="M112 250c-6-70 34-114 90-114s96 44 88 114c-2 46-4 84-30 112H142c-24-28-28-66-30-112z" fill="var(--hairR)"/>
<path d="M178 300h46v60h-46z" fill="var(--skin2)"/><path d="M138 236c0-46 26-72 62-72s64 26 64 72c0 50-28 82-64 82s-62-32-62-82z" fill="var(--skin)"/>
<path d="M130 246c-8-60 24-96 72-96c46 0 78 34 70 96c-14-14-24-34-28-54c-26 20-62 28-92 24c-10 8-16 18-22 30z" fill="var(--hairR)"/>
<circle cx="158" cy="262" r="12" fill="var(--blush)"/><circle cx="242" cy="262" r="12" fill="var(--blush)"/><g fill="var(--ink)"><circle cx="176" cy="238" r="7"/><circle cx="226" cy="238" r="7"/></g>
<path d="M164 214q12-9 24-3M214 211q12-6 24 3M202 246q-8 12 2 16M184 278q18 15 36 0" fill="none" stroke="var(--ink)" stroke-width="5" stroke-linecap="round"/>
<path d="M92 560c-6-120 28-212 108-214c82 2 116 94 110 214z" fill="var(--shirt)"/><path d="M168 350q32 34 66 0l-12-6q-22 14-42 0z" fill="var(--skin2)"/>
<path d="M116 430c-10 46 10 72 52 62" fill="none" stroke="var(--shirt2)" stroke-width="44" stroke-linecap="round"/><path d="M214 428h26a24 24 0 0 1 0 48h-26" fill="none" stroke="var(--knit)" stroke-width="12"/><path d="M140 408h84v66q0 22-22 22h-40q-22 0-22-22z" fill="var(--knit)"/><path d="M140 408h84v14h-84z" fill="var(--sheet)"/><path d="M130 456c12-12 32-12 42 0l8 22c-8 16-32 20-48 8z" fill="var(--skin)"/>
`;

const svg = (w, h, inside) => `<svg viewBox="0 0 ${w} ${h}" aria-hidden="true">${inside}</svg>`;
const RUTH = svg(400, 560, `<g class="asleep">${RUTH_ASLEEP}</g><g class="awake">${RUTH_AWAKE}</g><g class="up">${alcove}${RUTH_UP}</g>`);
// The same room three times: dark, half lit, lit. The light is a circle cut out of the last two.
for (const layer of document.querySelectorAll(".layer")) layer.innerHTML = `<div class="joan">${svg(760, 640, JOAN)}</div><div class="ruths">${RUTH}</div>`;
for (const [id, picture] of [["ruth-near", RUTH], ["sun", svg(400, 560, RUTH_UP)]]) {
  const spot = document.getElementById(id);
  if (spot) spot.innerHTML = picture;
}
