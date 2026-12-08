import React, { useEffect, useRef, useState } from 'react';
import {
  Activity, ArrowUpRight, Calendar, ChevronDown, CircleAlert, Clock3, GitCompareArrows,
  MapPin, Play, Route, Users, X, Zap,
} from 'lucide-react';
import { DispatchMap } from './DispatchMap.jsx';
import { clock, readableId, runtime, skillLabel } from './format.js';
import { useRequest } from './useRequest.js';

const strategies = {
  greedy: { title: 'Greedy', subtitle: 'Nearest eligible clinician', icon: Zap, color: '#0e847e' },
  batch: { title: 'Batch', subtitle: 'Queue-wide optimization', icon: GitCompareArrows, color: '#6650bf' },
};

function Hero({ scenario }) {
  const urgent = scenario?.visits.filter(({ priority }) => priority).length;
  return (
    <section className="hero" aria-labelledby="page-title">
      <div className="hero-content">
        <div className="hero-label"><Activity size={15} aria-hidden="true" /> Home healthcare</div>
        <h1 id="page-title">Home visit dispatch</h1>
        <p>Compare how Greedy and Batch assign clinicians to a pending visit queue.</p>
      </div>
      {scenario && (
        <dl className="hero-stats" aria-label="Current scenario">
          <div><dt><Users size={15} aria-hidden="true" /> Clinicians</dt><dd>{scenario.clinicians.length}</dd></div>
          <div><dt><Calendar size={15} aria-hidden="true" /> Pending visits</dt><dd>{scenario.visits.length}</dd></div>
          <div><dt><Activity size={15} aria-hidden="true" /> High priority</dt><dd>{urgent}</dd></div>
        </dl>
      )}
    </section>
  );
}

function AllocationCard({ result, scenario, selection, onSelect }) {
  const { title, subtitle, icon: StrategyIcon, color } = strategies[result.strategy];
  const count = result.assignments.length;
  const total = scenario.visits.length;
  const highPriority = scenario.visits.filter(({ priority }) => priority).length;
  return (
    <article className={`result-card ${result.strategy}`} style={{ '--strategy-color': color }}>
      <header className="result-title">
        <div className="strategy-icon"><StrategyIcon size={21} aria-hidden="true" /></div>
        <div><h3>{title}</h3><p>{subtitle}</p></div>
      </header>
      <div className="coverage">
        <div className="coverage-text"><div><strong>{count}</strong><span> / {total}</span></div><span>Visits covered</span></div>
        <div className="coverage-track" aria-hidden="true"><div style={{ width: `${total ? count / total * 100 : 0}%` }} /></div>
      </div>
      <dl className="card-stats">
        <div><dt><Activity size={14} aria-hidden="true" /> High priority</dt><dd>{result.high_priority_covered} / {highPriority}</dd></div>
        <div><dt><Route size={14} aria-hidden="true" /> Est. travel</dt><dd>{result.travel_minutes} <small>min</small></dd></div>
        <div><dt><Clock3 size={14} aria-hidden="true" /> Runtime</dt><dd>{runtime(result.runtime_ns / 1_000_000)} <small>ms</small></dd></div>
      </dl>
      <DispatchMap {...{ result, scenario, selection, onSelect, color }} label={title} />
    </article>
  );
}

function resultSummary([greedy, batch]) {
  const priority = batch.high_priority_covered - greedy.high_priority_covered;
  const coverage = batch.assignments.length - greedy.assignments.length;
  const travel = greedy.travel_minutes - batch.travel_minutes;
  if (priority > 0) return `Batch covers ${priority} more high-priority ${priority === 1 ? 'visit' : 'visits'}`;
  if (coverage > 0) return `Batch covers ${coverage} more ${coverage === 1 ? 'visit' : 'visits'}`;
  if (travel > 0) return `Batch saves ${travel} min at equal coverage`;
  return 'The strategies tie on coverage and travel';
}

