// format.js — number formatting and expression clean-up for the calculator UI.
(function (global) {
  'use strict';

  const TRAILING_OPERATORS = /[+\-−×÷*/^]+$/;
  const MAX_PLAIN_DIGITS = 14;

  const PRETTY_PAIRS = [
    ['asin(', 'sin⁻¹('],
    ['acos(', 'cos⁻¹('],
    ['atan(', 'tan⁻¹('],
  ];

  function trimExponential(value) {
    const [mantissa, exponent] = value.toExponential(9).split('e');
    const cleanMantissa = String(Number(mantissa));
    const cleanExponent = Number(exponent);
    return `${cleanMantissa}e${cleanExponent >= 0 ? '+' : ''}${cleanExponent}`;
  }

  function formatValue(value) {
    if (!Number.isFinite(value)) return 'Error';
    if (value === 0) return '0';

    const magnitude = Math.abs(value);
    if (magnitude >= 1e12 || magnitude < 1e-9) return trimExponential(value);

    const rounded = Number(value.toPrecision(12));
    const text = String(rounded);
    return text.length > MAX_PLAIN_DIGITS ? trimExponential(rounded) : text;
  }

  // Balances missing ")" and drops a dangling operator so "5+" previews as 5.
  function normalize(expression) {
    const trimmed = expression.replace(TRAILING_OPERATORS, '');
    let open = 0;
    for (const character of trimmed) {
      if (character === '(') open += 1;
      else if (character === ')') open -= 1;
    }
    return trimmed + ')'.repeat(Math.max(0, open));
  }

  function pretty(expression) {
    return PRETTY_PAIRS.reduce(
      (text, [from, to]) => text.split(from).join(to),
      expression
    );
  }

  global.CalcFormat = { formatValue, normalize, pretty };
})(window);
