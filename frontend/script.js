// API Configuration
let API_BASE_URL = localStorage.getItem("apiBaseUrl") || "";

// State Management
let selectedFile = null;
let supportedFormats = {};
let jobs = JSON.parse(localStorage.getItem("jobs") || "[]");

// DOM Elements
const apiUrlInput = document.getElementById("apiUrl");
const saveConfigBtn = document.getElementById("saveConfig");
const uploadArea = document.getElementById("uploadArea");
const fileInput = document.getElementById("fileInput");
const fileInfo = document.getElementById("fileInfo");
const fileName = document.getElementById("fileName");
const fileSize = document.getElementById("fileSize");
const removeFileBtn = document.getElementById("removeFile");
const targetFormatSelect = document.getElementById("targetFormat");
const formatInfo = document.getElementById("formatInfo");
const uploadBtn = document.getElementById("uploadBtn");
const refreshFormatsBtn = document.getElementById("refreshFormats");
const jobsList = document.getElementById("jobsList");
const loadingOverlay = document.getElementById("loadingOverlay");
const toast = document.getElementById("toast");

// Initialize
document.addEventListener("DOMContentLoaded", () => {
  if (API_BASE_URL) {
    apiUrlInput.value = API_BASE_URL;
  }

  loadSupportedFormats();
  renderJobs();
  setupEventListeners();

  // Start polling for job updates
  setInterval(pollJobStatuses, 5000);
});

// Event Listeners
function setupEventListeners() {
  saveConfigBtn.addEventListener("click", saveConfig);
  uploadArea.addEventListener("click", () => fileInput.click());
  uploadArea.addEventListener("dragover", handleDragOver);
  uploadArea.addEventListener("dragleave", handleDragLeave);
  uploadArea.addEventListener("drop", handleDrop);
  fileInput.addEventListener("change", handleFileSelect);
  removeFileBtn.addEventListener("click", removeFile);
  uploadBtn.addEventListener("click", handleUpload);
  refreshFormatsBtn.addEventListener("click", loadSupportedFormats);
}

// Configuration
function saveConfig() {
  const url = apiUrlInput.value.trim();
  if (!url) {
    showToast("Please enter a valid API URL", "error");
    return;
  }

  // Remove trailing slash
  API_BASE_URL = url.replace(/\/$/, "");
  localStorage.setItem("apiBaseUrl", API_BASE_URL);
  showToast("Configuration saved!", "success");
  loadSupportedFormats();
}

// File Handling
function handleDragOver(e) {
  e.preventDefault();
  uploadArea.classList.add("dragover");
}

function handleDragLeave(e) {
  e.preventDefault();
  uploadArea.classList.remove("dragover");
}

function handleDrop(e) {
  e.preventDefault();
  uploadArea.classList.remove("dragover");

  const files = e.dataTransfer.files;
  if (files.length > 0) {
    processFile(files[0]);
  }
}

function handleFileSelect(e) {
  const files = e.target.files;
  if (files.length > 0) {
    processFile(files[0]);
  }
}

function processFile(file) {
  // Validate file type
  const allowedTypes = [
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/plain",
    "image/jpeg",
    "image/png",
  ];
  const allowedExtensions = ["pdf", "docx", "txt", "jpg", "jpeg", "png"];

  const extension = file.name.split(".").pop().toLowerCase();
  if (!allowedExtensions.includes(extension)) {
    showToast(
      "File type not supported. Please upload PDF, DOCX, TXT, JPG, or PNG files.",
      "error"
    );
    return;
  }

  selectedFile = file;
  displayFileInfo(file);
  updateTargetFormats(file);
}

function displayFileInfo(file) {
  fileName.textContent = file.name;
  fileSize.textContent = formatFileSize(file.size);
  fileInfo.classList.remove("hidden");
}

function formatFileSize(bytes) {
  if (bytes === 0) return "0 Bytes";
  const k = 1024;
  const sizes = ["Bytes", "KB", "MB", "GB"];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return Math.round((bytes / Math.pow(k, i)) * 100) / 100 + " " + sizes[i];
}

function removeFile() {
  selectedFile = null;
  fileInput.value = "";
  fileInfo.classList.add("hidden");
  targetFormatSelect.innerHTML =
    '<option value="">Select target format...</option>';
  targetFormatSelect.disabled = true;
  uploadBtn.disabled = true;
  formatInfo.classList.add("hidden");
}