export function MapLegend({ linkLabel = 'Assignment link' }) {
  return (
    <div className="map-legend" aria-label="Map legend">
      <span><i className="legend-clinician">+</i> Clinician</span>
      <span><i className="legend-assigned" /> Assigned visit</span>
      <span><i className="legend-unassigned" /> Unassigned visit</span>
      <span><i className="legend-priority" /> High priority</span>
      <span><i className="legend-link" /> {linkLabel}</span>
    </div>
  );
}

function AssignmentCell({ assignment }) {
  if (!assignment) return <span className="unassigned-text">Unassigned</span>;
  const { clinician_id, start } = assignment.candidate;
  return <>{readableId(clinician_id)} <span className="visit-start">{clock(start)}</span></>;
}

function DecisionInspector({ selection, scenario, results, onClose, inspectorRef }) {
  const [kind, id] = selection.split(':');
  const isVisit = kind === 'visit';
  const item = (isVisit ? scenario.visits : scenario.clinicians).find((node) => node.id === id);
  if (!item) return null;
  const window = isVisit ? item.window : item.availability;
  return (
    <section className="inspector" ref={inspectorRef} tabIndex={-1} aria-label={`${readableId(item.id)} decision details`} aria-live="polite">
      <div className="inspector-heading">
        <div>
          <h3>{readableId(item.id)}</h3>
          <p>{item.skills.map(skillLabel).sort().join(' · ')} <span>•</span> {clock(window.start)}–{clock(window.end)}{isVisit && ` · ${item.duration} min visit`}</p>
        </div>
        <button type="button" className="icon-button" aria-label="Clear map selection" onClick={onClose}><X size={18} /></button>
      </div>
      <div className="inspector-results">
        {results.map((result) => {
          const assignment = result.assignments.find(({ candidate }) => (isVisit ? candidate.visit_id : candidate.clinician_id) === id);
          const reason = assignment?.explanation || result.unassigned.find((visit) => visit.visit_id === id)?.explanation;
          const candidate = assignment?.candidate;
          return (
            <div key={result.strategy} className={result.strategy}>
              <h4>{strategies[result.strategy].title}</h4>
              <strong>{candidate ? readableId(isVisit ? candidate.clinician_id : candidate.visit_id) : 'Unassigned'}</strong>
              {candidate && <p>{clock(candidate.start)}–{clock(candidate.finish)} · {candidate.travel_minutes} min travel</p>}
              <p>{reason ?? 'This clinician has no assigned visit in this run.'}</p>
            </div>
          );
        })}
      </div>
    </section>
  );
}

