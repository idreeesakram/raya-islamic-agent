# Raya Islamic Agent

**Tool-using agent built for ZaryahPlus — Intern Task, July 2026**  
Author: Idrees Akram | Supervisor: Omar Ahmed

---

## What this is

Raya is an Islamic utility assistant that uses the Groq API's native function-calling interface to answer questions it cannot answer from its own knowledge — Zakat calculations, live prayer times, Hijri/Gregorian date conversions, and Quran verse or hadith lookups.

It is not a chatbot that pattern-matches keywords to functions. It is an **agent**: the model reads the user's request, decides which tools to call and with what arguments, reads the results, and either calls more tools or produces the final answer — all in a loop the code drives explicitly.

---

## Setup

### Prerequisites
- Python 3.11+
- A Groq API key — free at [console.groq.com](https://console.groq.com)

### Install dependencies
```bash
python -m pip install groq streamlit requests
```

### Run
```bash
cd raya-agent
python -m streamlit run app.py
```

Set your key as an environment variable before running:

```powershell
# Windows PowerShell
$env:GROQ_API_KEY = "your-key-here"
python -m streamlit run app.py
```

The app opens at `http://localhost:8501`. You can also paste the key directly into the sidebar.

---

## Model and APIs used

| Component | Choice |
|---|---|
| Model | `qwen/qwen3.6-27b` (Groq, native function calling) |
| Prayer times | [Aladhan API](https://aladhan.com/prayer-times-api) — free, no key required |
| Date conversion | [Aladhan calendar API](https://aladhan.com/calendar-api) — same service |
| Quran verses | [Al-Quran Cloud API](https://alquran.cloud/api) — free, no key required |
| Hadith | Curated offline index of authenticated hadith (fabrication-safe) |
| Zakat | Pure computation — no external API needed |

---

## Tools

The agent has four tools:

1. **`calculate_zakat`** — takes any combination of asset fields (cash, gold grams, silver grams, investments, receivables, debts) and computes Zakat owed at 2.5% against the gold or silver nisab threshold. Pure Python, deterministic.

2. **`get_prayer_times`** — takes a city, country, and optional date/method. Calls Aladhan's `/timingsByCity` endpoint and returns the five fard prayers plus Sunrise. Returns a structured error if the city is not recognised.

3. **`convert_date`** — converts either Gregorian→Hijri or Hijri→Gregorian via Aladhan's `/gToH` and `/hToG` endpoints. The direction is passed as an enum so the model cannot call it ambiguously.

4. **`lookup_reference`** — fetches a Quran ayah via Al-Quran Cloud API, or retrieves a hadith from a curated offline index. The hadith index is intentionally limited: if a topic is not found, the tool returns `not_found: true`. The agent is instructed (via system prompt) and the tool itself is designed to never fabricate religious text.

---

## How the agent decides when to stop

Each turn, after dispatching any tool calls, the loop checks `message.tool_calls` on the model's response. The loop stops under one of three conditions:

1. **No tool calls in the response** — the model returned a plain text reply with no further function calls. This is the normal exit. The loop extracts the text as the final answer and stops.

2. **`MAX_TURNS` reached (10 turns)** — a hard safety cap prevents infinite loops. If hit, the agent tells the user it could not complete the request and asks them to rephrase.

3. **Unhandled exception** — any error that escapes the try/except in `run_agent()` is caught by the Streamlit UI and shown as an agent error.

The key insight: **the model signals completion by returning no tool calls**. As long as the response contains function calls, there is more work to do and the loop continues feeding results back. Once the model has everything it needs, it stops calling tools and writes the final answer.

---

## What happens when a tool fails

Every tool returns a plain dict. If something goes wrong, that dict contains an `"error"` key with a human-readable message. The tool never raises an exception to the agent loop — it catches and converts them internally.

When the model receives a tool result containing `"error"`, it reads the message and decides what to do: try a different input, call a different tool, or tell the user what went wrong and why. The system prompt instructs it to explain failures honestly rather than work around them silently.

The agent loop also wraps each `dispatch_tool()` call in a `try/except` as a second safety net, so that an unexpected Python exception (e.g. a network library crash) is also caught and returned as a structured error — the loop never crashes on a tool failure.

Tool failures are recorded in the trace with `error: True` so they are visible in the trace panel.

---

## Project structure

```
raya-agent/
├── app.py              # Streamlit UI — chat + trace panel
├── agent.py            # Agent loop (plan → act → observe)
├── tool_schemas.py     # Tool descriptions passed to the Groq API
├── tools/
│   ├── __init__.py
│   ├── zakat_calculator.py   # Pure computation
│   ├── prayer_times.py       # Aladhan API
│   ├── date_converter.py     # Aladhan calendar API
│   └── reference_lookup.py   # Al-Quran Cloud + offline hadith index
└── README.md
```

---

## Fabrication policy

This is non-negotiable for anything wearing Raya's name:

- The agent's **system prompt** explicitly prohibits fabricating Quran verses, hadith, prayer times, and Zakat figures.
- The **hadith tool** returns `not_found` rather than inventing text. The index is limited on purpose.
- The **Quran tool** returns a 404-style error if the surah/ayah doesn't exist.
- The **prayer times tool** returns a structured error if the city is unrecognised — it will not return a made-up time.
- The **Zakat tool** returns an error if it lacks the price data to compute accurately, rather than guessing.

Defense in depth: both the system prompt and the individual tools enforce the no-fabrication rule.

---

## Trace

Every run produces an `AgentTrace` object containing:
- The user's message
- Each tool call: name, inputs (as the model supplied them), result (as returned), duration in ms, error flag
- The final answer
- Number of turns and stop reason

The trace panel in the Streamlit UI shows this for every run, with the most recent expanded by default. A run with no tool calls (model answered from knowledge) is noted explicitly.

---

*ZaryahPlus Internal | Intern Task — The Tool-Using Agent v1 | July 2026*