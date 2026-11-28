/*
  Browser mirror of ytsum/gemini.py and ytsum/local.py.

  `pixi run web` injects the prompt and the model defaults from prompts.py, so
  the CLI and this page always use the same prompt and the same payload.
*/

const SYSTEM_PROMPT = "__SYSTEM_PROMPT__";
const LOCAL_MODEL = "__LOCAL_MODEL__";
const LOCAL_BASE_URL = "__LOCAL_BASE_URL__";
const GEMINI_MODEL = "__GEMINI_MODEL__";
const MAX_CHARS = __MAX_CHARS__;
const GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models";
const ORIGIN = location.origin;

function truncate(text, maxChars) {
  if (!text || text.length <= maxChars) return { text: text, dropped: 0 };
  const head = Math.floor(maxChars * 4 / 5);
  const tail = maxChars - head;
  const cut = text.slice(0, head) + "\n[... middle omitted ...]\n" + text.slice(-tail);
  return { text: cut, dropped: text.length - cut.length };
}

function splitChunks(text, chunkChars) {
  const chunks = [];
  let start = 0;
  while (start < text.length) {
    let end = Math.min(start + chunkChars, text.length);
    if (end < text.length) {
      const cut = text.lastIndexOf(". ", end);
      if (cut > start) end = cut + 2;
    }
    const piece = text.slice(start, end).trim();
    if (piece) chunks.push(piece);
    start = end;
  }
  return chunks;
}

function userPrompt(transcript, maxChars) {
  return truncate(transcript, maxChars).text;
}

function geminiPayload(transcript, model, maxChars) {
  return {
    contents: [{ role: "user", parts: [{ text: userPrompt(transcript, maxChars) }] }],
    systemInstruction: { parts: [{ text: SYSTEM_PROMPT }] },
    generationConfig: { temperature: 0.2, maxOutputTokens: 1200 },
  };
}

function localPayload(transcript, model, maxChars) {
  return {
    model: model,
    messages: [
      { role: "system", content: SYSTEM_PROMPT },
      { role: "user", content: userPrompt(transcript, maxChars) },
    ],
    temperature: 0.2,
    max_tokens: 3000,
  };
}

async function request(url, payload) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(`request failed (${response.status}): ${(await response.text()).slice(0, 300)}`);
  }
  return response.json();
}

function callModel(transcript, backend, model, baseUrl, key, maxChars) {
  if (backend === "gemini") {
    return request(`${GEMINI_API_BASE}/${model}:generateContent?key=${encodeURIComponent(key)}`, geminiPayload(transcript, model, maxChars))
      .then((data) => {
        const candidate = (data.candidates || [])[0];
        if (!candidate) throw new Error(data.promptFeedback?.blockReason || "Gemini returned no answer");
        return (candidate.content?.parts || []).map((part) => part.text || "").join("");
      });
  }
  return request(`${baseUrl}/chat/completions`, localPayload(transcript, model, maxChars)).then((data) => {
    const choice = (data.choices || [])[0];
    if (!choice || !choice.message || !choice.message.content) {
      throw new Error(`the model returned no answer (${(choice || {}).finish_reason || "unknown"})`);
    }
    return choice.message.content;
  });
}

async function summarize(transcript, backend, model, baseUrl, key, maxChars) {
  if (transcript.length <= maxChars) {
    return parseSummary(await callModel(transcript, backend, model, baseUrl, key, maxChars), 0);
  }

  const parts = splitChunks(transcript, maxChars);
  const partials = [];
  for (const part of parts) {
    partials.push(parseSummary(await callModel(part, backend, model, baseUrl, key, maxChars), 0));
  }

  const notes = partials
    .map((part, index) => `Part ${index + 1} of ${partials.length}: ${part.tldr}\n` + part.key_points.map((p) => `- ${p}`).join("\n"))
    .join("\n\n");

  return parseSummary(await callModel(notes, backend, model, baseUrl, key, maxChars), parts.length);
}

function parseSummary(text, chunks) {
  const cleaned = text.trim().replace(/^```json/, "").replace(/^```/, "").replace(/```$/, "").trim();
  try {
    const data = JSON.parse(cleaned);
    return {
      tldr: data.tldr || "",
      key_points: (data.key_points || []).filter(Boolean),
      topics: (data.topics || []).filter(Boolean),
      filler: data.filler || "",
      chunks: chunks,
      raw: text,
    };
  } catch (error) {
    return { tldr: cleaned, key_points: [], topics: [], filler: "", chunks: chunks, raw: text };
  }
}

function parseCaptions(text) {
  const lines = [];
  let previous = "";
  for (const raw of text.split("\n")) {
    const line = raw.trim();
    if (!line) continue;
    if (/^(WEBVTT|Kind:|Language:|NOTE)/i.test(line)) continue;
    if (line.includes("-->") || /^\d+$/.test(line)) continue;
    const clean = line.replace(/<[^>]+>/g, "");
    if (clean && clean !== previous) {
      lines.push(clean);
      previous = clean;
    }
  }
  return lines.join(" ");
}

let lastSummary = null;

function markdown(summary) {
  const parts = [
    `## TL;DR\n${summary.tldr}`,
    summary.key_points.length ? `## Key points\n${summary.key_points.map((p) => `- ${p}`).join("\n")}` : "",
    summary.topics.length ? `Topics: ${summary.topics.join(", ")}` : "",
    summary.filler ? `Filler: ${summary.filler}` : "",
  ].filter(Boolean);
  return parts.join("\n\n");
}

