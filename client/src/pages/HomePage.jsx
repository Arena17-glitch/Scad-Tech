import { useCallback, useEffect, useMemo, useState } from 'react';
import { calendarApi } from '../api/calendar.api.js';
import {
  MAX_OFFSET_SECONDS,
  MONTH_NAMES,
  WEEKDAY_NAMES,
  buildMonthGrid,
  formatClockTime,
  formatFullDate,
  formatOffsetHuman,
  formatShortDateTime,
  isSameDay,
  parseSecondsInput,
} from '../utils/calendarUtils.js';

const QUICK_PRESETS = [
  { label: '+10s', seconds: 10 },
  { label: '+1 min', seconds: 60 },
  { label: '+1 hr', seconds: 3600 },
  { label: '+1 day', seconds: 86400 },
  { label: '+7 days', seconds: 604800 },
  { label: '-1 hr', seconds: -3600 },
  { label: '-1 day', seconds: -86400 },
];

export function HomePage() {
  const [offsetSeconds, setOffsetSeconds] = useState(0);
  const [clockSkewMs, setClockSkewMs] = useState(0);
  const [history, setHistory] = useState([]);
  const [nowMs, setNowMs] = useState(() => Date.now());
  const [secondsText, setSecondsText] = useState('');
  const [use24Hour, setUse24Hour] = useState(false);

  const [viewDate, setViewDate] = useState(() => {
    const now = new Date();
    return { year: now.getFullYear(), month: now.getMonth() };
  });
  const [selectedDate, setSelectedDate] = useState(null);

  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [statusMessage, setStatusMessage] = useState('');

  const syncFromPayload = useCallback((data, jumpCalendar = false) => {
    const serverMs = new Date(data.serverNow).getTime();
    const clientMs = Date.now();
    const skew = Number.isFinite(serverMs) ? serverMs - clientMs : 0;

    setClockSkewMs(skew);
    setOffsetSeconds(data.offsetSeconds);
    setHistory(data.history || []);
    setNowMs(clientMs);

    if (jumpCalendar) {
      const target = new Date(clientMs + skew + data.offsetSeconds * 1000);
      setViewDate({ year: target.getFullYear(), month: target.getMonth() });
      setSelectedDate(null);
    }
  }, []);

  useEffect(() => {
    let active = true;
    calendarApi
      .getState()
      .then((res) => {
        if (!active) return;
        syncFromPayload(res.data, true);
        setError('');
      })
      .catch((err) => {
        if (!active) return;
        setError(err.message || 'Unable to load calendar state from server');
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [syncFromPayload]);

  // Smooth ticking every 250ms so seconds roll over crisply without drift
  useEffect(() => {
    const timer = setInterval(() => {
      setNowMs(Date.now());
    }, 250);
    return () => clearInterval(timer);
  }, []);

  const realNow = useMemo(() => new Date(nowMs + clockSkewMs), [nowMs, clockSkewMs]);
  const activeDate = useMemo(
    () => new Date(realNow.getTime() + offsetSeconds * 1000),
    [realNow, offsetSeconds]
  );

  const parsedInput = useMemo(() => {
    if (!secondsText.trim()) return null;
    return parseSecondsInput(secondsText);
  }, [secondsText]);

  const previewDate = useMemo(() => {
    if (!parsedInput?.valid) return null;
    const nextOffset = offsetSeconds + parsedInput.value;
    if (Math.abs(nextOffset) > MAX_OFFSET_SECONDS) return null;
    return new Date(realNow.getTime() + nextOffset * 1000);
  }, [parsedInput, offsetSeconds, realNow]);

  const monthCells = useMemo(
    () => buildMonthGrid(viewDate.year, viewDate.month),
    [viewDate.year, viewDate.month]
  );

  async function applySecondsDelta(deltaSeconds) {
    setError('');
    setStatusMessage('');
    setSubmitting(true);
    try {
      const res = await calendarApi.addSeconds(deltaSeconds);
      syncFromPayload(res.data, true);
      const sign = deltaSeconds >= 0 ? '+' : '';
      setStatusMessage(`Applied ${sign}${deltaSeconds.toLocaleString()} seconds.`);
    } catch (err) {
      setError(err.message || 'Failed to update time');
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSubmitSeconds(e) {
    e.preventDefault();
    const parsed = parseSecondsInput(secondsText);
    if (!parsed.valid) {
      setError(parsed.error);
      setStatusMessage('');
      return;
    }
    await applySecondsDelta(parsed.value);
    setSecondsText('');
  }

  async function handleReset() {
    setError('');
    setStatusMessage('');
    setSubmitting(true);
    try {
      const res = await calendarApi.reset();
      syncFromPayload(res.data, true);
      setStatusMessage('Clock reset to live real time.');
    } catch (err) {
      setError(err.message || 'Failed to reset clock');
    } finally {
      setSubmitting(false);
    }
  }

  async function handleClearHistory() {
    setError('');
    try {
      const res = await calendarApi.clearHistory();
      syncFromPayload(res.data, false);
    } catch (err) {
      setError(err.message || 'Failed to clear history');
    }
  }

  function shiftMonth(delta) {
    setViewDate((prev) => {
      const shifted = new Date(prev.year, prev.month + delta, 1);
      return { year: shifted.getFullYear(), month: shifted.getMonth() };
    });
  }

  function jumpToActiveDate() {
    setViewDate({ year: activeDate.getFullYear(), month: activeDate.getMonth() });
    setSelectedDate(null);
  }

  const timeZoneName = useMemo(() => {
    try {
      return Intl.DateTimeFormat().resolvedOptions().timeZone;
    } catch {
      return 'Local Time';
    }
  }, []);

  const selectedDayDiff = useMemo(() => {
    if (!selectedDate) return null;
    const activeStart = new Date(
      activeDate.getFullYear(),
      activeDate.getMonth(),
      activeDate.getDate()
    );
    const selectedStart = new Date(
      selectedDate.getFullYear(),
      selectedDate.getMonth(),
      selectedDate.getDate()
    );
    return Math.round((selectedStart - activeStart) / 86_400_000);
  }, [selectedDate, activeDate]);

  return (
    <div className="calendar-layout">
      {/* Live Time & Date Hero Banner */}
      <section className="card clock-hero" aria-label="Current Time and Date">
        <div className="clock-hero-top">
          <div>
            <div className="badge-row">
              <span className={`pill ${offsetSeconds === 0 ? 'pill-live' : 'pill-shifted'}`}>
                {offsetSeconds === 0
                  ? 'Live Real-Time'
                  : `Shifted ${formatOffsetHuman(offsetSeconds)} (${offsetSeconds > 0 ? '+' : ''}${offsetSeconds.toLocaleString()}s)`}
              </span>
              <span className="tz-label">{timeZoneName}</span>
            </div>
            <h1 className="clock-date" data-testid="active-date">
              {formatFullDate(activeDate)}
            </h1>
            <div className="clock-time" data-testid="active-time">
              {formatClockTime(activeDate, use24Hour)}
            </div>
            {offsetSeconds !== 0 && (
              <p className="real-time-sub">
                Actual system time: <strong>{formatShortDateTime(realNow)}</strong>
              </p>
            )}
          </div>

          <div className="clock-actions">
            <button
              type="button"
              className="secondary"
              onClick={() => setUse24Hour((prev) => !prev)}
            >
              {use24Hour ? 'Switch to 12h' : 'Switch to 24h'}
            </button>
            <button
              type="button"
              className="secondary"
              disabled={submitting || offsetSeconds === 0}
              onClick={handleReset}
            >
              Reset to Real Time
            </button>
          </div>
        </div>
      </section>

      <div className="calendar-grid-columns">
        {/* Left column: Seconds Control + History */}
        <div className="controls-column">
          <section className="card">
            <h2 className="section-title">Adjust Time &amp; Date by Seconds</h2>
            <p className="muted">
              Enter positive or negative seconds in the text box below to shift the clock and
              calendar forward or backward.
            </p>

            <form className="seconds-form" onSubmit={handleSubmitSeconds}>
              <label htmlFor="seconds-input" className="field-label">
                Seconds to add
              </label>
              <div className="seconds-input-row">
                <input
                  id="seconds-input"
                  type="text"
                  inputMode="numeric"
                  placeholder="e.g. 60, 3600, 86400, -300"
                  value={secondsText}
                  onChange={(e) => {
                    setSecondsText(e.target.value);
                    if (error) setError('');
                  }}
                  aria-describedby="seconds-preview"
                />
                <button type="submit" disabled={submitting}>
                  {submitting ? 'Applying...' : 'Add Seconds'}
                </button>
              </div>
            </form>

            <div id="seconds-preview" className="preview-box">
              {parsedInput && !parsedInput.valid ? (
                <span className="error-inline">{parsedInput.error}</span>
              ) : previewDate ? (
                <span>
                  Preview after{' '}
                  <strong>
                    {parsedInput.value >= 0 ? '+' : ''}
                    {parsedInput.value.toLocaleString()}s
                  </strong>
                  : <strong>{formatShortDateTime(previewDate)}</strong>
                </span>
              ) : (
                <span className="muted">
                  Tip: <code>60</code> = 1 min, <code>3600</code> = 1 hour,{' '}
                  <code>86400</code> = 1 day.
                </span>
              )}
            </div>

            {error && <p className="error">{error}</p>}
            {statusMessage && <p className="success-msg">{statusMessage}</p>}

            <div className="presets-section">
              <span className="field-label">Quick shifts</span>
              <div className="presets-row">
                {QUICK_PRESETS.map((preset) => (
                  <button
                    key={preset.label}
                    type="button"
                    className="secondary preset-btn"
                    disabled={submitting}
                    onClick={() => applySecondsDelta(preset.seconds)}
                  >
                    {preset.label}
                  </button>
                ))}
              </div>
            </div>
          </section>

          <section className="card">
            <div className="section-header-row">
              <h2 className="section-title">Saved Shift History</h2>
              {history.length > 0 && (
                <button
                  type="button"
                  className="secondary small-btn"
                  onClick={handleClearHistory}
                >
                  Clear
                </button>
              )}
            </div>

            {loading ? (
              <p className="muted">Loading persisted state...</p>
            ) : history.length === 0 ? (
              <p className="muted">
                No time adjustments recorded yet. Add seconds above to persist shifts in MongoDB.
              </p>
            ) : (
              <ul className="history-list">
                {history.map((entry) => (
                  <li key={entry._id} className="history-item">
                    <div>
                      <span
                        className={`history-delta ${
                          entry.action === 'reset'
                            ? 'delta-reset'
                            : entry.deltaSeconds >= 0
                              ? 'delta-pos'
                              : 'delta-neg'
                        }`}
                      >
                        {entry.action === 'reset'
                          ? 'Reset to real time'
                          : `${entry.deltaSeconds >= 0 ? '+' : ''}${entry.deltaSeconds.toLocaleString()}s (${formatOffsetHuman(entry.deltaSeconds)})`}
                      </span>
                      <div className="history-meta">
                        Result: {formatShortDateTime(new Date(entry.resultingIso))}
                      </div>
                    </div>
                    <span className="history-total">
                      Offset: {formatOffsetHuman(entry.totalOffsetSeconds)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>

        {/* Right column: Monthly Calendar Grid */}
        <section className="card calendar-panel" aria-label="Monthly Calendar">
          <div className="calendar-header">
            <div className="calendar-nav-group">
              <button
                type="button"
                className="secondary icon-btn"
                onClick={() => shiftMonth(-12)}
                title="Previous Year"
                aria-label="Previous Year"
              >
                &laquo;
              </button>
              <button
                type="button"
                className="secondary icon-btn"
                onClick={() => shiftMonth(-1)}
                title="Previous Month"
                aria-label="Previous Month"
              >
                &lsaquo;
              </button>
            </div>

            <div className="calendar-title-wrap">
              <h2 className="calendar-month-title">
                {MONTH_NAMES[viewDate.month]} {viewDate.year}
              </h2>
              <button
                type="button"
                className="link-btn"
                onClick={jumpToActiveDate}
              >
                Jump to Active Date
              </button>
            </div>

            <div className="calendar-nav-group">
              <button
                type="button"
                className="secondary icon-btn"
                onClick={() => shiftMonth(1)}
                title="Next Month"
                aria-label="Next Month"
              >
                &rsaquo;
              </button>
              <button
                type="button"
                className="secondary icon-btn"
                onClick={() => shiftMonth(12)}
                title="Next Year"
                aria-label="Next Year"
              >
                &raquo;
              </button>
            </div>
          </div>

          <div className="calendar-weekdays" role="row">
            {WEEKDAY_NAMES.map((dayName) => (
              <div key={dayName} className="weekday-cell" role="columnheader">
                {dayName}
              </div>
            ))}
          </div>

          <div className="calendar-days" role="grid">
            {monthCells.map((cell) => {
              const isActiveDay = isSameDay(cell.date, activeDate);
              const isRealToday = isSameDay(cell.date, realNow);
              const isSelected = isSameDay(cell.date, selectedDate);

              const classNames = ['day-cell'];
              if (!cell.isCurrentMonth) classNames.push('outside-month');
              if (isActiveDay) classNames.push('active-day');
              if (isRealToday && !isActiveDay) classNames.push('real-today');
              if (isSelected && !isActiveDay) classNames.push('selected-day');

              return (
                <button
                  key={`${cell.year}-${cell.month}-${cell.day}`}
                  type="button"
                  className={classNames.join(' ')}
                  onClick={() => setSelectedDate(cell.date)}
                  aria-label={formatFullDate(cell.date)}
                  aria-current={isActiveDay ? 'date' : undefined}
                >
                  <span className="day-number">{cell.day}</span>
                  {isActiveDay && <span className="day-tag">Active</span>}
                  {!isActiveDay && isRealToday && <span className="day-tag real">Real</span>}
                </button>
              );
            })}
          </div>

          <div className="calendar-legend">
            <span className="legend-item">
              <span className="legend-swatch swatch-active" /> Active Time &amp; Date
            </span>
            {!isSameDay(activeDate, realNow) && (
              <span className="legend-item">
                <span className="legend-swatch swatch-real" /> Real Today
              </span>
            )}
          </div>

          {selectedDate && (
            <div className="selected-day-bar">
              <span>
                Selected: <strong>{formatFullDate(selectedDate)}</strong>
              </span>
              <span className="muted">
                {selectedDayDiff === 0
                  ? 'Same day as active time'
                  : selectedDayDiff > 0
                    ? `${selectedDayDiff} day${selectedDayDiff === 1 ? '' : 's'} after active date`
                    : `${Math.abs(selectedDayDiff)} day${Math.abs(selectedDayDiff) === 1 ? '' : 's'} before active date`}
              </span>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
