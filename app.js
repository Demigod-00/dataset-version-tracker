const $ = (id) => document.getElementById(id);
let currentDatasetId = null;
let currentDataset = null;

function toast(message) {
  const el = $("toast");
  el.textContent = message;
  el.style.display = "block";
  setTimeout(() => el.style.display = "none", 2600);
}

async function api(url, options={}) {
  const res = await fetch(url, options);
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try { detail = (await res.json()).detail || detail; } catch {}
    throw new Error(detail);
  }
  return res.json();
}

async function loadDatasets() {
  const search = $("searchInput").value.trim();
  const data = await api("/api/datasets" + (search ? "?search=" + encodeURIComponent(search) : ""));
  const grid = $("datasetGrid");
  if (!data.length) {
    grid.innerHTML = '<div class="empty">No datasets yet. Upload your first dataset above.</div>';
    return;
  }
  grid.innerHTML = data.map(d => `
    <article class="card">
      <span class="pill">${d.file_type.toUpperCase()}</span>
      <h3>${escapeHtml(d.name)}</h3>
      <div class="muted">Current version: <strong>v${d.current_version}</strong></div>
      <div class="muted">${d.versions} version(s) · ${formatBytes(d.latest_size_bytes)}</div>
      <div class="card-actions">
        <button class="primary small" onclick="openDataset('${d.dataset_id}')">View Versions</button>
        <button class="ghost" onclick="selectNewVersion('${d.dataset_id}')">New Version</button>
      </div>
    </article>
  `).join("");
}

async function upload(datasetId = null) {
  const file = $("fileInput").files[0];
  if (!file) return toast("Choose a dataset first.");
  $("uploadStatus").textContent = datasetId ? "Creating new version..." : "Uploading and analyzing...";

  const form = new FormData();
  form.append("file", file);

  try {
    const query = datasetId ? `?dataset_id=${encodeURIComponent(datasetId)}` : "";
    const version = await api(`/api/datasets${query}`, {method:"POST", body:form});

    $("uploadStatus").textContent = `Created version v${version.version}`;
    toast(`Version v${version.version} created`);
    $("fileInput").value = "";

    await loadDatasets();
    if (version.dataset_id) {
      await openDataset(version.dataset_id);
    }
  } catch(e) {
    $("uploadStatus").textContent = e.message;
    toast(e.message);
  }
}

function selectNewVersion(id) {
  $("fileInput").dataset.datasetId = id;
  $("fileInput").click();
}

async function openDataset(id) {
  try {
    currentDatasetId = id;
    currentDataset = await api(`/api/datasets/${encodeURIComponent(id)}`);
    $("detailName").textContent = currentDataset.name;
    $("detailMeta").textContent = `${currentDataset.versions} versions · current v${currentDataset.current_version}`;
    $("versionList").innerHTML = currentDataset.versions_data.slice().reverse().map(v => `
      <div class="version">
        <div class="version-number">v${v.version}</div>
        <div class="version-info">
          <strong>${escapeHtml(v.filename)}</strong>
          <span>${v.rows ?? "-"} rows · ${v.columns ?? "-"} columns · ${formatBytes(v.size_bytes)}</span>
        </div>
        <div><button class="ghost" onclick="downloadVersion(${v.version})">Download</button> <button class="ghost" onclick="restoreVersion(${v.version})">Restore</button></div>
      </div>
    `).join("");
    const options = currentDataset.versions_data.map(v => `<option value="${v.version}">v${v.version}</option>`).join("");
    $("fromVersion").innerHTML = options;
    $("toVersion").innerHTML = options;
    $("toVersion").value = String(currentDataset.current_version);
    $("detailPanel").classList.remove("hidden");
    $("detailPanel").scrollIntoView({behavior:"smooth", block:"start"});
  } catch(e) { toast(e.message); }
}

async function compareVersions() {
  const from = $("fromVersion").value, to = $("toVersion").value;
  try {
    const result = await api(`/api/datasets/${encodeURIComponent(currentDatasetId)}/compare?from_version=${from}&to_version=${to}`);
    $("compareResult").textContent = JSON.stringify(result, null, 2);
    $("compareResult").classList.remove("hidden");
  } catch(e) { toast(e.message); }
}

async function restoreVersion(version) {
  if (!confirm(`Restore v${version} as a new current version?`)) return;
  try {
    const result = await api(`/api/datasets/${encodeURIComponent(currentDatasetId)}/restore/${version}`, {method:"POST"});
    toast(result.message);
    await openDataset(currentDatasetId);
    await loadDatasets();
  } catch(e) { toast(e.message); }
}

function downloadVersion(version) {
  window.open(`/api/datasets/${encodeURIComponent(currentDatasetId)}/download/${version}`, "_blank");
}

function closeDetail() { $("detailPanel").classList.add("hidden"); }

function findDatasetIdByName(name) {
  return currentDataset?.dataset_id || "";
}

function formatBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024*1024) return `${(bytes/1024).toFixed(1)} KB`;
  return `${(bytes/1024/1024).toFixed(1)} MB`;
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#039;'}[c]));
}

$("uploadBtn").addEventListener("click", () => {
  const datasetId = $("fileInput").dataset.datasetId || null;
  upload(datasetId);
  delete $("fileInput").dataset.datasetId;
});

$("fileInput").addEventListener("change", () => {
  const datasetId = $("fileInput").dataset.datasetId || null;
  if (datasetId && $("fileInput").files.length) {
    upload(datasetId);
    delete $("fileInput").dataset.datasetId;
  }
});

$("searchInput").addEventListener("input", loadDatasets);
loadDatasets();
