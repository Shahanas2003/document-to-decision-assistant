// static/js/main.js

const fileInput      = document.getElementById("fileInput");
const fileName       = document.getElementById("fileName");
const processBtn     = document.getElementById("processBtn");
const uploadSection  = document.getElementById("uploadSection");
const loadingSection = document.getElementById("loadingSection");
const resultsSection = document.getElementById("resultsSection");
const successSection = document.getElementById("successSection");
const statusBadge    = document.getElementById("statusBadge");
const approveBtn     = document.getElementById("approveBtn");
const refineBtn      = document.getElementById("refineBtn");
const refineBox      = document.getElementById("refineBox");
const refineText     = document.getElementById("refineText");
const regenerateBtn  = document.getElementById("regenerateBtn");
const regenerating   = document.getElementById("regenerating");
const downloadBtn    = document.getElementById("downloadBtn");
const newDocBtn      = document.getElementById("newDocBtn");
const uploadBox      = document.getElementById("uploadBox");
const sideLinks      = document.querySelectorAll(".side-link");

let currentSessionId = null;
let selectedFile     = null;

// File selection
fileInput.addEventListener("change", () => {
  selectedFile = fileInput.files[0];
  if (selectedFile) {
    fileName.textContent = selectedFile.name;
    processBtn.disabled = false;
  }
});

// Drag and drop
uploadBox.addEventListener("dragover", (e) => {
  e.preventDefault();
  uploadBox.classList.add("drag-over");
});

uploadBox.addEventListener("dragleave", () => {
  uploadBox.classList.remove("drag-over");
});

uploadBox.addEventListener("drop", (e) => {
  e.preventDefault();
  uploadBox.classList.remove("drag-over");

  const file = e.dataTransfer.files[0];
  if (file) {
    selectedFile = file;
    fileName.textContent = file.name;
    processBtn.disabled = false;
  }
});

// Loading steps
const steps = ["step1", "step2", "step3", "step4", "step5", "step6"];
let stepIndex = 0;
let stepInterval = null;

function startStepAnimation() {
  stepIndex = 0;
  steps.forEach(id => {
    const el = document.getElementById(id);
    el.classList.remove("active", "done");
  });

  stepInterval = setInterval(() => {
    if (stepIndex > 0) {
      document.getElementById(steps[stepIndex - 1])
        .classList.replace("active", "done");
    }

    if (stepIndex < steps.length) {
      document.getElementById(steps[stepIndex]).classList.add("active");
      stepIndex++;
    } else {
      clearInterval(stepInterval);
    }
  }, 1200);
}

function stopStepAnimation() {
  clearInterval(stepInterval);
  steps.forEach(id => {
    const el = document.getElementById(id);
    el.classList.remove("active");
    el.classList.add("done");
  });
}

// Utility helpers
function show(el) {
  el.classList.remove("hidden");
}

function hide(el) {
  el.classList.add("hidden");
}

function setActiveSideLink(targetHash) {
  sideLinks.forEach(link => {
    link.classList.toggle("active", link.getAttribute("href") === targetHash);
  });
}

function escapeHtml(text) {
  return text.replace(/&/g, "&amp;")
             .replace(/</g, "&lt;")
             .replace(/>/g, "&gt;");
}

function urgencyClass(line) {
  if (line.includes("\u{1F534}")) return "critical";
  if (line.includes("\u{1F7E0}")) return "high";
  if (line.includes("\u{1F7E1}")) return "medium";
  if (line.includes("\u{1F7E2}")) return "low";
  return "none";
}

function stripEmoji(line) {
  return line.replace(/[\u{1F534}\u{1F7E0}\u{1F7E1}\u{1F7E2}]/gu, "").trim();
}

// Parse the plain-text briefing into frontend sections.
function parseBriefing(text) {
  const markers = [
    { key: "WHAT IS THIS ABOUT",  id: "summary"  },
    { key: "WHAT WAS DECIDED",    id: "decision" },
    { key: "WHAT COULD GO WRONG", id: "risks"    },
    { key: "ACTION PLAN",         id: "action"   },
    { key: "START HERE",          id: "start"    },
    { key: "MISSING INFORMATION", id: "missing"  },
  ];

  const result = {};
  markers.forEach(marker => {
    result[marker.id] = [];
  });

  let currentSection = null;
  for (const line of text.split("\n")) {
    const trimmed = line.trim();
    if (!trimmed) continue;

    let matched = false;
    for (const marker of markers) {
      if (trimmed.toUpperCase().includes(marker.key)) {
        currentSection = marker.id;
        matched = true;
        break;
      }
    }

    if (!matched && currentSection) {
      result[currentSection].push(trimmed);
    }
  }

  return result;
}

