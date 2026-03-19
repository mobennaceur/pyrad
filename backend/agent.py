import json
import anthropic
from datetime import datetime
from typing import List, Any
from models import (
    DashboardData, AnalysisResult, AgentAction,
    AlertStatus, Severity
)
import data as store

client = anthropic.Anthropic()

# ──────────────────────────────────────────────
# Tool definitions for N1 support actions
# ──────────────────────────────────────────────
TOOLS = [
    {
        "name": "get_service_details",
        "description": (
            "Récupère les détails complets d'un service spécifique : métriques actuelles, "
            "historique, statut et alertes associées."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "service_name": {
                    "type": "string",
                    "description": "Nom exact du service à analyser."
                }
            },
            "required": ["service_name"],
        },
    },
    {
        "name": "acknowledge_alert",
        "description": (
            "Acquitte une alerte pour signaler qu'un agent N1 en a pris connaissance "
            "et travaille dessus. L'alerte reste ouverte mais est marquée 'acknowledged'."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "alert_id": {
                    "type": "string",
                    "description": "Identifiant de l'alerte à acquitter (ex: ALT-0001)."
                },
                "reason": {
                    "type": "string",
                    "description": "Raison de l'acquittement et actions prévues."
                }
            },
            "required": ["alert_id", "reason"],
        },
    },
    {
        "name": "resolve_alert",
        "description": "Résout une alerte lorsque le problème est confirmé corrigé.",
        "input_schema": {
            "type": "object",
            "properties": {
                "alert_id": {
                    "type": "string",
                    "description": "Identifiant de l'alerte à résoudre."
                },
                "resolution_note": {
                    "type": "string",
                    "description": "Note de résolution décrivant comment le problème a été résolu."
                }
            },
            "required": ["alert_id", "resolution_note"],
        },
    },
    {
        "name": "create_incident_ticket",
        "description": (
            "Crée un ticket d'incident dans le système ITSM pour un problème détecté. "
            "Utiliser quand une alerte nécessite une investigation approfondie ou une action corrective."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "title": {
                    "type": "string",
                    "description": "Titre concis de l'incident."
                },
                "description": {
                    "type": "string",
                    "description": "Description détaillée du problème, impact, et contexte."
                },
                "priority": {
                    "type": "string",
                    "enum": ["P1", "P2", "P3", "P4"],
                    "description": "P1=critique/indisponibilité, P2=dégradation majeure, P3=dégradation mineure, P4=informatif."
                },
                "service": {
                    "type": "string",
                    "description": "Service impacté."
                },
                "initial_notes": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Notes initiales de diagnostic et actions déjà effectuées."
                }
            },
            "required": ["title", "description", "priority", "service"],
        },
    },
    {
        "name": "escalate_to_n2",
        "description": (
            "Escalade un incident vers l'équipe N2 quand le problème dépasse les capacités N1 "
            "ou requiert une intervention technique avancée."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "alert_id": {
                    "type": "string",
                    "description": "Identifiant de l'alerte à escalader."
                },
                "escalation_reason": {
                    "type": "string",
                    "description": "Raison détaillée de l'escalade et informations de contexte pour N2."
                },
                "impact_assessment": {
                    "type": "string",
                    "description": "Évaluation de l'impact business : services affectés, utilisateurs impactés, etc."
                }
            },
            "required": ["alert_id", "escalation_reason", "impact_assessment"],
        },
    },
    {
        "name": "analyze_trend",
        "description": (
            "Analyse les tendances d'une métrique sur les dernières heures pour identifier "
            "une dégradation progressive ou un pattern anormal."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "service_name": {
                    "type": "string",
                    "description": "Nom du service à analyser."
                },
                "metric": {
                    "type": "string",
                    "enum": ["cpu_usage", "memory_usage", "response_time_ms", "error_rate"],
                    "description": "Métrique à analyser."
                }
            },
            "required": ["service_name", "metric"],
        },
    },
    {
        "name": "check_correlated_alerts",
        "description": (
            "Vérifie si plusieurs alertes sont corrélées (même service, même plage horaire, "
            "potentiellement même cause racine) pour regrouper les incidents."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "service_name": {
                    "type": "string",
                    "description": "Service pour lequel chercher des alertes corrélées."
                }
            },
            "required": ["service_name"],
        },
    },
    {
        "name": "get_runbook",
        "description": (
            "Récupère le runbook (procédure opérationnelle) pour un type de problème donné. "
            "Contient les étapes de diagnostic et de résolution pour les incidents courants."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "issue_type": {
                    "type": "string",
                    "enum": [
                        "high_cpu", "memory_leak", "high_error_rate",
                        "high_latency", "service_down", "database_issue"
                    ],
                    "description": "Type de problème pour lequel récupérer le runbook."
                }
            },
            "required": ["issue_type"],
        },
    },
]

