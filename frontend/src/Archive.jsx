import React, { useState } from 'react';
import { Archive, BrainCircuit, ChartNoAxesCombined, Clock3, HeartPulse, Route, Users } from 'lucide-react';
import { count } from './format.js';
import { useRequest } from './useRequest.js';

export function ArchiveView() {
  const [attempt, setAttempt] = useState(0);
  const { data, error } = useRequest('/api/archive/ml', attempt);
  const ml = data?.results.find((result) => result.strategy === 'ML-guided');

  return (
    <>
      <section className="hero archive-hero" aria-labelledby="page-title">
        <div className="hero-content">
          <div className="hero-label"><Archive size={15} aria-hidden="true" /> Experiment archive</div>
          <h1 id="page-title">ML-guided dispatch</h1>
          <p>A decision tree learned to preserve scarce skills across the visit queue.</p>
        </div>
        {data && (
          <dl className="hero-stats">
            <div><dt><BrainCircuit size={15} aria-hidden="true" /> Training scenarios</dt><dd>{data.trainingScenarios}</dd></div>
            <div><dt><ChartNoAxesCombined size={15} aria-hidden="true" /> Held-out scenarios</dt><dd>{data.testScenarios}</dd></div>
          </dl>
        )}
      </section>
      {!data && !error && <p className="message" role="status">Loading archived results…</p>}
      {error && <div className="message" role="alert">Unable to load the archive. <button type="button" className="primary" onClick={() => setAttempt(attempt + 1)}>Retry</button></div>}
      {ml && (
        <>
          <section className="archive-section" aria-labelledby="archive-metrics">
            <div className="section-heading"><div><h2 id="archive-metrics">Archived performance</h2><p>Recorded on the held-out synthetic benchmark.</p></div></div>
            <dl className="archive-metrics">
              <div><dt><Users size={17} aria-hidden="true" /> Visits covered</dt><dd>{count(ml.covered)} <small>/ {count(data.totalVisits)}</small></dd></div>
              <div><dt><HeartPulse size={17} aria-hidden="true" /> High priority</dt><dd>{count(ml.highPriorityCovered)} <small>/ {count(data.highPriorityVisits)}</small></dd></div>
              <div><dt><Route size={17} aria-hidden="true" /> Estimated travel</dt><dd>{count(ml.travelMinutes)} <small>min</small></dd></div>
              <div><dt><Clock3 size={17} aria-hidden="true" /> Median runtime</dt><dd>{ml.medianMs.toFixed(3)} <small>ms</small></dd></div>
            </dl>
          </section>
          <section className="archive-section" aria-labelledby="benchmark-title">
            <div className="section-heading"><div><h2 id="benchmark-title">Single-visit benchmark</h2><p>{data.winsAgainstGreedy} wins, {data.tiesAgainstGreedy} ties, and {data.lossesAgainstGreedy} losses for ML against Greedy.</p></div><a className="secondary-button" href="#comparison">Open single-visit comparison</a></div>
            <div className="data-table" tabIndex={0} role="region" aria-label="Archived benchmark comparison">
              <table>
                <thead><tr><th scope="col">Strategy</th><th scope="col">Visits covered</th><th scope="col">High priority</th><th scope="col">Est. travel (min)</th><th scope="col">Median runtime (ms)</th></tr></thead>
                <tbody>{data.results.map((result) => (
                  <tr key={result.strategy} className={result === ml ? 'selected-row' : undefined}>
                    <th scope="row">{result.strategy}</th><td>{count(result.covered)}</td><td>{count(result.highPriorityCovered)}</td><td>{count(result.travelMinutes)}</td><td>{result.medianMs.toFixed(3)}</td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
          </section>
          <section className="archive-section" aria-labelledby="sensitivity-title">
            <div className="section-heading">
              <div><h2 id="sensitivity-title">Workload sensitivity</h2><p>Visit coverage across 600 additional synthetic scenarios.</p></div>
            </div>
            <div className="data-table" tabIndex={0} role="region" aria-label="Coverage by synthetic workload">
              <table>
                <thead><tr><th scope="col">Workload</th><th scope="col">Scenarios</th><th scope="col">Greedy</th><th scope="col">Batch</th><th scope="col">ML-guided</th></tr></thead>
                <tbody>{data.audit.map((row) => (
                  <tr key={row.workload}>
                    <th scope="row">{row.workload}</th><td>{count(row.cases)}</td>
                    {[row.greedy, row.batch, row.ml].map((covered, index) => <td key={index}>{count(covered)} / {count(row.totalVisits)}</td>)}
                  </tr>
                ))}</tbody>
              </table>
            </div>
            <p className="archive-note">ML improved coverage in the scarce-skills benchmark, while Batch achieved higher overall coverage, lower travel, and faster allocation on the same inputs.</p>
          </section>
        </>
      )}
    </>
  );
}
