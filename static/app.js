let threadId = "web-" + Date.now();
const messages = document.getElementById("messages");
const itineraryBox = document.getElementById("itinerary");
const form = document.getElementById("chat-form");
const input = document.getElementById("chat-input");
const sendBtn = document.getElementById("send-btn");

document.getElementById("new-session").onclick = () => {
  threadId = "web-" + Date.now();
  messages.innerHTML = '<div class="msg assistant">新对话已开始。想去哪玩？</div>';
  itineraryBox.innerHTML = '<p class="empty">行程会显示在这里</p>';
};

function addMsg(role, html) {
  const div = document.createElement("div");
  div.className = "msg " + role;
  div.innerHTML = html;
  messages.appendChild(div);
  messages.scrollTop = messages.scrollHeight;
  return div;
}

function esc(s) {
  return String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
}

function renderTrace(lines) {
  if (!lines || !lines.length) return "";
  return '<details class="trace"><summary>Agent工作过程</summary>' +
    lines.map(l => `<div>· ${esc(l)}</div>`).join("") + "</details>";
}

function renderItinerary(it) {
  if (!it || it.error) {
    itineraryBox.innerHTML = `<p class="empty">${esc(it?.error || "本轮没有生成行程")}</p>`;
    return;
  }
  let html = `<div class="it-head"><h2>${esc(it.city)} · ${esc(it.days)}天行程</h2><p>${esc(it.summary)}</p></div>`;
  for (const day of it.daily || []) {
    const rain = /雨|雪/.test(day.weather || "");
    html += `<div class="day-card"><h3>Day ${esc(day.day)} <span class="badge">${esc(day.date)}</span>` +
      `<span class="badge${rain ? " rain" : ""}">${esc(day.weather)}</span></h3>` +
      `<div class="theme">主题：${esc(day.theme)}</div>`;
    for (const item of day.items || []) {
      html += `<div class="item"><div class="period">${esc(item.period)}</div>` +
        `<div class="name">${esc(item.name)}</div><div class="addr">${esc(item.address)}</div>` +
        `<div class="reason">${esc(item.reason)}</div></div>`;
    }
    html += "</div>";
  }
  if (it.tips?.length) {
    html += '<div class="tips"><h3>出行提示</h3><ul>' +
      it.tips.map(t => `<li>${esc(t)}</li>`).join("") + "</ul></div>";
  }
  itineraryBox.innerHTML = html;
}

form.onsubmit = async (e) => {
  e.preventDefault();
  const text = input.value.trim();
  if (!text) return;
  input.value = "";
  addMsg("user", esc(text));
  const pending = addMsg("assistant", "Agent 工作中…（收集景点与天气约需20秒）");
  sendBtn.disabled = true;
  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ thread_id: threadId, message: text }),
    });
    const data = await res.json();
    if (data.clarify) {
      pending.innerHTML = esc(data.clarify) + renderTrace(data.trace);
    } else {
      pending.innerHTML = "行程已生成，见右侧面板。" + renderTrace(data.trace);
      renderItinerary(data.itinerary);
    }
  } catch (err) {
    pending.innerHTML = "请求失败：" + esc(err.message);
  }
  sendBtn.disabled = false;
  input.focus();
};