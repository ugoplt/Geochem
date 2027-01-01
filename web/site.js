import * as work from "./work.js";
import { SHOWN } from "./exemples.js";
import { keepEnglish, translator } from "./english.js";

// ── Language ─────────────────────────────────────────────────────────────────

// The page is written in French, and index.html has already chosen. The texts in English only come when they are asked for.
let english = document.documentElement.lang === "en", tr = text => text;
if (english) try {
  tr = translator(await fetch("english.json").then(r => { if (!r.ok) throw Error(r.status); return r.json(); }));
  keepEnglish(document.documentElement, tr);
} catch {
  english = false;
  document.documentElement.lang = "fr";
}
document.documentElement.classList.add("ready");
/** The name of an example is a text of the page, that of a file is not. */
const labelOf = table => table.request.example ? tr(table.label) : table.label;
/** A number as it is written, with the comma of French. */
const decimal = v => english ? String(v) : String(v).replace(".", ",");

const $ = selector => document.querySelector(selector);
const $$ = selector => [...document.querySelectorAll(selector)];

/** An element. Texts go in as text: names come from the visitor's file. */
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key in node && key !== "list") node[key] = value;
    else node.setAttribute(key, value);
  }
  // no line may start with the ":" or the "%" of a French sentence
  if (english && props.translate !== false && tag !== "textarea") children = children.map(c => typeof c === "string" ? tr(c) : c);
  const glue = c => typeof c === "string" && /^(P|LI)$/.test(node.tagName) ? c.replace(/ ([:%»])/g, "\u00a0$1") : c;
  node.append(...children.filter(c => c != null).map(glue).map(c => tag === "option" ? c : raised(c)));
  return node;
}

/** ²⁰⁶Pb with real superscripts: few fonts have all these digits, and two of them would mix. */
function raised(text) {
  if (typeof text !== "string" || !/[⁰¹²³⁴⁵⁶⁷⁸⁹]{2}/.test(text)) return text;
  const whole = document.createElement("bdi");
  whole.append(...text.split(/([⁰¹²³⁴⁵⁶⁷⁸⁹]{2,})/).map((part, i) => i % 2
    ? Object.assign(document.createElement("sup"), { textContent: [...part].map(c => "⁰¹²³⁴⁵⁶⁷⁸⁹".indexOf(c)).join("") }) : part));
  return whole;
}

let toast;
function say(text) {
  $("#say").textContent = text;
  $("#say").hidden = false;
  clearTimeout(toast);
  toast = setTimeout(() => { $("#say").hidden = true; }, 5000);
}

function dialog(...content) {
  $("#info-body").replaceChildren(...content);
  if (!$("dialog[open]")) $("#info").showModal();
  $("#info").scrollTop = 0;
}
$("#info-close").onclick = () => $("#info").close();
// The other language is the same page read again: the table comes back as it was
$$("[data-language]").forEach(b => {
  [b.textContent, b.lang] = english ? ["Français", "fr"] : ["English", "en"];
  b.onclick = () => {
    try { localStorage.setItem("language", b.lang); } catch { location.search = `?lang=${b.lang}`; return; }
    if (location.search) history.replaceState(null, "", location.pathname + location.hash);
    location.reload();
  };
});
$$("[data-info]").forEach(b => { b.onclick = () => dialog($("#" + b.dataset.info).content.cloneNode(true)); });

const plural = (n, word) => `${n} ${word}${n > 1 ? "s" : ""}`;

// ── Python, in worker.js ─────────────────────────────────────────────────────

const python = new Worker(english ? "worker.js?en" : "worker.js", { type: "module" });
const waiting = new Map();
let options, lastId = 0, onProgress = () => {};
let stage = { text: "", share: 0 }, broken = false;

function ask(action, args = {}) {
  return new Promise((resolve, reject) => {
    waiting.set(++lastId, { resolve, reject });
    python.postMessage({ id: lastId, action, ...args });
  });
}

function startFailed() {
  broken = true;
  $("#busy").hidden = true;
  $("#idle").hidden = false;
  openError("L’outil n’a pas pu se charger. Vérifie la connexion, puis recharge la page.");
  $$("#choose, #try, #see").forEach(b => { b.disabled = true; });
}
python.onerror = startFailed;

python.onmessage = ({ data }) => {
  if (data.step) { stage = { text: data.step, share: data.share }; showStage(); }
  else if (data.ready) { options = data.ready; stage = null; showStage(); }
  else if (data.failed) startFailed();
  else if (data.total) onProgress(data.done, data.total);
  else {
    const { resolve, reject } = waiting.get(data.id);
    waiting.delete(data.id);
    if (data.error === undefined) resolve(data.result); else reject(Error(data.error));
  }
};

function showStage() {
  $("#busy-step").textContent = stage ? stage.text + "…" : "Lecture du tableau…";
  $("#busy-bar").value = stage ? stage.share : 0.95;
}

// ── Opening a table ──────────────────────────────────────────────────────────

let info, settings, current;
let table;                                        // {id, label, request}: what is open, to open it again

function openError(text, ...buttons) {
  $("#open-error").replaceChildren(...[text, ...buttons].filter(Boolean));
  $("#open-error").hidden = !text;
}

const EXAMPLES = {
  grand_canyon: "Roches du Grand Canyon (Cruz, 2025)",
  arizona: "Arizona, porphyres à cuivre (Lamont, 2024)",
  oman: "Ophiolite d’Oman (VanTongeren et al., 2021)",
  arizona_micas: "Isochrones Rb-Sr d’Arizona (Lamont, 2024)",
  anshan: "Zircons U-Pb d’Anshan, Chine (Wang et al., 2026)",
  caucasus: "Zircons détritiques du Grand Caucase (Vasey et al., 2023)",
  taurus: "Apatites du porphyre de Taurus, Alaska (Kelley et al., 2022)",
  matan: "Minéraux des volcans de Matan, Arabie (Stelten & Downs, 2022)",
  misti: "Cristaux et verres du Misti, Pérou (Takach et al., 2024)",
  kilauea: "Olivines zonées du Kīlauea, Hawaï (Lynn & DeSmither, 2023)",
  butte: "Micas de Butte datés par paliers, Montana (Lund et al., 2018)",
  zircons: "Zircons d’Alaska (Kreiner & Vazquez, 2022)",
  svalbard: "Schistes noirs du Spitzberg (Blattmann et al., 2024)",
  stockholm: "Carottes de sédiments (Paul et al., 2024)",
  yucatan: "Eaux souterraines du Yucatán (Narvaez-Montoya et al., 2025)",
};
let opening = false;

/** kept: the state of an earlier work on this table, to take it up again; diagram: the one to show first */
async function open(request, label, kept, diagram = kept?.diagram) {
  if (opening || broken) return;
  opening = true;
  openError();
  $("#busy-title").textContent = label;
  $("#idle").hidden = true;
  $("#busy").hidden = false;
  $("#resume").hidden = true;
  $("#see").disabled = true;
  showStage();
  try {
    info = await ask("open", request);
    table = { id: kept?.id ?? crypto.randomUUID(), label, request };
    if (kept) await restore(kept);
    settings = info.settings;
    const read = info.columns.some(c => c.name || c.beside), columns = el("button", { className: "link", onclick: showReading }, "Indiquer ce que sont les colonnes");
    if (info.first && (read || kept || info.first === SIGNAL)) showTool(options.renamed[diagram] || diagram);
    else if (info.first) openError("Aucune colonne reconnue. ", columns, " ou ",
      el("button", { className: "link", onclick: () => showTool(info.first) }, "tracer deux colonnes au choix"));
    else openError(read ? "Ce tableau est lu, mais aucun diagramme n’est possible : "
      + "il faut au moins deux éléments ou oxydes, avec des valeurs. " : "Aucune colonne reconnue. ", columns);
  } catch (e) {
    openError(e.message);
  } finally {
    opening = false;
    $("#busy").hidden = true;
    $("#idle").hidden = false;
    $("#see").disabled = broken;
    $("#file").value = "";
    if ($("#tool").hidden) {
      if (location.hash) history.replaceState(null, "", location.pathname);
      offerResume();
    }
  }
}

async function restore({ sheet, changes, settings, reduction, dilution }) {
  try {
    if (sheet && sheet !== info.sheet) info = await ask("sheet", { sheet });
    if (reduction) info = await ask("reduce", { how: reduction });
    if (dilution) {                              // the columns that were corrected in the solutions come first
      if (Object.keys(dilution.before).length) info = await ask("read_as", { changes: JSON.stringify(dilution.before), settings: "{}" });
      info = await ask("dilute", { how: dilution.how });
    }
    // the chosen points are already numbered for the corrected table
    if (Object.keys(changes).length) info = await ask("read_as", { changes: JSON.stringify(changes), settings: "{}" });
    info = await ask("update", { settings: JSON.stringify(settings) });
  } catch {
    say("Le tableau est rouvert, mais tous tes changements n’ont pas pu être repris.");
  }
}

function keepWork() {
  work.keep(table, { sheet: info.sheet, changes: corrections(), settings, diagram: current, reduction: info.laser?.reduced,
    dilution: info.solution?.done && { how: info.solution.done, before: info.solution.before } });
}

/** Offers the last table on the first page. */
async function offerResume() {
  const last = await work.last();
  $("#resume").hidden = !last || opening;
  if (!last) return;
  $("#resume div").replaceChildren(
    el("button", { className: "plain", onclick: async () => {
      const kept = await work.read(last.id);
      if (kept) open(kept.table.request, kept.table.label, kept.state); else offerResume();
    } }, `Reprendre ${last.label}`),
    el("button", { className: "link", onclick: async () => {
      await work.forget();
      $("#resume").hidden = true;
      say("Tableau et réglages effacés de ce navigateur.");
    } }, "Oublier"));
}

/** Several files, as those of an instrument, are one table. */
async function openFiles(chosen) {
  const files = [...chosen].sort((a, b) => a.name.localeCompare(b.name, "fr", { numeric: true }));
  if (!files.length) return;
  const other = files.find(f => !/\.(csv|xls[xm]?|ods|txt|tsv|dat|asc|prn|html?|xml)$/i.test(f.name));
  if (other) {
    openError(`« ${other.name} » n’est pas un tableau : il faut un fichier CSV, Excel, LibreOffice ou texte.`);
    return;
  }
  const read = await Promise.all(files.map(async f => ({ name: f.name, data: await f.arrayBuffer() })));
  open({ files: read }, files.length > 1 ? `${files.length} fichiers : ${files.slice(0, 4).map(f => f.name).join(", ")}${files.length > 4 ? "…" : ""}` : files[0].name);
}

// The first page: each example at a glance, a few lines of its table and the figure they give
let example;
function showExample(id) {
  example = SHOWN.find(e => e.id === id);
  const { title, diagram, columns, read, rows, lines, width } = example;
  const first = columns.length - read;
  $("#shot").src = `vues/${id}.svg`;
  $("#shot").alt = `${title} : figure « ${diagram} », tracée par l’outil`;
  $("#raw-size").textContent = `${EXAMPLES[id]} : ${lines} lignes, ${width} colonnes`;
  $("#raw").replaceChildren(
    el("tr", {}, el("td"), ...columns.map((c, i) => el("th", { className: i < first ? "" : "read", translate: false }, c))),
    ...rows.map(row => el("tr", {}, ...row.map((v, i) => el("td", { className: i <= first ? "" : "read", translate: false }, `${v}`)))));
  $$("#shown button").forEach(b => b.setAttribute("aria-pressed", b.dataset.show === id));
}
$("#shown").replaceChildren(...SHOWN.map(({ id, title }) => {
  const button = el("button", { onclick: () => showExample(id) }, title);
  button.dataset.show = id;
  return button;
}));
showExample(SHOWN[0].id);
$("#try").onclick = $("#see").onclick = () => {
  $(".go").scrollIntoView({ block: "nearest" });
  open({ example: example.id }, EXAMPLES[example.id], undefined, example.diagram);
};
$("#file").onchange = e => openFiles(e.target.files);

// The files dropped anywhere are opened, also over another table
addEventListener("dragover", e => { e.preventDefault(); document.body.classList.add("over"); });
addEventListener("dragleave", e => { if (!e.relatedTarget) document.body.classList.remove("over"); });
addEventListener("drop", e => {
  e.preventDefault();
  document.body.classList.remove("over");
  const files = [...e.dataTransfer.files];
  if (!files.length) return;
  if (!$("#tool").hidden) showHome();
  openFiles(files);
});

function showHome() {
  document.title = "GeoChem";
  $("#tool").hidden = true;
  $("#home").hidden = false;
  if (location.hash) history.back();
  offerResume();
}
$("#back").onclick = showHome;
// The Back and Forward buttons of the browser
addEventListener("popstate", () => {
  const tool = location.hash === "#outil" && info?.first;
  $("#tool").hidden = !tool;
  $("#home").hidden = Boolean(tool);
  document.title = tool ? `${labelOf(table)} · GeoChem` : "GeoChem";
  if (!tool) offerResume();
});

function showTool(diagram) {
  current = info.diagrams.some(d => d.name === diagram && !d.why) ? diagram : info.first;
  past = [];
  future = [];
  picked = [];
  places = null;
  shown.name = null;                              // whole figure again
  $("#home").hidden = true;
  $("#tool").hidden = false;
  if (location.hash !== "#outil") history.pushState(null, "", "#outil");
  scrollTo(0, 0);
  $("#file-name").textContent = labelOf(table);
  document.title = `${labelOf(table)} · GeoChem`;
  showSheets();
  showNotes();
  buildPanel();
  refresh();
}

// Another sheet of the workbook is another table, with its own diagrams and settings
function showSheets() {
  $("#sheet").hidden = info.sheets.length < 2;
  $("#sheet select").replaceChildren(
    ...info.together.length ? [el("option", { value: "*" }, info.together.length === info.sheets.length
      ? `Les ${info.sheets.length} ensemble` : `${info.together.length} ensemble`)] : [], ...info.sheets.map(s => el("option", { value: s, translate: false }, s)));
  $("#sheet select").value = info.sheet;
}
$("#sheet select").onchange = async e => {
  const select = e.target;
  select.disabled = true;
  try {
    info = await ask("sheet", { sheet: select.value });
    settings = info.settings;
    showTool();
  } catch (error) {
    say(error.message);
    select.value = info.sheet;
  } finally {
    select.disabled = false;
  }
};

function showNotes() {
  laserBar();
  const known = info.columns.filter(c => c.name || c.beside).length, all = info.columns.length;
  const isotopes = info.isotopes.length;
  $("#file-summary").textContent = isotopes ? `${plural(info.rows, "mesure")}, ${plural(isotopes, "isotope")}` : `${plural(info.rows, "analyse")}, `
    + `${known} colonne${known > 1 ? "s reconnues" : " reconnue"}${known === all ? "" : ` sur ${all}`}`;
  $("#analyses-open").hidden = !info.analyses.length;
  $("#file-summary").title = "Voir ou corriger la lecture des colonnes";
  $("#file-summary").onclick = showReading;
  const notes = askUnit() ? info.notes.filter(n => !n.startsWith("Colonnes sans unité, laissées de côté")) : info.notes;
  $("#notes").hidden = !notes.length;
  $("#notes").replaceChildren(
    el("span", {}, notes.length > 1 ? `À la lecture : ${notes[0]} (et ${plural(notes.length - 1, "autre")})` : `À la lecture : ${notes[0]}`),
    el("button", { className: "link", onclick: showReading }, "Voir"),
    el("button", { className: "link", onclick: () => { $("#notes").hidden = true; } }, "Masquer"));
}

/** The signal of a laser gives concentrations, which are another table: from one to the other. */
function laserBar() {
  const box = $("#laser"), laser = info.laser, solution = info.solution;
  box.hidden = !laser && !solution?.offered;
  if (box.hidden) return;
  const link = (text, onclick) => el("button", { className: "link", onclick }, text);
  if (!laser) {
    box.replaceChildren(...!solution.done
      ? [el("span", {}, "Ces teneurs sont-elles celles des solutions ? "), el("button", { className: "main", onclick: showSolution }, "Calculer celles des roches")]
      : [el("span", {}, "Teneurs calculées depuis les solutions :"), link("Télécharger le tableau", async () => save((await ask("solution")).file, `${tr("teneurs_roches")}.csv`)),
        link("Revoir le calcul", showSolution), link("Revoir les solutions", async e => {
          e.currentTarget.disabled = true;
          await toTable(null, "dilute");
        })]);
    return;
  }
  box.replaceChildren(...laser.signal
    ? [el("span", {}, "Signal brut du laser, en coups par seconde. "), el("button", { className: "main", onclick: showLaser }, "Calculer les teneurs")]
    : [el("span", {}, "Teneurs du laser :"), link("Télécharger le tableau", async () => save((await ask("laser")).file, `${tr("teneurs_laser")}.csv`)), link("Revoir le calcul", showLaser), link("Revoir le signal", async e => {
      e.currentTarget.disabled = true;
      await toTable(null);
    })]);
}

/** how: the choices for the concentrations; null: the signal again */
async function toTable(how, by = "reduce") {
  info = await ask(by, { how });
  settings = info.settings;
  showTool();
}

const MINERALS_IN_LASER = { zircon: "Zircon", apatite: "Apatite", calcite: "Calcite", quartz: "Quartz", titanite: "Titanite", rutile: "Rutile",
  magnetite: "Magnétite", pyrite: "Pyrite", chalcopyrite: "Chalcopyrite" };
/** "name ; value" on each line. A tab or an equals sign does too. */
const pairsIn = (text, many = 1) => Object.fromEntries(text.split("\n").map(line => line.trim().split(/\s*[;\t=]\s*/)).filter(cells => cells.length > many && cells[0])
  .map(([name, ...cells]) => [name, many > 1 ? cells.slice(0, many).map(commaNumber) : commaNumber(cells[0])]));
const commaNumber = text => text === "" || text == null ? null : Number(String(text).replace(",", "."));

/** What is needed to go from counts to ppm: the glass, the internal standard, what the samples have of it. */
async function showLaser() {
  let can;
  try { can = await ask("laser"); } catch (e) { say(e.message); return; }
  const how = { drift: "line", ...can.first }, box = el("div", { className: "laser" });
  const wrong = el("p", { className: "error", role: "alert", hidden: true });
  const stem = name => name.replace(/[\s_.-]*\(?\d*\)?$/, "") || name;
  const count = key => can.runs.filter(r => r.material === key).length;
  const input = (key, props = {}) => el("input", { type: "text", inputMode: "decimal", value: how[key] == null ? "" : decimal(how[key]),
    oninput: e => { how[key] = commaNumber(e.currentTarget.value.trim()); }, ...props });
  const area = (key, many, placeholder) => el("textarea", { placeholder, value: Object.entries(how[key] ?? {}).map(([k, v]) => [k, v].flat().join(" ; ")).join("\n"),
    oninput: e => { how[key] = pairsIn(e.currentTarget.value, many); } });
  const draw = () => {
    if (!can.glasses.some(([, key]) => key === how.glass)) how.glass = can.glasses[0][1];
    const isotopes = can.internal[how.glass], whole = how.internal === "100";
    if (!whole && !isotopes.some(([i]) => i === how.internal)) how.internal = isotopes[0][0];
    const oxide = isotopes.find(([i]) => i === how.internal)?.[1];
    const minerals = Object.keys(MINERALS_IN_LASER).filter(m => can.contents[m][oxide]);
    const sameAs = m => how.content != null && Math.abs(can.contents[m][oxide] - how.content) < 0.05;
    const content = input("content", { oninput: e => { how.content = commaNumber(e.currentTarget.value.trim()); mineral.value = minerals.find(sameAs) ?? ""; } });
    const mineral = el("select", { onchange: () => {
      if (!mineral.value) return;
      how.content = Math.round(100 * can.contents[mineral.value][oxide]) / 100;
      content.value = decimal(how.content);
    } }, el("option", { value: "" }, "Autre : je donne la teneur"), ...minerals.map(m => el("option", { value: m }, MINERALS_IN_LASER[m])));
    mineral.value = minerals.find(sameAs) ?? "";
    const stems = [...new Set(can.runs.map(r => stem(r.name)))], mine = how.glass_runs ?? [];
    box.replaceChildren(...[
      field("Verre de référence", select(can.glasses.map(([name, key]) => [count(key) ? `${name} (${plural(count(key), "analyse")})` : name, key]), how.glass,
        v => { how.glass = v; how.glass_runs = []; draw(); }), { hint: "Passé dans la même séance que tes échantillons." }),
      count(how.glass) ? null : el("div", { className: "field wide" }, el("div", { className: "label" }, "Quelles analyses sont ce verre ?"),
        tags(stems, stems.filter(s => can.runs.some(r => stem(r.name) === s && mine.includes(r.name))), (s, on) => {
          const own = can.runs.filter(r => stem(r.name) === s).map(r => r.name), now = how.glass_runs ?? [];
          how.glass_runs = on ? [...now, ...own] : now.filter(n => !own.includes(n));
        }), el("p", {}, "Son nom n’est pas dans les fichiers.")),
      field("Étalon interne", select([...isotopes.map(([i, o]) => [i === o ? i : `${i} (${o})`, i]), ...can.whole ? [["Aucun : les oxydes font 100 %", "100"]] : []], how.internal,
        v => { how.internal = v; how.content = null; how.contents = {}; draw(); }), { hint: whole ? "Il faut tous les éléments majeurs dans le signal, et un échantillon sans eau." : "Un élément dont tu connais la teneur dans l’échantillon." }),
      whole ? null : field("Échantillons", mineral),
      whole ? null : field(`${oxide} des échantillons (%)`, content, { hint: "Les matériaux de référence gardent la leur." }),
      whole ? null : el("details", { className: "wide", open: Object.keys(how.contents ?? {}).length > 0 }, el("summary", {}, `Une teneur en ${oxide} pour chaque échantillon`),
        area("contents", 1, "GRT-1 ; 38,2\nGRT-2 ; 37,9"), el("p", { className: "note" }, "Un nom et une teneur par ligne. « GRT » vaut pour GRT-1, GRT-2…")),
      field("Dérive de la séance", select([["Droite, quand elle se voit", "line"], ["Interpolée entre deux verres", "between"], ["Aucune correction", "mean"]], how.drift, v => { how.drift = v; }),
        { hint: can.dated ? "D’après l’heure de chaque analyse." : "L’heure n’est pas dans les fichiers : l’ordre des noms est suivi." }),
      el("details", { className: "wide", open: Boolean(how.skip || how.keep || how.spikes || Object.keys(how.windows ?? {}).length) }, el("summary", {}, "Partie du signal à intégrer"), el("div", { className: "laser" },
        field("Secondes sautées au début", input("skip")), field("Secondes gardées ensuite", input("keep", { placeholder: "toutes" })),
        el("label", { className: "check wide" }, el("input", { type: "checkbox", checked: how.spikes ?? false, onchange: e => { how.spikes = e.currentTarget.checked; } }), " Écarter les pics isolés (inclusions, éclats)"),
        el("div", { className: "field wide" }, el("div", { className: "label" }, "Intervalle propre à une analyse, en secondes"), area("windows", 2, "GRT-1 ; 32 ; 48")))),
    ].filter(Boolean));
  };
  draw();
  const go = el("button", { className: "main", onclick: async () => {
    if (how.internal !== "100" && !(how.content > 0) && !Object.keys(how.contents ?? {}).length) {
      wrong.textContent = "Donne la teneur de l’étalon interne dans tes échantillons, ou choisis un minéral.";
      wrong.hidden = false;
      return;
    }
    go.disabled = true;
    wrong.hidden = true;
    try {
      await toTable(how);
      $("#info").close();
      say("Teneurs calculées. Toutes les figures s’en servent.");
    } catch (e) {
      wrong.textContent = `${e.message.replace(/\.$/, "")}.`;
      wrong.hidden = false;
      go.disabled = false;
    }
  } }, "Calculer");
  dialog(el("h2", {}, "Des coups par seconde aux ppm"),
    el("p", {}, "Le blanc de gaz est retiré, chaque isotope est rapporté à l’étalon interne, puis au verre de référence (",
      el("a", { href: "https://doi.org/10.1039/JA9961100899", target: "_blank", rel: "noopener" }, "Longerich et al., 1996"), "). Tes fichiers ne changent pas."),
    box, el("div", { className: "apply" }, wrong, go));
}

/** What is needed to go from the solutions to the rocks: the mass, the volume, the dilution, the blanks. */
async function showSolution() {
  let can;
  try { can = await ask("solution"); } catch (e) { say(e.message); return; }
  const how = { ...can.first, samples: { ...can.first.samples }, blanks: [...can.first.blanks ?? []] }, box = el("div", { className: "laser" });
  const wrong = el("p", { className: "error", role: "alert", hidden: true });
  const input = (key, props = {}) => el("input", { type: "text", inputMode: "decimal", value: how[key] == null ? "" : decimal(how[key]),
    oninput: e => { how[key] = commaNumber(e.currentTarget.value.trim()); }, ...props });
  const written = rows => Object.entries(rows).map(([name, cells]) => [name, ...cells.map(v => v == null ? "" : decimal(v))].join(" ; ").replace(/( ; )+$/, "")).join("\n");
  const others = can.names.filter(n => !can.blanks.includes(n));
  const chosen = (names) => tags(names, names.filter(n => how.blanks.includes(n)), (n, on) => { how.blanks = on ? [...how.blanks, n] : how.blanks.filter(b => b !== n); });
  const draw = () => {
    const water = how.kind === "water", table = el("textarea", { placeholder: water ? "PUITS-1 ; ; ; 10" : "GR-1 ; 0,1002 ; 50\nGR-2 ; 0,0987 ; 50 ; 10", value: written(how.samples), oninput: e => {
      how.samples = Object.fromEntries(e.currentTarget.value.split("\n").map(line => line.trim().split(/\s*[;\t]\s*/)).filter(cells => cells.length > 1 && cells[0])
        .map(([name, ...cells]) => [name, [0, 1, 2].map(k => commaNumber(cells[k]?.trim()))]));
    } });
    box.replaceChildren(...[
      field("Ce qui a été analysé", select([["Une roche ou un minéral mis en solution", "rock"], ["Une eau", "water"]], how.kind, v => { how.kind = v; draw(); })),
      water ? null : field("Masse dissoute (g)", input("mass", { placeholder: "0,1" })),
      water ? null : field("Volume de la solution (mL)", input("volume", { placeholder: "50" }), { hint: "Celui dans lequel cette masse a été reprise." }),
      field("Dilution avant la mesure", input("dilution"), { hint: "10 si la solution a été diluée 10 fois et que le logiciel ne l’a pas comptée. Sinon 1." }),
      can.dilution ? field(`Colonne « ${can.dilution.column} »`, select([["À préciser", null], ["Déjà comptée dans les teneurs", true], ["À multiplier", false]], how.applied, v => { how.applied = v; }),
        { hint: can.dilution.applied ? "MassHunter multiplie lui-même les teneurs par cette colonne." : "Sinon la dilution serait comptée deux fois, ou pas du tout." }) : null,
      el("details", { className: "wide", open: Object.keys(how.samples).length > 0 }, el("summary", {}, "Une masse, un volume ou une dilution propre à chaque échantillon"),
        table, el("p", { className: "note" }, "Nom ; masse ; volume ; dilution. Tu peux coller ces colonnes depuis un tableur. Une case vide prend la valeur du dessus.")),
      el("div", { className: "field wide" }, el("div", { className: "label" }, "Blancs à soustraire"),
        can.blanks.length ? chosen(can.blanks) : el("p", { className: "note" }, "Aucun nom de blanc dans ce fichier."),
        el("p", { className: "note" }, "Ceux qui ont suivi toute la chimie avec tes échantillons. À partir de trois, ils donnent aussi la limite de détection (3σ).")),
      others.length > 1 ? el("details", { className: "wide", open: others.some(n => how.blanks.includes(n)) }, el("summary", {}, "Le blanc porte un autre nom"), chosen(others)) : null,
    ].filter(Boolean));
  };
  draw();
  const go = el("button", { className: "main", onclick: async () => {
    go.disabled = true;
    wrong.hidden = true;
    try {
      await toTable(how, "dilute");
      $("#info").close();
      say("Teneurs calculées. Toutes les figures s’en servent.");
    } catch (e) {
      wrong.textContent = `${e.message.replace(/\.$/, "")}.`;
      wrong.hidden = false;
      go.disabled = false;
    }
  } }, "Calculer");
  dialog(el("h2", {}, "De la solution à la roche"),
    el("p", {}, "Teneur = (solution × dilution − blanc) × volume ÷ masse. Tes fichiers ne changent pas."),
    box, el("div", { className: "apply" }, wrong, go));
}

/** The columns of elements left aside because the file does not say their unit: one click gives it. True when it is asked. */
function askUnit() {
  const bare = info.columns.filter(c => c.bare && !c.name && !c.changed), box = $("#units");
  box.hidden = bare.length < 2;
  if (box.hidden) return false;
  const give = async unit => {
    const buttons = [...box.querySelectorAll("button")];
    buttons.forEach(b => { b.disabled = true; });
    try {
      const wanted = { ...corrections(), ...Object.fromEntries(bare.map(c => [c.raw, { name: c.bare, unit }])) }, first = info.first;
      info = await ask("read_as", { changes: JSON.stringify(wanted), settings: JSON.stringify(settings) });
      settings = info.settings;
      if (current === first) current = info.first;           // nobody chose the figure that was open
      afterReading();
      say(`${bare.length} colonnes lues en ${unit === "wt%" ? "%" : unit}. Pour y revenir, touche le nombre de colonnes reconnues, en haut.`);
    } catch (e) {
      say(e.message);
      buttons.forEach(b => { b.disabled = false; });
    }
  };
  box.replaceChildren(
    el("span", {}, `${bare.length} éléments n’ont pas d’unité dans ton fichier (${bare.slice(0, 4).map(c => c.raw).join(", ")}${bare.length > 4 ? "…" : ""}). Ils sont en :`),
    el("span", { className: "tags" }, ...[["ppm", "ppm"], ["ppb", "ppb"], ["%", "wt%"], ["mg/L", "mg/L"], ["µg/L", "µg/L"]].map(([label, unit]) =>
      el("button", { type: "button", onclick: () => give(unit) }, label)),
      el("button", { className: "link", onclick: showReading }, "Pas tous la même")));
  return true;
}

/** The columns read otherwise than automatically: {header: {name, unit}} */
const corrections = () => Object.fromEntries(info.columns.filter(c => c.changed)
  .map(c => [c.raw, { name: c.name, unit: options.units.includes(c.unit) ? c.unit : null }]));

/** How each column was read, and the means to correct it. */
function showReading() {
  const changes = new Map(Object.entries(corrections()));
  const wrong = el("p", { className: "error", role: "alert", hidden: true });
  const apply = async (wanted, button) => {
    button.disabled = true;
    wrong.hidden = true;
    try {
      info = await ask("read_as", { changes: JSON.stringify(Object.fromEntries(wanted)), settings: JSON.stringify(settings) });
      const opened = !$("#tool").hidden;
      settings = info.settings;
      $("#info").close();
      if (opened) afterReading(); else { openError(); showTool(); }
      say(wanted.size ? "Colonnes corrigées." : "Lecture automatique reprise.");
    } catch (e) {
      wrong.textContent = `${e.message.replace(/\.$/, "")}.`;
      wrong.hidden = false;
      button.disabled = false;
    }
  };
  const main = el("button", { className: "main", disabled: true, onclick: () => apply(changes, main) }, "Appliquer");

  const setters = new Map(), bare = info.columns.filter(c => c.bare);
  const row = c => {
    const unit = select([["Automatique", null], ...options.units.map(u => [u, u])], c.unit || null, v => edit({ unit: v }),
      { "aria-label": `Unité de ${c.raw}` });
    const edit = patch => {
      changes.set(c.raw, { name: name.value || null, unit: unit.hidden ? null : options.units[unit.selectedIndex - 1] ?? null, ...patch });
      main.disabled = false;
    };
    const measured = code => options.names.some(([family, names]) =>
      ["Majeurs", "Terres rares", "Traces"].includes(family) && names.some(([, n]) => n === code) && code !== "Total");
    const name = el("select", { "aria-label": `Lue comme, pour ${c.raw}`, onchange: () => {
      unit.selectedIndex = 0;                     // the unit of another name means nothing here
      unit.hidden = !measured(name.value);
      edit({});
    } }, el("option", { value: "" }, c.beside || "Pas lue"),
      ...options.names.map(([family, names]) => el("optgroup", { label: family },
        ...names.map(([label, code]) => el("option", { value: code }, label)))));
    name.value = c.name || "";
    unit.hidden = !measured(c.name);
    setters.set(c.raw, (element, u) => {
      name.value = element;
      unit.hidden = false;
      unit.selectedIndex = options.units.indexOf(u) + 1;
      edit({});
    });
    return el("tr", { className: c.changed ? "changed" : "" },
      el("td", {}, el("b", { translate: false }, c.raw), el("small", {}, c.examples.join(english ? "; " : " ; "))),
      el("td", {}, name, c.fills ? el("small", {}, `Comble les trous de « ${c.fills} ».`)
        : c.name && !c.used ? el("small", {}, "Pas utilisée : une autre colonne l’est à sa place.") : null),
      el("td", {}, unit));
  };
  const table = (title, columns) => columns.length ? [el("h3", {}, `${title} (${columns.length})`), el("table", { className: "reading" },
    el("thead", {}, el("tr", {}, ...["Colonne du fichier", "Lue comme", "Unité"].map(t => el("th", {}, t)))),
    el("tbody", {}, ...columns.map(row)))] : [];
  dialog(...[
    el("h2", {}, "Lecture du fichier"),
    info.notes.length ? el("ul", {}, ...info.notes.map(n => el("li", {}, n))) : null,
    el("p", {}, "Une colonne est mal lue ? Choisis ce qu’elle contient, et son unité. Ton fichier ne change pas. "
      + "Une colonne « Pas lue » peut quand même servir à colorer les points."),
    info.solution && !info.solution.done ? el("p", {}, "Ces teneurs sont celles des solutions mesurées, et non celles des roches ? ",
      el("button", { className: "link", onclick: showSolution }, "Calculer celles des roches")) : null,
    bare.length > 1 ? el("div", { className: "reading" }, field(`Donner une unité aux ${bare.length} colonnes qui n’en ont pas`,
      select([["Laisser comme elles sont lues", null], ...options.units.map(u => [u, u])], null,
        u => { if (u) for (const c of bare) setters.get(c.raw)(c.bare, u); }),
      { hint: `Pour toutes d’un coup : ${bare.slice(0, 8).map(c => c.raw).join(", ")}${bare.length > 8 ? "…" : ""}` })) : null,
    ...table("Pas reconnues", info.columns.filter(c => !c.name && !c.beside)),
    ...table("Reconnues", info.columns.filter(c => c.name || c.beside)),
    el("div", { className: "apply" }, wrong, main,
      info.columns.some(c => c.changed) ? el("button", { className: "link", onclick: e => apply(new Map(), e.currentTarget) },
        "Reprendre la lecture automatique") : null),
  ].filter(Boolean));
}

/** Same table, other columns: the diagram, the settings and the chosen points stay when they can. */
function afterReading() {
  if (info.diagrams.find(d => d.name === current).why) current = info.first;
  past = [];                                      // their rows and columns may no longer exist
  future = [];
  picked = [];
  adding = false;
  showNotes();
  buildPanel();
  refresh();
}