# ──────────────────────────────────────────────
# Runbooks
# ──────────────────────────────────────────────
RUNBOOKS = {
    "high_cpu": {
        "title": "Runbook: CPU élevé",
        "steps": [
            "1. Vérifier les processus consommateurs via 'top' ou monitoring",
            "2. Identifier les pics de trafic inhabituels",
            "3. Vérifier les cron jobs ou batch en cours",
            "4. Si > 90% pendant > 5min : redémarrage du service en coordination N2",
            "5. Activer l'autoscaling si disponible",
            "6. Documenter dans le ticket d'incident",
        ],
        "escalation_threshold": "CPU > 95% pendant > 10 minutes",
    },
    "memory_leak": {
        "title": "Runbook: Fuite mémoire",
        "steps": [
            "1. Confirmer la tendance croissante de la mémoire",
            "2. Identifier le processus fautif",
            "3. Vérifier les logs pour OOM errors",
            "4. Redémarrage planifié du service (hors heures de pointe)",
            "5. Notifier l'équipe dev pour analyse post-mortem",
            "6. Surveiller après redémarrage",
        ],
        "escalation_threshold": "Mémoire > 95% ou OOM imminente",
    },
    "high_error_rate": {
        "title": "Runbook: Taux d'erreur élevé",
        "steps": [
            "1. Identifier le type d'erreurs (4xx, 5xx, timeout)",
            "2. Vérifier les logs applicatifs",
            "3. Contrôler les dépendances aval (DB, APIs externes)",
            "4. Vérifier les déploiements récents (< 2h)",
            "5. Si > 10% : envisager rollback du dernier déploiement",
            "6. Contacter l'équipe de développement si persistant",
        ],
        "escalation_threshold": "Taux d'erreur > 10% ou erreurs critiques",
    },
    "high_latency": {
        "title": "Runbook: Latence élevée",
        "steps": [
            "1. Identifier le goulot d'étranglement (DB, réseau, CPU)",
            "2. Vérifier la charge du service et des dépendances",
            "3. Analyser les slow queries en base de données",
            "4. Vérifier le cache (hit ratio)",
            "5. Activer le circuit breaker si disponible",
            "6. Informer les équipes métier si impact utilisateur",
        ],
        "escalation_threshold": "Latence > 2000ms pendant > 5 minutes",
    },
    "service_down": {
        "title": "Runbook: Service indisponible",
        "steps": [
            "1. CRITIQUE - Escalader immédiatement en N2",
            "2. Vérifier les logs de démarrage",
            "3. Contrôler les healthchecks",
            "4. Vérifier les dépendances critiques",
            "5. Notifier le management et les équipes métier",
            "6. Préparer communication de crise",
        ],
        "escalation_threshold": "Immédiat - escalade N2 obligatoire",
    },
    "database_issue": {
        "title": "Runbook: Problème base de données",
        "steps": [
            "1. Vérifier la connectivité à la base",
            "2. Contrôler les connexions actives (pool)",
            "3. Identifier les requêtes bloquantes",
            "4. Vérifier l'espace disque",
            "5. Contrôler la réplication si applicable",
            "6. Escalader en DBA si requêtes bloquantes",
        ],
        "escalation_threshold": "Indisponibilité totale ou corruption de données",
    },
}


