// The page in English. It is written in French: each text is looked up in english.json, {French: English}, just before it
// is shown. In a key, {} stands for anything (translated in turn), {n} for a number.

const plain = text => text.replace(/’/g, "'").replace(/[\s\u00a0\u202f]+/g, " ").trim();
const escaped = text => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const NUMBER = "[\\d.,\\u00a0\\u202f ]*\\d";
const FRENCH = /[àâçéèêëîïôûùœ«»]|\b(les?|la|une?|des?|du|et|ou|par|sur|pour|dans|avec|sans|pas|est|sont|il|aucune?)\b|\d,\d/i;

/** french → english, or the text itself. missing(text) is told of those that look French and have no translation. */
export function translator(words, missing = () => {}) {
  const whole = new Map(), patterns = [], known = new Map();
  for (const [french, english] of Object.entries(words)) {
    const pieces = plain(french).split(/(\{n?\})/);
    if (pieces.length === 1) { whole.set(pieces[0], english); continue; }
    patterns.push({
      length: pieces.filter((_, i) => i % 2 === 0).join("").length, english,
      found: new RegExp(`^${pieces.map((p, i) => i % 2 === 0 ? escaped(p) : p === "{n}" ? `(${NUMBER})` : "(.+?)").join("")}$`, "s"),
    });
  }
  patterns.sort((a, b) => b.length - a.length);

  const decimal = text => text.replace(/^([^\d]*[\d\s]*\d),(\d+\D*)$/, "$1.$2");

  // "{} sur {}" is in too many sentences to be tried before they are cut
  const loose = patterns.filter(p => p.length < 8), sure = patterns.filter(p => p.length >= 8);
  const look = text => whole.get(text) ?? matched(text, sure);
  function matched(text, among) {
    for (const { found, english } of among) {
      const values = text.match(found)?.slice(1);
      if (values) { let i = 0; return english.replace(/\{n?\}/g, () => decimal(piece(values[i++]))); }
    }
    return null;
  }
  /** The pieces, with those that are known together left together. */
  function together(pieces, end) {
    const out = [];
    for (let i = 0, n; i < pieces.length; i += n) {
      for (n = Math.min(8, pieces.length - i); n > 1 && !whole.has(pieces.slice(i, i + n).join(end)); n--);
      out.push(pieces.slice(i, i + n).join(end));
    }
    return out;
  }
  /** Several sentences, or the items of a list, one by one. */
  function split(text) {
    const known = (pieces, join) => {
      const done = pieces.length > 1 ? pieces.map(p => look(p) ?? split(p)) : [];
      return done.some(d => d !== null) ? join(done.map((d, i) => d ?? pieces[i])) : null;
    };
    for (const [cut, end] of [[/(?<=[.!?…]) (?=\S)/, " "], [" : ", ": "], [", ", ", "]]) {
      const found = known(together(text.split(cut), end === " " ? " " : cut), done => done.join(end));
      if (found !== null) return found;
    }
    return known((text.match(/^(.+?) \((.+)\)$/s) ?? []).slice(1), ([name, more]) => `${name} (${more})`) ?? matched(text, loose);
  }
  const piece = text => look(plain(text)) ?? split(plain(text)) ?? text;

  return text => {
    if (typeof text !== "string" || !/\p{L}|\d,\d|\d\s%/u.test(text)) return text;
    if (known.has(text)) return known.get(text);
    const [, before, inside, after] = text.match(/^(\s*)(.*?)(\s*)$/s), asked = plain(inside);
    // ": the end of a sentence", after a name in bold
    const found = look(asked) ?? (asked.startsWith(": ") ? `: ${piece(asked.slice(2))}` : split(asked));
    if (found === null && FRENCH.test(asked)) missing(asked);
    const answer = before + (found ?? decimal(inside).replace(/ ([:;?!])(?=\s|$)/g, "$1")) + after;
    if (known.size > 5000) known.clear();
    known.set(text, answer);
    known.set(answer, answer);                     // what is shown is not read again
    return answer;
  };
}

const NAMES = ["title", "aria-label", "placeholder", "alt", "label"];

/** Keeps a page in English: what is there, and what is put there later. An element with translate="no" is left alone. */
export function keepEnglish(root, tr) {
  const left = node => node?.closest?.("[translate=no]");
  function text(node) {
    if (/^(SCRIPT|STYLE|TEXTAREA)$/.test(node.parentNode?.nodeName) || left(node.parentNode)) return;
    const english = tr(node.data);
    if (english !== node.data) node.data = english;
  }
  function names(node) {
    if (left(node)) return;
    for (const name of NAMES) {
      const given = node.getAttribute(name), english = given && tr(given);
      if (english && english !== given) node.setAttribute(name, english);
    }
  }
  function all(node) {
    if (node.nodeType === 3) return text(node);
    if (node.nodeType !== 1) return;
    names(node);
    for (const inside of node.childNodes) all(inside);
  }
  all(root);
  for (const template of root.querySelectorAll("template")) for (const inside of template.content.childNodes) all(inside);
  new MutationObserver(changes => {
    for (const { type, target, addedNodes } of changes) {
      if (type === "characterData") text(target);
      else if (type === "attributes") names(target);
      else addedNodes.forEach(all);
    }
  }).observe(root, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: NAMES });
}
