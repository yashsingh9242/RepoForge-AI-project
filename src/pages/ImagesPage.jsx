import { useCallback, useEffect, useState } from "react";
import { api, getErrorMessage, getItems } from "../api/client";
import Icon from "../../components/Icon";
import { Button, EmptyState, ErrorState, LoadingState, PageHeading, Panel, StatusBadge } from "../../components/UI";

const categories = ["Animals", "Everyday objects", "Landscapes", "Nature", "Food", "Architecture"];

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
      <PageHeading eyebrow="IMAGE STUDIO" title="Image generation" description="Create a varied visual foundation for reliable, verifiable AI tasks." />
      {error && <ErrorState message={error} onRetry={error && !images.length ? load : undefined} />}
      <div className="image-generation-layout">
        <Panel title="Create image set" subtitle="Describe a scene and choose a collection size">
          <form className="image-form" onSubmit={generate}>
            <label className="field-label" htmlFor="image-category">IMAGE FAMILY</label>
            <select id="image-category" className="select-control" value={category} onChange={(event) => setCategory(event.target.value)}>
              {categories.map((item) => <option key={item}>{item}</option>)}
            </select>
            <label className="field-label" htmlFor="image-prompt">GENERATION PROMPT</label>
            <textarea id="image-prompt" className="text-control" value={prompt} onChange={(event) => setPrompt(event.target.value)} placeholder="e.g. A red bicycle leaning against a brick wall on a sunny street" rows={4} maxLength={500} required />
            <div className="form-bottom-row">
              <label className="quantity-field"><span className="field-label">QUANTITY</span><select className="select-control" value={quantity} onChange={(event) => setQuantity(event.target.value)}>{[1, 2, 4, 6, 8, 12].map((number) => <option key={number} value={number}>{number} images</option>)}</select></label>
              <Button type="submit" disabled={generating}>{generating ? <><span className="spinner spinner-small" /> Generating…</> : <><Icon name="sparkles" size={16} /> Generate images</>}</Button>
            </div>
            {notice && <p className="success-message" role="status"><Icon name="check" size={15} />{notice}</p>}
            {generationStatus && <div className="progress-card" role="status">
              <div className="progress-heading"><span>{generating && <span className="spinner spinner-small" />}Image generation</span><StatusBadge status={generationStatus.status} /></div>
              <div className={`progress-track ${generating || ["running", "pending", "in_progress"].includes(String(generationStatus.status).toLowerCase()) ? "progress-track-indeterminate" : ""}`}><span style={{ width: `${generationStatus.progress ?? (["completed", "complete", "success"].includes(String(generationStatus.status).toLowerCase()) ? 100 : 0)}%` }} /></div>
              {generationStatus.message && <p>{generationStatus.message}</p>}
            </div>}
            <p className="field-hint">Generated previews are sample assets in demo mode. Connect the image service when your backend is ready.</p>
          </form>
        </Panel>
        <div className="generation-aside">
          <div className="generation-aside-icon"><Icon name="image" size={20} /></div>
          <strong>Built for visual benchmarks</strong>
          <p>Every image can become a source for questions with verifiable reference answers.</p>
          <div className="aside-stat"><span>Image families</span><strong>6</strong></div>
          <div className="aside-stat"><span>Ready for tasks</span><strong>{images.length}</strong></div>
        </div>
      </div>
      <Panel title="Generated image library" subtitle={loading ? "Loading image previews…" : `${images.length} images in your workspace`} className="image-library-panel">
        {loading ? <LoadingState label="Loading images…" /> : images.length ? (
          <div className="image-grid">
            {images.map((image) => (
              <article className="image-card" key={image.id}>
                <div className="image-preview"><img src={image.url} alt={image.name || image.prompt} loading="lazy" /><span className="image-category">{image.category || "Visual sample"}</span></div>
                <div className="image-card-copy"><div><strong>{image.name || "Generated visual"}</strong><p>{image.prompt}</p></div><StatusBadge status="ready" /></div>
              </article>
            ))}
          </div>
        ) : <EmptyState title="No images yet" description="Generate your first image set to begin building visual tasks." />}
      </Panel>
    </>
  );
}
