import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { test } from 'node:test';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import ts from 'typescript';

const require = createRequire(import.meta.url);
const formatterPath = new URL('../src/components/ConversationText.tsx', import.meta.url);
const compiled = ts.transpileModule(readFileSync(formatterPath, 'utf8'), {
  compilerOptions: {
    target: ts.ScriptTarget.ES2022,
    module: ts.ModuleKind.CommonJS,
    jsx: ts.JsxEmit.ReactJSX,
  },
}).outputText;
const exports = {};
new Function('exports', 'require', compiled)(exports, require);
const ConversationText = exports.default;

const render = (text) => renderToStaticMarkup(React.createElement(ConversationText, { text }));
const lines = (...parts) => parts.join('\n');
const body = (markup) => '<div class="conversation-prose">' + markup + '</div>';
const fenced = (label, contents) => (
  '<div class="conversation-wide conversation-code"><span>' + label +
  '</span><pre tabindex="0" aria-label="Code block"><code>' + contents + '</code></pre></div>'
);

test('preserves paragraphs, heading fields, lists, inline code and blank lines', () => {
  const text = lines(
    '  First paragraph  ', '', 'Definitions:', 'Domain: Optics',
    '- A lens', '* A beam', '• An aperture', '', 'Use the \x60focus\x60 value.', 'Last paragraph',
  );
  assert.equal(render(text), body(
    '<p>First paragraph</p><h3>Definitions</h3><p><strong>Domain:</strong> Optics</p>' +
    '<ul><li>A lens</li><li>A beam</li><li>An aperture</li></ul>' +
    '<p>Use the <code>focus</code> value.</p><p>Last paragraph</p>',
  ));
});

test('keeps the first compatible closer and preserves CRLF code indentation', () => {
  const text = [
    '  \x60\x60\x60\x60 js ', '  const sample = 1;', '\x60\x60\x60', '~~~~~~~',
    '\x60\x60\x60\x60not-a-closer', '\x60\x60\x60\x60\x60  ', 'After',
  ].join('\r\n');
  assert.equal(render(text), body(
    fenced('js', '  const sample = 1;\n\x60\x60\x60\n~~~~~~~\n\x60\x60\x60\x60not-a-closer') + '<p>After</p>',
  ));
});

test('handles nearer short closers and an unlabeled fence that can also open', () => {
  assert.equal(
    render(lines('~~~~~~', '~~~', '~~~', '~~~~~~', '~~~~~~', 'End')),
    body(fenced('Code', '~~~\n~~~') + '<p>~~~~~~</p><p>End</p>'),
  );
  assert.equal(render(lines('~~~', '~~~~', '~~~', 'tail')), body(fenced('Code', '') + '<p>~~~</p><p>tail</p>'));
});

test('unmatched openings fall back to text and allow later valid code and tables', () => {
  const text = lines('~~~~~~ts', 'This stays a paragraph.', '| Heading | Value |',
    '| --- | --- |', '| a \\| b | \x60c\x60 |', '~~~sql', '  select 1;', '~~~', 'End');
  const markup = render(text);
  assert.match(markup, /<p>~~~~~~ts<\/p><p>This stays a paragraph\.<\/p>/);
  assert.match(markup, /role="region" aria-label="Response table"/);
  assert.match(markup, /<th scope="col">Heading<\/th><th scope="col">Value<\/th>/);
  assert.match(markup, /<td>a \| b<\/td><td><code>c<\/code><\/td>/);
  assert.ok(markup.endsWith(fenced('sql', '  select 1;') + '<p>End</p></div>'));
});

test('malformed tables and fences keep their plain-text fallbacks', () => {
  assert.equal(render(lines('| A | B |', '| --- |', '~~tiny', '~~~ invalid name')),
    body('<p>| A | B |</p><p>| --- |</p><p>~~tiny</p><p>~~~ invalid name</p>'));
  assert.equal(render(lines('~~~ lang', '\x60\x60\x60', '~~')), body('<p>~~~ lang</p><p><code>\x60</code></p><p>~~</p>'));
});

