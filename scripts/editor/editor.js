import {EditorState} from '@codemirror/state';
import {EditorView, keymap} from '@codemirror/view';
import {defaultKeymap, history, historyKeymap, isolateHistory, undo, redo} from '@codemirror/commands';
import {markdown} from '@codemirror/lang-markdown';
import {HighlightStyle, syntaxHighlighting, syntaxTree} from '@codemirror/language';
import {search, searchKeymap, openSearchPanel} from '@codemirror/search';
import {tags} from '@lezer/highlight';

const strongWeight = 'var(--weight-strong, 700)';
const proseHighlight = HighlightStyle.define([
  {tag: tags.heading, fontWeight: strongWeight},
  {tag: tags.heading1, fontSize: '1.42em', fontWeight: strongWeight},
  {tag: tags.heading2, fontSize: '1.25em', fontWeight: strongWeight},
  {tag: tags.strong, fontWeight: strongWeight},
  {tag: tags.emphasis, fontStyle: 'italic'},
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

function exactEmphasis(state, from, to, name) {
  for (let node = syntaxTree(state).resolveInner(from, 1); node; node = node.parent) {
    if (node.name !== 'Emphasis' && node.name !== 'StrongEmphasis') continue;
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

function wrapSelection(view, before, after, placeholder) {
  const {state} = view;
  const {from, to, anchor, head, empty} = state.selection.main;
  const selected = state.sliceDoc(from, to);
  const content = empty ? placeholder : selected.trim();
  if (!content) return true;
  const start = from + selected.length - selected.trimStart().length;
  const end = from + selected.trimEnd().length;
  if (content.includes('\n')) {
    let node = syntaxTree(state).resolveInner(start, 1);
    while (node && node.name !== 'Paragraph') node = node.parent;
    if (!node || end > node.to) return true;
  }
  const mark = !empty && exactEmphasis(state, start, end, before.length === 2 ? 'StrongEmphasis' : 'Emphasis');
  let changes, first, last;
  if (mark) {
    const opening = mark.firstChild, closing = mark.lastChild;
    changes = [{from: opening.from, to: opening.to}, {from: closing.from, to: closing.to}];
    first = Math.max(start, opening.to) - (opening.to - opening.from);
    last = Math.min(end, closing.from) - (opening.to - opening.from);
  } else {
    changes = {from: start, to: end, insert: before + content + after};
    first = start + before.length;
    last = first + content.length;
  }
  const selection = anchor <= head ? {anchor: first, head: last} : {anchor: last, head: first};
  view.dispatch({changes, selection, annotations: isolateHistory.of('full'), scrollIntoView: true});
  view.focus();
  return true;
}

function toggleLinePrefix(view, prefix) {
  const line = view.state.doc.lineAt(view.state.selection.main.head);
  const existing = /^( {0,3})(#{1,6})([ \t]+|$)/.exec(line.text);
  let changes = {from: line.from, insert: prefix};
  if (existing) {
    const from = line.from + existing[1].length;
    const marker = prefix.trimEnd();
    if (existing[2] === marker) {
      const start = existing[0].length;
      const closing = /[ \t]+#+[ \t]*$/.exec(line.text);
      const retain = closing ? Math.max(closing.index, start) : line.text.length;
      changes = [{from, to: line.from + start}, {from: line.from + retain, to: line.to}];
    } else {
      changes = {from, to: from + existing[2].length, insert: marker};
    }
  }
  view.dispatch({changes, annotations: isolateHistory.of('full')});
  view.focus();
  return true;
}

function insertSceneBreak(view) {
  const {state} = view;
  const {to, empty} = state.selection.main;
  // Place the break after the final selected line without touching the selection.
  const at = empty ? to : Math.max(to, state.doc.lineAt(to - 1).to);
  const left = state.sliceDoc(Math.max(0, at - 2), at).match(/\n*$/)[0].length;
  const right = state.sliceDoc(at, Math.min(at + 2, state.doc.length)).match(/^\n*/)[0].length;
  const insert = '\n'.repeat(at === 0 ? 0 : 2 - left) + '---' + '\n'.repeat(2 - right);
  const selection = empty ? {anchor: at + insert.length + right} : undefined;
  view.dispatch({changes: {from: at, insert}, selection, annotations: isolateHistory.of('full'), scrollIntoView: empty});
  view.focus();
  return true;
}

export function mount(parent, text, onChange, language, label) {
  const view = new EditorView({parent, state: EditorState.create({doc: text, extensions: [
    history(), search({top:true}), keymap.of([
      {key: 'Mod-b', run: v => wrapSelection(v, '**', '**', 'text')},
      {key: 'Mod-i', run: v => wrapSelection(v, '*', '*', 'text')},
      ...searchKeymap, ...defaultKeymap, ...historyKeymap,
    ]), markdown(), syntaxHighlighting(proseHighlight), EditorView.lineWrapping,
    EditorState.phrases.of(Object.fromEntries(searchTerms.map((term,i) => [term, (searchTranslations[language] || searchTerms)[i]]))),
    EditorView.contentAttributes.of({spellcheck: 'false', autocorrect: 'off', autocapitalize: 'off', lang: language, tabindex: '0', 'aria-label': label}),
    EditorView.theme({
      '&': {backgroundColor: 'var(--surface)', color: 'var(--fg)', borderRadius: 'var(--radius-lg, 16px)', border: '1px solid var(--line, transparent)'},
      '.cm-scroller': {fontFamily: 'var(--font-title)', fontSize: 'var(--reader-font-size, 1.125rem)', lineHeight: 'var(--reader-leading, 1.8)', overflow: 'auto', height: '66vh'},
      '.cm-content': {paddingBlock: 'clamp(1rem, 3.5vh, 2rem)', paddingInline: 'var(--writing-gutter, 1.5rem)', caretColor: 'var(--accent, var(--fg))'},
      '&.cm-focused': {outline: 'none', borderColor: 'color-mix(in srgb, var(--accent) 45%, var(--line))', boxShadow: '0 0 0 3px var(--accent-focus, rgba(41, 73, 204, 0.18))'},
      '.cm-line': {padding: '0'},
      '.cm-selectionBackground': {backgroundColor: 'var(--accent-light)'},
      '.cm-panels': {backgroundColor: 'var(--surface-raised, var(--surface))', color: 'var(--fg)', borderBottom: '1px solid var(--line)'},
      '.cm-search': {padding: '8px 12px', fontFamily: 'var(--font, sans-serif)', fontSize: 'var(--text-control, .875rem)', display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '6px'},
      '.cm-search input': {maxWidth: '100%', backgroundColor: 'var(--surface)', color: 'var(--fg)', border: '1px solid var(--line-strong)', borderRadius: 'var(--radius-sm, 8px)', padding: '4px 8px'},
      '.cm-search button': {background: 'var(--surface)', color: 'var(--fg)', border: '1px solid var(--line)', borderRadius: 'var(--radius-sm, 8px)', padding: '4px 10px', cursor: 'pointer'},
    }),
    EditorView.updateListener.of(update => {if (update.docChanged) onChange();}),
  ]})});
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
    line: line => {const pos = view.state.doc.line(Math.min(Math.max(1, line), view.state.doc.lines)).from;
      view.dispatch({selection: {anchor: pos}, effects: EditorView.scrollIntoView(pos, {y: 'center'})});},
    revealSelection: () => view.dispatch({effects: EditorView.scrollIntoView(view.state.selection.main, {y: 'nearest'})}),
    currentLine: () => view.state.doc.lineAt(view.state.selection.main.head).number,
    wrap: (before, after, placeholder = 'text') => wrapSelection(view, before, after, placeholder),
    togglePrefix: prefix => toggleLinePrefix(view, prefix),
    insertBreak: () => insertSceneBreak(view),
  };
}
