// keypad.js — key layout for the scientific calculator.
// Each key either inserts text or runs a named action.
(function (global) {
  'use strict';

  const KEYS = [
    { label: 'sin', text: 'sin(', invLabel: 'sin⁻¹', invText: 'asin(', variant: 'fn' },
    { label: 'cos', text: 'cos(', invLabel: 'cos⁻¹', invText: 'acos(', variant: 'fn' },
    { label: 'tan', text: 'tan(', invLabel: 'tan⁻¹', invText: 'atan(', variant: 'fn' },
    { label: 'ln', text: 'ln(', invLabel: 'eˣ', invText: 'e^(', variant: 'fn' },
    { label: 'log', text: 'log(', invLabel: '10ˣ', invText: '10^(', variant: 'fn' },

    { label: '√', text: '√(', variant: 'fn' },
    { label: 'xʸ', text: '^', variant: 'fn' },
    { label: 'x²', text: '²', variant: 'fn' },
    { label: '1/x', text: '⁻¹', variant: 'fn' },
    { label: 'x!', text: '!', variant: 'fn' },

    { label: '(', text: '(', variant: 'fn' },
    { label: ')', text: ')', variant: 'fn' },
    { label: 'π', text: 'π', variant: 'fn' },
    { label: 'e', text: 'e', variant: 'fn' },
    { label: '%', text: '%', variant: 'fn' },

    { label: '7', text: '7', variant: 'num' },
    { label: '8', text: '8', variant: 'num' },
    { label: '9', text: '9', variant: 'num' },
    { label: '÷', text: '÷', variant: 'op' },
    { label: '⌫', action: 'backspace', variant: 'fn' },

    { label: '4', text: '4', variant: 'num' },
    { label: '5', text: '5', variant: 'num' },
    { label: '6', text: '6', variant: 'num' },
    { label: '×', text: '×', variant: 'op' },
    { label: 'Ans', text: 'Ans', variant: 'fn' },

    { label: '1', text: '1', variant: 'num' },
    { label: '2', text: '2', variant: 'num' },
    { label: '3', text: '3', variant: 'num' },
    { label: '−', text: '−', variant: 'op' },
    { label: 'AC', action: 'clear', variant: 'ac' },

    { label: '0', text: '0', variant: 'num' },
    { label: '.', text: '.', variant: 'num' },
    { label: 'EXP', text: '×10^', variant: 'fn' },
    { label: '+', text: '+', variant: 'op' },
    { label: '=', action: 'equals', variant: 'equals' },
  ];

  function createButton(key) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = `btn btn-${key.variant}`;
    button.textContent = key.label;
    if (key.action) button.dataset.action = key.action;
    return button;
  }

  function render(container) {
    return KEYS.map(key => {
      const element = createButton(key);
      container.appendChild(element);
      return { key, element };
    });
  }

  global.Keypad = { KEYS, render };
})(window);
