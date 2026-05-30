# VibeOps
### Natural Language DevOps Agent powered by Amazon Kiro + Gemini 3.5 Flash

Type what you want in plain English. VibeOps plans the actions, shows you exactly what it will do, and asks for your approval before anything irreversible executes.

**Built at Cascadia AI Hackathon 2026**

---

## What it does

- Type any DevOps command in natural language
- Gemini 3.5 Flash plans the exact steps needed
- Each action shows its risk level (read / write / execute)
- Write and execute actions require your explicit approval before running
- Live activity log shows every step as it executes
- Real results from each action stream back in real time

**Example commands:**
- "Why is my API slow?"
- "Deploy latest commit to staging"
- "Roll back production to yesterday"
- "Payment service keeps crashing, fix it"
- "Check system health before the demo"

## Demo

**Welcome screen — type any DevOps command in plain English:**
![Welcome](welcome.png)

**Diagnosing API performance — read actions auto-execute, write actions require approval:**
![API Slow](api-slow.png)

**Deploying to staging — approval required before deploy executes:**
![Deploy](deploy.png)

**System health check — full diagnostic across all services:**
![Health](health.png)

---

## The approval boundary

VibeOps never executes a write or execute action without your approval. You see exactly what will happen before it happens. This is the execution boundary — the missing safety layer for production agent deployments.

---

## Setup

**Step 1: Clone**
```bash
git clone https://github.com/preeti13parihar/vibeops.git
cd vibeops
```

**Step 2: Get Gemini API key**
Go to https://aistudio.google.com, click Get API key.

**Step 3: Start backend**
```bash
cd backend
pip install -r requirements.txt
export GEMINI_API_KEY=your_key_here
uvicorn main:app --host 0.0.0.0 --port 8001
```

**Step 4: Open frontend**
```bash
open frontend/index.html
```

**Step 5: Type a command and run**

---

## Architecture

```
frontend/index.html     Single file React app
backend/main.py         FastAPI + Gemini 3.5 Flash + SSE streaming
```

---

## Tech stack

- React 18 (no build required)
- FastAPI + Python
- Google Gemini 3.5 Flash
- Amazon Kiro integration pattern
- Server-Sent Events for real-time streaming

---

Built by Preeti Parihar | github.com/bgtlabs/sentinel