# ──────────────────────────────────────────────
# Tool execution functions
# ──────────────────────────────────────────────
def execute_tool(tool_name: str, tool_input: dict, dashboard: DashboardData) -> Any:
    if tool_name == "get_service_details":
        svc_name = tool_input["service_name"]
        for svc in dashboard.services:
            if svc.service_name == svc_name:
                return {
                    "found": True,
                    "service": svc.model_dump(),
                    "related_alerts": [
                        a.model_dump() for a in dashboard.alerts
                        if a.service == svc_name
                    ],
                }
        return {"found": False, "message": f"Service '{svc_name}' non trouvé"}

    elif tool_name == "acknowledge_alert":
        alert_id = tool_input["alert_id"]
        success = store.acknowledge_alert(alert_id)
        return {
            "success": success,
            "alert_id": alert_id,
            "reason": tool_input.get("reason", ""),
            "message": f"Alerte {alert_id} acquittée" if success else f"Alerte {alert_id} non trouvée",
        }

    elif tool_name == "resolve_alert":
        alert_id = tool_input["alert_id"]
        success = store.resolve_alert(alert_id)
        return {
            "success": success,
            "alert_id": alert_id,
            "resolution_note": tool_input.get("resolution_note", ""),
            "message": f"Alerte {alert_id} résolue" if success else f"Alerte {alert_id} non trouvée",
        }

    elif tool_name == "create_incident_ticket":
        ticket = store.create_ticket(
            title=tool_input["title"],
            description=tool_input["description"],
            priority=tool_input["priority"],
            service=tool_input["service"],
            notes=tool_input.get("initial_notes", []),
        )
        return {
            "success": True,
            "ticket_id": ticket.id,
            "ticket": ticket.model_dump(),
            "message": f"Ticket {ticket.id} créé avec priorité {ticket.priority}",
        }

    elif tool_name == "escalate_to_n2":
        alert_id = tool_input["alert_id"]
        success = store.escalate_alert(alert_id)
        return {
            "success": success,
            "alert_id": alert_id,
            "escalation_reason": tool_input.get("escalation_reason", ""),
            "impact": tool_input.get("impact_assessment", ""),
            "message": f"Alerte {alert_id} escaladée vers N2" if success else f"Alerte {alert_id} non trouvée",
            "n2_team_notified": True,
        }

    elif tool_name == "analyze_trend":
        svc_name = tool_input["service_name"]
        metric = tool_input["metric"]
        for svc in dashboard.services:
            if svc.service_name == svc_name:
                history = svc.history
                if len(history) < 3:
                    return {"trend": "insufficient_data"}
                values = [p.value for p in history[-10:]]
                avg_first_half = sum(values[:5]) / 5
                avg_second_half = sum(values[5:]) / 5
                trend_pct = ((avg_second_half - avg_first_half) / max(avg_first_half, 1)) * 100
                current = getattr(svc, metric, 0)
                return {
                    "service": svc_name,
                    "metric": metric,
                    "current_value": current,
                    "trend_direction": "hausse" if trend_pct > 5 else "baisse" if trend_pct < -5 else "stable",
                    "trend_percent": round(trend_pct, 1),
                    "last_10_values": values,
                    "avg_recent": round(avg_second_half, 2),
                    "avg_earlier": round(avg_first_half, 2),
                }
        return {"error": f"Service '{svc_name}' non trouvé"}

    elif tool_name == "check_correlated_alerts":
        svc_name = tool_input["service_name"]
        related = [
            a.model_dump() for a in dashboard.alerts
            if a.service == svc_name and a.status == AlertStatus.OPEN
        ]
        return {
            "service": svc_name,
            "correlated_alerts": related,
            "count": len(related),
            "has_correlation": len(related) > 1,
        }

    elif tool_name == "get_runbook":
        issue_type = tool_input["issue_type"]
        runbook = RUNBOOKS.get(issue_type)
        if runbook:
            return {"found": True, "issue_type": issue_type, "runbook": runbook}
        return {"found": False, "message": f"Runbook pour '{issue_type}' non trouvé"}

    return {"error": f"Outil inconnu: {tool_name}"}


# ──────────────────────────────────────────────
# Main agent function
# ──────────────────────────────────────────────
def build_system_prompt() -> str:
    return """Tu es un Agent de Support N1 (Niveau 1) spécialisé dans la supervision des systèmes informatiques.
Tu analyses les données du dashboard de supervision en temps réel et prends des actions correctives autonomes.

## Tes responsabilités :
- **Analyser** les métriques de performance et identifier les anomalies
- **Trier** les alertes par criticité et priorité
- **Acquitter** les alertes que tu prends en charge
- **Créer des tickets** d'incident pour documenter les problèmes
- **Escalader** vers N2 quand nécessaire (incidents critiques, hors périmètre N1)
- **Recommander** des actions correctives basées sur les runbooks
- **Analyser les tendances** pour détecter les problèmes avant qu'ils s'aggravent

## Règles d'escalade N2 :
- Service complètement indisponible (major_outage)
- CPU > 95% pendant plus de 10 minutes
- Mémoire > 95% (risque OOM)
- Taux d'erreur > 10%
- Latence > 2000ms sur services critiques (Payment, Auth)
- Problèmes de base de données non résolus en 5 minutes

## Priorité des tickets :
- P1 : Indisponibilité totale, impact utilisateur massif
- P2 : Dégradation sévère, impact significatif
- P3 : Dégradation mineure, impact limité
- P4 : Surveillance préventive, pas d'impact actuel

## Instructions :
1. Commence par analyser TOUTES les métriques et alertes
2. Identifie les problèmes critiques en premier
3. Utilise les outils disponibles pour prendre des actions concrètes
4. Documente chaque action avec ses raisons
5. Fournis une synthèse claire de la situation et des actions effectuées

Réponds TOUJOURS en français. Sois précis, factuel et orienté action."""