function VisitTable({ scenario, results, selection, onSelect }) {
  const [changedOnly, setChangedOnly] = useState(false);
  const [greedy, batch] = results.map((result) => new Map(result.assignments.map((row) => [row.candidate.visit_id, row])));
  const rows = [...scenario.visits]
    .sort((a, b) => b.priority - a.priority || a.window.end - b.window.end || a.id.localeCompare(b.id))
    .filter(({ id }) => !changedOnly || greedy.get(id)?.candidate.clinician_id !== batch.get(id)?.candidate.clinician_id);
  return (
    <section className="visit-section" aria-labelledby="visit-title">
      <div className="section-heading">
        <div><h2 id="visit-title">Visit decisions</h2><p>Select a visit to inspect the assignment and its reasoning.</p></div>
        <label className="filter"><input type="checkbox" checked={changedOnly} onChange={(event) => setChangedOnly(event.target.checked)} /> Changed assignments only</label>
      </div>
      <div className="data-table" tabIndex={0} role="region" aria-label="Side-by-side visit decisions">
        <table>
          <thead><tr><th scope="col">Visit</th><th scope="col">Visit window</th><th scope="col">Greedy</th><th scope="col">Batch</th></tr></thead>
          <tbody>
            {rows.map((visit) => (
              <tr key={visit.id} className={selection === `visit:${visit.id}` ? 'selected-row' : undefined}>
                <th scope="row">
                  <button type="button" className="row-button" aria-pressed={selection === `visit:${visit.id}`} onClick={() => onSelect(`visit:${visit.id}`)}>
                    {readableId(visit.id)} <span>{visit.skills.map(skillLabel).sort().join(', ')}</span>
                  </button>
                  {Boolean(visit.priority) && <span className="priority-pill">High priority</span>}
                </th>
                <td>{clock(visit.window.start)}–{clock(visit.window.end)}</td>
                <td><AssignmentCell assignment={greedy.get(visit.id)} /></td>
                <td><AssignmentCell assignment={batch.get(visit.id)} /></td>
              </tr>
            ))}
            {!rows.length && <tr><td className="empty-table" colSpan={4}>The strategies made the same assignments in this scenario.</td></tr>}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export function ComparisonView() {
  const [scenarioId, setScenarioId] = useState('');
  const [listAttempt, setListAttempt] = useState(0);
  const [run, setRun] = useState(0);
  const [selection, setSelection] = useState(null);
  const inspectorRef = useRef(null);
  const jumpToInspector = useRef(false);
  const scenarios = useRequest('/api/scenarios', listAttempt);
  const activeId = scenarioId || scenarios.data?.[0]?.id;
  const active = scenarios.data?.find((scenario) => scenario.id === activeId);
  const { data, pending, error } = useRequest(activeId ? `/api/scenarios/${encodeURIComponent(activeId)}/comparison` : null, run);
  const select = (key, focusDetails = false) => {
    jumpToInspector.current = focusDetails && selection !== key;
    setSelection(selection === key ? null : key);
  };

  useEffect(() => {
    if (jumpToInspector.current && inspectorRef.current) inspectorRef.current.focus();
    jumpToInspector.current = false;
  }, [selection]);

  return (
    <>
      <Hero scenario={data?.scenario} />
      <section className="scenario-toolbar" aria-label="Dispatch controls">
        <div className="scenario-field">
          <label htmlFor="scenario">Dispatch scenario</label>
          <div className="select-wrap">
            <select id="scenario" value={activeId || ''} disabled={!scenarios.data} onChange={(event) => {
              setScenarioId(event.target.value);
              setSelection(null);
            }}>
              {!scenarios.data && <option value="">Loading scenarios…</option>}
              {scenarios.data?.map((scenario) => <option key={scenario.id} value={scenario.id}>{scenario.title}</option>)}
            </select>
            <ChevronDown size={16} aria-hidden="true" />
          </div>
        </div>
        <div className="scenario-context">
          <p>{active?.description}</p>
          {data && <span><Clock3 size={13} aria-hidden="true" /> {clock(data.scenario.dispatch_at)} dispatch snapshot</span>}
        </div>
        {scenarios.error ? (
          <button type="button" className="primary" onClick={() => setListAttempt(listAttempt + 1)}>Retry scenarios</button>
        ) : (
          <button type="button" className="primary" disabled={!activeId || pending} onClick={() => setRun(run + 1)}>
            <Play size={16} aria-hidden="true" /> {pending ? 'Running…' : 'Run comparison'}
          </button>
        )}
      </section>
      {(scenarios.error || error) && <p className="message" role="alert"><CircleAlert size={18} /> {scenarios.error ? 'Unable to load scenarios. Retry to reconnect.' : 'Unable to run this scenario. Try running the comparison again.'}</p>}
      {(scenarios.pending || pending) && <p className="message" role="status">Loading dispatch results…</p>}
      {data && (
        <>
          <section className="result-section" aria-labelledby="results-title">
            <div className="section-heading">
              <div><h2 id="results-title">Allocation results</h2><p>Same clinicians, visit queue, and eligibility rules.</p></div>
              <div className="result-summary" role="status"><ArrowUpRight size={16} aria-hidden="true" /> {resultSummary(data.results)}</div>
            </div>
            <div className="comparison-grid">
              {data.results.map((result) => (
                <AllocationCard key={result.strategy} result={result} scenario={data.scenario} selection={selection} onSelect={select} />
              ))}
            </div>
            <div className="map-key"><MapLegend /><span><MapPin size={14} aria-hidden="true" /> Select a marker for details</span></div>
          </section>
          {selection && <DecisionInspector selection={selection} scenario={data.scenario} results={data.results} inspectorRef={inspectorRef} onClose={() => setSelection(null)} />}
          <VisitTable key={activeId} scenario={data.scenario} results={data.results} selection={selection} onSelect={(key) => select(key, true)} />
        </>
      )}
    </>
  );
}
