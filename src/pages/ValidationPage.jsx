import { useCallback, useEffect, useState } from "react";
import { api, getErrorMessage, getItems } from "../api/client";
import Icon from "../../components/Icon";
import { EmptyState, ErrorState, formatDate, LoadingState, PageHeading, Panel, StatusBadge } from "../../components/UI";

function TestResult({ result }) {
  const status = typeof result === "string" ? result : result?.status;
  return <div className="test-result"><StatusBadge status={status} />{result?.duration && <span>{result.duration}</span>}</div>;
}

export default function ValidationPage() {
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setResults(getItems(await api.getValidations()));
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const passed = results.filter((result) => ["passed", "success"].includes(String(result.status).toLowerCase())).length;
  const failed = results.filter((result) => ["failed", "error"].includes(String(result.status).toLowerCase())).length;

  return (
    <>
      <PageHeading eyebrow="QUALITY GATES" title="Validation" description="Review NOP and oracle test results for generated tasks." />
      {loading ? <LoadingState label="Loading validation results…" /> : error ? <ErrorState message={error} onRetry={load} /> : (
        <>
          <div className="validation-summary">
            <div className="validation-summary-card"><span className="summary-icon summary-total"><Icon name="check" size={18} /></span><span className="metric-label">VALIDATION RUNS</span><strong>{results.length}</strong><small>Available results</small></div>
            <div className="validation-summary-card"><span className="summary-icon summary-passed"><Icon name="check" size={18} /></span><span className="metric-label">PASSED</span><strong>{passed}</strong><small>Successful runs</small></div>
            <div className="validation-summary-card"><span className="summary-icon summary-failed"><Icon name="close" size={18} /></span><span className="metric-label">FAILED</span><strong>{failed}</strong><small>Runs needing review</small></div>
          </div>
          <Panel title="Validation runs" subtitle="Test outcomes and execution logs" className="validation-panel">
            {results.length ? (
              <div className="validation-list">
                {results.map((result, index) => {
                  const nop = result.nopResult || result.tests?.nop || result.nop;
                  const oracle = result.oracleResult || result.tests?.oracle || result.oracle;
                  const logs = result.executionLogs || result.logs || result.log;
                  return (
                    <article className="validation-row" key={result.id || index}>
                      <div className="validation-run-head">
                        <div className="validation-task-id"><span className="validation-task-icon"><Icon name="task" size={17} /></span><div><strong>{result.taskTitle || result.task?.title || `Task ${result.taskId || "validation"}`}</strong><small>{result.repositoryName || result.repository?.name || "Repository"} <span>·</span> {formatDate(result.createdAt || result.startedAt)}</small></div></div>
                        <StatusBadge status={result.status} />
                      </div>
                      <div className="validation-test-grid">
                        <div className="validation-test"><span>NOP TESTS</span><TestResult result={nop} /></div>
                        <div className="validation-test"><span>ORACLE TESTS</span><TestResult result={oracle} /></div>
                      </div>
                      {logs && <details className="execution-logs"><summary><Icon name="report" size={15} />View execution logs</summary><pre>{Array.isArray(logs) ? logs.join("\n") : typeof logs === "object" ? JSON.stringify(logs, null, 2) : logs}</pre></details>}
                    </article>
                  );
                })}
              </div>
            ) : <EmptyState title="No validation results yet" description="Test runs will appear here after the backend validates generated tasks." />}
          </Panel>
        </>
      )}
    </>
  );
}
