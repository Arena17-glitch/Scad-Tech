import { useCallback, useEffect, useState } from 'react';
import { calculationsApi } from '../api/calculations.api.js';
import { BASE_URL } from '../api/client.js';
import { useAuth } from '../context/AuthContext.jsx';
import {
  appendDigitOrDot,
  appendOperator,
  formatExpression,
  toggleSign,
} from '../utils/expressionInput.js';

const KEYPAD_BUTTONS = [
  { label: 'AC', action: 'clear', variant: 'utility' },
  { label: '⌫', action: 'backspace', variant: 'utility' },
  { label: '%', value: '%', action: 'percent', variant: 'utility' },
  { label: '÷', value: '/', action: 'operator', variant: 'operator' },
  { label: '7', value: '7', action: 'digit' },
  { label: '8', value: '8', action: 'digit' },
  { label: '9', value: '9', action: 'digit' },
  { label: '×', value: '*', action: 'operator', variant: 'operator' },
  { label: '4', value: '4', action: 'digit' },
  { label: '5', value: '5', action: 'digit' },
  { label: '6', value: '6', action: 'digit' },
  { label: '−', value: '-', action: 'operator', variant: 'operator' },
  { label: '1', value: '1', action: 'digit' },
  { label: '2', value: '2', action: 'digit' },
  { label: '3', value: '3', action: 'digit' },
  { label: '+', value: '+', action: 'operator', variant: 'operator' },
  { label: '±', action: 'negate', variant: 'utility' },
  { label: '0', value: '0', action: 'digit' },
  { label: '.', value: '.', action: 'digit' },
  { label: '=', action: 'equals', variant: 'equals' },
];