// ── List of diagrams ─────────────────────────────────────────────────────────

/** Of a figure: its theme, its section, what it is for, and what it is called in the articles. */
const called = key => { const [theme, section, name, usual] = options.figures[key]; return { theme, section, name, usual }; };
const figureName = key => called(key).name;

/** What is between brackets stays on one line. */
const whole = name => name.replace(/\([^)]*\)$/, inside => inside.replaceAll(" ", "\u00a0"));

/** [[theme, [[section, [diagram]]]]], always in the same order. */
function arranged(diagrams) {
  const known = new Map(diagrams.map(d => [d.name, d])), themes = new Map();
  for (const [key, [theme, section]] of Object.entries(options.figures)) {
    if (!known.has(key)) continue;
    if (!themes.has(theme)) themes.set(theme, new Map());
    const sections = themes.get(theme);
    sections.set(section, [...sections.get(section) ?? [], known.get(key)]);
  }
  return [...themes].map(([theme, sections]) => [theme, [...sections]]);
}
/** The same in a menu. */
const menuOf = diagrams => arranged(diagrams).flatMap(([theme, sections]) => sections.map(([section, list]) =>
  el("optgroup", { label: `${tr(theme)}, ${tr(section).toLowerCase()}` }, ...list.map(d => el("option", { value: d.name }, figureName(d.name))))));

let openTheme = null, openSection = null;               // null: that of the figure
const LONG = 12;                                        // figures of a theme, beyond which its sections open one by one
function showList() {
  const possible = info.diagrams.filter(d => !d.why), others = info.diagrams.filter(d => d.why);
  const wasOpen = $("#others")?.open && !$("#find").value, top = $("#list").scrollTop;
  // rebuilding would take the focus away while the arrow keys are used
  const key = JSON.stringify(info.diagrams);
  if ($("#list").dataset.key !== key) {
    $("#list").dataset.key = key;
    const rows = arranged(possible).map(([theme, sections]) => el("details", { className: "theme", "data-theme": theme },
      el("summary", { onclick: e => { e.preventDefault(); toggleTheme(theme); } }, el("span", {}, theme),
        el("small", {}, String(sections.reduce((n, [, list]) => n + list.length, 0)))),
      ...sections.map(([section, list]) => el("section", { "data-section": section },
        el("h3", {}, el("button", { type: "button", className: "fold", onclick: () => toggleSection(section) }, section)),
        ...list.map(({ name }) => el("button", { "data-name": name, onclick: () => choose(name) },
          el("span", {}, whole(tr(figureName(name)))), el("small", {}, called(name).usual)))))));
    if (others.length) rows.push(el("details", { id: "others", open: Boolean(wasOpen) },
      el("summary", {}, plural(others.length, "indisponible")),
      ...arranged(others).map(([theme, sections]) => el("section", {}, el("h3", {}, theme),
        el("ul", {}, ...sections.flatMap(([, list]) => list.map(d => el("li", { "data-name": d.name }, el("b", {}, figureName(d.name)), el("small", {}, called(d.name).usual), d.why))))))));
    $("#figures").replaceChildren(...rows);
    filterList();
    $("#list").scrollTop = top;
    $("#pick-select").replaceChildren(...menuOf(possible));
  }
  $("#pick-select").value = current;
  $("#all").textContent = `Tout télécharger (${possible.length})`;
  markCurrent();
}

/** One theme open at a time: the list stays short. */
function toggleTheme(theme) {
  openTheme = (openTheme ?? called(current).theme) === theme ? "" : theme;
  openSection = null;
  openThemes();
}
function toggleSection(section) {
  const box = $$("#figures section").find(s => s.dataset.section === section);
  openSection = box.classList.contains("folded") ? section : "";
  openThemes();
  box.scrollIntoView({ block: "nearest" });
}
function openThemes() {
  if ($("#find").value.trim()) return;                  // the search opens what it finds
  const { theme, section } = called(current);
  for (const d of $$("#figures .theme")) {
    d.open = d.dataset.theme === (openTheme ?? theme);
    const long = d.querySelectorAll("[data-name]").length > LONG, sections = [...d.querySelectorAll("section")];
    const shown = openSection ?? (d.dataset.theme === theme ? section : sections[0].dataset.section);
    for (const s of sections) {
      const folded = long && s.dataset.section !== shown, fold = s.querySelector(".fold");
      s.classList.toggle("long", long);
      s.classList.toggle("folded", folded);
      fold.disabled = !long;
      fold.ariaExpanded = long ? String(!folded) : null;
    }
  }
}

const bare = text => text.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
// what one may type for a figure whose name does not say it
const ALSO = [[/^Terres rares/, "ree"], [/^Spider/, "multi-elements araignee"], [/^Contexte des granites/, "pearce tectonique"], [/^TAS/, "classification total alkali silica"],
  [/^Piper/, "eau"], [/feldspaths/, "plagioclase albite anorthite orthose"], [/pyroxènes/, "augite diopside enstatite pigeonite quadrilatere"], [/pinelles/, "chromite magnetite"], [/^A-CN-K|A-CN-K/, "weathering nesbitt"], [/zircon/, "u-pb"], [/^Deux axes|^Triangle/, "x y ratio rapport ternaire formule"], [/^Contexte des basaltes/, "shervais tectonique"],
  [/^Altération hydro/, "large box plot vms"], [/^Indice de Shand/, "a/cnk aluminosite"], [/^Biplot|ACP|PCA/, "acp pca"]];

function filterList() {
  const words = bare($("#find").value).split(/\s+/).filter(Boolean);
  const fits = key => {
    const text = bare([key, tr(key), ...options.figures[key].flatMap(t => [t, tr(t)]),
      ...ALSO.filter(([re]) => re.test(key)).map(([, more]) => more)].join(" "));
    return words.every(w => text.includes(w));
  };
  const pass = box => {
    let found = 0;
    for (const section of box.querySelectorAll("section")) {
      let here = 0;
      for (const item of section.querySelectorAll("[data-name]")) {
        item.hidden = !fits(item.dataset.name);
        here += !item.hidden;
      }
      section.hidden = !here;
      if (words.length) section.classList.remove("folded", "long");
      found += here;
    }
    box.hidden = !found;
    if (box.matches(".theme")) box.querySelector("summary small").textContent = found;
    return found > 0;
  };
  const some = [...$$("#figures .theme")].map(box => { const found = pass(box); if (words.length) box.open = found; return found; }).some(Boolean);
  const others = $("#others"), more = others ? pass(others) : false;
  if (others && words.length) others.open = more && !some;
  if (!words.length) openThemes();
  $("#none").hidden = some || more;
}
$("#find").oninput = filterList;
$("#find").onkeydown = e => {
  if (e.key === "Escape" && $("#find").value) { $("#find").value = ""; filterList(); e.stopPropagation(); }
  if (e.key === "Enter") $("#figures .theme button[data-name]:not([hidden])")?.click();
};

function markCurrent() {
  openThemes();
  $("#pick-usual").textContent = tr(called(current).usual);
  for (const b of $$("#list button[data-name]")) {
    b.setAttribute("aria-current", b.dataset.name === current);
    if (b.dataset.name === current) b.scrollIntoView({ block: "nearest" });
  }
}

function choose(name) {
  if (name === current) return;
  current = name;
  openTheme = openSection = null;
  zoneAt = null;
  stopMarking();
  $("#pick-select").value = name;
  markCurrent();
  buildPanel();
  refresh();
}
$("#pick-select").onchange = e => choose(e.target.value);
$("#list").onkeydown = e => {
  const move = { ArrowDown: 1, ArrowUp: -1 }[e.key];
  const all = $$("#list button[data-name]:not([hidden])"), next = all[all.indexOf(e.target) + move];
  if (!move || !next) return;
  e.preventDefault();
  next.click();
  next.focus();
};

// ── Figure ───────────────────────────────────────────────────────────────────

const DPI = Math.min(110 * (devicePixelRatio || 1), 200);
let drawing = false, again = false;

/** Asks for the figure. While one is being drawn, only the last request counts. */
async function refresh() {
  keepWork();
  $("#title").replaceChildren(el("span", {}, figureName(current)), el("small", {}, called(current).usual));
  if (current !== LOG) closeLayer();
  if (drawing) { again = true; return; }
  drawing = true;
  const late = setTimeout(() => $("#figure").classList.add("late"), 350);
  do {
    again = false;
    const name = current, sent = JSON.stringify(settings);
    try {
      info = await ask("update", { settings: sent });
      if (!again) {
        showList();
        syncPanel();
        const why = info.diagrams.find(d => d.name === name).why;
        if (why) showMessage(why + ".");
        else {
          const dpi = sharpness(name === shown.name ? view.scale : 1);
          showPicture(await ask("show", { name, settings: sent, dpi }), name, dpi);
          if (stale) { stale = false; buildPanel(); }
          else if (picked.length || places.columns.length || settings.color_value !== null || settings.errors || zonesHere().length) syncPanel();
        }
      }
    } catch (e) {
      showMessage(`Cette figure n’a pas pu être tracée : ${e.message}`);
    }
  } while (again);
  clearTimeout(late);
  $("#figure").classList.remove("late");
  drawing = false;
}

let pause;
function change(patch, wait = 0, what = Object.keys(patch).join()) {
  remember(what);
  Object.assign(settings, patch);
  keepWork();
  clearTimeout(pause);
  pause = setTimeout(refresh, wait);
}

// Undo and redo. A slider being moved is one step.
let past = [], future = [], lastStep = { what: null, at: 0 };

function remember(what) {
  if (what === null || what !== lastStep.what || Date.now() - lastStep.at > 1000) past.push(JSON.stringify(settings));
  lastStep = { what, at: Date.now() };
  future = [];
  showHistory();
}

function travel(from, to) {
  if (!from.length) return;
  to.push(JSON.stringify(settings));
  lastStep = { what: null, at: 0 };
  replaceSettings(JSON.parse(from.pop()));
}
const undo = () => travel(past, future), redo = () => travel(future, past);

function replaceSettings(next) {
  const focused = document.activeElement?.id;
  clearTimeout(pause);
  settings = next;
  closeLayer();
  picked = picked.filter(row => !settings.points[row]?.removed);
  buildPanel();
  refresh();
  if (["undo", "redo"].includes(focused)) ($(`#${focused}:enabled`) || $("#undo:enabled, #redo:enabled"))?.focus();
}

function showHistory() {
  $("#undo").disabled = !past.length;
  $("#redo").disabled = !future.length;
}

addEventListener("keydown", e => {
  const key = e.key.toLowerCase();
  if (!(e.ctrlKey || e.metaKey) || e.altKey || !["z", "y"].includes(key)) return;
  // a text field has its own undo
  if ($("#tool").hidden || $("dialog[open]") || e.target.matches("textarea, input:not([type=range], [type=checkbox], [type=color])")) return;
  e.preventDefault();
  if (key === "y" || e.shiftKey) redo(); else undo();
});
addEventListener("keydown", e => {
  if (e.key === "Escape" && marking) return stopMarking();
  if (e.key === "Escape" && layer) return closeLayer();
  if (e.key === "Escape" && zoneAt !== null && !$("#tool").hidden && !$("dialog[open]")) return openZone(null);
  if (e.key === "Escape" && picked.length && !$("#tool").hidden && !$("dialog[open]")) pick([]);
});

function showPicture({ png, places: found }, name, dpi) {
  if (name !== shown.name) lookAt(1);
  shown = { name, dpi };
  places = found;
  pointed = null;
  $("#tip").hidden = true;
  URL.revokeObjectURL($("#picture").src);
  $("#picture").src = URL.createObjectURL(new Blob([png], { type: "image/png" }));
  $("#picture").alt = `Diagramme ${figureName(name)}`;
  $("#picture").hidden = false;
  $("#zoom").hidden = $("#mark").hidden = false;
  $("#message").hidden = true;
  showCited(found.cited ?? []);
  $("#caption").hidden = false;
  showDownloads(true);
}

/** Under the figure: the articles its fields, equations and constants come from. */
function showCited(references) {
  $("#cited").hidden = !references.length;
  const all = () => {
    const copy = el("button", { className: "plain", onclick: async () => {
      await navigator.clipboard.writeText(references.map(([, full, where]) => `${full} ${address(where)}`.trim()).join("\n"));
      copy.textContent = "Copié";
    } }, "Copier la liste");
    dialog(el("h2", {}, "À citer avec cette figure"),
      el("ul", {}, ...references.map(([, full, where]) => el("li", {}, `${full} `, where ? el("a", { href: address(where), target: "_blank", rel: "noopener" }, where) : null))),
      navigator.clipboard?.writeText ? copy : null);
  };
  $("#cited").replaceChildren("À citer : ", el("button", { className: "link", title: "Voir les références complètes", onclick: all },
    references.map(([short]) => short).join(", ")));
}

/** The caption of the figure and how it was made, in the language chosen, ready to paste. */
async function showCaption(language = new Intl.Locale(document.documentElement.lang).language) {
  const name = current, languages = [["Français", "fr"], ["English", "en"]];
  const body = el("div", { id: "caption-body" });
  async function write(asked) {
    for (const b of choice.children) b.setAttribute("aria-pressed", b.dataset.language === asked);
    body.replaceChildren(el("p", { className: "note" }, "Un instant…"));
    let found;
    try { found = await ask("caption", { name, settings: JSON.stringify(settings), language: asked }); }
    catch (error) { found = { failed: error.message }; }
    if (!choice.querySelector(`[data-language="${asked}"][aria-pressed="true"]`)) return;     // the other language was asked since
    if (found.failed) { body.replaceChildren(el("p", { className: "note" }, found.failed)); return; }
    const english = asked === "en";
    body.lang = asked;
    body.replaceChildren(...[[english ? "Caption" : "Légende", found.caption], [english ? "Methods" : "Méthode", found.method], [english ? "References" : "Références", found.references]].map(([title, text]) => {
      const copy = el("button", { className: "plain", lang: document.documentElement.lang, onclick: async () => {
        await navigator.clipboard.writeText(text);
        copy.textContent = "Copié";
      } }, "Copier");
      return el("section", {}, el("h3", {}, title, navigator.clipboard?.writeText ? copy : null), el("p", { className: "paste", translate: false }, text));
    }));
  }
  const choice = el("div", { className: "seg", role: "group", ariaLabel: "Langue du texte" }, ...languages.map(([label, code]) => el("button", { type: "button", lang: code, onclick: () => write(code) }, label)));
  for (const [i, b] of [...choice.children].entries()) b.dataset.language = languages[i][1];
  dialog(el("h2", {}, "Légende et méthode"), choice, body);
  await write(language);
}
$("#caption").onclick = () => showCaption();

const address = where => !where || where.includes("://") ? where : `https://doi.org/${where}`;

function showMessage(text) {
  $("#message").textContent = text;
  $("#message").hidden = false;
  $("#picture").hidden = true;
  $("#zoom").hidden = $("#mark").hidden = true;
  stopMarking();
  places = null;
  leavePoint();
  $("#cited").hidden = $("#caption").hidden = true;
  showDownloads(false);
}

// ── Zoom ─────────────────────────────────────────────────────────────────────
// The picture is enlarged at once, then drawn again with more points per inch.

const LEAST = 0.25, MOST = 8;
let view = { scale: 1, x: 0, y: 0 }, shown = { name: null, dpi: DPI }, sharper;

const sharpness = scale => Math.min(DPI * (scale > 2.5 ? 4 : scale > 1.2 ? 2 : 1), Math.max(DPI, 450));

/** scale: 1 when the figure fills its frame. x, y: where the corner of the picture goes, in px; a smaller one stays in the middle. */
function lookAt(scale, x = 0, y = 0) {
  const img = $("#picture"), inside = (v, size) => scale < 1 ? size * (1 - scale) / 2 : Math.min(0, Math.max(size * (1 - scale), v));
  view = { scale, x: inside(x, img.offsetWidth), y: inside(y, img.offsetHeight) };
  img.style.transform = scale !== 1 ? `translate(${view.x}px, ${view.y}px) scale(${scale})` : "";
  img.classList.toggle("zoomed", scale > 1);
  $("#zoom-all").textContent = `${Math.round(100 * scale)} %`;
  $("#zoom-all").disabled = scale === 1;
  $("#zoom-out").disabled = scale === LEAST;
  $("#zoom-in").disabled = scale === MOST;
  leavePoint();
  clearTimeout(sharper);
  sharper = setTimeout(sharpen, 300);
}

/** Zooms around a place of the window, which stays where it is: the middle of the figure by default. */
function zoom(times, at) {
  const img = $("#picture"), frame = $("#figure").getBoundingClientRect(), box = img.getBoundingClientRect();
  const [x, y] = at || [frame.left + frame.width / 2, frame.top + frame.height / 2];
  let scale = Math.min(MOST, Math.max(LEAST, view.scale * times));
  if (Math.abs(scale - 1) < 0.001 || (scale - 1) * (view.scale - 1) < 0) scale = 1;       // a stop on the way
  const real = scale / view.scale;
  const [left, top] = [box.left - view.x, box.top - view.y];       // of the picture not zoomed
  lookAt(scale, x - left - (x - box.left) * real, y - top - (y - box.top) * real);
}

async function sharpen() {
  const dpi = sharpness(view.scale), name = current, sent = JSON.stringify(settings);
  if (drawing || !places || name !== shown.name || dpi <= shown.dpi) return;
  try {
    const { png, places: found } = await ask("show", { name, settings: sent, dpi });
    if (drawing || !places || name !== current || sent !== JSON.stringify(settings)) return;
    shown.dpi = dpi;
    pointed = found.points[places.points.indexOf(pointed)] || null;
    places = found;
    URL.revokeObjectURL($("#picture").src);
    $("#picture").src = URL.createObjectURL(new Blob([png], { type: "image/png" }));
  } catch { /* the picture already there stays */ }
}

$("#zoom-in").onclick = () => zoom(1.5);
$("#zoom-out").onclick = () => zoom(1 / 1.5);
$("#zoom-all").onclick = () => lookAt(1);

$("#figure").addEventListener("wheel", e => {
  // where the page scrolls, the wheel scrolls it; a pinch on a touchpad comes with ctrlKey
  if ($("#picture").hidden || !e.ctrlKey && !e.metaKey && getComputedStyle($("#tool")).display === "block") return;
  e.preventDefault();
  const step = e.deltaY * (e.deltaMode === 1 ? 16 : 1);
  zoom(Math.exp(-Math.max(-1000, Math.min(1000, step)) * (e.ctrlKey ? 0.01 : 0.0015)), [e.clientX, e.clientY]);
}, { passive: false });

// One finger, or the mouse, moves an enlarged picture. Two fingers enlarge it.
let grip = null, moved = false, pinch = null;
$("#picture").addEventListener("pointerdown", e => {
  if (!e.isPrimary) { grip = null; return; }
  moved = false;
  grip = view.scale > 1 && e.button === 0 ? { x: e.clientX, y: e.clientY, from: view } : null;
});
$("#picture").addEventListener("pointermove", e => {
  if (!grip || pinch || !e.isPrimary) return;
  const x = e.clientX - grip.x, y = e.clientY - grip.y;
  if (!moved && Math.hypot(x, y) < 5) return;
  if (!moved) $("#picture").setPointerCapture(e.pointerId);
  moved = true;
  lookAt(view.scale, grip.from.x + x, grip.from.y + y);
});
for (const end of ["pointerup", "pointercancel"]) $("#picture").addEventListener(end, () => { grip = null; });

const fingers = ([a, b]) => ({ apart: Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY),
                               x: (a.clientX + b.clientX) / 2, y: (a.clientY + b.clientY) / 2 });
$("#figure").addEventListener("touchstart", e => {
  if (e.touches.length !== 2 || $("#picture").hidden) return;
  e.preventDefault();
  grip = null;
  moved = true;
  pinch = fingers(e.touches);
}, { passive: false });
$("#figure").addEventListener("touchmove", e => {
  if (!pinch || e.touches.length !== 2) return;
  e.preventDefault();
  const now = fingers(e.touches);
  lookAt(view.scale, view.x + now.x - pinch.x, view.y + now.y - pinch.y);
  zoom(now.apart / pinch.apart, [now.x, now.y]);
  pinch = now;
}, { passive: false });
for (const end of ["touchend", "touchcancel"]) $("#figure").addEventListener(end, e => { if (e.touches.length < 2) pinch = null; });

// ── Points of the figure ─────────────────────────────────────────────────────
// A sample is known by its row in the opened table: info.names[row], info.lines[row]…

let places = null, pointed = null, picked = [], adding = false;
let scope = "points", clicked = null;      // what the card changes; the column of the clicked point, on a profile or a log
const number = v => v.toLocaleString(english ? "en" : "fr", { maximumSignificantDigits: 6 });

/** Column 28 of a sheet is AB. */
const letters = n => (n > 26 ? letters(Math.floor((n - 1) / 26)) : "") + String.fromCharCode(65 + (n - 1) % 26);

/** "ligne 14", or "colonne C" when the samples are in columns. */
const lineOf = row => info.lines[row] === null ? ""
  : info.across ? `colonne ${letters(info.lines[row])}` : `ligne ${info.lines[row]}`;
/** The same, after its file or its sheet when there are several. */
const whereIs = row => [info.origins[row], lineOf(row)].filter(Boolean).join(", ");
const placeOf = row => info.origins.length ? whereIs(row) : capital(whereIs(row));       // the name of a file stays as it is
const capital = text => text.replace(/^./, c => c.toUpperCase());
const nameOf = row => (info.names_cols.length ? info.names[row] : placeOf(row)) || "Sans nom";
const fullName = row => nameOf(row) + (info.names_cols.length && whereIs(row) ? ` (${whereIs(row)})` : "");

/** Where the picture really is in its frame, in px from #figure. */
function pictureBox() {
  const img = $("#picture"), box = img.getBoundingClientRect(), frame = $("#figure").getBoundingClientRect();
  const scale = Math.min(box.width / img.naturalWidth, box.height / img.naturalHeight);
  const width = img.naturalWidth * scale, height = img.naturalHeight * scale;
  return { left: box.left - frame.left + (box.width - width) / 2, top: box.top - frame.top + (box.height - height) / 2,
           width, height, frame };
}

function nearest(e, reach) {
  const box = pictureBox();
  const x = e.clientX - box.frame.left - box.left, y = e.clientY - box.frame.top - box.top;
  let best = null, least = reach ** 2;
  for (const p of places.points) {
    const d = (p[0] * box.width - x) ** 2 + (p[1] * box.height - y) ** 2;
    if (d < least) { least = d; best = p; }
  }
  return best;
}

/** Rings around the picked samples and the one under the mouse, in every panel. */
function markPoints() {
  const shown = places && !$("#picture").hidden && $("#picture").naturalWidth;
  $("#marks").hidden = !shown;
  showBand();
  showZone();
  if (!shown) return;
  const box = pictureBox(), wanted = new Set(picked);
  if (pointed) wanted.add(pointed[2]);
  $("#marks").replaceChildren(...places.points.filter(p => wanted.has(p[2])).map(([x, y, row, panel]) => {
    const along = places.panels[panel]?.[2], curve = along ? (along.length ? " curve" : " curve fine") : "";   // fine: a place every few pixels
    const ring = el("i", { className: (picked.includes(row) ? "picked" : "") + curve });
    ring.style.left = `${box.left + x * box.width}px`;
    ring.style.top = `${box.top + y * box.height}px`;
    return ring;
  }));
}

function leavePoint() {
  pointed = null;
  $("#tip").hidden = true;
  $("#picture").style.cursor = "";
  markPoints();
}

/** [[name of the axis, value]] of one place of the figure. */
function coordinates(p) {
  const [, , , panel, x, y] = p, [ex, ey] = places.errors?.[places.points.indexOf(p)] || [];
  const about = (value, error) => number(value) + (error ? ` ± ${number(Number(error.toPrecision(2)))}` : "");
  const [across, up, elements] = places.panels[panel] || [];
  if (elements?.length) return [[`${elements[x]} normalisé`, number(y)]];
  return [[across, about(x, ex)], [up, about(y, ey)]].filter(([label]) => label);
}

function showPoint(p) {
  if (p === pointed) return;
  if (!p) return leavePoint();
  pointed = p;
  const [x, y, row] = p, box = pictureBox(), tip = $("#tip");
  tip.replaceChildren(...[
    el("b", {}, nameOf(row)),
    info.names_cols.length && whereIs(row) ? el("span", {}, placeOf(row)) : null,
    info.group_of[row] && info.group_of[row] !== nameOf(row) && el("span", {}, info.group_of[row]),
    ...coordinates(p).map(([label, value]) => el("span", {}, `${label} : ${value}`)),
    el("small", {}, picked.includes(row) ? "Clique pour le lâcher" : "Clique pour voir ses valeurs et le modifier"),
  ].filter(Boolean));
  tip.hidden = false;
  $("#picture").style.cursor = "pointer";
  markPoints();
  const left = box.left + x * box.width, top = box.top + y * box.height, gap = 16;
  tip.style.left = `${left + gap + tip.offsetWidth < box.frame.width ? left + gap : Math.max(0, left - gap - tip.offsetWidth)}px`;
  tip.style.top = `${Math.max(0, Math.min(top - tip.offsetHeight / 2, box.frame.height - tip.offsetHeight))}px`;
}

/** The panel becomes the card of the picked samples, or the settings again. */
function pick(rows, column = null) {
  const first = !picked.length;
  if (first || !rows.length) scope = "points";
  clicked = column;
  picked = [...new Set(rows.map(meanOf))];
  rows = picked;
  if (rows.length) { closeLayer(); zoneAt = null; }
  if (!rows.length) adding = false;
  buildPanel();
  $("#set").scrollTop = 0;
  leavePoint();
  if (!first) return;
  // on a small screen the panel is under the figure
  if (rows.length && getComputedStyle($("#tool")).display === "block") {
    const top = $("#set").getBoundingClientRect().top - $("#figure").getBoundingClientRect().height;
    if (top > innerHeight * 0.6 || top < 0) scrollBy({ top });
  }
}

/** A line at the level under the mouse, on the log. */
function overLog(e) {
  if (slide?.to) return true;
  const place = !picked.length && placeOnLog(e);
  if (!place || place.zone === "curves" && nearest(e, 14)) { if (current === LOG) showBand(); return false; }
  if (pointed) leavePoint();
  const { kind, column } = kindOf(place.zone);
  const here = lineAt(kind, column, place.level);
  $("#picture").style.cursor = here ? "pointer" : "crosshair";
  if (!layer && here) showBand(here.from, here.to, `${titleOf(here.words)}, clique pour modifier`, e.clientX);
  else if (!layer) showBand(place.value, null, kind === "marks" ? "clique pour ajouter un repère" : "clique pour ajouter une couche", e.clientX);
  return true;
}

const drawn = () => places && !$("#figure").classList.contains("late");
$("#picture").onpointermove = e => { if (e.pointerType !== "touch" && drawn() && !(grip && moved) && !overLog(e)) showPoint(nearest(e, 14)); };
$("#picture").onpointerleave = () => { leavePoint(); if (!slide?.to) showBand(); };
$("#picture").onclick = e => {
  if (moved || !drawn()) return;                 // the end of a move is not a choice
  const place = !picked.length && placeOnLog(e);
  const p = place && place.zone !== "curves" ? null : nearest(e, e.pointerType === "touch" ? 24 : 14), row = p?.[2];
  if (!p) {
    const under = picked.length || place ? -1 : zoneUnder(e);
    if (picked.length && !adding) pick([]);
    else if (under >= 0) openZone(under);
    else if (zoneAt !== null) openZone(null);
    else if (place) clickOnLog(place);
    else if (layer) closeLayer();
    return;
  }
  const column = places.columns[p[6]]?.name ?? null;
  if (adding || e.shiftKey || e.ctrlKey || e.metaKey) return pick(toggled(picked, row, !picked.includes(row)), column);
  // the same sample on another curve: its card, for that column
  pick(picked.length === 1 && picked[0] === row && clicked === column ? [] : [row], column);
};
$("#picture").onload = markPoints;
new ResizeObserver(() => { if (view.scale !== 1) lookAt(view.scale, view.x, view.y); else markPoints(); }).observe($("#figure"));

// ── The log, drawn by hand ───────────────────────────────────────────────────
// A click on the log, or a slide along it, opens a small window to say what is there.
// It writes in the same settings as the boxes of the panel, one line per layer.

const WATERS = "Eaux (δ¹⁸O, δD)", CARBONATES = "Carbonates (δ¹³C, δ¹⁸O)", SULFUR = "Soufre (δ³⁴S)";
const ZR_SATURATION = "Saturation en zircon (Zr, M)", CPX_T = "Température (clinopyroxène)", GARNET_BIOTITE = "Température (grenat et biotite)";
// Crystals, and the glasses and rocks they are set against
const CPX_LIQUID = "Pression et température (clinopyroxène et liquide)", TWO_PYROXENES = "Pression et température (deux pyroxènes)", OLIVINE_LIQUID = "Température (olivine et liquide)";
const PLAGIOCLASE_LIQUID = "Température (plagioclase et liquide)", RHODES = "Équilibre du cristal et du liquide (Rhodes)";
const WET = "Eau du magma (plagioclase et liquide)";
const CRYSTALS = [CPX_LIQUID, TWO_PYROXENES, OLIVINE_LIQUID, PLAGIOCLASE_LIQUID, WET, RHODES];
const DURATION = "Durée de diffusion (olivine)";
const MELTING = "Fusion du manteau (Lee, Plank et Forsyth)";
const ARGON_SPECTRUM = "Ar-Ar, spectre par paliers", ARGON_ISOCHRON = "Ar-Ar, isochrone inverse", AL_MG = "Al-Mg, isochrone (chondres, CAI)";
const COOLING = "Refroidissement (âges, fermeture)", ACROSS = "Profil d'âge dans un cristal";
const OXYGEN = "Oxygène triple (δ¹⁷O, δ¹⁸O)", OXYGEN_MG = "Oxygène triple (Δ¹⁷O, Mg#)", HYDROGEN = "Hydrogène et eau (δD, H₂O)";
const MOLYBDENITE = "Isochrone Re-Os (molybdénite)";
const HAFNIUM = "Manteau ou croûte recyclée (εHf, âge)";
const LOG = "Log stratigraphique";
const KINDS = { beds: ["Roche", "Roches"], facies: ["Faciès", "Faciès"], ages: ["Âge", "Âges"], layers: ["Autre", "Âges"], marks: ["Repère", "Repères"] };
const COMMON = ["argile", "silt", "sable", "grès", "marne", "calcaire", "craie", "dolomie"];     // first in the list of rocks, after those of the log
const LINE = /^\s*([-−]?\d+(?:[.,]\d+)?)\s*(?:(?:-|–|—|à|to|\t)\s*([-−]?\d+(?:[.,]\d+)?)(?![\d.,]))?\s*[:=]?\s*(.*?)\s*$/;
const COLOR = /\s*#[0-9A-Fa-f]{6}\b/;
let layer = null, lastKind = "beds", slide = null, patterns;      // layer: { kind, column, from, to, words, index of its line }

const levelIn = text => /^\s*[-−]?\d+(?:[.,]\d+)?\s*$/.test(text) ? Number(text.trim().replace(",", ".").replace("−", "-")) : null;
const levelOut = v => decimal(+v.toFixed(6));
const plainText = text => text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replaceAll("’", "'").toLowerCase();
const partsOf = words => words.replace(COLOR, "").split(",").map(w => w.trim()).filter(Boolean);
const colorOf = words => words.match(COLOR)?.[0].trim() || "";
const isPicto = word => options.facies.pictos.some(k => k.pictos.some(p => plainText(p.french) === plainText(word)));

/** What is typed for one kind, line by line. Under "Autre", column is the rank of its title. */
function linesOf(kind) {
  let column = -1;
  return settings[kind].split(/[;\n]/).filter(text => text.trim()).map(text => {
    const [, a, b, words] = text.match(LINE) || [];
    if (a === undefined) { if (kind === "layers") column++; return { text, column }; }
    if (kind === "layers" && column < 0) column = 0;
    const from = levelIn(a), to = b === undefined ? null : levelIn(b);
    return { text, column, words, from: to === null ? from : Math.min(from, to), to: to === null ? null : Math.max(from, to) };
  });
}
const lineOfLayer = (from, to, words) => levelOut(from) + (to === null ? "" : ` - ${levelOut(to)}`) + (words ? ` : ${words}` : "");
const beside = (line, l) => line.from !== undefined && line.to !== null && (l.kind !== "layers" || line.column === l.column);

/** The layer of the kind that holds a level. The smallest one, as a stage in its system. */
function lineAt(kind, column, level) {
  const found = linesOf(kind).map((line, index) => ({ ...line, index, kind }))
    .filter(line => beside(line, { kind, column }) && level > line.from && level < line.to);
  return found.sort((a, b) => a.to - a.from - (b.to - b.from))[0];
}

/** Where the mouse is on the log: the column, and the level, drawn to a layer already there or to a round number. */
function placeOnLog(e) {
  const log = current === LOG && places?.log;
  if (!log || $("#picture").hidden) return null;
  const box = pictureBox(), x = (e.clientX - box.frame.left - box.left) / box.width;
  const y = (e.clientY - box.frame.top - box.top) / box.height, share = (y - log.top) / (log.bottom - log.top);
  const zone = log.zones.find(([, left, right]) => x >= left && x < right)?.[0];
  if (!zone || share < -0.02 || share > 1.02) return null;
  return { zone, ...levelAt(e) };
}

/** The level at the height of the mouse, and that level drawn to a limit already there or to a round number. */
function levelAt(e) {
  const box = pictureBox(), { top, bottom, limits: [first, last], ends: [low, high] } = places.log;
  const share = ((e.clientY - box.frame.top - box.top) / box.height - top) / (bottom - top);
  const level = Math.min(high, Math.max(low, first + (last - first) * share));
  const pixel = Math.abs(last - first) / ((bottom - top) * box.height);
  const known = [low, high, ...["beds", "facies", "ages", "layers"].flatMap(k => linesOf(k)).flatMap(l => [l.from, l.to])].filter(v => v != null);
  const near = known.sort((a, b) => Math.abs(a - level) - Math.abs(b - level))[0], step = roundStep(3 * pixel);
  const round = Math.min(high, Math.max(low, Math.round(level / step) * step));
  return { level, value: +(Math.abs(near - level) <= 7 * pixel ? near : round).toFixed(6) };
}

/** The first of 1, 2, 5, 10, 20… that is not under a size. */
function roundStep(size) {
  const tens = 10 ** Math.floor(Math.log10(size));
  return [1, 2, 5, 10].map(n => n * tens).find(s => s >= size * 0.999);
}

/** The first empty place of a column from a level, with a likely end: the person has only to correct it. */
function nextPlace(kind, column, start = firstLevel()) {
  const [low, high] = places.log.ends, lines = linesOf(kind).filter(line => beside(line, { kind, column })).sort((a, b) => a.from - b.from);
  let from = start;
  for (const line of lines) if (line.from <= from && line.to > from) from = line.to;
  if (from >= high) return null;
  const step = roundStep((high - low) / 12), next = Math.min(high, ...lines.map(l => l.from).filter(v => v > from));
  return { kind, column, from, to: Math.min(next, +((Math.floor(from / step + 1e-9) + 1) * step).toFixed(6)) };
}