test('allows HTTP and HTTPS links and leaves unsupported or malformed syntax as text', () => {
  const input = lines(
    '[HTTP](http://example.test)', '[HTTPS](https://example.test/path?a=1&b=2)',
    '[Script protocol](javascript:fixture)', '[Data protocol](data:text/plain,fixture)',
    '[Missing parenthesis](https://example.test', '[Other](mailto:fixture@example.test)',
    '\x60[Literal](https://example.test)\x60',
  );
  const markup = render(input);
  assert.equal((markup.match(/<a href=/g) || []).length, 2);
  assert.match(markup, /href="http:\/\/example\.test" target="_blank" rel="noopener noreferrer">HTTP<\/a>/);
  assert.match(markup, /href="https:\/\/example\.test\/path\?a=1&amp;b=2" target="_blank" rel="noopener noreferrer">HTTPS<\/a>/);
  for (const literal of [
    '[Script protocol](javascript:fixture)', '[Data protocol](data:text/plain,fixture)',
    '[Missing parenthesis](https://example.test', '[Other](mailto:fixture@example.test)',
    '<code>[Literal](https://example.test)</code>',
  ]) assert.ok(markup.includes(literal));
});

test('React escapes HTML-like and script-like strings in prose, code, links and tables', () => {
  const input = lines(
    '<strong>Fixture & text</strong>', '<script>fixture text</script>',
    '[<label>](https://example.test)', '~~~html', '  <b>unchanged indentation</b>', '~~~',
    '| <header> | Text |', '| --- | --- |', '| <script>fixture text</script> | <img> |',
  );
  const markup = render(input);
  assert.match(markup, /<p>&lt;strong&gt;Fixture &amp; text&lt;\/strong&gt;<\/p>/);
  assert.match(markup, /<p>&lt;script&gt;fixture text&lt;\/script&gt;<\/p>/);
  assert.match(markup, />&lt;label&gt;<\/a>/);
  assert.ok(markup.includes(fenced('html', '  &lt;b&gt;unchanged indentation&lt;/b&gt;')));
  assert.match(markup, /<th scope="col">&lt;header&gt;<\/th>/);
  assert.match(markup, /<td>&lt;script&gt;fixture text&lt;\/script&gt;<\/td><td>&lt;img&gt;<\/td>/);
  assert.doesNotMatch(markup, /<(?:script|img|label)(?:\s|>)/i);
});

function countLineReads(sourceLines) {
  let visits = 0;
  const observed = new Proxy(sourceLines, {
    get(target, key, receiver) {
      if (typeof key === 'string' && /^\d+$/.test(key)) visits += 1;
      return Reflect.get(target, key, receiver);
    },
  });
  // The text fixture yields an instrumented line array from the initial split.
  // This counts formatter reads without patching global Array or String methods.
  const node = ConversationText({ text: { split: () => observed } });
  return { visits, blocks: node.props.children };
}

test('unmatched-fence work scales with input lines, including repeated fence-like text', () => {
  let previousVisits = 0;
  for (const size of [500, 1000, 2000, 4000, 8000]) {
    const { visits, blocks } = countLineReads(Array(size).fill('~~~ts'));
    assert.equal(blocks.length, size);
    assert.ok(blocks.every((block) => block.type === 'p'));
    assert.ok(visits <= size * 6, 'The formatter revisited too many lines');
    if (previousVisits) assert.ok(visits <= previousVisits * 2.1, 'Doubling input exceeded the line-read budget');
    previousVisits = visits;
  }
  const mixed = Array.from({ length: 6000 }, (_, index) => ['~~~ts', '\x60\x60\x60js', '~~', 'ordinary text'][index % 4]);
  const result = countLineReads(mixed);
  assert.equal(result.blocks.length, mixed.length);
  assert.ok(result.visits <= mixed.length * 6);
});

test('mixed blocks, long plain text, and very long individual lines retain content', () => {
  const plain = Array.from({ length: 4000 }, (_, index) => 'Plain paragraph ' + index);
  const longLine = 'word'.repeat(20000);
  const mixed = [...plain, '', '~~~text', '  ' + longLine, '~~~',
    '| Name | Value |', '| --- | --- |', '| Item | sample |', '~~~unmatched', longLine];
  const { visits, blocks } = countLineReads(mixed);
  assert.equal(blocks.length, plain.length + 4);
  assert.ok(visits <= mixed.length * 7);
  const markup = render(mixed.join('\n'));
  assert.ok(markup.includes(fenced('text', '  ' + longLine)));
  assert.ok(markup.endsWith('<p>~~~unmatched</p><p>' + longLine + '</p></div>'));
});
