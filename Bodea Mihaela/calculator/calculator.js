// Confetti lives in confetti.js and is shared with the scientific calculator.

// ── Calculator ────────────────────────────────────────────────────────────────
class Calculator {
  constructor() {
    this.currentInput = '0';
    this.previousInput = '';
    this.operator = null;
    this.shouldResetInput = false;

    this.display = document.getElementById('display');
    this.expression = document.getElementById('expression');

    this.bindEvents();
  }

  bindEvents() {
    document.querySelectorAll('.btn-number').forEach(btn => {
      btn.addEventListener('click', () => this.appendNumber(btn.dataset.value));
    });

    document.querySelectorAll('.btn-operator').forEach(btn => {
      btn.addEventListener('click', () => this.setOperator(btn.dataset.value));
    });

    document.getElementById('btn-equals').addEventListener('click', () => this.calculate());
    document.getElementById('btn-clear').addEventListener('click', () => this.clear());
    document.getElementById('btn-sign').addEventListener('click', () => this.toggleSign());
    document.getElementById('btn-percent').addEventListener('click', () => this.percent());
    document.getElementById('btn-dot').addEventListener('click', () => this.appendDot());

    document.addEventListener('keydown', (e) => this.handleKeyboard(e));
  }

  updateDisplay() {
    this.display.textContent = this.formatNumber(this.currentInput);
  }

  formatNumber(value) {
    if (value === 'Error') return 'Error';
    const num = parseFloat(value);
    if (isNaN(num)) return '0';
    // Limit display length
    if (Math.abs(num) >= 1e12 || (Math.abs(num) < 1e-6 && num !== 0)) {
      return num.toExponential(4);
    }
    const str = parseFloat(value).toString();
    return str.length > 12 ? parseFloat(num.toPrecision(10)).toString() : str;
  }

  appendNumber(digit) {
    if (this.shouldResetInput) {
      this.currentInput = digit;
      this.shouldResetInput = false;
    } else {
      if (this.currentInput === '0' && digit !== '.') {
        this.currentInput = digit;
      } else {
        if (this.currentInput.replace('.', '').replace('-', '').length >= 12) return;
        this.currentInput += digit;
      }
    }
    this.updateDisplay();
  }

  appendDot() {
    if (this.shouldResetInput) {
      this.currentInput = '0.';
      this.shouldResetInput = false;
    } else if (!this.currentInput.includes('.')) {
      this.currentInput += '.';
    }
    this.updateDisplay();
  }

  setOperator(op) {
    if (this.operator && !this.shouldResetInput) {
      this.calculate(true);
    }
    this.previousInput = this.currentInput;
    this.operator = op;
    this.shouldResetInput = true;

    const opSymbols = { '+': '+', '-': '−', '*': '×', '/': '÷' };
    this.expression.textContent = `${this.formatNumber(this.previousInput)} ${opSymbols[op]}`;
  }

  calculate(chaining = false) {
    if (!this.operator || !this.previousInput) return;

    const prev = parseFloat(this.previousInput);
    const curr = parseFloat(this.currentInput);
    let result;

    switch (this.operator) {
      case '+': result = prev + curr; break;
      case '-': result = prev - curr; break;
      case '*': result = prev * curr; break;
      case '/':
        if (curr === 0) {
          this.currentInput = 'Error';
          this.operator = null;
          this.previousInput = '';
          this.expression.textContent = '';
          this.updateDisplay();
          return;
        }
        result = prev / curr;
        break;
    }

    if (!chaining) {
      const opSymbols = { '+': '+', '-': '−', '*': '×', '/': '÷' };
      this.expression.textContent =
        `${this.formatNumber(this.previousInput)} ${opSymbols[this.operator]} ${this.formatNumber(this.currentInput)} =`;
      Confetti.launch(180);
    }

    this.currentInput = parseFloat(result.toPrecision(12)).toString();
    this.operator = chaining ? this.operator : null;
    this.previousInput = chaining ? this.currentInput : '';
    this.shouldResetInput = !chaining;
    this.updateDisplay();
  }

  clear() {
    this.currentInput = '0';
    this.previousInput = '';
    this.operator = null;
    this.shouldResetInput = false;
    this.expression.textContent = '';
    this.updateDisplay();
  }

  toggleSign() {
    if (this.currentInput === '0' || this.currentInput === 'Error') return;
    this.currentInput = this.currentInput.startsWith('-')
      ? this.currentInput.slice(1)
      : '-' + this.currentInput;
    this.updateDisplay();
  }

  percent() {
    const num = parseFloat(this.currentInput);
    if (isNaN(num)) return;
    this.currentInput = (num / 100).toString();
    this.updateDisplay();
  }

  handleKeyboard(e) {
    if (e.key >= '0' && e.key <= '9') this.appendNumber(e.key);
    else if (e.key === '.') this.appendDot();
    else if (e.key === '+') this.setOperator('+');
    else if (e.key === '-') this.setOperator('-');
    else if (e.key === '*') this.setOperator('*');
    else if (e.key === '/') { e.preventDefault(); this.setOperator('/'); }
    else if (e.key === 'Enter' || e.key === '=') this.calculate();
    else if (e.key === 'Escape') this.clear();
    else if (e.key === 'Backspace') {
      if (this.currentInput.length > 1 && this.currentInput !== 'Error') {
        this.currentInput = this.currentInput.slice(0, -1);
      } else {
        this.currentInput = '0';
      }
      this.updateDisplay();
    }
    else if (e.key === '%') this.percent();
  }
}

document.addEventListener('DOMContentLoaded', () => new Calculator());
