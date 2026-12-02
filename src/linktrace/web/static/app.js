"use strict";

const $ = id => document.getElementById(id);
const labels = {revenue: "Revenue", operating_cash_flow: "Operating cash flow"};
let answer, graphRequest = 0, evidenceRequest = 0, researchPending = false;
const followUp = "For the second one, what changed in operations? Use official filings only.";

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function button(text, action, className) {
  const node = el("button", text, className);
  node.type = "button";
  node.addEventListener("click", action);
  return node;
}

async function api(path, body) {
  const response = await fetch(path, body === undefined ? {} : {
    method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || "The request failed.");
  return data;
}

function formatNumber(value) {
  const [integral, fraction] = value.split(".");
  return integral.replace(/\B(?=(\d{3})+(?!\d))/g, ",") + (fraction ? "." + fraction : "");
}

function renderAnswer(result) {
  answer = result;
  $("submit-report").disabled = false;
  const {ranking, ranking_metric} = result.context;
  $("ranking").textContent = ranking.length ?
    `${labels[ranking_metric]} CAGR ranking · ${ranking.map(id => result.company_names[id] || id).join(" → ")}` : "";
  ++graphRequest;
  ++evidenceRequest;
  $("results").hidden = false;
  $("follow").hidden = result.context.ranking.length < 2;
  const {context, financials} = result;
  const missing = financials.series.flatMap(row => row.facts).filter(fact => fact.status !== "ok").length;
  $("coverage").textContent = `${context.years.map(year => "FY" + year).join(" · ")}  /  Captured ${financials.snapshot.captured_at}  /  ${missing} missing cells`;
  $("inherited").hidden = !result.inherited;
  $("inherited").textContent = `Inherited the original ranking, companies, fiscal years, and snapshot. Showing ${result.selected_companies.map(id => result.company_names[id]).join(", ")} using official filings only.`;
  const head = el("tr");
  for (const label of ["Company / metric", ...context.years.map(year => "FY" + year), "CAGR"]) head.append(el("th", label));
  $("table-head").replaceChildren(head);
  $("table-body").replaceChildren(...financials.series.map(row => {
    const tr = el("tr"), company = el("td", result.company_names[row.company_id], "number");
    company.append(el("span", labels[row.metric_id], "metric"));
    tr.append(company);
    for (const fact of row.facts) {
      const td = el("td");
      if (fact.status === "ok") {
        td.append(button(formatNumber(fact.value_decimal), () => openEvidence(fact.evidence_ids[0]), "text-button number"),
          el("span", `${fact.currency} ${fact.unit}`, "metric"));
      } else td.append(el("span", fact.status === "missing" ? "Missing — outside snapshot" : "Invalid", "metric"));
      tr.append(td);
    }
    const change = row.changes.cagr;
    const growth = el("td", change.status === "ok" ? formatNumber(Number(change.value_decimal).toFixed(2)) + "%" : "Not calculable", "number");
    if (change.reason) growth.title = change.reason;
    tr.append(growth);
    return tr;
  }));
  $("draft-status").textContent = result.draft.message;
  $("claims").replaceChildren(...result.claims.map(claim => {
    const article = el("div", undefined, "claim");
    article.append(el("span", claim.kind, "claim-kind"), document.createTextNode(claim.text));
    if (claim.scope_note) article.append(el("span", claim.scope_note, "metric"));
    for (const id of claim.evidence_ids) article.append(button(id, () => openEvidence(id), "text-button"));
    return article;
  }));
  $("gaps").hidden = !result.gaps.length;
  $("gaps").querySelector("ul").replaceChildren(...result.gaps.map(gap => el("li", gap)));
  $("evidence-content").replaceChildren();
  $("evidence-list").replaceChildren(...result.evidence.hits.map(item =>
    button(item.title, () => openEvidence(item.evidence_id), "evidence-list-button")));
  renderGraph(result.graph);
}

function renderGraph(graph, focused = false) {
  $("back-graph").hidden = !focused;
  $("graph-count").textContent = `${graph.nodes.length} nodes · ${Object.keys(graph.relationships).length} relationships`;
  $("cypher").textContent = graph.query.cypher;
  $("params").textContent = JSON.stringify(graph.query.params, null, 2);
  const nodes = new Map(graph.nodes.map(node => [node.id, node]));
  const priority = ["peer", "person mentioned", "reported facts", "topic", "event"];
  const order = name => priority.includes(name) ? priority.indexOf(name) : priority.length;
  const paths = [...graph.paths].sort((a, b) => order(a.name) - order(b.name));
  const lines = [];
  for (const path of paths) {
    const line = el("div", undefined, "path");
    for (const [index, id] of path.nodes.entries()) {
      const node = nodes.get(id);
      const label = node.name || node.title || node.label ||
        `${labels[node.metric_id] || node.metric_id} FY${node.fiscal_period}`;
      const className = "node " + node.kind.toLowerCase();
      let item;
      if (["Person", "Topic", "Event"].includes(node.kind)) {
        item = button(label, () => openFocus(node.kind.toLowerCase(), id), className);
      } else if (node.kind === "Evidence" || (node.kind === "Fact" && node.evidence_ids.length)) {
        item = button(label, () => openEvidence(node.kind === "Evidence" ? id : node.evidence_ids[0]), className);
      } else item = el("span", label, className);
      item.title = node.kind + " · " + label;
      line.append(item);
      if (index < path.edges.length) {
        const relationship = graph.relationships[path.edges[index]];
        line.append(el("span", relationship.source === id ? relationship.type + " →" : "← " + relationship.type, "edge"));
      }
    }
    lines.push(line);
  }
  $("graph").replaceChildren(...lines);
}

async function openFocus(kind, id) {
  const request = ++graphRequest;
  try {
    const graph = await api(`/api/graph/${kind}/${encodeURIComponent(id)}`);
    if (request === graphRequest) renderGraph(graph, true);
  } catch (error) {
    if (request === graphRequest) $("status").textContent = error.message;
  }
}

async function openEvidence(id) {
  const request = ++evidenceRequest;
  $("evidence-content").replaceChildren(el("p", "Opening filing evidence…", "evidence-meta"));
  try {
    const item = await api("/api/evidence/" + encodeURIComponent(id));
    if (request !== evidenceRequest) return;
    const card = el("article", undefined, "evidence-item");
    card.append(el("h4", item.title), el("p", item.excerpt),
      el("p", `${item.filing.title} · ${item.section || item.locator} · captured ${item.captured_at}`, "evidence-meta"));
    if (item.locator_note) card.append(el("p", item.locator_note));
    const url = new URL(item.source_url);
    if (["https:", "http:"].includes(url.protocol)) {
      const link = el("a", "Open original SEC filing ↗", "source-link");
      link.href = url.href;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      card.append(link);
    }
    $("evidence-content").replaceChildren(card);
  } catch (error) {
    if (request === evidenceRequest) $("evidence-content").replaceChildren(el("p", error.message));
  }
}

async function research() {
  if (researchPending || !$("question").value.trim()) return;
  researchPending = true;
  $("ask").disabled = true;
  $("follow").disabled = true;
  $("status").textContent = "Resolving companies and tracing filings…";
  try {
    const result = await api("/api/ask", {question: $("question").value, run_id: answer?.run_id});
    if (result.status === "clarification") $("status").textContent = result.clarification.message;
    else {
      renderAnswer(result);
      $("status").textContent = "";
    }
  } catch (error) {
    $("status").textContent = error.message;
  } finally {
    researchPending = false;
    $("ask").disabled = false;
    $("follow").disabled = false;
  }
}

$("ask-form").addEventListener("submit", event => { event.preventDefault(); research(); });
$("follow").addEventListener("click", () => { $("question").value = followUp; research(); });
$("back-graph").addEventListener("click", () => { ++graphRequest; renderGraph(answer.graph); });

let reportPoll;
async function refreshReports() {
  clearTimeout(reportPoll);
  try {
    const reports = await api("/api/reports");
    const rows = reports.map(job => {
      const row = el("div", undefined, "report-row");
      row.append(el("strong", job.state), el("span", job.failure || job.progress),
        el("small", new Date(job.created_at).toLocaleString()));
      if (job.state === "queued" || job.state === "running") {
        row.append(button("Cancel", async () => {
          try {
            await api(`/api/reports/${job.id}/cancel`, {});
            await refreshReports();
          } catch (error) { $("report-status").textContent = error.message; }
        }));
      } else if (job.state === "completed") {
        const path = `/api/reports/${job.id}/markdown`;
        const download = el("a", "Download Markdown");
        download.href = path;
        row.append(button("Open report", async () => {
          try {
            const response = await fetch(path);
            if (!response.ok) throw new Error("The report could not be opened.");
            $("report-preview").textContent = await response.text();
            $("report-preview").hidden = false;
          } catch (error) { $("report-status").textContent = error.message; }
        }), download);
      }
      return row;
    });
    $("report-list").replaceChildren(...rows);
    if (reports.some(job => job.state === "queued" || job.state === "running")) {
      reportPoll = setTimeout(refreshReports, 700);
    }
  } catch (error) { $("report-status").textContent = error.message; }
}

$("submit-report").addEventListener("click", async () => {
  $("submit-report").disabled = true;
  $("report-status").textContent = "Queuing report…";
  try {
    await api("/api/reports", {run_id: answer.run_id, snapshot_version: answer.snapshot_version});
    $("report-status").textContent = "";
    await refreshReports();
  } catch (error) {
    $("report-status").textContent = error.message;
  } finally {
    $("submit-report").disabled = !answer;
  }
});

refreshReports();