export function CalculatorPage() {
  const { user } = useAuth();
  const [expression, setExpression] = useState('');
  const [previousExpression, setPreviousExpression] = useState('');
  const [justEvaluated, setJustEvaluated] = useState(false);
  const [error, setError] = useState('');
  const [evaluating, setEvaluating] = useState(false);
  const [history, setHistory] = useState([]);
  const [historyError, setHistoryError] = useState('');
  const [health, setHealth] = useState({ status: 'checking', database: 'unknown' });

  useEffect(() => {
    let active = true;

    async function checkHealth() {
      try {
        const res = await fetch(`${BASE_URL}/health`, { credentials: 'include' });
        const data = await res.json();
        if (active) setHealth(data);
      } catch {
        if (active) setHealth({ status: 'offline', database: 'disconnected' });
      }
    }

    checkHealth();
    const interval = setInterval(checkHealth, 10_000);
    return () => {
      active = false;
      clearInterval(interval);
    };
  }, []);

  useEffect(() => {
    setHistoryError('');
    calculationsApi
      .list()
      .then((res) => setHistory(res.data.calculations || []))
      .catch((err) => setHistoryError(err.message));
  }, [user]);

  const handleClear = useCallback(() => {
    setExpression('');
    setPreviousExpression('');
    setJustEvaluated(false);
    setError('');
  }, []);

  const handleBackspace = useCallback(() => {
    setError('');
    if (justEvaluated) {
      setExpression('');
      setPreviousExpression('');
      setJustEvaluated(false);
      return;
    }
    setExpression((prev) => prev.slice(0, -1));
  }, [justEvaluated]);

  const handleDigit = useCallback(
    (char) => {
      setError('');
      if (justEvaluated) {
        setPreviousExpression('');
      }
      setExpression((prev) => appendDigitOrDot(prev, char, justEvaluated));
      setJustEvaluated(false);
    },
    [justEvaluated]
  );

  const handleOperator = useCallback((op) => {
    setError('');
    setPreviousExpression('');
    setExpression((prev) => appendOperator(prev, op));
    setJustEvaluated(false);
  }, []);

  const handlePercent = useCallback(() => {
    setError('');
    setPreviousExpression('');
    setExpression((prev) => {
      if (!prev) return '0%';
      const last = prev.slice(-1);
      if (/[+\-*/.(]/.test(last)) return prev;
      return `${prev}%`;
    });
    setJustEvaluated(false);
  }, []);

  const handleNegate = useCallback(() => {
    setError('');
    setExpression((prev) => toggleSign(prev));
    setJustEvaluated(false);
  }, []);

  const handleParen = useCallback(
    (paren) => {
      setError('');
      if (justEvaluated && paren === '(') {
        setPreviousExpression('');
        setExpression('(');
        setJustEvaluated(false);
        return;
      }
      setExpression((prev) => `${prev}${paren}`);
      setJustEvaluated(false);
    },
    [justEvaluated]
  );

  const handleEvaluate = useCallback(async () => {
    const exprToEvaluate = expression.trim();
    if (!exprToEvaluate || evaluating) return;

    setError('');
    setEvaluating(true);
    try {
      const res = await calculationsApi.evaluate(exprToEvaluate);
      const { calculation } = res.data;
      setPreviousExpression(`${formatExpression(calculation.expression)} =`);
      setExpression(calculation.result);
      setJustEvaluated(true);
      setHistory((prev) => [calculation, ...prev].slice(0, 50));
    } catch (err) {
      setError(err.message);
    } finally {
      setEvaluating(false);
    }
  }, [expression, evaluating]);

  useEffect(() => {
    function onKeyDown(e) {
      const tag = e.target?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA') return;

      if (e.key >= '0' && e.key <= '9') {
        handleDigit(e.key);
      } else if (e.key === '.') {
        handleDigit('.');
      } else if (['+', '-', '*', '/'].includes(e.key)) {
        e.preventDefault();
        handleOperator(e.key);
      } else if (e.key === '%') {
        handlePercent();
      } else if (e.key === '(' || e.key === ')') {
        handleParen(e.key);
      } else if (e.key === 'Enter' || e.key === '=') {
        e.preventDefault();
        handleEvaluate();
      } else if (e.key === 'Backspace') {
        handleBackspace();
      } else if (e.key === 'Escape' || e.key === 'c' || e.key === 'C') {
        handleClear();
      }
    }

    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [
    handleBackspace,
    handleClear,
    handleDigit,
    handleEvaluate,
    handleOperator,
    handleParen,
    handlePercent,
  ]);

  function handleKeyPress(btn) {
    switch (btn.action) {
      case 'clear':
        return handleClear();
      case 'backspace':
        return handleBackspace();
      case 'digit':
        return handleDigit(btn.value);
      case 'operator':
        return handleOperator(btn.value);
      case 'percent':
        return handlePercent();
      case 'negate':
        return handleNegate();
      case 'equals':
        return handleEvaluate();
      default:
        return undefined;
    }
  }

  async function handleDeleteHistory(id) {
    if (String(id).startsWith('local-')) {
      setHistory((prev) => prev.filter((item) => item._id !== id));
      return;
    }
    try {
      await calculationsApi.remove(id);
      setHistory((prev) => prev.filter((item) => item._id !== id));
    } catch (err) {
      setHistoryError(err.message);
    }
  }

  async function handleClearHistory() {
    const hasPersisted = history.some((item) => !String(item._id).startsWith('local-'));
    if (!hasPersisted) {
      setHistory([]);
      return;
    }
    try {
      await calculationsApi.clear();
      setHistory([]);
    } catch (err) {
      setHistoryError(err.message);
    }
  }

  function handleReuseHistory(item) {
    setError('');
    setPreviousExpression(`${formatExpression(item.expression)} =`);
    setExpression(item.result);
    setJustEvaluated(true);
  }

  const dbConnected = health.database === 'connected';
  const apiOnline = health.status === 'ok' || health.status === 'degraded';
  const statusLabel = dbConnected
    ? 'API + MongoDB Connected'
    : apiOnline
      ? 'API Connected (DB Offline)'
      : 'API Offline';
  const displayValue = expression ? formatExpression(expression) : '0';

  return (
    <div className="calculator-layout">
      <section className="card calculator-card" aria-label="Calculator">
        <div className="calc-header">
          <span className="calc-subtitle">Keyboard &amp; click ready</span>
          <span
            className={`status-pill ${dbConnected ? 'status-ok' : 'status-warn'}`}
            title={`API: ${health.status} | MongoDB: ${health.database}`}
          >
            {statusLabel}
          </span>
        </div>

        <div className="calc-display" role="status" aria-live="polite">
          <div className="calc-prev-expr">{previousExpression || '\u00A0'}</div>
          <div className={`calc-main-expr ${error ? 'has-error' : ''}`}>
            {error || displayValue}
          </div>
        </div>

        <div className="calc-grid">
          {KEYPAD_BUTTONS.map((btn) => (
            <button
              key={btn.label}
              type="button"
              className={`calc-key ${btn.variant ? `calc-key-${btn.variant}` : ''}`}
              onClick={() => handleKeyPress(btn)}
              disabled={btn.action === 'equals' && evaluating}
              aria-label={btn.label === '⌫' ? 'Backspace' : btn.label}
            >
              {btn.label}
            </button>
          ))}
        </div>
      </section>

      <section className="card history-card" aria-label="Calculation History">
        <div className="history-header">
          <div>
            <h2>History</h2>
            <p className="history-caption">
              {user ? `Saved to ${user.name}'s account` : 'Shared guest history'}
            </p>
          </div>
          <button
            type="button"
            className="secondary small-btn"
            onClick={handleClearHistory}
            disabled={history.length === 0}
          >
            Clear All
          </button>
        </div>

        {historyError && <p className="error">{historyError}</p>}

        {history.length === 0 ? (
          <p className="history-empty">
            No calculations yet. Try entering an expression and pressing <strong>=</strong>.
          </p>
        ) : (
          <ul className="history-list">
            {history.map((item) => (
              <li key={item._id} className="history-item">
                <button
                  type="button"
                  className="history-reuse"
                  onClick={() => handleReuseHistory(item)}
                  title="Click to load result into calculator"
                >
                  <span className="history-expr">{formatExpression(item.expression)}</span>
                  <span className="history-result">= {item.result}</span>
                </button>
                <button
                  type="button"
                  className="history-delete"
                  onClick={() => handleDeleteHistory(item._id)}
                  aria-label={`Delete ${item.expression}`}
                  title="Delete entry"
                >
                  ×
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
