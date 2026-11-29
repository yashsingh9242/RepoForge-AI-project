import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, getErrorMessage, getExternalHttpUrl } from "../api/client";
import Icon from "../../components/Icon";
import { EmptyState, ErrorState, formatDate, LoadingState, PageHeading, Panel, StatusBadge } from "../../components/UI";

function MetadataItem({ label, value }) {
  return <div className="metadata-item"><span className="detail-label">{label}</span><strong>{value || "—"}</strong></div>;
}

export default function TaskDetailPage() {
  const { taskId } = useParams();
  const [task, setTask] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setTask(await api.getTask(taskId));
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setLoading(false);
    }
  }, [taskId]);

  useEffect(() => { load(); }, [load]);
  const repositoryUrl = getExternalHttpUrl(task?.repository?.url);

  return (
    <>
      <PageHeading eyebrow="TASK DETAILS" title={task?.title || "Task details"} description="Instruction preview, solution status, and test metadata." action={<Link className="button button-secondary" to="/tasks"><Icon name="arrow" size={16} /> All tasks</Link>} />
      {loading ? <LoadingState label="Loading task details…" /> : error ? <ErrorState message={error} onRetry={load} /> : !task ? <EmptyState title="Task not found" description="The requested task was not returned by the API." /> : (
        <div className="task-detail-layout">
          <div className="task-detail-main">
            <Panel title="Instruction preview" subtitle="Task requirements provided to the solver">
              <div className="instruction-content">{task.instructions || task.instruction || task.description || "No instructions are available for this task."}</div>
            </Panel>
            <Panel title="Test information" subtitle="Expected tests for this task">
              <div className="test-information">
                <div className="test-information-row"><span className="test-type">NOP TESTS</span><span>{task.tests?.nop || task.nopTestInfo || task.testInfo?.nop || "Not provided"}</span></div>
                <div className="test-information-row"><span className="test-type">ORACLE TESTS</span><span>{task.tests?.oracle || task.oracleTestInfo || task.testInfo?.oracle || "Not provided"}</span></div>
              </div>
            </Panel>
          </div>
          <div className="task-detail-side">
            <Panel title="Solution status" subtitle="Current implementation state">
              <div className="solution-status"><StatusBadge status={task.solutionStatus || task.status} /><p>{task.solutionSummary || "No solution summary provided."}</p></div>
            </Panel>
            <Panel title="Task metadata">
              <div className="metadata-list">
                <MetadataItem label="TASK ID" value={task.id || taskId} />
                <MetadataItem label="DIFFICULTY" value={task.difficulty} />
                <MetadataItem label="CATEGORY" value={task.category || task.type} />
                <MetadataItem label="REPOSITORY" value={task.repositoryName || task.repository?.name} />
                <MetadataItem label="CREATED" value={formatDate(task.createdAt)} />
                <MetadataItem label="COMMIT" value={task.commitHash || task.commit?.hash} />
              </div>
              {repositoryUrl && <a className="detail-repo-link" href={repositoryUrl} target="_blank" rel="noreferrer">Open repository <Icon name="external" size={14} /></a>}
            </Panel>
          </div>
        </div>
      )}
    </>
  );
}
