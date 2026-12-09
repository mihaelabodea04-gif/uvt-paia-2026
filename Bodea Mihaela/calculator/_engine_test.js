const fs = require('fs');
const vm = require('vm');
const path = require('path');

function load(file) {
  const context = { window: {}, console };
  vm.createContext(context);
  const source = fs.readFileSync(path.join(__dirname, file), 'utf8');
  vm.runInContext(source, context, { filename: file });
  return context.window;
}

const { CalculatorEngine } = load('evaluator.js');
const { CalcFormat } = load('format.js');

const cases = [
  ['2+3×4', 'deg', 14],
  ['(2+3)×4', 'deg', 20],
  ['2^10', 'deg', 1024],
  ['−2^2', 'deg', -4],
  ['2^3^2', 'deg', 512],
  ['5!', 'deg', 120],
  ['√(16)', 'deg', 4],
  ['sin(30)', 'deg', 0.5],
  ['cos(90)', 'deg', 0],
  ['tan(45)', 'deg', 1],
  ['sin(pi)', 'rad', 0],
  ['sin(π)', 'rad', 0],
  ['asin(0.5)', 'deg', 30],
  ['ln(e)', 'deg', 1],
  ['log(1000)', 'deg', 3],
  ['4⁻¹', 'deg', 0.25],
  ['3²', 'deg', 9],
  ['50%', 'deg', 0.5],
  ['2π', 'deg', Math.PI * 2],
  ['3(4+1)', 'deg', 15],
  ['1.5×10^3', 'deg', 1500],
  ['Ans×2', 'deg', 21, 10.5],
  ['10/(2+3)', 'deg', 2],
  ['e^(1)', 'deg', Math.E],
  ['10^(2)', 'deg', 100],
  ['1e', 'deg', Math.E],
];

let failed = 0;
cases.forEach(([source, unit, expected, ans]) => {
  let actual;
  try {
    actual = CalculatorEngine.evaluate(CalcFormat.normalize(source), { angleUnit: unit, ans: ans || 0 });
  } catch (error) {
    actual = `THREW: ${error.message}`;
  }
  const ok = typeof actual === 'number' && Math.abs(actual - expected) < 1e-9;
  if (!ok) { failed += 1; console.log(`FAIL ${source} -> ${actual} (expected ${expected})`); }
});

const errors = [
  '1/0', 'tan(90)', 'ln(0)', '√(−4)', 'asin(2)', '(−3)!', '2++', '5+(', '3.5!', '()',
  '2^', '*3', '5))', '2+×3', 'sin', 'xyz',
];

errors.forEach(source => {
  try {
    const value = CalculatorEngine.evaluate(source, { angleUnit: 'deg', ans: 0 });
    console.log(`FAIL "${source}" should throw, got ${value}`);
    failed += 1;
  } catch (error) {
    // expected
  }
});

const formats = [
  [0.1 + 0.2, '0.3'],
  [1 / 3, '0.333333333333'],
  [1e15, '1e+15'],
  [1.23456789e-12, '1.23456789e-12'],
  [-42, '-42'],
  [123456789, '123456789'],
  [2 / 3, '0.666666666667'],
];

formats.forEach(([value, expected]) => {
  const actual = CalcFormat.formatValue(value);
  if (actual !== expected) { console.log(`FAIL format ${value} -> ${actual} (expected ${expected})`); failed += 1; }
});

const normalizeCases = [
  ['5+', '5'],
  ['sin(30', 'sin(30)'],
  ['(1+2', '(1+2)'],
  ['5×10^', '5×10'],
];

normalizeCases.forEach(([source, expected]) => {
  const actual = CalcFormat.normalize(source);
  if (actual !== expected) { console.log(`FAIL normalize "${source}" -> "${actual}" (expected "${expected}")`); failed += 1; }
});

console.log(failed === 0 ? 'ALL ENGINE TESTS PASSED' : `${failed} FAILURES`);
