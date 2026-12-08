import React, { Fragment, useState } from 'react';
import { Activity, CalendarRange, ChevronDown, Clock3, Coffee, HeartPulse, Play, Route, UserMinus, Users } from 'lucide-react';
import { DispatchMap } from './DispatchMap.jsx';
import { MapLegend } from './Comparison.jsx';
import { clock, runtime, skillLabel } from './format.js';
import { useRequest } from './useRequest.js';

const strategies = { greedy: 'Greedy', batch: 'Batch' };
const routeColors = ['#08796d', '#6d47b5', '#2866a0', '#ac592f', '#ad3c64'];

function ShiftHero({ scenario }) {
  return (
    <section className="hero" aria-labelledby="page-title">
      <div className="hero-content">
        <div className="hero-label"><HeartPulse size={16} aria-hidden="true" /> Home healthcare</div>
        <h1 id="page-title">Home visit shift planner</h1>
        <p>Compare full-shift routes with normal staffing and after a clinician calls out.</p>
      </div>
      {scenario && <dl className="hero-stats" aria-label="Shift overview">
        <div><dt><Users size={15} /> Clinicians</dt><dd>{scenario.clinicians.length}</dd></div>
        <div><dt><CalendarRange size={15} /> Visits</dt><dd>{scenario.visits.length}</dd></div>
        <div><dt><Clock3 size={15} /> Checkpoint</dt><dd>{clock(scenario.checkpoint)}</dd></div>
      </dl>}
    </section>
  );
}

function signed(number, format = String) {
  return `${number > 0 ? '+' : number < 0 ? '−' : ''}${format(Math.abs(number))}`;
}

function ShiftMetrics({ scenario, results }) {
  const priority = scenario.visits.filter(({ visit }) => visit.priority).length;
  const usual = scenario.visits.filter((item) => item.usual_clinician).length;
  const rows = [
    { key: 'covered', label: 'Visits covered', format: (n) => `${n} / ${scenario.visits.length}` },
    { key: 'high_priority', label: 'High-priority visits covered', format: (n) => `${n} / ${priority}` },
    { key: 'continuity', label: 'Visits with usual clinician', format: (n) => `${n} / ${usual}` },
    { key: 'travel_minutes', label: 'Estimated travel', format: (n) => `${n} min`, delta: (n) => `${n} min` },
    { key: 'runtime_ms', label: 'Planner runtime', format: (n) => `${runtime(n)} ms`, delta: (n) => `${runtime(n)} ms` },
  ];
  return (
    <section className="result-section" aria-labelledby="shift-metrics">
      <div className="section-heading"><div><h2 id="shift-metrics">Staffing impact</h2><p>Both strategies start with the same completed visits and confirmed appointments.</p></div></div>
      <div className="data-table shift-metrics" tabIndex={0} role="region" aria-label="Normal staffing and callout metrics">
        <table>
          <colgroup span={1} /><colgroup span={3} /><colgroup span={3} />
          <thead><tr>
            <th scope="col" rowSpan={2}>Metric</th>
            {results.map(({ strategy }) => <th key={strategy} className={`strategy-band ${strategy}`} scope="colgroup" colSpan={3}>{strategies[strategy]}</th>)}
          </tr><tr>{results.map(({ strategy }) => <Fragment key={strategy}>
            <th scope="col">Normal</th><th scope="col">Callout</th><th scope="col">Change</th>
          </Fragment>)}</tr></thead>
          <tbody>
            {rows.map(({ key, label, format, delta }) => <tr key={key}>
              <th scope="row">{label}</th>
              {results.map(({ strategy, normal, callout }) => <Fragment key={strategy}>
                <td>{format(normal.metrics[key])}</td><td>{format(callout.metrics[key])}</td>
                <td className="metric-delta">{signed(callout.metrics[key] - normal.metrics[key], delta)}</td>
              </Fragment>)}
            </tr>)}
            <tr><th scope="row">Appointments moved</th>{results.map(({ strategy, changes }) => <Fragment key={strategy}>
              <td>0</td><td>{changes.moved.length}</td><td className="metric-delta">{signed(changes.moved.length)}</td>
            </Fragment>)}</tr>
          </tbody>
        </table>
      </div>
      <p className="shift-note">Coverage includes completed morning visits. Travel reflects the visits in each plan. An appointment counts as moved when its clinician or start time changes.</p>
    </section>
  );
}