function updateTargetFormats(file) {
  const extension = file.name.split(".").pop().toLowerCase();
  const sourceFormat = extension === "jpeg" ? "jpg" : extension;

  // Clear existing options
  targetFormatSelect.innerHTML =
    '<option value="">Select target format...</option>';

  // Get supported conversions
  if (
    supportedFormats.supported_conversions &&
    supportedFormats.supported_conversions[sourceFormat]
  ) {
    const targets = supportedFormats.supported_conversions[sourceFormat];
    targets.forEach((format) => {
      const option = document.createElement("option");
      option.value = format;
      option.textContent = format.toUpperCase();
      targetFormatSelect.appendChild(option);
    });
    targetFormatSelect.disabled = false;
    uploadBtn.disabled = false;
    formatInfo.classList.remove("hidden");
    formatInfo.innerHTML = `<p>This file can be converted to: <strong>${targets
      .join(", ")
      .toUpperCase()}</strong></p>`;
  } else {
    targetFormatSelect.disabled = true;
    uploadBtn.disabled = true;
    formatInfo.classList.remove("hidden");
    formatInfo.innerHTML = `<p class="error-message">No supported conversions found for ${sourceFormat.toUpperCase()} files.</p>`;
  }
}

// API Calls
async function loadSupportedFormats() {
  if (!API_BASE_URL) {
    showToast("Please configure API URL first", "warning");
    return;
  }

  try {
    const response = await fetch(`${API_BASE_URL}/formats`);
    if (!response.ok) throw new Error("Failed to load formats");

    const data = await response.json();
    supportedFormats = data;
    showToast("Supported formats loaded", "success");
  } catch (error) {
    console.error("Error loading formats:", error);
    showToast("Failed to load supported formats", "error");
  }
}

async function handleUpload() {
  if (!selectedFile || !targetFormatSelect.value) {
    showToast("Please select a file and target format", "warning");
    return;
  }

  if (!API_BASE_URL) {
    showToast("Please configure API URL first", "error");
    return;
  }

  showLoading(true);

  try {
    // Step 1: Get presigned URL for upload
    const uploadResponse = await fetch(`${API_BASE_URL}/upload`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        file_name: selectedFile.name,
        content_type: selectedFile.type || "application/octet-stream",
      }),
    });

    if (!uploadResponse.ok) {
      let text = await uploadResponse.text().catch(() => null);
      let parsed = null;
      try {
        parsed = text ? JSON.parse(text) : null;
      } catch (e) {
        // not JSON
      }
      const msg =
        (parsed && parsed.error) ||
        text ||
        uploadResponse.statusText ||
        "Failed to get upload URL";
      throw new Error(`Upload URL request failed: ${msg}`);
    }

    const uploadData = await uploadResponse.json();

    // Step 2: Upload file to S3 using presigned URL
    // Prefer the region-specific URL to avoid redirects that some clients drop the body on
    const uploadUrl = uploadData.upload_url_region || uploadData.upload_url;

    const s3Response = await fetch(uploadUrl, {
      method: "PUT",
      headers: {
        "Content-Type": uploadData.content_type,
      },
      body: selectedFile,
    });

    if (!s3Response.ok) {
      let s3Text = await s3Response.text().catch(() => null);
      throw new Error(
        `S3 upload failed: ${s3Response.status} ${s3Response.statusText} ${
          s3Text || ""
        }`
      );
    }

    // Step 3: Submit conversion job
    const convertResponse = await fetch(`${API_BASE_URL}/convert`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        file_key: uploadData.file_key,
        target_format: targetFormatSelect.value,
      }),
    });

    if (!convertResponse.ok) {
      let text = await convertResponse.text().catch(() => null);
      let parsed = null;
      try {
        parsed = text ? JSON.parse(text) : null;
      } catch (e) {}
      const msg =
        (parsed && parsed.error) ||
        text ||
        convertResponse.statusText ||
        "Failed to submit conversion job";
      throw new Error(`Convert request failed: ${msg}`);
    }

    const jobData = await convertResponse.json();

    // Add job to local storage
    const job = {
      job_id: jobData.job_id,
      file_key: uploadData.file_key,
      target_format: targetFormatSelect.value,
      status: "PENDING",
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };

    jobs.unshift(job);
    saveJobs();
    renderJobs();

    showToast("File uploaded and conversion job submitted!", "success");

    // Reset form
    removeFile();
  } catch (error) {
    console.error("Upload error:", error);
    showToast(`Error: ${error.message}`, "error");
  } finally {
    showLoading(false);
  }
}

async function getJobStatus(jobId) {
  if (!API_BASE_URL) return null;

  try {
    const response = await fetch(`${API_BASE_URL}/jobs/${jobId}`);
    if (!response.ok) return null;

    return await response.json();
  } catch (error) {
    console.error("Error fetching job status:", error);
    return null;
  }
}

async function pollJobStatuses() {
  if (!API_BASE_URL || jobs.length === 0) return;

  // Only poll jobs that are not completed or failed
  const activeJobs = jobs.filter(
    (job) => job.status === "PENDING" || job.status === "PROCESSING"
  );

  if (activeJobs.length === 0) return;

  for (const job of activeJobs) {
    const status = await getJobStatus(job.job_id);
    if (status) {
      // Update job in local storage
      const index = jobs.findIndex((j) => j.job_id === job.job_id);
      if (index !== -1) {
        jobs[index] = { ...jobs[index], ...status };
      }
    }
  }

  saveJobs();
  renderJobs();
}

