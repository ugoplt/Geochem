// Python (Pyodide) in its own thread, so that the page never freezes. The table stays here.
const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/";

const PYTHON = `
import json, sys
sys.path.insert(0, "web")
import dilution
import studio

current = None

def open_table(example, files):
    global current
    current = studio.Studio.example(example) if example else \\
        studio.Studio.read_together([(f.name, f.data.to_bytes()) for f in files])
    return json.dumps(current.describe())

def change_sheet(sheet):
    global current
    current = current.on_sheet(sheet)
    return json.dumps(current.describe())

def update(settings):
    return json.dumps(current.describe(json.loads(settings)))

def draw(name, settings, fmt, dpi):
    return current.draw(name, json.loads(settings), fmt, dpi)

def show(name, settings, dpi):
    png, places = current.show(name, json.loads(settings), dpi)
    return png, json.dumps(places)

def caption(name, settings, language):
    return json.dumps(current.caption(name, json.loads(settings), language))


def read_as(changes, settings):
    global current
    current, settings = current.read_as(json.loads(changes), json.loads(settings))
    return json.dumps(current.describe(settings))

def laser():
    return json.dumps(current.laser())

def reduce(how):
    global current
    current = current.reduced(json.loads(how)) if how else current.signal or current
    return json.dumps(current.describe())

def solution():
    return json.dumps(current.solution())

def dilute(how):
    global current
    current = current.diluted(json.loads(how) if how else None)
    return json.dumps(current.describe())

def spiking(alone):
    return json.dumps(dilution.spiking(current.dataset.df if current and not alone else None))

def spiked(how):
    return json.dumps(dilution.spiked(json.loads(how)))

def calibrated(how):
    return json.dumps(dilution.calibrated(json.loads(how)))

def doubling(alone):
    return json.dumps(dilution.doubling(current.dataset.df if current and not alone else None))

def doubled(how):
    return json.dumps(dilution.doubled(json.loads(how)))

def spike_pairs(element):
    return json.dumps(dilution.pairs(element))

def sample(row, settings):
    return json.dumps(current.sample(row, json.loads(settings)))

def accuracy(settings):
    return json.dumps(current.accuracy(json.loads(settings)))

def calculated(settings):
    return json.dumps({"rows": current.calculated(json.loads(settings)), "file": current.calculated_file(json.loads(settings))})

def summary(settings):
    return json.dumps({"rows": current.summary(json.loads(settings)), "file": current.summary_file(json.loads(settings))})

def classes(settings, kind):
    return json.dumps(current.classes(json.loads(settings), kind or None))

def review(settings, kind):
    return json.dumps(current.review(json.loads(settings), kind or None))

def near(row, settings):
    return json.dumps(current.near(row, json.loads(settings)))

def formulas(settings):
    return json.dumps(current.formulas(json.loads(settings)))

def durations(settings):
    return json.dumps(current.durations(json.loads(settings)))

def balance_form(settings):
    return json.dumps(current.balance_form(json.loads(settings)))

def balance(settings, parent, daughter, minerals):
    return json.dumps(current.balance(json.loads(settings), parent, daughter, json.loads(minerals)))

def best_balances(settings, parent, daughter):
    return json.dumps(current.best_balances(json.loads(settings), parent, daughter))

def sample_calculated(row, settings):
    return json.dumps(current.sample_calculated(row, json.loads(settings)))

def formula(text, settings):
    return json.dumps(current.formula(text, json.loads(settings)))

def plate(settings, fmt, dpi):
    data, said = current.plate(json.loads(settings), fmt, dpi)
    return data, json.dumps(said)

def archive(settings, progress):
    return current.archive(json.loads(settings), progress)

symbols, rocks, options = studio.symbols, studio.rocks, json.dumps(studio.OPTIONS)
`;

let py;
const call = name => py.globals.get(name);
const step = (text, share) => postMessage({ step: text, share });
const bytes = proxy => { const array = proxy.toJs(); proxy.destroy(); return array; };

