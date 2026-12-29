import {EditorState, Transaction} from '@codemirror/state';
import {drawSelection, EditorView, keymap} from '@codemirror/view';
import {defaultKeymap, history, historyKeymap, isolateHistory, undo, redo} from '@codemirror/commands';
import {markdown} from '@codemirror/lang-markdown';
import {HighlightStyle, syntaxHighlighting, syntaxTree, syntaxTreeAvailable} from '@codemirror/language';
import {search, searchKeymap, openSearchPanel} from '@codemirror/search';
import {tags} from '@lezer/highlight';

const strongWeight = 'var(--weight-strong, 700)';
const proseHighlight = HighlightStyle.define([
  {tag: tags.heading, fontWeight: strongWeight},
  {tag: tags.heading1, fontSize: '1.42em', fontWeight: strongWeight},
  {tag: tags.heading2, fontSize: '1.25em', fontWeight: strongWeight},
  {tag: tags.strong, fontWeight: strongWeight},
  {tag: tags.emphasis, fontStyle: 'italic'},
  {tag: tags.monospace, fontFamily: 'var(--font-mono, monospace)'},
  {tag: tags.processingInstruction, color: 'var(--muted)'},
  {tag: tags.contentSeparator, color: 'var(--accent)', letterSpacing: '.12em'},
]);

const searchTerms = ['Find','Replace','next','previous','all','match case','regexp','by word','replace','replace all','close','current match','on line','replaced $ matches','replaced match on line $','Go to line','go'];
const searchTranslations = {
  de:['Suchen','Ersetzen','Weiter','Zurück','Alle','Groß-/Kleinschreibung','Regulärer Ausdruck','Ganzes Wort','Ersetzen','Alle ersetzen','Schließen','Aktueller Treffer','in Zeile','$ Treffer ersetzt','Treffer in Zeile $ ersetzt','Zur Zeile','Los'],
  fr:['Rechercher','Remplacer','Suivant','Précédent','Tous','Respecter la casse','Expression régulière','Mot entier','Remplacer','Tout remplacer','Fermer','Résultat actuel','à la ligne','$ résultats remplacés','Résultat remplacé à la ligne $','Aller à la ligne','Aller'],
  es:['Buscar','Reemplazar','Siguiente','Anterior','Todos','Distinguir mayúsculas','Expresión regular','Palabra completa','Reemplazar','Reemplazar todo','Cerrar','Coincidencia actual','en la línea','$ coincidencias reemplazadas','Coincidencia reemplazada en la línea $','Ir a la línea','Ir'],
  it:['Cerca','Sostituisci','Successivo','Precedente','Tutti','Maiuscole/minuscole','Espressione regolare','Parola intera','Sostituisci','Sostituisci tutto','Chiudi','Risultato attuale','alla riga','$ risultati sostituiti','Risultato sostituito alla riga $','Vai alla riga','Vai'],
  pt:['Procurar','Substituir','Seguinte','Anterior','Todos','Distinguir maiúsculas','Expressão regular','Palavra inteira','Substituir','Substituir tudo','Fechar','Resultado atual','na linha','$ resultados substituídos','Resultado substituído na linha $','Ir para a linha','Ir'],
  nl:['Zoeken','Vervangen','Volgende','Vorige','Alle','Hoofdlettergevoelig','Reguliere expressie','Heel woord','Vervangen','Alles vervangen','Sluiten','Huidige treffer','op regel','$ treffers vervangen','Treffer op regel $ vervangen','Ga naar regel','Ga'],
};

const isEmphasis = node => node.name === 'Emphasis' || node.name === 'StrongEmphasis';
const insideEmphasis = (node, start, end) => node.firstChild.to <= start && end <= node.lastChild.from;

function exactEmphasis(state, from, to, name) {
  for (let node = syntaxTree(state).resolveInner(from, 1); node; node = node.parent) {
    if (!isEmphasis(node)) continue;
    const opening = node.firstChild, closing = node.lastChild;
    const coversInner = from === opening.to && to === closing.from;
    const coversOuter = from === node.from && to === node.to;
    if (!coversInner && !coversOuter) continue;
    if (node.name === name) return node;
    // Either style can be toggled when the selected words have both styles.
    const inner = opening.nextSibling;
    if (inner?.name === name && inner.from === opening.to && inner.to === closing.from) return inner;
    from = node.from;
    to = node.to;
  }
  return null;
}

const codeNodes = new Set(['FencedCode', 'CodeBlock', 'InlineCode']);
const headingContainers = new Set(['Blockquote', 'ListItem', 'SetextHeading1', 'SetextHeading2']);
const unavailable = {active: false};

function parsedThrough(state, position) {
  const end = Math.min(position + 1, state.doc.length);
  return syntaxTree(state).length >= end && syntaxTreeAvailable(state, end);
}

function ancestor(node, predicate) {
  for (let current = node; current; current = current.parent) {
    if (predicate(current)) return current;
  }
  return null;
}

function codeAt(node) {
  return ancestor(node, item => codeNodes.has(item.name));
}

