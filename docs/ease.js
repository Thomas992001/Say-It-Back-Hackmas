"use strict";
// How big, how bright, how slow. Kept in this browser only, and set before the page is drawn.
const EASE = { text: "normal", colours: "soft", voice: "on", wait: "short", movement: "on" };
if (window.matchMedia("(prefers-contrast: more)").matches) EASE.colours = "strong";
if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) EASE.movement = "off";
try { Object.assign(EASE, JSON.parse(localStorage.getItem("ease") || "{}")); } catch (e) { /* a private window: nothing is kept */ }
const wear = () => { for (const [name, value] of Object.entries(EASE)) document.documentElement.dataset[name] = value; };
wear();
document.addEventListener("DOMContentLoaded", () => {
  for (const [name, value] of Object.entries(EASE)) {
    const choice = document.querySelector(`#ease input[name="${name}"][value="${value}"]`);
    if (choice) choice.checked = true;
  }
  document.getElementById("ease").addEventListener("change", (e) => {
    EASE[e.target.name] = e.target.value;
    wear();
    try { localStorage.setItem("ease", JSON.stringify(EASE)); } catch (err) { /* it still counts until the page is closed */ }
    document.dispatchEvent(new CustomEvent("eased", { detail: e.target.name }));
  });
});
