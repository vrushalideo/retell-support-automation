# Retell AI Support Automation

## Objective

Built this project to learn Retell AI's platform by building a real support automation system. The goal was to understand how custom Flask tools integrate with Retell voice agents to automate support workflows — including ticket creation, vague response detection, and office hours flagging.

---

## Project Overview

A support automation system built on Retell AI using Flask and SQLite. Demonstrates how AI voice agents can handle support intake, ticket management, and escalation workflows.

When a customer calls, the Retell voice agent:
1. Looks up the caller by phone number to retrieve their account info
2. Creates a structured support ticket with issue details, sentiment, and priority
3. Updates the ticket after each agent response — tracking whether responses are vague
4. Automatically escalates to an office hours queue when the agent gives 3 consecutive vague answers

---

## Architecture Flow

```
┌─────────────────┐
│  Customer Calls  │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Retell AI Agent │
│  (voice + LLM)  │
└────────┬────────┘
         │
         ▼
┌──────────────────────┐
│  /lookup-customer    │  ← Phone number → name, account_status, plan
└────────┬─────────────┘
         │
         ▼
┌──────────────────────┐
│  /create-ticket      │  ← issue_description, error_type, sentiment, priority
│  Returns: ticket_id  │
└────────┬─────────────┘
         │
         ▼
┌─────────────────┐
│  Agent Responds  │
└────────┬────────┘
         │
         ▼
┌──────────────────────────────────────────────────┐
│  /update-ticket                                  │
│  is_vague: true/false  (LLM judges each response)│
│  Flask increments vague_count (+1, resets on 0)  │
└────────┬─────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────┐
│  vague_count == 3?          │
│                             │
│  YES → office_hours table   │  ← ticket flagged for human follow-up
│  NO  → continue call        │
└─────────────────────────────┘
```

---

## Endpoints

### `POST /create-ticket`
Creates a new support ticket from an active call. The Retell agent calls this after gathering the caller's issue.

**Request body:**
```json
{
  "caller_name": "Sarah Connor",
  "phone_number": "+14151234567",
  "issue_description": "Login page returns 502 error",
  "error_type": "api_error",
  "sentiment": "frustrated",
  "priority": "P2"
}
```

**Response:** Returns a generated `ticket_id` (e.g. `TKT-A3F9C1`), echoes back caller details, and a human-readable `message` the agent can use.

---

### `POST /update-ticket`
Updates a ticket after the agent delivers a response. Tracks whether the response was vague and triggers office hours escalation at `vague_count = 3`.

**Request body:**
```json
{
  "ticket_id": "TKT-A3F9C1",
  "agent_response": "I'm looking into that for you.",
  "status": "in_progress",
  "priority": "P2",
  "is_vague": "true",
  "caller_name": "Sarah Connor",
  "phone_number": "+14151234567",
  "reason": "Agent could not resolve login issue after 3 attempts"
}
```

**Logic:**
- `is_vague` is a **string** `"true"` or `"false"` — set by the LLM based on whether its response directly addressed the issue
- `is_vague: "true"` → Flask increments `vague_count` by 1 (capped at 3)
- `is_vague: "false"` → Flask resets `vague_count` to 0
- When `vague_count` reaches 3 → Flask inserts a row into `office_hours` and triggers escalation

---

### `POST /lookup-customer`
Looks up a caller by phone number before ticket creation. Checks the `customers` table first; falls back to `caller_logs` for unknown callers.

**Request body:**
```json
{
  "phone_number": "+14151234567"
}
```

**Response:**
```json
{
  "found": true,
  "source": "customers",
  "name": "Sarah Connor",
  "account_status": "active",
  "plan": "Pro"
}
```

Returns `found: false` if the number is not in either table.

---

## Design Decisions

### Two-Layer Vague Detection

Vague response detection is split across two layers intentionally:

| Layer | Responsibility |
|---|---|
| **LLM (Retell agent)** | Judges whether each individual response is vague — returns `is_vague: true` or `false` in the tool call |
| **Flask (`/update-ticket`)** | Counts consecutive vague responses, resets the counter on a clear response, and owns the escalation trigger at count = 3 |

