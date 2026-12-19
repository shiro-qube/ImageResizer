const SUPPORTED_EXTS = new Set([
  "jpg", "jpeg", "png", "webp", "bmp", "gif", "tif", "tiff", "ico"
]);

const DEFAULT_PRESETS = [
  {
    id: "builtin_blog",
    name: "Blog (Width 1200px / WebP / 80%)",
    builtin: true,
    settings: {
      resize_mode: "width",
      target_px: 1200,
      no_upscale: true,
      output_format: "webp",
      quality: 80,
      enable_max_size: false,
      max_size_value: 500,
      max_size_unit: "KB",
      auto_shrink_for_size: true,
      keep_metadata: false,
      bg_color: "#ffffff",
      prefix: "",
      suffix: ""
    }
  },
  {
    id: "builtin_sns",
    name: "Social Media (Long Edge 2048px / Max 2MB)",
    builtin: true,
    settings: {
      resize_mode: "long_edge",
      target_px: 2048,
      no_upscale: true,
      output_format: "jpeg",
      quality: 88,
      enable_max_size: true,
      max_size_value: 2,
      max_size_unit: "MB",
      auto_shrink_for_size: true,
      keep_metadata: false,
      bg_color: "#ffffff",
      prefix: "",
      suffix: ""
    }
  },
  {
    id: "builtin_thumb",
    name: "Thumbnail (Width 640px / WebP / Max 200KB)",
    builtin: true,
    settings: {
      resize_mode: "width",
      target_px: 640,
      no_upscale: true,
      output_format: "webp",
      quality: 80,
      enable_max_size: true,
      max_size_value: 200,
      max_size_unit: "KB",
      auto_shrink_for_size: true,
      keep_metadata: false,
      bg_color: "#ffffff",
      prefix: "",
      suffix: "_thumb"
    }
  }
];

let queueItems = [];
let isProcessing = false;
let cancelRequested = false;

const el = (id) => document.getElementById(id);

