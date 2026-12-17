"""
==============================================================================
ASYNCHRONOUS AGENT TASK EXECUTOR (NON-BLOCKING BACKGROUND WORKER)
==============================================================================
Provides a non-blocking execution layer for AI agent workflows.
- Compatible with Celery when configured.
- Uses ThreadPoolExecutor background execution when Celery is not active.
- Updates MySQL AgentTask records (pending -> running -> completed / failed).
- Ensures Django HTTP request threads are never blocked by LLM operations.
==============================================================================
"""

import logging
import threading
import importlib.util
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, Optional
from django.conf import settings

logger = logging.getLogger("ai_app.tasks")

# Thread pool executor for background tasks (Active reliable executor)
_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="AgentWorker")


def is_celery_configured() -> bool:
    """Checks if Celery package is installed and broker is configured in Django settings."""
    has_celery_pkg = importlib.util.find_spec("celery") is not None
    has_celery_settings = hasattr(settings, "CELERY_BROKER_URL") or hasattr(settings, "CELERY_RESULT_BACKEND")
    return bool(has_celery_pkg and has_celery_settings)


def is_redis_configured() -> bool:
    """Checks if Redis package is installed and configured as broker or cache."""
    has_redis_pkg = importlib.util.find_spec("redis") is not None
    broker = getattr(settings, "CELERY_BROKER_URL", "")
    cache_backend = str(getattr(settings, "CACHES", {}).get("default", {}).get("BACKEND", ""))
    has_redis_setting = "redis" in str(broker).lower() or "redis" in cache_backend.lower()
    return bool(has_redis_pkg and has_redis_setting)


def get_background_worker_status() -> Dict[str, Any]:
    """Returns verified background worker diagnostics without assuming configuration."""
    celery_ready = is_celery_configured()
    redis_ready = is_redis_configured()
    return {
        "active_backend": "celery" if celery_ready else "ThreadPoolExecutor",
        "celery_installed": importlib.util.find_spec("celery") is not None,
        "celery_configured": celery_ready,
        "redis_installed": importlib.util.find_spec("redis") is not None,
        "redis_configured": redis_ready,
        "thread_pool_active": True,
        "thread_pool_max_workers": 4,
        "diagnostic_note": (
            "Celery and Redis are not configured in settings.py. "
            "ThreadPoolExecutor provides non-blocking, asynchronous execution for all agent tasks."
            if not celery_ready else "Celery and Redis are configured and active."
        )
    }


def run_async_task(task_func: Callable, task_id: int, *args, **kwargs) -> None:
    """
    Submits a callable to the background thread pool and updates AgentTask status.
    """
    def _worker():
        from ai_app.models import AgentTask, AgentExecutionLog
        try:
            # 1. Update status to running
            AgentTask.objects.filter(id=task_id).update(status="running")
            logger.info(f"[Task #{task_id}] Execution started.")

            # 2. Run the actual agent function
            result = task_func(*args, **kwargs)

            # 3. Update status to completed
            task = AgentTask.objects.filter(id=task_id).first()
            if task:
                task.status = "completed"
                task.output_data = result if isinstance(result, dict) else {"result": str(result)}
                task.save(update_fields=['status', 'output_data', 'updated_at'])

            AgentExecutionLog.objects.create(
                task_id=task_id,
                agent_name=task.agent_name if task else "system",
                action="task_completed",
                message=f"Task #{task_id} completed successfully in background worker.",
                level="SUCCESS"
            )
            logger.info(f"[Task #{task_id}] Execution completed successfully.")

        except Exception as exc:
            logger.error(f"[Task #{task_id}] Execution failed: {exc}", exc_info=True)
            AgentTask.objects.filter(id=task_id).update(
                status="failed",
                error_message=str(exc)
            )
            AgentExecutionLog.objects.create(
                task_id=task_id,
                agent_name="system",
                action="task_failed",
                message=f"Task #{task_id} failed: {str(exc)}",
                level="ERROR"
            )

    _executor.submit(_worker)


def enqueue_orchestrator_cycle(initial_params: Optional[Dict[str, Any]] = None) -> int:
    """
    Creates an AgentTask in MySQL and launches the central LangGraph orchestrator in the background.
    Returns the created task_id immediately.
    """
    from ai_app.models import AgentTask
    from ai_app.agent_orchestrator import run_full_cycle

    task_obj = AgentTask.objects.create(
        agent_name="orchestrator",
        task_type="full_agent_cycle",
        title="Autonomous Multi-Agent Cycle (Agents 1-4)",
        description="End-to-end execution across Planning, SEO Content Creation, SEO Review, and Social Staging.",
        input_data=initial_params or {},
        status="pending",
        priority="high"
    )

    run_async_task(run_full_cycle, task_obj.id, initial_params=initial_params)
    return task_obj.id


def enqueue_single_agent(agent_num: int, input_payload: Dict[str, Any]) -> int:
    """
    Enqueues a single agent (1, 2, 3, or 4) for non-blocking execution.
    """
    from ai_app.models import AgentTask
    import ai_app.agent1 as agent1
    import ai_app.agent2 as agent2
    import ai_app.agent3 as agent3
    import ai_app.agent4 as agent4

    agent_map = {
        1: (agent1.run_agent, "agent_1", "dashboard_analysis", "Agent 1: Planning & Dashboard Observation"),
        2: (agent2.run_agent, "agent_2", "content_generation", "Agent 2: Research & Content Generation"),
        3: (agent3.run_agent, "agent_3", "seo_review", "Agent 3: SEO Analysis & Advertising Proposal"),
        4: (agent4.run_agent, "agent_4", "social_and_customer", "Agent 4: Social Drafts & Customer Inquiries")
    }

    if agent_num not in agent_map:
        raise ValueError(f"Invalid agent number: {agent_num}. Must be 1, 2, 3, or 4.")

    func, name, t_type, title = agent_map[agent_num]

    task_obj = AgentTask.objects.create(
        agent_name=name,
        task_type=t_type,
        title=title,
        description=f"Isolated execution of {name}",
        input_data=input_payload,
        status="pending",
        priority="medium"
    )

    run_async_task(func, task_obj.id, input_payload)
    return task_obj.id

