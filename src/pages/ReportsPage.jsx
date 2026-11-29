import { useCallback, useEffect, useMemo, useState } from "react";
import { Bar, Doughnut } from "react-chartjs-2";
import { ArcElement, BarElement, CategoryScale, Chart as ChartJS, LinearScale, Tooltip } from "chart.js";
import { api, getErrorMessage, getItems } from "../api/client";
import Icon from "../../components/Icon";
import { Button, EmptyState, ErrorState, formatDate, LoadingState, PageHeading, Panel, StatusBadge } from "../../components/UI";

ChartJS.register(ArcElement, BarElement, CategoryScale, LinearScale, Tooltip);

function saveBlob(response, report) {
  const disposition = response.headers?.["content-disposition"];
  const match = disposition?.match(/filename="?([^";]+)"?/i);
  const name = match?.[1] || `${report.name || "visual-task-report"}.csv`;
  const url = URL.createObjectURL(response.data);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = name;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export default function ReportsPage() {
  const [results, setResults] = useState([]);
  const [reports, setReports] = useState([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [downloading, setDownloading] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [resultResponse, reportResponse] = await Promise.all([api.getResults(), api.getReports()]);
      setResults(getItems(resultResponse));
      setReports(getItems(reportResponse));
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const total = results.reduce((sum, item) => sum + (Number(item.total) || 0), 0);
  const correct = results.reduce((sum, item) => sum + (Number(item.correct) || 0), 0);
  const incorrect = results.reduce((sum, item) => sum + (Number(item.incorrect) || 0), 0);
  const accuracy = total ? Math.round((correct / total) * 1000) / 10 : 0;
  const filtered = useMemo(() => results.filter((item) =>
    `${item.model || ""} ${item.datasetName || ""} ${item.taskType || ""} ${item.sampleQuestion || ""}`.toLowerCase().includes(search.toLowerCase()),
  ), [results, search]);
  const categoryMap = results.reduce((map, item) => {
    const type = item.taskType || "Other";
    const group = map[type] || { correct: 0, total: 0 };
    group.correct += Number(item.correct) || 0;
    group.total += Number(item.total) || 0;
    map[type] = group;
    return map;
  }, {});
  const categoryEntries = Object.entries(categoryMap);

  const download = async (report) => {
    setDownloading(String(report.id));
    setError("");
    try {
      saveBlob(await api.downloadReport(report.id), report);
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setDownloading("");
    }
  };

  const exportLatest = () => {
    if (reports[0]) download(reports[0]);
    else setError("There are no reports available to export yet.");
  };

  return (
    <>
      <PageHeading eyebrow="PERFORMANCE INSIGHTS" title="Results & analytics" description="Understand model accuracy, compare visual reasoning, and export benchmark reports." action={<Button variant="secondary" onClick={exportLatest} disabled={!reports.length || Boolean(downloading)}><Icon name="download" size={16} /> Export report</Button>} />
      {error && <ErrorState message={error} onRetry={!results.length ? load : undefined} />}
      {loading ? <LoadingState label="Loading evaluation analytics…" /> : (
        <>
          <div className="analytics-metrics">
            <div className="analytics-metric-card"><span className="analytics-metric-icon analytics-purple"><Icon name="chart" size={18} /></span><span className="metric-label">OVERALL ACCURACY</span><strong>{accuracy}%</strong><small>Across {results.length} evaluation runs</small></div>
            <div className="analytics-metric-card"><span className="analytics-metric-icon analytics-green"><Icon name="check" size={18} /></span><span className="metric-label">CORRECT ANSWERS</span><strong>{correct}</strong><small>Verified against reference answers</small></div>
            <div className="analytics-metric-card"><span className="analytics-metric-icon analytics-red"><Icon name="close" size={18} /></span><span className="metric-label">INCORRECT ANSWERS</span><strong>{incorrect}</strong><small>Opportunities to improve</small></div>
            <div className="analytics-metric-card"><span className="analytics-metric-icon analytics-blue"><Icon name="sparkles" size={18} /></span><span className="metric-label">MODELS COMPARED</span><strong>{new Set(results.map((item) => item.model)).size}</strong><small>Across {new Set(results.map((item) => item.datasetName)).size} datasets</small></div>
          </div>
          <div className="analytics-chart-grid">
            <Panel title="Model comparison" subtitle="Accuracy by model and evaluation dataset" className="chart-panel">
              {results.length ? <div className="chart-wrap chart-wrap-tall"><Bar
                data={{ labels: results.slice(0, 7).map((item) => `${item.model} · ${item.datasetName}`), datasets: [{ data: results.slice(0, 7).map((item) => item.accuracy), backgroundColor: "#8279e5", borderRadius: 5, maxBarThickness: 28 }] }}
                options={{ responsive: true, maintainAspectRatio: false, indexAxis: "y", plugins: { legend: { display: false }, tooltip: { callbacks: { label: (context) => `${context.raw}% accuracy` } } }, scales: { x: { min: 0, max: 100, grid: { color: "#edf0f5" }, ticks: { callback: (value) => `${value}%`, color: "#8a93a5" } }, y: { grid: { display: false }, ticks: { color: "#626b7d", font: { size: 10 } } } } }}
              /></div> : <EmptyState title="No comparison data" description="Complete an evaluation to compare model results." />}
            </Panel>
            <Panel title="Answer outcomes" subtitle="Correct answers compared with incorrect" className="chart-panel">
              {total ? <div className="outcome-chart-layout"><div className="outcome-chart"><Doughnut data={{ labels: ["Correct", "Incorrect"], datasets: [{ data: [correct, incorrect], backgroundColor: ["#27a77b", "#f06b70"], borderWidth: 0, hoverOffset: 4 }] }} options={{ responsive: true, maintainAspectRatio: false, cutout: "76%", plugins: { legend: { display: false } } }} /><div className="doughnut-center"><strong>{accuracy}%</strong><span>accuracy</span></div></div><div className="chart-legend"><span><i className="legend-green" />Correct<strong>{correct}</strong></span><span><i className="legend-red" />Incorrect<strong>{incorrect}</strong></span></div></div> : <EmptyState title="No answers to analyze" description="Answer metrics appear after a model evaluation." />}
            </Panel>
          </div>
          <Panel title="Task-category performance" subtitle="Accuracy by visual question type" className="category-performance-panel">
            {categoryEntries.length ? <div className="category-performance-grid">{categoryEntries.map(([type, value]) => <div className="category-performance" key={type}><div><strong>{type}</strong><span>{value.total} answers</span></div><strong>{value.total ? Math.round(value.correct / value.total * 100) : 0}%</strong><div className="progress-track"><span style={{ width: `${value.total ? value.correct / value.total * 100 : 0}%` }} /></div></div>)}</div> : <EmptyState title="No category data" description="Category metrics will appear with evaluation results." />}
          </Panel>
          <Panel
            title="Evaluation history"
            subtitle={`${filtered.length} result${filtered.length === 1 ? "" : "s"} · ${reports.length} downloadable reports`}
            action={<label className="search-field"><Icon name="search" size={16} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Filter results" aria-label="Filter evaluation results" /></label>}
            className="results-table-panel"
          >
            {filtered.length ? <div className="results-table-wrap"><table className="data-table results-table">
              <thead><tr><th>MODEL / DATASET</th><th>TASK CATEGORY</th><th>SAMPLE QUESTION</th><th>ACCURACY</th><th>ANSWERS</th><th>DATE</th><th>STATUS</th></tr></thead>
              <tbody>{filtered.map((item) => <tr key={item.id}>
                <td><div className="result-model-cell"><span className="evaluation-model-icon"><Icon name="sparkles" size={15} /></span><span><strong>{item.model}</strong><small>{item.datasetName}</small></span></div></td>
                <td><span className="task-type-tag">{item.taskType}</span></td>
                <td className="result-question" title={item.sampleQuestion}>{item.sampleQuestion}</td>
                <td><strong className="result-accuracy">{item.accuracy}%</strong></td>
                <td>{item.correct}/{item.total} correct</td>
                <td>{formatDate(item.createdAt)}</td>
                <td><StatusBadge status={item.status} /></td>
              </tr>)}</tbody>
            </table></div> : <EmptyState title={results.length ? "No results match" : "No evaluation history yet"} description={results.length ? "Try a different search term." : "Run a model evaluation to build your analytics history."} />}
          </Panel>
          {reports.length > 0 && <Panel title="Available reports" subtitle="Download results for sharing with your team" className="available-reports-panel"><div className="available-report-list">{reports.map((report) => <div className="available-report" key={report.id}><span className="report-icon"><Icon name="report" size={16} /></span><div><strong>{report.name}</strong><small>{report.type} · {formatDate(report.createdAt)}</small></div><StatusBadge status={report.status} /><Button variant="secondary" className="button-small" onClick={() => download(report)} disabled={downloading === String(report.id)}><Icon name="download" size={14} />{downloading === String(report.id) ? "Preparing…" : "Download"}</Button></div>)}</div></Panel>}
        </>
      )}
    </>
  );
}