This separation keeps the LLM doing what it's good at (semantic judgment) while Flask enforces deterministic business logic (stateful counting, database writes, escalation threshold). The LLM never decides whether to escalate — it only classifies; Flask decides.

The counter resets to 0 on any non-vague response, so partial progress doesn't carry over to the next exchange. The cap at `min(count + 1, 3)` prevents the count from overshooting if `update-ticket` is called multiple times.

---

## Database Tables

### `tickets`
| Column | Description |
|---|---|
| `ticket_id` | Unique identifier, format `TKT-XXXXXX` |
| `caller_name` | Name collected during the call |
| `phone_number` | Caller's phone number |
| `issue_description` | Free-text description of the problem |
| `error_type` | Classified error category (e.g. `api_error`, `billing`, `unknown`) |
| `sentiment` | Caller sentiment detected by the agent (`neutral`, `frustrated`, etc.) |
| `priority` | Support priority (`P1`–`P4`, default `P3`) |
| `structured_summary` | Auto-generated multi-line summary of the ticket fields |
| `agent_response` | Last response the agent gave |
| `vague_count` | Consecutive vague response counter (0–3) |
| `status` | Ticket state (`open`, `in_progress`, `resolved`) |
| `timestamp` | Row creation time |

### `office_hours`
| Column | Description |
|---|---|
| `ticket_id` | Reference to the escalated ticket |
| `caller_name` | Caller who triggered escalation |
| `phone_number` | Caller's phone number |
| `reason` | Reason for escalation as provided by the agent |
| `status` | Follow-up status (`pending` by default) |
| `timestamp` | When escalation was flagged |

### `customers`
| Column | Description |
|---|---|
| `phone_number` | Unique identifier for lookup |
| `name` | Customer's full name |
| `account_status` | `active`, `suspended`, etc. |
| `plan` | Subscription plan (e.g. `Pro`, `Basic`, `Enterprise`) |

Seeded with three test customers: Sarah Connor (Pro/active), John Wick (Basic/suspended), Tony Stark (Enterprise/active).

### `caller_logs`
| Column | Description |
|---|---|
| `caller_name` | Name provided during the call |
| `reason` | Reason for calling |
| `phone_number` | Caller's phone number |
| `timestamp` | Log entry time |

Used as a fallback in `/lookup-customer` for callers not in the `customers` table.

---

## How to Run Locally

**1. Install dependencies**
```bash
pip install flask flask-cors
```

**2. Start the Flask server**
```bash
python app.py
```
The server runs on `http://localhost:8080`. The SQLite database (`retell.db`) is created automatically on first run with all tables and seed data.

**3. Expose localhost with ngrok**
```bash
ngrok http 8080
```
Copy the `https://` forwarding URL — this is the base URL you'll register with Retell.

---

## How to Connect to Retell

**1. Register endpoints as custom LLM tools**

In the Retell dashboard, navigate to your agent's tool configuration and add three custom functions:

| Tool name | URL |
|---|---|
| `create-ticket` | `https://<your-ngrok-id>.ngrok-free.app/create-ticket` |
| `update-ticket` | `https://<your-ngrok-id>.ngrok-free.app/update-ticket` |
| `lookup-customer` | `https://<your-ngrok-id>.ngrok-free.app/lookup-customer` |
| `log-caller` | `https://<your-ngrok-id>.ngrok-free.app/log-caller` |
| `book-appointment` | `https://<your-ngrok-id>.ngrok-free.app/book-appointment` |

For each tool, define the input parameters to match the request bodies documented above.

**2. Add the ngrok bypass header**

ngrok shows a browser warning page on the first request. Add this custom header to each tool in Retell so requests pass through directly:

```
ngrok-skip-browser-warning: true
```

**3. Configure the agent prompt**

Instruct the agent to use the tools in order and to evaluate its own responses for vagueness. Example prompt guidance:

```
When a call begins:
1. Call lookup-customer with the caller's phone number.
2. Greet them by name and acknowledge their account status.
3. Collect their issue, then call create-ticket.
4. After each response you give, call update-ticket. Set is_vague to true if your
   response was a deflection or did not directly address the issue. Set it to false
   if you gave a concrete answer or resolution.
```
