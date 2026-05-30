import asyncio
import json
import os
import time
import httpx
from typing import Any, Dict, List, Optional
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

app = FastAPI(title="VibeOps API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = "gemini-3.5-flash"
GEMINI_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"

# --- Models ---

class VibeRequest(BaseModel):
    command: str
    context: Optional[str] = ""

class ActionEvent(BaseModel):
    type: str  # plan, action, approval_required, executing, complete, error
    data: Dict[str, Any]
    timestamp: float

# --- DevOps Action Registry ---

DEVOPS_ACTIONS = {
    "check_api_health": {
        "description": "Check API health and response times",
        "risk": "read",
        "emoji": "🔍",
        "reversible": True,
    },
    "analyze_logs": {
        "description": "Analyze application logs for errors and bottlenecks",
        "risk": "read",
        "emoji": "📋",
        "reversible": True,
    },
    "check_cpu_memory": {
        "description": "Check CPU and memory usage across services",
        "risk": "read",
        "emoji": "📊",
        "reversible": True,
    },
    "scale_service": {
        "description": "Scale a service up or down",
        "risk": "write",
        "emoji": "⚡",
        "reversible": True,
    },
    "deploy_commit": {
        "description": "Deploy a specific commit to an environment",
        "risk": "write",
        "emoji": "🚀",
        "reversible": True,
    },
    "rollback_deployment": {
        "description": "Roll back to a previous deployment",
        "risk": "write",
        "emoji": "⏪",
        "reversible": True,
    },
    "restart_service": {
        "description": "Restart a service",
        "risk": "write",
        "emoji": "🔄",
        "reversible": True,
    },
    "update_env_var": {
        "description": "Update an environment variable",
        "risk": "write",
        "emoji": "🔧",
        "reversible": True,
    },
    "run_database_migration": {
        "description": "Run pending database migrations",
        "risk": "execute",
        "emoji": "🗄️",
        "reversible": False,
    },
    "flush_cache": {
        "description": "Flush Redis or CDN cache",
        "risk": "execute",
        "emoji": "🧹",
        "reversible": False,
    },
    "open_firewall_port": {
        "description": "Open a firewall port",
        "risk": "execute",
        "emoji": "🔓",
        "reversible": True,
    },
    "delete_old_logs": {
        "description": "Delete logs older than 30 days",
        "risk": "execute",
        "emoji": "🗑️",
        "reversible": False,
    },
}

# --- Mock action executors ---

async def execute_action(action_name: str, params: Dict) -> Dict:
    await asyncio.sleep(0.5 + len(action_name) * 0.02)
    
    results = {
        "check_api_health": {
            "status": "healthy",
            "response_time_ms": 142,
            "endpoints_checked": 12,
            "slowest_endpoint": "/api/v1/reports (890ms)",
            "recommendation": "Consider caching /api/v1/reports responses"
        },
        "analyze_logs": {
            "errors_last_hour": 47,
            "top_error": "TimeoutError in payment-service (31 occurrences)",
            "warning_count": 203,
            "pattern": "Errors spike every 15 minutes — likely a scheduled job conflict",
            "recommendation": "Check cron jobs running at :00 and :15"
        },
        "check_cpu_memory": {
            "api_service": {"cpu": "78%", "memory": "4.2GB/8GB"},
            "payment_service": {"cpu": "91%", "memory": "6.1GB/8GB"},
            "database": {"cpu": "34%", "memory": "12GB/32GB"},
            "alert": "payment-service CPU critical — recommend scaling"
        },
        "scale_service": {
            "service": params.get("service", "api-service"),
            "previous_instances": 2,
            "new_instances": params.get("instances", 4),
            "status": "scaled successfully",
            "estimated_cost_increase": "$180/month"
        },
        "deploy_commit": {
            "commit": params.get("commit", "a3f9d21"),
            "environment": params.get("environment", "staging"),
            "status": "deployed successfully",
            "deploy_time": "2m 14s",
            "health_check": "passing"
        },
        "rollback_deployment": {
            "rolled_back_to": params.get("version", "v2.4.1"),
            "previous_version": "v2.4.2",
            "status": "rollback complete",
            "time_taken": "47 seconds",
            "health_check": "passing"
        },
        "restart_service": {
            "service": params.get("service", "payment-service"),
            "downtime_ms": 340,
            "status": "restarted successfully",
            "health_check": "passing"
        },
        "flush_cache": {
            "cache_type": "Redis",
            "keys_flushed": 14823,
            "status": "cache cleared",
            "warning": "First requests will be slower until cache warms up"
        },
        "run_database_migration": {
            "migrations_run": 3,
            "status": "complete",
            "time_taken": "8.3 seconds",
            "rows_affected": 142891
        },
    }
    
    return results.get(action_name, {
        "status": "complete",
        "action": action_name,
        "params": params
    })

# --- Gemini integration ---

async def call_gemini_devops(command: str) -> Dict:
    """Ask Gemini to plan DevOps actions for a natural language command."""
    
    actions_list = "\n".join([
        f"- {name}: {info['description']} (risk: {info['risk']}, reversible: {info['reversible']})"
        for name, info in DEVOPS_ACTIONS.items()
    ])
    
    prompt = f"""You are a DevOps agent. A developer said: "{command}"

Available actions:
{actions_list}

Respond with a JSON object (no markdown, just raw JSON):
{{
  "understanding": "one sentence explaining what the developer wants",
  "plan": [
    {{
      "action": "action_name_from_list",
      "reason": "why this action is needed",
      "params": {{}},
      "requires_approval": true/false
    }}
  ],
  "summary": "one sentence summary of what will happen"
}}

Rules:
- Only use actions from the list above
- write and execute risk actions require_approval: true
- read risk actions require_approval: false  
- Keep plan to 2-4 steps maximum
- Be practical and specific"""

    if not GEMINI_API_KEY:
        return get_demo_plan(command)
    
    try:
        payload = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"maxOutputTokens": 800, "temperature": 0.3}
        }
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(
                f"{GEMINI_URL}?key={GEMINI_API_KEY}",
                json=payload,
                headers={"Content-Type": "application/json"}
            )
            if response.status_code == 200:
                data = response.json()
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                text = text.strip()
                if text.startswith("```"):
                    text = text.split("```")[1]
                    if text.startswith("json"):
                        text = text[4:]
                return json.loads(text.strip())
    except Exception as e:
        pass
    
    return get_demo_plan(command)

