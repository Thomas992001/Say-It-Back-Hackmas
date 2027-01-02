"use strict";
// people.js draws the bedroom from the app. In this story the bedside drawer stands open, and it is empty.
const DRAWER = `<path d="M34 496h224v66H34z" fill="var(--ink)"/><path d="M34 550h224v12H34z" fill="var(--wood2)"/><path d="M10 560h272v62H10z" fill="var(--wood)"/><path d="M112 584h68a7 7 0 0 1 0 14h-68a7 7 0 0 1 0-14z" fill="var(--gold)"/>`;
for (const room of document.querySelectorAll(".layer .joan svg")) room.insertAdjacentHTML("beforeend", DRAWER);
