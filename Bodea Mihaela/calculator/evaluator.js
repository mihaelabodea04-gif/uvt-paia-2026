// evaluator.js — expression tokenizer + recursive-descent parser for the
// scientific calculator. Exposes window.CalculatorEngine.evaluate(source, opts).
(function (global) {
  'use strict';

  const MAX_FACTORIAL = 170;
  const SNAP = 1e-12;

  class CalcError extends Error {
    constructor(message) {
      super(message);
      this.name = 'CalcError';
    }
  }

  const NUMBER_RE = /^(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?/;
  const WORD_RE = /^[A-Za-z]+/;

  const CONSTANTS = { pi: Math.PI, e: Math.E };

  const SYMBOLS = {
    '+': { type: 'op', value: '+' },
    '-': { type: 'op', value: '-' },
    '−': { type: 'op', value: '-' },
    '*': { type: 'op', value: '*' },
    '×': { type: 'op', value: '*' },
    '/': { type: 'op', value: '/' },
    '÷': { type: 'op', value: '/' },
    '^': { type: 'op', value: '^' },
    '(': { type: 'lparen' },
    ')': { type: 'rparen' },
    'π': { type: 'num', value: Math.PI },
    '√': { type: 'func', value: 'sqrt' },
    '!': { type: 'postfix', value: '!' },
    '%': { type: 'postfix', value: '%' },
    '²': { type: 'postfix', value: '²' },
  };

  const RECIPROCAL = '⁻¹';
  const FUNCTIONS = ['sin', 'cos', 'tan', 'asin', 'acos', 'atan', 'ln', 'log', 'sqrt'];

  function tokenize(source) {
    const tokens = [];
    let i = 0;

    while (i < source.length) {
      const ch = source[i];
      if (ch === ' ') { i += 1; continue; }

      if (source.startsWith(RECIPROCAL, i)) {
        tokens.push({ type: 'postfix', value: 'inv' });
        i += RECIPROCAL.length;
        continue;
      }

      const number = NUMBER_RE.exec(source.slice(i));
      if (number) {
        tokens.push({ type: 'num', value: parseFloat(number[0]) });
        i += number[0].length;
        continue;
      }

      const word = WORD_RE.exec(source.slice(i));
      if (word) {
        const name = word[0];
        const lower = name.toLowerCase();
        if (name === 'Ans') tokens.push({ type: 'ans' });
        else if (CONSTANTS[lower] !== undefined) tokens.push({ type: 'num', value: CONSTANTS[lower] });
        else if (FUNCTIONS.includes(lower)) tokens.push({ type: 'func', value: lower });
        else throw new CalcError(`Unknown name "${name}"`);
        i += name.length;
        continue;
      }

      const symbol = SYMBOLS[ch];
      if (!symbol) throw new CalcError(`Unexpected character "${ch}"`);
      tokens.push({ ...symbol });
      i += 1;
    }

    return tokens;
  }

  function endsValue(token) {
    return token.type === 'num' || token.type === 'ans' ||
      token.type === 'rparen' || token.type === 'postfix';
  }

  function startsValue(token) {
    return token.type === 'num' || token.type === 'ans' ||
      token.type === 'func' || token.type === 'lparen';
  }

  // "2π", "3(4+1)", "2sin(30)" → insert an explicit multiply between them.
  function withImplicitMultiplication(tokens) {
    const out = [];
    tokens.forEach(token => {
      const previous = out[out.length - 1];
      if (previous && endsValue(previous) && startsValue(token)) {
        out.push({ type: 'op', value: '*' });
      }
      out.push(token);
    });
    return out;
  }

  function snapZero(value) {
    return Math.abs(value) < SNAP ? 0 : value;
  }

  function applyPostfix(op, value) {
    switch (op) {
      case '!': {
        if (value < 0 || !Number.isInteger(value)) {
          throw new CalcError('x! needs a whole number ≥ 0');
        }
        if (value > MAX_FACTORIAL) throw new CalcError('Factorial is too large');
        let result = 1;
        for (let n = 2; n <= value; n += 1) result *= n;
        return result;
      }
      case '%':
        return value / 100;
      case '²':
        return value * value;
      case 'inv':
        if (value === 0) throw new CalcError('Cannot divide by zero');
        return 1 / value;
      default:
        throw new CalcError('Syntax error');
    }
  }

  class Parser {
    constructor(tokens, options) {
      this.tokens = tokens;
      this.index = 0;
      this.angleUnit = options.angleUnit === 'rad' ? 'rad' : 'deg';
      this.ans = Number.isFinite(options.ans) ? options.ans : 0;
    }

    peek() {
      return this.tokens[this.index];
    }

    matchOp(value) {
      const token = this.peek();
      if (token && token.type === 'op' && token.value === value) {
        this.index += 1;
        return true;
      }
      return false;
    }

    expectRparen() {
      const token = this.peek();
      if (!token || token.type !== 'rparen') throw new CalcError('Missing )');
      this.index += 1;
    }

    parseExpression() {
      let value = this.parseTerm();
      for (;;) {
        if (this.matchOp('+')) value += this.parseTerm();
        else if (this.matchOp('-')) value -= this.parseTerm();
        else return value;
      }
    }

    parseTerm() {
      let value = this.parseUnary();
      for (;;) {
        if (this.matchOp('*')) {
          value *= this.parseUnary();
        } else if (this.matchOp('/')) {
          const divisor = this.parseUnary();
          if (divisor === 0) throw new CalcError('Cannot divide by zero');
          value /= divisor;
        } else {
          return value;
        }
      }
    }

    parseUnary() {
      if (this.matchOp('-')) return -this.parseUnary();
      if (this.matchOp('+')) return this.parseUnary();
      return this.parsePower();
    }

    parsePower() {
      const base = this.parsePostfix();
      if (this.matchOp('^')) {
        const exponent = this.parseUnary();
        const result = Math.pow(base, exponent);
        if (Number.isNaN(result)) throw new CalcError('That power is undefined');
        return result;
      }
      return base;
    }

    parsePostfix() {
      let value = this.parsePrimary();
      for (;;) {
        const token = this.peek();
        if (!token || token.type !== 'postfix') return value;
        this.index += 1;
        value = applyPostfix(token.value, value);
      }
    }

    parsePrimary() {
      const token = this.peek();
      if (!token) throw new CalcError('Incomplete expression');

      switch (token.type) {
        case 'num':
          this.index += 1;
          return token.value;

        case 'ans':
          this.index += 1;
          return this.ans;

        case 'lparen': {
          this.index += 1;
          const inner = this.parseExpression();
          this.expectRparen();
          return inner;
        }

        case 'func': {
          this.index += 1;
          let argument;
          if (this.peek() && this.peek().type === 'lparen') {
            this.index += 1;
            argument = this.parseExpression();
            this.expectRparen();
          } else {
            argument = this.parseUnary();
          }
          return this.applyFunction(token.value, argument);
        }

        default:
          throw new CalcError('Syntax error');
      }
    }

    toRadians(angle) {
      return this.angleUnit === 'deg' ? (angle * Math.PI) / 180 : angle;
    }

    fromRadians(angle) {
      return this.angleUnit === 'deg' ? (angle * 180) / Math.PI : angle;
    }

    applyFunction(name, argument) {
      switch (name) {
        case 'sin':
          return snapZero(Math.sin(this.toRadians(argument)));
        case 'cos':
          return snapZero(Math.cos(this.toRadians(argument)));
        case 'tan': {
          const radians = this.toRadians(argument);
          if (Math.abs(Math.cos(radians)) < SNAP) throw new CalcError('tan is undefined at that angle');
          return snapZero(Math.tan(radians));
        }
        case 'asin':
        case 'acos': {
          if (argument < -1 || argument > 1) {
            throw new CalcError(`${name} needs a value from −1 to 1`);
          }
          const result = name === 'asin' ? Math.asin(argument) : Math.acos(argument);
          return this.fromRadians(result);
        }
        case 'atan':
          return this.fromRadians(Math.atan(argument));
        case 'ln':
          if (argument <= 0) throw new CalcError('ln needs a value above 0');
          return Math.log(argument);
        case 'log':
          if (argument <= 0) throw new CalcError('log needs a value above 0');
          return Math.log10(argument);
        case 'sqrt':
          if (argument < 0) throw new CalcError('√ needs a value of 0 or more');
          return Math.sqrt(argument);
        default:
          throw new CalcError('Unknown function');
      }
    }
  }

  function evaluate(source, options) {
    const settings = options || {};
    const tokens = withImplicitMultiplication(tokenize(String(source)));
    if (tokens.length === 0) throw new CalcError('Nothing to calculate');

    const parser = new Parser(tokens, settings);
    const value = parser.parseExpression();
    if (parser.index < tokens.length) throw new CalcError('Syntax error');
    if (!Number.isFinite(value)) throw new CalcError('Result is too large');
    return value;
  }

  global.CalculatorEngine = { evaluate, CalcError };
})(window);