/** The button over the figure: a layer in the first empty place. */
function addLayer() {
  const place = [lastKind, "beds", "facies", "ages", "layers"].filter(kind => kind !== "marks").map(kind => nextPlace(kind, 0)).find(Boolean);
  const [low, high] = places.log.ends;
  openLayer(place ? { ...place, words: "" } : { kind: "marks", column: 0, from: +((low + high) / 2).toPrecision(3), to: null, words: "" });
}

/** What the column under the mouse holds; elsewhere, the kind chosen last. */
function kindOf(zone) {
  const [name, column] = zone.split(":");
  const kind = name === "pictos" ? "facies" : name in KINDS ? name : lastKind;
  return { kind, column: column ? +column : 0 };
}

const firstLevel = () => {
  const [low, high] = places.log.ends;
  return high - low > 5 ? Math.floor(low) : low;
};

function clickOnLog(place) {
  const { kind, column } = kindOf(place.zone), here = lineAt(kind, column, place.level);
  if (here) return openLayer(here);
  if (kind === "marks") return openLayer({ kind, column, from: place.value, to: null, words: "" });
  // from the layer before to the next one, or else to the place clicked
  const lines = linesOf(kind).filter(line => beside(line, { kind, column }));
  const from = Math.max(firstLevel(), ...lines.map(l => l.to).filter(v => v <= place.level));
  const next = Math.min(...lines.map(l => l.from).filter(v => v >= place.level));
  openLayer({ kind, column, from, to: Number.isFinite(next) ? next : place.value > from ? place.value : null, words: "" });
}

/** Takes what is under a new layer away: no two layers of a column are at the same level. */
function cutBy(line, l) {
  if (!["beds", "facies", "layers"].includes(l.kind) || !beside(line, l) || line.to <= l.from || line.from >= l.to) return [line];
  return [[line.from, l.from], [l.to, line.to]].filter(([a, b]) => b - a > 1e-9)
    .map(([from, to]) => ({ ...line, from, to, text: lineOfLayer(from, to, line.words) }));
}

/** Two layers that touch share their limit: when it moves for one it moves for the other. */
function moveContacts(lines, l) {
  const { from, to } = l.was || l;
  for (const line of lines) {
    if (!beside(line, l)) continue;
    const [a, b] = [line.from, line.to];
    if (l.from !== from && line.to === from && l.from > line.from) line.to = l.from;
    if (l.to !== to && line.from === to && l.to < line.to) line.from = l.to;
    if (a !== line.from || b !== line.to) line.text = lineOfLayer(line.from, line.to, line.words);
  }
}

const RANK_IDS = { "Éonothème": "eon", "Érathème": "era", "Système": "period", "Série": "epoch", "Étage": "age" };

/** Writes the layer in its line, or takes the line away when it says nothing more. */
function writeLayer() {
  const l = layer, others = linesOf(l.kind).filter((_, i) => i !== l.index);
  if (!l.words.trim() && l.index === undefined) return;
  if (l.index !== undefined && l.to !== null && l.kind !== "marks") moveContacts(others, l);
  let lines = l.to === null ? others : others.flatMap(line => cutBy(line, l));
  delete l.index;
  if (l.words.trim()) {
    if (l.kind === "layers" && !lines.some(line => line.from === undefined)) lines = [{ text: "Formation", column: 0 }, ...lines];
    const mine = line => l.kind !== "layers" || line.column === l.column;
    const after = lines.findIndex(line => mine(line) && line.from > l.from);
    l.index = after >= 0 ? after : lines.findLastIndex(mine) + 1;
    lines.splice(l.index, 0, { text: lineOfLayer(l.from, l.to, l.words) });
    l.was = { from: l.from, to: l.to };
  }
  const patch = { [l.kind]: lines.map(line => line.text.trim()).join("\n") };
  if (settings.log_columns) {                       // what was just drawn has to be seen
    const unit = l.kind === "ages" && options.ages.flatMap(f => f.units).find(u => u.french === partsOf(l.words)[0]);
    const ranks = Object.values(RANK_IDS), pictos = partsOf(l.words).some(isPicto);
    const wanted = l.kind === "ages" ? [RANK_IDS[unit?.rank]].filter(Boolean) : l.kind === "marks" ? []
      : l.kind === "facies" ? [...(partsOf(l.words).every(isPicto) ? [] : ["facies"]), ...(pictos ? ["pictos"] : [])] : [l.kind];
    if (l.kind === "ages" && !wanted.length && !settings.log_columns.some(c => ranks.includes(c))) wanted.push("age");
    if (l.words.trim()) patch.log_columns = [...new Set([...settings.log_columns, ...wanted])];
  }
  change(patch, 0, null);
  partOfLog = "Couches";
  buildPanel();
  showBand();
}

function openLayer(l) {
  layer = l;
  l.was = { from: l.from, to: l.to };
  lastKind = l.kind;
  leavePoint();
  fillLayer();
  $("#layer").hidden = false;
  showBand();
  placeLayer();
  if (getComputedStyle($("#tool")).display === "block") {
    const top = $("#figure").getBoundingClientRect().top;
    if (top > 0) scrollBy({ top });
  } else $("#layer input[type=search], #layer .said")?.focus({ preventScroll: true });
  markRow();
}

/** The layer being changed, in the list of the panel. */
const markRow = () => document.querySelectorAll("#set .rows button").forEach(b =>
  b.setAttribute("aria-current", String(layer !== null && b.dataset.line === `${layer.kind} ${layer.index}`)));

function closeLayer() {
  layer = null;
  $("#layer").hidden = true;
  showBand();
  markRow();
}

/** Beside the columns of the log, at the height of the layer. On a small screen, at the bottom. */
function placeLayer() {
  const node = $("#layer"), frame = $("#figure").getBoundingClientRect(), box = pictureBox();
  const y = v => frame.top + box.top + box.height * downOf(v), curves = places.log.zones.find(([zone]) => zone === "curves");
  const right = frame.right - node.offsetWidth - 8, left = frame.left + box.left + curves[1] * box.width + 150;
  node.style.left = `${Math.max(8, Math.min(left, right))}px`;
  node.style.top = `${Math.max(8, Math.min(y(layer.from) - 60, innerHeight - node.offsetHeight - 8))}px`;
}

new ResizeObserver(() => {                        // it grows with what is chosen, and stays whole in the window
  const node = $("#layer"), over = node.getBoundingClientRect().bottom + 8 - innerHeight;
  if (!node.hidden && over > 0) node.style.top = `${Math.max(8, parseFloat(node.style.top) - over)}px`;
}).observe($("#layer"));

const downOf = level => {
  const { top, bottom, limits: [first, last] } = places.log;
  return top + (bottom - top) * Math.min(1, Math.max(0, (level - first) / (last - first)));
};

/** The levels being chosen, over the figure. With `said` and `x`, what a click there would do, beside the mouse. */
function showBand(from = layer?.from, to = layer?.to, said = "", x = null) {
  const band = $("#band"), usable = current === LOG && places?.log && !$("#picture").hidden;
  $("#add").hidden = !usable;
  band.hidden = !usable || from == null;
  if (band.hidden) return;
  const held = layer && from === layer.from && to === layer.to && !slide?.to;
  band.classList.toggle("drawn", Boolean(held && layer.index !== undefined));
  const box = pictureBox(), { zones } = places.log, ends = [downOf(from), downOf(to ?? from)].sort((a, b) => a - b);
  const left = box.left + zones[0][1] * box.width, width = (zones.at(-1)[2] - zones[0][1]) * box.width;
  band.style.left = `${left}px`;
  band.style.width = `${width}px`;
  band.style.top = `${box.top + ends[0] * box.height}px`;
  band.style.height = `${(ends[1] - ends[0]) * box.height}px`;
  const unit = info.level_unit ? ` ${info.level_unit}` : "", label = band.querySelector("b"), scale = zones.find(([zone]) => zone === "scale");
  const levels = to == null || to === from ? levelOut(from) + unit : `${levelOut(Math.min(from, to))} à ${levelOut(Math.max(from, to))}${unit}`;
  label.textContent = said ? `${levels} : ${said}` : levels;
  label.style.left = x === null ? "" : `${Math.max(0, Math.min(x - box.frame.left - left + 14, width - label.offsetWidth))}px`;
  // the two ends can be pulled
  const beside = box.left + scale[2] * box.width - left + 14, turned = downOf(from) > downOf(to ?? from);
  for (const grip of band.querySelectorAll("i")) {
    const key = grip.dataset.end;
    grip.hidden = !held || to === null && key === "to";
    grip.style.left = `${beside + (key === "from" ? 0 : 30)}px`;
    grip.style.top = (key === "from") !== turned ? "0" : "100%";
  }
}

for (const grip of document.querySelectorAll("#band i")) {
  const key = grip.dataset.end;
  grip.onpointerdown = e => {
    if (!layer) return;
    e.preventDefault();
    e.stopPropagation();
    grip.setPointerCapture(e.pointerId);
  };
  grip.onpointermove = e => {
    if (!layer || !grip.hasPointerCapture(e.pointerId)) return;
    const { value } = levelAt(e), other = key === "from" ? layer.to : layer.from;
    if (value === layer[key] || other !== null && (key === "from" ? value >= other : value <= other)) return;
    layer[key] = value;
    $(`#layer [data-end=${key}]`).value = levelOut(value);
    showBand();
  };
  grip.onpointerup = () => {
    if (layer?.index !== undefined && (layer.from !== layer.was.from || layer.to !== layer.was.to)) writeLayer();
  };
}
$("#add").onclick = addLayer;

/** Everything of the window: the kind, the levels, what can be chosen, what is chosen. */
function fillLayer() {
  const l = layer, node = $("#layer"), known = l.index !== undefined;
  const say = el("p", { className: "note", hidden: true });
  const usable = () => l.from !== null && (l.to === null ? l.kind === "marks" : l.to > l.from);
  const write = () => {
    say.hidden = usable();
    if (say.hidden) { writeLayer(); if (layer) refreshChosen(); return true; }
    say.textContent = l.to === null || l.from === null ? "Écris d’abord où la couche commence et finit." : "La fin doit être plus grande que le début.";
    limits[l.from === null ? 0 : 1].focus();
  };
  const limit = (label, key) => el("input", { type: "text", inputMode: "decimal", "data-end": key, ariaLabel: label, value: l[key] === null ? "" : levelOut(l[key]), oninput: e => {
    l[key] = levelIn(e.target.value);
    showBand();
    say.hidden = true;
  }, onchange: () => {                              // not at each key: 1 is on the way to 103
    if (layer === l && l.index !== undefined) write();
  } });
  const limits = [limit("Début", "from"), limit("Fin", "to")];

  const paint = (words, color) => words.replace(COLOR, "").trim() + (color ? ` ${color}` : "");
  const has = name => partsOf(l.words).some(p => plainText(p) === plainText(name));
  const first = () => partsOf(l.words).find(p => !isPicto(p) && !/^\d{1,3}\s*%$/.test(p));
  const chooseRock = name => {
    const parts = partsOf(l.words), i = parts.indexOf(first());
    if (i >= 0) parts[i] = name; else parts.unshift(name);
    l.words = paint(parts.join(", "), "");
    write();
  };
  const choose = words => { l.words = words; write(); };
  const togglePicto = name => {
    const parts = partsOf(l.words);
    l.words = paint((has(name) ? parts.filter(p => plainText(p) !== plainText(name)) : [...parts, name]).join(", "), colorOf(l.words));
    write();
  };

  const named = f => f.code || f.french.replace(/\s*\(.*\)/, "");
  const button = (name, onclick, props, ...inside) => el("button", { type: "button", onclick, "data-of": name, ...props }, ...inside);
  const rock = name => button(name, () => chooseRock(name), { className: "rock" },
    el("span", { className: "pattern", style: `background-position-y: ${-24 * options.facies.rocks.findIndex(r => r.toLowerCase() === name)}px` }), name);
  const picto = p => button(p.french, () => togglePicto(p.french), {}, pictoIcon(p), p.french);
  const facies = (f, color) => button(named(f), () => choose([named(f), ...f.pictos].join(", ")), { className: "facies", style: `border-left-color: ${color || "#C8C8C8"}` },
    el("span", {}, f.code ? el("b", {}, f.code + " ") : null, f.french), el("span", { className: "icons" }, ...f.pictos.map(name => pictoIcon(pictoNamed(name)))));
  const age = u => button(u.french, () => choose(u.french), { className: "facies", style: `border-left-color: ${u.color}` }, u.french, el("small", {}, u.rank));

  const search = el("input", { type: "search", ariaLabel: "Chercher", oninput: () => fill(), onkeydown: e => {
    if (e.key === "Enter" && search.value.trim()) lists.querySelector(".tags button")?.click();
  } });
  const lists = el("div", { className: "lists" });
  const matches = text => [text, tr(text)].some(t => plainText(t).includes(plainText(search.value.trim())));
  /** One family at a time, or all of them when a name is looked for. */
  const list = (label, of, families, items, draw, name) => {
    const wanted = search.value.trim();
    const found = wanted ? families.flatMap(f => items(f).filter(i => matches(name(i))).map(i => [i, f])) : items(families[libraryAt[of]]).map(i => [i, families[libraryAt[of]]]);
    const inside = el("div", { className: "tags" }, ...found.slice(0, 60).map(([i, f]) => draw(i, f)));
    return wanted ? found.length ? [inside] : [] : [el("div", { className: "of" }, label,
      select(families.map((f, i) => [f.french, i]), libraryAt[of], i => { libraryAt[of] = i; fill(); }, { ariaLabel: label })), inside];
  };
  const milieus = [...options.facies.environments, ...options.facies.codes];
  const pictos = () => list("Pictos", "pictos", options.facies.pictos, k => k.pictos, picto, p => p.french);
  const choices = {
    beds: () => {
      const used = linesOf("beds").flatMap(line => partsOf(line.words || "")).map(plainText);
      const rank = r => used.includes(plainText(r)) ? 0 : COMMON.includes(r) ? 1 + COMMON.indexOf(r) : 99;
      const rocks = options.facies.rocks.map(r => r.toLowerCase()).filter(matches).sort((a, b) => rank(a) - rank(b));
      return [...(rocks.length ? [el("div", { className: "tags" }, ...rocks.map(rock))] : []), ...pictos()];
    },
    facies: () => [...list("Milieu", "facies", milieus, m => m.facies, (f, m) => facies(f, m.color), f => `${f.code || ""} ${f.french}`), ...pictos()],
    ages: () => list("Système", "ages", options.ages, f => f.units, age, u => u.french),
  }[l.kind];
  const fill = () => {
    const made = choices();
    const own = search.value.trim();
    lists.replaceChildren(...made, ...(own && l.kind === "facies" ? [button("", () => choose(own), { className: "link" }, `Écrire « ${own} » comme faciès`)]
      : made.length ? [] : [el("p", { className: "note" }, "Rien à ce nom.")]));
    refreshChosen();
  };

  // "Autre" and "Repère" have a name of one's own
  const name = el("input", { type: "text", className: "said", ariaLabel: "Nom", placeholder: l.kind === "marks" ? "Niveau 2" : "Formation A", value: l.words.replace(COLOR, "").trim(),
    onkeydown: e => { if (e.key === "Enter") put(); } });
  const put = () => {
    if (!name.value.trim() && l.kind !== "marks") return name.focus();
    if (l.kind === "marks" && !name.value.trim() && l.to === null) return name.focus();
    l.words = paint(name.value.replaceAll(/[;\n]/g, ","), colorOf(l.words));
    write();
  };

  const color = el("input", { type: "color", ariaLabel: "Couleur", value: colorOf(l.words) || "#ffffff", onchange: e => {
    l.words = paint(choices ? l.words : name.value, e.target.value);
    if (partsOf(l.words).length) write();
  } });
  const plain = el("button", { type: "button", className: "link", onclick: () => { l.words = paint(l.words, ""); color.value = "#ffffff"; write(); } }, "Couleur d’origine");
  const chosen = el("div", { className: "chosen" }, el("label", {}, color, " Couleur"), plain,
    el("button", { type: "button", className: "link", onclick: () => { l.words = ""; writeLayer(); closeLayer(); } }, "Effacer"));
  const next = el("button", { type: "button", className: "main", onclick: () => openLayer({ ...nextPlace(l.kind, l.column, l.to), words: "" }) }, "Couche suivante");
  const then = el("div", { className: "then" }, el("button", { type: "button", className: "plain", onclick: closeLayer }, "Terminé"), next);
  const refreshChosen = () => {
    chosen.hidden = l.index === undefined && Boolean(choices);
    chosen.lastChild.hidden = then.hidden = l.index === undefined;
    next.hidden = l.kind === "marks" || l.to === null || !nextPlace(l.kind, l.column, l.to);
    plain.hidden = !colorOf(l.words);
    const main = first();
    lists.querySelectorAll("button[data-of]").forEach(b => {
      const of = b.dataset.of;
      b.setAttribute("aria-pressed", of && (isPicto(of) ? has(of) : main !== undefined && plainText(main) === plainText(of)) || false);
    });
  };

  node.replaceChildren(
    el("div", { className: "head" }, el("div", { className: "kinds", role: "group", ariaLabel: "Quoi" }, ...Object.entries(KINDS).map(([kind, [label]]) =>
      el("button", { type: "button", ariaPressed: String(kind === l.kind), onclick: () => {
        if (kind === l.kind) return;
        const { from, to } = l, there = linesOf(kind).map((line, index) => ({ ...line, index, kind })).find(line => line.from === from && line.to === to);
        openLayer(there || { kind, column: 0, from, to, words: "" });
      } }, label))),
      el("button", { type: "button", className: "close", ariaLabel: "Fermer", onclick: closeLayer }, "✕")),
    el("div", { className: "between" }, "De", limits[0], "à", limits[1], info.level_unit || ""), say,
    ...(choices ? [search, lists] : [el("div", { className: "own" }, name, el("button", { type: "button", className: "plain", onclick: put }, known ? "Renommer" : "Ajouter")),
      el("p", { className: "quiet" }, l.kind === "marks" ? "Sans fin : une ligne. Avec une fin : une bande." : "Formation, unité, membre… Le titre de la colonne se change dans « Taper ou coller une liste ».")]),
    ...(l.kind === "ages" ? [chart()] : []), chosen, then);
  if (choices) {
    search.placeholder = { beds: "Chercher : sable, ammonites…", facies: "Chercher : offshore, chenal, racines…", ages: "Chercher : Turonien…" }[l.kind];
    // the family of what is already there
    const main = first(), where = { facies: milieus.findIndex(m => m.facies.some(f => main && plainText(named(f)) === plainText(main))),
      ages: options.ages.findIndex(f => f.units.some(u => main && plainText(u.french) === plainText(main))) }[l.kind];
    if (where >= 0) libraryAt[l.kind] = where;
    fill();
  } else refreshChosen();
  if (l.kind === "beds") showPatterns();
}

async function showPatterns() {
  patterns ||= ask("rocks").then(png => URL.createObjectURL(new Blob([png], { type: "image/png" })));
  try { $("#tool").style.setProperty("--patterns", `url(${await patterns})`); } catch { patterns = null; }
}

// A slide along the log chooses the levels; where the picture is enlarged it moves it, and on a touch screen the page
$("#picture").addEventListener("pointerdown", e => {
  const place = e.isPrimary && e.button === 0 && e.pointerType !== "touch" && view.scale <= 1 && drawn() && !picked.length && placeOnLog(e);
  slide = place ? { x: e.clientX, y: e.clientY, from: place, to: null } : null;
});
$("#picture").addEventListener("pointermove", e => {
  if (!slide) return;
  if (!slide.to && Math.abs(e.clientY - slide.y) < 6) return;
  if (!slide.to) { $("#picture").setPointerCapture(e.pointerId); moved = true; leavePoint(); }
  slide.to = placeOnLog({ clientX: slide.x, clientY: e.clientY }) || slide.to || slide.from;
  showBand(slide.from.value, slide.to.value);
});
$("#picture").addEventListener("pointerup", () => {
  const done = slide;
  slide = null;
  if (!done?.to) return;
  const [from, to] = [done.from.value, done.to.value].sort((a, b) => a - b);
  if (from === to) return showBand();
  const { kind, column } = kindOf(done.from.zone);
  openLayer({ kind, column, from, to, words: "" });
});
$("#picture").addEventListener("pointercancel", () => { slide = null; showBand(); });

// ── Zones set off, as with a highlighter ──────────────────────────────────────
// A zone is kept by the values of the axes: { shape, x, y or points, color, alpha, panel, columns… }, as
// geochem.highlight() takes it. Without x, or without y, it is a band across the figure.

const PENS = [["Rectangle", "box", "M2 3h16v10H2z"], ["Ovale", "oval", "M2 8a8 5.5 0 1 0 16 0a8 5.5 0 1 0 -16 0"],
              ["Bande horizontale", "across", "M0 5h20M0 11h20"], ["Bande verticale", "up", "M7 0v16M13 0v16"],
              ["Main levée", "free", "M3 12C0 6 6 1 10 4s9-2 8 4-5 3-8 5-6 2-7-1z"]];
const INKS = [["Jaune", "#FFE100"], ["Vert", "#7CFC5B"], ["Rose", "#FF7AC6"], ["Orange", "#FFA02E"], ["Bleu", "#5CC8FF"], ["Gris", "#9A9A9A"]];
let marking = false, pen = null, zoneAt = null, stroke = null, ink = { color: INKS[0][1], alpha: 0.35 };
// marking: the next slide draws a zone. zoneAt: the zone whose card is open. stroke: the one being drawn, moved or resized

const zonesHere = () => settings.zones[current] || [];
const between = (v, a, b) => Math.min(Math.max(v, Math.min(a, b)), Math.max(a, b));

/** From the values of a panel to shares of the picture, and back. side: 0 along x, 1 along y. */
function toShare(frame, side, value) {
  const [a, b] = frame.log[side] ? frame[side ? "y" : "x"].map(Math.log10) : frame[side ? "y" : "x"];
  const [from, to] = side ? [frame.box[3], frame.box[1]] : [frame.box[0], frame.box[2]];
  return from + ((frame.log[side] ? Math.log10(value) : value) - a) / (b - a) * (to - from);
}
function toValue(frame, side, share) {
  const [a, b] = frame.log[side] ? frame[side ? "y" : "x"].map(Math.log10) : frame[side ? "y" : "x"];
  const [from, to] = side ? [frame.box[3], frame.box[1]] : [frame.box[0], frame.box[2]];
  const v = a + (between(share, from, to) - from) / (to - from) * (b - a);
  if (frame.log[side]) return Number((10 ** v).toPrecision(4));
  return Number(v.toFixed(between(Math.ceil(3 - Math.log10(Math.abs(b - a))), 0, 12)));
}

/** The panel of a zone, reduced to the columns it covers on a profile or a log; null when the figure has it no more. */
function frameOf(zone) {
  const frame = places?.frames.find(f => zone.panel === undefined || f.name === zone.panel);
  if (!frame?.columns) return frame || null;
  const [first, last] = (zone.columns || [frame.columns[0][0], frame.columns.at(-1)[0]]).map(name => frame.columns.find(c => c[0] === name));
  return first && last ? { ...frame, box: [first[1], frame.box[1], last[2], frame.box[3]] } : null;
}

/** The outline of a zone, in shares of the picture. */
function outlineOf(zone) {
  const frame = frameOf(zone);
  if (!frame) return null;
  if (zone.points) return zone.points.map(([x, y]) => [toShare(frame, 0, x), toShare(frame, 1, y)]);
  const [l, r] = (zone.x || frame.x).map(v => between(toShare(frame, 0, v), frame.box[0], frame.box[2]));
  const [b, t] = (zone.y || frame.y).map(v => between(toShare(frame, 1, v), frame.box[1], frame.box[3]));
  if (zone.shape !== "oval") return [[l, t], [r, t], [r, b], [l, b]];
  return Array.from({ length: 60 }, (_, i) => [(l + r) / 2 + (r - l) / 2 * Math.cos(i * Math.PI / 30), (t + b) / 2 + (b - t) / 2 * Math.sin(i * Math.PI / 30)]);
}
const sidesOf = outline => [0, 1].flatMap(side => [Math.min(...outline.map(p => p[side])), Math.max(...outline.map(p => p[side]))]);

/** The same zone, drawn from an outline in shares of the picture. bare: { shape, across and up: it has an x, a y… } */
function zoneFrom(outline, bare) {
  const [l, r, t, b] = sidesOf(outline), { shape, across = true, up = true } = bare;
  const middle = [(l + r) / 2, (t + b) / 2], out = v => Math.max(v[0], v[1], 0);
  const frame = places.frames.find(f => f.name === bare.panel);
  const zone = { shape, panel: frame.name };
  let inner = frame;
  if (frame.columns && across) {
    const near = x => frame.columns.reduce((a, c) => out([c[1] - x, x - c[2]]) < out([a[1] - x, x - a[2]]) ? c : a);
    const first = near(l + 1e-6), last = near(r - 1e-6);
    zone.columns = [first[0], last[0]];
    inner = frameOf(zone);
  }
  if (shape === "free") zone.points = outline.map(([x, y]) => [toValue(inner, 0, x), toValue(inner, 1, y)]);
  else {
    if (across) zone.x = [toValue(inner, 0, l), toValue(inner, 0, r)];
    if (up) zone.y = [toValue(inner, 1, b), toValue(inner, 1, t)];
  }
  return zone;
}
const bareOf = zone => ({ shape: zone.shape, panel: zone.panel ?? places.frames[0].name, across: !!(zone.x || zone.points), up: !!(zone.y || zone.points) });

/** The dashed line around the zone whose card is open, or being drawn, and its handles. */
function showZone() {
  const zone = zoneAt === null ? null : zonesHere()[zoneAt], ready = places && !$("#picture").hidden && $("#picture").naturalWidth;
  const outline = !ready ? null : stroke?.outline || zone && outlineOf(zone);
  $("#zone").hidden = !outline;
  $("#grips").hidden = !outline || !zone || marking;
  if (!outline) return;
  const box = pictureBox(), at = ([x, y]) => [box.left + x * box.width, box.top + y * box.height];
  $("#zone").classList.toggle("moving", !!stroke?.outline);
  $("#zone path").setAttribute("d", `M${outline.map(p => at(p).map(v => v.toFixed(1)).join(" ")).join("L")}Z`);
  $("#zone path").style.fill = stroke?.outline && marking ? ink.color : zone?.color;
  if ($("#grips").hidden) return;
  const [l, r, t, b] = sidesOf(outline), { across, up } = bareOf(zone), x = (l + r) / 2, y = (t + b) / 2;
  const grips = { all: [x, y], ...(across && up ? { lt: [l, t], rt: [r, t], lb: [l, b], rb: [r, b] } : across ? { l: [l, y], r: [r, y] } : { t: [x, t], b: [x, b] }) };
  if ($("#grips").children.length !== Object.keys(grips).length || !Object.keys(grips).every(k => $(`#grips [data-grip=${k}]`)))
    $("#grips").replaceChildren(...Object.keys(grips).map(k => { const i = el("i"); i.dataset.grip = k; return i; }));
  for (const [key, place] of Object.entries(grips)) {
    const [left, top] = at(place), node = $(`#grips [data-grip=${key}]`);
    node.style.left = `${left}px`;
    node.style.top = `${top}px`;
  }
}

const shareAt = e => {
  const box = pictureBox();
  return [(e.clientX - box.frame.left - box.left) / box.width, (e.clientY - box.frame.top - box.top) / box.height];
};

function changeZone(patch, wait = 80) {
  const zones = [...zonesHere()], { ...next } = { ...zones[zoneAt], ...patch };
  for (const key of Object.keys(next)) if (next[key] === undefined) delete next[key];
  zones[zoneAt] = next;
  change({ zones: { ...settings.zones, [current]: zones } }, wait, `zone ${zoneAt} ${Object.keys(patch).join()}`);
  showZone();
}

/** The panel becomes the card of a zone, or the settings again. */
function openZone(i) {
  zoneAt = i;
  if (i !== null) { picked = []; adding = false; closeLayer(); }
  buildPanel();
  $("#set").scrollTop = 0;
  markPoints();
}

/** The zone under the mouse, the last one drawn first. */
function zoneUnder(e) {
  const [x, y] = shareAt(e);
  return zonesHere().findLastIndex(zone => {
    const outline = outlineOf(zone);
    return outline?.reduce((inside, [ax, ay], i) => {
      const [bx, by] = outline.at(i - 1);
      return (ay > y) !== (by > y) && x < (bx - ax) * (y - ay) / (by - ay) + ax ? !inside : inside;
    }, false);
  });
}

function startMarking() {
  if (!places) return;
  if (picked.length || zoneAt !== null) { picked = []; zoneAt = null; buildPanel(); }
  closeLayer();
  leavePoint();
  pen ||= places.frames[0].columns ? "across" : "box";
  marking = true;
  showPens();
  // on a small screen the button may be far from the figure
  $("#pens").scrollIntoView({ block: "nearest" });
}
function stopMarking() {
  marking = false;
  stroke = null;
  showPens();
  showZone();
}
function showPens() {
  $("#mark").setAttribute("aria-pressed", marking);
  $("#pens").hidden = !marking;
  $("#figure").classList.toggle("marking", marking);
  if (!marking) return;
  $("#pens").replaceChildren(...PENS.map(([label, value, path]) => {
    const button = el("button", { type: "button", "aria-pressed": pen === value, onclick: () => { pen = value; showPens(); } });
    button.innerHTML = `<svg viewBox="0 0 20 16" aria-hidden="true"><path d="${path}"/></svg>`;
    button.append(label);
    return button;
  }), el("button", { className: "link", onclick: stopMarking }, "Annuler"),
  el("p", {}, pen === "free" ? "Entoure la zone sur la figure, sans relâcher." : "Glisse sur la figure pour tracer la zone. Un simple clic en pose une."));
}
$("#mark").onclick = () => marking ? stopMarking() : startMarking();

/** What is drawn between the first place of the slide and here. */
function strokeOutline(from, to, frame) {
  const [l, t, r, b] = frame.box, [x0, y0] = from, [x1, y1] = [between(to[0], l, r), between(to[1], t, b)];
  if (pen === "across") return [[l, y0], [r, y0], [r, y1], [l, y1]];
  if (pen === "up") return [[x0, t], [x1, t], [x1, b], [x0, b]];
  if (pen === "oval") return Array.from({ length: 60 }, (_, i) => [(x0 + x1) / 2 + (x1 - x0) / 2 * Math.cos(i * Math.PI / 30), (y0 + y1) / 2 + (y1 - y0) / 2 * Math.sin(i * Math.PI / 30)]);
  return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]];
}

function addZone(outline, frame) {
  const zone = { ...zoneFrom(outline, { shape: ["across", "up"].includes(pen) ? "box" : pen, panel: frame.name, across: pen !== "across", up: pen !== "up" }), ...ink };
  if (zonesHere().length >= 100) return say("100 zones au plus sur une figure.");
  change({ zones: { ...settings.zones, [current]: [...zonesHere(), zone] } }, 0, null);
  stopMarking();
  openZone(zonesHere().length - 1);
}

// While marking, the figure hears the slide before the points, the log and the zoom do
const onFigure = (type, does) => $("#figure").addEventListener(type, e => {
  if (!marking || !e.target.closest("#picture")) return;
  e.stopPropagation();
  does(e);
}, { capture: true });
onFigure("pointerdown", e => {
  if (!e.isPrimary) { stroke = null; return showZone(); }        // two fingers zoom
  if (e.button || !places) return;
  const [x, y] = shareAt(e), away = f => Math.hypot(x - between(x, f.box[0], f.box[2]), y - between(y, f.box[1], f.box[3]));
  const frame = places.frames.reduce((a, f) => away(f) < away(a) ? f : a);
  const from = [between(x, frame.box[0], frame.box[2]), between(y, frame.box[1], frame.box[3])];
  stroke = { frame, from, path: [from], start: [e.clientX, e.clientY], outline: null };
  $("#picture").setPointerCapture(e.pointerId);
});
onFigure("pointermove", e => {
  if (!stroke?.frame || pinch) return;
  if (!stroke.outline && Math.hypot(e.clientX - stroke.start[0], e.clientY - stroke.start[1]) < 5) return;
  const [l, t, r, b] = stroke.frame.box, here = shareAt(e), at = [between(here[0], l, r), between(here[1], t, b)], box = pictureBox();
  if (pen === "free") {
    const [px, py] = stroke.path.at(-1);
    if (Math.hypot((at[0] - px) * box.width, (at[1] - py) * box.height) > 3) stroke.path.push(at);
    stroke.outline = stroke.path;
  } else stroke.outline = strokeOutline(stroke.from, here, stroke.frame);
  showZone();
});
onFigure("pointerup", () => {
  const done = stroke;
  stroke = null;
  moved = true;                // the click that follows is not a choice
  if (!done?.frame) return;
  const [l, t, r, b] = done.frame.box, [x, y] = done.from;
  let outline = done.outline;
  if (!outline && pen === "free") return say("Garde le bouton appuyé et entoure la zone.");
  // a click: a zone of a fifth of the panel, to be resized
  outline ||= strokeOutline([between(x - (r - l) / 10, l, r), between(y - (b - t) / 10, t, b)], [x + (r - l) / 10, y + (b - t) / 10], done.frame);
  const [x0, x1, y0, y1] = sidesOf(outline);
  if (x1 - x0 < 0.002 || y1 - y0 < 0.002 || outline.length < 3) { showZone(); return say("Zone trop petite, recommence."); }
  while (outline.length > 400) outline = outline.filter((_, i) => i % 2 === 0);
  addZone(outline, done.frame);
});
onFigure("pointercancel", () => { stroke = null; showZone(); });
onFigure("click", () => {});

$("#grips").addEventListener("pointerdown", e => {
  const key = e.target.dataset.grip, zone = zonesHere()[zoneAt], outline = key && zone && outlineOf(zone);
  if (!outline) return;
  e.preventDefault();
  e.target.setPointerCapture(e.pointerId);
  stroke = { key, from: shareAt(e), first: outline, bare: bareOf(zone), outline: null };
});
$("#grips").addEventListener("pointermove", e => {
  if (!stroke?.key) return;
  const { key, from, first, bare } = stroke, here = shareAt(e), [dx, dy] = [here[0] - from[0], here[1] - from[1]];
  const [l, r, t, b] = sidesOf(first), [L, T, R, B] = places.frames.find(f => f.name === bare.panel).box;
  let to;
  if (key === "all") {
    const x = bare.across ? between(dx, L - l, R - r) : 0, y = bare.up ? between(dy, T - t, B - b) : 0;
    to = [l + x, r + x, t + y, b + y];
  } else to = [key.includes("l") ? between(l + dx, L, r - 0.004) : l, key.includes("r") ? between(r + dx, l + 0.004, R) : r,
               key.includes("t") ? between(t + dy, T, b - 0.004) : t, key.includes("b") ? between(b + dy, t + 0.004, B) : b];
  stroke.outline = first.map(([x, y]) => [to[0] + (x - l) / (r - l) * (to[1] - to[0]), to[2] + (y - t) / (b - t) * (to[3] - to[2])]);
  showZone();
});
$("#grips").addEventListener("pointerup", () => {
  const done = stroke;
  stroke = null;
  if (!done?.outline) return showZone();
  const { shape, panel, ...place } = zoneFrom(done.outline, done.bare);
  changeZone({ x: undefined, y: undefined, points: undefined, columns: undefined, ...place, panel }, 0);
  buildPanel();
});
$("#grips").addEventListener("pointercancel", () => { stroke = null; showZone(); });