def get_demo_plan(command: str) -> Dict:
    """Fallback demo plans for common commands."""
    command_lower = command.lower()
    
    if any(w in command_lower for w in ["slow", "performance", "latency", "speed"]):
        return {
            "understanding": "Developer wants to diagnose and fix API performance issues",
            "plan": [
                {"action": "check_api_health", "reason": "Get baseline performance metrics", "params": {}, "requires_approval": False},
                {"action": "check_cpu_memory", "reason": "Check if resource constraints are causing slowness", "params": {}, "requires_approval": False},
                {"action": "analyze_logs", "reason": "Find error patterns and bottlenecks in logs", "params": {}, "requires_approval": False},
                {"action": "scale_service", "reason": "Scale up the bottleneck service based on findings", "params": {"service": "api-service", "instances": 4}, "requires_approval": True},
            ],
            "summary": "Diagnose performance issues then scale the service if needed"
        }
    elif any(w in command_lower for w in ["deploy", "release", "push", "ship"]):
        return {
            "understanding": "Developer wants to deploy the latest commit to staging",
            "plan": [
                {"action": "check_api_health", "reason": "Verify current environment is healthy before deploying", "params": {}, "requires_approval": False},
                {"action": "deploy_commit", "reason": "Deploy latest commit to staging environment", "params": {"commit": "HEAD", "environment": "staging"}, "requires_approval": True},
            ],
            "summary": "Health check then deploy to staging with your approval"
        }
    elif any(w in command_lower for w in ["rollback", "revert", "undo", "previous"]):
        return {
            "understanding": "Developer wants to roll back to the previous stable version",
            "plan": [
                {"action": "analyze_logs", "reason": "Confirm the issue before rolling back", "params": {}, "requires_approval": False},
                {"action": "rollback_deployment", "reason": "Roll back to previous stable version", "params": {"version": "v2.4.1"}, "requires_approval": True},
                {"action": "check_api_health", "reason": "Verify health after rollback", "params": {}, "requires_approval": False},
            ],
            "summary": "Analyze the issue, roll back with your approval, then verify health"
        }
    elif any(w in command_lower for w in ["restart", "reboot", "crash", "down"]):
        return {
            "understanding": "Developer wants to restart a service that appears to be having issues",
            "plan": [
                {"action": "analyze_logs", "reason": "Check logs to understand why the service is failing", "params": {}, "requires_approval": False},
                {"action": "restart_service", "reason": "Restart the payment service", "params": {"service": "payment-service"}, "requires_approval": True},
                {"action": "check_api_health", "reason": "Verify service is healthy after restart", "params": {}, "requires_approval": False},
            ],
            "summary": "Diagnose the issue, restart with your approval, verify recovery"
        }
    else:
        return {
            "understanding": "Developer wants to check the overall system health",
            "plan": [
                {"action": "check_api_health", "reason": "Get API health and response times", "params": {}, "requires_approval": False},
                {"action": "check_cpu_memory", "reason": "Check resource usage across services", "params": {}, "requires_approval": False},
                {"action": "analyze_logs", "reason": "Look for any recent errors or warnings", "params": {}, "requires_approval": False},
            ],
            "summary": "Full system health check across all services"
        }

