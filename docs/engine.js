"use strict";
async function readFile(url, binary) {
  const res = await fetch(url);
  if (!res.ok) throw new Error("Missing file");
  return binary ? res.arrayBuffer() : res.text();
}
async function setup() {
  const base = new URL("./runtime/", self.location.href).href;
  importScripts(base + "pyodide.js");
  const [py, core, adapter] = await Promise.all([
    loadPyodide({indexURL:base,fullStdLib:false}),
    readFile("core.zip?v=18",true), readFile("rehearse.py?v=20",false)
  ]);
  py.unpackArchive(new Uint8Array(core), "zip");
  py.runPython(adapter);
  return py.globals.get("answer_json");
}
const ready = setup();
ready.then(()=>postMessage({ready:true}),()=>postMessage({error:true}));
self.onmessage = async event => {
  try {
    const answer = await ready;
    // The Python function receives a JSON value, never executable source.
    self.postMessage({result:JSON.parse(answer(JSON.stringify(event.data)))});
  } catch { self.postMessage({error:true}); }
};
