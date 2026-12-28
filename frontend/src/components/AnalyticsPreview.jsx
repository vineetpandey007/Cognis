import { useState } from 'react';
import { ArrowDownRight, ArrowUpRight } from 'lucide-react';
import { AnimatedCount, RevealCard, SlidingSegmented } from './MotionPrimitives';

const scopes = {
  Overview: { kpis: [128, 684, 392, 82], readiness: 76, months: [42, 55, 48, 63, 58, 74, 67, 82, 71, 88, 79, 96] },
  Tracks: { kpis: [76, 348, 156, 79], readiness: 72, months: [36, 44, 52, 48, 62, 57, 69, 64, 77, 70, 83, 91] },
  Quizzes: { kpis: [112, 501, 684, 84], readiness: 81, months: [31, 47, 42, 59, 54, 68, 61, 79, 72, 86, 80, 98] },
};

const kpiNames = ['Active learners', 'Module completions', 'Quizzes submitted', 'Pass rate'];
const monthLabels = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const heatmapValues = [0, 1, 2, 1, 0, 0, 1, 2, 2, 3, 1, 0, 0, 2, 3, 2, 1, 0, 0, 1, 2, 3, 3, 1, 0, 0, 1, 2, 2, 3, 2, 1, 0, 0, 1, 2, 3, 2, 1, 0, 0, 1, 2, 2, 1, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0];

function MiniBars() {
  return <svg className="kpi-visual" viewBox="0 0 96 32" aria-hidden="true">{[11, 18, 14, 25, 19, 28, 22, 31].map((height, index) => <rect key={index} x={index * 12 + 2} y={32 - height} width="6" height={height} rx="1" />)}</svg>;
}

function Spark() {
  return <svg className="kpi-visual" viewBox="0 0 96 32" aria-hidden="true"><path d="M2 25 14 20 25 22 37 13 49 17 61 9 73 13 94 3" fill="none" stroke="currentColor" strokeWidth="2" /><path d="M2 29H94" fill="none" stroke="currentColor" strokeOpacity=".2" /></svg>;
}

function MiniRing() {
  return <svg className="kpi-visual" viewBox="0 0 96 32" aria-hidden="true"><circle cx="18" cy="16" r="10" fill="none" stroke="currentColor" strokeOpacity=".18" strokeWidth="4" /><circle cx="18" cy="16" r="10" fill="none" stroke="currentColor" strokeWidth="4" strokeDasharray="49 63" strokeLinecap="round" transform="rotate(-90 18 16)" /><path d="M42 24 53 18 64 20 76 9 94 5" fill="none" stroke="currentColor" strokeWidth="2" /></svg>;
}

function Equaliser() {
  return <svg className="kpi-visual" viewBox="0 0 96 32" aria-hidden="true">{[8, 15, 23, 12, 27, 19, 29, 13, 21, 28].map((height, index) => <rect key={index} x={index * 9 + 2} y={(32 - height) / 2} width="4" height={height} rx="2" />)}</svg>;
}

function KpiTile({ label, value, index }) {
  const visuals = [MiniBars, Spark, MiniRing, Equaliser];
  const Visual = visuals[index];
  return (
    <RevealCard as="article" className="analytics-kpi glass-pane" index={index}>
      <span className="analytics-kpi-label">{label}</span>
      <strong><AnimatedCount value={value} suffix={index === 3 ? '%' : ''} /></strong>
      <span className="analytics-kpi-trend">{index % 2 === 0 ? <ArrowUpRight size={13} /> : <ArrowDownRight size={13} />} sample period</span>
      <Visual />
    </RevealCard>
  );
}

function ReadinessGauge({ value }) {
  const circumference = 2 * Math.PI * 37;
  return (
    <div className="readiness-gauge">
      <svg viewBox="0 0 100 100" role="img" aria-label={`Cohort readiness score ${value} percent`}>
        <circle cx="50" cy="50" r="37" fill="none" stroke="var(--hairline)" strokeWidth="7" />
        <circle cx="50" cy="50" r="37" fill="none" stroke="var(--text)" strokeWidth="7" strokeLinecap="round" strokeDasharray={`${circumference * value / 100} ${circumference}`} transform="rotate(-90 50 50)" />
      </svg>
      <div><strong><AnimatedCount value={value} suffix="%" /></strong><span>readiness</span></div>
    </div>
  );
}

function MonthlyChart({ values, selected, onSelect }) {
  const onKeyDown = (event) => {
    if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
    event.preventDefault();
    const next = event.key === 'Home' ? 0 : event.key === 'End' ? 11 : (selected + (event.key === 'ArrowRight' ? 1 : -1) + 12) % 12;
    onSelect(next);
  };
  return (
    <div
      className="monthly-chart"
      tabIndex={0}
      role="group"
      aria-label={`12 month activity sample. Selected month: ${monthLabels[selected]}. Use left and right arrow keys to browse.`}
      onKeyDown={onKeyDown}
    >
      <div className="chart-plot">
        <div className="chart-gridlines" aria-hidden="true"><i /><i /><i /><i /></div>
        <div className="chart-bars">
          {values.map((height, index) => (
            <button
              type="button"
              key={monthLabels[index]}
              className={`chart-bar ${selected === index ? 'is-selected' : ''}`}
              style={{ '--bar-height': `${height}%` }}
              aria-label={`${monthLabels[index]} sample activity`}
              aria-pressed={selected === index}
              onMouseEnter={() => onSelect(index)}
              onFocus={() => onSelect(index)}
              onClick={() => onSelect(index)}
            >
              <span className="chart-bar-fill" />
              <span className="chart-bar-label">{monthLabels[index]}</span>
            </button>
          ))}
        </div>
        <span className="chart-lens" style={{ '--lens-index': selected }} aria-hidden="true" />
      </div>
    </div>
  );
}

