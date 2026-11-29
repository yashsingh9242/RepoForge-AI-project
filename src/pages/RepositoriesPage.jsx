import { useCallback, useEffect, useMemo, useState } from "react";
import { api, getErrorMessage, getExternalHttpUrl, getItems } from "../api/client";
import Icon from "../../components/Icon";
import { EmptyState, ErrorState, formatDate, LoadingState, PageHeading, Panel, StatusBadge } from "../../components/UI";

export default function RepositoriesPage() {
  const [repositories, setRepositories] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const result = await api.getRepositories();
      const items = getItems(result);
      setRepositories(items);
      setSelectedId((current) => current || String(items[0]?.id || ""));
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const filtered = useMemo(() => repositories.filter((repository) =>
    `${repository.name || ""} ${repository.url || ""} ${repository.localPath || ""}`.toLowerCase().includes(search.toLowerCase()),
  ), [repositories, search]);
  const selected = repositories.find((repository) => String(repository.id) === selectedId);
  const repositoryUrl = getExternalHttpUrl(selected?.url);

  return (
    <>
      <PageHeading eyebrow="SOURCE CONTROL" title="Repositories" description="Choose a repository to inspect its source, commit, and analysis status." />
      {loading ? <LoadingState label="Loading repositories…" /> : error ? <ErrorState message={error} onRetry={load} /> : (
        <div className="repository-layout">
          <Panel
            title="Your repositories"
            subtitle={`${repositories.length} connected`}
            className="repository-list-panel"
            action={<label className="search-field"><Icon name="search" size={16} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Filter repositories" aria-label="Filter repositories" /></label>}
          >
            {filtered.length ? (
              <div className="repository-list">
                {filtered.map((repository) => (
                  <button
                    key={repository.id}
                    className={`repository-option ${String(repository.id) === selectedId ? "repository-option-active" : ""}`}
                    onClick={() => setSelectedId(String(repository.id))}
                  >
                    <span className="repo-avatar"><Icon name="repo" size={18} /></span>
                    <span className="repository-option-copy"><strong>{repository.name || repository.url || repository.localPath || "Unnamed repository"}</strong><small>{repository.provider || repository.defaultBranch || repository.branch || "Repository"}</small></span>
                    <StatusBadge status={repository.status} />
                  </button>
                ))}
              </div>
            ) : <EmptyState title={repositories.length ? "No repositories match" : "No repositories connected"} description={repositories.length ? "Try a different search term." : "Repositories connected through the backend will appear here."} />}
          </Panel>

          <Panel title="Repository details" subtitle="Selection and latest commit">
            {selected ? (
              <div className="repository-details">
                <div className="repo-detail-title"><span className="repo-avatar repo-avatar-large"><Icon name="repo" size={22} /></span><div><h3>{selected.name || "Unnamed repository"}</h3><span>{selected.provider || "Connected repository"}</span></div></div>
                <div className="detail-block"><span className="detail-label">REPOSITORY LOCATION</span><div className="location-value">{selected.url || selected.localPath || "Not provided"}{repositoryUrl && <a href={repositoryUrl} target="_blank" rel="noreferrer" aria-label="Open repository"><Icon name="external" size={15} /></a>}</div></div>
                <div className="detail-grid">
                  <div className="detail-block"><span className="detail-label">DEFAULT BRANCH</span><strong><Icon name="branch" size={15} />{selected.defaultBranch || selected.branch || "—"}</strong></div>
                  <div className="detail-block"><span className="detail-label">STATUS</span><StatusBadge status={selected.status} /></div>
                </div>
                <div className="commit-card">
                  <span className="detail-label">LATEST COMMIT</span>
                  <div className="commit-hash"><Icon name="branch" size={15} />{selected.commit?.hash || selected.commitHash || "Commit not available"}</div>
                  <p>{selected.commit?.message || selected.commitMessage || "No commit message provided."}</p>
                  <span className="commit-meta">{selected.commit?.author || selected.commitAuthor || "Unknown author"} <span>·</span> {formatDate(selected.commit?.date || selected.commitDate)}</span>
                </div>
                <div className="detail-block detail-last-analysis"><span className="detail-label">LAST ANALYSED</span><strong>{formatDate(selected.lastAnalyzedAt || selected.lastAnalysisAt)}</strong></div>
              </div>
            ) : <EmptyState title="Select a repository" description="Choose a repository from the list to inspect its details." />}
          </Panel>
        </div>
      )}
    </>
  );
}