// What Python made of the libraries and of the tool, kept in the browser for the next visit: it takes seconds to make.
// Never a table. For this Python and this version of the tool only
const KEPT = "geochem-python";
let kept = null;                                               // its name there, null when it is there already
async function recall(app) {
  try {
    const sum = new Uint8Array(await crypto.subtle.digest("SHA-256", app));
    const name = `/python?${encodeURIComponent(PYODIDE)}&${[...sum].map(b => b.toString(16).padStart(2, "0")).join("")}`;
    const found = await (await caches.open(KEPT)).match(name);
    if (found) py.unpackArchive(await found.arrayBuffer(), "tar", { extractDir: "/" });
    else kept = name;
  } catch { /* a private window: made again each time */ }
}
async function keep() {
  if (!kept) return;
  const name = kept;
  kept = null;
  try {
    const data = bytes(py.runPython("from compiled import compiled; compiled()"));
    await caches.delete(KEPT);                                 // that of the version before
    await (await caches.open(KEPT)).put(name, new Response(data));
  } catch { /* no room, or not allowed */ }
}

async function start() {
  step("Chargement de Python", 0.1);
  // all at once: the libraries come down while Python starts
  const files = fetch("app.tar.gz").then(r => { if (!r.ok) throw Error(r.status); return r.arrayBuffer(); });
  files.catch(() => {});                                       // told below, once Python is there
  const { loadPyodide } = await import(PYODIDE + "pyodide.mjs");
  py = await loadPyodide({ indexURL: PYODIDE, packages: ["pandas", "matplotlib"] });
  step("Chargement des bibliothèques", 0.6);
  const app = await files;
  py.unpackArchive(app, "gztar");
  step("Préparation des diagrammes", 0.8);
  await recall(app);
  if (kept) py.runPython("import sys; sys.dont_write_bytecode = False");
  py.runPython(PYTHON);
  if (self.location.search === "?en") py.runPython('studio.LANGUAGE = "en"');
  postMessage({ ready: JSON.parse(call("options")) });
}
const started = start();
started.catch(() => postMessage({ failed: true }));