function connectionError(error, baseUrl) {
  return `The page could not reach ${baseUrl}.

Start the model server, and make it accept this page (${ORIGIN}):
Splash: --allowed-origin ${ORIGIN}
Ollama: OLLAMA_ORIGINS=${ORIGIN}
llama.cpp: --cors-origins ${ORIGIN}`;
}

const form = document.getElementById("form");
const status = document.getElementById("status");
const result = document.getElementById("result");
const checkStatus = document.getElementById("checkStatus");

function settings() {
  return {
    backend: localStorage.getItem("ytsuum.backend") || "local",
    baseUrl: localStorage.getItem("ytsuum.baseUrl") || LOCAL_BASE_URL,
    model: localStorage.getItem("ytsuum.model") || LOCAL_MODEL,
    key: localStorage.getItem("ytsuum.key") || "",
    maxChars: Number(localStorage.getItem("ytsuum.maxChars") || MAX_CHARS),
  };
}

function saveSettings() {
  localStorage.setItem("ytsuum.backend", form.backend.value);
  localStorage.setItem("ytsuum.baseUrl", form.baseUrl.value);
  localStorage.setItem("ytsuum.model", form.model.value);
  localStorage.setItem("ytsuum.key", form.key.value);
  localStorage.setItem("ytsuum.maxChars", form.maxChars.value);
}

function show(statusElement, message, kind) {
  statusElement.textContent = message;
  statusElement.className = "status " + (kind || "");
}

async function checkConnection() {
  const backend = form.backend.value;
  const baseUrl = form.baseUrl.value.trim();
  if (backend === "gemini") {
    show(checkStatus, "Gemini does not need a check. Put a key in the field.", "ok");
    return;
  }

  show(checkStatus, "Checking " + baseUrl + " …");
  try {
    const response = await fetch(`${baseUrl}/models`);
    const data = await response.json();
    const models = (data.data || data.models || []).map((model) => model.id || model.name);
    if (!models.length) {
      show(checkStatus, "The server answered but listed no models.", "error");
      return;
    }
    form.model.value = models[0];
    show(checkStatus, `Connected. ${models.length} model(s): ${models.join(", ")}`, "ok");
  } catch (error) {
    show(checkStatus, connectionError(error, baseUrl), "error");
  }
}

form.file.addEventListener("change", () => {
  const file = form.file.files[0];
  if (!file) return;
  file.text().then((text) => {
    const parsed = file.name.endsWith(".vtt") || file.name.endsWith(".srt") ? parseCaptions(text) : text;
    form.transcript.value = parsed;
    show(status, `Loaded ${file.name}: ${parsed.length} characters`);
  });
});

form.backend.addEventListener("change", () => {
  form.model.value = form.backend.value === "local" ? LOCAL_MODEL : GEMINI_MODEL;
  checkConnection();
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  show(status, "Summarizing …");
  form.querySelector("#summarize").disabled = true;

  try {
    const transcript = form.transcript.value.trim();
    if (!transcript) throw new Error("Paste a transcript or choose a caption file.");
    if (form.backend.value === "gemini" && !form.key.value.trim()) throw new Error("Add a Gemini key, or switch to the local model.");

    const summary = await summarize(
      transcript,
      form.backend.value,
      form.model.value.trim(),
      form.baseUrl.value.trim(),
      form.key.value.trim(),
      Number(form.maxChars.value),
    );

    lastSummary = summary;
    document.getElementById("tldr").textContent = summary.tldr;
    const points = document.getElementById("points");
    points.innerHTML = "";
    summary.key_points.forEach((point) => {
      const item = document.createElement("li");
      item.textContent = point;
      points.appendChild(item);
    });
    document.getElementById("topics").textContent = summary.topics.length ? "Topics: " + summary.topics.join(", ") : "";
    document.getElementById("filler").textContent = summary.filler;
    document.getElementById("meta").textContent =
      `${transcript.length} characters, model ${form.model.value} via ${form.backend.value}` +
      (summary.chunks ? `, summarized in ${summary.chunks} parts` : "");
    document.getElementById("rawText").textContent = summary.raw;
    result.hidden = false;
    status.textContent = "";
    saveSettings();
  } catch (error) {
    const networkFailure = error instanceof TypeError || /fetch|NetworkError|origin/i.test(error.message);
    show(status, networkFailure ? connectionError(error, form.baseUrl.value) : error.message, "error");
  } finally {
    form.querySelector("#summarize").disabled = false;
  }
});

document.getElementById("check").addEventListener("click", checkConnection);

document.getElementById("copy").addEventListener("click", async () => {
  if (!lastSummary) return;
  await navigator.clipboard.writeText(markdown(lastSummary));
  show(status, "Copied.");
});

document.getElementById("download").addEventListener("click", () => {
  if (!lastSummary) return;
  const blob = new Blob([markdown(lastSummary)], { type: "text/markdown" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = "summary.md";
  link.click();
});

const saved = settings();
form.backend.value = saved.backend;
form.baseUrl.value = saved.baseUrl;
form.model.value = saved.model;
form.key.value = saved.key;
form.maxChars.value = saved.maxChars;
