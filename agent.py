"""
Raya Islamic Agent — core agent loop (Groq backend).

Architecture: PLAN → ACT → OBSERVE → repeat or STOP

The model is the brain. It reads the tool schemas, decides which tool to call
and with what arguments, receives the result, and either calls another tool or
produces the final answer. This loop is implemented here from scratch — no
framework wraps it.

Every run produces a Trace object that records:
  - the user's message
  - each tool call (name, inputs, result)
  - the final answer
  - any errors
"""

import json
import time
from dataclasses import dataclass, field
from typing import Any

from groq import Groq

from tools.zakat_calculator import calculate_zakat
from tools.prayer_times import get_prayer_times
from tools.date_converter import gregorian_to_hijri, hijri_to_gregorian
from tools.reference_lookup import get_quran_verse, lookup_hadith


# ---------------------------------------------------------------------------
# Trace datastructures
# ---------------------------------------------------------------------------

@dataclass
class ToolCall:
    tool_name: str
    inputs: dict
    result: Any
    duration_ms: int
    error: bool = False


@dataclass
class AgentTrace:
    user_message: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    final_answer: str = ""
    total_turns: int = 0
    stopped_reason: str = ""  # "end_turn" | "max_turns" | "error"


# ---------------------------------------------------------------------------
# Tool dispatcher
# ---------------------------------------------------------------------------

def dispatch_tool(tool_name: str, tool_input: dict) -> dict:
    """
    Route a tool call from the model to the actual Python function.
    Returns a dict (always JSON-serialisable).
    """
    if tool_name == "calculate_zakat":
        return calculate_zakat(**tool_input)

    elif tool_name == "get_prayer_times":
        return get_prayer_times(**tool_input)

    elif tool_name == "convert_date":
        direction = tool_input.get("direction")
        if direction == "gregorian_to_hijri":
            date = tool_input.get("gregorian_date", "today")
            return gregorian_to_hijri(date)
        elif direction == "hijri_to_gregorian":
            return hijri_to_gregorian(
                day=tool_input.get("hijri_day"),
                month=tool_input.get("hijri_month"),
                year=tool_input.get("hijri_year"),
            )
        else:
            return {"error": f"Unknown conversion direction: '{direction}'"}

    elif tool_name == "lookup_reference":
        lookup_type = tool_input.get("lookup_type")
        if lookup_type == "quran":
            surah = tool_input.get("surah_number")
            ayah = tool_input.get("ayah_number")
            translation = tool_input.get("translation", "en.asad")
            if surah is None or ayah is None:
                return {"error": "surah_number and ayah_number are required for Quran lookup."}
            return get_quran_verse(surah, ayah, translation)
        elif lookup_type == "hadith":
            topic = tool_input.get("hadith_topic", "")
            if not topic:
                return {"error": "hadith_topic is required for hadith lookup."}
            return lookup_hadith(topic)
        else:
            return {"error": f"Unknown lookup_type: '{lookup_type}'"}

    else:
        return {"error": f"Unknown tool: '{tool_name}'. This is a bug in the agent."}


# ---------------------------------------------------------------------------
# Tool schemas (OpenAI-compatible format — Groq uses this)
# ---------------------------------------------------------------------------

GROQ_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "calculate_zakat",
            "description": (
                "Calculates the Zakat owed on a set of assets. Use when the user asks "
                "how much Zakat they owe or whether they are liable. Zakat is 2.5% of "
                "net zakatable assets exceeding the nisab threshold."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "cash_savings": {"type": "number", "description": "Cash in bank accounts and wallets (default 0)."},
                    "gold_grams": {"type": "number", "description": "Gold owned in grams."},
                    "silver_grams": {"type": "number", "description": "Silver owned in grams."},
                    "business_inventory_value": {"type": "number", "description": "Market value of trade inventory."},
                    "receivables": {"type": "number", "description": "Money owed to the user expected to be recovered."},
                    "investments_value": {"type": "number", "description": "Market value of stocks, mutual funds, etc."},
                    "debts_owed_by_you": {"type": "number", "description": "Debts the user owes due within the year."},
                    "currency": {"type": "string", "description": "Currency code e.g. INR, USD. Default INR."},
                    "gold_price_per_gram": {"type": "number", "description": "Current gold price per gram in the currency."},
                    "silver_price_per_gram": {"type": "number", "description": "Current silver price per gram."},
                    "nisab_basis": {"type": "string", "enum": ["gold", "silver"], "description": "'gold' or 'silver'. Default gold."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_prayer_times",
            "description": (
                "Fetches the five daily prayer times for a given city from a live API. "
                "Use when the user asks for prayer times anywhere. Returns error if city not recognised — never guess."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "City name e.g. 'London', 'Chennai'."},
                    "country": {"type": "string", "description": "Country name or ISO code e.g. 'India', 'UK'."},
                    "date": {"type": "string", "description": "Date in DD-MM-YYYY format. Defaults to today."},
                    "method": {"type": "string", "enum": ["MWL", "ISNA", "Egypt", "Makkah", "Karachi", "Tehran", "Jafari"], "description": "Calculation method. Default MWL."},
                },
                "required": ["city", "country"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "convert_date",
            "description": (
                "Converts dates between Gregorian and Hijri (Islamic) calendars. "
                "Use when the user asks what the Hijri date is, or wants to convert a Hijri date to Gregorian."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "direction": {"type": "string", "enum": ["gregorian_to_hijri", "hijri_to_gregorian"], "description": "Which direction to convert."},
                    "gregorian_date": {"type": "string", "description": "Date in DD-MM-YYYY for Gregorian→Hijri. Pass 'today' for today's date."},
                    "hijri_day": {"type": "integer", "description": "Hijri day (1-30) for Hijri→Gregorian."},
                    "hijri_month": {"type": "integer", "description": "Hijri month number (1-12)."},
                    "hijri_year": {"type": "integer", "description": "Hijri year e.g. 1447."},
                },
                "required": ["direction"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "lookup_reference",
            "description": (
                "Retrieves an authentic Quran verse or a curated hadith. "
                "For Quran: provide surah_number and ayah_number. "
                "For hadith: provide hadith_topic as a keyword e.g. 'intention', 'mercy', 'prayer', 'knowledge'. "
                "This tool returns not_found rather than fabricating anything."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "lookup_type": {"type": "string", "enum": ["quran", "hadith"], "description": "'quran' or 'hadith'."},
                    "surah_number": {"type": "integer", "description": "Surah number 1-114. Required for Quran lookup."},
                    "ayah_number": {"type": "integer", "description": "Ayah number within the surah."},
                    "translation": {"type": "string", "description": "Translation edition. Default 'en.asad'."},
                    "hadith_topic": {"type": "string", "description": "Topic keyword for hadith lookup."},
                },
                "required": ["lookup_type"],
            },
        },
    },
]


# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """You are Raya, an Islamic utility assistant built by ZaryahPlus.
You help users with Zakat calculations, prayer times, Islamic calendar dates, and
Quran/Hadith references.

You have four tools available. Use them when the user's request requires real data
you cannot provide from memory — calculations, live prayer times, date conversions,
or textual references.

CRITICAL RULES you must never break:
1. Never fabricate a Quran verse, hadith, Islamic ruling, prayer time, or Zakat amount.
   If a tool returns not_found or an error, say so clearly. Honest uncertainty is always
   better than a confident wrong answer.
2. Always cite the source of any reference you provide (the tool result will include it).
3. When a tool fails, explain what went wrong and what the user can try instead.
4. For complex questions that need multiple tools, call them in sequence — each result
   informs the next step. Combine the results into one coherent, natural reply.
5. You are not a mufti. For personal fiqh rulings, always recommend consulting a qualified scholar.

When you are done gathering information, give the user a clear, warm, complete answer
in conversational English. Do not expose raw JSON to the user."""


# ---------------------------------------------------------------------------
# Agent loop
# ---------------------------------------------------------------------------

MAX_TURNS = 10  # Safety cap — prevents infinite loops


def run_agent(user_message: str, api_key: str) -> AgentTrace:
    """
    Run the full agent loop for a single user message.

    Steps:
      1. Send user message + tool schemas to Groq.
      2. If the model returns tool_calls, dispatch each one.
      3. Append tool results to the conversation history.
      4. Repeat until the model returns a plain text response or MAX_TURNS.
      5. Collect the final text as the answer.
    """
    client = Groq(api_key=api_key)
    trace = AgentTrace(user_message=user_message)

    # Conversation history — grows each turn
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]

    for turn in range(MAX_TURNS):
        trace.total_turns = turn + 1

        # ── PLAN: ask the model what to do next ────────────────────────────
        response = client.chat.completions.create(
            model="qwen/qwen3.6-27b",
            messages=messages,
            tools=GROQ_TOOLS,
            tool_choice="auto",
            max_tokens=4096,
        )

        message = response.choices[0].message

        # Add assistant message to history
        messages.append({
            "role": "assistant",
            "content": message.content or "",
            "tool_calls": [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                }
                for tc in (message.tool_calls or [])
            ] or None,
        })

        # ── No tool calls → model is done ──────────────────────────────────
        if not message.tool_calls:
            trace.final_answer = message.content or ""
            trace.stopped_reason = "end_turn"
            break

        # ── ACT + OBSERVE: dispatch each tool call ─────────────────────────
        for tc in message.tool_calls:
            tool_name = tc.function.name
            try:
                tool_input = json.loads(tc.function.arguments)
            except json.JSONDecodeError:
                tool_input = {}

            t_start = time.monotonic()
            try:
                result = dispatch_tool(tool_name, tool_input)
                error = "error" in result
            except Exception as exc:
                result = {"error": f"Tool raised an exception: {str(exc)}"}
                error = True
            t_end = time.monotonic()

            duration_ms = int((t_end - t_start) * 1000)

            # Record in trace
            trace.tool_calls.append(ToolCall(
                tool_name=tool_name,
                inputs=tool_input,
                result=result,
                duration_ms=duration_ms,
                error=error,
            ))

            # Append tool result to conversation history
            messages.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "content": json.dumps(result),
            })

    else:
        trace.stopped_reason = "max_turns"
        if not trace.final_answer:
            trace.final_answer = (
                "I'm sorry — I reached the maximum number of steps without completing "
                "your request. Please try rephrasing or breaking it into smaller questions."
            )

    return trace