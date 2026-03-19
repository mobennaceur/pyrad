import random
import math
from datetime import datetime, timedelta
from typing import List
from models import (
    Alert, Ticket, ServiceMetrics, MetricPoint, DashboardData,
    Severity, AlertStatus, TicketPriority, ServiceStatus
)

# Global state for alerts and tickets
_alerts: List[Alert] = []
_tickets: List[Ticket] = []
_alert_counter = 0
_ticket_counter = 0

SERVICES = [
    "API Gateway",
    "Auth Service",
    "Payment Service",
    "User Service",
    "Notification Service",
    "Database Primary",
    "Cache Redis",
    "Message Queue",
]

SCENARIO_PROFILES = {
    "API Gateway": {"base_cpu": 45, "base_mem": 55, "base_rt": 120, "base_err": 0.5},
    "Auth Service": {"base_cpu": 30, "base_mem": 40, "base_rt": 80, "base_err": 0.2},
    "Payment Service": {"base_cpu": 60, "base_mem": 65, "base_rt": 200, "base_err": 0.1},
    "User Service": {"base_cpu": 35, "base_mem": 45, "base_rt": 90, "base_err": 0.3},
    "Notification Service": {"base_cpu": 25, "base_mem": 35, "base_rt": 150, "base_err": 1.0},
    "Database Primary": {"base_cpu": 70, "base_mem": 80, "base_rt": 50, "base_err": 0.05},
    "Cache Redis": {"base_cpu": 20, "base_mem": 30, "base_rt": 5, "base_err": 0.01},
    "Message Queue": {"base_cpu": 40, "base_mem": 50, "base_rt": 30, "base_err": 0.2},
}

_time_offset = 0


def _noise(amplitude: float = 1.0) -> float:
    return random.gauss(0, amplitude)


def _get_service_status(cpu: float, mem: float, err: float, rt: float) -> ServiceStatus:
    if cpu > 90 or mem > 95 or err > 10 or rt > 2000:
        return ServiceStatus.MAJOR_OUTAGE
    if cpu > 80 or mem > 85 or err > 5 or rt > 1000:
        return ServiceStatus.PARTIAL_OUTAGE
    if cpu > 70 or mem > 75 or err > 2 or rt > 500:
        return ServiceStatus.DEGRADED
    return ServiceStatus.OPERATIONAL


def _generate_history(base_value: float, points: int = 20, noise_amp: float = 5.0) -> List[MetricPoint]:
    now = datetime.utcnow()
    history = []
    for i in range(points):
        ts = (now - timedelta(minutes=(points - i) * 3)).isoformat()
        val = max(0, base_value + _noise(noise_amp) + 5 * math.sin(i * 0.3))
        history.append(MetricPoint(timestamp=ts, value=round(val, 2)))
    return history


def generate_service_metrics(inject_anomaly: str = None) -> List[ServiceMetrics]:
    global _time_offset
    _time_offset += 1
    services = []

    for name, profile in SCENARIO_PROFILES.items():
        t = _time_offset * 0.1
        cpu = profile["base_cpu"] + 10 * math.sin(t) + _noise(3)
        mem = profile["base_mem"] + 5 * math.sin(t * 0.7) + _noise(2)
        rt = profile["base_rt"] * (1 + 0.2 * math.sin(t * 1.3)) + _noise(10)
        err = max(0, profile["base_err"] + 0.3 * math.sin(t * 2) + _noise(0.1))
        rps = random.uniform(50, 500)

        # Inject anomaly for specific service
        if inject_anomaly == name or (inject_anomaly is None and random.random() < 0.05):
            anomaly_type = random.choice(["cpu_spike", "memory_leak", "high_errors", "slow_response"])
            if anomaly_type == "cpu_spike":
                cpu = random.uniform(85, 98)
            elif anomaly_type == "memory_leak":
                mem = random.uniform(88, 96)
            elif anomaly_type == "high_errors":
                err = random.uniform(8, 15)
            elif anomaly_type == "slow_response":
                rt = random.uniform(800, 2500)

        cpu = round(min(100, max(0, cpu)), 1)
        mem = round(min(100, max(0, mem)), 1)
        rt = round(max(1, rt), 0)
        err = round(max(0, err), 2)

        status = _get_service_status(cpu, mem, err, rt)
        availability = round(random.uniform(99.0, 100.0) if status == ServiceStatus.OPERATIONAL else
                             random.uniform(95.0, 99.0) if status == ServiceStatus.DEGRADED else
                             random.uniform(80.0, 95.0), 2)

        services.append(ServiceMetrics(
            service_name=name,
            status=status,
            cpu_usage=cpu,
            memory_usage=mem,
            response_time_ms=rt,
            error_rate=err,
            requests_per_second=round(rps, 1),
            availability_percent=availability,
            history=_generate_history(cpu, 20, 3),
        ))

    return services