function CalloutChanges({ result, names }) {
  const changes = [['recovered', 'Recovered from callout'], ['moved', 'Moved appointments'], ['dropped', 'Lost coverage'], ['newly_scheduled', 'Newly covered']];
  return (
    <dl className="changes-list">
      {changes.map(([key, label]) => <div key={key}><dt>{label}</dt><dd><strong>{result.changes[key].length}</strong> {result.changes[key].map((id) => names.get(id).name).join(', ')}</dd></div>)}
    </dl>
  );
}

function RouteCard({ outcome, scenario, mode, selection, select }) {
  const plan = outcome[mode];
  const title = strategies[outcome.strategy];
  const visits = new Map(scenario.visits.map((item) => [item.visit.id, item]));
  const mapScenario = {
    clinicians: scenario.clinicians.map(({ clinician, name }) => ({
      ...clinician, name, inactive: mode === 'callout' && clinician.id === scenario.callout_clinician,
    })),
    visits: scenario.visits.map(({ visit, name }) => ({ ...visit, name })),
  };
  const assignments = plan.stops.map((candidate) => ({ candidate }));
  const links = [];
  const routes = scenario.clinicians.map((item, index) => {
    const clinician = `clinician:${item.clinician.id}`;
    const color = routeColors[index % routeColors.length];
    const stops = plan.stops.filter((stop) => stop.clinician_id === item.clinician.id).sort((a, b) => a.start - b.start);
    let from = clinician;
    for (const stop of stops) {
      const to = `visit:${stop.visit_id}`;
      links.push({ from, to, color, clinician });
      from = to;
    }
    return { ...item, stops, color, absent: mode === 'callout' && item.clinician.id === scenario.callout_clinician };
  });
  const selectedId = selection?.startsWith('visit:') ? selection.slice(6) : undefined;
  const selectedStop = plan.stops.find((stop) => stop.visit_id === selectedId);
  const selectedVisit = visits.get(selectedId);
  const unassigned = plan.unassigned.find((item) => item.visit_id === selectedId);
  const selectedClinician = selectedStop && routes.find(({ clinician }) => clinician.id === selectedStop.clinician_id);

  return (
    <article className={`result-card shift-card ${outcome.strategy}`} style={{ '--strategy-color': outcome.strategy === 'greedy' ? '#0e847e' : '#6650bf' }}>
      <header className="result-title"><div className="strategy-icon"><Route size={21} /></div><div><h3>{title}</h3><p>{plan.solver_status}</p></div></header>
      <DispatchMap scenario={mapScenario} result={{ assignments }} links={links} label={title} selection={selection} onSelect={select} />
      {selectedVisit && <div className="shift-selected" aria-live="polite">
        <strong>{selectedVisit.name}</strong><span>{selectedVisit.visit.skills.map(skillLabel).join(', ')} · {clock(selectedVisit.visit.window.start)}–{clock(selectedVisit.visit.window.end)} window</span>
        <span>{selectedStop ? `${selectedClinician.name} · ${clock(selectedStop.start)}–${clock(selectedStop.finish)} · ${selectedStop.travel_minutes} min travel${selectedStop.locked ? ' · Confirmed' : ''}` : unassigned?.explanation}</span>
      </div>}
      <div className="route-details">
        {routes.map(({ clinician, name, break_window: pause, stops, absent, color }) => (
          <details key={clinician.id} open={selection === `clinician:${clinician.id}` ? true : undefined}>
            <summary><span className="route-dot" style={{ background: color }} /><strong>{name}</strong><span>{absent ? `Called out at ${clock(scenario.checkpoint)}` : `${stops.length} ${stops.length === 1 ? 'visit' : 'visits'}`}</span></summary>
            {!absent && <p><Clock3 size={13} /> Shift {clock(clinician.availability.start)}–{clock(clinician.availability.end)} {pause && <><Coffee size={13} /> Break {clock(pause.start)}–{clock(pause.end)}</>}</p>}
            <ol>{stops.map((stop) => <li key={stop.visit_id}>
              <time>{clock(stop.start)}–{clock(stop.finish)}</time>
              <button type="button" onClick={() => select(`visit:${stop.visit_id}`)}>{visits.get(stop.visit_id).name}</button>
              <small>{stop.completed ? 'Completed' : stop.locked ? 'Confirmed' : `${stop.travel_minutes} min travel`}</small>
            </li>)}</ol>
          </details>
        ))}
      </div>
      {mode === 'callout' && <CalloutChanges result={outcome} names={visits} />}
      {plan.unassigned.length > 0 && <div className="shift-unassigned"><h4>Unassigned visits</h4><ul>{plan.unassigned.map((item) => (
        <li key={item.visit_id}><strong>{visits.get(item.visit_id).name}</strong><span>{item.explanation}</span></li>
      ))}</ul></div>}
    </article>
  );
}

