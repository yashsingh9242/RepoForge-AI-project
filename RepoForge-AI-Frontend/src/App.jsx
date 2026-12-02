import { BrowserRouter, Link, Route, Routes } from "react-router-dom";
import AppShell from "../components/AppShell";
import DashboardPage from "./pages/DashboardPage";
import ImagesPage from "./pages/ImagesPage";
import DatasetsPage from "./pages/DatasetsPage";
import EvaluationsPage from "./pages/EvaluationsPage";
import RepositoriesPage from "./pages/RepositoriesPage";
import TasksPage from "./pages/TasksPage";
import TaskDetailPage from "./pages/TaskDetailPage";
import ValidationPage from "./pages/ValidationPage";
import ReportsPage from "./pages/ReportsPage";

function NotFound() {
  return (
    <div className="not-found">
      <span className="eyebrow">404 · PAGE NOT FOUND</span>
      <h1>This page isn’t in the workspace.</h1>
      <Link className="button button-primary" to="/">Back to dashboard</Link>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<DashboardPage />} />
          <Route path="images" element={<ImagesPage />} />
          <Route path="repositories" element={<RepositoriesPage />} />
          <Route path="tasks" element={<TasksPage />} />
          <Route path="tasks/:taskId" element={<TaskDetailPage />} />
          <Route path="datasets" element={<DatasetsPage />} />
          <Route path="evaluations" element={<EvaluationsPage />} />
          <Route path="results" element={<ReportsPage />} />
          <Route path="reports" element={<ReportsPage />} />
          <Route path="validation" element={<ValidationPage />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