// Fetched the first time they are needed
const loaded = new Set();
async function need(name, load) {
  if (loaded.has(name)) return;
  await load();
  loaded.add(name);
}
/** What it is, whatever its name: "PK" of .xlsx, or the first bytes of the old .xls. */
const isWorkbook = data => {
  const [a, b] = new Uint8Array((data ?? new ArrayBuffer(0)).slice(0, 2));
  return a === 0x50 && b === 0x4b || a === 0xd0 && b === 0xcf;
};
const scipy = () => need("scipy", () => py.loadPackage("scipy", { messageCallback() {} }));
const scipyFor = name => /^(Dendrogramme|Ar-Ar|Al-Mg|Isochrone|Concordia|Spectre d'âges|Âge moyen|Durée)/.test(name) && scipy();

const rocks = () => need("published", async () => {
  const found = await fetch("published.npz");
  if (!found.ok) throw Error("Les roches publiées n’ont pas pu être chargées");
  py.FS.writeFile("geochem/published.npz", new Uint8Array(await found.arrayBuffer()));
});
/** What a figure asks for beyond the tool: scipy, the published rocks. */
async function partsFor(names, settings) {
  for (const name of names) await scipyFor(name);
  if (JSON.parse(settings).published) await rocks();
}

const actions = {
  // name and data: a work kept before several files could be opened
  async open({ example, name, data, files = [{ name, data }] }) {
    if (files.some(f => isWorkbook(f.data))) await need("excel", async () => {
      await py.loadPackage(["micropip", "python-calamine"], { messageCallback() {} });
      await py.pyimport("micropip").install("openpyxl");
    });
    return JSON.parse(call("open_table")(example, files));
  },
  sheet: ({ sheet }) => JSON.parse(call("change_sheet")(sheet)),
  update: ({ settings }) => JSON.parse(call("update")(settings)),
  async draw({ name, settings, fmt, dpi }) {
    await partsFor([name], settings);
    return bytes(call("draw")(name, settings, fmt, dpi));
  },
  async show({ name, settings, dpi }) {
    await partsFor([name], settings);
    const found = call("show")(name, settings, dpi);
    const answer = { png: bytes(found.get(0)), places: JSON.parse(found.get(1)) };
    found.destroy();
    if (kept) setTimeout(keep, 2000);
    return answer;
  },
  async caption({ name, settings, language }) {
    await partsFor([name], settings);
    return JSON.parse(call("caption")(name, settings, language));
  },
  async plate({ settings, fmt, dpi }) {
    await partsFor(JSON.parse(settings).plate_figures, settings);
    const found = call("plate")(settings, fmt, dpi);
    const answer = { file: bytes(found.get(0)), said: JSON.parse(found.get(1)) };
    found.destroy();
    return answer;
  },
  laser: () => JSON.parse(call("laser")()),
  reduce: ({ how }) => JSON.parse(call("reduce")(how ? JSON.stringify(how) : "")),
  solution: () => JSON.parse(call("solution")()),
  dilute: ({ how }) => JSON.parse(call("dilute")(how ? JSON.stringify(how) : "")),
  spiking: ({ alone }) => JSON.parse(call("spiking")(!!alone)),
  spiked: ({ how }) => JSON.parse(call("spiked")(JSON.stringify(how))),
  calibrated: ({ how }) => JSON.parse(call("calibrated")(JSON.stringify(how))),
  doubling: ({ alone }) => JSON.parse(call("doubling")(!!alone)),
  doubled: ({ how }) => JSON.parse(call("doubled")(JSON.stringify(how))),
  spike_pairs: ({ element }) => JSON.parse(call("spike_pairs")(element)),
  read_as: ({ changes, settings }) => JSON.parse(call("read_as")(changes, settings)),
  formula: ({ text, settings }) => JSON.parse(call("formula")(text, settings)),
  calculated: ({ settings }) => JSON.parse(call("calculated")(settings)),
  summary: ({ settings }) => JSON.parse(call("summary")(settings)),
  classes: ({ settings, kind }) => JSON.parse(call("classes")(settings, kind ?? "")),
  async review({ settings, kind }) {
    await rocks();
    return JSON.parse(call("review")(settings, kind ?? ""));
  },
  async near({ row, settings }) {
    await rocks();
    return JSON.parse(call("near")(row, settings));
  },
  formulas: ({ settings }) => JSON.parse(call("formulas")(settings)),
  async durations({ settings }) {
    await scipy();
    return JSON.parse(call("durations")(settings));
  },
  balance_form: ({ settings }) => JSON.parse(call("balance_form")(settings)),
  balance: ({ settings, parent, daughter, minerals }) => JSON.parse(call("balance")(settings, parent, daughter, JSON.stringify(minerals))),
  best_balances: ({ settings, parent, daughter }) => JSON.parse(call("best_balances")(settings, parent, daughter)),
  sample_calculated: ({ row, settings }) => JSON.parse(call("sample_calculated")(row, settings)),
  accuracy: ({ settings }) => JSON.parse(call("accuracy")(settings)),
  sample: ({ row, settings }) => JSON.parse(call("sample")(row, settings)),
  async archive({ settings }) {
    await scipy();
    await partsFor([], settings);
    return bytes(call("archive")(settings, (done, total) => postMessage({ done, total })));
  },
  symbols: () => bytes(call("symbols")()),
  rocks: () => bytes(call("rocks")()),
};

// One request at a time, in order
let queue = started.catch(() => {});
onmessage = ({ data: { id, action, ...args } }) => {
  queue = queue.then(async () => {
    try {
      postMessage({ id, result: await actions[action](args) });
    } catch (e) {
      const line = String(e.message).trim().split("\n").pop();
      postMessage({ id, error: line.replace(/^ValueError: /, "") });
    }
  });
};
