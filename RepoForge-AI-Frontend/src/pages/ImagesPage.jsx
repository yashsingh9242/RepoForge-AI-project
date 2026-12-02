import { useCallback, useEffect, useState } from "react";
import { api, getErrorMessage, getItems, isDemoMode } from "../api/client";
import Icon from "../../components/Icon";
import { Button, EmptyState, ErrorState, formatDate, LoadingState, Modal, PageHeading, Panel, StatusBadge } from "../../components/UI";

const categories = ["Animals", "Everyday objects", "Landscapes", "Nature", "Food", "Architecture"];

const promptPresets = [
  { label: "Coastal shapes", category: "Landscapes", prompt: "A sunny coastal horizon with bold geometric landmarks and bright sky tones" },
  { label: "Geometric animals", category: "Animals", prompt: "Stylized wildlife silhouettes arranged across a warm sunlit meadow" },
  { label: "Forest objects", category: "Nature", prompt: "Natural woodland clearing with distinct colored markers and clear spacing" },
  { label: "Color blocks", category: "Architecture", prompt: "Minimalist architectural courtyard featuring primary colored geometric forms" },
];

export default function ImagesPage() {
  const [images, setImages] = useState([]);
  const [category, setCategory] = useState("Landscapes");
  const [prompt, setPrompt] = useState("");
  const [quantity, setQuantity] = useState("4");
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [generationStatus, setGenerationStatus] = useState(null);
  const [previewImage, setPreviewImage] = useState(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setImages(getItems(await api.getImages()));
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const applyPreset = (preset) => {
    setCategory(preset.category);
    setPrompt(preset.prompt);
    setError("");
  };

  const generate = async (event) => {
    event.preventDefault();
    if (!prompt.trim()) {
      setError("Enter a prompt describing the images you want to generate.");
      return;
    }
    setGenerating(true);
    setError("");
    setNotice("");
    setGenerationStatus({ status: "running" });
    try {
      const result = await api.generateImages({ category, prompt: prompt.trim(), quantity: Number(quantity) });
      const added = getItems(result);
      setImages((current) => [...added, ...current]);
      setGenerationStatus({
        status: result?.status || "completed",
        progress: result?.progress,
        message: result?.message,
      });
      setNotice(`${added.length} image${added.length === 1 ? "" : "s"} added to your library.`);
    } catch (requestError) {
      setGenerationStatus({ status: "failed" });
      setError(getErrorMessage(requestError));
    } finally {
      setGenerating(false);
    }
  };

  return (
    <>
      <PageHeading
        eyebrow="Image Studio"
        title="Image generation"
        description="Create structured visual scenes as the foundation for verifiable benchmark tasks."
      />
      {error && <ErrorState message={error} onRetry={error && !images.length ? load : undefined} />}

      <div className="image-generation-layout">
        <Panel title="Create image set" subtitle="Describe a scene and choose a collection size">
          <form className="image-form" onSubmit={generate}>
            <div>
              <label className="field-label" htmlFor="image-category">Image family</label>
              <select id="image-category" className="select-control" value={category} onChange={(event) => setCategory(event.target.value)}>
                {categories.map((item) => <option key={item}>{item}</option>)}
              </select>
            </div>
            <div>
              <div className="field-label-row">
                <label className="field-label" htmlFor="image-prompt">Generation prompt</label>
                <span className="char-counter">{prompt.length}/500</span>
              </div>
              <textarea
                id="image-prompt"
                className="text-control"
                value={prompt}
                onChange={(event) => setPrompt(event.target.value)}
                placeholder="e.g. A red bicycle leaning against a brick wall on a sunny street"
                rows={4}
                maxLength={500}
                required
              />
              <div className="prompt-presets" aria-label="Quick prompt presets">
                <span className="prompt-presets-label">Presets:</span>
                {promptPresets.map((preset) => (
                  <button
                    key={preset.label}
                    type="button"
                    className="prompt-preset-chip"
                    onClick={() => applyPreset(preset)}
                  >
                    {preset.label}
                  </button>
                ))}
              </div>
            </div>
            <div className="form-bottom-row">
              <label className="quantity-field">
                <span className="field-label">Quantity</span>
                <select className="select-control" value={quantity} onChange={(event) => setQuantity(event.target.value)}>
                  {[1, 2, 4, 6, 8, 12].map((number) => <option key={number} value={number}>{number} {number === 1 ? "image" : "images"}</option>)}
                </select>
              </label>
              <Button type="submit" disabled={generating}>
                {generating ? <><span className="spinner spinner-small" /> Generating…</> : <><Icon name="sparkles" size={15} /> Generate images</>}
              </Button>
            </div>
            {notice && <p className="success-message" role="status"><Icon name="check" size={15} />{notice}</p>}
            {generationStatus && (
              <div className="progress-card" role="status">
                <div className="progress-heading">
                  <span>{generating && <span className="spinner spinner-small" />}Image generation</span>
                  <StatusBadge status={generationStatus.status} />
                </div>
                <div className={`progress-track ${generating || ["running", "pending", "in_progress"].includes(String(generationStatus.status).toLowerCase()) ? "progress-track-indeterminate" : ""}`}>
                  <span style={{ width: `${generationStatus.progress ?? (["completed", "complete", "success"].includes(String(generationStatus.status).toLowerCase()) ? 100 : 0)}%` }} />
                </div>
                {generationStatus.message && <p>{generationStatus.message}</p>}
              </div>
            )}
            <p className="field-hint">
              {isDemoMode
                ? "Demo mode generates sample fixtures locally. Connect FastAPI for procedural or OpenAI image synthesis."
                : "Images are automatically grouped into a dataset matching the selected family."}
            </p>
          </form>
        </Panel>

        <aside className="generation-aside">
          <div className="generation-aside-icon"><Icon name="image" size={18} /></div>
          <strong>Built for verifiable tasks</strong>
          <p>Procedural scenes store exact object counts, colors, and spatial coordinates so every generated question has a deterministic ground truth.</p>
          <div className="aside-stat"><span>Image families</span><strong>{categories.length}</strong></div>
          <div className="aside-stat"><span>Assets in library</span><strong>{images.length}</strong></div>
        </aside>
      </div>

      <Panel
        title="Image library"
        subtitle={loading ? "Loading image previews…" : `${images.length} asset${images.length === 1 ? "" : "s"} — click any card to inspect`}
        className="image-library-panel"
      >
        {loading ? <LoadingState label="Loading images…" /> : images.length ? (
          <div className="image-grid">
            {images.map((image) => (
              <article className="image-card" key={image.id}>
                <button type="button" className="image-preview-btn" onClick={() => setPreviewImage(image)} aria-label={`Inspect ${image.name || "image"}`}>
                  <div className="image-preview">
                    <img src={image.url} alt={image.name || image.prompt} loading="lazy" />
                    <span className="image-category">{image.category || "Visual sample"}</span>
                    <span className="image-zoom-hint"><Icon name="eye" size={15} /></span>
                  </div>
                </button>
                <div className="image-card-copy">
                  <div>
                    <strong>{image.name || "Generated visual"}</strong>
                    <p>{image.prompt}</p>
                  </div>
                  <StatusBadge status="ready" />
                </div>
              </article>
            ))}
          </div>
        ) : (
          <EmptyState title="No images yet" description="Generate your first image set to begin building visual tasks." />
        )}
      </Panel>

      <Modal
        open={Boolean(previewImage)}
        onClose={() => setPreviewImage(null)}
        title={previewImage?.name || "Image preview"}
        subtitle={previewImage ? `${previewImage.category || "Visual asset"} · ${formatDate(previewImage.createdAt)}` : ""}
        wide
      >
        {previewImage && (
          <>
            <img className="lightbox-img" src={previewImage.url} alt={previewImage.name || previewImage.prompt} />
            <div className="lightbox-meta">
              <div className="lightbox-tags">
                <span className="task-type-tag">{previewImage.category || "General"}</span>
                {previewImage.source && <span className="task-type-tag">Source: {previewImage.source}</span>}
                <StatusBadge status="ready" />
              </div>
              <p>{previewImage.prompt}</p>
            </div>
          </>
        )}
      </Modal>
    </>
  );
}
