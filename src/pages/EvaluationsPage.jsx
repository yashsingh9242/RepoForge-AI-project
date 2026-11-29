import { useCallback, useEffect, useState } from "react";
import { Bar } from "react-chartjs-2";
import { BarElement, CategoryScale, Chart as ChartJS, LinearScale, Tooltip } from "chart.js";
import { api, getErrorMessage, getItems } from "../api/client";
import Icon from "../../components/Icon";
import { Button, EmptyState, ErrorState, formatDate, LoadingState, PageHeading, Panel, StatusBadge } from "../../components/UI";

ChartJS.register(BarElement, CategoryScale, LinearScale, Tooltip);

const models = ["GPT-4o", "Claude 3.5 Sonnet", "Gemini 2.0 Flash", "Llama 3.2 Vision"];

export default function EvaluationsPage() {
  const [datasets, setDatasets] = useState([]);
  const [evaluations, setEvaluations] = useState([]);
  const [datasetId, setDatasetId] = useState("");
  const [model, setModel] = useState(models[0]);
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [currentRun, setCurrentRun] = useState(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [datasetResult, evaluationResult] = await Promise.all([api.getDatasets(), api.getEvaluations()]);
      const datasetItems = getItems(datasetResult);
      setDatasets(datasetItems);
      setDatasetId((current) => current || String(datasetItems[0]?.id || ""));
      setEvaluations(getItems(evaluationResult));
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

  return (
    <>
      <PageHeading eyebrow="MODEL BENCHMARKS" title="Model evaluation" description="Run consistent visual task collections against AI models and compare performance." />
      {error && <ErrorState message={error} onRetry={!evaluations.length ? load : undefined} />}
      {loading ? <LoadingState label="Loading datasets and evaluations…" /> : (
        <>
          <Panel title="Start an evaluation" subtitle="Choose a vision model and the dataset to benchmark" className="evaluation-start-panel">
            <form className="evaluation-form" onSubmit={start}>
              <label><span className="field-label">AI MODEL</span><select className="select-control" value={model} onChange={(event) => setModel(event.target.value)}>{models.map((item) => <option key={item}>{item}</option>)}</select></label>
              <label><span className="field-label">DATASET</span><select className="select-control" value={datasetId} onChange={(event) => setDatasetId(event.target.value)} disabled={!datasets.length}>{datasets.map((item) => <option key={item.id} value={item.id}>{item.name} · {item.taskCount ?? 0} tasks</option>)}</select></label>
              <Button type="submit" disabled={starting || !datasets.length}>{starting ? <><span className="spinner spinner-small" /> Evaluating…</> : <><Icon name="play" size={15} /> Start evaluation</>}</Button>
            </form>
            {notice && <p className="success-message" role="status"><Icon name="check" size={15} />{notice}</p>}
            {(starting || currentRun) && <div className="progress-card evaluation-progress-card" role="status">
              <div className="progress-heading">
                <span>{starting && <span className="spinner spinner-small" />}{starting ? "Submitting evaluation" : `${currentRun.model} evaluation`}</span>
                <StatusBadge status={starting ? "running" : currentRun.status} />
              </div>
              <div className={`progress-track ${starting || ["running", "pending", "in_progress"].includes(String(currentRun?.status).toLowerCase()) ? "progress-track-indeterminate" : ""}`}>
                <span style={{ width: `${currentRun?.progress ?? (["completed", "complete", "success"].includes(String(currentRun?.status).toLowerCase()) ? 100 : 0)}%` }} />
              </div>
              <p>{starting ? "Waiting for the evaluation service to respond…" : currentRun.message || `${currentRun.correct ?? 0} of ${currentRun.total ?? 0} answers correct.`}</p>
            </div>}
            {!datasets.length && <p className="field-hint">Add a dataset before starting an evaluation.</p>}
            <p className="field-hint">Demo evaluations use sample scores. Actual model inference is performed by your backend.</p>
          </Panel>
          <div className="evaluation-results-layout">
            <Panel title="Model comparison" subtitle="Accuracy across recent evaluation runs" className="chart-panel">
              {evaluations.length ? (
                <div className="chart-wrap chart-wrap-tall">
                  <Bar
                    data={{
                      labels: evaluations.slice(0, 7).map((item) => `${item.model} · ${item.datasetName || "Dataset"}`),
                      datasets: [{ data: evaluations.slice(0, 7).map((item) => item.accuracy), backgroundColor: evaluations.slice(0, 7).map((_, index) => ["#7168dc", "#928be7", "#2eaa7e", "#efb353"][index % 4]), borderRadius: 5, maxBarThickness: 30 }],
                    }}
                    options={{ responsive: true, maintainAspectRatio: false, indexAxis: "y", plugins: { legend: { display: false }, tooltip: { callbacks: { label: (context) => `${context.raw}% accuracy` } } }, scales: { x: { min: 0, max: 100, grid: { color: "#edf0f5" }, ticks: { callback: (value) => `${value}%`, color: "#8a93a5" } }, y: { grid: { display: false }, ticks: { color: "#626b7d", font: { size: 10 } } } } }}
                  />
                </div>
              ) : <EmptyState title="No evaluation results" description="Start an evaluation to see model performance." />}
            </Panel>
            <Panel title="Recent runs" subtitle={`${evaluations.length} total evaluations`} className="evaluation-history-panel">
              {evaluations.length ? (
                <div className="evaluation-history">
                  {evaluations.slice(0, 6).map((item) => (
                    <div className="evaluation-history-row" key={item.id}>
                      <span className="evaluation-model-icon"><Icon name="sparkles" size={16} /></span>
                      <div><strong>{item.model}</strong><span>{item.datasetName || "Dataset"} · {formatDate(item.createdAt)}</span></div>
                      <div className="evaluation-score"><strong>{item.accuracy}%</strong><StatusBadge status={item.status} /></div>
                    </div>
                  ))}
                </div>
              ) : <EmptyState title="No evaluations yet" description="Your benchmark runs will appear here." />}
            </Panel>
          </div>
        </>
      )}
    </>
  );
}
