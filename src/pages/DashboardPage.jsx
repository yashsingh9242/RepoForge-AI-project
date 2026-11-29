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
  plugins: { legend: { display: false }, tooltip: { backgroundColor: "#172033", padding: 10, cornerRadius: 8 } },
  scales: {
    x: { grid: { display: false }, border: { display: false }, ticks: { color: "#8a93a5", font: { size: 11 } } },
    y: { beginAtZero: true, border: { display: false }, grid: { color: "#edf0f5" }, ticks: { color: "#8a93a5", font: { size: 11 }, precision: 0 } },
  },
};

const metrics = [
  { key: "totalImages", title: "Generated images", icon: "image", tone: "blue", note: "Synthetic visual assets" },
  { key: "totalTasks", title: "Visual tasks", icon: "task", tone: "violet", note: "Questions with reference answers" },
  { key: "totalDatasets", title: "Datasets", icon: "dataset", tone: "green", note: "Curated image collections" },
  { key: "modelsEvaluated", title: "Models evaluated", icon: "sparkles", tone: "amber", note: "AI models benchmarked" },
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
        eyebrow="VISUAL TASK FACTORY"
        title="Dashboard"
        description="Generate visual benchmarks and see how AI models understand what they see."
        action={<Link className="button button-primary" to="/images"><Icon name="plus" size={17} /> Generate images</Link>}
      />
      {loading ? <LoadingState label="Loading your dashboard…" /> : error ? <ErrorState message={error} onRetry={load} /> : (
        <>
          <div className="metric-grid">
            {metrics.map((metric) => (
              <div className="metric-card" key={metric.key}>
                <div className={`metric-icon metric-${metric.tone}`}><Icon name={metric.icon} size={19} /></div>
                <span className="metric-label">{metric.title}</span>
                <div className="metric-value">{data?.metrics?.[metric.key] ?? "—"}</div>
                <span className="metric-note">{metric.note}</span>
              </div>
            ))}
          </div>
          <div className="dashboard-insight">
            <span className="insight-icon"><Icon name="sparkles" size={19} /></span>
            <div><strong>{data?.accuracy ?? 0}% average model accuracy</strong><span>Across completed visual evaluations</span></div>
            <Link to="/results" className="text-link">View analytics <Icon name="arrow" size={14} /></Link>
          </div>
          <div className="dashboard-charts">
            <Panel title="Factory activity" subtitle="Images and tasks generated over the last 6 days" className="chart-panel">
              <div className="chart-wrap">
                <Line
                  data={{
                    labels: data?.generationTrend?.map((point) => point.label) || [],
                    datasets: [
                      { label: "Images", data: data?.generationTrend?.map((point) => point.images) || [], borderColor: "#635bdb", backgroundColor: "rgba(99,91,219,.08)", fill: true, tension: 0.38, pointRadius: 3 },
                      { label: "Tasks", data: data?.generationTrend?.map((point) => point.tasks) || [], borderColor: "#21a77a", backgroundColor: "transparent", tension: 0.38, pointRadius: 3 },
                    ],
                  }}
                  options={{ ...chartOptions, plugins: { ...chartOptions.plugins, legend: { display: true, position: "bottom", labels: { usePointStyle: true, boxWidth: 7, color: "#777f91", font: { size: 10 } } } } }}
                />
              </div>
            </Panel>
            <Panel title="Task-category accuracy" subtitle="Average model performance by question type" className="chart-panel">
              <div className="chart-wrap">
                <Bar
                  data={{
                    labels: data?.categoryPerformance?.map((point) => point.label) || [],
                    datasets: [{ data: data?.categoryPerformance?.map((point) => point.accuracy) || [], backgroundColor: ["#7a70e8", "#a49df0", "#34ae87", "#f0b858", "#5f9ae5"], borderRadius: 5, maxBarThickness: 28 }],
                  }}
                  options={{ ...chartOptions, indexAxis: "y", scales: { x: { ...chartOptions.scales.x, max: 100 }, y: { ...chartOptions.scales.y, grid: { display: false } } } }}
                />
              </div>
            </Panel>
          </div>
          <Panel
            title="Recent activity"
            subtitle="Latest updates from your visual workspace"
            action={<Link className="text-link" to="/results">View results <Icon name="arrow" size={15} /></Link>}
            className="activity-panel"
          >
            {data?.recentActivities?.length ? (
              <div className="activity-list">
                {data.recentActivities.map((activity) => (
                  <div className="activity-row" key={activity.id}>
                    <span className={`activity-icon activity-${activity.type}`}><Icon name={activity.type === "evaluation" ? "sparkles" : activity.type === "task" ? "task" : "image"} size={16} /></span>
                    <div className="activity-copy"><strong>{activity.title}</strong><span>{activity.detail}</span></div>
                    <span className="activity-time">{formatDate(activity.createdAt)}</span>
                  </div>
                ))}
              </div>
            ) : <div className="table-empty">Your image, task, and evaluation activity will appear here.</div>}
          </Panel>
        </>
      )}
    </>
  );
}
