import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api, getErrorMessage, getItems, isDemoMode } from "../api/client";
import Icon from "../../components/Icon";
import { Button, EmptyState, ErrorState, LoadingState, PageHeading, Panel, StatusBadge } from "../../components/UI";

const taskTypes = ["Object Counting", "Object Detection", "Color Recognition", "Spatial Understanding", "Object Identification"];

export default function TasksPage() {
  const [images, setImages] = useState([]);
  const [datasets, setDatasets] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [sourceType, setSourceType] = useState("dataset");
  const [sourceId, setSourceId] = useState("");
  const [selectedTypes, setSelectedTypes] = useState(["Object Counting", "Object Identification"]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [imageResult, datasetResult, taskResult] = await Promise.all([api.getImages(), api.getDatasets(), api.getTasks()]);
      const imageItems = getItems(imageResult);
      const datasetItems = getItems(datasetResult);
      setImages(imageItems);
      setDatasets(datasetItems);
      setTasks(getItems(taskResult));
      setSourceId((current) => current || String(datasetItems[0]?.id || imageItems[0]?.id || ""));
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const filteredTasks = useMemo(() => tasks.filter((task) =>
    `${task.question || ""} ${task.type || ""} ${task.answer || ""}`.toLowerCase().includes(search.toLowerCase()),
  ), [tasks, search]);

  const generate = async (event) => {
    event.preventDefault();
    if (!sourceId) {
      setError("Choose an image or dataset before generating questions.");
      return;
    }
    if (!selectedTypes.length) {
      setError("Select at least one visual task type.");
      return;
    }
    const sourceImages = sourceType === "image" ? [sourceId] : images.filter((image) => image.datasetId === sourceId).map((image) => image.id);
    setGenerating(true);
    setError("");
    setNotice("");
    try {
      const result = await api.generateTasks({
        imageIds: sourceType === "image" ? sourceImages : (sourceImages.length ? sourceImages : undefined),
        datasetId: sourceType === "dataset" ? sourceId : undefined,
        taskTypes: selectedTypes,
      });
      const created = getItems(result);
      setTasks((current) => [...created, ...current]);
      setNotice(`${created.length} question${created.length === 1 ? "" : "s"} generated with reference answers.`);
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setGenerating(false);
    }
  };

  const toggleType = (type) => setSelectedTypes((current) =>
    current.includes(type) ? current.filter((item) => item !== type) : [...current, type],
  );

  const selectAllTypes = () => setSelectedTypes(selectedTypes.length === taskTypes.length ? ["Object Counting"] : [...taskTypes]);

  return (
    <>
      <PageHeading
        eyebrow="Task Builder"
        title="Task generation"
        description="Turn visual assets into structured questions with verifiable reference answers."
      />
      {error && <ErrorState message={error} onRetry={!tasks.length ? load : undefined} />}
      {loading ? <LoadingState label="Loading images and task collections…" /> : (
        <>
          <Panel title="Build visual questions" subtitle="Select source content and question categories" className="task-builder-panel">
            <form onSubmit={generate}>
              <div className="source-switch" role="group" aria-label="Task source">
                <button
                  type="button"
                  className={sourceType === "dataset" ? "source-switch-active" : ""}
                  onClick={() => { setSourceType("dataset"); setSourceId(String(datasets[0]?.id || "")); }}
                >
                  <Icon name="dataset" size={15} /> Dataset
                </button>
                <button
                  type="button"
                  className={sourceType === "image" ? "source-switch-active" : ""}
                  onClick={() => { setSourceType("image"); setSourceId(String(images[0]?.id || "")); }}
                >
                  <Icon name="image" size={15} /> Single image
                </button>
              </div>
              <div className="task-source-field">
                <label className="field-label" htmlFor="task-source">{sourceType === "dataset" ? "Image dataset" : "Source image"}</label>
                <select
                  id="task-source"
                  className="select-control"
                  value={sourceId}
                  onChange={(event) => setSourceId(event.target.value)}
                  disabled={sourceType === "dataset" ? !datasets.length : !images.length}
                >
                  {(sourceType === "dataset" ? datasets : images).map((item) => (
                    <option key={item.id} value={item.id}>{item.name || item.prompt}</option>
                  ))}
                </select>
                {!datasets.length && sourceType === "dataset" && <p className="field-hint">Create or connect a dataset before generating tasks.</p>}
                {!images.length && sourceType === "image" && <p className="field-hint">Generate images before creating tasks.</p>}
              </div>

              <div className="field-label-row task-types-label">
                <span className="field-label">Task types</span>
                <button type="button" className="text-button" onClick={selectAllTypes}>
                  {selectedTypes.length === taskTypes.length ? "Reset selection" : "Select all 5 types"}
                </button>
              </div>
              <div className="task-type-options">
                {taskTypes.map((type) => (
                  <label className={`task-type-option ${selectedTypes.includes(type) ? "task-type-selected" : ""}`} key={type}>
                    <input type="checkbox" checked={selectedTypes.includes(type)} onChange={() => toggleType(type)} />
                    <span className="task-type-check"><Icon name="check" size={11} /></span>
                    <span>{type}</span>
                  </label>
                ))}
              </div>

              <div className="task-builder-actions">
                <p className="field-hint">
                  {isDemoMode
                    ? "Questions and reference answers are mock-generated in demo mode."
                    : "Ground-truth answers are derived from scene metadata."}
                </p>
                <Button type="submit" disabled={generating || !(sourceType === "dataset" ? datasets.length : images.length)}>
                  {generating ? <><span className="spinner spinner-small" /> Generating…</> : <><Icon name="sparkles" size={15} /> Generate questions</>}
                </Button>
              </div>
              {notice && <p className="success-message" role="status"><Icon name="check" size={15} />{notice}</p>}
            </form>
          </Panel>

          <Panel
            title="Visual tasks"
            subtitle={`${filteredTasks.length} question${filteredTasks.length === 1 ? "" : "s"} with reference answers`}
            action={
              <label className="search-field">
                <Icon name="search" size={15} />
                <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search tasks…" aria-label="Search visual tasks" />
              </label>
            }
            className="visual-tasks-panel"
          >
            {filteredTasks.length ? (
              <div className="visual-task-list">
                {filteredTasks.map((task) => {
                  const image = images.find((item) => item.id === task.imageId);
                  return (
                    <article className="visual-task-row" key={task.id}>
                      {image && <img className="visual-task-thumb" src={image.url} alt={image.name || "Task source"} loading="lazy" />}
                      <div className="visual-task-copy">
                        <div className="visual-task-heading">
                          <span className="task-type-tag">{task.type}</span>
                          <StatusBadge status={task.status || "ready"} />
                          {task.verification && <span className="verification-chip">{task.verification}</span>}
                        </div>
                        <Link to={`/tasks/${encodeURIComponent(task.id)}`} className="visual-task-title-link">
                          {task.question}
                        </Link>
                        <p>
                          <span>Reference answer</span>
                          <code className="visual-task-answer">{task.answer}</code>
                        </p>
                      </div>
                      <Link to={`/tasks/${encodeURIComponent(task.id)}`} className="button button-secondary button-small">
                        Inspect
                      </Link>
                    </article>
                  );
                })}
              </div>
            ) : (
              <EmptyState
                title={tasks.length ? "No tasks match your search" : "No visual tasks yet"}
                description={tasks.length ? "Try another question or category." : "Choose images and task types above to generate your first questions."}
              />
            )}
          </Panel>
        </>
      )}
    </>
  );
}