function rangeContains(node, start, end, predicate) {
  if (ancestor(node, predicate)) return true;
  const cursor = node.cursor();
  while (cursor.next() && cursor.from < end) {
    if (cursor.to > start && predicate(cursor.node)) return true;
  }
  return false;
}

function emphasisDecision(state, kind) {
  const {from, to, anchor, head, empty} = state.selection.main;
  if (!parsedThrough(state, to)) return unavailable;
  const raw = state.sliceDoc(from, to);
  const prose = raw.trim();
  if (!empty && !prose) return unavailable;
  const start = from + raw.length - raw.trimStart().length;
  const end = from + raw.trimEnd().length;
  const node = syntaxTree(state).resolveInner(start, 1);
  if (empty ? codeAt(node) : rangeContains(node, start, end, item => codeNodes.has(item.name))) return unavailable;
  if (prose.includes('\n') && !ancestor(node, item => item.name === 'Paragraph' && end <= item.to)) return unavailable;
  const bold = kind === 'bold';
  const name = bold ? 'StrongEmphasis' : 'Emphasis';
  const delimiter = bold ? '**' : '*';
  const enclosing = ancestor(node, item => item.name === name && insideEmphasis(item, start, end));
  const mark = empty ? enclosing : exactEmphasis(state, start, end, name);
  if (mark) {
    const opening = mark.firstChild, closing = mark.lastChild;
    const removed = opening.to - opening.from;
    const first = Math.max(start, opening.to) - removed;
    const last = Math.min(end, closing.from) - removed;
    return {
      active: true,
      changes: [{from: opening.from, to: opening.to}, {from: closing.from, to: closing.to}],
      selection: anchor <= head ? {anchor: first, head: last} : {anchor: last, head: first},
      scrollIntoView: true,
    };
  }
  const crossesEmphasis = item => isEmphasis(item) && (item.name === name ||
    (!insideEmphasis(item, start, end) && (start > item.from || end < item.to)));
  if (empty || rangeContains(node, start, end, crossesEmphasis)) return {active: Boolean(enclosing)};
  const first = start + delimiter.length, last = first + prose.length;
  return {
    active: false,
    changes: {from: start, to: end, insert: delimiter + prose + delimiter},
    selection: anchor <= head ? {anchor: first, head: last} : {anchor: last, head: first},
    scrollIntoView: true,
  };
}

