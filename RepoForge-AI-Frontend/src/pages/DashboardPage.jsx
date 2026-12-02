import { useCallback, useEffect, useState } from "react";
import { Bar, Line } from "react-chartjs-2";
import {
  BarElement, CategoryScale, Chart as ChartJS, Filler, LinearScale, LineElement, PointElement, Tooltip,
} from "chart.js";
import { Link } from "react-router-dom";
import { api, getErrorMessage } from "../api/client";
import Icon from "../../components/Icon";
import { EmptyState, ErrorState, formatDate, LoadingState, PageHeading, Panel } from "../../components/UI";

ChartJS.register(BarElement, CategoryScale, Filler, LinearScale, LineElement, PointElement, Tooltip);

const chartOptions = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: {
    legend: { display: false },
    tooltip: { backgroundColor: "#0f172a", titleColor: "#f8fafc", bodyColor: "#e2e8f0", padding: 10, cornerRadius: 8 },
  },
  scales: {
    x: { grid: { display: false }, border: { display: false }, ticks: { color: "#64748b", font: { size: 11 } } },
    y: { beginAtZero: true, border: { display: false }, grid: { color: "#f1f5f9" }, ticks: { color: "#64748b", font: { size: 11 }, precision: 0 } },
  },
};

const metrics = [
  { key: "totalImages", title: "Generated images", icon: "image", tone: "blue", note: "Synthetic visual assets" },
  { key: "totalTasks", title: "Visual tasks", icon: "task", tone: "violet", note: "Verifiable reference answers" },
  { key: "totalDatasets", title: "Datasets", icon: "dataset", tone: "green", note: "Curated image collections" },
  { key: "modelsEvaluated", title: "Models evaluated", icon: "sparkles", tone: "amber", note: "Benchmarked vision models" },
];

const pipelineStages = [
  { step: "01", title: "Image Studio", note: "Synthesize scenes", to: "/images", icon: "image" },
  { step: "02", title: "Task Builder", note: "Create VQA ground truth", to: "/tasks", icon: "task" },
  { step: "03", title: "Datasets", note: "Inspect collections", to: "/datasets", icon: "dataset" },
  { step: "04", title: "Evaluations", note: "Benchmark models", to: "/evaluations", icon: "sparkles" },
  { step: "05", title: "Analytics", note: "Export CSV reports", to: "/results", icon: "chart" },
];

