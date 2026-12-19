"""Typed workflow state and structured agent output contracts for the AI Orchestrator."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class AgentStepResult:
    agent_name: str
    status: str  # "completed" | "skipped" | "failed"
    summary: str
    data: Dict[str, Any] = field(default_factory=dict)
    attempts: int = 1
    error: Optional[str] = None


@dataclass
class WorkflowState:
    run_id: str
    user_id: str
    user_role: str
    language: str
    goal: str
    context: Dict[str, Any] = field(default_factory=dict)
    selected_agents: List[str] = field(default_factory=list)
    step_outputs: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    execution_trace: List[Dict[str, Any]] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    requires_approval: bool = False
    recommendation: Dict[str, Any] = field(default_factory=dict)
    final_response_en: str = ""
    final_response_te: str = ""