/** The two ends of a zone along an axis, to type them exactly. */
function endsField(label, side) {
  const key = side ? "y" : "x", zone = zonesHere()[zoneAt];
  if (!zone[key]) return null;
  const inputs = zone[key].map((v, i) => el("input", { type: "text", inputMode: "decimal", value: levelOut(v), "aria-label": `${label}, ${i ? "à" : "de"}`,
    onchange: () => {
      const typed = inputs.map(input => levelIn(input.value)), frame = frameOf(zone);
      if (typed.includes(null) || typed[0] === typed[1] || frame?.log[side] && Math.min(...typed) <= 0) {
        inputs[i].value = levelOut(zonesHere()[zoneAt][key][i]);
        return say("Il faut deux nombres différents" + (frame?.log[side] ? ", au-dessus de zéro." : "."));
      }
      if (`${typed}` !== `${zonesHere()[zoneAt][key]}`) changeZone({ [key]: typed }, 0);
    } }));
  return el("div", { className: "field" }, el("div", { className: "label" }, label), el("div", { className: "ends" }, inputs[0], "à", inputs[1]));
}

const zoneName = (zone, i) => zone.name || `${PENS.find(p => p[1] === (zone.shape === "box" ? zone.x ? zone.y ? "box" : "up" : "across" : zone.shape))[0]} ${i + 1}`;

function zoneCard() {
  const i = zoneAt, zone = zonesHere()[i], frame = frameOf(zone), panel = places?.panels[places.frames.indexOf(frame)];
  const levels = !!places?.frames[0]?.columns, gone = el("p", { className: "note" }, "Cette zone n’est pas sur la figure en ce moment : son panneau ou sa colonne n’y est plus.");
  sync.push(() => { gone.hidden = !places || places.zones[i] !== false; });
  const colors = el("div", { className: "inks" }), custom = el("input", { type: "color", value: zone.color, "aria-label": "Autre couleur", title: "Autre couleur",
    oninput: () => { ink.color = custom.value; changeZone({ color: custom.value }); paint(); } });
  const paint = () => colors.replaceChildren(...INKS.map(([label, color]) => {
    const button = el("button", { type: "button", title: label, "aria-label": label, "aria-pressed": zonesHere()[i].color.toUpperCase() === color, onclick: () => {
      ink.color = custom.value = color;
      changeZone({ color }, 0);
      paint();
    } });
    button.style.background = color;
    return button;
  }), custom);
  paint();
  const place = field("Place du nom", select([["En haut", "top"], ["Au milieu", "middle"], ["En bas", "bottom"]], zone.place || "top", v => changeZone({ place: v }, 0)));
  place.hidden = !zone.name;
  const edge = el("input", { type: "checkbox", checked: !!zone.edge, onchange: () => changeZone({ edge: edge.checked }, 0) });
  return [
    el("div", { className: "who" }, el("div", {}, el("h3", {}, "Zone surlignée"), el("button", { className: "link", onclick: () => openZone(null) }, "Fermer")),
      el("p", {}, "Tire les carrés pour la redimensionner, le rond pour la déplacer.")),
    gone,
    el("div", { className: "field" }, el("div", { className: "label" }, "Couleur"), colors),
    range("Opacité", zone.alpha, [0.05, 1, 0.05], v => { ink.alpha = v; changeZone({ alpha: v }, 120); }, percent),
    field("Nom écrit dans la zone", el("input", { type: "text", maxLength: 200, value: zone.name || "", placeholder: "Aucun",
      oninput: e => { place.hidden = !e.target.value; changeZone({ name: e.target.value || undefined }, 300); } })),
    place,
    el("div", { className: "field" }, el("label", { className: "check" }, edge, "Contour")),
    // no exact values where an axis has none to read: a triangle, the elements of a spider
    panel?.[0] && !panel[2] ? endsField(panel[0], 0) : null, levels || panel?.[1] ? endsField(levels ? "Niveaux" : panel[1], 1) : null,
    el("div", { className: "field" }, el("div", { className: "both" }, el("button", { className: "plain", onclick: startMarking }, "Une autre zone"),
      el("button", { className: "link", onclick: () => {
        change({ zones: { ...settings.zones, [current]: zonesHere().filter((_, j) => j !== i) } }, 0, null);
        openZone(null);
      } }, "Supprimer"))),
  ];
}

/** The zones of this figure, to find them again: those of a log are not opened by a click. */
function zonesFold() {
  const list = el("ul", { className: "zones" });
  sync.push(() => list.replaceChildren(...zonesHere().map((zone, i) => {
    const swatch = el("i");
    swatch.style.background = zone.color;
    return el("li", {}, el("button", { type: "button", onclick: () => openZone(i) }, swatch,
      el("span", {}, zoneName(zone, i), places?.zones[i] === false ? el("small", {}, " (pas sur la figure en ce moment)") : null)));
  })));
  const node = fold("Zones surlignées", list, el("div", { className: "field" }, el("button", { className: "plain", onclick: startMarking }, "Surligner une zone")));
  if (zonesHere().length) node.open = true;
  return node;
}

// ── Files ────────────────────────────────────────────────────────────────────

const TYPES = { pdf: "application/pdf", png: "image/png", svg: "image/svg+xml", eps: "application/postscript",
                zip: "application/zip", json: "application/json", csv: "text/csv" };
const plainName = name => name.replaceAll("₂", "2").normalize("NFKD").replace(/[^\x00-\x7f]/g, "")
  .replace(/\W+/g, "_").replace(/^_|_$/g, "");