function ShiftRoutes({ scenario, results }) {
  const [mode, setMode] = useState('callout');
  const [selection, setSelection] = useState(null);
  return (
    <section className="result-section" aria-labelledby="shift-routes">
      <div className="section-heading">
        <div><h2 id="shift-routes">Clinician routes</h2><p>Select a marker or expand a clinician’s schedule.</p></div>
        <div className="route-toggle" role="group" aria-label="Routes to display">
          <button type="button" aria-pressed={mode === 'normal'} onClick={() => setMode('normal')}>Normal staffing</button>
          <button type="button" aria-pressed={mode === 'callout'} onClick={() => setMode('callout')}>After callout</button>
        </div>
      </div>
      <div className="comparison-grid">{results.map((result) => (
        <RouteCard key={result.strategy} outcome={result} {...{ scenario, mode, selection }} select={(key) => setSelection((prev) => prev === key ? null : key)} />
      ))}</div>
      <div className="map-key"><MapLegend linkLabel="Route leg" /><span>Routes are colored by clinician.</span></div>
    </section>
  );
}

export function ShiftView() {
  const [id, setId] = useState('');
  const [attempt, setAttempt] = useState(0);
  const [run, setRun] = useState(0);
  const list = useRequest('/api/shifts', attempt);
  const active = list.data?.find((item) => item.id === id) ?? list.data?.[0];
  const { data, pending, error } = useRequest(active ? `/api/shifts/${encodeURIComponent(active.id)}/comparison` : null, run);
  const scenario = data?.scenario;
  const absent = scenario?.clinicians.find(({ clinician }) => clinician.id === scenario.callout_clinician);
  return (
    <>
      <ShiftHero scenario={scenario} />
      <section className="scenario-toolbar" aria-label="Shift planning controls">
        <div className="scenario-field"><label htmlFor="shift-case">Shift scenario</label><div className="select-wrap">
          <select id="shift-case" value={active?.id ?? ''} disabled={!list.data} onChange={(event) => setId(event.target.value)}>
            {!list.data && <option value="">Loading scenarios…</option>}
            {list.data?.map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}
          </select><ChevronDown size={16} aria-hidden="true" />
        </div></div>
        <div className="scenario-context"><p>{active?.description}</p>{absent && <span><UserMinus size={14} /> {absent.name} calls out at {clock(scenario.checkpoint)}</span>}</div>
        {list.error ? <button className="primary" type="button" onClick={() => setAttempt(attempt + 1)}>Retry scenarios</button> : (
          <button className="primary" type="button" disabled={!active || pending} onClick={() => setRun(run + 1)}><Play size={16} /> {pending ? 'Planning…' : 'Run comparison'}</button>
        )}
      </section>
      {(list.pending || pending) && <p className="message" role="status"><Activity size={16} /> Planning both staffing conditions…</p>}
      {(list.error || error) && <p className="message" role="alert">Unable to load shift results. Check that the local server is running and try again.</p>}
      {data && <><ShiftMetrics scenario={scenario} results={data.results} /><ShiftRoutes key={scenario.id} scenario={scenario} results={data.results} /></>}
    </>
  );
}