function ActivityHeatmap() {
  return (
    <div className="heatmap-wrap">
      <div className="heatmap-days" aria-hidden="true"><span>M</span><span>T</span><span>W</span><span>T</span><span>F</span><span>S</span><span>S</span></div>
      <div className="heatmap" role="img" aria-label="Illustrative weekly activity heatmap">
        {heatmapValues.map((value, index) => <i key={index} className={`heatmap-cell heat-${value}`} />)}
      </div>
      <div className="heatmap-scale"><span>Less</span>{[0, 1, 2, 3].map((value) => <i key={value} className={`heatmap-cell heat-${value}`} />)}<span>More</span></div>
    </div>
  );
}

function BreakdownDonut({ values }) {
  const total = values.reduce((sum, value) => sum + value, 0);
  const circumference = 2 * Math.PI * 36;
  let offset = 0;
  const segments = values.map((value, index) => {
    const length = circumference * value / total;
    const segment = { length, offset, index };
    offset += length;
    return segment;
  });
  return (
    <div className="donut-layout">
      <svg viewBox="0 0 100 100" role="img" aria-label="Illustrative breakdown of activity by learning signal">
        <circle cx="50" cy="50" r="36" fill="none" stroke="var(--hairline)" strokeWidth="12" />
        {segments.map(({ length, offset: segmentOffset, index }) => (
          <circle key={index} cx="50" cy="50" r="36" fill="none" className={`donut-segment donut-${index}`} strokeWidth="12" strokeDasharray={`${length} ${circumference - length}`} strokeDashoffset={-segmentOffset} transform="rotate(-90 50 50)" />
        ))}
        <text x="50" y="48" textAnchor="middle" className="donut-center">SAMPLE</text>
        <text x="50" y="60" textAnchor="middle" className="donut-subcenter">SIGNALS</text>
      </svg>
      <div className="donut-legend"><span><i />Modules</span><span><i />Quizzes</span><span><i />Check-ins</span></div>
    </div>
  );
}

export default function AnalyticsPreview() {
  const [scope, setScope] = useState('Overview');
  const [selectedMonth, setSelectedMonth] = useState(11);
  const sample = scopes[scope];

  return (
    <div className="analytics-preview">
      <div className="preview-dashboard-header">
        <div><span className="eyebrow">COGNIS BI · SAMPLE DATA</span><h3>Signals at a glance.</h3></div>
        <div className="preview-interactive-label"><i /> Interactive sample preview</div>
      </div>
      <div className="preview-scope-row">
        <SlidingSegmented options={['Overview', 'Tracks', 'Quizzes']} value={scope} onChange={(next) => { setScope(next); setSelectedMonth(11); }} label="Analytics sample scope" />
        <span className="sample-disclaimer">Illustrative values · not live learner records</span>
      </div>
      <div className="analytics-kpi-grid">
        {sample.kpis.map((value, index) => <KpiTile key={`${scope}-${kpiNames[index]}`} label={kpiNames[index]} value={value} index={index} />)}
      </div>
      <div className="analytics-detail-grid">
        <RevealCard as="section" className="preview-panel glass-pane" index={0}>
          <div className="preview-panel-heading"><div><span className="eyebrow">LEARNING ACTIVITY</span><h4>12-month activity</h4></div><span className="chart-selected-month">{monthLabels[selectedMonth]} · sample</span></div>
          <MonthlyChart values={sample.months} selected={selectedMonth} onSelect={setSelectedMonth} />
        </RevealCard>
        <RevealCard as="section" className="preview-panel glass-pane readiness-panel" index={1}>
          <div><span className="eyebrow">COHORT SIGNAL</span><h4>Cohort readiness score</h4></div>
          <ReadinessGauge value={sample.readiness} />
        </RevealCard>
        <RevealCard as="section" className="preview-panel glass-pane" index={2}>
          <div><span className="eyebrow">WEEKLY PATTERN</span><h4>Activity by time</h4></div>
          <ActivityHeatmap />
        </RevealCard>
        <RevealCard as="section" className="preview-panel glass-pane" index={3}>
          <div><span className="eyebrow">SIGNAL MIX</span><h4>Breakdown</h4></div>
          <BreakdownDonut values={sample.kpis.slice(1, 4)} />
        </RevealCard>
      </div>
      <p className="analytics-preview-note">Sample charts are illustrative. Live cohort data is available only in the authenticated Analyst / Admin console.</p>
    </div>
  );
}