function headingDecision(state) {
  const line = state.doc.lineAt(state.selection.main.head);
  if (!parsedThrough(state, line.to)) return unavailable;
  const node = syntaxTree(state).resolveInner(line.from + line.text.length - line.text.trimStart().length, 1);
  if (codeAt(node) || ancestor(node, item => headingContainers.has(item.name))) return unavailable;
  const existing = /^( {0,3})(#{1,6})([ \t]+|$)/.exec(line.text);
  const marker = '##';
  const active = existing?.[2] === marker;
  let changes = {from: line.from, insert: marker + ' '};
  if (existing) {
    const from = line.from + existing[1].length;
    if (active) {
      const start = existing[0].length;
      const closing = /[ \t]+#+[ \t]*$/.exec(line.text);
      const retain = closing ? Math.max(closing.index, start) : line.text.length;
      changes = [{from, to: line.from + start}, {from: line.from + retain, to: line.to}];
    } else {
      changes = {from, to: from + existing[2].length, insert: marker};
    }
  }
  return {active, changes};
}

function sceneDecision(state) {
  const {to, empty} = state.selection.main;
  // Place the break after the final selected line without touching the selection.
  const at = empty ? to : Math.max(to, state.doc.lineAt(to - 1).to);
  if (!parsedThrough(state, at)) return unavailable;
  const tree = syntaxTree(state);
  if (codeAt(tree.resolveInner(at, 1))) return unavailable;
  const precedingCode = codeAt(tree.resolveInner(at, -1));
  if (precedingCode?.name === 'FencedCode' && precedingCode.to === at &&
      (precedingCode.lastChild?.name !== 'CodeMark' || precedingCode.lastChild.from === precedingCode.firstChild.from)) return unavailable;
  const left = state.sliceDoc(Math.max(0, at - 2), at).match(/\n*$/)[0].length;
  const right = state.sliceDoc(at, Math.min(at + 2, state.doc.length)).match(/^\n*/)[0].length;
  const insert = '\n'.repeat(at === 0 ? 0 : 2 - left) + '---' + '\n'.repeat(2 - right);
  const selection = empty ? {anchor: at + insert.length + right} : undefined;
  return {active: false, changes: {from: at, insert}, selection, scrollIntoView: empty};
}

function runFormat(view, {changes, selection, scrollIntoView}) {
  if (changes) view.dispatch({changes, selection, scrollIntoView, annotations: isolateHistory.of('full')});
  view.focus();
  return true;
}

export function mount(parent, text, onChange, language, label, onFormattingChange) {
  let previousFormatting;
  function reportFormatting(state) {
    if (!onFormattingChange) return;
    const status = ({active, changes}) => ({active, available: Boolean(changes)});
    const next = {
      bold: status(emphasisDecision(state, 'bold')),
      italic: status(emphasisDecision(state, 'italic')),
      heading: status(headingDecision(state)),
      scene: status(sceneDecision(state)),
    };
    if (previousFormatting && Object.keys(next).every(key =>
      next[key].active === previousFormatting[key].active && next[key].available === previousFormatting[key].available)) return;
    previousFormatting = next;
    onFormattingChange(next);
  }
  const view = new EditorView({parent, state: EditorState.create({doc: text, extensions: [
    history(), search({top:true}), keymap.of([
      {key: 'Mod-b', run: v => runFormat(v, emphasisDecision(v.state, 'bold'))},
      {key: 'Mod-i', run: v => runFormat(v, emphasisDecision(v.state, 'italic'))},
      ...searchKeymap, ...defaultKeymap, ...historyKeymap,
    ]), markdown(), syntaxHighlighting(proseHighlight), drawSelection(), EditorView.lineWrapping,
    EditorState.phrases.of(Object.fromEntries(searchTerms.map((term,i) => [term, (searchTranslations[language] || searchTerms)[i]]))),
    EditorView.contentAttributes.of({spellcheck: 'false', autocorrect: 'off', autocapitalize: 'off', lang: language, tabindex: '0', 'aria-label': label}),
    EditorView.theme({
      '&': {backgroundColor: 'var(--surface)', color: 'var(--fg)', borderRadius: 'var(--radius-lg, 16px)', border: '1px solid var(--line, transparent)'},
      '.cm-scroller': {fontFamily: 'var(--font-title)', fontSize: 'var(--reader-font-size, 1.125rem)', lineHeight: 'var(--reader-leading, 1.8)', overflow: 'auto', height: '66vh'},
      '.cm-content': {paddingBlock: 'clamp(1rem, 3.5vh, 2rem)', paddingInline: 'var(--writing-gutter, 1.5rem)', caretColor: 'var(--accent, var(--fg))'},
      '&.cm-focused': {outline: 'none', borderColor: 'color-mix(in srgb, var(--accent) 45%, var(--line))', boxShadow: '0 0 0 3px var(--accent-focus, rgba(41, 73, 204, 0.18))'},
      '.cm-line': {padding: '0'},
      '.cm-cursor': {borderLeftColor: 'var(--accent, var(--fg))'},
      '.cm-selectionBackground': {backgroundColor: 'var(--accent-light, Highlight)'},
      '&.cm-focused > .cm-scroller > .cm-selectionLayer .cm-selectionBackground': {
        backgroundColor: 'color-mix(in srgb, var(--accent) 32%, var(--surface))',
      },
      '.cm-panels': {backgroundColor: 'var(--surface-raised, var(--surface))', color: 'var(--fg)', borderBottom: '1px solid var(--line)'},
      '.cm-search': {padding: '8px 12px', fontFamily: 'var(--font, sans-serif)', fontSize: 'var(--text-control, .875rem)', display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '6px'},
      '.cm-search input': {maxWidth: '100%', backgroundColor: 'var(--surface)', color: 'var(--fg)', border: '1px solid var(--line-strong)', borderRadius: 'var(--radius-sm, 8px)', padding: '4px 8px'},
      '.cm-search button': {background: 'var(--surface)', color: 'var(--fg)', border: '1px solid var(--line)', borderRadius: 'var(--radius-sm, 8px)', padding: '4px 10px', cursor: 'pointer'},
    }),
    EditorView.updateListener.of(update => {
      if (update.docChanged) onChange();
      if (update.docChanged || update.selectionSet || syntaxTree(update.startState) !== syntaxTree(update.state)) reportFormatting(update.state);
    }),
  ]})});
  reportFormatting(view.state);
  return {
    destroy: () => view.destroy(),
    text: () => view.state.doc.toString(),
    focus: () => view.focus(),
    undo: () => undo(view), redo: () => redo(view),
    search: () => openSearchPanel(view),
    selectRange: (from, to) => {
      if (!Number.isInteger(from) || !Number.isInteger(to) || from < 0 || to < from || to > view.state.doc.length) return false;
      view.dispatch({selection:{anchor:from,head:to},effects:EditorView.scrollIntoView(from,{y:'center'})});
      return true;
    },
    replace: text => view.dispatch({changes: {from: 0, to: view.state.doc.length, insert: text}}),
    // Map the local selection and undo history through other participants' changes.
    receive: changes => view.dispatch({changes, annotations: [
      Transaction.addToHistory.of(false), Transaction.remote.of(true),
    ]}),
    line: line => {const pos = view.state.doc.line(Math.min(Math.max(1, line), view.state.doc.lines)).from;
      view.dispatch({selection: {anchor: pos}, effects: EditorView.scrollIntoView(pos, {y: 'center'})});},
    revealSelection: () => view.dispatch({effects: EditorView.scrollIntoView(view.state.selection.main, {y: 'nearest'})}),
    currentLine: () => view.state.doc.lineAt(view.state.selection.main.head).number,
    emphasis: kind => runFormat(view, emphasisDecision(view.state, kind)),
    heading: () => runFormat(view, headingDecision(view.state)),
    insertBreak: () => runFormat(view, sceneDecision(view.state)),
  };
}