function formatBytes(bytes) {
  if (bytes === 0) return "0 B";
  const k = 1024;
  const units = ["B", "KB", "MB", "GB"];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${(bytes / Math.pow(k, i)).toFixed(i === 0 ? 0 : 2)} ${units[i]}`;
}

function getCurrentSettings() {
  const mode = document.querySelector('input[name="resizeMode"]:checked').value;
  return {
    output_dir: el("outputDirInput").value.trim(),
    resize_mode: mode,
    target_px: parseInt(el("targetPx").value, 10) || 1200,
    no_upscale: el("noUpscale").checked,
    output_format: el("outputFormat").value,
    quality: parseInt(el("qualitySlider").value, 10) || 85,
    enable_max_size: el("enableMaxSize").checked,
    max_size_value: parseFloat(el("maxSizeValue").value) || 500,
    max_size_unit: el("maxSizeUnit").value,
    auto_shrink_for_size: el("autoShrinkForSize").checked,
    keep_metadata: el("keepMetadata").checked,
    bg_color: el("bgColorPicker").value,
    prefix: el("prefixInput").value,
    suffix: el("suffixInput").value
  };
}

function applySettingsToUI(s) {
  if (!s) return;
  if (s.output_dir) el("outputDirInput").value = s.output_dir;
  const radio = document.querySelector(`input[name="resizeMode"][value="${s.resize_mode || "width"}"]`);
  if (radio) radio.checked = true;
  el("targetPx").value = s.target_px ?? 1200;
  el("noUpscale").checked = s.no_upscale ?? true;
  el("outputFormat").value = s.output_format || "webp";
  el("qualitySlider").value = s.quality ?? 85;
  el("qualityVal").textContent = s.quality ?? 85;
  el("enableMaxSize").checked = s.enable_max_size ?? false;
  el("maxSizeValue").value = s.max_size_value ?? 500;
  el("maxSizeUnit").value = s.max_size_unit || "KB";
  el("autoShrinkForSize").checked = s.auto_shrink_for_size ?? true;
  el("keepMetadata").checked = s.keep_metadata ?? false;
  const bg = s.bg_color || "#ffffff";
  el("bgColorPicker").value = bg;
  el("bgColorHex").textContent = bg.toUpperCase();
  el("prefixInput").value = s.prefix || "";
  el("suffixInput").value = s.suffix || "";
  updateDynamicControls();
}

function updateDynamicControls() {
  const mode = document.querySelector('input[name="resizeMode"]:checked').value;
  el("sizeInputRow").classList.toggle("hidden", mode === "none");

  const fmt = el("outputFormat").value;
  el("qualityBox").classList.toggle("hidden", fmt === "png");
  el("bgColorBox").classList.toggle("hidden", fmt !== "jpeg" && fmt !== "original");

  const maxEnabled = el("enableMaxSize").checked;
  el("maxSizeOptions").classList.toggle("disabled", !maxEnabled);
}

async function persistSettings() {
  const s = getCurrentSettings();
  try {
    await fetch("/api/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(s)
    });
  } catch (_) {}
}

// Preset management
function loadCustomPresets() {
  try {
    return JSON.parse(localStorage.getItem("custom_presets") || "[]");
  } catch (_) {
    return [];
  }
}

function renderPresetSelect() {
  const select = el("presetSelect");
  const all = [...DEFAULT_PRESETS, ...loadCustomPresets()];
  select.innerHTML = `<option value="">-- Select Preset --</option>`;
  for (const p of all) {
    const opt = document.createElement("option");
    opt.value = p.id;
    opt.textContent = p.name;
    select.appendChild(opt);
  }
}

// File ingestion
function isSupportedImageFile(file) {
  const ext = file.name.split(".").pop().toLowerCase();
  return SUPPORTED_EXTS.has(ext);
}

function addFiles(files) {
  let added = 0;
  for (const file of files) {
    if (!isSupportedImageFile(file)) continue;
    queueItems.push({
      id: `${Date.now()}_${Math.random().toString(36).slice(2)}`,
      file,
      thumbUrl: URL.createObjectURL(file),
      status: "pending",
      resultText: `Queued (${formatBytes(file.size)})`
    });
    added++;
  }
  if (added > 0) {
    el("summaryBanner").classList.add("hidden");
    renderFileList();
  }
}

async function traverseEntry(entry) {
  if (entry.isFile) {
    return new Promise((resolve) => {
      entry.file((file) => resolve([file]), () => resolve([]));
    });
  }
  if (entry.isDirectory) {
    const reader = entry.createReader();
    const entries = await new Promise((resolve) => {
      const all = [];
      const readBatch = () => {
        reader.readEntries((batch) => {
          if (!batch.length) resolve(all);
          else {
            all.push(...batch);
            readBatch();
          }
        }, () => resolve(all));
      };
      readBatch();
    });
    const nested = await Promise.all(entries.map(traverseEntry));
    return nested.flat();
  }
  return [];
}

function renderFileList() {
  const listEl = el("fileList");
  el("fileCountLabel").textContent = `Selected images: ${queueItems.length}`;
  el("startBtn").disabled = queueItems.length === 0 || isProcessing;
  el("clearListBtn").disabled = queueItems.length === 0 || isProcessing;

  if (queueItems.length === 0) {
    listEl.innerHTML = `<div class="empty-state">Add images to display them here</div>`;
    return;
  }

  listEl.innerHTML = "";
  for (const item of queueItems) {
    const row = document.createElement("div");
    row.className = "file-item";

    let statusClass = "";
    if (item.status === "ok") statusClass = "status-ok";
    else if (item.status === "skipped") statusClass = "status-skip";
    else if (item.status === "error") statusClass = "status-err";

    row.innerHTML = `
      <img src="${item.thumbUrl}" class="file-thumb" alt="">
      <div class="file-info">
        <div class="file-name" title="${item.file.name}">${item.file.name}</div>
        <div class="file-meta ${statusClass}">${item.resultText}</div>
      </div>
      <button type="button" class="btn btn-ghost btn-sm remove-btn" ${isProcessing ? "disabled" : ""}>✕</button>
    `;

    row.querySelector(".remove-btn").addEventListener("click", () => {
      URL.revokeObjectURL(item.thumbUrl);
      queueItems = queueItems.filter((q) => q.id !== item.id);
      renderFileList();
    });

    listEl.appendChild(row);
  }
}

async function runBatchConversion() {
  if (isProcessing || queueItems.length === 0) return;

  isProcessing = true;
  cancelRequested = false;
  const settings = getCurrentSettings();
  await persistSettings();

  const batchId = `${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 6)}`;
  const encodedOptions = encodeURIComponent(JSON.stringify(settings));

  el("startBtn").classList.add("hidden");
  el("cancelBtn").classList.remove("hidden");
  el("progressArea").classList.remove("hidden");
  el("summaryBanner").classList.add("hidden");
  renderFileList();

  let okCount = 0;
  let skipCount = 0;
  let totalOrigBytes = 0;
  let totalNewBytes = 0;

  for (let i = 0; i < queueItems.length; i++) {
    if (cancelRequested) break;

    const item = queueItems[i];
    const pct = Math.round((i / queueItems.length) * 100);
    el("progressText").textContent = `Processing: ${i + 1} / ${queueItems.length} (${item.file.name})`;
    el("progressPercent").textContent = `${pct}%`;
    el("progressBarFill").style.width = `${pct}%`;

    item.status = "processing";
    item.resultText = "Converting...";
    renderFileList();

    try {
      const resp = await fetch("/api/process", {
        method: "POST",
        headers: {
          "Content-Type": "application/octet-stream",
          "X-Filename": encodeURIComponent(item.file.name),
          "X-Batch-Id": batchId,
          "X-Options": encodedOptions
        },
        body: item.file
      });
      const res = await resp.json();

      if (res.status === "ok") {
        okCount++;
        totalOrigBytes += res.orig_size;
        totalNewBytes += res.new_size;
        const diffPct = Math.round((1 - res.new_size / res.orig_size) * 100);
        const sign = diffPct >= 0 ? `-${diffPct}%` : `+${Math.abs(diffPct)}%`;
        item.status = "ok";
        item.resultText = `→ ${res.output_name} (${res.new_width}×${res.new_height} / ${formatBytes(res.orig_size)} → ${formatBytes(res.new_size)} [${sign}]) ${res.note || ""}`;
      } else if (res.status === "skipped") {
        skipCount++;
        item.status = "skipped";
        item.resultText = `Skipped: ${res.reason}`;
      } else {
        item.status = "error";
        item.resultText = `Error: ${res.reason || "Conversion failed"}`;
      }
    } catch (err) {
      item.status = "error";
      item.resultText = `Connection error: ${err.message}`;
    }

    renderFileList();
  }

  el("progressBarFill").style.width = "100%";
  el("progressPercent").textContent = "100%";
  el("progressText").textContent = cancelRequested ? "Cancelled" : "Completed";

  isProcessing = false;
  el("startBtn").classList.remove("hidden");
  el("cancelBtn").classList.add("hidden");
  renderFileList();

  if (okCount > 0 || skipCount > 0) {
    const banner = el("summaryBanner");
    const savedInfo = okCount > 0
      ? `Total size: ${formatBytes(totalOrigBytes)} → ${formatBytes(totalNewBytes)}`
      : "";
    banner.innerHTML = `
      <span>Done: ${okCount} converted / ${skipCount} skipped &nbsp; ${savedInfo}</span>
      <button type="button" id="bannerOpenBtn" class="btn btn-primary btn-sm">Open Output Folder</button>
    `;
    banner.classList.remove("hidden");
    el("bannerOpenBtn").addEventListener("click", openOutputFolder);
  }
}

async function openOutputFolder() {
  await fetch("/api/open-folder", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path: el("outputDirInput").value })
  });
}

// Initialization & event bindings
window.addEventListener("DOMContentLoaded", async () => {
  renderPresetSelect();

  try {
    const resp = await fetch("/api/settings");
    const saved = await resp.json();
    applySettingsToUI(saved);
  } catch (_) {
    updateDynamicControls();
  }

  document.querySelectorAll('input[name="resizeMode"]').forEach((r) =>
    r.addEventListener("change", updateDynamicControls)
  );
  el("outputFormat").addEventListener("change", updateDynamicControls);
  el("enableMaxSize").addEventListener("change", updateDynamicControls);

  el("qualitySlider").addEventListener("input", (e) => {
    el("qualityVal").textContent = e.target.value;
  });

  el("bgColorPicker").addEventListener("input", (e) => {
    el("bgColorHex").textContent = e.target.value.toUpperCase();
  });

  document.querySelectorAll(".swatch").forEach((btn) => {
    btn.addEventListener("click", () => {
      const c = btn.dataset.color;
      el("bgColorPicker").value = c;
      el("bgColorHex").textContent = c.toUpperCase();
    });
  });

  // Presets
  el("presetSelect").addEventListener("change", (e) => {
    const id = e.target.value;
    if (!id) return;
    const all = [...DEFAULT_PRESETS, ...loadCustomPresets()];
    const found = all.find((p) => p.id === id);
    if (found) {
      applySettingsToUI({ ...found.settings, output_dir: el("outputDirInput").value });
    }
  });

  el("savePresetBtn").addEventListener("click", () => {
    const name = prompt("Enter a preset name:");
    if (!name || !name.trim()) return;
    const customs = loadCustomPresets();
    const newPreset = {
      id: `custom_${Date.now()}`,
      name: name.trim(),
      builtin: false,
      settings: getCurrentSettings()
    };
    customs.push(newPreset);
    localStorage.setItem("custom_presets", JSON.stringify(customs));
    renderPresetSelect();
    el("presetSelect").value = newPreset.id;
  });

  el("deletePresetBtn").addEventListener("click", () => {
    const id = el("presetSelect").value;
    if (!id || id.startsWith("builtin_")) {
      alert("Built-in presets cannot be deleted. Please select a custom preset.");
      return;
    }
    const customs = loadCustomPresets().filter((p) => p.id !== id);
    localStorage.setItem("custom_presets", JSON.stringify(customs));
    renderPresetSelect();
  });

  // Folder selection
  el("browseDirBtn").addEventListener("click", async () => {
    const resp = await fetch("/api/select-folder", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ current: el("outputDirInput").value })
    });
    const data = await resp.json();
    if (data.path) {
      el("outputDirInput").value = data.path;
      await persistSettings();
    }
  });

  el("openDirBtn").addEventListener("click", openOutputFolder);

  // Drag & drop
  const dropZone = el("dropZone");
  ["dragenter", "dragover"].forEach((ev) => {
    dropZone.addEventListener(ev, (e) => {
      e.preventDefault();
      dropZone.classList.add("dragover");
    });
  });
  ["dragleave", "drop"].forEach((ev) => {
    dropZone.addEventListener(ev, (e) => {
      e.preventDefault();
      dropZone.classList.remove("dragover");
    });
  });
  dropZone.addEventListener("drop", async (e) => {
    const items = e.dataTransfer.items;
    if (items && items.length > 0 && items[0].webkitGetAsEntry) {
      const entries = Array.from(items)
        .map((it) => it.webkitGetAsEntry())
        .filter(Boolean);
      const nestedFiles = await Promise.all(entries.map(traverseEntry));
      addFiles(nestedFiles.flat());
    } else {
      addFiles(Array.from(e.dataTransfer.files));
    }
  });

  // File & folder pickers
  el("selectFilesBtn").addEventListener("click", () => el("fileInput").click());
  el("fileInput").addEventListener("change", (e) => {
    addFiles(Array.from(e.target.files));
    e.target.value = "";
  });

  el("selectFolderBtn").addEventListener("click", () => el("folderInput").click());
  el("folderInput").addEventListener("change", (e) => {
    addFiles(Array.from(e.target.files));
    e.target.value = "";
  });

  el("clearListBtn").addEventListener("click", () => {
    for (const item of queueItems) URL.revokeObjectURL(item.thumbUrl);
    queueItems = [];
    el("progressArea").classList.add("hidden");
    el("summaryBanner").classList.add("hidden");
    renderFileList();
  });

  el("startBtn").addEventListener("click", runBatchConversion);
  el("cancelBtn").addEventListener("click", () => {
    cancelRequested = true;
  });
});

window.addEventListener("pagehide", () => {
  navigator.sendBeacon("/api/shutdown");
});