def generate_alerts(services: List[ServiceMetrics]) -> List[Alert]:
    global _alerts, _alert_counter
    now = datetime.utcnow().isoformat()

    # Auto-generate alerts based on service metrics
    for svc in services:
        if svc.cpu_usage > 85 and not any(
            a.service == svc.service_name and "CPU" in a.title and a.status == AlertStatus.OPEN
            for a in _alerts
        ):
            _alert_counter += 1
            _alerts.append(Alert(
                id=f"ALT-{_alert_counter:04d}",
                title=f"CPU élevé sur {svc.service_name}",
                description=f"Utilisation CPU à {svc.cpu_usage}% (seuil: 85%)",
                severity=Severity.HIGH if svc.cpu_usage < 95 else Severity.CRITICAL,
                status=AlertStatus.OPEN,
                service=svc.service_name,
                timestamp=now,
                metric_value=svc.cpu_usage,
                threshold=85.0,
            ))

        if svc.memory_usage > 88 and not any(
            a.service == svc.service_name and "mémoire" in a.title.lower() and a.status == AlertStatus.OPEN
            for a in _alerts
        ):
            _alert_counter += 1
            _alerts.append(Alert(
                id=f"ALT-{_alert_counter:04d}",
                title=f"Mémoire critique sur {svc.service_name}",
                description=f"Utilisation mémoire à {svc.memory_usage}% (seuil: 88%)",
                severity=Severity.CRITICAL,
                status=AlertStatus.OPEN,
                service=svc.service_name,
                timestamp=now,
                metric_value=svc.memory_usage,
                threshold=88.0,
            ))

        if svc.error_rate > 5 and not any(
            a.service == svc.service_name and "erreur" in a.title.lower() and a.status == AlertStatus.OPEN
            for a in _alerts
        ):
            _alert_counter += 1
            _alerts.append(Alert(
                id=f"ALT-{_alert_counter:04d}",
                title=f"Taux d'erreur élevé sur {svc.service_name}",
                description=f"Taux d'erreur à {svc.error_rate}% (seuil: 5%)",
                severity=Severity.HIGH,
                status=AlertStatus.OPEN,
                service=svc.service_name,
                timestamp=now,
                metric_value=svc.error_rate,
                threshold=5.0,
            ))

        if svc.response_time_ms > 1000 and not any(
            a.service == svc.service_name and "latence" in a.title.lower() and a.status == AlertStatus.OPEN
            for a in _alerts
        ):
            _alert_counter += 1
            _alerts.append(Alert(
                id=f"ALT-{_alert_counter:04d}",
                title=f"Latence élevée sur {svc.service_name}",
                description=f"Temps de réponse à {svc.response_time_ms}ms (seuil: 1000ms)",
                severity=Severity.MEDIUM,
                status=AlertStatus.OPEN,
                service=svc.service_name,
                timestamp=now,
                metric_value=svc.response_time_ms,
                threshold=1000.0,
            ))

    # Keep only last 50 alerts
    _alerts = _alerts[-50:]
    return _alerts


def get_alerts() -> List[Alert]:
    return _alerts


def get_tickets() -> List[Ticket]:
    return _tickets


def acknowledge_alert(alert_id: str) -> bool:
    for alert in _alerts:
        if alert.id == alert_id:
            alert.status = AlertStatus.ACKNOWLEDGED
            return True
    return False


def resolve_alert(alert_id: str) -> bool:
    for alert in _alerts:
        if alert.id == alert_id:
            alert.status = AlertStatus.RESOLVED
            return True
    return False


def escalate_alert(alert_id: str) -> bool:
    for alert in _alerts:
        if alert.id == alert_id:
            alert.status = AlertStatus.ESCALATED
            return True
    return False


def create_ticket(
    title: str,
    description: str,
    priority: str,
    service: str,
    notes: List[str] = None
) -> Ticket:
    global _ticket_counter
    _ticket_counter += 1
    ticket = Ticket(
        id=f"TKT-{_ticket_counter:04d}",
        title=title,
        description=description,
        priority=TicketPriority(priority),
        status="open",
        service=service,
        created_at=datetime.utcnow().isoformat(),
        notes=notes or [],
    )
    _tickets.append(ticket)
    return ticket


def calculate_health_score(services: List[ServiceMetrics], alerts: List[Alert]) -> float:
    if not services:
        return 100.0

    service_score = 0.0
    for svc in services:
        if svc.status == ServiceStatus.OPERATIONAL:
            service_score += 100
        elif svc.status == ServiceStatus.DEGRADED:
            service_score += 70
        elif svc.status == ServiceStatus.PARTIAL_OUTAGE:
            service_score += 40
        else:
            service_score += 0
    service_score /= len(services)

    open_alerts = [a for a in alerts if a.status == AlertStatus.OPEN]
    critical = sum(1 for a in open_alerts if a.severity == Severity.CRITICAL)
    high = sum(1 for a in open_alerts if a.severity == Severity.HIGH)
    medium = sum(1 for a in open_alerts if a.severity == Severity.MEDIUM)

    alert_penalty = min(50, critical * 15 + high * 8 + medium * 3)

    return round(max(0, service_score - alert_penalty), 1)


def get_full_dashboard() -> DashboardData:
    services = generate_service_metrics()
    alerts = generate_alerts(services)

    open_alerts = [a for a in alerts if a.status in (AlertStatus.OPEN, AlertStatus.ACKNOWLEDGED)]
    health = calculate_health_score(services, alerts)
    active_incidents = sum(1 for a in open_alerts if a.severity in (Severity.CRITICAL, Severity.HIGH))

    return DashboardData(
        timestamp=datetime.utcnow().isoformat(),
        services=services,
        alerts=alerts,
        tickets=_tickets,
        global_health_score=health,
        active_incidents=active_incidents,
    )