// Job Management
function saveJobs() {
  localStorage.setItem("jobs", JSON.stringify(jobs));
}

// Delete job: call backend DELETE if API configured, then remove locally
async function deleteJob(jobId) {
  // Optimistic local delete: remove from localStorage immediately so UI updates instantly.
  const idx = jobs.findIndex((j) => j.job_id === jobId);
  if (idx === -1) return;

  const job = jobs[idx];

  // Remove locally first
  jobs.splice(idx, 1);
  saveJobs();
  renderJobs();
  showToast("Job removed locally", "success");

  // If API is configured, attempt to delete remotely in background.
  if (API_BASE_URL) {
    try {
      const resp = await fetch(`${API_BASE_URL}/jobs/${jobId}`, {
        method: "DELETE",
      });
      if (!resp.ok) {
        let text = await resp.text().catch(() => null);
        let parsed = null;
        try {
          parsed = text ? JSON.parse(text) : null;
        } catch (e) {}
        const msg = (parsed && parsed.error) || text || resp.statusText;
        showToast(`Server delete failed: ${msg}`, "error");
      } else {
        showToast("Job deleted on server", "success");
      }
    } catch (e) {
      console.error("Error calling delete API:", e);
      showToast(
        "Failed to contact API to delete job; it was removed locally.",
        "warning"
      );
    }
  }
}

function renderJobs() {
  if (jobs.length === 0) {
    jobsList.innerHTML =
      '<p class="empty-state">No jobs yet. Upload a file to get started!</p>';
    return;
  }

  jobsList.innerHTML = jobs.map((job) => createJobCard(job)).join("");

  // Add event listeners to download buttons
  jobs.forEach((job) => {
    if (job.status === "COMPLETED" && job.download_url) {
      const downloadBtn = document.getElementById(`download-${job.job_id}`);
      if (downloadBtn) {
        downloadBtn.addEventListener("click", () => {
          window.open(job.download_url, "_blank");
        });
      }
    }
    // Delete button listener
    const deleteBtn = document.getElementById(`delete-${job.job_id}`);
    if (deleteBtn) {
      deleteBtn.addEventListener("click", () => {
        // Confirm before deleting
        const ok = confirm(
          "Delete this job? This will remove it from your local list."
        );
        if (ok) deleteJob(job.job_id);
      });
    }
  });
}

function createJobCard(job) {
  const statusClass = `status-${job.status.toLowerCase()}`;
  const statusText = job.status.charAt(0) + job.status.slice(1).toLowerCase();

  const downloadButton =
    job.status === "COMPLETED" && job.download_url
      ? `<button id="download-${job.job_id}" class="btn btn-small btn-download">Download</button>`
      : "";

  const deleteButton = `<button id="delete-${job.job_id}" class="btn btn-small btn-delete">Delete</button>`;

  const errorMessage =
    job.status === "FAILED" && job.error_message
      ? `<div class="error-message">Error: ${job.error_message}</div>`
      : "";

  const createdDate = new Date(job.created_at).toLocaleString();
  const updatedDate = new Date(job.updated_at).toLocaleString();

  return `
        <div class="job-card">
            <div class="job-header">
                <span class="job-id">${job.job_id}</span>
                <span class="status-badge ${statusClass}">${statusText}</span>
            </div>
            <div class="job-details">
                <div class="job-detail">
                    <span class="job-detail-label">Source File</span>
                    <span class="job-detail-value">${job.file_key
                      .split("/")
                      .pop()}</span>
                </div>
                <div class="job-detail">
                    <span class="job-detail-label">Target Format</span>
                    <span class="job-detail-value">${job.target_format.toUpperCase()}</span>
                </div>
                <div class="job-detail">
                    <span class="job-detail-label">Created</span>
                    <span class="job-detail-value">${createdDate}</span>
                </div>
                <div class="job-detail">
                    <span class="job-detail-label">Last Updated</span>
                    <span class="job-detail-value">${updatedDate}</span>
                </div>
            </div>
            ${errorMessage}
            <div class="job-actions">
              ${downloadButton}
              ${deleteButton}
            </div>
        </div>
    `;
}

// UI Helpers
function showLoading(show) {
  if (show) {
    loadingOverlay.classList.remove("hidden");
  } else {
    loadingOverlay.classList.add("hidden");
  }
}

function showToast(message, type = "info") {
  toast.textContent = message;
  toast.className = `toast ${type}`;
  toast.classList.remove("hidden");
  toast.classList.add("show");

  setTimeout(() => {
    toast.classList.remove("show");
    setTimeout(() => {
      toast.classList.add("hidden");
    }, 300);
  }, 3000);
}
