const labels = {
  available: "目前有貨",
  unavailable: "目前無貨",
  unknown: "待確認",
};

function text(elementId, value) {
  document.getElementById(elementId).textContent = value;
}

function displayTime(value) {
  if (!value) return "尚未檢查";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "時間資料無效";
  return new Intl.DateTimeFormat("zh-TW", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "Asia/Taipei",
  }).format(date);
}

function statusLabel(status) {
  return labels[status] || labels.unknown;
}

function renderLatest(record) {
  const status = labels[record.status] ? record.status : "unknown";
  text("status-label", statusLabel(status));
  text("status-message", record.message || "尚無檢查說明。");
  text("checked-at", displayTime(record.checked_at_utc));
  document.getElementById("status-dot").className = `status-dot ${status}`;
  const priceRow = document.getElementById("price-row");
  if (record.price) {
    text("price", record.price);
    priceRow.classList.remove("hidden");
  } else {
    priceRow.classList.add("hidden");
  }
}

function renderHistory(checks) {
  const rows = document.getElementById("history-rows");
  const entries = Array.isArray(checks) ? [...checks].reverse() : [];
  text("record-count", `${entries.length} 筆紀錄`);
  if (!entries.length) {
    rows.innerHTML = '<tr><td colspan="3" class="empty-state">尚無檢查紀錄。</td></tr>';
    return;
  }
  rows.replaceChildren(...entries.map((record) => {
    const row = document.createElement("tr");
    const time = document.createElement("td");
    time.textContent = displayTime(record.checked_at_utc);
    const resultCell = document.createElement("td");
    const result = document.createElement("span");
    const status = labels[record.status] ? record.status : "unknown";
    result.className = `result ${status}`;
    result.textContent = statusLabel(status);
    resultCell.append(result);
    const message = document.createElement("td");
    message.className = "message-cell";
    message.textContent = record.message || "—";
    row.append(time, resultCell, message);
    return row;
  }));
}

async function loadStatus() {
  try {
    const [statusResponse, historyResponse] = await Promise.all([
      fetch(`data/status.json?t=${Date.now()}`, { cache: "no-store" }),
      fetch(`data/history.json?t=${Date.now()}`, { cache: "no-store" }),
    ]);
    if (!statusResponse.ok || !historyResponse.ok) throw new Error("狀態資料暫時無法載入");
    const [status, history] = await Promise.all([statusResponse.json(), historyResponse.json()]);
    renderLatest(status);
    renderHistory(history.checks);
  } catch {
    text("status-label", "暫時無法載入");
    text("status-message", "狀態資料讀取失敗，請稍後重新整理。");
    text("checked-at", "—");
    document.getElementById("status-dot").className = "status-dot unknown";
  }
}

loadStatus();
