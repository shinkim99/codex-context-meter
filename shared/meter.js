"use strict";

const byId = (id) => document.getElementById(id);
const endpoint = (action) => location.pathname + action;
const product = byId("title").textContent;
const text = {
  en: {
    title: product, input: "Latest input", capacity: "Effective limit", threshold: "80% reference line",
    remaining: "Effective context remaining", toReference: "Until the 80% reference line", aboveReference: "Above the 80% reference line",
    measured: "Measured", stop: "Stop meter", tokens: "tokens",
    waiting: "Waiting for a recorded token count and context limit…",
    unavailable: "The local meter is unavailable. Reopen it to resume.",
    stopped: "Meter stopped. You can close this tab.", unconfirmed: "The meter did not respond. You can close this tab.",
  },
  ko: {
    title: product.split(" Context Meter")[0] + " 컨텍스트", input: "최근 입력", capacity: "실효 한도", threshold: "80% 기준선",
    remaining: "실효 한도까지 남은 토큰", toReference: "80% 기준선까지 남은 토큰", aboveReference: "80% 기준선 초과 토큰",
    measured: "측정 시각", stop: "표시 종료", tokens: "토큰",
    waiting: "토큰 수와 컨텍스트 한도 측정 대기 중…",
    unavailable: "로컬 표시가 연결되지 않았습니다. 다시 열어주세요.",
    stopped: "표시를 종료했습니다. 이 탭을 닫으세요.", unconfirmed: "표시가 응답하지 않습니다. 이 탭을 닫으세요.",
  },
};
text.both = Object.fromEntries(Object.keys(text.en).map((key) => [key, text.ko[key] + " · " + text.en[key]]));

let language = document.documentElement.dataset.language;
let timer;
let stopped = false;
let state = "waiting";
let data;

function render() {
  const labels = text[language];
  const locale = language === "ko" ? "ko-KR" : "en-US";
  const number = new Intl.NumberFormat(locale);
  document.documentElement.lang = language === "ko" ? "ko" : "en";
  document.title = labels.title;
  byId("title").textContent = labels.title;
  byId("stop").textContent = labels.stop;
  byId("measurement").hidden = state !== "measured";
  byId("message").textContent = state === "measured" ? "" : labels[state];
  if (state !== "measured") return;
  byId("percent").textContent = data.percent;
  byId("bar").max = data.capacity;
  byId("bar").value = Math.min(data.input, data.capacity);
  for (const field of ["input", "capacity", "threshold"]) {
    byId(field + "-label").textContent = labels[field];
    byId(field).textContent = number.format(data[field]) + " " + labels.tokens;
  }
  const toReference = data.threshold - data.input;
  byId("remaining-label").textContent = labels.remaining;
  byId("remaining").textContent = number.format(Math.max(0, data.capacity - data.input)) + " " + labels.tokens;
  byId("to-reference-label").textContent = toReference < 0 ? labels.aboveReference : labels.toReference;
  byId("to-reference").textContent = number.format(Math.abs(toReference)) + " " + labels.tokens;
  byId("measured-label").textContent = labels.measured;
  byId("time").dateTime = data.measuredAt;
  const formatter = new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short" });
  byId("time").textContent = formatter.format(new Date(data.measuredAt));
}

async function refresh() {
  try {
    const response = await fetch(endpoint("usage"), { cache: "no-store" });
    if (!response.ok) throw new Error("Meter unavailable");
    const latest = await response.json();
    if (stopped) return;
    data = latest;
    state = latest.status;
    render();
  } catch {
    if (!stopped) {
      state = "unavailable";
      render();
    }
  } finally {
    if (!stopped) timer = setTimeout(refresh, 2000);
  }
}

byId("language").value = language;
byId("language").addEventListener("change", ({ target }) => {
  language = target.value;
  render();
});

byId("stop").addEventListener("click", async () => {
  stopped = true;
  clearTimeout(timer);
  byId("stop").disabled = true;
  try {
    const response = await fetch(endpoint("close"), { method: "POST" });
    if (!response.ok) throw new Error("Stop was not confirmed");
    state = "stopped";
  } catch {
    state = "unconfirmed";
  }
  render();
});

render();
refresh();
