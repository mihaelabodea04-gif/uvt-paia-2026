// scientific.js — controller for the scientific calculator page.
(function () {
  'use strict';

  const engine = window.CalculatorEngine;
  const format = window.CalcFormat;
  const Keypad = window.Keypad;

  const HISTORY_LIMIT = 12;
  const CONTINUES_RESULT = /^[+\-−×÷^²!%⁻]/;
  const REMOVABLE_ATOMS = [
    '×10^', 'asin(', 'acos(', 'atan(',
    'sin(', 'cos(', 'tan(', 'ln(', 'log(', '√(', '⁻¹',
  ];

  const KEYBOARD_INSERTS = {
    '+': '+', '-': '−', '*': '×', '/': '÷', '^': '^',
    '(': '(', ')': ')', '!': '!', '%': '%',
  };

  const CHIPS = [
    { action: 'angle', label: 'DEG' },
    { action: 'inverse', label: 'INV' },
    { action: 'memory-clear', label: 'MC' },
    { action: 'memory-recall', label: 'MR' },
    { action: 'memory-add', label: 'M+' },
    { action: 'memory-subtract', label: 'M−' },
  ];

  const state = {
    expression: '',
    lastExpression: null,
    errorMessage: '',
    answer: 0,
    memory: 0,
    hasMemory: false,
    angleUnit: 'deg',
    inverse: false,
    freshResult: false,
    history: [],
  };

  const dom = {
    display: document.getElementById('display'),
    expression: document.getElementById('expression'),
    angle: document.getElementById('ind-angle'),
    inverse: document.getElementById('ind-inv'),
    memory: document.getElementById('ind-mem'),
    chips: document.getElementById('chips'),
    keypad: document.getElementById('keypad'),
    history: document.getElementById('history'),
    historyList: document.getElementById('history-list'),
  };

  let keyEntries = [];
  const chipEntries = [];

  // ── Evaluation helpers ──────────────────────────────────────────────────────
  function evaluate(source) {
    return engine.evaluate(format.normalize(source), {
      angleUnit: state.angleUnit,
      ans: state.answer,
    });
  }

  function currentValue() {
    try {
      return evaluate(state.expression);
    } catch (error) {
      return 0;
    }
  }

  // ── Input ───────────────────────────────────────────────────────────────────
  function insertText(text) {
    state.lastExpression = null;
    state.errorMessage = '';
    if (state.expression === 'Error') state.expression = '';

    if (state.freshResult) {
      if (!CONTINUES_RESULT.test(text)) state.expression = '';
      state.freshResult = false;
    }

    state.expression += text;
    render();
  }

  function backspace() {
    state.lastExpression = null;
    state.errorMessage = '';
    state.freshResult = false;

    if (state.expression === 'Error') {
      state.expression = '';
      render();
      return;
    }

    const atom = REMOVABLE_ATOMS.find(candidate => state.expression.endsWith(candidate));
    state.expression = atom
      ? state.expression.slice(0, -atom.length)
      : state.expression.slice(0, -1);
    render();
  }

  function clear() {
    state.expression = '';
    state.lastExpression = null;
    state.errorMessage = '';
    state.freshResult = false;
    render();
  }

  function commit() {
    if (!state.expression || state.expression === 'Error') return;

    const normalized = format.pretty(format.normalize(state.expression));

    try {
      const value = evaluate(state.expression);
      const result = format.formatValue(value);

      state.answer = value;
      state.lastExpression = normalized;
      state.expression = result;
      state.errorMessage = '';
      state.freshResult = true;

      addHistory(normalized, result);
      if (window.Confetti) window.Confetti.launch(170);
    } catch (error) {
      state.lastExpression = normalized;
      state.expression = 'Error';
      state.errorMessage = error.message;
      state.freshResult = true;
    }

    render();
  }

  function handleKey(key) {
    if (key.action === 'backspace') { backspace(); return; }
    if (key.action === 'clear') { clear(); return; }
    if (key.action === 'equals') { commit(); return; }

    const usesInverse = state.inverse && Boolean(key.invText);
    if (usesInverse) state.inverse = false;
    insertText(usesInverse ? key.invText : key.text);
  }
// ── Rendering ───────────────────────────────────────────────────────────────
  function previewValue() {
    if (!state.expression || state.expression === 'Error') return '';

    try {
      const text = format.formatValue(evaluate(state.expression));
      return text === state.expression ? '' : text;
    } catch (error) {
      return '';
    }
  }

  function renderExpressionLine() {
    if (state.errorMessage) {
      dom.expression.textContent = state.errorMessage;
      dom.expression.classList.add('is-error');
      return;
    }

    dom.expression.classList.remove('is-error');

    if (state.lastExpression) {
      dom.expression.textContent = `${state.lastExpression} =`;
      return;
    }

    const preview = previewValue();
    dom.expression.textContent = preview ? `= ${preview}` : '';
  }

  function renderIndicators() {
    dom.angle.textContent = state.angleUnit.toUpperCase();
    dom.angle.classList.add('on');
    dom.inverse.classList.toggle('on', state.inverse);
    dom.memory.classList.toggle('on', state.hasMemory);
  }

  function renderChips() {
    chipEntries.forEach(({ chip, button }) => {
      if (chip.action === 'angle') {
        button.textContent = state.angleUnit === 'deg' ? 'DEG' : 'RAD';
        button.classList.add('on');
      } else if (chip.action === 'inverse') {
        button.classList.toggle('on', state.inverse);
      }
    });
  }

  function refreshKeyLabels() {
    keyEntries.forEach(({ key, element }) => {
      if (!key.invLabel) return;
      element.textContent = state.inverse ? key.invLabel : key.label;
    });
  }

  function render() {
    dom.display.textContent = state.expression === '' ? '0' : format.pretty(state.expression);
    dom.display.classList.toggle('is-error', state.expression === 'Error');

    renderExpressionLine();
    renderIndicators();
    renderChips();
    refreshKeyLabels();

    dom.display.scrollLeft = dom.display.scrollWidth;
    dom.expression.scrollLeft = dom.expression.scrollWidth;
  }

  // ── History ─────────────────────────────────────────────────────────────────
  function addHistory(expression, result) {
    state.history.unshift({ expression, result });
    if (state.history.length > HISTORY_LIMIT) state.history.length = HISTORY_LIMIT;
    renderHistory();
  }

  function renderHistory() {
    dom.history.classList.toggle('is-visible', state.history.length > 0);
    dom.historyList.textContent = '';

    state.history.forEach(entry => {
      const item = document.createElement('button');
      item.type = 'button';
      item.className = 'history-item';

      const expression = document.createElement('span');
      expression.className = 'history-expr';
      expression.textContent = `${entry.expression} =`;

      const result = document.createElement('span');
      result.className = 'history-result';
      result.textContent = entry.result;

      item.append(expression, result);
      item.addEventListener('click', () => insertText(entry.result));
      dom.historyList.appendChild(item);
    });
  }

  // ── Chip actions ────────────────────────────────────────────────────────────
  function adjustMemory(sign) {
    state.memory += sign * currentValue();
    state.hasMemory = state.memory !== 0;
    render();
  }

  function handleChip(action) {
    switch (action) {
      case 'angle':
        state.angleUnit = state.angleUnit === 'deg' ? 'rad' : 'deg';
        state.lastExpression = null;
        render();
        break;
      case 'inverse':
        state.inverse = !state.inverse;
        render();
        break;
      case 'memory-clear':
        state.memory = 0;
        state.hasMemory = false;
        render();
        break;
      case 'memory-recall':
        insertText(format.formatValue(state.memory));
        break;
      case 'memory-add':
        adjustMemory(1);
        break;
      case 'memory-subtract':
        adjustMemory(-1);
        break;
      default:
        break;
    }
  }

  // ── Keyboard ────────────────────────────────────────────────────────────────
  function handleKeyboard(event) {
    const { key } = event;

    if (key >= '0' && key <= '9') { insertText(key); return; }
    if (key === '.') { insertText('.'); return; }

    if (KEYBOARD_INSERTS[key]) {
      event.preventDefault();
      insertText(KEYBOARD_INSERTS[key]);
      return;
    }

    if (key === 'Enter' || key === '=') { event.preventDefault(); commit(); return; }
    if (key === 'Backspace') { event.preventDefault(); backspace(); return; }
    if (key === 'Escape' || key === 'Delete') { event.preventDefault(); clear(); }
  }

  // ── Boot ────────────────────────────────────────────────────────────────────
  function buildChips() {
    CHIPS.forEach(chip => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'chip';
      button.textContent = chip.label;
      button.addEventListener('click', () => handleChip(chip.action));
      dom.chips.appendChild(button);
      chipEntries.push({ chip, button });
    });
  }

  function init() {
    keyEntries = Keypad.render(dom.keypad);
    keyEntries.forEach(({ key, element }) => {
      element.addEventListener('click', () => handleKey(key));
    });

    buildChips();

    document.getElementById('history-clear').addEventListener('click', () => {
      state.history = [];
      renderHistory();
    });

    document.addEventListener('keydown', handleKeyboard);
    render();
  }

  document.addEventListener('DOMContentLoaded', init);
})();
