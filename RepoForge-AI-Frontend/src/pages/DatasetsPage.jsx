import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api, getErrorMessage, getItems } from "../api/client";
import Icon from "../../components/Icon";
import { EmptyState, ErrorState, formatDate, LoadingState, Modal, PageHeading, Panel, StatusBadge } from "../../components/UI";

export default function DatasetsPage() {
  const [datasets, setDatasets] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [selected, setSelected] = useState(null);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("All categories");
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [error, setError] = useState("");
  const [previewImage, setPreviewImage] = useState(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const items = getItems(await api.getDatasets());
      setDatasets(items);
      setSelectedId((current) => current || String(items[0]?.id || ""));
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  useEffect(() => {
    if (!selectedId) {
      setSelected(null);
      return;
    }
    let active = true;
    setDetailLoading(true);
    api.getDataset(selectedId)
      .then((item) => { if (active) setSelected(item); })
      .catch((requestError) => { if (active) setError(getErrorMessage(requestError)); })
      .finally(() => { if (active) setDetailLoading(false); });
    return () => { active = false; };
  }, [selectedId]);

  const categories = useMemo(() => ["All categories", ...new Set(datasets.map((item) => item.category).filter(Boolean))], [datasets]);
  const filtered = useMemo(() => datasets.filter((item) => {
    const matchesText = `${item.name || ""} ${item.category || ""} ${item.description || ""}`.toLowerCase().includes(search.toLowerCase());
    return matchesText && (category === "All categories" || item.category === category);
  }), [datasets, search, category]);

  return (
    <>
      <PageHeading
        eyebrow="Data Library"
        title="Datasets"
        description="Browse curated image collections and inspect their associated benchmark questions."
        action={
          <>
            <Link className="button button-secondary" to="/tasks">
              <Icon name="task" size={14} /> Build tasks
            </Link>
            <Link className="button button-primary" to="/evaluations">
              <Icon name="play" size={14} /> Run evaluation
            </Link>
          </>
        }
      />
      {error && <ErrorState message={error} onRetry={load} />}
      {loading ? <LoadingState label="Loading datasets…" /> : (
        <div className="dataset-layout">
          <Panel
            title="Dataset library"
            subtitle={`${filtered.length} collection${filtered.length === 1 ? "" : "s"}`}
            action={
              <label className="search-field">
                <Icon name="search" size={15} />
                <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search datasets…" aria-label="Search datasets" />
              </label>
            }
            className="dataset-list-panel"
          >
            <div className="dataset-filter-row">
              <label htmlFor="dataset-category">Category</label>
              <select id="dataset-category" className="select-control" value={category} onChange={(event) => setCategory(event.target.value)}>
                {categories.map((item) => <option key={item}>{item}</option>)}
              </select>
            </div>
            {filtered.length ? (
              <div className="dataset-list">
                {filtered.map((dataset) => (
                  <button
                    key={dataset.id}
                    type="button"
                    className={`dataset-option ${String(dataset.id) === selectedId ? "dataset-option-active" : ""}`}
                    onClick={() => setSelectedId(String(dataset.id))}
                  >
                    <span className="dataset-option-icon"><Icon name="dataset" size={16} /></span>
                    <span className="dataset-option-copy">
                      <strong>{dataset.name}</strong>
                      <small>{dataset.category || "Uncategorized"} · {dataset.imageCount ?? dataset.images?.length ?? 0} images</small>
                    </span>
                    <Icon name="chevron" size={15} />
                  </button>
                ))}
              </div>
            ) : <EmptyState title="No datasets found" description="Try changing your search or category filter." />}
          </Panel>

          <Panel title="Dataset details" subtitle="Collection overview and question preview" className="dataset-detail-panel">
            {detailLoading ? <LoadingState label="Loading dataset details…" /> : selected ? (
              <div className="dataset-detail">
                <div className="dataset-detail-title">
                  <span className="dataset-option-icon dataset-option-icon-large"><Icon name="dataset" size={19} /></span>
                  <div>
                    <h2>{selected.name}</h2>
                    <span>{selected.category || "Visual collection"}</span>
                  </div>
                </div>
                <p className="dataset-description">{selected.description || "A curated collection of visual assets and benchmark questions."}</p>
                <div className="dataset-stats">
                  <div><strong>{selected.imageCount ?? selected.images?.length ?? 0}</strong><span>Images</span></div>
                  <div><strong>{selected.taskCount ?? selected.tasks?.length ?? 0}</strong><span>Tasks</span></div>
                  <div><strong>{formatDate(selected.createdAt)}</strong><span>Created</span></div>
                </div>

                <div className="dataset-section-heading"><strong>Image previews</strong><span>{selected.images?.length || 0}</span></div>
                {selected.images?.length ? (
                  <div className="dataset-image-strip">
                    {selected.images.slice(0, 4).map((image) => (
                      <button type="button" key={image.id} onClick={() => setPreviewImage(image)} aria-label={`Preview ${image.name || "image"}`}>
                        <img src={image.url} alt={image.name || "Dataset image"} loading="lazy" />
                      </button>
                    ))}
                  </div>
                ) : <div className="dataset-inline-empty">No image previews available.</div>}

                <div className="dataset-section-heading"><strong>Associated questions</strong><span>{selected.tasks?.length || 0}</span></div>
                {selected.tasks?.length ? (
                  <div className="dataset-question-list">
                    {selected.tasks.slice(0, 4).map((task) => (
                      <div className="dataset-question" key={task.id}>
                        <span className="task-type-tag">{task.type}</span>
                        <strong>{task.question}</strong>
                        <span className="reference-answer"><Icon name="check" size={13} />{task.answer}</span>
                      </div>
                    ))}
                  </div>
                ) : <div className="dataset-inline-empty">Tasks generated for this dataset will appear here.</div>}
                <StatusBadge status="ready" />
              </div>
            ) : <EmptyState title="Select a dataset" description="Choose a collection to view its images and questions." />}
          </Panel>
        </div>
      )}

      <Modal
        open={Boolean(previewImage)}
        onClose={() => setPreviewImage(null)}
        title={previewImage?.name || "Dataset image"}
        subtitle={previewImage?.category || ""}
        wide
      >
        {previewImage && (
          <>
            <img className="lightbox-img" src={previewImage.url} alt={previewImage.name || previewImage.prompt} />
            <div className="lightbox-meta"><p>{previewImage.prompt}</p></div>
          </>
        )}
      </Modal>
    </>
  );
}