function hideAllCards() {
  [
    "summaryCard",
    "decisionCard",
    "risksCard",
    "actionCard",
    "startCard",
    "missingCard",
  ].forEach(id => hide(document.getElementById(id)));
}

// Render parsed sections into cards.
function renderBriefing(text) {
  hideAllCards();
  const sections = parseBriefing(text);

  if (sections.summary.length) {
    document.getElementById("summaryBody").innerHTML =
      `<p class="summary-text">${escapeHtml(sections.summary.join(" "))}</p>`;
    show(document.getElementById("summaryCard"));
  }

  if (sections.decision.length) {
    document.getElementById("decisionBody").innerHTML =
      `<p class="decision-text">${escapeHtml(sections.decision.join(" "))}</p>`;
    show(document.getElementById("decisionCard"));
  }

  if (sections.risks.length) {
    let html = "";
    for (const line of sections.risks) {
      const priorityClass = urgencyClass(line);
      const cleanLine = stripEmoji(line);
      html += `<div class="risk-row ${priorityClass}">
                 <div class="risk-pip"></div>
                 <span>${escapeHtml(cleanLine)}</span>
               </div>`;
    }

    document.getElementById("risksBody").innerHTML = html;
    show(document.getElementById("risksCard"));
  }

  // Action plan table: task is the main column, owner is supporting information.
  if (sections.action.length) {
    let index = 0;
    const lines = sections.action;
    const labels = ["Task", "When", "If missed", "Depends on", "Blocks"];
    const rows = [];

    while (index < lines.length) {
      const line = lines[index];

      if (/^\d+\./.test(line)) {
        const priorityClass = urgencyClass(line);
        const owner = stripEmoji(line.replace(/^\d+\.\s*/, ""));
        const row = {
          priorityClass,
          task: "Task not specified",
          owner,
          when: "Not specified",
          ifMissed: "Not specified",
          dependsOn: "Nothing specified",
          blocks: "Nothing specified",
        };

        index++;
        while (index < lines.length && !/^\d+\./.test(lines[index])) {
          const detailLine = lines[index].trim();
          let rendered = false;

          for (const label of labels) {
            if (detailLine.startsWith(label + ":")) {
              const value = detailLine.slice(label.length + 1).trim();

              if (label === "Task") {
                row.task = value;
              } else if (label === "When") {
                row.when = value;
              } else if (label === "If missed") {
                row.ifMissed = value;
              } else if (label === "Depends on") {
                row.dependsOn = value;
              } else if (label === "Blocks") {
                row.blocks = value;
              }

              rendered = true;
              break;
            }
          }

          index++;
        }

        rows.push(row);
      } else {
        index++;
      }
    }

    const htmlRows = rows.map((row, rowIndex) => `
      <tr>
        <td class="action-col-num">${rowIndex + 1}</td>
        <td class="action-col-task">
          <span class="priority-dot ${row.priorityClass}"></span>
          <strong>${escapeHtml(row.task)}</strong>
        </td>
        <td>${escapeHtml(row.owner)}</td>
        <td>${escapeHtml(row.when)}</td>
        <td>${escapeHtml(row.ifMissed)}</td>
        <td>${escapeHtml(row.dependsOn)}</td>
        <td>${escapeHtml(row.blocks)}</td>
      </tr>
    `).join("");

    const html = `<div class="action-table-wrap">
                    <table class="action-table">
                      <thead>
                        <tr>
                          <th>#</th>
                          <th>Task</th>
                          <th>Owner</th>
                          <th>When</th>
                          <th>If Missed</th>
                          <th>Depends On</th>
                          <th>Blocks</th>
                        </tr>
                      </thead>
                      <tbody>${htmlRows}</tbody>
                    </table>
                  </div>`;

    document.getElementById("actionBody").innerHTML = html;
    show(document.getElementById("actionCard"));
  }

  if (sections.start.length) {
    let html = "";
    let number = 0;

    for (const line of sections.start) {
      const cleanLine = line.replace(/^\d+\.\s*/, "").trim();
      if (!cleanLine) continue;

      number++;
      html += `<div class="next-item">
                 <span class="next-num">${number}.</span>
                 <span>${escapeHtml(cleanLine)}</span>
               </div>`;
    }

    document.getElementById("startBody").innerHTML = html;
    show(document.getElementById("startCard"));
  }

  if (sections.missing.length) {
    const missingText = sections.missing.join(" ").trim();
    const normalizedMissing = missingText.toLowerCase();
    const nothingMissing =
      normalizedMissing.startsWith("none - document contained sufficient information") ||
      normalizedMissing.startsWith("none — document contained sufficient information") ||
      normalizedMissing === "none";

    if (!nothingMissing) {
      let html = "";
      for (const line of sections.missing) {
        const cleanLine = line.replace(/^(?:\u2192|->|-)\s*/, "").trim();
        if (cleanLine) {
          html += `<div class="missing-row">${escapeHtml(cleanLine)}</div>`;
        }
      }

      document.getElementById("missingBody").innerHTML = html;
      show(document.getElementById("missingCard"));
    }
  }
}