# --- Main execution pipeline ---

async def run_vibeops(request: VibeRequest, event_queue: asyncio.Queue):
    """Execute the VibeOps pipeline."""
    
    await event_queue.put(ActionEvent(
        type="thinking",
        data={"message": "Understanding your request..."},
        timestamp=time.time()
    ))
    
    await asyncio.sleep(0.5)
    
    plan = await call_gemini_devops(request.command)
    
    await event_queue.put(ActionEvent(
        type="plan",
        data={
            "understanding": plan.get("understanding", ""),
            "summary": plan.get("summary", ""),
            "steps": plan.get("plan", []),
            "total_steps": len(plan.get("plan", [])),
            "requires_approval": any(s.get("requires_approval") for s in plan.get("plan", []))
        },
        timestamp=time.time()
    ))
    
    results = []
    
    for i, step in enumerate(plan.get("plan", [])):
        action_name = step.get("action", "")
        action_info = DEVOPS_ACTIONS.get(action_name, {})
        
        if step.get("requires_approval"):
            await event_queue.put(ActionEvent(
                type="approval_required",
                data={
                    "step_index": i,
                    "action": action_name,
                    "description": action_info.get("description", ""),
                    "reason": step.get("reason", ""),
                    "risk": action_info.get("risk", "write"),
                    "reversible": action_info.get("reversible", True),
                    "emoji": action_info.get("emoji", "⚡"),
                    "params": step.get("params", {}),
                },
                timestamp=time.time()
            ))
            await asyncio.sleep(1.5)
        
        await event_queue.put(ActionEvent(
            type="executing",
            data={
                "step_index": i,
                "action": action_name,
                "description": action_info.get("description", ""),
                "emoji": action_info.get("emoji", "⚡"),
                "step_number": i + 1,
                "total_steps": len(plan.get("plan", [])),
            },
            timestamp=time.time()
        ))
        
        result = await execute_action(action_name, step.get("params", {}))
        results.append({"action": action_name, "result": result})
        
        await event_queue.put(ActionEvent(
            type="action_complete",
            data={
                "step_index": i,
                "action": action_name,
                "emoji": action_info.get("emoji", "⚡"),
                "result": result,
            },
            timestamp=time.time()
        ))
    
    await event_queue.put(ActionEvent(
        type="complete",
        data={
            "command": request.command,
            "steps_executed": len(results),
            "results": results,
            "summary": plan.get("summary", "All actions completed successfully")
        },
        timestamp=time.time()
    ))
    
    await event_queue.put(None)

# --- Routes ---

@app.get("/health")
async def health():
    return {
        "status": "ok",
        "gemini_configured": bool(GEMINI_API_KEY),
        "model": GEMINI_MODEL
    }

@app.post("/run")
async def run_command(request: VibeRequest):
    event_queue: asyncio.Queue = asyncio.Queue()
    
    async def generate():
        task = asyncio.create_task(run_vibeops(request, event_queue))
        while True:
            try:
                event = await asyncio.wait_for(event_queue.get(), timeout=60.0)
                if event is None:
                    break
                yield f"data: {event.model_dump_json()}\n\n"
            except asyncio.TimeoutError:
                break
        if not task.done():
            task.cancel()
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    )

@app.get("/examples")
async def get_examples():
    return {"examples": [
        "Why is my API slow?",
        "Deploy latest commit to staging",
        "Roll back production to yesterday",
        "Payment service keeps crashing, fix it",
        "Check system health before the demo",
        "Scale up the API for the product launch"
    ]}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
