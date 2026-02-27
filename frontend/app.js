const API_URL = "http://127.0.0.1:8001/ai/search";

function formatDate(value) {
  if (!value) return "No deadline";
  try {
    const d = new Date(value);
    if (Number.isNaN(d.getTime())) return value;
    return d.toLocaleString();
  } catch {
    return value;
  }
}

function renderFiltersSummary(filters) {
  const el = document.getElementById("filters-summary");
  if (!filters) {
    el.textContent = "";
    return;
  }

  const parts = [];
  if (filters.priority_used || (filters.priority_labels && filters.priority_labels.length)) {
    const p = filters.priority_used || filters.priority_labels[0];
    parts.push(`Priority: ${p}`);
  }
  if (filters.assigned_by) parts.push(`Assigned by: ${filters.assigned_by}`);
  if (filters.assigned_to) parts.push(`Assigned to: ${filters.assigned_to}`);
  if (filters.pod) parts.push(`Pod: ${filters.pod}`);
  if (filters.due) parts.push(`Due: ${filters.due}`);
  if (filters.only_overdue) parts.push("Only overdue");

  el.textContent = parts.length ? parts.join(" · ") : "No specific filters detected";
}

function renderTasks(tasks) {
  const container = document.getElementById("tasks-container");
  container.innerHTML = "";

  if (!tasks || tasks.length === 0) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.textContent = "No tasks found for this query.";
    container.appendChild(empty);
    return;
  }

  tasks.forEach((task) => {
    const card = document.createElement("div");
    card.className = "task-card";

    const title = document.createElement("h2");
    title.className = "task-title";
    title.textContent = task.title || task.name || "(Untitled task)";

    const desc = document.createElement("p");
    desc.className = "task-desc";
    desc.textContent =
      task.description ||
      task.body ||
      task.summary ||
      "No description provided.";

    const meta = document.createElement("div");
    meta.className = "task-meta";

    const assigneeName =
      task.to_user_name ||
      task.assignee ||
      task.owner ||
      task.name ||
      "Unassigned";

    const assignee = document.createElement("span");
    assignee.className = "task-meta-item";
    assignee.textContent = `Assignee: ${assigneeName}`;

    const deadlineRaw =
      task.target_date || task.due_date || task.due || task.deadline;
    const deadline = document.createElement("span");
    deadline.className = "task-meta-item";
    deadline.textContent = `Deadline: ${formatDate(deadlineRaw)}`;

    meta.appendChild(assignee);
    meta.appendChild(deadline);

    card.appendChild(title);
    card.appendChild(desc);
    card.appendChild(meta);

    container.appendChild(card);
  });
}

async function search() {
  const query = document.getElementById("query").value;
  const output = document.getElementById("output");
  const tasksContainer = document.getElementById("tasks-container");

  // Show loading state
  tasksContainer.innerHTML = '<div class="loading">Loading tasks...</div>';
  output.style.display = "none";

  const payload = {
    query: query,
    authToken: "your token",
    project_id: 1,
  };

  try {
    const res = await fetch(API_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    const data = await res.json();

    // Keep raw JSON hidden for debugging if needed
    output.textContent = JSON.stringify(data, null, 2);

    // Extract filters and tasks from response
    const filters = data.filters_used || data.results?.filters_applied;
    const tasks = data.results?.tasks || [];

    renderFiltersSummary({
      ...(filters || {}),
      priority_used: data.results?.priority_used,
    });
    renderTasks(tasks);
  } catch (err) {
    tasksContainer.innerHTML = "";
    output.style.display = "block";
    output.textContent = "Error: " + err.message;
  }
}
