import asyncio
import json
import os
from datetime import datetime
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

import data as store
import agent

app = FastAPI(
    title="Agent de Support N1 - Dashboard IA",
    description="Agent IA autonome pour la supervision et le support N1",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve frontend static files
frontend_path = os.path.join(os.path.dirname(__file__), "..", "frontend")
if os.path.exists(frontend_path):
    app.mount("/static", StaticFiles(directory=frontend_path), name="static")


# ──────────────────────────────────────────────
# REST Endpoints
# ──────────────────────────────────────────────

@app.get("/")
async def root():
    index_path = os.path.join(frontend_path, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "N1 Support Agent API", "docs": "/docs"}


@app.get("/api/dashboard")
async def get_dashboard():
    """Get current dashboard state with metrics and alerts."""
    return store.get_full_dashboard()


@app.get("/api/alerts")
async def get_alerts():
    """Get all current alerts."""
    return {"alerts": store.get_alerts()}


@app.get("/api/tickets")
async def get_tickets():
    """Get all incident tickets."""
    return {"tickets": store.get_tickets()}


class AnalyzeRequest(BaseModel):
    question: Optional[str] = None


@app.post("/api/analyze")
async def analyze_dashboard(request: AnalyzeRequest = None):
    """
    Trigger a full N1 agent analysis of the current dashboard.
    The agent will autonomously analyze metrics, take actions and return results.
    """
    try:
        dashboard = store.get_full_dashboard()
        question = request.question if request else None
        result = agent.run_analysis(dashboard, question)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/analyze/stream")
async def analyze_stream(question: Optional[str] = None):
    """
    Stream the N1 agent analysis as Server-Sent Events.
    Returns real-time updates as the agent takes actions.
    """
    async def event_generator():
        try:
            dashboard = store.get_full_dashboard()

            # Send initial dashboard state
            yield f"data: {json.dumps({'type': 'dashboard', 'data': dashboard.model_dump()})}\n\n"
            await asyncio.sleep(0.1)

            # Run analysis in thread pool to not block event loop
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                lambda: agent.run_analysis(dashboard, question)
            )

            # Stream the result
            yield f"data: {json.dumps({'type': 'analysis_complete', 'data': result.model_dump()})}\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        }
    )


@app.post("/api/alerts/{alert_id}/acknowledge")
async def acknowledge_alert(alert_id: str):
    """Manually acknowledge an alert."""
    success = store.acknowledge_alert(alert_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found")
    return {"success": True, "alert_id": alert_id, "status": "acknowledged"}


@app.post("/api/alerts/{alert_id}/resolve")
async def resolve_alert(alert_id: str):
    """Manually resolve an alert."""
    success = store.resolve_alert(alert_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found")
    return {"success": True, "alert_id": alert_id, "status": "resolved"}


@app.post("/api/alerts/{alert_id}/escalate")
async def escalate_alert(alert_id: str):
    """Manually escalate an alert to N2."""
    success = store.escalate_alert(alert_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found")
    return {"success": True, "alert_id": alert_id, "status": "escalated"}


class CreateTicketRequest(BaseModel):
    title: str
    description: str
    priority: str = "P3"
    service: str
    notes: list[str] = []


@app.post("/api/tickets")
async def create_ticket(request: CreateTicketRequest):
    """Manually create an incident ticket."""
    ticket = store.create_ticket(
        title=request.title,
        description=request.description,
        priority=request.priority,
        service=request.service,
        notes=request.notes,
    )
    return ticket


@app.get("/api/health")
async def health_check():
    return {
        "status": "ok",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "1.0.0",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=False)
