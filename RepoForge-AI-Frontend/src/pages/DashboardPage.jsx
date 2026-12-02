import { useCallback, useEffect, useState } from "react";
import { Bar, Line } from "react-chartjs-2";
import {
  BarElement, CategoryScale, Chart as ChartJS, Filler, LinearScale, LineElement, PointElement, Tooltip,
} from "chart.js";
import { Link } from "react-router-dom";
import { api, getErrorMessage } from "../api/client";
import Icon from "../../components/Icon";
import { ErrorState, formatDate, LoadingState, PageHeading, Panel } from "../../components/UI";

ChartJS.register(BarElement, CategoryScale, Filler, LinearScale, LineElement, PointElement, Tooltip);

const chartOptions = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: {
    legend: { display: false },
    tooltip: { backgroundColor: "#18181b", titleColor: "#fafafa", bodyColor: "#e4e4e7", padding: 10, cornerRadius: 8 },
  },
  scales: {
    x: { grid: { display: false }, border: { display: false }, ticks: { color: "#71717a", font: { size: 11 } } },
    y: { beginAtZero: true, border: { display: false }, grid: { color: "#efede7" }, ticks: { color: "#71717a", font: { size: 11 }, precision: 0 } },
  },
};

const metrics = [
  { key: "totalImages", title: "Generated images", icon: "image", tone: "blue", note: "Synthetic visual assets" },
  { key: "totalTasks", title: "Visual tasks", icon: "task", tone: "violet", note: "Verifiable reference answers" },
  { key: "totalDatasets", title: "Datasets", icon: "dataset", tone: "green", note: "Curated image collections" },
  { key: "modelsEvaluated", title: "Models evaluated", icon: "sparkles", tone: "amber", note: "Benchmarked vision models" },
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

  return (
    <>
      <PageHeading
        eyebrow="Overview"
        title="Visual Task Factory"
        description="Generate deterministic visual benchmarks and measure how multimodal models perform."
        action={
          <Link className="button button-primary" to="/images">
            <Icon name="plus" size={16} /> Generate images
          </Link>
        }
      />
      {loading ? <LoadingState label="Loading workspace overview…" /> : error ? <ErrorState message={error} onRetry={load} /> : (
        <>
          <div className="metric-grid">
            {metrics.map((metric) => (
              <div className="metric-card" key={metric.key}>
                <div className="metric-card-top">
                  <span className="metric-label">{metric.title}</span>
                  <div className={`metric-icon metric-${metric.tone}`}><Icon name={metric.icon} size={16} /></div>
                </div>
                <div className="metric-value">{data?.metrics?.[metric.key] ?? "—"}</div>
                <span className="metric-note">{metric.note}</span>
              </div>
            ))}
          </div>

          <div className="dashboard-insight">
            <span className="insight-icon"><Icon name="chart" size={18} /></span>
            <div>
              <strong>{data?.accuracy ?? 0}% average model accuracy</strong>
              <span>Aggregated across all completed visual benchmark runs</span>
            </div>
            <Link to="/results" className="text-link">View analytics <Icon name="arrow" size={14} /></Link>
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
                        borderColor: "#18181b",
                        backgroundColor: "rgba(24,24,27,0.06)",
                        fill: true,
                        tension: 0.32,
                        pointRadius: 3,
                        borderWidth: 2,
                      },
                      {
                        label: "Tasks",
                        data: data?.generationTrend?.map((point) => point.tasks) || [],
                        borderColor: "#0f766e",
                        backgroundColor: "transparent",
                        tension: 0.32,
                        pointRadius: 3,
                        borderWidth: 2,
                      },
                    ],
                  }}
                  options={{
                    ...chartOptions,
                    plugins: {
                      ...chartOptions.plugins,
                      legend: { display: true, position: "bottom", labels: { usePointStyle: true, boxWidth: 7, color: "#52525b", font: { size: 11 } } },
                    },
                  }}
                />
              </div>
            </Panel>

            <Panel title="Accuracy by category" subtitle="Average score across visual task types" className="chart-panel">
              <div className="chart-wrap">
                <Bar
                  data={{
                    labels: data?.categoryPerformance?.map((point) => point.label) || [],
                    datasets: [{
                      data: data?.categoryPerformance?.map((point) => point.accuracy) || [],
                      backgroundColor: ["#18181b", "#3f3f46", "#0f766e", "#2563eb", "#b45309"],
                      borderRadius: 5,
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