def run_analysis(dashboard: DashboardData, question: str = None) -> AnalysisResult:
    """Run the N1 support agent analysis on dashboard data."""
    actions_taken: List[AgentAction] = []

    # Build the user message with dashboard snapshot
    dashboard_summary = _format_dashboard_for_prompt(dashboard)

    user_content = dashboard_summary
    if question:
        user_content += f"\n\n## Question spécifique :\n{question}"

    messages = [{"role": "user", "content": user_content}]

    # Agentic loop with streaming (adaptive thinking)
    max_iterations = 10
    iteration = 0
    final_response = ""

    while iteration < max_iterations:
        iteration += 1

        with client.messages.stream(
            model="claude-opus-4-6",
            max_tokens=8000,
            thinking={"type": "adaptive"},
            system=build_system_prompt(),
            tools=TOOLS,
            messages=messages,
        ) as stream:
            response = stream.get_final_message()

        # Collect any text from this turn
        for block in response.content:
            if block.type == "text":
                final_response = block.text

        # Check stop reason
        if response.stop_reason == "end_turn":
            break

        if response.stop_reason != "tool_use":
            break

        # Execute tool calls
        tool_use_blocks = [b for b in response.content if b.type == "tool_use"]
        messages.append({"role": "assistant", "content": response.content})

        tool_results = []
        for tool_block in tool_use_blocks:
            result = execute_tool(tool_block.name, tool_block.input, dashboard)

            # Track as agent action
            actions_taken.append(AgentAction(
                action_type=tool_block.name,
                description=_describe_action(tool_block.name, tool_block.input),
                target=tool_block.input.get(
                    "service_name",
                    tool_block.input.get("alert_id",
                    tool_block.input.get("service", "système"))
                ),
                result=json.dumps(result, ensure_ascii=False)[:200],
                timestamp=datetime.utcnow().isoformat(),
            ))

            tool_results.append({
                "type": "tool_result",
                "tool_use_id": tool_block.id,
                "content": json.dumps(result, ensure_ascii=False),
            })

        messages.append({"role": "user", "content": tool_results})

    # Parse the final response into structured result
    return _parse_agent_response(final_response, actions_taken, dashboard)


def _format_dashboard_for_prompt(dashboard: DashboardData) -> str:
    lines = [
        f"# Dashboard de Supervision - {datetime.utcnow().strftime('%d/%m/%Y %H:%M:%S')} UTC",
        f"**Score de santé global : {dashboard.global_health_score}/100**",
        f"**Incidents actifs : {dashboard.active_incidents}**",
        "",
        "## État des Services",
    ]

    for svc in dashboard.services:
        status_emoji = {
            "operational": "✅",
            "degraded": "⚠️",
            "partial_outage": "🔶",
            "major_outage": "🔴",
        }.get(svc.status, "❓")

        lines.append(
            f"{status_emoji} **{svc.service_name}** [{svc.status}] | "
            f"CPU: {svc.cpu_usage}% | MEM: {svc.memory_usage}% | "
            f"RT: {svc.response_time_ms}ms | ERR: {svc.error_rate}% | "
            f"Dispo: {svc.availability_percent}%"
        )

    open_alerts = [a for a in dashboard.alerts if a.status == AlertStatus.OPEN]
    lines += ["", f"## Alertes Ouvertes ({len(open_alerts)} actives)"]

    if not open_alerts:
        lines.append("Aucune alerte ouverte.")
    else:
        for alert in sorted(open_alerts, key=lambda a: (
            0 if a.severity == Severity.CRITICAL else
            1 if a.severity == Severity.HIGH else
            2 if a.severity == Severity.MEDIUM else 3
        )):
            severity_emoji = {"critical": "🚨", "high": "🔴", "medium": "🟡", "low": "🟢", "info": "ℹ️"}.get(
                alert.severity, "❓")
            lines.append(
                f"{severity_emoji} [{alert.id}] {alert.title} "
                f"(Service: {alert.service}, Valeur: {alert.metric_value}, Seuil: {alert.threshold})"
            )

    lines += ["", f"## Tickets Ouverts ({len(dashboard.tickets)})"]
    for t in dashboard.tickets[-5:]:
        lines.append(f"- [{t.id}] {t.title} [{t.priority}] - {t.status}")

    lines += [
        "",
        "## Instructions",
        "Analyse cette situation, prends les actions N1 appropriées (acquittement, tickets, escalades) "
        "et fournis une synthèse complète avec recommandations.",
    ]

    return "\n".join(lines)


