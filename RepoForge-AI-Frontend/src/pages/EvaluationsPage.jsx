import { useCallback, useEffect, useState } from "react";
import { Bar } from "react-chartjs-2";
import { BarElement, CategoryScale, Chart as ChartJS, LinearScale, Tooltip } from "chart.js";
import { api, getErrorMessage, getItems, isDemoMode } from "../api/client";
import Icon from "../../components/Icon";
import { Button, EmptyState, ErrorState, formatDate, LoadingState, Modal, PageHeading, Panel, StatusBadge } from "../../components/UI";

ChartJS.register(BarElement, CategoryScale, LinearScale, Tooltip);

const models = ["GPT-4o", "Claude 3.5 Sonnet", "Gemini 2.0 Flash", "Llama 3.2 Vision"];

export default function EvaluationsPage() {
  const [datasets, setDatasets] = useState([]);
  const [evaluations, setEvaluations] = useState([]);
  const [modelStatus, setModelStatus] = useState({});
  const [datasetId, setDatasetId] = useState("");
  const [model, setModel] = useState(models[0]);
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [currentRun, setCurrentRun] = useState(null);
  const [selectedRun, setSelectedRun] = useState(null);
  const [runDetailLoading, setRunDetailLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [datasetResult, evaluationResult, healthResult] = await Promise.all([
        api.getDatasets(),
        api.getEvaluations(),
        api.getHealth().catch(() => null),
      ]);
      const datasetItems = getItems(datasetResult);
      setDatasets(datasetItems);
      setDatasetId((current) => current || String(datasetItems[0]?.id || ""));
      setEvaluations(getItems(evaluationResult));
      if (healthResult?.models) setModelStatus(healthResult.models);
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const start = async (event) => {
    event.preventDefault();
    if (!datasetId) {
      setError("Choose a dataset to evaluate.");
      return;
    }
    setStarting(true);
    setError("");
    setNotice("");
    setCurrentRun({ model, status: "running" });
    try {
      const result = await api.createEvaluation({ model, datasetId });
      setEvaluations((current) => [result, ...current]);
      setCurrentRun(result);
      setNotice(
        ["completed", "complete", "success"].includes(String(result.status).toLowerCase())
          ? `${result.model} evaluation completed at ${result.accuracy}% accuracy.`
          : `${result.model} evaluation status: ${result.status || "submitted"}.`,
      );
    } catch (requestError) {
      setCurrentRun({ model, status: "failed" });
      setError(getErrorMessage(requestError));
    } finally {
      setStarting(false);
    }
  };

  const openRunDetail = async (item) => {
    setSelectedRun(item);
    setRunDetailLoading(true);
    try {
      const detail = await api.getEvaluation(item.id);
      setSelectedRun(detail);
    } catch {
      // Fall back to summary item if detail lookup fails
    } finally {
      setRunDetailLoading(false);
    }
  };

  return (
    <>
      <PageHeading
        eyebrow="Model Benchmarks"
        title="Model evaluation"
        description="Benchmark vision models against deterministic task collections and inspect per-question answers."
      />
      {error && <ErrorState message={error} onRetry={!evaluations.length ? load : undefined} />}
      {loading ? <LoadingState label="Loading datasets and evaluations…" /> : (
        <>
          <Panel title="Start an evaluation" subtitle="Choose a vision model and target dataset" className="evaluation-start-panel">
            <form className="evaluation-form" onSubmit={start}>
              <label>
                <span className="field-label">AI Model</span>
                <select className="select-control" value={model} onChange={(event) => setModel(event.target.value)}>
                  {models.map((item) => {
                    const live = modelStatus[item];
                    const suffix = isDemoMode ? "" : live ? " (API key ready)" : " (offline pixel baseline)";
                    return <option key={item} value={item}>{item}{suffix}</option>;
                  })}
                </select>
              </label>
              <label>
                <span className="field-label">Dataset</span>
                <select className="select-control" value={datasetId} onChange={(event) => setDatasetId(event.target.value)} disabled={!datasets.length}>
                  {datasets.map((item) => (
                    <option key={item.id} value={item.id}>{item.name} · {item.taskCount ?? 0} tasks</option>
                  ))}
                </select>
              </label>
              <Button type="submit" disabled={starting || !datasets.length}>
                {starting ? <><span className="spinner spinner-small" /> Evaluating…</> : <><Icon name="play" size={14} /> Start evaluation</>}
              </Button>
            </form>

            {!isDemoMode && (
              <div className="model-readiness-row" aria-label="Configured model providers">
                {models.map((item) => {
                  const ready = Boolean(modelStatus[item]);
                  return (
                    <button
                      key={item}
                      type="button"
                      className={`model-chip ${model === item ? "model-chip-selected" : ""}`}
                      onClick={() => setModel(item)}
                    >
                      <span className={`model-chip-dot ${ready ? "dot-ready" : "dot-baseline"}`} />
                      <span>{item}</span>
                      <small>{ready ? "API" : "CV baseline"}</small>
                    </button>
                  );
                })}
              </div>
            )}

            {notice && <p className="success-message" role="status"><Icon name="check" size={15} />{notice}</p>}
            {(starting || currentRun) && (
              <div className="progress-card evaluation-progress-card" role="status">
                <div className="progress-heading">
                  <span>{starting && <span className="spinner spinner-small" />}{starting ? "Submitting evaluation" : `${currentRun.model} evaluation`}</span>
                  <StatusBadge status={starting ? "running" : currentRun.status} />
                </div>
                <div className={`progress-track ${starting || ["running", "pending", "in_progress"].includes(String(currentRun?.status).toLowerCase()) ? "progress-track-indeterminate" : ""}`}>
                  <span style={{ width: `${currentRun?.progress ?? (["completed", "complete", "success"].includes(String(currentRun?.status).toLowerCase()) ? 100 : 0)}%` }} />
                </div>
                <p>
                  {starting
                    ? "Waiting for the evaluation service to respond…"
                    : currentRun.note || currentRun.message || `${currentRun.correct ?? 0} of ${currentRun.total ?? 0} answers correct.`}
                </p>
              </div>
            )}
            {!datasets.length && <p className="field-hint">Add a dataset before starting an evaluation.</p>}
            <p className="field-hint">
              {isDemoMode
                ? "Demo evaluations use sample scores. Connect the backend for live model or pixel-baseline inference."
                : "Models without an API key automatically run against the built-in pixel-analysis baseline."}
            </p>
          </Panel>

          <div className="evaluation-results-layout">
            <Panel title="Model comparison" subtitle="Accuracy across recent evaluation runs" className="chart-panel">
              {evaluations.length ? (
                <div className="chart-wrap chart-wrap-tall">
                  <Bar
                    data={{
                      labels: evaluations.slice(0, 7).map((item) => `${item.model} · ${item.datasetName || "Dataset"}`),
                      datasets: [{
                        data: evaluations.slice(0, 7).map((item) => item.accuracy),
                        backgroundColor: evaluations.slice(0, 7).map((_, index) => ["#4f46e5", "#059669", "#2563eb", "#d97706"][index % 4]),
                        borderRadius: 6,
                        maxBarThickness: 28,
                      }],
                    }}
                    options={{
                      responsive: true,
                      maintainAspectRatio: false,
                      indexAxis: "y",
                      plugins: {
                        legend: { display: false },
                        tooltip: { backgroundColor: "#0f172a", callbacks: { label: (context) => `${context.raw}% accuracy` } },
                      },
                      scales: {
                        x: { min: 0, max: 100, grid: { color: "#f1f5f9" }, ticks: { callback: (value) => `${value}%`, color: "#64748b" } },
                        y: { grid: { display: false }, ticks: { color: "#334155", font: { size: 11 } } },
                      },
                    }}
                  />
                </div>
              ) : <EmptyState title="No evaluation results" description="Start an evaluation to see model performance." />}
            </Panel>

            <Panel title="Recent runs" subtitle={`${evaluations.length} total — click any run for answer breakdown`} className="evaluation-history-panel">
              {evaluations.length ? (
                <div className="evaluation-history">
                  {evaluations.slice(0, 6).map((item) => (
                    <button type="button" className="evaluation-history-row" key={item.id} onClick={() => openRunDetail(item)}>
                      <span className="evaluation-model-icon"><Icon name="sparkles" size={15} /></span>
                      <div>
                        <strong>{item.model}</strong>
                        <span>{item.datasetName || "Dataset"} · {formatDate(item.createdAt)}</span>
                      </div>
                      <div className="evaluation-score">
                        <strong>{item.accuracy}%</strong>
                        <StatusBadge status={item.status} />
                      </div>
                    </button>
                  ))}
                </div>
              ) : <EmptyState title="No evaluations yet" description="Your benchmark runs will appear here." />}
            </Panel>
          </div>
        </>
      )}

      <Modal
        open={Boolean(selectedRun)}
        onClose={() => setSelectedRun(null)}
        title={selectedRun ? `${selectedRun.model} — ${selectedRun.datasetName || "Dataset"}` : "Evaluation details"}
        subtitle={selectedRun ? `${selectedRun.accuracy ?? 0}% accuracy (${selectedRun.correct ?? 0}/${selectedRun.total ?? 0}) · ${selectedRun.engine || "benchmark"}` : ""}
        wide
      >
        {runDetailLoading ? (
          <LoadingState label="Loading per-question breakdown…" />
        ) : selectedRun?.answers?.length ? (
          <div className="eval-answer-list">
            {selectedRun.answers.map((ans, idx) => (
              <div className="eval-answer-row" key={ans.taskId || idx}>
                <div className="eval-answer-head">
                  <span className="task-type-tag">{ans.taskType || "Task"}</span>
                  <StatusBadge status={ans.isCorrect ? "passed" : "failed"} />
                </div>
                <strong>{ans.question}</strong>
                <div className="eval-answer-compare">
                  <span>Expected: <code>{ans.expected}</code></span>
                  <span>Model answer: <code>{ans.given}</code></span>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState
            title="Summary only"
            description={selectedRun?.note || "Per-question breakdown is available when connected to the FastAPI backend."}
          />
        )}
      </Modal>
    </>
  );
}
