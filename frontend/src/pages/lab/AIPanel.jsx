import { Badge } from "../../ui";

// FR-4.2 confidence, FR-4.3 flags, FR-4.4 label. Shown wherever AI output appears.
export default function AIPanel({ ai }) {
  const probs = Object.entries(ai.probabilities || {}).sort((a, b) => b[1] - a[1]).slice(0, 4);
  const level = ai.confidence >= 80 ? "high" : ai.confidence >= 60 ? "mid" : "low";
  return (
    <div className="ai">
      <div className="ai-head">
        <span className="ai-label" title="Suggested by a machine-learning model. A Lab Manager decides.">{ai.label}</span>
        <Badge>{ai.decision}</Badge>
      </div>
      <p className="ai-mineral">{ai.suggested_mineral}</p>
      <div className={`meter ${level}`} role="meter" aria-valuenow={ai.confidence} aria-valuemin={0} aria-valuemax={100}
           aria-label="Confidence">
        <span style={{ width: `${ai.confidence}%` }} />
      </div>
      <p className="muted">Confidence {ai.confidence.toFixed(1)}%</p>
      {probs.length > 1 && (
        <details><summary>Other candidates</summary>
          <ul className="plain">{probs.slice(1).map(([m, p]) => <li key={m}>{m}: {p}%</li>)}</ul>
        </details>
      )}
      {ai.anomalies?.length > 0 ? (
        <ul className="flags">
          {ai.anomalies.map((a, i) => <li key={i} className={a.severity}><b>{a.code.replaceAll("_", " ").toLowerCase()}</b>: {a.message}</li>)}
        </ul>
      ) : <p className="muted">No unusual patterns flagged.</p>}
      {ai.final_mineral && <p>Manager's final classification: <b>{ai.final_mineral}</b></p>}
      <p className="hint">Model {ai.model_version}. AI suggestions never approve a sample; a Lab Manager accepts or overrides them.</p>
    </div>
  );
}
