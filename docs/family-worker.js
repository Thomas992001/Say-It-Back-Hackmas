"use strict";
// All state belongs to this worker. Messages are JSON data for a fixed Python entry point.
async function loadFamily() {
  const base = new URL("runtime/", self.location.href).href;
  importScripts(base + "pyodide.js");
  const [py, core, source] = await Promise.all([
    loadPyodide({indexURL:base, fullStdLib:false}), fetch("core.zip?v=18"), fetch("family.py")
  ]);
  if (!core.ok || !source.ok) throw Error();
  py.unpackArchive(new Uint8Array(await core.arrayBuffer()), "zip");
  py.runPython(await source.text());
  return py.globals.get("handle_json");
}
const ready = loadFamily();
ready.then(run => postMessage(JSON.parse(run('{"op":"open"}'))), () => postMessage({failed:true}));
onmessage = async e => {
  try {
    const run = await ready;
    postMessage(JSON.parse(run(JSON.stringify(e.data))));
  } catch {
    postMessage({failed:true});
  }
};
