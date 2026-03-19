from pydantic import BaseModel
from typing import Optional, List
from enum import Enum
from datetime import datetime


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class AlertStatus(str, Enum):
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"
    ESCALATED = "escalated"


class TicketPriority(str, Enum):
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"
    P4 = "P4"


class ServiceStatus(str, Enum):
    OPERATIONAL = "operational"
    DEGRADED = "degraded"
    PARTIAL_OUTAGE = "partial_outage"
    MAJOR_OUTAGE = "major_outage"


class Alert(BaseModel):
    id: str
    title: str
    description: str
    severity: Severity
    status: AlertStatus
    service: str
    timestamp: str
    metric_value: Optional[float] = None
    threshold: Optional[float] = None
    assigned_to: Optional[str] = None


class Ticket(BaseModel):
    id: str
    title: str
    description: str
    priority: TicketPriority
    status: str
    service: str
    created_at: str
    created_by: str = "AI Agent N1"
    notes: List[str] = []


class MetricPoint(BaseModel):
    timestamp: str
    value: float


class ServiceMetrics(BaseModel):
    service_name: str
    status: ServiceStatus
    cpu_usage: float
    memory_usage: float
    response_time_ms: float
    error_rate: float
    requests_per_second: float
    availability_percent: float
    history: List[MetricPoint] = []


class DashboardData(BaseModel):
    timestamp: str
    services: List[ServiceMetrics]
    alerts: List[Alert]
    tickets: List[Ticket]
    global_health_score: float
    active_incidents: int


class AnalysisRequest(BaseModel):
    dashboard_data: DashboardData
    question: Optional[str] = None


class AgentAction(BaseModel):
    action_type: str
    description: str
    target: str
    result: str
    timestamp: str


class AnalysisResult(BaseModel):
    summary: str
    critical_issues: List[str]
    recommendations: List[str]
    actions_taken: List[AgentAction]
    health_assessment: str
    trend_analysis: str
    escalation_needed: bool
    escalation_reason: Optional[str] = None