function save(content, name) {
  const url = URL.createObjectURL(new Blob([content], { type: TYPES[name.split(".").pop()] }));
  el("a", { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
}

async function whileBusy(button, text, work) {
  const label = button.textContent;
  button.disabled = true;
  button.textContent = text;
  try { await work(button); } catch (e) { say(`Le fichier n’a pas pu être préparé : ${e.message}`); }
  button.disabled = false;
  button.textContent = label;
}

const canCopy = Boolean(window.ClipboardItem && navigator.clipboard?.write);

function copyButton() {
  return el("button", { className: "plain", title: "Copier la figure, pour la coller dans un document", onclick: e =>
    whileBusy(e.currentTarget, "…", async () => {
      // Safari wants the promise, not its result
      const png = ask("draw", { name: current, settings: JSON.stringify(settings), fmt: "png", dpi: settings.dpi })
        .then(content => new Blob([content], { type: "image/png" }));
      await navigator.clipboard.write([new ClipboardItem({ "image/png": png })]);
      say("Figure copiée : colle-la dans ton document.");
    }) }, "Copier");
}

function showDownloads(possible) {
  $("#downloads").replaceChildren(...(possible && canCopy ? [copyButton()] : []), ...(possible ? settings.formats : []).map(fmt =>
    el("button", { className: "plain", title: `Télécharger en ${fmt.toUpperCase()}`, onclick: e =>
      whileBusy(e.currentTarget, "…", async () => {
        const name = current;
        save(await ask("draw", { name, settings: JSON.stringify(settings), fmt, dpi: settings.dpi }),
             `${plainName(name)}.${fmt}`);
      }) }, fmt.toUpperCase())));
}

$("#all").onclick = e => {
  if (!settings.formats.length) return say("Choisis au moins un format, dans « Fichiers ».");
  whileBusy(e.currentTarget, "Préparation…", async button => {
    onProgress = (done, total) => { button.textContent = `${done} sur ${total}`; };
    save(await ask("archive", { settings: JSON.stringify(settings) }), "figures.zip");
  });
};

// ── Several figures on one page ──────────────────────────────────────────────

let plateAt = 0, plateDrawn = "";

/** Not change(): the figure behind stays the same. */
function changePlate(patch, wait = 0) {
  remember(Object.keys(patch).join());
  Object.assign(settings, patch);
  keepWork();
  if (!("plate_text" in patch)) plateControls();
  clearTimeout(pause);
  pause = setTimeout(drawPlate, wait);
}

async function drawPlate() {
  const [img, said] = $("#plate .sheet").children, mine = ++plateAt, sent = JSON.stringify(settings);
  const free = () => mine === plateAt && $("#plate").open;
  if (!settings.plate_figures.length) {
    img.hidden = true;
    said.textContent = "Ajoute des figures : elles se rangent toutes seules sur la page.";
    return;
  }
  said.textContent = "Tracé en cours…";
  try {
    const { file, said: { height, least_text: least, most_text: most, missing } } = await ask("plate", { settings: sent, fmt: "png", dpi: 150 });
    if (!free()) return;
    URL.revokeObjectURL(plateDrawn);
    img.src = plateDrawn = URL.createObjectURL(new Blob([file], { type: "image/png" }));
    img.hidden = false;
    const mm = v => v.toLocaleString(english ? "en" : "fr", { maximumFractionDigits: 1 });
    said.textContent = [`${mm(settings.plate_width / 10)} × ${mm(height / 10)} cm une fois imprimée, textes de ${mm(least)} à ${mm(most)} points.`,
      height > 260 && "C’est plus haut qu’une page A4 : enlève des figures ou mets-en plus par ligne.",
      missing.length && `Impossible avec ces données : ${missing.map(figureName).join(", ")}.`].filter(Boolean).join(" ");
  } catch (e) {
    if (free()) { img.hidden = true; said.textContent = `La planche n’a pas pu être tracée : ${e.message}`; }
  }
}

function plateControls() {
  const chosen = settings.plate_figures, possible = info.diagrams.filter(d => !d.why && !chosen.includes(d.name));
  const move = (i, by) => {
    const next = [...chosen];
    next.splice(i + by, 0, ...next.splice(i, 1));
    changePlate({ plate_figures: next });
    ($(`#plate li:nth-child(${i + by + 1}) button[data-by="${by}"]:enabled`) || $(`#plate li:nth-child(${i + by + 1}) button:enabled`)).focus();
  };
  const add = el("select", { id: "plate-add", onchange: () => { if (add.value) changePlate({ plate_figures: [...chosen, add.value] }); $("#plate-add").focus(); } },
    el("option", { value: "" }, chosen.length ? "Ajouter une figure…" : "Choisir une figure…"),
    ...menuOf(possible));
  const one = (label, key, choices) => field(label, select(choices, settings[key], v => changePlate({ [key]: v })));
  const text = range("Taille des textes et des points", settings.plate_text, [1, 2, 0.1], v => changePlate({ plate_text: v }, 250), v => `× ${v.toLocaleString(english ? "en" : "fr")}`);
  $("#plate .choices").replaceChildren(
    el("ol", {}, ...chosen.map((name, i) => el("li", {}, el("span", {}, figureName(name)),
      el("button", { "data-by": -1, disabled: !i, title: "Monter", ariaLabel: `Monter ${figureName(name)}`, onclick: () => move(i, -1) }, "↑"),
      el("button", { "data-by": 1, disabled: i === chosen.length - 1, title: "Descendre", ariaLabel: `Descendre ${figureName(name)}`, onclick: () => move(i, 1) }, "↓"),
      el("button", { title: "Enlever", ariaLabel: `Enlever ${figureName(name)}`, onclick: () => { changePlate({ plate_figures: chosen.filter(n => n !== name) }); $("#plate-add").focus(); } }, "×")))),
    el("label", { htmlFor: "plate-add", className: "unseen" }, "Ajouter une figure"), add,
    el("div", { className: "two" },
      one("Par ligne", "plate_columns", [1, 2, 3, 4].map(n => [String(n), n])),
      one("Lettres", "plate_letters", [["Aucune", null], ...options.plate_letters.map(l => [l, l])])),
    one("Largeur imprimée", "plate_width", options.plate_widths),
    text,
    el("label", { className: "check" }, el("input", { type: "checkbox", checked: settings.plate_titles, onchange: e => changePlate({ plate_titles: e.target.checked }) }), "Garder les titres des figures"),
    el("div", { className: "end" }, ...["pdf", "png", "svg"].map(fmt => el("button", { className: "plain", disabled: !chosen.length, title: `Télécharger en ${fmt.toUpperCase()}`, onclick: e =>
      whileBusy(e.currentTarget, "…", async () => save((await ask("plate", { settings: JSON.stringify(settings), fmt, dpi: settings.dpi })).file, `${tr("planche")}.${fmt}`)) }, fmt.toUpperCase())),
      el("button", { className: "main", onclick: () => $("#plate").close() }, "Fermer")));
}

$("#plate-open").onclick = () => {
  if (!settings.plate_figures.length && !info.diagrams.find(d => d.name === current).why) {
    Object.assign(settings, { plate_figures: [current] });
    keepWork();
  }
  plateControls();
  $("#plate").showModal();
  drawPlate();
};

// ── The whole table at once ──────────────────────────────────────────────────

const ANALYSES = { names: ["Noms des roches", showNames], review: ["Contrôle des valeurs", showReview], balance: ["Bilan de masse", showBalance], formulas: ["Formules des minéraux", showFormulas], durations: ["Durées de diffusion", showDurations], spike: ["Dilution isotopique", showSpike] };
let analysis = null, analysisAt = 0;                    // the one shown, and how many were asked for

function showAnalysis(key) {
  analysis = key;
  const names = info.analyses, mine = ++analysisAt, body = $("#analysis");
  $("#analyses .seg").hidden = names.length < 2;
  $("#analyses .seg").replaceChildren(...names.map(n => el("button", { "aria-pressed": n === key, onclick: () => showAnalysis(n) }, ANALYSES[n][0])));
  body.replaceChildren(el("p", {}, "Calcul en cours…"));
  const put = (...content) => { if (mine === analysisAt) { body.replaceChildren(...content.filter(Boolean)); body.scrollTop = 0; } };
  ANALYSES[key][1](put).catch(e => put(el("p", { className: "error" }, e.message)));
}
$("#analyses-open").onclick = () => {
  $("#analyses").showModal();
  showAnalysis(info.analyses.includes(analysis) ? analysis : info.analyses[0]);
};
$("#analyses-close").onclick = () => $("#analyses").close();

/** To what a line is about: the point on the figure, or the figure of a column. */
const goTo = (label, title, act) => el("button", { className: "link", title, onclick: () => { $("#analyses").close(); act(); } }, label);
const toPoint = (label, row) => goTo(label || "?", "Choisir ce point", () => pick([row]));
const toFigure = name => { const known = info.diagrams.find(d => d.name === name && !d.why); return known ? goTo(figureName(name), "Voir cette figure", () => choose(name)) : figureName(name); };

/** A long table, its first lines only; the file has them all. */
function longTable({ head, rows, ids, file }, name, cell = c => c, heading = h => h) {
  const shown = rows.slice(0, 200);
  return [
    el("p", {}, rows.length > shown.length ? `Les ${shown.length} premières lignes sur ${rows.length}. ` : null,
      el("button", { className: "link", onclick: () => save(file, `${tr(name)}.csv`) }, "Télécharger (.csv)")),
    el("div", { className: "wide long" }, el("table", {}, el("thead", {}, el("tr", {}, ...head.map(h => el("th", {}, heading(h))))),
      el("tbody", {}, ...shown.map((r, i) => el("tr", {}, ...r.map((c, j) => el("td", {}, j === 1 && ids ? toPoint(c, ids[i]) : cell(c, j)))))))),
  ];
}

async function showNames(put, kind) {
  const found = await ask("classes", { settings: JSON.stringify(settings), kind });
  const doubtful = found.rows.reduce((n, r) => n + r.some(c => Array.isArray(c) && c[1] !== null && c[1] < 70), 0);
  const cell = c => !Array.isArray(c) ? c : c[1] === null || c[1] >= 95 ? c[0] : el("span", { className: c[1] < 70 ? "unsure" : "" }, el("span", {}, c[0]), ` ${c[1]} %`);
  put(
    el("div", { className: "asked" }, field("Roches", select([["Magmatiques", "igneous"], ["Sédimentaires", "sedimentary"]], found.kind, k => showNames(put, k)))),
    el("p", {}, found.given ? "Le nom de chaque roche dans chaque diagramme. Le pourcentage est la part des tirages qui restent dans le même champ quand les valeurs varient selon leurs erreurs."
      : "Le nom de chaque roche dans chaque diagramme. Le pourcentage est la part des tirages qui restent dans le même champ quand les valeurs varient selon leurs erreurs. Ton tableau n’en donne pas : 1 % pour les oxydes et 5 % pour les traces."),
    doubtful ? el("p", {}, `${plural(doubtful, "roche")} près d’une limite, en jaune : un nom y tient à moins de 70 %.`) : null,
    ...longTable(found, "noms_des_roches", cell, h => found.figures.includes(h) ? toFigure(h) : h));
}

const factor = n => n >= 1 ? `${n.toLocaleString(english ? "en" : "fr")} fois trop fortes` : `${Math.round(1 / n).toLocaleString(english ? "en" : "fr")} fois trop faibles`;

async function showReview(put, kind = null) {
  const found = await ask("review", { settings: JSON.stringify(settings), kind });
  put(
    el("div", { className: "asked" }, field("Comparer aux roches publiées", select([["Toutes", null], ...options.published], kind, k => showReview(put, k)))),
    ...found.units.map(([name, times]) => el("div", { className: "alarm" }, el("p", {}, el("b", { translate: false }, name), ` : les valeurs sont environ ${factor(times)}. L’unité de la colonne est sans doute mal lue.`),
      el("button", { className: "plain", onclick: () => { $("#analyses").close(); showReading(); } }, "Corriger l’unité"))),
    el("p", {}, found.compared ? `Comparaison de ${plural(found.compared, "analyse")} aux roches publiées de même SiO₂ (± 2,5 %). Le rang dit quelle part de ces roches a une valeur plus basse : une valeur ressort sous 0,5 % ou au-dessus de 99,5 %.`
      : "Aucune analyse n’a de SiO₂ et d’autres éléments à comparer."),
    ...(found.rows.length ? longTable(found, "valeurs_inhabituelles") : [el("p", {}, el("b", {}, "Rien d’inhabituel."), " Les totaux et les teneurs sont dans la gamme des roches publiées.")]),
    el("p", { className: "note" }, "Une valeur rare n’est pas forcément fausse : un minerai ou un cumulat sort aussi de la gamme."));
}

async function showFormulas(put, doubtful = false) {
  const found = await ask("formulas", { settings: JSON.stringify(settings) });
  const odd = found.rows.filter(r => r.at(-1)).length;
  put(el("p", {}, `${plural(found.rows.length, "analyse")} : le minéral reconnu, les cations par formule, Fe²⁺ et Fe³⁺ par équilibre des charges, et les pôles.`),
    odd ? el("p", {}, `${plural(odd, "analyse")} à vérifier, voir la dernière colonne. `,
      el("button", { className: "link", onclick: () => showFormulas(put, !doubtful) }, doubtful ? "Voir toutes les analyses" : "Ne voir que celles-là")) : null,
    ...longTable(doubtful ? { ...found, rows: found.rows.filter(r => r.at(-1)), ids: found.ids.filter((_, i) => found.rows[i].at(-1)) } : found, "formules_des_mineraux"));
}

// The spike of the laboratory, kept in this browser from one time to the next: nothing of the samples
let spike = null;
const SPIKE_KEPT = ["element", "tracer", "reference", "content", "unit", "tracer_share", "reference_share", "ratio", "error", "blank", "standard_measured", "standard_true"];
const isotope = (mass, element) => `${String(mass).replace(/\d/g, d => "⁰¹²³⁴⁵⁶⁷⁸⁹"[d])}${element}`;

let guessed = null;                                     // the table for which one or two isotopes was chosen
let spikeKind = "one";                                  // "one" isotope added, for a content, or "two", for a fractionation
const spikeKinds = (put, alone) => el("div", { className: "seg spike-kinds" }, ...[["one", "Un isotope : la teneur"], ["two", "Double spike : le fractionnement"]].map(([kind, label]) =>
  el("button", { type: "button", "aria-pressed": kind === spikeKind, onclick: () => { spikeKind = kind; showSpike(put, alone).catch(e => put(el("p", { className: "error" }, e.message))); } }, label)));
const typedNumber = v => v === "" || v == null ? null : Number.isFinite(commaNumber(v)) ? commaNumber(v) : null;
/** An area with a line per sample: its name, then `count` numbers. rows: those there; onrows: gets what is written */
const spikeLines = (rows, count, placeholder, onrows) => el("textarea", { placeholder, spellcheck: false,
  value: rows.map(row => row.map(v => v == null ? "" : typeof v === "number" ? decimal(v) : v).join(" ; ").replace(/( ; )+$/, "")).join("\n"),
  oninput: e => onrows(e.currentTarget.value.split("\n").map(line => line.trim().split(/\s*[;\t]\s*/)).filter(cells => cells.length > 1 && cells[0])
    .map(([first, ...cells]) => [first, ...Array.from({ length: count }, (_, k) => typedNumber(cells[k]?.trim()))])) });
/** A number of how[key], `later` once it is typed */
const spikeNumber = (how, key, later, props = {}) => el("input", { type: "text", inputMode: "decimal", value: how[key] == null ? "" : decimal(how[key]), oninput: e => {
  const value = commaNumber(e.currentTarget.value.trim());
  e.currentTarget.setAttribute("aria-invalid", Number.isNaN(value));
  if (Number.isNaN(value)) return;
  how[key] = value;
  later();
}, ...props });

const otherSpike = { standard_measured: null, standard_true: null, known_rows: [] };      // what goes with the isotopes
let twin = null;                                        // the double spike and what was measured with it
/** Double spike: how much to add, then the fractionation of each sample against the standard. */
async function showDouble(put, alone) {
  const can = await ask("doubling", { alone }), from = alone ? null : table?.id;
  const fresh = element => ({ element, isotopes: [...can.elements[element].usual], shares: [null, null, null, null], content: null });
  if (!twin) {
    let kept = {};
    try { kept = JSON.parse(localStorage.getItem("doublespike")) ?? {}; } catch { /* a private window */ }
    twin = { ...fresh("Fe"), standard: "", ...(kept.element in can.elements && kept.isotopes?.length === 4 ? kept : {}), rows: [] };
  }
  if (twin.from && twin.from !== from) twin.rows = [];
  if (can.columns && twin.from !== from) {
    const { element, isotopes, rows } = can.columns;
    if (element !== twin.element || isotopes.join() !== twin.isotopes.join()) Object.assign(twin, fresh(element), { isotopes });
    Object.assign(twin, { rows, from });
  } else if (!twin.rows.length) twin.from = null;
  const how = twin, form = el("div", { className: "laser" }), result = el("div", { className: "spiked doubled" }), planned = el("div", { className: "wide", ariaLive: "polite" }), pairs = el("div", { className: "wide" });
  let wait, asked = 0;
  const later = () => { clearTimeout(wait); wait = setTimeout(work, 350); };
  const draw = () => {
    const own = can.elements[how.element], name = mass => isotope(mass, how.element), below = how.isotopes[0];
    const masses = own.isotopes.filter(([, share]) => share > 0).map(([mass, share]) => [`${how.element}-${mass} (${decimal(share)} %)`, mass]);
    const ratios = how.isotopes.slice(1).map(mass => `${name(mass)}/${name(below)}`).join(" ; ");
    const again = () => { draw(); later(); };
    const share = k => el("input", { type: "text", inputMode: "decimal", value: how.shares[k] == null ? "" : decimal(how.shares[k]), oninput: e => {
      const value = commaNumber(e.currentTarget.value.trim());
      e.currentTarget.setAttribute("aria-invalid", Number.isNaN(value));
      if (!Number.isNaN(value)) { how.shares[k] = value; later(); }
    } });
    pairs.replaceChildren(el("button", { type: "button", className: "link", onclick: async e => {
      const element = how.element;
      e.currentTarget.disabled = true;
      e.currentTarget.textContent = tr("Calcul en cours…");
      const found = await ask("spike_pairs", { element });
      if (element !== how.element) return;
      pairs.replaceChildren(el("table", {}, el("thead", {}, el("tr", {}, ...["Isotopes à ajouter", "Mesurer", "Part du premier dans le spike (%)", "Spike dans le mélange (%)", `2σ sur δ${isotope(own.delta[0], element)} (‰)`].map(h => el("th", {}, h)))),
        el("tbody", {}, ...found.map(line => el("tr", {}, ...line.map(c => el("td", {}, c)))))), el("p", { className: "note" }, "Pour des isotopes purs, sans compter leur prix ni les interférences."));
    } }, "Pas encore de double spike ? Comparer les paires d’isotopes"));
    form.replaceChildren(
      field("Élément", select(Object.keys(can.elements).map(e => [e, e]), how.element, element => { Object.assign(how, fresh(element), { rows: [] }); again(); }, { translate: false })),
      pairs,
      el("h3", { className: "wide" }, "Composition du double spike"),
      ...how.isotopes.flatMap((mass, k) => [
        field(k ? `Isotope ${k + 1}` : "Isotope sous la barre des rapports", select(masses, mass, picked => {
          const other = how.isotopes.indexOf(picked);      // already one of the four: they change places
          if (other >= 0) { [how.isotopes[other], how.shares[other]] = [mass, how.shares[k]]; }
          how.isotopes[k] = picked;
          how.shares[k] = null;
          again();
        })),
        field(`${name(mass)} dans le spike (% des atomes)`, share(k))]),
      el("h3", { className: "wide" }, "Combien de spike ajouter"),
      planned,
      el("h3", { className: "wide" }, "Fractionnement après la mesure"),
      field("Nom du standard", el("input", { type: "text", value: how.standard, placeholder: "IRMM", oninput: e => { how.standard = e.currentTarget.value; later(); } }), { hint: "Les lignes dont le nom contient ce texte donnent le zéro de δ." }),
      field(`Teneur du spike (µg de ${how.element} par g)`, spikeNumber(how, "content", later), { hint: "Facultatif : avec les masses, chaque échantillon a aussi sa teneur." }),
      el("div", { className: "field wide" }, el("label", {}, `Nom ; ${ratios} ; échantillon (g) ; spike (g)`, spikeLines(how.rows, 5, "BIR-1 ; 0,412 ; 1,835 ; 1,606", rows => { how.rows = rows; later(); })),
        el("p", {}, can.columns && how.from ? `Lu dans ton tableau : ${can.columns.columns.join(", ")}.` : "Tu peux coller ces colonnes depuis un tableur. Les masses sont facultatives."),
        el("p", {}, "Donne les rapports bruts, corrigés des interférences et du blanc : le biais de masse est calculé ici.")));
  };
  const work = async () => {
    try { localStorage.setItem("doublespike", JSON.stringify(Object.fromEntries(["element", "isotopes", "shares", "content", "standard"].map(k => [k, how[k]])))); } catch { /* a private window */ }
    const mine = ++asked;
    let found;
    try { found = await ask("doubled", { how }); } catch (e) {
      if (mine === asked) { planned.replaceChildren(el("p", { className: "note" }, `${e.message.replace(/\.$/, "")}.`)); result.replaceChildren(); }
      return;
    }
    if (mine !== asked) return;
    const short = (v, digits = 3) => decimal(+v.toPrecision(digits)), share = v => `${decimal(Math.round(100 * v))} %`, { plan, standards } = found;
    planned.replaceChildren(
      el("p", {}, "Vise ", el("b", {}, share(plan.proportion)), ` de ${how.element} venant du spike, en moles. Entre ${share(plan.low)} et ${share(plan.high)}, l’erreur ne grandit pas de plus d’un quart.`),
      el("table", {}, el("thead", {}, el("tr", {}, ...["Part du spike", `2σ sur δ${isotope(found.delta[0], how.element)} (‰)`].map(h => el("th", {}, h)))),
        el("tbody", {}, ...plan.table.map(([p, error]) => el("tr", {}, el("td", {}, share(p)), el("td", {}, error == null ? "" : short(error, 2)))))),
      el("p", { className: "note" }, "Erreur minimale, celle du comptage et du bruit des amplificateurs, pour 10 V en tout pendant 8 minutes."));
    result.replaceChildren(...(found.rows.length ? [
      el("p", {}, !standards.count ? "Aucun standard dans la liste : δ est donné contre la composition moyenne de la nature, et son zéro n’est pas celui de ton laboratoire."
        : standards.spread == null ? `Zéro : la moyenne de ${standards.count} standard${standards.count > 1 ? "s" : ""}. Il en faut trois pour connaître la reproductibilité.`
          : `Zéro : la moyenne de ${standards.count} standards. Leur reproductibilité est de ± ${short(standards.spread, 2)} ‰ (2 écarts-types).`),
      ...longTable(found, "double_spike")] : []));
  };
  draw();
  put(spikeKinds(put, alone), el("p", {}, "Deux isotopes ajoutés, quatre mesurés : le calcul sépare le fractionnement de l’échantillon de celui de l’instrument, même si une partie de l’élément est perdue en chimie. Méthode de Rudge et al. (2009), loi exponentielle."), form, result);
  work();
}

/** Isotope dilution: how much spike to weigh, then the contents. alone: without the open table. */
async function showSpike(put, alone = false) {
  if (spikeKind === "two") return showDouble(put, alone);
  const can = await ask("spiking", { alone }), from = alone ? null : table?.id;
  if (can.double && guessed !== from) { guessed = from; spikeKind = "two"; return showDouble(put, alone); }
  if (!spike) {
    let kept = {};
    try { kept = JSON.parse(localStorage.getItem("spike")) ?? {}; } catch { /* a private window */ }
    if (!(kept.element in can.elements)) kept = {};
    spike = { element: "Sm", content: null, unit: "element", tracer_share: null, reference_share: null, ratio: null, error: null, blank: null, ...kept, ppm: null, sample: null, known: null, known_rows: [], rows: [] };
    [spike.tracer, spike.reference] = kept.tracer ? [kept.tracer, kept.reference] : can.elements[spike.element].usual;
  }
  // the rows of another table are not those of this one; those typed by hand stay
  if (spike.from && spike.from !== from) spike.rows = [];
  if (can.columns && spike.from !== from) {
    const [element, tracer, reference] = can.columns.pair;
    if (element !== spike.element || tracer !== spike.tracer || reference !== spike.reference)
      Object.assign(spike, { element, tracer, reference, content: null, tracer_share: null, reference_share: null, ratio: null, ...otherSpike });
    spike.rows = can.columns.rows;
    spike.from = from;
  } else if (!spike.rows.length) spike.from = null;
  const how = spike, form = el("div", { className: "laser" }), result = el("div", { className: "spiked" });
  // the form may be open here and still there, closed, in the other window: no name of its own is enough to find a part of it
  const planned = el("div", { className: "wide", ariaLive: "polite" }), checked = el("div", { className: "spiked" }), written = `spike-rows-${Date.now()}`;
  let wait, asked = 0;
  const later = () => { clearTimeout(wait); wait = setTimeout(work, 350); };
  const number = (key, props) => spikeNumber(how, key, later, props);
  const draw = () => {
    const own = can.elements[how.element], name = mass => isotope(mass, how.element), [spiked, other] = [name(how.tracer), name(how.reference)];
    const plain = mass => `${how.element}-${mass}`;          // a list has no exponents of its own
    const masses = own.isotopes.map(([mass, share]) => [`${plain(mass)} (${share ? `${decimal(share)} %` : tr("artificiel")})`, mass]);
    const natural = own.isotopes.find(([mass]) => mass === how.tracer)[1] / own.isotopes.find(([mass]) => mass === how.reference)[1];
    const again = change => { Object.assign(how, change); draw(); later(); };
    form.replaceChildren(
      field("Élément", select(Object.keys(can.elements).map(e => [e, e]), how.element, element => {
        const [tracer, reference] = can.elements[element].usual;
        again({ element, tracer, reference, content: null, tracer_share: null, reference_share: null, ratio: null, ...otherSpike });
      }, { translate: false })),
      field("Isotope ajouté (traceur)", select(masses, how.tracer, tracer => again({ tracer, tracer_share: null, ratio: null, ...otherSpike }))),
      field("Isotope de référence", select(masses.filter(([, mass]) => own.isotopes.find(i => i[0] === mass)[1] > 0), how.reference, reference => again({ reference, reference_share: null, ratio: null, ...otherSpike }))),
      field("Teneur du spike", number("content"), { hint: "Celle de la solution de spike, sur son certificat ou d’après ton calibrage." }),
      field("Elle est donnée en", select([[`µg de ${how.element} par g`, "element"], [`µg de ${plain(how.tracer)} par g`, "isotope"], [`nmol de ${plain(how.tracer)} par g`, "nmol"]], how.unit, unit => { how.unit = unit; later(); })),
      field(`${spiked} dans le spike (% des atomes)`, number("tracer_share")),
      field(`${other} dans le spike (% des atomes)`, number("reference_share")),
      el("details", { className: "wide", open: [how.ratio, how.error, how.blank].some(v => v != null) }, el("summary", {}, "Échantillon radiogénique, blanc, erreur du spike"),
        el("div", { className: "laser" },
          field(`${spiked}/${other} de l’échantillon`, number("ratio", { placeholder: decimal(+natural.toPrecision(5)) }), { hint: "Vide : celui de la nature. À donner pour un plomb, un strontium ou un osmium radiogénique." }),
          field(`Blanc de ${how.element} (ng)`, number("blank", { placeholder: "0" })),
          field("Erreur sur la teneur du spike (%, 2σ)", number("error", { placeholder: "0" })))),
      el("details", { className: "wide", open: how.known_rows.length > 0 }, el("summary", {}, "Étalonner le spike avec une solution connue"),
        el("div", { className: "laser" },
          field(`Teneur de la solution connue (µg de ${how.element} par g)`, number("known"), { hint: "Une solution de composition isotopique naturelle, par exemple un standard gravimétrique." }),
          el("div", { className: "field wide" }, el("label", {}, `Mélange ; solution connue (g) ; spike (g) ; ${spiked}/${other} mesuré ; son erreur (%, 2σ)`,
            spikeLines(how.known_rows, 4, "M1 ; 0,5012 ; 0,4023 ; 5,8721 ; 0,02", rows => { how.known_rows = rows; later(); }))),
          el("div", { className: "wide" }, checked))),
      el("h3", { className: "wide" }, "Combien de spike ajouter"),
      field(`${how.element} attendu dans l’échantillon (ppm)`, number("ppm")),
      field("Masse de l’échantillon (g)", number("sample", { placeholder: "0,1" })),
      planned,
      el("h3", { className: "wide" }, "Teneurs après la mesure"),
      el("div", { className: "field wide" }, el("label", { htmlFor: written }, `Nom ; échantillon (g) ; spike (g) ; ${spiked}/${other} mesuré ; son erreur (%, 2σ)`),
        Object.assign(spikeLines(how.rows, 4, "GR-1 ; 0,1002 ; 0,3518 ; 2,8514 ; 0,02", rows => { how.rows = rows; later(); }), { id: written }),
        el("p", {}, can.columns ? `Lu dans ton tableau : ${can.columns.columns.join(", ")}.` : "Tu peux coller ces colonnes depuis un tableur."),
        el("p", {}, "Donne un rapport déjà corrigé des interférences. Sans standard ci-dessous, il doit aussi être corrigé du biais de masse.")),
      el("details", { className: "wide", open: how.standard_measured != null }, el("summary", {}, "Corriger le biais de masse avec un standard"),
        el("div", { className: "laser" },
          field(`${spiked}/${other} mesuré sur le standard, sans spike`, number("standard_measured"), { hint: "Mesuré pendant la même séance. Chaque rapport, étalonnage compris, est corrigé du même facteur. Laisse vide si tes rapports sont déjà corrigés." }),
          field("Son vrai rapport", number("standard_true", { placeholder: natural ? decimal(+natural.toPrecision(5)) : "" }), { hint: natural ? "Vide : celui de la nature." : "Ce traceur n’existe pas dans la nature : prends un standard qui en contient." }))));
  };
  const work = async () => {
    try { localStorage.setItem("spike", JSON.stringify(Object.fromEntries(SPIKE_KEPT.map(k => [k, how[k]])))); } catch { /* a private window */ }
    const mine = ++asked;
    let found;
    if (how.known_rows.length) ask("calibrated", { how }).then(({ content, error, count, ...lines }) => {
      if (mine !== asked) return;
      const unit = how.unit === "nmol" ? `nmol de ${how.element}-${how.tracer} par g` : `µg de ${how.unit === "isotope" ? `${how.element}-${how.tracer}` : how.element} par g`;
      checked.replaceChildren(...(content == null ? [] : [el("p", {}, "Teneur du spike : ", el("b", {}, decimal(+content.toPrecision(5))), ` ${unit}${error == null ? "" : ` ± ${decimal(+error.toPrecision(2))}`}. `,
        el("button", { type: "button", className: "link", onclick: () => { how.content = content; if (error != null) how.error = +(100 * error / content).toPrecision(2); draw(); later(); } }, "Prendre cette teneur")),
      el("p", { className: "note" }, count > 1 ? `Moyenne de ${count} mélanges, erreur à 95 % d’après leur dispersion.` : "Un seul mélange : fais-en plusieurs, avec des doses différentes, pour connaître l’erreur.")]),
      el("div", { className: "wide" }, el("table", {}, el("thead", {}, el("tr", {}, ...lines.head.map(h => el("th", {}, h)))), el("tbody", {}, ...lines.rows.map(r => el("tr", {}, ...r.map(c => el("td", {}, c))))))));
    }, e => { if (mine === asked) checked.replaceChildren(el("p", { className: "note" }, `${e.message.replace(/\.$/, "")}.`)); });
    else checked.replaceChildren();
    try { found = await ask("spiked", { how }); } catch (e) {
      if (mine === asked) { planned.replaceChildren(el("p", { className: "note" }, `${e.message.replace(/\.$/, "")}.`)); result.replaceChildren(); }
      return;
    }
    if (mine !== asked) return;
    const short = (v, digits = 3) => v == null ? "" : decimal(+v.toPrecision(digits)), mass = grams => grams < 0.1 ? `${short(grams * 1000)}\u00a0mg` : `${short(grams)}\u00a0g`;
    const { plan } = found;
    planned.replaceChildren(...(plan ? [
      el("p", {}, "Ajoute ", el("b", {}, mass(plan.dose)), ` de solution de spike. Le mélange aura un rapport ${isotope(how.tracer, how.element)}/${isotope(how.reference, how.element)} de ${short(plan.ratio, 4)}, et l’erreur de la mesure sera multipliée par ${short(plan.amplification)}.`),
      el("p", {}, plan.low && plan.high ? `Entre ${mass(plan.low)} et ${mass(plan.high)}, elle ne grandit pas de plus d’un quart.` : plan.low ? `Au-dessus de ${mass(plan.low)}, elle ne grandit pas de plus d’un quart.` : plan.high ? `Jusqu’à ${mass(plan.high)}, elle ne grandit pas de plus d’un quart.` : ""),
      el("table", {}, el("thead", {}, el("tr", {}, ...["Dose", "Spike", "Rapport du mélange", "Erreur multipliée par"].map(h => el("th", {}, h)))),
        el("tbody", {}, ...plan.table.map(([times, grams, ratio, grown]) => el("tr", { className: times === 1 ? "best" : "" }, el("td", {}, times === 1 ? "La meilleure" : `× ${decimal(times)}`), el("td", {}, mass(grams)), el("td", {}, short(ratio, 4)),
          el("td", {}, grown > can.poor ? el("span", { className: "unsure" }, short(grown)) : short(grown))))))]
      : [el("p", { className: "note" }, "Donne la teneur attendue et la masse de l’échantillon.")]));
    result.replaceChildren(...(found.rows.length ? longTable(found, "dilution_isotopique") : []));
  };
  draw();
  put(spikeKinds(put, alone), el("p", {}, "Un échantillon mélangé à une masse connue de spike : le rapport du mélange donne sa teneur. Le calcul reste dans ton navigateur, et ton spike est gardé pour la prochaine fois."), form, result);
  work();
}
$("#spike").onclick = () => {
  const box = el("div", { className: "spike-alone" }, el("p", {}, "Calcul en cours…"));
  dialog(el("h2", {}, "Dilution isotopique"), box);
  showSpike((...content) => box.replaceChildren(...content), true).catch(e => box.replaceChildren(el("p", { className: "error" }, e.message)));
};

async function showDurations(put) {
  const found = await ask("durations", { settings: JSON.stringify(settings) });
  put(el("p", {}, "La durée que chaque cristal a passée à cette température, entre l’arrivée du nouveau magma et le refroidissement. L’intervalle « De » et « À » est à 1σ."),
    el("div", { className: "remarked" }, ...longTable(found, "durees_de_diffusion")),
    el("p", { className: "note" }, "Part du profil : l’erreur sur la durée qui vient de l’ajustement seul. Le reste vient de la température et de l’oxydation, et compte souvent bien plus."),
    el("p", {}, el("button", { className: "link", onclick: () => { $("#analyses").close(); choose(DURATION); } }, "Changer les conditions, sous la figure")));
}

let balanced = {};                                      // {file: what was asked for its balance}
async function showBalance(put) {
  const form = await ask("balance_form", { settings: JSON.stringify(settings) });
  // the crystals of the table when it has some, else ideal ones
  const usualOf = key => form.minerals.find(m => m.key === key).measured ? "measured" : null;
  const usual = () => ({ from: form.from, to: form.to, minerals: Object.fromEntries(["olivine", "clinopyroxene", "plagioclase"].map(key => [key, usualOf(key)])) });
  const keys = new Set(form.poles.flatMap(([, list]) => list.map(([, key]) => key)));
  if (!balanced.from || !keys.has(balanced.from) || !keys.has(balanced.to)) balanced = usual();
  const poles = (label, key) => {
    const node = el("select", { onchange: () => { balanced[key] = node.value; run(); } }, ...form.poles.map(([family, list]) => el("optgroup", { label: family }, ...list.map(([label, value]) => el("option", { value, translate: false }, label)))));
    node.value = balanced[key];
    return field(label, node);
  };
  const minerals = el("div", { className: "minerals" }), out = el("div", {}), best = el("div", {});
  let at = 0;
  const list = () => minerals.replaceChildren(...form.minerals.map(m => {
    const box = el("input", { type: "checkbox", checked: m.key in balanced.minerals, onchange: () => {
      if (box.checked) balanced.minerals[m.key] = usualOf(m.key); else delete balanced.minerals[m.key];
      list();
      run();
    } });
    const own = m.measured && box.checked ? select([[`${tr("Mesuré")}, n = ${m.measured}`, "measured"], [tr("Théorique"), null]], balanced.minerals[m.key] === "measured" ? "measured" : null, v => {
      balanced.minerals[m.key] = v;
      list();
      run();
    }, { ariaLabel: `${tr("Composition")}, ${tr(m.name)}` }) : null;
    const share = m.end && box.checked && balanced.minerals[m.key] !== "measured" && el("input", { type: "number", min: 0, max: 100, step: 1, value: balanced.minerals[m.key] ?? "", placeholder: m.key === "plagioclase" ? tr("libre") : m.share,
      ariaLabel: `${m.end}, ${tr(m.name)}`, oninput: () => {
        balanced.minerals[m.key] = share.value === "" ? null : Math.min(100, Math.max(0, +share.value));
        run(300);
      } });
    return el("div", {}, el("label", { className: "check" }, box, m.name), own, share ? el("label", { className: "end-member" }, el("span", { translate: false }, m.end), share) : null);
  }));
  const ready = () => ({ settings: JSON.stringify(settings), parent: balanced.from, daughter: balanced.to });
  let wait;
  function run(delay = 0) {
    const mine = ++at;
    best.replaceChildren();
    clearTimeout(wait);
    wait = setTimeout(async () => {
      try {
        const given = Object.fromEntries(Object.entries(balanced.minerals).map(([key, share]) => [key, share ?? (key === "plagioclase" ? null : form.minerals.find(m => m.key === key).share)]));
        if (!Object.keys(given).length) return out.replaceChildren(el("p", {}, "Choisis au moins un minéral."));
        const found = await ask("balance", { ...ready(), minerals: given });
        if (mine === at) out.replaceChildren(...balanceOf(found));
      } catch (e) { if (mine === at) out.replaceChildren(el("p", { className: "error" }, e.message)); }
    }, delay);
  }
  const search = el("button", { className: "plain", onclick: () => whileBusy(search, "Recherche…", async () => {
    const ranked = await ask("best_balances", ready());
    best.replaceChildren(ranked.length ? el("ol", { className: "ranked" }, ...ranked.map(r => el("li", {}, el("button", { className: "link", title: "Prendre ces minéraux", onclick: () => {
      balanced.minerals = Object.fromEntries(r.minerals.map(([key]) => [key, usualOf(key)]));
      list();
      run();
    } }, r.minerals.map(([, name, share]) => `${tr(name)} ${decimal(share)} %`).join(" + ")), el("small", {}, `liquide ${decimal(r.melt)} %, Σr² ${decimal(r.residual)}`))))
      : el("p", {}, "Aucun assemblage ne passe de l’une à l’autre : essaie dans l’autre sens."));
  }) }, "Chercher les meilleurs assemblages");
  list();
  put(el("p", {}, "Quels minéraux retirer de la roche mère pour obtenir la roche fille ? Moindres carrés sur tous les éléments majeurs, ramenés à 100 % sans eau."),
    el("div", { className: "balance" },
      el("div", {}, poles("Roche mère", "from"), poles("Roche fille", "to"),
        el("div", { className: "label" }, "Minéraux"), minerals,
        el("p", { className: "note" }, "Fo et Mg# proposés : à l’équilibre avec la roche mère. Sans valeur, le bilan trouve lui-même An."),
        form.minerals.some(m => m.measured) ? el("p", { className: "note" }, "« Mesuré » prend la moyenne des analyses de ce minéral dans ton tableau. La recherche essaie ces minéraux, avec les oxydes et l’apatite.") : el("p", { className: "note" }, "Ouvre aussi le fichier de tes minéraux à la microsonde : le bilan prendra leur composition mesurée."), search, best),
      out));
  run();
}

function balanceOf(found) {
  const table = (head, rows) => el("div", { className: "wide" }, el("table", {}, el("thead", {}, el("tr", {}, ...head.map(h => el("th", {}, h)))), el("tbody", {}, ...rows.map(r => el("tr", {}, ...r.map(c => el("td", {}, typeof c === "number" ? decimal(c) : c)))))));
  return [
    el("p", { className: "verdict" }, el("b", {}, `${decimal(found.melt)} % de liquide restant`), el("span", {}, `Σr² = ${decimal(found.residual)}`)),
    found.kind === "none" ? el("p", {}, "Aucun de ces minéraux ne passe de la roche mère à la roche fille : essaie dans l’autre sens, ou d’autres minéraux.") : null,
    el("p", { className: "note" }, "Plus la somme des carrés des écarts (Σr²) est petite, mieux le modèle reproduit la roche mère. Un bilan possible n’est pas une preuve : compare-le aux minéraux observés et aux traces."),
    table(["Minéral", "Composition", "% de la roche mère", "% du cumulat"], found.minerals.map(([, name, end, share, x, y, n]) => [name, n ? `${tr("mesuré")} (n = ${n})` : share === null ? "" : `${end}${share}`, x, y])),
    table(["Oxyde", "Mère (%)", "Calculé (%)", "Écart (%)"], found.oxides),
    found.traces.length ? el("details", { className: "fold" }, el("summary", {}, "Coefficients de partage globaux demandés par les traces"),
      el("p", {}, "D = 1 + ln(fille / mère) / ln F, cristallisation fractionnée de Rayleigh avec le F du bilan. Un D négatif demande autre chose que la cristallisation : mélange, contamination ou une autre source."),
      table(["Élément", "D global"], found.traces)) : null,
    el("p", {}, el("button", { className: "link", onclick: () => save(found.file, `${tr("bilan_de_masse")}.csv`) }, "Télécharger (.csv)")),
  ].filter(Boolean);
}

/** The card of a point: the published rocks that look like it. */
function nearField(row) {
  if (!info.analyses.includes("review")) return null;
  const out = el("div", {}), button = el("button", { className: "plain", onclick: () => whileBusy(button, "Recherche…", async () => {
    let found;
    try { found = await ask("near", { row, settings: JSON.stringify(settings) }); } catch (e) { out.replaceChildren(el("p", {}, e.message)); return; }
    out.replaceChildren(...[el("ol", { className: "near" }, ...found.rocks.map(r => el("li", {}, el("b", {}, r.name || "Roche"), ` ${tr("à")} ${r.difference} %, ${plural(r.compared, "élément")}`,
      el("small", { translate: false }, r.title, r.where && `, ${r.where}`, r.doi && " ", r.doi ? doi(r.doi) : null)))),
      found.unusual.length ? el("p", {}, el("b", {}, "Inhabituel pour cette silice"), ` : ${found.unusual.map(([name, value, usual]) => `${name} ${decimal(value)} (${tr("d’habitude")} ${decimal(usual)})`).join(", ")}`) : null,
      el("p", {}, "Écart moyen sur tous les éléments communs. Compilation de Gard et al. (2019), CC BY 4.0.")].filter(Boolean));
  }) }, "Roches publiées les plus proches");
  return el("div", { className: "field" }, button, out);
}

/** Published rocks behind the points. */
function publishedField() {
  if (!options.compared.includes(info.diagrams.find(d => d.name === current).family)) return null;
  const hint = el("p");
  const box = selectField("Roches publiées en fond", "published", [["Aucune", null], ...options.published]);
  box.append(hint);
  sync.push(() => {
    const n = settings.published && places ? places.published : null;
    hint.hidden = n === null;
    if (n !== null) hint.replaceChildren(tr(n ? `Contours de 50, 75 et 90 % de ${n.toLocaleString(english ? "en" : "fr")} roches, Gard et al. (2019).` : "Cette figure ne peut pas en montrer."));
  });
  return box;
}

// ── Settings panel ───────────────────────────────────────────────────────────
// Each control writes in `settings`. `sync` holds what has to follow the answers of Python.

let sync = [];
const syncPanel = () => sync.forEach(f => f());
const labels = pairs => pairs.map(([label, value]) => [label, value]);

function field(label, control, { hint, id = "f" + (++lastId) } = {}) {
  control.id = id;
  return el("div", { className: "field" }, el("label", { htmlFor: id }, label), control,
    hint ? el("p", {}, hint) : null);
}

/** choices: [[label, value]], values may be null */
function select(choices, value, onpick, props = {}) {
  const node = el("select", { ...props, onchange: () => onpick(choices[node.selectedIndex][1]) },
    ...choices.map(([label]) => el("option", {}, label)));
  node.selectedIndex = choices.findIndex(([, v]) => v === value);
  return node;
}
const selectField = (label, key, choices, after = {}, more) =>
  field(label, select(choices, settings[key], v => change({ [key]: v, ...after })), more);

function range(label, value, [min, max, step], onmove, show = v => v) {
  const out = el("output", {}, show(value)), id = "f" + (++lastId);
  const input = el("input", { type: "range", id, min, max, step, oninput: () => {
    out.textContent = show(+input.value);
    onmove(+input.value);
  } });
  input.value = value;
  return el("div", { className: "field" }, el("label", { htmlFor: id }, el("span", {}, label), out), input);
}
const rangeField = (label, key, limits, show) =>
  range(label, settings[key], limits, v => change({ [key]: v }, 120), show);

function check(label, key, onflip = () => {}, hint) {
  const box = el("input", { type: "checkbox", checked: settings[key], onchange: () => {
    change({ [key]: box.checked });
    onflip();
  } });
  return el("div", { className: "field" }, el("label", { className: "check" }, box, label), hint ? el("p", {}, hint) : null);
}

function tags(values, chosen, onpick) {
  return el("div", { className: "tags" }, ...values.map(v => {
    const b = el("button", { type: "button", "aria-pressed": chosen.includes(v), onclick: () => {
      const on = b.getAttribute("aria-pressed") !== "true";
      b.setAttribute("aria-pressed", on);
      onpick(v, on);
    } }, v.toUpperCase && settings.formats === chosen ? v.toUpperCase() : v);
    return b;
  }));
}
const toggled = (list, v, on) => on ? [...list, v] : list.filter(x => x !== v);

const fold = (title, ...content) =>
  el("details", { className: "fold", open: opened.has(title), ontoggle: e => {
    if (e.target.open) opened.add(title); else opened.delete(title);
  } }, el("summary", {}, title), ...content);
const opened = new Set();

const percent = v => `${Math.round(v * 100)} %`;
const SIZE = [5, 200, 1], ALPHA = [0.1, 1, 0.05];

/** The groups without their own value for `key`: the choice for all takes over. */
const forAll = key => Object.fromEntries(Object.entries(settings.groups).map(([g, own]) => {
  const { [key]: _, ...rest } = own;
  return [g, rest];
}));

function pointsForAll() {
  const buttons = [["Pleins", "full"], ["Vides", "open"], ["Anneaux", "ring"]].map(([label, value]) =>
    el("button", { type: "button", "aria-pressed": settings.fill === value, onclick: () => {
      change({ fill: value, groups: forAll("fill") });
      buildPanel();
    } }, label));
  return el("div", { className: "field" }, el("div", { className: "label", id: "points" }, "Points"),
    el("div", { className: "seg", role: "group", "aria-labelledby": "points" }, ...buttons));
}

function groupRow(group) {
  const own = patch => change({ groups: { ...settings.groups,
    [group.name]: { ...settings.groups[group.name], ...patch } } }, 80);
  const more = el("div", { className: "own", hidden: true },
    field("Intérieur", select(labels(options.fills), group.fill, v => own({ fill: v }))),
    range("Taille", group.size, SIZE, v => own({ size: v })),
    range("Opacité", group.alpha, ALPHA, v => own({ alpha: v }), percent));
  const button = el("button", { type: "button", className: "more", title: "Intérieur, taille et opacité",
    "aria-label": `Autres réglages de ${group.name}`, "aria-expanded": false, onclick: () => {
      more.hidden = !more.hidden;
      button.setAttribute("aria-expanded", !more.hidden);
    } }, "⋯");
  return el("div", { className: "group" },
    el("div", {},
      el("input", { type: "color", value: group.color, "aria-label": `Couleur de ${group.name}`,
                    oninput: e => own({ color: e.target.value }) }),
      el("span", {}, group.name),
      select(labels(options.shapes), group.shape, v => own({ shape: v }), { "aria-label": `Forme de ${group.name}` }),
      button),
    more);
}

function groupsField() {
  const box = el("div", { className: "groups" });
  let shown;
  const show = () => {
    // rebuilt only when the defaults or the groups change, not after each own choice
    const s = info.settings;
    const key = JSON.stringify([s.group, s.palette, s.shape, s.fill, s.size, s.alpha, info.groups.map(g => g.name)]);
    if (key === shown) return;
    shown = key;
    box.replaceChildren(el("div", { className: "label" }, "Groupes"), ...info.groups.map(groupRow));
  };
  sync.push(show);
  return box;
}

// ── One sample ──

const ownStyle = row => settings.points[row] || {};
const removedRows = () => Object.keys(settings.points).map(Number).filter(row => settings.points[row].removed);

/** Give the picked samples these choices; an undefined one goes back to the group. */
function changePoints(rows, patch, wait) {
  const points = { ...settings.points };
  for (const row of rows) {
    const own = Object.fromEntries(Object.entries({ ...points[row], ...patch }).filter(([, v]) => v !== undefined));
    if (Object.keys(own).length) points[row] = own; else delete points[row];
  }
  change({ points }, wait, `points ${rows} ${Object.keys(patch)}`);
}

/** The analyses behind a point: several for a mean. */
const analysesOf = row => info.members[row] || [row];
/** The point that an analysis is part of. */
const meanOf = row => Number(Object.entries(info.members).find(([, all]) => all.includes(row))?.[0] ?? row);

function removePoints(points) {
  const rows = points.flatMap(analysesOf);
  changePoints(rows, { removed: true });
  pick([]);
  say(rows.length > 1 ? `${rows.length} analyses retirées des figures et des calculs.`
    : `${nameOf(rows[0])} retiré des figures et des calculs.`);
}

/** What a sample looks like when nothing was chosen for it alone. */
function lookOf(row) {
  const group = info.groups.find(g => g.name === info.group_of[row]);
  return { ...(group || { color: settings.color, shape: settings.shape === "varied" ? "o" : settings.shape,
                          fill: settings.fill === "varied" ? "full" : settings.fill, size: settings.size,
                          alpha: settings.alpha }), ...ownStyle(row) };
}

function nameWritten(row) {
  const every = settings.names && (settings.named.length ? settings.named.includes(info.names[row])
    : info.rows - removedRows().length <= info.max_names);
  return Boolean(info.names[row]) && (ownStyle(row).label ?? every);
}

/** The card of the picked samples: who they are, their look, their values. */
const LOOKS = ["color", "shape", "fill", "size", "alpha"];

/** The controls of a look, and what goes back to the default. */
function lookFields(look, own, reset) {
  return [
    el("div", { className: "field look" },
      field("Couleur", el("input", { type: "color", value: look.color, oninput: e => own({ color: e.target.value }) })),
      field("Forme", select(labels(options.shapes), look.shape, v => own({ shape: v }))),
      field("Intérieur", select(labels(options.fills), look.fill, v => own({ fill: v })))),
    range("Taille", look.size, SIZE, v => own({ size: v })),
    range("Opacité", look.alpha, ALPHA, v => own({ alpha: v }), percent),
    reset && el("div", { className: "field" }, reset),
  ].filter(Boolean);
}

/** The points of a whole column, of a profile or a log, whatever the diagram shows of the others. */
function changeColumn(name, patch) {
  const { [name]: mine, ...others } = settings.column_points;
  change({ column_points: { ...others, [name]: { ...mine, ...patch } } }, 80, `column ${name} ${Object.keys(patch)}`);
}

const lookOfColumn = name => ({ ...places?.columns.find(c => c.name === name), ...settings.column_points[name] });

/** The area under the curve of a column, or the curve itself when it has none. */
function areaFields(name) {
  const drawn = places?.columns.find(c => c.name === name)?.area;
  if (!drawn) return [];                    // several cores: their curves cross
  const now = { ...drawn, ...settings.column_areas[name] };
  const own = patch => {
    Object.assign(now, patch);
    change({ column_areas: { ...settings.column_areas, [name]: { ...settings.column_areas[name], ...patch } } }, 80,
      `area ${name} ${Object.keys(patch)}`);
  };
  const opacity = range(drawn.line ? "Opacité de la courbe" : "Opacité de l’aire", now.alpha, [0, 1, 0.05], v => own({ alpha: v }), percent);
  const color = el("input", { type: "color", value: now.color, oninput: e => {
    if (now.alpha) return own({ color: e.target.value });
    own({ color: e.target.value, alpha: 0.35 });              // a color for an area that was not there
    opacity.querySelector("input").value = 0.35;
    opacity.querySelector("output").textContent = percent(0.35);
  } });
  return [field(drawn.line ? "Couleur de la courbe" : "Couleur de l’aire sous la courbe", color), opacity];
}

const UNIT_NAMES = { "wt%": "%", ppt: "ppt (ng/kg)" };
const profileUnits = first => [first, ...info.profile_units.map(u => [UNIT_NAMES[u] || u, u])];

/** The unit of a column of a profile, when it is a concentration. */
function unitField(name) {
  if (!places?.columns.find(c => c.name === name)?.unit) return [];
  return [field("Son unité", select(profileUnits(["Comme les autres", null]), settings.column_units[name] || null, v => {
    const { [name]: gone, ...column_units } = settings.column_units;
    change({ column_units: v ? { ...column_units, [name]: v } : column_units });
  }))];
}

/** Everything a column has of its own, on a profile or a log. */
const columnFields = name => {
  const look = lookOfColumn(name);
  return [...unitField(name),
    ...(look.shape ? [el("div", { className: "label" }, "Ses points"), ...lookFields(look, patch => changeColumn(name, patch))] : []),
    ...areaFields(name), el("div", { className: "field" }, resetColumn(name))];
};

function resetColumn(name) {
  const button = el("button", { className: "link", onclick: () => {
    const { [name]: points, ...column_points } = settings.column_points, { [name]: area, ...column_areas } = settings.column_areas,
      { [name]: unit, ...column_units } = settings.column_units;
    change({ column_points, column_areas, column_units });
    stale = true;                     // its look is only known once the figure is drawn again
  } }, "Comme au départ");
  const show = () => { button.hidden = !(name in settings.column_points || name in settings.column_areas || name in settings.column_units); };
  sync.push(show);
  show();
  return button;
}

/** The points and the area of each column, without a click on the figure. */
function columnPointsField() {
  const box = el("div", { className: "field" });
  let shown;
  const show = () => {
    const names = (places?.columns || []).map(c => c.name);
    if (!names.includes(lookedColumn)) lookedColumn = names[0];
    const key = JSON.stringify([current, names, lookedColumn, places?.columns.map(c => [!c.shape, !c.area, !c.unit])]);
    if (key === shown) return;
    shown = key;
    box.hidden = !names.length;
    if (names.length) box.replaceChildren(
      field("Colonne", select(names.map(n => [n, n]), lookedColumn, v => { lookedColumn = v; show(); })),
      ...columnFields(lookedColumn));
  };
  sync.push(show);
  show();
  return box;
}
let lookedColumn = null, stale = false;

/** One place to say how far the choices of the card go: this point, its column, its group, all of them. */
function scopeField() {
  const one = picked.length === 1, group = info.group_of[picked[0]];
  const choices = [[one ? "Ce point" : `Ces ${picked.length} points`, "points"]];
  if (places?.columns.some(c => c.name === clicked)) choices.push([`Toute la colonne ${clicked}`, "column"]);
  if (settings.group && group && picked.every(r => info.group_of[r] === group) && info.groups.some(g => g.name === group) && !places?.own_colors)
    choices.push([`Tout le groupe ${group}`, "group"]);
  choices.push(["Tous les points", "all"]);
  if (!choices.some(([, v]) => v === scope)) scope = "points";
  return field("Modifier", select(choices, scope, v => { scope = v; buildPanel(); }));
}

/** The look of more than the picked points. */
function widerLook() {
  if (scope === "column") return columnFields(clicked);
  if (scope === "group") {
    const name = info.group_of[picked[0]], group = info.groups.find(g => g.name === name);
    return lookFields(group, patch => change({ groups: { ...settings.groups, [name]: { ...settings.groups[name], ...patch } } }, 80));
  }
  // all: the choices of each group, column or point no longer count for what is chosen here
  const without = (styles, keys) => Object.fromEntries(Object.entries(styles).map(([k, own]) =>
    [k, Object.fromEntries(Object.entries(own).filter(([key]) => !keys.includes(key)))]).filter(([, own]) => Object.keys(own).length));
  return lookFields(lookOf(picked[0]), patch => {
    const keys = Object.keys(patch), groups = without(settings.groups, keys);
    if (settings.group && patch.color) for (const g of info.groups) groups[g.name] = { ...groups[g.name], color: patch.color };
    change({ ...patch, groups, points: without(settings.points, keys), column_points: without(settings.column_points, keys) }, 80);
  });
}

function pointCard() {
  const rows = picked, one = rows.length === 1, look = lookOf(rows[0]);
  const own = (patch, wait = 80) => changePoints(rows, patch, wait);
  if (one && clicked) Object.assign(look, places?.columns.find(c => c.name === clicked), ownStyle(rows[0]));
  const label = el("input", { type: "checkbox", checked: rows.every(nameWritten), disabled: rows.every(r => !info.names[r]),
    onchange: () => own({ label: label.checked }, 0) });
  const noName = el("p", {}, "Ce diagramme n’écrit pas les noms.");
  const reset = el("button", { className: "link", onclick: () => {
    own({ color: undefined, shape: undefined, fill: undefined, size: undefined, alpha: undefined }, 0);
    buildPanel();
  } }, !settings.group ? "Comme les autres" : one ? "Comme son groupe" : "Comme leur groupe");
  const more = el("button", { className: "link", "aria-pressed": adding, title: "Ou Maj + clic", onclick: () => {
    adding = !adding;
    more.setAttribute("aria-pressed", adding);
    if (adding) say("Choisis les autres points sur la figure.");
    more.textContent = adding ? "Terminer la sélection" : "En choisir d’autres";
  } }, adding ? "Terminer la sélection" : "En choisir d’autres");
  const here = el("div", { className: "values" });
  sync.push(() => {
    noName.hidden = !places || places.named;
    if (one) here.replaceChildren(...coordinatesOf(rows[0]));
    reset.hidden = rows.every(row => !LOOKS.some(k => k in ownStyle(row)));
  });
  return [
    el("div", { className: "who" },
      el("div", {}, el("h3", {}, one ? nameOf(rows[0]) : `${rows.length} échantillons`),
        el("button", { className: "link", onclick: () => pick([]) }, "Fermer")),
      one && info.members[rows[0]] ? el("p", {}, `Moyenne de ${info.members[rows[0]].length} mesures : `
        + (info.origins.length ? info.members[rows[0]].map(whereIs).join(" ; ")
          : `${info.across ? "colonnes" : "lignes"} ${info.members[rows[0]].map(r => info.lines[r] ?? "?").join(", ")}`))
        : one ? (info.names_cols.length || info.sheet || info.origins.length ? el("p", {}, whereInFile(rows[0])) : null) : el("ul", {}, ...rows.map(row => el("li", {}, fullName(row)))),
      one && info.group_of[rows[0]] && info.group_of[rows[0]] !== nameOf(rows[0]) ? el("p", {}, info.group_of[rows[0]]) : null,
      more, here),
    scopeField(),
    ...(scope === "points" ? lookFields(look, own) : widerLook()),
    el("div", { className: "field" }, el("label", { className: "check" }, label, one ? "Écrire son nom" : "Écrire leurs noms"), noName),
    el("div", { className: "field" },
      el("div", { className: "both" }, el("button", { className: "plain", onclick: () => removePoints(rows) },
        one ? "Retirer ce point" : "Retirer ces points"), reset),
      el("p", {}, "De toutes les figures et des calculs. Ton fichier ne change pas.")),
    one ? nearField(rows[0]) : null,
    one ? valuesOf(rows[0]) : el("p", { className: "note" }, "Leurs valeurs s’affichent quand un seul est choisi."),
  ].filter(Boolean);
}

function whereInFile(row) {
  const where = lineOf(row);
  if (info.origins.length) return `${info.origin} « ${info.origins[row]} »${where && ", " + where}`;
  if (!where) return info.sheet ? `Absent de la feuille « ${info.sheet} »` : "Ligne inconnue";
  return info.sheet ? `Feuille « ${info.sheet} », ${where}` : `${capital(where)} du fichier`;
}

const valueTable = rows => el("table", {}, el("tbody", {}, ...rows.map(([name, value, unit]) =>
  el("tr", {}, el("th", { scope: "row" }, name), el("td", {}, value, unit ? el("small", {}, ` ${unit}`) : null)))));

/** Its values on this diagram, except on the curves, where they are too many. */
function coordinatesOf(row) {
  const mine = places ? places.points.filter(p => p[2] === row) : [];
  if (!mine.length) return [el("p", {}, places?.points.length ? "Il lui manque une valeur pour ce diagramme."
    : "Ce diagramme ne montre pas les échantillons un par un.")];
  return places.panels[mine[0][3]]?.[2] ? [] : [valueTable([...new Map(mine.flatMap(coordinates))])];
}

/** As written in the file. */
function valuesOf(row) {
  const all = el("div", {}, el("p", {}, "Lecture…"));
  ask("sample", { row, settings: JSON.stringify(settings) }).then(found => all.replaceChildren(valueTable(found)), e => all.replaceChildren(el("p", {}, e.message)));
  const own = el("div", { className: "values", hidden: true });
  ask("sample_calculated", { row, settings: JSON.stringify(settings) }).then(found => {
    own.hidden = !found.length;
    own.replaceChildren(el("h3", {}, "Calculé"), valueTable(found));
  }, () => {});
  return el("div", {}, own, el("div", { className: "values" }, el("h3", {}, info.members[row] ? "Moyenne ± écart-type" : "Dans le fichier"), all));
}

/** Finds a sample by its name or its line, also when it is hidden under others. */
function findField() {
  const found = el("div", { className: "found" });
  const search = el("input", { type: "search", placeholder: info.across ? "Nom" : "Nom ou numéro de ligne", oninput: () => {
    const text = search.value.trim().toLowerCase();
    const rows = !text ? [] : info.names.map((_, row) => row).filter(row => !ownStyle(row).removed
      && (info.names[row].toLowerCase().includes(text) || (!info.across && String(info.lines[row]) === text)));
    const exact = row => info.names[row].toLowerCase() === text || String(info.lines[row]) === text;
    rows.sort((a, b) => exact(b) - exact(a));
    found.replaceChildren(...rows.slice(0, 6).map(row => el("button", { onclick: () => pick([row]) },
      el("span", {}, nameOf(row)), el("small", {}, whereIs(row)))),
      !text || rows.length <= 6 ? (text && !rows.length ? el("p", {}, "Aucun échantillon.") : "")
        : el("p", {}, `${rows.length - 6} de plus : précise la recherche.`));
  }, onkeydown: e => { if (e.key === "Enter") found.querySelector("button")?.click(); } });
  const box = field("Trouver un échantillon", search, WITHOUT_POINTS.includes(current) ? {} : { hint: "Ou clique un point de la figure." });
  search.after(found);
  return box;
}

function removedField() {
  const rows = removedRows();
  if (!rows.length) return null;
  const back = list => { changePoints(list, { removed: undefined }, 0); buildPanel(); $("#say").hidden = true; };
  return el("div", { className: "field removed" },
    el("div", { className: "label" }, plural(rows.length, "analyse") + ` retirée${rows.length > 1 ? "s" : ""}`),
    el("ul", {}, ...rows.map(row => el("li", {}, fullName(row), el("button", { className: "link", onclick: () => back([row]),
      "aria-label": `Remettre ${nameOf(row)}` }, "Remettre")))),
    rows.length > 1 ? el("button", { className: "link", onclick: () => back(rows) }, "Tout remettre") : null);
}

function namesField() {
  const box = el("div", { hidden: !settings.names });
  const list = el("div"), limit = 150;
  const fill = (text = "") => {
    const found = info.samples.filter(n => n.toLowerCase().includes(text.toLowerCase()));
    list.replaceChildren(
      tags(found.slice(0, limit), settings.named, (v, on) => change({ named: toggled(settings.named, v, on) })),
      found.length > limit ? el("p", {}, `${found.length - limit} de plus : précise la recherche.`) : "");
  };
  const search = el("input", { type: "search", placeholder: "Chercher", oninput: () => fill(search.value) });
  box.append(
    info.names_cols.length > 1 ? field("Colonne des noms", select(info.names_cols.map(c => [c, c]),
      settings.names_col ?? info.names_cols[0], v => change({ names_col: v, named: [] }))) : "",
    field("Lesquels", search, { hint: info.rows > info.max_names
      ? `Plus de ${info.max_names} analyses : choisis celles à nommer.` : "Aucun choisi : tous sont nommés." }),
    el("div", { className: "field" }, list),
    rangeField("Taille des noms", "names_size", [4, 14, 1]));
  let known;
  sync.push(() => {
    const key = JSON.stringify(info.samples);
    if (key !== known) { known = key; fill(search.value); }
  });
  return [check("Nommer les échantillons", "names", () => { box.hidden = !settings.names; }), box];
}

/** A log has its own colors and its own key, unless several cores are drawn together. */
function besidesLog(node) {
  const show = () => { node.hidden = current === LOG && places?.own_colors !== false; };
  sync.push(show);
  show();
  return node;
}

// Figures that draw no sample one by one, and among them those that no group changes
const MAP = "Carte des échantillons", SIGNAL = "Signal du laser (temps)", PROFILE = "Profil en profondeur", WEIGHTED = "Âge moyen pondéré";
const WITHOUT_POINTS = ["Minéraux normatifs (CIPW)", "Boîtes à moustaches", "Histogrammes", "Matrice de corrélation", "Densité de points (2D)", "Dendrogramme", SIGNAL];
const WITHOUT_GROUPS = [ARGON_SPECTRUM, ARGON_ISOCHRON, ACROSS, "Matrice de corrélation", "Densité de points (2D)", SIGNAL, "Dérive de la séance"];
const OWN_COLORS = ["Minéraux normatifs (CIPW)", "Dendrogramme"];
const DRIFT = "Dérive de la séance";

/** What only concerns the open diagram. */
// Zircon in rocks, clinopyroxene, garnet and biotite: what the calculation cannot know
function temperatureField() {
  const pressure = el("input", { type: "number", min: 0, max: 100, step: "any", value: settings.pt_pressure, oninput: () =>
    pressure.value !== "" && pressure.validity.valid && change({ pt_pressure: +pressure.value }, 400) });
  return el("div", {}, el("p", { className: "note" }, FIGURE_NOTES[current]),
    current === ZR_SATURATION ? selectField("Équation", "zr_method", [["Boehnke et al. (2013)", "boehnke2013"], ["Watson et Harrison (1983)", "watson1983"]])
      : field("Pression supposée (kbar)", pressure, { hint: current === CPX_T ? "1 kbar de plus : environ 8 °C de plus." : "1 kbar de plus : environ 4 °C de plus." }),
    current === GARNET_BIOTITE ? selectField("Colonne des échantillons", "pt_sample", [[`Reconnue : ${info.pt_sample}`, null], ...info.pt_samples.map(c => [c, c])], {},
      { hint: "Un grenat est comparé à la moyenne des biotites du même échantillon." }) : null);
}

/** A number typed for a setting, kept when it is within its limits. */
function amount(key, max, min = 0, empty) {
  const box = el("input", { type: "number", min, max, step: "any", value: settings[key] ?? "", placeholder: empty === undefined ? "" : empty, oninput: () =>
    (box.value !== "" || empty !== undefined) && box.validity.valid && change({ [key]: box.value === "" ? null : +box.value }, 400) });
  return box;
}

// Basalts and the mantle: what the calculation supposes
function mantleField() {
  return el("div", {}, el("p", { className: "note" }, FIGURE_NOTES[MELTING]),
    selectField("Équations", "mantle_method", [["Lee et al. (2009)", "lee2009"], ["Plank et Forsyth (2016)", "plank2016"]], {}, { hint: "Celles de 2016 sont faites pour des magmas hydratés, jusqu’à 3 GPa. Celles de 2009 vont jusqu’à 7 GPa." }),
    field("Olivine du manteau (Fo)", amount("mantle_fo", 96, 80), { hint: "1 de plus : environ 40 °C de plus. Prends le Fo le plus élevé de tes olivines si tu le connais." }),
    field("Eau dans la lave (% H₂O)", amount("mantle_water", 15), { hint: "Environ 0,2 % pour une dorsale, 0,5 à 1 % pour un point chaud, 2 à 6 % pour un arc." }),
    field("Fer en Fe³⁺ (%)", amount("mantle_ferric", 90), { hint: "Environ 10 à 15 % pour une dorsale, 20 à 30 % pour un arc." }),
    field("MgO minimal (%)", amount("mantle_mgo", 30), { hint: "En dessous, la lave a aussi perdu du plagioclase ou du pyroxène, et le calcul ne vaut plus." }),
    field("KD(Fe-Mg) entre l’olivine et le magma", amount("mantle_kd", 0.5, 0.2, tr("Tamura et al. (2000)")), { hint: "Vide : il change avec le magma. Beaucoup d’études prennent 0,30." }),
    check("Solidus et adiabates du manteau", "mantle_solidus"));
}

// Zoned crystals: how hot, how oxidized, and in which direction the profile goes
function diffusionField() {
  const own = Object.fromEntries(settings.diff_crystals.map(([name, ...values]) => [name, values]));
  const cell = (name, at, min, max, usual) => {
    const box = el("input", { type: "number", min, max, step: "any", value: own[name]?.[at] ?? "", placeholder: usual, "aria-label": `${name}, ${tr(["T (°C)", "Angle avec c (°)", "Bord (µm)"][at])}`, oninput: () => {
      if (!box.validity.valid) return;
      (own[name] ??= [null, null, null])[at] = box.value === "" ? null : +box.value;
      change({ diff_crystals: Object.entries(own).filter(([, values]) => values.some(v => v !== null)).map(([key, values]) => [key, ...values]) }, 500);
    } });
    return el("td", {}, box);
  };
  const named = info.group_options;
  return el("div", {}, el("p", { className: "note" }, FIGURE_NOTES[DURATION]),
    field("Température (°C)", amount("diff_t", 1600, 500), { hint: "Celle du magma, d’après un verre ou un autre thermomètre. 10 °C de plus : environ 15 % de moins." }),
    field("Oxydation du magma (ΔFMQ)", amount("diff_fmq", 8, -6), { hint: "0 : au tampon FMQ. Environ 0 pour une dorsale, + 0,5 à + 2 pour un arc. 1 de plus : environ 30 % de moins." }),
    field("Pression (MPa)", amount("diff_p", 5000), { hint: "Elle compte peu : 100 MPa de plus, environ 3 % de plus." }),
    field("Angle entre le profil et l’axe c (°)", amount("diff_angle", 90), { hint: "Mesuré par EBSD. Le fer et le magnésium vont 6 fois plus vite le long de c (0°) que de a ou b (90°)." }),
    selectField("Au départ", "diff_shape", [["Choix automatique", "best"], ["Cristal homogène, le bord change", "edge"], ["Un nouveau bord a d’abord poussé", "step"]], {},
      { hint: "Automatique : le premier, sauf si le second est nettement plus proche des analyses." }),
    info.zoned.length ? el("details", { open: settings.diff_crystals.length > 0 }, el("summary", {}, "Conditions propres à chaque cristal"),
      el("table", { className: "crystals" }, el("thead", {}, el("tr", {}, ...["Cristal", "T (°C)", "Angle avec c (°)", "Bord (µm)"].map(h => el("th", {}, h)))),
        el("tbody", {}, ...info.zoned.slice(0, 60).map(name => el("tr", {}, el("th", { translate: false }, name), cell(name, 0, 500, 1600, settings.diff_t), cell(name, 1, 0, 90, settings.diff_angle), cell(name, 2, 0, 100000, ""))))),
      el("p", { className: "note" }, "Case vide : la valeur du dessus. Bord : la largeur du bord qui a poussé, si un élément lent comme le phosphore ou l’aluminium la montre.")) : null,
    named.length ? selectField("Colonne des cristaux", "diff_by", [["Reconnue", null], ...named.map(c => [c, c])]) : null,
    el("details", {}, el("summary", {}, "Erreurs prises en compte (1σ)"),
      field("Température (± °C)", amount("diff_sigma_t", 200)), field("ΔFMQ (±)", amount("diff_sigma_fmq", 5))),
    el("p", {}, el("button", { className: "link", onclick: () => { $("#analyses").showModal(); showAnalysis("durations"); } }, "Voir les durées et leurs réserves")));
}

// A crystal and its liquid: which ones go together, and what the calculation cannot know
function crystalField() {
  const { crystals, liquids, columns } = info.pairs[current], two = current === TWO_PYROXENES;
  const warmth = el("input", { type: "number", min: 700, max: 1300, step: "any", value: settings.pt_t ?? "", placeholder: tr("Calculée"), oninput: () =>
    warmth.validity.valid && change({ pt_t: warmth.value === "" ? null : +warmth.value }, 500) });
  const among = [...columns.map(c => [`${tr("Du même échantillon")} (${c})`, c]), ...(current === RHODES ? [] : [[two ? "Tous les orthopyroxènes du tableau" : "Tous les liquides du tableau", "*"]])];
  return el("div", {}, el("p", { className: "note" }, FIGURE_NOTES[current]),
    current === RHODES ? selectField("Cristaux", "pt_mineral", [["Olivine, sinon clinopyroxène", null], ["Olivine", "Olivine"], ["Clinopyroxène", "Clinopyroxene"]]) : null,
    among.length > 1 ? selectField(two ? "Orthopyroxènes comparés" : "Liquides comparés", "pt_liquids", [[`${tr("Choix automatique :")} ${among[0][0]}`, null], ...among], {},
      { hint: two ? `${crystals} clinopyroxènes et ${liquids} orthopyroxènes dans le tableau.` : `${crystals} cristaux et ${liquids} liquides (verres et roches) dans le tableau.` }) : null,
    [CPX_LIQUID, OLIVINE_LIQUID, PLAGIOCLASE_LIQUID].includes(current) ? field("Eau dans le liquide (% H₂O)", amount("pt_water", 15), {
      hint: { [CPX_LIQUID]: "1 % de plus : environ 13 °C de moins.", [OLIVINE_LIQUID]: "1 % de plus : environ 16 °C de moins.", [PLAGIOCLASE_LIQUID]: "1 % de plus : environ 30 °C de moins." }[current] }) : null,
    current === WET ? field("Température du magma (°C)", warmth, { hint: "10 °C de plus : environ 0,2 % d’eau de moins. Case vide : calculée avec l’eau (Putirka 2008), et l’erreur passe de 0,4 à 1,3 %." }) : null,
    current === WET ? field("Pression supposée (kbar)", amount("pt_pressure", 100), { hint: "Elle compte peu. L’équation est calée de 0 à 3,5 kbar." }) : null,
    [OLIVINE_LIQUID, PLAGIOCLASE_LIQUID].includes(current) ? field("Pression supposée (kbar)", amount("pt_pressure", 100), { hint: "1 kbar de plus : environ 5 °C de plus." }) : null,
    current === CPX_LIQUID ? selectField("Baromètre", "pt_barometer", [["Putirka (2008), équation 31", "putirka2008"], ["Neave et Putirka (2017)", "neave2017"]], {},
      { hint: "Celui de 2017 est fait pour les basaltes tholéiitiques. Sur des magmas d’arc, il s’écarte de 3,9 kbar en moyenne (Wieser et al. 2023)." }) : null,
    [CPX_LIQUID, OLIVINE_LIQUID, RHODES].includes(current) ? field("Fer du liquide en Fe³⁺ (%)", amount("pt_ferric", 90), { hint: "0 : tout le fer est compté en Fe²⁺. Un magma d’arc en a souvent 20 à 30 %." }) : null,
    current === CPX_LIQUID ? check("Tests d’équilibre en plus : Di-Hd, En-Fs et Ca-Ts", "pt_strict", undefined,
      "Plus sévère : écarte aussi les cristaux dont la composition n’est pas celle attendue à cette pression et cette température.") : null);
}

// Nine panels at most: which runs or which crystals are drawn
const panelsField = (label, key, names) => names.length < 2 ? null : el("div", { className: "field" }, el("div", { className: "label" }, label),
  tags(names.slice(0, 100), settings[key], (v, on) => change({ [key]: toggled(settings[key], v, on) }, 300)),
  el("p", {}, names.length > 9 ? "Aucun choisi : les neuf premiers. 9 au plus sur la figure." : "Aucun choisi : tous."));

// Step heating: what counts as a plateau, and the steps of the isochron
function argonField() {
  return el("div", {}, el("p", { className: "note" }, FIGURE_NOTES[current]),
    current === ARGON_ISOCHRON ? check("Tous les paliers", "ar_every", undefined, "Sinon, ceux du plateau seulement, ou tous quand il n’y a pas de plateau.") : null,
    field("Paliers consécutifs pour un plateau", amount("ar_least", 30, 3), { hint: "5 au moins, avec 50 % du ³⁹Ar (Schaen et al. 2021). Beaucoup d’études en acceptent 3." }),
    panelsField("Échantillons", "ar_runs", info.steps));
}

// Several minerals of a rock: what the closure temperatures suppose
function coolingField() {
  return el("div", {}, el("p", { className: "note" }, FIGURE_NOTES[COOLING]),
    info.cooling.includes("method") ? null : selectField("Méthode de datation", "cool_method", [["L’habituelle de chaque minéral", null], ["Ar-Ar", "Ar-Ar"], ["U-Pb", "U-Pb"]], {}, { hint: "Aucune colonne ne la donne. Une apatite n’est placée que si la méthode est connue." }),
    field(info.cooling.includes("radius") ? "Rayon des grains sans taille (µm)" : "Rayon de diffusion (µm)", amount("cool_radius", 5000, 1), { hint: "Le rayon des grains. 10 fois plus grand : environ 60 à 140 °C de plus." }),
    field("Vitesse de refroidissement (°C/Ma)", amount("cool_rate", 10000, 0.01, tr("Calculée")), { hint: "Case vide : calculée avec les âges de chaque roche, puis reportée dans les températures jusqu’à ce que les deux s’accordent." }),
    info.group_options.length ? selectField("Colonne des roches", "cool_by", [["Reconnue", null], ...info.group_options.map(c => [c, c])], {}, { hint: "Les âges d’une même roche sont reliés." }) : null);
}

// Ages across a crystal: diffusion or fluid
function acrossField() {
  return el("div", {}, el("p", { className: "note" }, FIGURE_NOTES[ACROSS]),
    field("Largeur d’une analyse (µm)", amount("ap_spot", 500), { hint: "Celle du faisceau ou du laser. Une analyse large adoucit un front net, qui ressemble alors à de la diffusion." }),
    selectField("Minéral et méthode", "ap_system", [["À préciser", null], ...info.systems.map(s => [mineralSaid(s), s])], {}, { hint: "Avec une température, la longueur de diffusion devient une durée." }),
    field("Température (°C)", amount("ap_t", 1300, 100, "")),
    panelsField("Cristaux", "ap_crystals", info.aged),
    info.group_options.length ? selectField("Colonne des cristaux", "ap_by", [["Reconnue", null], ...info.group_options.map(c => [c, c])]) : null);
}
const MINERALS_SAID = { Clinopyroxene: "Clinopyroxène", Orthopyroxene: "Orthopyroxène", "K-feldspar": "Feldspath potassique" };
const mineralSaid = system => { const at = system.lastIndexOf(" "), name = system.slice(0, at); return `${tr(MINERALS_SAID[name] ?? name)}, ${system.slice(at + 1)}`; };

function ownField() {
  if (current === ARGON_SPECTRUM || current === ARGON_ISOCHRON) return argonField();
  if (current === COOLING) return coolingField();
  if (current === ACROSS) return acrossField();
  if (current === AL_MG) return el("div", {}, el("p", { className: "note" }, FIGURE_NOTES[AL_MG]),
    settings.group ? check("Une isochrone par groupe", "iso_by_group", undefined, "Les minéraux d’un même chondre ont cristallisé ensemble : une droite par chondre.") : null,
    field("Erreur sur ²⁷Al/²⁴Mg (%, 2σ)", amount("al_x", 50, 0.01)), field("Erreur sur δ²⁶Mg* (‰, 2σ)", amount("al_y", 20, 0.001), { hint: "Ces deux erreurs ne servent que là où ton tableau n’en donne pas." }));
  if (["Boîtes à moustaches", "Violons", "Histogrammes", "Matrice de nuages"].includes(current)) {
    const six = current === "Matrice de nuages" ? " Au moins 2, et 6 au plus." : "";
    return el("div", { className: "field" }, el("div", { className: "label" }, "Éléments"),
      tags(info.elements, settings.elements, (v, on) => change({ elements: toggled(settings.elements, v, on) }, 300)),
      el("p", {}, "Aucun choisi : choix automatique." + six),
      six ? el("p", {}, "Au-dessus de la diagonale : r de Pearson et nombre d’analyses où les deux éléments sont mesurés. Sur des axes log, r est celui des logarithmes.") : null);
  }
  if (current === "ACP (biplot)") return check("Log-ratios centrés (clr)", "clr", undefined,
    "Des concentrations somment à 100 % : quand l’une monte, les autres baissent. Les log-ratios évitent ces fausses corrélations.");
  if (current === "Terres rares, autre normalisation") return normField("norm_ree");
  if (current === "Spider, autre normalisation") return normField("norm_spider");
  if (current === "Matériaux de référence") return accuracyField();
  if (current === DRIFT) return el("div", {}, el("p", { className: "note" },
    "Chaque point est une analyse d’un matériau de référence, dans l’ordre du tableau. Une ligne et son pourcentage n’apparaissent que si la dérive dépasse la dispersion (95 %). Bande grise : ± 10 %."),
    el("div", { className: "field" }, el("div", { className: "label" }, "Éléments"),
      tags(info.drift, settings.elements, (v, on) => change({ elements: toggled(settings.elements, v, on) }, 300)),
      el("p", {}, "Aucun choisi : choix automatique. 9 au plus.")));
  if (current === "Profil en profondeur") return profileField();
  if (current === LOG) return logField();
  if (current === "Sr-Nd") return ageField();
  if (["Facteur d'enrichissement", "Géoaccumulation (Igeo)", "Contamination (CF, PLI)"].includes(current)) return pollutionField();
  if (current === "Seuils écologiques (TEC, PEC)") return thresholdField();
  if (current === "Eau potable (UE, OMS)") return drinkingField();
  if (current.startsWith("Spectre d'âges")) return spectrumField();
  if (current === HAFNIUM) return el("div", {}, el("p", { className: "note" }, FIGURE_NOTES[HAFNIUM]),
    check("Lignes de la croûte", "hf_crust", undefined, "Le chemin d’une croûte moyenne (¹⁷⁶Lu/¹⁷⁷Hf = 0,015) sortie du manteau tous les 500 millions d’années."));
  if (current === WATERS) return el("div", {}, el("p", { className: "note" }, FIGURE_NOTES[WATERS]),
    check("Droite des échantillons", "water_line", undefined, "La droite météorique locale, à partir de trois eaux."));
  if (current === CARBONATES) return el("div", {}, el("p", { className: "note" }, FIGURE_NOTES[CARBONATES]),
    selectField("Échelle de δ¹⁸O sur la figure", "carbonate_scale", [["VPDB", "VPDB"], ["VSMOW", "VSMOW"]]),
    selectField("Échelle de δ¹⁸O dans le tableau", "carbonate_given", [[`Reconnue : ${info.oxygen_scale}`, null], ["VPDB", "VPDB"], ["VSMOW", "VSMOW"]], {},
      { hint: "Lue dans l’en-tête. Sinon, devinée : des valeurs au-dessus de + 5 ‰ sont sur VSMOW." }));
  if (current === SULFUR) return el("div", {}, el("p", { className: "note" }, FIGURE_NOTES[SULFUR]),
    check("Basaltes de dorsale et eau de mer", "sulfur_sources", undefined, "Soufre des basaltes de dorsale frais : 0 ± 2 ‰. Sulfate de l’océan actuel : 21 ‰."));
  if ([ZR_SATURATION, CPX_T, GARNET_BIOTITE].includes(current)) return temperatureField();
  if (CRYSTALS.includes(current)) return crystalField();
  if (current === MELTING) return mantleField();
  if (current === DURATION) return diffusionField();
  if (current in FIGURE_NOTES) return el("div", {}, el("p", { className: "note" }, FIGURE_NOTES[current]));
  if (current === "Gibbs") return el("div", {}, el("p", { className: "note" },
    "Gibbs n’a pas donné d’équation pour les limites entre ses trois domaines : ils sont nommés à leur place, pas tracés."));
  if (current === "Balance ionique") return el("div", {}, el("p", { className: "note" },
    "Une eau est neutre : si cations et anions diffèrent de plus de 5 %, l’analyse est à revoir, ou un ion n’a pas été mesuré."));
  if (current === WEIGHTED) return meanField();
  if (current.startsWith("Isochrone")) return isochronField();
  if (current.startsWith("Concordia")) return concordiaField();
  if (current === "Altération météorique (A-CN-K, CIA)") return el("div", {}, el("p", { className: "note" },
    "La hauteur d’un point est son indice d’altération (CIA) : vers 50 pour une roche fraîche, 100 quand il ne reste que des argiles et de l’alumine."),
    check("Sédiment avec carbonates", "cia_carbonates", undefined, "Limite CaO à Na2O (McLennan 1993), pour ne pas compter le calcium de la calcite."));
  if (current.includes("normatifs")) return el("div", {}, el("p", { className: "note" }, NORM_NOTES[current]),
    check("Roches plutoniques", "norm_plutonic", undefined, "La norme sépare le fer en FeO et Fe₂O₃. Quand ton tableau n’a que le total, ce partage suit Le Maitre (1976), avec une formule pour les volcanites et une pour les roches plutoniques."));
  if (current === "Deux axes au choix") return axesField();
  if (current === "Triangle au choix") return cornersField();
  if (current === "Densité de points (2D)") return densityField();
  if (current === MAP) return mapField();
  if (current === SIGNAL) return signalField();
  return null;
}

/** An axis to type: the figure only follows once what is typed can be read. */
function formulaField(label, key, start, optional) {
  const said = el("p", { ariaLive: "polite" });
  let wait, asked = 0;
  const input = el("input", { type: "text", value: settings[key] ?? start ?? "", maxLength: 200, spellcheck: false, autocapitalize: "off",
    autocomplete: "off", onfocus: () => { typedIn = input; }, oninput: () => {
      clearTimeout(wait);
      const mine = ++asked;
      wait = setTimeout(async () => {
        const text = input.value.trim();
        if (optional && !text) {
          said.replaceChildren();
          input.ariaInvalid = false;
          if (settings[key] !== null) { change({ [key]: null }); optional(); }
          return;
        }
        const found = await ask("formula", { text, settings: JSON.stringify(settings) });
        if (mine !== asked || !input.isConnected) return;
        said.replaceChildren(found.why ? el("b", {}, found.why) : plural(found.count, "analyse"));
        input.ariaInvalid = Boolean(found.why);
        if (!found.why && text !== settings[key]) { change({ [key]: text }); optional?.(); }
      }, 350);
    } });
  const box = field(label, input);
  box.append(said);
  return box;
}
let typedIn = null;

/** The columns of the table: a click writes one where the cursor was. */
function namesToType(first) {
  const write = name => {
    const input = typedIn?.isConnected ? typedIn : $("#" + first.querySelector("input").id);
    const [from, to] = [input.selectionStart, input.selectionEnd];
    // one name after another is the wish for another axis, not for a product
    const alone = !/[-+*/(]\s*$/.test(input.value.slice(0, from));
    if (alone) input.value = name;
    else input.setRangeText(name, from, to, "end");
    input.focus();
    input.dispatchEvent(new Event("input"));
  };
  return el("details", { className: "names" }, el("summary", {}, "Ce que contient le tableau"),
    el("p", {}, "Un clic remplace l’axe où tu écris, ou complète après un signe."),
    el("div", { className: "tags" }, ...info.free.names.map(n => el("button", { type: "button", onmousedown: e => e.preventDefault(), onclick: () => write(n) }, n))));
}

const FORMULA_NOTE = () => el("p", { className: "note" }, "Écris un élément, une somme ou un rapport : La/Yb, Na2O + K2O, 10000*Ga/Al. "
  + "Avec N, la valeur est divisée par la chondrite : (La/Yb)N. Aussi : Mg#, A/CNK, Eu/Eu*, FeOT, log(Zr).");

function axesField() {
  const [x, y] = info.free.xy, first = formulaField("Axe X", "xy_x", x);
  const swap = el("button", { className: "link", onclick: () => {
    change({ xy_x: settings.xy_y ?? y, xy_y: settings.xy_x ?? x, xy_log_x: settings.xy_log_y, xy_log_y: settings.xy_log_x });
    buildPanel();
  } }, "Échanger X et Y");
  return el("div", {}, first, check("X en échelle log", "xy_log_x"), formulaField("Axe Y", "xy_y", y), check("Y en échelle log", "xy_log_y"),
    el("div", { className: "field" }, swap), namesToType(first), FORMULA_NOTE(),
    selectField("Droite de régression", "xy_fit", [["Aucune", null], ["Tous les points", "all"], ...(settings.group ? [["Une par groupe", "group"]] : [])],
      {}, { hint: "Avec au moins 3 points. L’équation et R² s’écrivent sur la figure." }),
    modelField());
}

const MODELS = [["Aucune", null], ["Mélange de deux compositions", "mix"], ["Cristallisation fractionnée", "crystals"], ["Assimilation et cristallisation (AFC)", "afc"], ["Fusion partielle", "melt"]];
const MODEL_NOTES = {
  mix: "Les rapports isotopiques sont pondérés par la teneur de leur élément. Un repère tous les 10 % de la seconde composition.",
  crystals: "Loi de Rayleigh : C = C₀ F^(D − 1). Un repère par part cristallisée. D est le même tout au long.",
  afc: "DePaolo (1981) : le magma fond la roche encaissante pendant qu’il cristallise. r : masse assimilée sur masse cristallisée. Un repère par part de magma perdue.",
  melt: "Fusion à l’équilibre : C = C₀ / (D + F (1 − D)). Un repère par part fondue." };

/** The curve of a process next to the points. The fields follow what the axes ask for. */
function modelField() {
  const box = el("div", {}), said = el("p", { className: "note", ariaLive: "polite" });
  let shown = null;
  const show = () => {
    const model = info.free.model, kind = settings.xy_model;
    const key = JSON.stringify([kind, model && [model.poles, model.from, model.to, model.elements]]);
    said.textContent = model?.why ? model.why + "." : MODEL_NOTES[kind] || "";
    said.hidden = !kind;
    if (key === shown || kind && !model) return;
    shown = key;
    if (!kind) return box.replaceChildren();
    const pole = (label, setting, now) => {
      const list = el("select", { onchange: () => change({ [setting]: list.value }) }, ...model.poles.map(([family, poles]) =>
        el("optgroup", { label: family }, ...poles.map(([name, value]) => el("option", { value }, name)))));
      list.value = now;
      return field(label, list);
    };
    const coefficient = element => {
      const input = el("input", { type: "number", min: 0, max: 10000, step: "any", placeholder: "Ex. 0,1", value: settings.xy_d[element] ?? "", oninput: () => {
        const { [element]: gone, ...others } = settings.xy_d;
        const value = input.valueAsNumber;
        input.ariaInvalid = Boolean(input.value) && !(value >= 0);
        change({ xy_d: value >= 0 ? { ...others, [element]: value } : others }, 400);
      } });
      return field(`D de ${element}`, input);
    };
    box.replaceChildren(...(kind === "mix" ? [pole("De", "xy_from", model.from), pole("À", "xy_to", model.to)]
      : [pole(kind === "afc" ? "Magma de départ" : "Composition de départ", "xy_from", model.from),
        kind === "afc" && pole("Roche encaissante", "xy_to", model.to),
        kind === "afc" && rangeField("Assimilé sur cristallisé (r)", "xy_r", [0, 0.95, 0.05], v => decimal(v)),
        el("div", { className: "pairs" }, ...model.elements.map(coefficient)),
        model.elements.length ? el("p", { className: "note" }, "D : coefficient de partage entre les minéraux et le liquide, moyenne de leurs proportions. Sous 1, l’élément reste dans le liquide.") : null,
        range(kind === "crystals" ? "Cristallisé jusqu’à" : kind === "afc" ? "Magma perdu jusqu’à" : "Fondu jusqu’à", settings.xy_until, [0.05, 0.95, 0.05],
          v => change({ xy_until: v }, 250), v => `${Math.round(100 * v)} %`)].filter(Boolean)));
  };
  sync.push(show);
  const chosen = selectField("Courbe d’un modèle", "xy_model", MODELS);
  show();
  return el("div", {}, chosen, box, said);
}

function mapField() {
  return el("p", { className: "note" }, "Les côtes et les frontières viennent de Natural Earth. Elles n’apparaissent qu’au-dessus d’un degré, soit 100 km environ : plus près, elles seraient trop grossières.");
}

function signalField() {
  const names = info.isotopes.map(c => {
    const [isotope, after] = c.slice(0, -6).split(" -> ");                 // the mass after the cell, when it is another
    return [after && !isotope.endsWith(after) ? `${isotope} → ${after}` : isotope, c];
  });
  return el("div", {},
    el("div", { className: "field" }, el("div", { className: "label" }, "Isotopes"),
      tags(names.map(([n]) => n), names.filter(([, c]) => settings.columns.includes(c)).map(([n]) => n),
        (v, on) => change({ columns: toggled(settings.columns, names.find(([n]) => n === v)[1], on) }, 300)),
      el("p", {}, "Aucun choisi : les dix qui montent le plus au-dessus du blanc de gaz.")),
    paletteField(),
    el("button", { className: "main", onclick: showLaser }, "Calculer les teneurs"),
    check("Blanc de gaz et ablation", "signal_parts", undefined, "Trouvés d’après la montée du signal. Les secondes où il monte ou descend sont laissées de côté."),
    el("p", { className: "note" }, "Un pic isolé pendant l’ablation est souvent une inclusion. Ouvre plusieurs fichiers ensemble pour les comparer, 12 au plus."));
}

function densityField() {
  const [x, y] = info.free.density, first = formulaField("Axe X", "density_x", x);
  return el("div", {}, first, formulaField("Axe Y", "density_y", y), namesToType(first), FORMULA_NOTE());
}

function cornersField() {
  const [top, left, right] = info.free.corners, first = formulaField("En haut", "tri_top", top);
  return el("div", {}, first, formulaField("En bas à gauche", "tri_left", left), formulaField("En bas à droite", "tri_right", right),
    namesToType(first), FORMULA_NOTE(), el("p", { className: "note" }, "Les trois sommets dans la même unité. Pour étaler les points, multiplie un sommet : 3*Y."));
}

const doi = where => el("a", { href: `https://doi.org/${where}`, target: "_blank", rel: "noopener" }, where);

/** The composition the samples are divided by, and where it was published. */
function normField(key) {
  const families = options.standards[key];
  const node = el("select", { onchange: () => { change({ [key]: node.value }); source(); } },
    ...families.map(([family, sets]) => el("optgroup", { label: family },
      ...sets.map(([id, label]) => el("option", { value: id }, label)))));
  node.value = settings[key];
  const from = el("p", { className: "note" });
  const source = () => {
    const where = families.flatMap(([, sets]) => sets).find(([id]) => id === node.value)[2];
    from.replaceChildren("Source : ", where.startsWith("10.") ? doi(where) : where);
  };
  source();
  return el("div", {}, field("Normaliser à", node), from);
}

/** What the metals are compared to: a published crust or shale, or the bottom of each core. */
function pollutionField() {
  const from = el("p", { className: "note" });
  const source = () => {
    const [, , where] = options.backgrounds.find(([id]) => id === settings.background) ?? [];
    from.replaceChildren(...(where ? ["Source : ", where.startsWith("10.") ? doi(where) : where]
      : [settings.group ? `Le niveau le plus profond de chaque groupe (${settings.group}).` : "Le niveau le plus profond du tableau.",
        " À choisir si la carotte descend plus bas que la pollution."]));
  };
  sync.push(source);
  source();
  const known = [...options.backgrounds.map(([id, label]) => [label, id]),
    ...(info.levels || settings.background === "deepest" ? [["Fond de chaque carotte", "deepest"]] : [])];
  return el("div", {},
    selectField("Fond géochimique", "background", known), from,
    current === "Facteur d'enrichissement" ? selectField("Élément de référence", "reference",
      [["Automatique", null], ...info.references.map(e => [e, e])]) : null,
    metalField(info.metals),
    el("p", { className: "note" }, "Un enrichissement n’est pas toujours une pollution : Mo, U, V et Cd s’accumulent aussi dans les fonds sans oxygène."));
}

const metalField = metals => el("div", { className: "field" }, el("div", { className: "label" }, "Métaux"),
  tags(metals, settings.metals, (v, on) => change({ metals: toggled(settings.metals, v, on) }, 300)),
  el("p", {}, "Aucun choisi : tous."));

/** Limits for the animals living in the sediment. */
const thresholdField = () => el("div", {}, metalField(info.limited),
  el("p", { className: "note" }, "Sous le TEC, un effet sur les animaux du fond est peu probable ; au-dessus du PEC, il est probable. ",
    "Seuils établis pour des sédiments d’eau douce, à prendre avec prudence en mer ou pour un sol. Source : ", doi("10.1007/s002440010075")));

/** Limits for drinking water. */
function drinkingField() {
  const from = el("p", { className: "note" });
  const source = () => {
    const [, , where] = options.guidelines.find(([id]) => id === settings.guideline);
    from.replaceChildren(settings.guideline === "EU_2020" ? "Plomb et chrome : limites en vigueur, abaissées à 5 et 25 µg/L au plus tard en 2036. * : indicateur de qualité, pas une limite de santé. "
      : "L’OMS ne fixe pas de valeur pour Na, Cl, SO₄ et Fe. ", el("a", { href: where, target: "_blank", rel: "noopener" }, "Lire le texte"));
  };
  sync.push(source);
  source();
  return el("div", {}, selectField("Limites", "guideline", options.guidelines.map(([id, label]) => [label, id])), from,
    el("p", { className: "note" }, "Sous toutes ces limites, une eau n’est pas forcément potable : bactéries, pesticides et solvants ne sont pas vus ici."));
}

const FIELD_NOTE = "Chaque ellipse contient environ 95 % des grains d’un groupe de l’article. Un grain hors des ellipses est courant : sur le porphyre de Taurus, 28 des 94 grains de forage tombent dans le champ des porphyres.";
const GRANITE_NOTE = "Pour des granites, avec plus de 5 % de quartz. Un granite post-collision peut tomber dans plusieurs champs, et la figure montre la source du magma autant que son contexte. ";
const NORM_NOTES = {
  "Basaltes normatifs (Ne-Ol-Di-Hy-Q)": "Pour des basaltes. De la gauche vers la droite, la roche a de plus en plus de silice : avec néphéline (basalte alcalin), avec olivine et hypersthène, puis avec quartz.",
  "Minéraux normatifs (CIPW)": "Les minéraux que donnerait l’analyse, calculés sans eau à partir des éléments majeurs. Une barre par roche, ou la moyenne de chaque groupe au-delà de 40 roches.",
};
const FIGURE_NOTES = {
  [ARGON_SPECTRUM]: "Un échantillon chauffé par paliers : chaque boîte est un palier, large comme sa part de ³⁹Ar, haute de ses erreurs. Des paliers voisins du même âge forment un plateau. Un spectre qui monte par marches : l’échantillon a perdu de l’argon. Un spectre en U : il en a trop.",
  [ARGON_ISOCHRON]: "La droite coupe l’axe horizontal à l’âge, et l’axe vertical à l’argon piégé. S’il n’est pas celui de l’air (tirets), l’âge du plateau est faussé et celui de l’isochrone vaut mieux. J et la constante de désintégration sont ceux que le laboratoire a utilisés, retrouvés à partir des âges du tableau.",
  [AL_MG]: "²⁶Al a disparu en quelques millions d’années. La pente dit combien il en restait quand le chondre a cristallisé, donc combien de temps après les premiers solides (CAI, ²⁶Al/²⁷Al = 5,25 × 10⁻⁵). Cette durée suppose que ²⁶Al était réparti partout pareil.",
  [COOLING]: "Chaque minéral garde son âge à partir d’une température différente. Reliés, les âges d’une même roche donnent son refroidissement. Températures de fermeture de Dodson (1973), avec les coefficients de diffusion publiés. Pour l’hélium et les traces de fission, ajoute une colonne Tc (°C). Un échantillon chauffé par paliers compte pour un âge, celui de son plateau. Un minéral qui a poussé sous sa température de fermeture donne l’âge de sa croissance, pas celui du refroidissement. Les grains d’un sédiment viennent de plusieurs roches : leurs âges ne dessinent pas un refroidissement.",
  [ACROSS]: "Un âge plus jeune vers le bord peut venir de deux choses. L’argon ou le plomb a diffusé hors du cristal : l’âge change peu à peu. Ou un fluide a remplacé le bord : l’âge change d’un coup. Les deux modèles sont ajustés, et le plus proche des analyses est en couleur franche. Quand ils se valent, il faut des analyses plus fines près du changement.",
  [OXYGEN]: "Sur la ligne terrestre (TF), l’oxygène a seulement été fractionné. Les chondres et les CAI sont sur des lignes de pente 1 : ils ont mélangé un oxygène riche en ¹⁶O et un autre plus lourd. PCM : minéraux de chondres primitifs (Ushikubo et al. 2012).",
  [OXYGEN_MG]: "Δ¹⁷O est l’écart à la ligne terrestre : il dit dans quel réservoir le chondre s’est formé. Avec le Mg#, il sépare les chondres formés avec plus ou moins de poussière et de glace. Tirets : moyennes des chondrites ordinaires H, L et LL (Clayton et al. 1991).",
  [HYDROGEN]: "L’eau de la matrice et son hydrogène. Une droite entre deux pôles est un mélange, par exemple de l’eau des argiles et de la matière organique. La Terre actuelle est près de 0 ‰ (océan) et de − 60 à − 80 ‰ (manteau).",
  "Tholéiitique ou calco-alcalin (Miyashiro)": "Au-dessus de la ligne, le magma s’enrichit en fer (tholéiitique). En dessous, il est calco-alcalin. Les ordonnées passent en échelle log si une roche n’a presque plus de MgO.",
  "Ferreux ou magnésien (Frost)": "Les granites ferreux viennent souvent d’un magma sec et réduit, les magnésiens d’un magma d’arc, plus riche en eau. Limite de Frost & Frost (2008).",
  "Volcanites, cations (Jensen)": "Pour des volcanites subalcalines, surtout anciennes et métamorphisées. (T) tholéiitique, (CA) calco-alcalin.",
  "Contexte des basaltes (Ti, V)": "Chaque ligne est un rapport Ti/V. Arcs : 10 à 20. Dorsales et arrière-arcs : 20 à 50. Basaltes alcalins : 50 à 100. À lire avec une autre figure, les domaines se recouvrent.",
  "Altération hydrothermale (AI, CCPI)": "Pour des volcanites près d’un amas sulfuré. Une roche altérée part du centre vers le minéral qui s’y forme : séricite, chlorite, carbonate ou albite.",
  "Grès et argilites (Herron)": "Fait pour des roches sédimentaires. Une roche magmatique y tombe aussi quelque part, sans que ce nom ait un sens.",
  "Nom des feldspaths (An-Ab-Or)": "Seuls les feldspaths de ton tableau sont tracés, reconnus à leur formule. Limites simplifiées d’après Deer, Howie & Zussman.",
  "Nom des pyroxènes (En-Fs-Wo)": "Seuls les pyroxènes à Ca, Mg et Fe sont tracés, les sodiques sont laissés de côté. Tout le fer est compté avec Fs, comme le manganèse. Limites à 5, 20 et 45 % de Wo.",
  "Olivines (NiO, forstérite)": "Fo et Ni baissent ensemble quand le magma cristallise. Les olivines du manteau sont vers Fo 90.",
  "Nom des spinelles (Cr-Al-Fe³⁺)": "Fe³⁺ n’est pas mesuré à la microsonde : il est calculé pour équilibrer les charges (Droop 1987). Une petite erreur sur l’analyse le change beaucoup.",
  "Spinelles (Cr#, Mg#)": "Mg# diminue vers la droite. Fe²⁺ est ce qui reste quand Fe³⁺ est calculé pour équilibrer les charges (Droop 1987).",
  "Grenats (pyrope, almandin, grossulaire)": "Le spessartine (Mn) compte avec l’almandin, l’andradite avec le grossulaire.",
  "Nom des amphiboles calciques (Si, Mg#)": "Seules les amphiboles calciques sont tracées. Fe³⁺ n’est pas mesuré à la microsonde : c’est le milieu entre le minimum et le maximum que la formule permet (Leake et al. 1997). Le nom de chaque analyse est dans le tableau à télécharger.",
  "Micas noirs (phlogopite, annite)": "Le côté droit est riche en fer, le haut en aluminium. Tout le fer est compté ensemble. Les micas blancs sont laissés de côté.",
  "Micas blancs (phengite, paragonite)": "Plus Si augmente, plus le mica tend vers la céladonite (phengite). Un point sous la ligne contient du fer ferrique à la place de l’aluminium. Na/(Na + K) donne la part de paragonite.",
  "Sulfures (Cu-Fe-S)": "En atomes. Les cercles vides sont les formules idéales. Les sulfures d’autres métaux (sphalérite, galène, arsénopyrite…) sont laissés de côté.",
  "Courbes granulométriques": "En % par φ, pour comparer des classes de largeurs différentes. Trait épais : médiane du groupe. Une taille seule dans son en-tête (0.297) est le milieu d’une classe, ou sa limite basse pour un Mastersizer 3000 ; les D10, D50 et D90 écrits à côté départagent. Avec son unité (63 µm, 4 phi), c’est sa limite basse, ce que garde un tamis.",
  "Granulométrie cumulée": "Part des grains plus fins que chaque taille. D10, D50 et D90 sont dans le tableau à télécharger.",
  "Taille et tri des grains (Folk et Ward)": "Plus bas, mieux trié : un sable de dune est en bas, une vase ou une coulée de débris en haut. φ augmente quand la taille diminue.",
  "Texture des sédiments (Folk)": "Sable, silt et argile, ramenés à 100 % sans les graviers. Le nom de chaque échantillon est dans le tableau à télécharger.",
  "Texture des sols (USDA)": "Les douze classes américaines, avec la limite sable-silt à 50 µm. Sable, limon et argile sont ramenés à 100 % sans les cailloux.",
  "Grès (Pettijohn)": "Fait pour des grès. Une roche magmatique y tombe aussi quelque part, sans que ce nom ait un sens.",
  [WATERS]: "Une eau de pluie est près de la ligne météorique. À droite de la ligne, l’eau s’est évaporée ou a échangé son oxygène avec des roches. La boîte des eaux magmatiques apparaît si un échantillon dépasse 0 ‰.",
  [CARBONATES]: "δ¹⁸O est converti d’une échelle à l’autre (Brand et al. 2014). La boîte des carbonatites apparaît si un échantillon en est proche.",
  [SULFUR]: "Une ligne par groupe, avec sa médiane. Choisis dans Groupes la colonne qui dit le minéral, le gisement ou la formation.",
  "Mercure (Δ¹⁹⁹Hg, δ²⁰²Hg)": "En hauteur, ce que la lumière fait au mercure (fractionnement indépendant de la masse). En largeur, le fractionnement ordinaire. Avec Δ²⁰¹Hg, un second graphique : la pente sépare la photoréduction de Hg(II) de celle du méthylmercure. Si le tableau n’a que δ¹⁹⁹Hg, Δ¹⁹⁹Hg est calculé.",
  "Potentiel pétrolier (S2, COT)": "Deux lectures à la fois : la quantité (TOC) et ce que la roche peut encore donner en chauffant (S2). Les tirets sont des indices d’hydrogène égaux : au-dessus de 300 plutôt de l’huile, en dessous de 200 plutôt du gaz. Sous 0,5 % de TOC, ces mesures sont peu fiables.",
  "Type et maturité de la matière organique (HI, Tmax)": "Le type de kérogène en hauteur, la maturité vers la droite : la fenêtre à huile s’ouvre vers 435 °C. L’indice d’hydrogène baisse quand la roche mûrit : une roche mature paraît d’un type moins bon qu’à l’origine. Tmax n’est pas fiable quand S2 est très petit.",
  "Type de matière organique (HI, OI)": "L’équivalent du diagramme de van Krevelen, fait à partir de la pyrolyse. Les limites sont celles de l’indice d’hydrogène seul. Des carbonates ou une roche altérée augmentent l’indice d’oxygène.",
  "Source de la matière organique (C/N, δ¹³C)": "Les algues ont peu de carbone pour leur azote, les plantes terrestres beaucoup. C/N est en atomes : calculé depuis TOC et l’azote total, sinon un C/N du tableau est pris comme un rapport de masses, sauf si son en-tête dit « atomic » ou « molar ». L’azote des argiles fait baisser C/N quand il y a peu de TOC.",
  "Soufre et carbone organique (S, COT)": "Sous une mer oxygénée de salinité normale, le carbone et le soufre augmentent ensemble (C/S de 2,8 ± 0,8). Plus de soufre : un milieu sans oxygène, ou du soufre ajouté ensuite. Moins : de l’eau douce, ou trop peu de fer ou de sulfate. Le rapport a été établi avec le soufre de la pyrite, le tableau donne souvent le soufre total.",
  [ZR_SATURATION]: "La température à laquelle ce magma, s’il était liquide, serait juste saturé en zircon. C’est une température maximale si la roche a des zircons hérités, minimale si elle n’en a pas. Une roche riche en cristaux accumulés n’est pas un liquide. Les roches hors du domaine des expériences ne sont pas dessinées.",
  "Saturation en apatite (P₂O₅, SiO₂)": "La température à laquelle ce magma serait juste saturé en apatite. Trop haute pour un granite hyperalumineux (A/CNK au-dessus de 1,1), où l’apatite est plus soluble. Les roches hors de 45 à 75 % de SiO₂ ne sont pas dessinées.",
  "Pression et température (amphibole)": "La pression vient de l’aluminium. Elle vaut pour un granite presque solide, avec quartz, plagioclase, feldspath potassique, biotite, magnétite et ilménite ou titanite, et pour le bord des cristaux. La température est celle de l’équation 5 de Putirka (2016).",
  [CPX_T]: "Le clinopyroxène seul, sans le verre ni le liquide. L’équation demande la pression.",
  [CPX_LIQUID]: "Chaque clinopyroxène est comparé aux verres et aux roches du tableau. La pression et la température sont la moyenne de celles des liquides avec qui il peut être en équilibre (fer et magnésium). La croix donne l’erreur des équations : la profondeur d’un seul cristal est peu précise, regarde le nuage entier. Une roche riche en cristaux accumulés n’est pas un liquide.",
  [TWO_PYROXENES]: "Chaque clinopyroxène est comparé aux orthopyroxènes avec qui il peut être en équilibre (fer et magnésium). Ni la composition du liquide ni son eau ne comptent. La croix donne l’erreur des équations.",
  [OLIVINE_LIQUID]: "La température à laquelle l’olivine et un liquide du tableau sont en équilibre. Seuls les liquides au bon rapport Fe/Mg comptent. L’équation demande la pression et l’eau.",
  [WET]: "Plus un magma est riche en eau, plus le plagioclase qui y pousse est calcique. L’eau est celle du liquide avec lequel il est en équilibre. Calé de 750 à 1244 °C, de An 17 à 95 et de 45 à 80 % de SiO₂.",
  [PLAGIOCLASE_LIQUID]: "La température à laquelle le plagioclase et un liquide du tableau sont en équilibre. L’eau change beaucoup le résultat : donne-la si tu la connais.",
  [MELTING]: "La pression et la température auxquelles chaque basalte a quitté le manteau. On lui rend l’olivine qu’il a perdue, jusqu’à ce qu’il soit en équilibre avec celle du manteau. Un basalte qui a perdu d’autres minéraux, ou qui vient d’une pyroxénite, donne un résultat faux.",
  [DURATION]: "Le bord d’une olivine change quand un magma plus chaud arrive, puis le fer et le magnésium diffusent vers le cœur. La forme du profil donne le temps écoulé jusqu’à l’éruption. Neuf cristaux au plus sur la figure, tous dans le tableau des durées. L’intervalle ne compte pas l’erreur de la loi de diffusion : ses auteurs trouvent les mesures à moins d’un facteur 3 d’elle.",
  [RHODES]: "Un cristal dans la bande grise a pu cristalliser du liquide de son échantillon. Au-dessus, il vient d’un liquide plus riche en magnésium, ou la roche a perdu des cristaux. En dessous, il vient d’un liquide plus évolué, ou la roche en a accumulé.",
  [GARNET_BIOTITE]: "L’échange de fer et de magnésium entre le grenat et la biotite. Les expériences vont de 550 à 800 °C, avec un grenat pauvre en calcium et en manganèse (moins de 20 % du site) et une biotite pauvre en titane et en aluminium.",
  [HAFNIUM]: "L’hafnium des zircons dit d’où venait leur magma. Près de la ligne du manteau, il vient d’en sortir. Sous zéro (CHUR), une vieille croûte a refondu, et les lignes grises donnent l’époque où elle avait quitté le manteau.",
  "Spectre d'âges U-Pb (zircons détritiques)": "Les âges des zircons d’un sable ou d’un grès. Chaque pic est une époque de magmatisme dans les roches qui l’ont nourri, et les grains les plus jeunes limitent l’âge du dépôt.",
  "Contexte des granites (Rb, Y + Nb)": GRANITE_NOTE + "Rb est mobile : pour une roche altérée, vois aussi Nb-Y ou Ta-Yb.",
  "Contexte des granites (Nb, Y)": GRANITE_NOTE + "Arc et collision ne sont pas séparés ici. Tirets : limite haute des granites de dorsale anormale.",
  "Contexte des granites (Rb, Yb + Ta)": GRANITE_NOTE + "Rb est mobile : pour une roche altérée, vois aussi Nb-Y ou Ta-Yb.",
  "Contexte des granites (Ta, Yb)": GRANITE_NOTE + "Sans élément mobile, et avec les quatre contextes. Tirets : limite haute des granites de dorsale anormale.",
  "Fertilité du magma (zircon, Lu et al. 2016)": "Le zircon garde la trace d’un magma oxydé et riche en eau, favorable aux porphyres à cuivre. Un magma fertile n’est pas forcément un gisement.",
  "Oxybarométrie et température (zircon)": "En hauteur, l’oxydation du magma : son écart au tampon FMQ (Loucks et al. 2020, erreur ± 0,6 unité log). En largeur, la température de cristallisation, d’après le titane (Ferry & Watson 2007). À lire par population, pas grain par grain.",
  "Roche ou gisement (apatite)": "Le grain vient-il d’un gisement, d’une carbonatite ou d’une roche sans minerai ? Les gabbros de dorsale et beaucoup de diorites sans minerai tombent aussi dans le champ des gisements. " + FIELD_NOTE,
  "Type de gisement (apatite)": "De quel type de gisement vient le grain ? Pour des grains qui viennent d’un gisement. Avec Mg et Pb, un deuxième diagramme s’ajoute. " + FIELD_NOTE,
  "Porphyre ou skarn (apatite)": "Quel porphyre, ou quel skarn ? Pour des grains qui viennent de l’un des deux. " + FIELD_NOTE,
  "Halogènes F-Cl-OH (apatite)": "Ce qui remplit le site des halogènes : fluor, chlore ou OH. OH n’est pas mesuré : c’est la place que F et Cl laissent dans le minéral.",
};

/** The columns of a log: which core, which elements or minerals, which events across. */
function profileField() {
  const columns = tags(info.columns_of_profile, settings.columns,
    (v, on) => change({ columns: toggled(settings.columns, v, on) }, 300));
  const marks = el("textarea", { rows: 3, value: settings.marks, placeholder: "2,5 - 3 : Zone 1\n5 : Niveau 2",
    oninput: () => change({ marks: marks.value }, 500) });
  return el("div", {}, coreField(),
    el("div", { className: "field" }, el("div", { className: "label" }, "Colonnes"), columns,
      el("p", {}, "Aucune choisie : choix automatique. 10 au plus.")),
    field("Événements", marks, { hint: "Un par ligne : une profondeur ou un intervalle, puis son nom." }),
    selectField("Unité des éléments", "profile_unit", profileUnits(["Celle du fichier", "file"]), {},
      { hint: "Les valeurs sont converties. Les oxydes ne changent pas." }),
    paletteSelect("Couleurs des colonnes", "column_colors"), fold("Chaque colonne : unité, points, aire", columnPointsField()));
}

const coreField = () => info.groups.length > 1
  ? field("Carotte ou coupe", select([["Toutes ensemble", ""], ...info.groups.map(g => [g.name, g.name])],
    info.groups.some(g => g.name === settings.core) ? settings.core : "", v => change({ core: v }))) : null;

/** A picto as the figure draws it. */
function pictoIcon({ strokes, color }) {
  const SVG = "http://www.w3.org/2000/svg", svg = document.createElementNS(SVG, "svg");
  const ink = color || "#000";
  svg.setAttribute("viewBox", "-68 -68 136 136");
  svg.setAttribute("aria-hidden", "true");
  for (const [kind, xs, ys] of strokes) {
    const path = document.createElementNS(SVG, "path");
    path.setAttribute("d", "M" + xs.map((x, i) => `${x} ${-ys[i]}`).join("L") + (kind === "line" ? "" : "Z"));
    path.setAttribute("fill", kind === "ink" ? ink : kind === "paper" ? "#fff" : "none");
    path.setAttribute("stroke", ink);
    path.setAttribute("stroke-width", kind === "ink" ? 3 : 9);
    svg.append(path);
  }
  return svg;
}

const pictoNamed = name => options.facies.pictos.flatMap(k => k.pictos).find(p => p.french === name);
const libraryAt = { facies: 0, pictos: 0, ages: 0 };        // what the lists show, kept from one figure to the next

/** The log: what is typed in each box is drawn at once, one thing per line. */
function logField() {
  const box = (label, key, rows, placeholder, hint) => {
    const area = el("textarea", { rows, value: settings[key], placeholder, spellcheck: false, className: "typed",
      oninput: () => change({ [key]: area.value }, 600),
      onkeydown: e => {                           // cells typed by hand as they would be pasted
        if (e.key !== "Tab" || e.shiftKey || !/^[\d.,\s-]+$/.test(lineOf(area).text)) return;
        e.preventDefault();
        put(area, "\t");
      } });
    return { area, node: field(label, area, { hint }) };
  };
  const put = (area, text) => {
    area.setRangeText(text, area.selectionStart, area.selectionEnd, "end");
    area.dispatchEvent(new Event("input"));
  };
  const lineOf = area => {
    const from = area.value.lastIndexOf("\n", area.selectionStart - 1) + 1, end = area.value.indexOf("\n", from);
    return { text: area.value.slice(from, end < 0 ? undefined : end) };
  };
  const curves = box("Écrire les courbes", "curves", 4, "d13C bulk + d13C n-C27\nHg : 50\nHg/TOC si TOC > 0.5",
    "Une colonne par ligne. Vide : choix automatique.");
  const missing = el("p", { className: "note", hidden: true });
  const told = () => {
    const names = current === LOG && settings.curves.trim() ? places?.ignored || [] : [];
    missing.hidden = !names.length;
    missing.textContent = "Pas trouvé dans le tableau : " + names.join(", ");
  };
  const unread = el("p", { className: "note", hidden: true });
  const toldToo = () => {
    const words = current === LOG && settings.facies.trim() ? places?.unread || [] : [];
    unread.hidden = !words.length;
    unread.textContent = "Pas reconnu : " + words.join(", ");
  };
  const notAges = el("p", { className: "note", hidden: true });
  const toldAges = () => {
    const words = current === LOG && settings.ages.trim() ? places?.not_ages || [] : [];
    notAges.hidden = !words.length;
    notAges.textContent = "Hors de la charte, sans couleur : " + words.join(", ");
  };
  const tellers = [told, toldToo, toldAges];
  const outOfSight = el("p", { className: "note", hidden: true });
  tellers.push(() => {
    const words = current === LOG && settings.ages.trim() ? places?.hidden_ages || [] : [];
    outOfSight.hidden = !words.length;
    outOfSight.textContent = `Pas dans les colonnes choisies : ${words.join(", ")}. ${words.length > 1 ? "Coche leurs colonnes pour les" : "Coche sa colonne pour le"} voir.`;
  });
  sync.push(...tellers);
  tellers.forEach(tell => tell());
  /** Columns of the log, shown or not; what is typed stays. */
  const usual = ["period", "epoch", "age", "layers", "environment", "facies", "beds", "pictos"];
  const picks = (label, columns) => el("div", { className: "field", role: "group", ariaLabel: label }, el("div", { className: "label" }, label),
    el("div", { className: "picks" }, ...columns.map(([id, name]) =>
      el("label", { className: "check" }, el("input", { type: "checkbox", checked: (settings.log_columns || usual).includes(id), onchange: e => {
        const kept = new Set(settings.log_columns || usual);
        if (e.target.checked) kept.add(id); else kept.delete(id);
        change({ log_columns: [...kept] });
      } }), name))));
  const ages = box("Âges", "ages", 4, "10 - 13 : Turonien\n13 - 18 : Cénomanien",
    "Un étage apporte sa série et son système.");
  const layers = box("Autres colonnes", "layers", 5, "Formation\n10 - 14 : Formation A\n14 - 18 : Formation B #F4C27A",
    "Un titre, puis ses intervalles. Une couleur peut finir la ligne, ici comme dans les autres cases.");
  const beds = box("Roches", "beds", 4, "10 - 12 : sable, glauconie\n12 - 15 : argile, racines, 80 %",
    "Des lignes collées depuis Excel marchent aussi : haut, bas, roche. Un nombre en % règle la largeur du banc.");
  const facies = box("Faciès", "facies", 4, "10 - 12 : barre de méandre, rides\n12 - 15 : plaine d’inondation, racines",
    "Le milieu suit le faciès. Un nom à toi marche aussi.");
  const marks = box("Repères", "marks", 5, "11 - 12 : Zone 1\n16 : Niveau 2\nHg | 13 : Pic 1\nd13C bulk | 15 - 14 : Baisse");
  const key = box("Noms et couleurs", "log_key", 3, "coquilles : Coquilles d’Unio\nargile : Argile silteuse #E9E4DA\nlacune :",
    "Une roche, un picto, un âge ou un faciès, son nom dans la légende, sa couleur. Rien après « : » le retire de la légende.");
  const typed = (label, key, placeholder, hint, read = v => v) => {
    const input = el("input", { type: "text", value: settings[key] ?? "", placeholder, oninput: () => {
      const value = read(input.value);
      if (value !== undefined) change({ [key]: value }, 600);
    } });
    return field(label, input, { hint });
  };
  const number = text => {
    const value = Number(text.replace(",", "."));
    return !text.trim() ? null : value > 0 ? value : undefined;
  };
  const color = (label, key) => field(label, el("input", { type: "color", value: settings[key],
    oninput: e => change({ [key]: e.target.value }, 80) }));
  const cm = v => `${decimal(v)} cm`;
  const examples = rows => el("ul", {}, ...rows.map(([typed, does]) => el("li", {}, el("code", {}, typed), " : " + does)));
  const parts = [
    ["Couches", () => [unread, notAges, outOfSight, layersNow(told => sync.push(told)),
      fold("Colonnes à montrer", picks("Âges", [["period", "Système"], ["epoch", "Série"], ["age", "Étage"], ["era", "Érathème"], ["eon", "Éonothème"]]),
        picks("Description", [["layers", "Autres colonnes"], ["environment", "Milieu"], ["facies", "Faciès"], ["beds", "Lithologie"], ["pictos", "Pictos"]])),
      fold(TYPED, beds.node, facies.node, ages.node, layers.node, marks.node, examples([["11 - 12 : Zone 1", "une bande de couleur"], ["11 - 12", "une bande grise"],
        ["16 : Niveau 2", "une ligne"], ["Hg | 13 : Pic 1", "un nom sur la courbe Hg"], ["Hg | 15 - 14 : Baisse", "une flèche sur la courbe Hg"]])),
      settings.ages.trim() ? chart() : null]],
    ["Courbes", () => [missing, curveButtons(told => sync.push(told)),
      check("Montrer les points", "log_points"),
      fold("Points et aire de chaque colonne", columnPointsField()),
      fold("Rapports, seuils, échelles, couleurs", curves.node,
        examples([["A + B", "deux courbes sur le même axe"], ["A/B", "un rapport"], ["A : 50", "une ligne à 50"],
          ["A : 0 à 1 nom", "une bande grise"], ["A log", "une échelle logarithmique"],
          ["A si B > 0.5", "seulement les échantillons où B dépasse 0,5"], ["A #C4302B tirets", "la couleur et le trait, ou pointillés"],
          ["A [0 - 60]", "les bornes de l’axe, [60 - 0] l’inverse"], ["A \"Mercure (ppb)\"", "un autre nom"]]))]],
    ["Aspect", () => [
      selectField("Langue du log", "log_language", [["Anglais", "en"], ["Français", "fr"]]),
      selectField("Légende du log", "log_key_place", [["En bas", "bottom"], ["À droite", "right"], ["Sans légende", "none"]]),
      selectField("Colonne des faciès", "log_facies_text", [["Le nom, ou le code si trop petit", "auto"], ["Toujours le nom", "name"], ["Toujours le code", "code"]]),
      rangeField("Hauteur de la coupe", "log_height", [5, 60, 0.5], cm),
      rangeField("Largeur des courbes", "log_curve_width", [1.5, 12, 0.1], cm),
      typed("Montrer seulement", "log_window", "12 - 14", "Un intervalle de l’échelle. Vide : toute la coupe."),
      fold("Noms et couleurs de la légende", key.node),
      fold("Échelle et autres largeurs",
        typed("Titre de l’échelle", "log_scale", "Titre de départ"),
        typed("Une graduation tous les", "log_step", "Automatique", null, number),
        rangeField("Largeur de la lithologie", "log_bed_width", [1, 8, 0.1], cm),
        rangeField("Largeur des âges et du milieu", "log_layer_width", [0.5, 5, 0.1], cm),
        rangeField("Largeur des faciès", "log_facies_width", [0.5, 6, 0.1], cm),
        rangeField("Taille des pictos", "log_picto_size", [0.5, 3, 0.1], v => `× ${decimal(v)}`)),
      fold("Couleurs et traits",
        selectField("Couleurs des courbes", "log_colors", [["Noir", null], ...options.palettes.map(([name, id]) => [name, id])], {},
          { hint: "Pour la première courbe de chaque colonne. Plusieurs carottes ensemble gardent la couleur de leur groupe." }),
        rangeField("Épaisseur des courbes", "log_line", [0.2, 5, 0.1], decimal),
        color("Zones nommées", "log_band"), color("Lignes, flèches et noms des repères", "log_accent"))]],
  ];
  const inside = el("div");
  const tabs = el("div", { className: "parts", role: "group", ariaLabel: "Parties du log" }, ...parts.map(([name]) =>
    el("button", { type: "button", "data-part": name, onclick: () => open(name) }, name)));
  const open = name => {
    partOfLog = name;
    [...tabs.children].forEach(b => b.setAttribute("aria-pressed", b.dataset.part === name));
    inside.replaceChildren(...parts.find(([n]) => n === name)[1]().filter(Boolean));
    syncPanel();
  };
  open(partOfLog);
  return el("div", { className: "log" }, coreField(), tabs, inside);
}
let partOfLog = "Couches";
const TYPED = "Taper ou coller une liste";

const chart = () => el("p", { className: "source" }, "Noms et couleurs : ",
  el("a", { href: "https://stratigraphy.org/chart", target: "_blank", rel: "noopener" }, "charte chronostratigraphique internationale"), ", ICS, CC BY 4.0.");

/** What a line is called in a list: its rock, facies or age, else its pictos. */
const titleOf = words => partsOf(words).find(p => !isPicto(p) && !/^\d{1,3}\s*%$/.test(p)) || partsOf(words).filter(isPicto).join(", ") || "Sans nom";

/** The pattern of a rock, or the color of a facies or of an age, as the figure has it. */
function swatchOf(kind, words) {
  const name = plainText(titleOf(words)), own = colorOf(words);
  if (own) return { style: `background: ${own}` };
  if (kind === "beds") {
    const i = options.facies.rocks.findIndex(r => plainText(r) === name);
    return i < 0 ? {} : { className: "pattern", style: `background-position-y: ${-24 * i}px` };
  }
  const milieus = [...options.facies.environments, ...options.facies.codes];
  const color = kind === "facies" ? milieus.find(m => m.facies.some(f => [f.code, f.french, f.french.replace(/\s*\(.*\)/, "")].some(n => n && plainText(n) === name)))?.color
    : kind === "ages" ? options.ages.flatMap(f => f.units).find(u => plainText(u.french) === name)?.color
    : kind === "marks" ? settings.log_band : null;
  return color ? { style: `background: ${color}` } : {};
}

/** The list of the layers, which follows what is typed. */
function layersNow(follow) {
  const node = el("div");
  let shown;
  follow(() => {
    const now = JSON.stringify([...Object.keys(KINDS).map(kind => settings[kind]), settings.log_columns, info.level_unit]);
    if (now !== shown) node.replaceChildren(layerList());
    shown = now;
    markRow();
  });
  return node;
}

/** Every layer typed or drawn, by column. A click opens it as a click on the figure does. */
function layerList() {
  const unit = info.level_unit ? ` ${info.level_unit}` : "", blocks = [];
  const row = (kind, line, index) => {
    const known = line.from !== undefined, pictos = known ? partsOf(line.words).filter(isPicto) : [];
    return el("button", { type: "button", "data-line": `${kind} ${index}`, onclick: () => {
      if (known) return openLayer({ ...line, index, kind });
      opened.add(TYPED);                            // a mark on a curve, or a line that says nothing yet: as it was typed
      buildPanel();
      const area = [...document.querySelectorAll("#set .typed")].find(a => a.value === settings[kind]);
      area.scrollIntoView({ block: "center" });
      area.focus({ preventScroll: true });
    } },
      el("span", { ...swatchOf(kind, line.words || ""), role: "presentation" }),
      el("span", {}, known ? titleOf(line.words) : line.text.trim(), known && !pictos.includes(titleOf(line.words)) ? el("span", { className: "icons" },
        ...pictos.slice(0, 5).map(p => pictoIcon(options.facies.pictos.flatMap(k => k.pictos).find(k => plainText(k.french) === plainText(p))))) : null),
      known ? el("small", {}, line.to === null ? levelOut(line.from) + unit : `${levelOut(line.from)} à ${levelOut(line.to)}${unit}`) : null);
  };
  for (const [kind, heading] of [["beds", "Roches"], ["facies", "Faciès"], ["ages", "Âges"], ["layers", ""], ["marks", "Repères"]]) {
    const lines = linesOf(kind).map((line, index) => [line, index]);
    if (!lines.length) continue;
    const away = settings.log_columns && kind in { beds: 1, facies: 1, layers: 1 } && !settings.log_columns.includes(kind) ? " (colonne masquée)" : "";
    let rows = el("div", { className: "rows" });
    const start = title => blocks.push(el("h3", {}, title + away), rows = el("div", { className: "rows" }));
    if (heading) start(heading);
    for (const [line, index] of lines) {
      if (kind === "layers" && line.from === undefined) start(line.text.trim());
      else {
        if (!rows.isConnected && !blocks.includes(rows)) start("Autre colonne");
        rows.append(row(kind, line, index));
      }
    }
  }
  if (settings.beds.trim()) showPatterns();
  if (blocks.length) return el("div", { className: "layers" }, ...blocks);
  return el("div", { className: "empty" }, el("b", {}, "Ton log est vide."),
    el("p", {}, "Clique sur la figure, là où une couche se termine. Choisis ensuite la roche, le faciès ou l’âge : la couche se dessine."));
}

/** The columns of the table as buttons: on, the curve is drawn. */
function curveButtons(follow) {
  const bare = text => text.replace(/\s*[([][^()[\]]+[)\]]\s*$/, "").trim();
  const typed = () => (settings.curves.trim() ? settings.curves : places?.log?.curves || "").split(/[;\n]/).filter(line => line.trim());
  // "Hg [0 - 60]", "Hg : 50", "Hg si TOC > 1" are all the curve Hg
  const head = line => line.split(/\s*(?:[:#"[]|\bsi\b|\b(?:log|tirets|pointillés)\b)/)[0];
  const names = line => columns.includes(bare(line)) ? [bare(line)] : head(line).split(/\s\+\s/).map(bare);
  const columns = info.columns_of_profile.map(bare);
  const nodes = columns.map(c => el("button", { type: "button", onclick: () => {
    const lines = typed(), at = lines.findIndex(line => names(line).includes(c));
    if (at < 0) lines.push(c);
    else if (names(lines[at]).length === 1) lines.splice(at, 1);
    else {
      const start = head(lines[at]);
      lines[at] = start.split(/\s\+\s/).filter(n => bare(n) !== c).join(" + ") + lines[at].slice(start.length);
    }
    if (!lines.length) return say("Garde au moins une courbe.");
    change({ curves: lines.map(line => line.trim()).join("\n") }, 0, null);
    buildPanel();
  } }, c));
  const told = () => {
    const on = typed().flatMap(names);
    nodes.forEach((node, i) => node.setAttribute("aria-pressed", String(on.includes(columns[i]))));
    auto.hidden = !settings.curves.trim();
  };
  const auto = el("button", { type: "button", className: "link", onclick: () => { change({ curves: "" }, 0, null); buildPanel(); } }, "Revenir au choix automatique");
  follow(told);
  told();
  return el("div", { className: "field" }, el("div", { className: "label" }, "Courbes dessinées"), el("div", { className: "tags" }, ...nodes), auto);
}

const paletteSelect = (label, key) => selectField(label, key, options.palettes.map(([name, id]) => [name, id]));

/** The look of every figure, in one choice. */
function lookField() {
  const color = field("Couleur des bandeaux", el("input", { type: "color", value: settings.band_color,
    oninput: e => change({ band_color: e.target.value }, 80) }));
  return el("div", {}, field("Style des figures", select([["Simple", "simple"], ["Poster : bandeaux et cadres épais", "band"]], settings.look, v => {
    change(v === "band" ? { look: v, font: "Carlito", palette: "Log" } : { look: v, font: "sans-serif", palette: "Okabe-Ito" });
    buildPanel();
  })), settings.look === "band" || current === "Profil en profondeur" ? color : null);
}

/** Where the recommended values come from, and the measured ones beside them. */
function accuracyField() {
  const list = el("ul", { className: "note" });
  sync.push(() => list.replaceChildren(...info.materials.map(m => el("li", {}, `${m.name} : `,
    ...m.sources.flatMap(([reference, where], i) => [i ? " ; " : "", `${reference}, `, doi(where)])))));
  return el("div", { className: "field" }, el("div", { className: "label" }, "Valeurs recommandées"), list,
    el("button", { className: "link", onclick: async () => {
      const [head, ...rows] = await ask("accuracy", { settings: JSON.stringify(settings) });
      const order = [1, 6, 3, 5, 4, 2];   // the difference first: a phone shows three or four columns
      dialog(el("h2", {}, "Mesuré et recommandé"),
        info.recalibration ? el("p", {}, `Concentrations recalées sur ${info.recalibration.name}.`) : null,
        el("p", {}, "Oxydes en %, éléments en ppm. Un minéral naturel varie d’un cristal à l’autre : sa valeur est la moyenne des sources citées. ", el("button", { className: "link", onclick: () =>
          save("\ufeff" + [head, ...rows].map(r => r.map(tr).join(english ? "," : ";")).join("\n"), `${tr("materiaux_de_reference")}.csv`) }, "Télécharger (.csv)")),
        ...[...new Set(rows.map(r => r[0]))].flatMap(name => [el("h3", {}, name),
          el("div", { className: "wide" }, el("table", {},
            el("thead", {}, el("tr", {}, ...order.map(i => el("th", {}, head[i])))),
            el("tbody", {}, ...rows.filter(r => r[0] === name).map(r =>
              el("tr", {}, ...order.map(i => el("td", {}, r[i])))))))]));
    } }, "Voir le tableau des écarts"));
}

async function showCalculated() {
  const { rows: [head, ...rows], file } = await ask("calculated", { settings: JSON.stringify(settings) });
  if (head.length < 4 && !rows.some(r => r.length > 2 && r.at(-1))) return dialog(el("h2", {}, "Valeurs calculées"), el("p", {}, "Rien à calculer avec les colonnes de ce tableau."));
  const shown = rows.slice(0, 200);
  dialog(el("h2", {}, "Valeurs calculées"),
    el("p", {}, `${plural(rows.length, "analyse")}${rows.length > shown.length ? `, les ${shown.length} premières ici` : ""}. `,
      el("button", { className: "link", onclick: () => save(file, `${tr("valeurs_calculees")}.csv`) }, "Télécharger (.csv)")),
    el("div", { className: "wide long" }, el("table", {}, el("thead", {}, el("tr", {}, ...head.map(h => el("th", {}, h)))),
      el("tbody", {}, ...shown.map(r => el("tr", {}, ...r.map(c => el("td", {}, c))))))));
}

/** n, mean and scatter of every value, by group: a table for the paper. */
async function showSummary() {
  const { rows: [head, ...rows], file } = await ask("summary", { settings: JSON.stringify(settings) });
  const groups = [...new Set(rows.map(r => r[0]))], shown = groups.slice(0, 30);
  if (!rows.length) return dialog(el("h2", {}, "Résumé"), el("p", {}, "Rien à résumer avec les colonnes de ce tableau."));
  dialog(el("h2", {}, settings.group ? "Résumé par groupe" : "Résumé"),
    el("p", {}, `${settings.group ? plural(groups.length, "groupe") + (groups.length > shown.length ? `, les ${shown.length} premiers ici` : "") : "Toutes les analyses ensemble"}${info.materials.length && !settings.hide_materials ? ", matériaux de référence compris" : ""}. `,
      el("button", { className: "link", onclick: () => save(file, `${tr("resume_par_groupe")}.csv`) }, "Télécharger (.csv)")),
    ...shown.flatMap(name => [settings.group ? el("h3", {}, name) : null,
      el("div", { className: "wide" }, el("table", {}, el("thead", {}, el("tr", {}, ...head.slice(1).map(h => el("th", {}, h)))),
        el("tbody", {}, ...rows.filter(r => r[0] === name).map(r => el("tr", {}, ...r.slice(1).map(c => el("td", {}, c)))))))]).filter(Boolean));
}

/** The whole table put back on the recommended values of one material. */
function recalibrateField() {
  const box = el("div", {});
  const key = () => JSON.stringify([info.materials, info.recalibration, settings.recalibrate, settings.recalibrate_drift]);
  let drawn = null;
  const show = () => {
    if (key() === drawn) return;
    drawn = key();
    if (!info.materials.length) return box.replaceChildren();
    const done = info.recalibration, chosen = info.materials.find(m => m.key === settings.recalibrate);
    const drift = chosen && check("Suivre la dérive", "recalibrate_drift", undefined, chosen.count < 3
      ? "Il faut trois analyses de ce matériau." : "Une droite par ses analyses, dans l’ordre du tableau, au lieu de leur moyenne.");
    if (drift) drift.querySelector("input").disabled = chosen.count < 3;
    box.replaceChildren(...[
      field("Recaler les concentrations sur", select([["Aucun matériau", null], ...info.materials.map(m => [`${m.name} (${m.count})`, m.key])],
        settings.recalibrate, v => change({ recalibrate: v, recalibrate_drift: false })),
        { hint: chosen ? null : "Multiplie chaque élément par valeur recommandée / valeur mesurée. À faire si ton appareil ne l’a pas déjà fait." }),
      drift,
      done && el("div", { className: "note" }, el("details", {}, el("summary", {}, `${plural(done.factors.length, "valeur")} recalée${done.factors.length > 1 ? "s" : ""}`),
        el("p", {}, done.factors.map(([c, f]) => `${c} ${f}`).join(", ") || "Aucune")),
        ...[done.scattered.length ? el("p", {}, `Pas recalés, leurs analyses de ${done.name} sont trop dispersées : ${done.scattered.join(", ")}.`) : null,
        done.unknown.length ? el("p", {}, `Pas recalés, sans valeur recommandée : ${done.unknown.join(", ")}.`) : null,
        el("p", {}, "Choisis un matériau proche de tes échantillons : un verre ne corrige pas bien un minéral ou une poudre.")].filter(Boolean)),
    ].filter(Boolean));
  };
  show();
  sync.push(show);
  return box;
}

/** The analyses of glasses and minerals of known composition, among the samples. */
function materialsField() {
  const box = check("Retirer les matériaux de référence", "hide_materials", undefined, " ");
  sync.push(() => {
    box.hidden = !info.materials.length;
    box.lastChild.textContent = info.materials.map(m => `${m.name} (${m.count})`).join(", ")
      + ". Ils restent dans les figures de qualité des mesures.";
  });
  return box;
}

/** One line or several, and the errors the table does not give. */
function isochronField() {
  const [x, y] = { "Rb-Sr": ["⁸⁷Rb/⁸⁶Sr", "⁸⁷Sr/⁸⁶Sr"], "Sm-Nd": ["¹⁴⁷Sm/¹⁴⁴Nd", "¹⁴³Nd/¹⁴⁴Nd"],
    "Lu-Hf": ["¹⁷⁶Lu/¹⁷⁷Hf", "¹⁷⁶Hf/¹⁷⁷Hf"], "Re-Os": ["¹⁸⁷Re/¹⁸⁸Os", "¹⁸⁷Os/¹⁸⁸Os"], "Re-Os (molybdénite)": ["¹⁸⁷Re", "¹⁸⁷Os"] }[current.replace("Isochrone ", "")];
  const osmium = current.includes("Re-Os");
  const percent = (ratio, key, min, max) => {
    const input = el("input", { type: "number", min, max, step: "any", value: settings[key], oninput: () =>
      input.value !== "" && input.validity.valid && change({ [key]: +input.value }, 400) });
    return field(`Incertitude sur ${ratio} (%, 2σ)`, input);
  };
  const given = el("p", { className: "note" }, "Incertitudes lues dans ton tableau.");
  const assumed = el("div", {}, percent(x, osmium ? "iso_re" : "iso_x", 0.01, 20),
    osmium ? percent(y, "iso_os", 0.01, 20) : percent(y, "iso_y", 0.0001, 1),
    el("p", { className: "note" }, "Supposées là où ton tableau n’en donne pas (colonne 2σ ou 2SE à droite). L’âge et le MSWD en dépendent."));
  sync.push(() => {
    given.hidden = !info.errors_given[current];
    assumed.hidden = !given.hidden;
  });
  return el("div", {},
    current === MOLYBDENITE ? el("p", { className: "note" }, "La molybdénite prend du rhénium et presque pas d’osmium : la droite doit passer par zéro. L’âge de chaque analyse est dans le tableau à télécharger (« Re-Os model age »).") : null,
    settings.group ? check("Une isochrone par groupe", "iso_by_group", undefined,
      "Une isochrone n’a de sens que pour des roches ou minéraux formés ensemble.") : null,
    given, assumed);
}

const FIT_NOTES = {
  auto: "Un âge concordia si les points sont sur la courbe et ne diffèrent que de leurs erreurs, sinon une discordia si elle est nette.",
  discordia: "La droite ajustée aux points coupe la concordia deux fois. En haut, souvent l’âge du minéral. En bas, un événement qui lui a fait perdre du plomb, ou rien de précis si la perte s’est faite en plusieurs fois.",
  concordia: "L’âge unique le plus proche de tous les points (Ludwig, 1998). Il n’existe que s’ils sont sur la courbe.",
  none: "La courbe et les ellipses, sans calcul.",
};

/** Which age is worked out, for which points, and the errors the table does not give. */
function concordiaField() {
  const about = el("p", { className: "note" });
  const explain = () => { about.textContent = FIT_NOTES[settings.upb_fit ?? "none"]; };
  explain();
  const percent = (ratio, key) => {
    const input = el("input", { type: "number", min: 0.01, max: 50, step: "any", value: settings[key], oninput: () =>
      input.value !== "" && input.validity.valid && change({ [key]: +input.value }, 400) });
    return field(`Incertitude sur ${ratio} (%, 2σ)`, input);
  };
  const given = el("p", { className: "note" }, "Incertitudes lues dans ton tableau.");
  const assumed = el("div", {}, percent("²⁰⁶Pb/²³⁸U", "upb_68"), percent("²⁰⁷Pb/²⁰⁶Pb", "upb_76"),
    el("p", { className: "note" }, "Supposées là où ton tableau n’en donne pas. Les ellipses, les âges et le MSWD en dépendent."));
  const unsaid = field("Les erreurs du fichier valent", select([["1σ", 1], ["2σ", 2]], settings.errors_read, v => change({ errors_read: v })),
    { hint: "Leurs en-têtes ne le disent pas. Vérifie dans le logiciel de ton appareil." });
  sync.push(() => {
    given.hidden = !info.errors_given[current];
    assumed.hidden = !given.hidden;
    unsaid.hidden = !info.upb_unsaid;
  });
  return el("div", {},
    field("Âge calculé", select([["Automatique", "auto"], ["Discordia, deux intercepts", "discordia"], ["Âge concordia", "concordia"], ["Aucun", null]],
      settings.upb_fit, v => { change({ upb_fit: v }); explain(); })), about,
    settings.group ? check("Un âge par groupe", "iso_by_group", undefined,
      "Une discordia n’a de sens que pour des grains de même histoire.") : null,
    given, assumed, unsaid,
    el("p", { className: "note" }, "Ellipses et intervalles à 95 %, sans l’erreur des constantes de désintégration. Pour écarter un grain du calcul, clique dessus."));
}

const CURVE_NOTES = {
  kde: "Un noyau par grain, plus étroit là où ils sont nombreux. Recommandée par Vermeesch (2012).",
  pdp: "Chaque âge étalé par sa seule erreur : les grains les plus précis font les pics les plus hauts.",
  none: "L’histogramme seul.",
};

const YOUNGEST_NOTES = {
  yc2s: "Moyenne pondérée des plus jeunes grains, trois au moins, qui se recoupent à 2σ. Prudente et très utilisée (Dickinson et Gehrels, 2009).",
  yc1s: "Moyenne pondérée des plus jeunes grains, deux au moins, qui se recoupent à 1σ. Souvent plus jeune, et plus sensible à une perte de plomb.",
  ysg: "Un seul grain décide : une perte de plomb ou une analyse ratée suffit à fausser l’âge.",
  mla: "Tient compte de tous les grains, et ne rajeunit pas quand on en analyse davantage (Vermeesch, 2021). Un grain qui a perdu du plomb le fausse aussi.",
  none: "",
};

/** The age kept for each grain, which grains, and how their distribution is drawn. */
/** The weighted mean: which ages it is made of. */
function meanField() {
  const cutoff = el("input", { type: "number", min: 1, max: 4567, step: "any", value: settings.spec_cutoff, oninput: () =>
    cutoff.value !== "" && cutoff.validity.valid && change({ spec_cutoff: +cutoff.value }, 400) });
  const most = el("input", { type: "number", min: 0.1, max: 100, step: "any", placeholder: "Aucune", value: settings.spec_discordance ?? "", oninput: () =>
    most.validity.valid && change({ spec_discordance: most.value === "" ? null : +most.value }, 400) });
  const ages = el("div", {}, field("²⁰⁷Pb/²⁰⁶Pb à partir de (Ma)", cutoff, { hint: "Avant, l’âge ²⁰⁶Pb/²³⁸U." }),
    field("Discordance maximale (%)", most, { hint: "Vide : aucun grain écarté." }));
  const unsaid = field("Les erreurs du fichier valent", select([["1σ", 1], ["2σ", 2]], settings.errors_read, v => change({ errors_read: v })),
    { hint: "Leurs en-têtes ne le disent pas. Vérifie dans le logiciel de ton appareil." });
  sync.push(() => {
    ages.hidden = !info.spec?.several;
    unsaid.hidden = !info.spec?.unsaid;
  });
  return el("div", {}, el("p", { className: "note" }, "Un âge précis compte plus qu’un âge vague. MSWD vers 1 : les écarts s’expliquent par les erreurs. "
      + "Bien plus haut (excess scatter), les grains n’ont pas tous le même âge, et la moyenne ne veut plus dire grand-chose."),
    check("Écarter les âges aberrants", "mean_reject", undefined, "Critère de Chauvenet. Une croix marque ceux qui ne comptent pas."),
    selectField("Ordre des points", "mean_order", [["Du plus jeune au plus vieux", "age"], ["Celui du tableau", "table"]], {},
      { hint: "L’ordre du tableau montre une dérive pendant la séance." }), ages, unsaid);
}

function spectrumField() {
  const about = el("p", { className: "note" });
  const explain = () => { about.textContent = CURVE_NOTES[settings.spec_curve ?? "none"]; };
  explain();
  const number = (label, key, min, max, hint) => {
    const input = el("input", { type: "number", min, max, step: "any", placeholder: "Automatique", value: settings[key] ?? "", oninput: () =>
      input.validity.valid && change({ [key]: input.value === "" ? null : +input.value }, 400) });
    return field(label, input, hint ? { hint } : {});
  };
  const cutoff = el("input", { type: "number", min: 1, max: 4567, step: "any", value: settings.spec_cutoff, oninput: () =>
    cutoff.value !== "" && cutoff.validity.valid && change({ spec_cutoff: +cutoff.value }, 400) });
  const bandwidth = number("Largeur de bande (Ma)", "spec_bandwidth", 0.01, 1000, "La même pour tous les groupes.");
  const why = el("p", { className: "note" });
  const tell = () => { why.textContent = YOUNGEST_NOTES[settings.spec_youngest ?? "none"]; why.hidden = !why.textContent; };
  tell();
  const youngest = el("div", {}, field("Âge maximal de dépôt", select([["3 grains ou plus, à 2σ (YC2σ)", "yc2s"], ["2 grains ou plus, à 1σ (YC1σ)", "yc1s"],
    ["Le grain le plus jeune (YSG)", "ysg"], ["Maximum de vraisemblance (MLA)", "mla"], ["Aucun", null]],
    settings.spec_youngest, v => { change({ spec_youngest: v }); tell(); }), { hint: "Le dépôt n’est pas plus vieux que ses plus jeunes grains. Trait tireté." }), why);
  const kept = el("p", { className: "note" });
  const ages = el("div", {},
    field("²⁰⁷Pb/²⁰⁶Pb à partir de (Ma)", cutoff, { hint: "Avant, l’âge ²⁰⁶Pb/²³⁸U." }),
    number("Discordance maximale (%)", "spec_discordance", 0.1, 100, "Vide : aucun grain écarté."));
  ages.querySelectorAll("input")[1].placeholder = "Aucune";
  const unsaid = field("Les erreurs du fichier valent", select([["1σ", 1], ["2σ", 2]], settings.errors_read, v => change({ errors_read: v })),
    { hint: "Leurs en-têtes ne le disent pas. Vérifie dans le logiciel de ton appareil." });
  sync.push(() => {
    bandwidth.hidden = settings.spec_curve !== "kde";
    const s = info.spec;
    unsaid.hidden = !s || !s.unsaid || settings.spec_curve !== "pdp" && !settings.spec_youngest;
    if (!s) return;
    youngest.hidden = !s.errors;
    ages.hidden = !s.several;
    kept.textContent = s.kept < s.dated ? `${plural(s.kept, "grain")} sur ${s.dated} : les autres sont trop discordants.` : `${plural(s.kept, "grain")}.`;
  });
  return el("div", {}, el("p", { className: "note" }, FIGURE_NOTES[current]),
    settings.group ? check("Un spectre par groupe", "spec_by_group", undefined, "Empilés sur le même axe des âges, dans l’ordre du tableau.") : null,
    field("Courbe", select([["Densité par noyaux (KDE)", "kde"], ["Densité de probabilité (PDP)", "pdp"], ["Aucune", null]],
      settings.spec_curve, v => { change({ spec_curve: v }); explain(); })), about,
    bandwidth, number("Classes de l’histogramme (Ma)", "spec_bins", 0.01, 1000),
    check("Écrire l’âge des pics", "spec_peaks", undefined, "Les principaux, s’ils réunissent au moins trois grains."),
    youngest, ages, kept, unsaid);
}

/** Ratios brought back to the age of the rocks. */
function ageField() {
  const { value, column, given } = info.initial;
  if (given.includes("87Sr/86Sr") && given.includes("eNd"))
    return el("p", { className: "note" }, "Rapports initiaux de ton tableau, tracés tels quels.");
  const age = el("input", { type: "number", min: 0, max: 4567, step: "any", placeholder: "Non corrigé",
    value: settings.age ?? "", disabled: value !== null || settings.age_column, oninput: () =>
      change({ age: age.value !== "" && age.validity.valid ? +age.value : null }, 400) });
  const report = el("p", { className: "note" });
  sync.push(() => {
    const r = info.initial.report;
    const lone = given.length === 1 || (given.length && !given.includes("87Sr/86Sr"));
    const wrong = !age.validity.valid;
    report.hidden = !r && !lone && !wrong;
    report.textContent = wrong ? "L’âge va de 0 à 4567 Ma. En attendant, les rapports ne sont pas corrigés." : !r ? "Attention : dans ton tableau, un des deux rapports est initial et l’autre mesuré."
      : `${plural(r.done, "analyse")} sur ${r.total} ramenée${r.done > 1 ? "s à leur" : " à son"} âge.`
        + (r.done < r.total ? " Les autres ne sont pas tracées : il leur manque l’âge ou une teneur." : "")
        + (r.low ? ` ${plural(r.low, "analyse")} sous 0,69897, le plus bas ⁸⁷Sr/⁸⁶Sr possible : `
          + "âge trop vieux, ou Rb et Sr déplacés depuis." : "");
  });
  return el("div", {},
    field("Rapports initiaux : âge en Ma", age, { hint: value ?? "Vide : rapports mesurés, tels que dans le tableau." }),
    column === null ? check("Prendre la colonne Age du tableau", "age_column",
                            () => { age.disabled = value !== null || settings.age_column; }) : null,
    report);
}

/** The bars of the uncertainties, and one point for each sample. */
function errorsFold() {
  const about = el("p"), means = el("p");
  const unsaid = field("Les erreurs du fichier valent", select([["1σ", 1], ["2σ", 2]], settings.errors_read, v => change({ errors_read: v })),
    { hint: "Leurs en-têtes ne le disent pas. Vérifie dans le logiciel de ton appareil." });
  const width = rangeField("Épaisseur des barres", "error_width", [0.2, 4, 0.2]);
  sync.push(() => {
    const on = settings.errors !== null, { columns, unsaid: left } = info.errors;
    unsaid.hidden = !left || !on;
    width.hidden = !on;
    about.textContent = !columns && !settings.average
      ? "Ton fichier n’a pas de colonne d’erreur à côté des éléments (Err, SD, 2SE, RSD…)."
      : on && places && !places.errors ? "Pas de barres sur ce diagramme."
      : columns ? `${plural(columns, "élément")} avec une erreur dans le fichier.` : "";
    about.hidden = !about.textContent;
    const a = info.average;
    means.hidden = !settings.average || !a;
    if (a) means.textContent = (a.several ? `${plural(a.samples, "point")}, dont ${a.several} qui ${a.several > 1 ? "sont des moyennes" : "est une moyenne"} (jusqu’à ${a.most} mesures).`
      : "Aucun nom ne revient deux fois : rien n’est regroupé.")
      + (a.several ? " Les barres montrent l’écart-type des mesures ; un échantillon mesuré une seule fois garde l’erreur du fichier." : "");
  });
  return fold("Erreurs et mesures répétées",
    field("Barres d’erreur", select([["Aucune", null], ["1σ", 1], ["2σ", 2]], settings.errors, v => change({ errors: v }))),
    el("div", { className: "field" }, about), unsaid, width,
    field("Mesures d’un même échantillon", select([["Un point par mesure", null], ["Moyenne par nom", "name"],
      ["Moyenne, AB-1_1 avec AB-1_2", "stem"]], settings.average, v => {
      picked = [];
      change({ average: v, ...(v && settings.errors === null ? { errors: 1 } : {}) });
      buildPanel();
    }), { hint: "Le dernier choix ignore le numéro à la fin du nom : AB-1_1 et AB-1_2 font un seul point, AB-1. Deux profondeurs différentes restent deux points." }),
    el("div", { className: "field" }, means));
}

function cleaningFold() {
  const more = el("div"), report = el("p", { className: "note" });
  const flip = () => more.replaceChildren(...[
    settings.totals ? range("Total minimal (%)", settings.total_min, [80, 100, 1], v => change({ total_min: v }, 150)) : null,
    settings.totals ? range("Total maximal (%)", settings.total_max, [100, 120, 1], v => change({ total_max: v }, 150)) : null,
    settings.outliers ? range("Seuil (plus bas : plus strict)", settings.threshold, [1.5, 6, 0.5], v => change({ threshold: v }, 150)) : null,
    settings.outliers && settings.group ? check("Calcul groupe par groupe", "per_group") : null,
  ].filter(Boolean));
  flip();
  sync.push(() => {
    const c = info.cleaning;
    report.hidden = !c;
    if (!c) return;
    report.replaceChildren(c.flags.length
      ? `${plural(c.flags.length, "valeur")} hors norme : ${plural(c.cells, "cellule")} vidée${c.cells > 1 ? "s" : ""}, `
        + `${plural(c.rows, "analyse")} retirée${c.rows > 1 ? "s" : ""}. ` : "Rien à retirer.");
    if (c.flags.length) report.append(el("button", { className: "link", onclick: () => dialog(
      el("h2", {}, "Valeurs hors norme"),
      el("table", {}, el("thead", {}, el("tr", {}, ...["Échantillon", "Ligne", "Colonne", "Valeur", "Raison"].map(t => el("th", {}, t)))),
        el("tbody", {}, ...c.flags.slice(0, 500).map(row => el("tr", {}, ...row.map(v => el("td", {}, v)))))),
      c.flags.length > 500 ? el("p", {}, `Les 500 premières sur ${c.flags.length}.`) : null) }, "Voir la liste"));
  });
  return fold("Valeurs bizarres",
    check("Retirer les valeurs impossibles", "impossible", undefined, "Concentration négative, oxyde au-dessus de 100 %, rapport isotopique hors plage."),
    check("Retirer les totaux d’oxydes loin de 100 %", "totals", flip),
    field("Valeurs très écartées", select([["Garder", null], ["Retirer (MAD, robuste)", "mad"], ["Retirer (IQR, boîte à moustaches)", "iqr"]],
      settings.outliers, v => { change({ outliers: v }); flip(); })),
    more,
    check("Retirer toute l’analyse, pas seulement la valeur", "drop"),
    report);
}

function titleField() {
  const input = el("input", { type: "text", placeholder: "Titre de départ", value: settings.titles[current] || "",
    oninput: () => {
      const { [current]: _, ...others } = settings.titles;
      change({ titles: input.value ? { ...others, [current]: input.value } : others }, 300);
    } });
  return field("Titre de ce diagramme", input);
}

// Kept out of the settings file: they belong to one table, not to a style
const TABLE_ONLY = ["impossible", "totals", "total_min", "total_max", "outliers", "threshold", "per_group", "drop", "hide_materials", "recalibrate", "recalibrate_drift", "average", "errors_read",
                    "points", "zones", "named", "names_col", "density_x", "density_y", "color_value", "xy_x", "xy_y", "tri_top", "tri_left", "tri_right", "mean_reject", "mean_order", "signal_parts", "cia_carbonates", "norm_plutonic", "hf_crust", "carbonate_given", "ar_runs", "al_x", "al_y", "cool_radius", "cool_method", "cool_rate", "cool_by", "ap_spot", "ap_system", "ap_t", "ap_by", "ap_crystals", "pt_pressure", "pt_sample", "pt_water", "pt_strict", "pt_ferric", "pt_mineral", "pt_liquids", "age", "age_column",
                    "iso_by_group", "iso_x", "iso_y", "iso_re", "iso_os", "upb_fit", "upb_68", "upb_76", "spec_cutoff", "spec_bandwidth", "spec_bins", "columns", "core", "marks", "curves", "layers", "beds", "facies", "ages", "log_window", "log_scale", "log_step", "background", "reference", "metals"];

function keepField() {
  const file = el("input", { type: "file", accept: ".json", hidden: true, onchange: async () => {
    let given;
    try { given = JSON.parse(await file.files[0].text()); } catch { given = null; }
    if (!given || !Object.keys(settings).some(k => k in given)) return say("Ce fichier ne contient pas de réglages de ce site.");
    const answer = await ask("update", { settings: JSON.stringify({ ...settings, ...given }) });
    remember(null);
    info = answer;
    replaceSettings(answer.settings);
    say("Réglages repris.");
  } });
  return el("div", { className: "keep" },
    el("button", { className: "plain", onclick: () => {
      const style = Object.fromEntries(Object.entries(settings).filter(([k]) => !TABLE_ONLY.includes(k)));
      save(JSON.stringify(style, null, 1), "style_geochem.json");
    } }, "Enregistrer ces réglages"),
    el("button", { className: "link", onclick: () => file.click() }, "Reprendre des réglages"),
    el("button", { className: "link", onclick: async () => {
      const start = (await ask("update", { settings: "{}" })).settings;
      remember(null);
      replaceSettings(start);
    } }, "Revenir au départ"),
    file);
}

/** The points and the curves of any figure in the color of a value. What it replaces is hidden meanwhile. */
function valueField(replaced) {
  const names = el("datalist", { id: "values" }, ...info.free.names.map(n => el("option", { value: n })));
  const strip = el("div", { className: "colors", "aria-hidden": true });
  const paint = () => strip.replaceChildren(...options.scales.find(s => s[1] === settings.color_map)[2].map(c => {
    const bar = el("i");
    bar.style.background = c;
    return bar;
  }));
  const colors = field("Couleurs", select(labels(options.scales), settings.color_map, v => { change({ color_map: v }); paint(); }));
  colors.append(strip);
  const kept = el("p", { className: "note" }, "Cette figure garde ses couleurs : ses points ne sont pas un échantillon chacun.");
  const more = el("div", {}, kept, colors, selectField("Échelle", "color_scale", [["Automatique", null], ["Linéaire", "linear"], ["Log", "log"]]));
  const show = () => {
    const on = settings.color_value !== null;
    more.hidden = !on;
    kept.hidden = !on || !places || places.by_value !== false;
    replaced.forEach(node => { node.hidden = on; });
  };
  const asked = formulaField("Ou selon une valeur", "color_value", "", show);
  const input = asked.querySelector("input");
  input.setAttribute("list", "values");
  input.placeholder = "SiO2, La/Yb, Mg#…";
  asked.append(names);
  paint();
  show();
  sync.push(show);
  return el("div", {}, asked, more);
}

function paletteField() {
  const strip = el("div", { className: "colors", "aria-hidden": true });
  const paint = name => strip.replaceChildren(...options.palettes.find(p => p[1] === name)[2].map(c => {
    const bar = el("i");
    bar.style.background = c;
    return bar;
  }));
  paint(settings.palette);
  const node = field("Palette", select(labels(options.palettes), settings.palette, v => {
    paint(v);
    change({ palette: v, groups: forAll("color") });
  }));
  node.append(strip);
  return node;
}

function buildPanel() {
  sync = [];
  if (!zonesHere()[zoneAt]) zoneAt = null;
  const scroll = $("#set").scrollTop, grouped = settings.group !== null;
  const sizes = [["size", "Taille", SIZE], ["alpha", "Opacité", ALPHA, percent]].map(([key, label, limits, show]) =>
    range(label, settings[key], limits, v => change({ [key]: v, groups: forAll(key) }, 120), show));
  const history = el("div", { className: "history" }, el("h2", {}, picked.length || zoneAt !== null ? "Sélection" : "Réglages"),
    el("button", { className: "link", id: "undo", title: "Ctrl+Z", onclick: undo }, "Annuler"),
    el("button", { className: "link", id: "redo", title: "Ctrl+Maj+Z", onclick: redo }, "Rétablir"));
  const dots = !WITHOUT_POINTS.includes(current), grouping = !WITHOUT_GROUPS.includes(current), colors = grouping && !OWN_COLORS.includes(current);
  const one = colors && !grouped && besidesLog(field("Couleur", el("input", { type: "color", value: settings.color, oninput: e => change({ color: e.target.value }, 80) })));
  const palette = colors && grouped && besidesLog(paletteField());
  const points = [
    lookField(),
    grouping && field(dots || colors ? "Colorer par" : "Grouper par", select([[dots || colors ? "Une seule couleur" : "Aucun groupe", null], ...info.group_options.map(c => [c === "Rock_type" ? "Lithologie" : c, c])],
      settings.group, v => { change({ group: v }); buildPanel(); })),
    dots && ![LOG, PROFILE, DRIFT].includes(current) ? valueField([one, palette].filter(Boolean)) : null,
    dots && publishedField(),
    ...(dots ? [pointsForAll(), ...sizes, ...namesField()] : []),
    grouped ? colors && besidesLog(groupsField()) : one,
    palette,
    dots && fold("Plus de formes et de contours",
      selectField(grouped ? "Forme de tous les points" : "Forme", "shape",
        [[grouped ? "Une forme par groupe" : "Rond", "varied"], ...labels(options.shapes)], { get groups() { return forAll("shape"); } }),
      field("Intérieur", select([...labels(options.fills), ...(grouped ? [["Un par groupe", "varied"]] : [])], settings.fill,
        v => { change({ fill: v, groups: forAll("fill") }); buildPanel(); })),
      selectField("Contour des points pleins", "outline", options.outlines.map(o => [o, o])),
      rangeField("Épaisseur du contour", "outline_width", [0, 4, 0.2]),
      el("div", { className: "field" }, el("button", { className: "link", onclick: async () => {
        const url = URL.createObjectURL(new Blob([await ask("symbols")], { type: "image/png" }));
        dialog(el("h2", {}, "Tous les symboles"), el("img", { src: url, alt: "Chaque forme avec chaque intérieur" }));
      } }, "Voir tous les symboles"))),
  ].filter(Boolean);
  $("#set").replaceChildren(...(picked.length ? [history, ...pointCard()] : zoneAt !== null ? [history, ...zoneCard()] : [
    history,
    ...(current === LOG ? [ownField(), findField(), removedField()] : current === SIGNAL ? [ownField()] : [findField(), removedField(), ownField()]),
    materialsField(),
    recalibrateField(),
    ...(current === LOG ? [fold("Points et style", ...points)] : points),
    zonesFold(),
    errorsFold(),
    fold("Titre, axes et légende",
      titleField(),
      rangeField("Taille du titre", "title_size", [8, 24, 1]),
      check("Titre en gras", "title_bold"),
      selectField("Police", "font", [["Sans empattement", "sans-serif"], ["Avec empattement", "serif"], ["Carlito, proche de Calibri", "Carlito"]]),
      rangeField("Taille du texte", "font_size", [6, 18, 1]),
      rangeField("Taille des noms d’axes", "label_size", [6, 20, 1]),
      rangeField("Taille des graduations", "tick_size", [6, 18, 1]),
      check("Grille", "grid"),
      besidesLog(selectField("Légende", "legend_loc", [["Au mieux", "best"], ["À côté", "outside"], ["En haut à droite", "upper right"], ["En haut à gauche", "upper left"],
        ["En bas à droite", "lower right"], ["En bas à gauche", "lower left"]])),
      rangeField("Taille de la légende", "legend_size", [6, 16, 1])),
    cleaningFold(),
    fold("Valeurs calculées", el("div", { className: "field" },
      el("p", {}, "Nom dans le TAS, Mg#, A/CNK, CIA, (La/Yb)N, Eu/Eu*, températures des zircons… selon les colonnes de ton tableau."),
      el("button", { className: "plain", onclick: showCalculated }, "Voir et télécharger"),
      el("p", {}, "Nombre d’analyses, moyenne, écart-type, médiane, minimum et maximum, pour chaque groupe."),
      el("button", { className: "plain", onclick: showSummary }, "Résumé par groupe"))),
    fold("Fichiers",
      el("div", { className: "field" }, el("div", { className: "label" }, "Formats"),
        tags(options.formats, settings.formats, (v, on) => {
          change({ formats: options.formats.filter(f => toggled(settings.formats, v, on).includes(f)) });
        }),
        el("p", {}, "Le format EPS ne connaît pas la transparence.")),
      rangeField("Résolution du PNG (points par pouce)", "dpi", [72, 600, 1])),
    keepField(),
  ]).filter(Boolean));
  syncPanel();
  showHistory();
  $("#set").scrollTop = scroll;
}

// ── Start ────────────────────────────────────────────────────────────────────

// The page was reloaded over a table: the same one comes back
{
  const kept = location.hash === "#outil" && work.mine() && await work.read(work.mine());
  if (kept) open(kept.table.request, kept.table.label, kept.state);
  else {
    if (location.hash) history.replaceState(null, "", location.pathname);
    offerResume();
    openFiles($("#file").files);                           // chosen while the page was still loading
  }
}