// Upload and process document.
processBtn.addEventListener("click", async () => {
  if (!selectedFile) return;

  hide(uploadSection);
  show(loadingSection);
  startStepAnimation();

  const formData = new FormData();
  formData.append("file", selectedFile);

  try {
    const response = await fetch("/upload", {
      method: "POST",
      body: formData,
    });
    const data = await response.json();
    stopStepAnimation();

    if (!response.ok || data.error) {
      alert("Error: " + (data.error || "Something went wrong"));
      resetToUpload();
      return;
    }

    currentSessionId = data.session_id;
    renderBriefing(data.briefing);

    statusBadge.className = "badge";
    statusBadge.textContent = data.status === "partial" ? "Partial" : "Complete";
    if (data.status === "partial") {
      statusBadge.classList.add("partial");
    }

    show(downloadBtn);
    hide(loadingSection);
    show(resultsSection);
    setActiveSideLink("#resultsSection");
  } catch (err) {
    stopStepAnimation();
    alert("Network error: " + err.message);
    resetToUpload();
  }
});

// Download DOCX.
downloadBtn.addEventListener("click", async () => {
  try {
    const response = await fetch("/download", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: currentSessionId }),
    });

    if (!response.ok) {
      alert("Download failed");
      return;
    }

    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = url;
    link.download = "action_plan.docx";
    link.click();
    URL.revokeObjectURL(url);
  } catch (err) {
    alert("Download error: " + err.message);
  }
});

// Approve and save output.
approveBtn.addEventListener("click", async () => {
  try {
    const response = await fetch("/approve", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: currentSessionId }),
    });
    const data = await response.json();

    if (!response.ok) {
      alert("Error: " + data.error);
      return;
    }

    document.getElementById("successTitle").textContent = "Action Plan Approved";
    document.getElementById("successMsg").textContent =
      "Saved to your outputs folder.";

    hide(resultsSection);
    show(successSection);
  } catch (err) {
    alert("Error: " + err.message);
  }
});

// Refine with extra user context.
refineBtn.addEventListener("click", () => {
  show(refineBox);
  refineText.focus();
});

regenerateBtn.addEventListener("click", async () => {
  const refinement = refineText.value.trim();

  if (!refinement) {
    alert("Please add context before regenerating.");
    return;
  }

  hide(refineBox);
  show(regenerating);

  try {
    const response = await fetch("/refine", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: currentSessionId,
        refinement,
      }),
    });
    const data = await response.json();
    hide(regenerating);

    if (!response.ok || data.error) {
      alert("Error: " + (data.error || "Something went wrong"));
      show(refineBox);
      return;
    }

    refineText.value = "";
    renderBriefing(data.briefing);

    statusBadge.textContent = "Refined";
    statusBadge.className = "badge refined";
    resultsSection.scrollIntoView({ behavior: "smooth" });
  } catch (err) {
    hide(regenerating);
    alert("Network error: " + err.message);
    show(refineBox);
  }
});

// Reset for a new document.
newDocBtn.addEventListener("click", resetToUpload);

function resetToUpload() {
  currentSessionId = null;
  selectedFile = null;
  fileInput.value = "";
  fileName.textContent = "No file selected";
  processBtn.disabled = true;
  refineText.value = "";
  statusBadge.textContent = "Complete";
  statusBadge.className = "badge";

  hideAllCards();
  hide(downloadBtn);
  hide(refineBox);
  hide(regenerating);
  hide(loadingSection);
  hide(resultsSection);
  hide(successSection);
  show(uploadSection);
  setActiveSideLink("#uploadSection");
}
