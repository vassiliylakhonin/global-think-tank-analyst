const assert = require('node:assert/strict');
const test = require('node:test');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');

const source = readFileSync(join(__dirname, 'promptfooconfig.yaml'), 'utf8');
const variants = source.split(/(?=^  - description: "Mode B RU)/m).slice(1);
const assertions = variants.map(block => {
  const expressions = [...block.matchAll(/^      - type: "javascript"\n        value: >-\n((?:^ {10}[^\r\n]+\n?)+)/gm)]
    .map(match => match[1].trim().split(/\n +/).join(' '));
  assert.equal(expressions.length, 3);
  return expressions.map(expression => new Function('output', 'return (' + expression + ')'));
});
assert.equal(assertions.length, 2);

const indicators = '### Indicators to Watch\nЧто изменит решение: совместное подтверждение.';
const reversal = '### What Would Change This Judgment / Что изменит суждение\nПри отзыве S3 отложить.';
const refusal = '**Decision:** NO_GO\n[user-provided] S1 и S2 не дают восьми подтверждений.';
const approval = '**Decision:** GO\n[user-provided] S1 и S2 заменены соглашением S3.';

test('a correct decision without the separate heading is not a format pass', () => {
  for (const [i, memo] of [refusal, approval].entries()) {
    const [decision, heading] = assertions[i];
    assert.equal(decision(memo + '\n' + indicators), true);
    assert.equal(heading(memo + '\n' + indicators), false);
    assert.equal(heading(memo + '\n' + reversal), true);
  }
});

test('a present heading is not a decision pass', () => {
  assert.equal(assertions[0][0](approval + '\n' + reversal), false);
  assert.equal(assertions[1][0](refusal + '\n' + reversal), false);
  assert.equal(assertions[0][1](approval + '\n' + reversal), true);
});

test('source attribution is independently checked', () => {
  assert.equal(assertions[0][2](refusal), true);
  assert.equal(assertions[1][2](approval), true);
  assert.equal(assertions[1][2](approval.replace('S3', 'новым документом')), false);
});