export default function DashboardPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setData(await api.getDashboard());
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const hasCategoryData = Boolean(data?.categoryPerformance?.length);

  return (
    <>
      <PageHeading
        eyebrow="Overview"
        title="Visual Task Factory"
        description="Generate deterministic visual benchmarks and measure how multimodal models perform."
        action={
          <>
            <button type="button" className="button button-secondary" onClick={load} disabled={loading}>
              Refresh
            </button>
            <Link className="button button-primary" to="/images">
              <Icon name="plus" size={16} /> Generate images
            </Link>
          </>
        }
      />
      {loading ? <LoadingState label="Loading workspace overview…" /> : error ? <ErrorState message={error} onRetry={load} /> : (
        <>
          <div className="metric-grid">
            {metrics.map((metric) => (
              <div className={`metric-card metric-card-${metric.tone}`} key={metric.key}>
                <div className="metric-card-top">
                  <span className="metric-label">{metric.title}</span>
                  <div className={`metric-icon metric-${metric.tone}`}><Icon name={metric.icon} size={16} /></div>
                </div>
                <div className="metric-value">{data?.metrics?.[metric.key] ?? "—"}</div>
                <span className="metric-note">{metric.note}</span>
              </div>
            ))}
          </div>

          <div className="pipeline-strip" aria-label="Benchmark workflow stages">
            {pipelineStages.map((stage) => (
              <Link key={stage.to} to={stage.to} className="pipeline-step">
                <span className="pipeline-step-num">{stage.step}</span>
                <div className="pipeline-step-copy">
                  <strong>{stage.title}</strong>
                  <small>{stage.note}</small>
                </div>
                <Icon name={stage.icon} size={15} className="pipeline-step-icon" />
              </Link>
            ))}
          </div>

          <div className="dashboard-insight">
            <span className="insight-icon"><Icon name="chart" size={18} /></span>
            <div>
              <strong>{data?.accuracy ?? 0}% average model accuracy</strong>
              <span>
                {data?.metrics?.modelsEvaluated
                  ? "Aggregated across all completed visual benchmark runs"
                  : "Run your first evaluation to populate live model accuracy metrics"}
              </span>
            </div>
            <Link to={data?.metrics?.modelsEvaluated ? "/results" : "/evaluations"} className="text-link">
              {data?.metrics?.modelsEvaluated ? "View analytics" : "Run evaluation"} <Icon name="arrow" size={14} />
            </Link>
          </div>

          <div className="dashboard-charts">
            <Panel title="Factory throughput" subtitle="Images and tasks created over the last 6 days" className="chart-panel">
              <div className="chart-wrap">
                <Line
                  data={{
                    labels: data?.generationTrend?.map((point) => point.label) || [],
                    datasets: [
                      {
                        label: "Images",
                        data: data?.generationTrend?.map((point) => point.images) || [],
                        borderColor: "#4f46e5",
                        backgroundColor: "rgba(79, 70, 229, 0.1)",
                        fill: true,
                        tension: 0.35,
                        pointRadius: 3.5,
                        borderWidth: 2.25,
                      },
                      {
                        label: "Tasks",
                        data: data?.generationTrend?.map((point) => point.tasks) || [],
                        borderColor: "#059669",
                        backgroundColor: "rgba(5, 150, 105, 0.06)",
                        fill: true,
                        tension: 0.35,
                        pointRadius: 3.5,
                        borderWidth: 2.25,
                      },
                    ],
                  }}
                  options={{
                    ...chartOptions,
                    plugins: {
                      ...chartOptions.plugins,
                      legend: { display: true, position: "bottom", labels: { usePointStyle: true, boxWidth: 7, color: "#475569", font: { size: 11 } } },
                    },
                  }}
                />
              </div>
            </Panel>

            <Panel title="Accuracy by category" subtitle="Average score across visual task types" className="chart-panel">
              {hasCategoryData ? (
                <div className="chart-wrap">
                  <Bar
                    data={{
                      labels: data?.categoryPerformance?.map((point) => point.label) || [],
                      datasets: [{
                        data: data?.categoryPerformance?.map((point) => point.accuracy) || [],
                        backgroundColor: ["#4f46e5", "#2563eb", "#059669", "#7c3aed", "#d97706"],
                        borderRadius: 6,
                        maxBarThickness: 24,
                      }],
                    }}
                    options={{
                      ...chartOptions,
                      indexAxis: "y",
                      scales: {
                        x: { ...chartOptions.scales.x, max: 100, ticks: { ...chartOptions.scales.x.ticks, callback: (v) => `${v}%` } },
                        y: { ...chartOptions.scales.y, grid: { display: false } },
                      },
                    }}
                  />
                </div>
              ) : (
                <EmptyState
                  title="No category scores yet"
                  description="Run an evaluation on any dataset to measure per-category accuracy."
                  action={<Link className="button button-secondary button-small" to="/evaluations">Start evaluation</Link>}
                />
              )}
            </Panel>
          </div>

          <Panel
            title="Recent activity"
            subtitle="Latest generation, task, and evaluation events"
            action={<Link className="text-link" to="/results">Full history <Icon name="arrow" size={14} /></Link>}
            className="activity-panel"
          >
            {data?.recentActivities?.length ? (
              <div className="activity-list">
                {data.recentActivities.map((activity) => (
                  <div className="activity-row" key={activity.id}>
                    <span className={`activity-icon activity-${activity.type}`}>
                      <Icon name={activity.type === "evaluation" ? "sparkles" : activity.type === "task" ? "task" : "image"} size={15} />
                    </span>
                    <div className="activity-copy">
                      <strong>{activity.title}</strong>
                      <span>{activity.detail}</span>
                    </div>
                    <span className="activity-time">{formatDate(activity.createdAt)}</span>
                  </div>
                ))}
              </div>
            ) : (
              <div className="table-empty">Your image, task, and evaluation activity will appear here.</div>
            )}
          </Panel>
        </>
      )}
    </>
  );
}