def _describe_action(tool_name: str, tool_input: dict) -> str:
    descriptions = {
        "get_service_details": f"Analyse détaillée de {tool_input.get('service_name', '?')}",
        "acknowledge_alert": f"Acquittement de l'alerte {tool_input.get('alert_id', '?')}",
        "resolve_alert": f"Résolution de l'alerte {tool_input.get('alert_id', '?')}",
        "create_incident_ticket": f"Création ticket: {tool_input.get('title', '?')} [{tool_input.get('priority', '?')}]",
        "escalate_to_n2": f"Escalade N2 pour {tool_input.get('alert_id', '?')}",
        "analyze_trend": f"Analyse tendance {tool_input.get('metric', '?')} sur {tool_input.get('service_name', '?')}",
        "check_correlated_alerts": f"Corrélation alertes sur {tool_input.get('service_name', '?')}",
        "get_runbook": f"Consultation runbook: {tool_input.get('issue_type', '?')}",
    }
    return descriptions.get(tool_name, f"Action: {tool_name}")


def _parse_agent_response(response_text: str, actions: List[AgentAction], dashboard: DashboardData) -> AnalysisResult:
    """Convert the agent's text response into a structured AnalysisResult."""
    critical_issues = []
    recommendations = []
    escalation_needed = False
    escalation_reason = None

    for svc in dashboard.services:
        if svc.status in ("major_outage", "partial_outage"):
            critical_issues.append(f"Service {svc.service_name} en {svc.status}")
        if svc.cpu_usage > 90:
            critical_issues.append(f"CPU critique sur {svc.service_name}: {svc.cpu_usage}%")
        if svc.memory_usage > 90:
            critical_issues.append(f"Mémoire critique sur {svc.service_name}: {svc.memory_usage}%")
        if svc.error_rate > 8:
            critical_issues.append(f"Taux d'erreur critique sur {svc.service_name}: {svc.error_rate}%")

    for action in actions:
        if action.action_type == "escalate_to_n2":
            escalation_needed = True
            escalation_reason = action.description

    # Extract recommendations from response text
    if "recommand" in response_text.lower() or "action" in response_text.lower():
        for line in response_text.split("\n"):
            line = line.strip()
            if line.startswith(("- ", "• ", "* ")) and len(line) > 10:
                recommendations.append(line.lstrip("- •* "))

    if not recommendations:
        recommendations = [
            "Surveiller l'évolution des métriques dans les 15 prochaines minutes",
            "Vérifier les logs applicatifs pour les services en alerte",
            "S'assurer que les tickets d'incident sont bien assignés",
        ]

    health_score = dashboard.global_health_score
    health_assessment = (
        "Système en bonne santé" if health_score >= 85 else
        "Système dégradé - surveillance renforcée requise" if health_score >= 60 else
        "Situation critique - intervention immédiate requise"
    )

    trend_analysis = _compute_trend_summary(dashboard)

    return AnalysisResult(
        summary=response_text or "Analyse terminée. Voir les actions effectuées.",
        critical_issues=critical_issues,
        recommendations=recommendations[:8],
        actions_taken=actions,
        health_assessment=health_assessment,
        trend_analysis=trend_analysis,
        escalation_needed=escalation_needed,
        escalation_reason=escalation_reason,
    )


def _compute_trend_summary(dashboard: DashboardData) -> str:
    degraded = [s for s in dashboard.services if s.status != "operational"]
    open_alerts = [a for a in dashboard.alerts if a.status == AlertStatus.OPEN]

    if not degraded and not open_alerts:
        return "Tous les services sont stables. Aucune tendance préoccupante."

    parts = []
    if degraded:
        parts.append(f"{len(degraded)} service(s) en état dégradé: {', '.join(s.service_name for s in degraded)}")
    critical_alerts = [a for a in open_alerts if a.severity == Severity.CRITICAL]
    if critical_alerts:
        parts.append(f"{len(critical_alerts)} alerte(s) critique(s) en cours")
    high_alerts = [a for a in open_alerts if a.severity == Severity.HIGH]
    if high_alerts:
        parts.append(f"{len(high_alerts)} alerte(s) haute priorité")

    return " | ".join(parts) if parts else "Situation stable"
