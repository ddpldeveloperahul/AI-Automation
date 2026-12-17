"""
==============================================================================
CENTRAL MULTI-AGENT ORCHESTRATOR (LANGGRAPH)
==============================================================================
Coordinates the complete sequential and conditional multi-agent lifecycle:
1. Agent 1 analyzes dashboard and plans jobs (with task deduplication).
2. Agent 2 executes research and content draft generation.
3. Orchestrator hands Agent 2's content package over to Agent 3.
4. Agent 3 completes SEO content audit, headings, internal links & ad proposal.
5. Orchestrator hands reviewed content back to Agent 1.
6. Agent 1 reviews and registers the draft in the Approval Queue (for Owner Approval).
7. CONDITIONAL ROUTING:
   - If Owner approval is recorded, Agent 4 prepares platform social drafts.
   - If Owner approval is pending or rejected, content is NOT passed to Agent 4.
8. Customer enquiry analysis is separated into a dedicated standalone workflow.
9. Orchestrator monitors all agent execution statuses and updates the dashboard.
==============================================================================
"""

import json
import logging
from typing import Any, Dict, List, Optional, TypedDict
from langgraph.graph import StateGraph, END

from ai_app.common import output, get_site_business_profile
import ai_app.agent1 as agent1
import ai_app.agent2 as agent2
import ai_app.agent3 as agent3
import ai_app.agent4 as agent4

logger = logging.getLogger("ai_app.orchestrator")

# ------------------------------------------------------------------------------
# 1. Orchestrator State Definition
# ------------------------------------------------------------------------------
class OrchestratorState(TypedDict, total=False):
    cycle_id: Optional[str]
    task_id: Optional[int]
    agent1_report: Dict[str, Any]
    agent2_result: Dict[str, Any]
    agent3_result: Dict[str, Any]
    approval_decision: Dict[str, Any]
    agent4_result: Dict[str, Any]
    workflow_trace: List[str]
    errors: List[str]
    status: str
    owner_approved: bool


# ------------------------------------------------------------------------------
# 2. Node Implementations
# ------------------------------------------------------------------------------
def step_agent1_planning(state: OrchestratorState) -> OrchestratorState:
    trace = list(state.get("workflow_trace", []))
    trace.append("Step 1: Agent 1 (Marketing Manager) inspecting dashboard KPIs and planning jobs.")
    logger.info("Executing Orchestrator Step 1: Agent 1 Planning")

    try:
        report = agent1.run_agent()
        dispatched = report.get("dispatched_tasks", [])
        trace.append(f"Agent 1 planned/verified {len(dispatched)} tasks without duplication.")
        return {
            **state,
            "agent1_report": report,
            "workflow_trace": trace
        }
    except Exception as exc:
        logger.error(f"Agent 1 step error: {exc}")
        errors = list(state.get("errors", []))
        errors.append(f"Agent 1 planning failed: {str(exc)}")
        trace.append(f"Agent 1 encountered error: {str(exc)}")
        return {**state, "errors": errors, "workflow_trace": trace}


def step_agent2_content(state: OrchestratorState) -> OrchestratorState:
    trace = list(state.get("workflow_trace", []))
    trace.append("Step 2: Agent 2 (Research & Content) drafting SEO blog and marketing brief.")
    logger.info("Executing Orchestrator Step 2: Agent 2 Content Generation")

    biz = get_site_business_profile()
    target_topic = biz.get("recommended_topic") or "Buyer's Guide & Solutions"
    audience = biz.get("recommended_audience") or "Target Customers"
    keywords = biz.get("recommended_keywords") or [biz.get("business_name", "products")]
    dispatched_task_id = None

    report = state.get("agent1_report", {})
    for t in report.get("dispatched_tasks", []):
        if t.get("agent") == "agent_2" and t.get("topic"):
            t_low = str(t.get("topic")).lower()
            if not biz.get("site_url") or not any(g in t_low for g in ["marketing automation", "keyword research for seo"]):
                target_topic = t.get("topic")
                audience = t.get("audience", audience)
                keywords = t.get("keywords", keywords)
            dispatched_task_id = t.get("task_id")
            break

    try:
        content_res = agent2.run_agent({
            "topic": target_topic,
            "audience": audience,
            "keywords": keywords,
            "task_id": dispatched_task_id,
            "business_profile": biz,
        })
        is_fallback = content_res.get("package", {}).get("is_fallback", False)
        source_label = "Deterministic Fallback" if is_fallback else "OpenAI LLM"
        trace.append(f"Agent 2 created blog draft (Content #{content_res.get('content_id')}) [{source_label}].")
        return {
            **state,
            "agent2_result": content_res,
            "workflow_trace": trace
        }
    except Exception as exc:
        logger.error(f"Agent 2 step error: {exc}")
        errors = list(state.get("errors", []))
        errors.append(f"Agent 2 content creation failed: {str(exc)}")
        trace.append(f"Agent 2 encountered error: {str(exc)}")
        return {**state, "errors": errors, "workflow_trace": trace}


def step_agent3_seo(state: OrchestratorState) -> OrchestratorState:
    trace = list(state.get("workflow_trace", []))
    trace.append("Step 3: Agent 3 (SEO & Ads) conducting SEO content audit and preparing ad strategy.")
    logger.info("Executing Orchestrator Step 3: Agent 3 SEO & Advertising Review")

    agent2_res = state.get("agent2_result", {})
    package = dict(agent2_res.get("package", {}))

    report = state.get("agent1_report", {})
    for t in report.get("dispatched_tasks", []):
        if t.get("agent") == "agent_3":
            package["task_id"] = t.get("task_id")
            break

    try:
        seo_res = agent3.run_agent(package)
        is_fallback = seo_res.get("result", {}).get("is_fallback", False)
        source_label = "Deterministic Fallback" if is_fallback else "OpenAI LLM"
        trace.append(f"Agent 3 completed SEO review and advertising proposal [{source_label}].")
        return {
            **state,
            "agent3_result": seo_res,
            "workflow_trace": trace
        }
    except Exception as exc:
        logger.error(f"Agent 3 step error: {exc}")
        errors = list(state.get("errors", []))
        errors.append(f"Agent 3 review failed: {str(exc)}")
        trace.append(f"Agent 3 encountered error: {str(exc)}")
        return {**state, "errors": errors, "workflow_trace": trace}


def step_agent1_review_gate(state: OrchestratorState) -> OrchestratorState:
    trace = list(state.get("workflow_trace", []))
    trace.append("Step 4: Agent 1 evaluating Agent 3 output and registering in Human Approval Queue.")
    logger.info("Executing Orchestrator Step 4: Agent 1 Review Gate")

    agent3_res = state.get("agent3_result", {})

    try:
        review_decision = agent1.review_agent3_content(agent3_res)
        approval_id = review_decision.get("approval_id")
        trace.append(f"Submitted to Approval Queue (Approval #{approval_id}). Awaiting Business Owner decision.")
        
        # Check if already approved by human owner (e.g. if explicitly passed in state)
        owner_approved = bool(state.get("owner_approved", False))

        return {
            **state,
            "approval_decision": review_decision,
            "owner_approved": owner_approved,
            "workflow_trace": trace
        }
    except Exception as exc:
        logger.error(f"Agent 1 review gate error: {exc}")
        errors = list(state.get("errors", []))
        errors.append(f"Agent 1 review gate failed: {str(exc)}")
        trace.append(f"Agent 1 review gate error: {str(exc)}")
        return {**state, "errors": errors, "workflow_trace": trace}


def route_after_agent1_review(state: OrchestratorState) -> str:
    """
    STRICT CONDITIONAL ROUTING RULE:
    Do not pass blog content to Agent 4 as approved content until
    the required owner approval is recorded in MySQL.
    """
    owner_approved = state.get("owner_approved", False)
    if owner_approved:
        logger.info("Owner approval recorded: Routing to Agent 4 for social staging.")
        return "agent4_social"
    else:
        logger.info("Owner approval pending: Halting content progression before Agent 4 social staging.")
        return "finalize_cycle"


def step_agent4_social(state: OrchestratorState) -> OrchestratorState:
    trace = list(state.get("workflow_trace", []))
    trace.append("Step 5: Agent 4 (Social Media) staging platform social drafts for OWNER-APPROVED content.")
    logger.info("Executing Orchestrator Step 5: Agent 4 Social Media Drafts for Approved Content")

    agent3_res = state.get("agent3_result", {})
    revised_draft = agent3_res.get("result", {}).get("revised_draft", {})
    content_id = agent3_res.get("content_id")

    try:
        agent4_res = agent4.generate_social_drafts_for_content({
            "content_id": content_id,
            "approved_content": {
                "title": revised_draft.get("title", "Marketing Automation for Business Growth"),
                "body_markdown": revised_draft.get("body_markdown", "")
            },
            "platforms": ["Facebook", "Instagram", "LinkedIn", "YouTube"]
        })

        num_social = len(agent4_res.get("created_social_ids", []))
        trace.append(f"Agent 4 staged {num_social} social drafts for approved content.")

        return {
            **state,
            "agent4_result": agent4_res,
            "workflow_trace": trace
        }
    except Exception as exc:
        logger.error(f"Agent 4 step error: {exc}")
        errors = list(state.get("errors", []))
        errors.append(f"Agent 4 social staging failed: {str(exc)}")
        trace.append(f"Agent 4 encountered error: {str(exc)}")
        return {**state, "errors": errors, "workflow_trace": trace}


def step_finalize_cycle(state: OrchestratorState) -> OrchestratorState:
    trace = list(state.get("workflow_trace", []))
    trace.append("Step 6: Orchestrator final inspection complete. All MySQL records persisted and dashboard updated.")
    logger.info("Finalizing Multi-Agent Orchestrator Cycle")

    from ai_app.models import ActivityLog

    errors = state.get("errors", [])
    status_str = "completed" if not errors else "completed_with_warnings"
    owner_approved = state.get("owner_approved", False)

    try:
        chips = [["Cycle Complete", "green"]]
        if not owner_approved:
            chips.append(["Owner Approval Pending", "amber"])
        else:
            chips.append(["Social Staged", "blue"])

        ActivityLog.objects.create(
            agent="orch",
            category="ai",
            what="<b>Autonomous Multi-Agent Cycle Completed</b>",
            why="Agents 1, 2, and 3 coordinated planning, SEO content creation, and registered draft in Human Approval Queue." if not owner_approved else "Agents 1, 2, 3, and 4 completed full cycle including owner-approved social staging.",
            workflow_path=["Agent 1", "Agent 2", "Agent 3", "Approval Queue"] + (["Agent 4"] if owner_approved else []),
            chips=chips
        )
    except Exception as exc:
        logger.warning(f"Final ActivityLog failed: {exc}")

    return {
        **state,
        "status": status_str,
        "workflow_trace": trace
    }


# ------------------------------------------------------------------------------
# 3. LangGraph Workflow Construction
# ------------------------------------------------------------------------------
def build_orchestrator():
    graph = StateGraph(OrchestratorState)

    graph.add_node("agent1_planning", step_agent1_planning)
    graph.add_node("agent2_content", step_agent2_content)
    graph.add_node("agent3_seo", step_agent3_seo)
    graph.add_node("agent1_review_gate", step_agent1_review_gate)
    graph.add_node("agent4_social", step_agent4_social)
    graph.add_node("finalize_cycle", step_finalize_cycle)

    graph.set_entry_point("agent1_planning")
    graph.add_edge("agent1_planning", "agent2_content")
    graph.add_edge("agent2_content", "agent3_seo")
    graph.add_edge("agent3_seo", "agent1_review_gate")

    # Conditional Routing: Only pass content to Agent 4 if owner approval is recorded
    graph.add_conditional_edges(
        "agent1_review_gate",
        route_after_agent1_review,
        {
            "agent4_social": "agent4_social",
            "finalize_cycle": "finalize_cycle"
        }
    )
    graph.add_edge("agent4_social", "finalize_cycle")
    graph.add_edge("finalize_cycle", END)

    return graph.compile()


def run_full_cycle(initial_params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Executes the complete multi-agent lifecycle across Agents 1, 2, and 3,
    and conditionally Agent 4 if owner approval is already recorded.
    """
    params = initial_params or {}
    state_in: OrchestratorState = {
        "cycle_id": params.get("cycle_id"),
        "owner_approved": bool(params.get("owner_approved", False)),
        "workflow_trace": ["Initiating Autonomous Multi-Agent Cycle."],
        "errors": []
    }

    orchestrator = build_orchestrator()
    final_state = orchestrator.invoke(state_in)

    return {
        "status": final_state.get("status", "completed"),
        "workflow_trace": final_state.get("workflow_trace", []),
        "agent1_planning": final_state.get("agent1_report", {}),
        "agent2_content_id": final_state.get("agent2_result", {}).get("content_id"),
        "agent3_seo": final_state.get("agent3_result", {}).get("result", {}).get("seo_review", {}),
        "approval_decision": final_state.get("approval_decision", {}),
        "owner_approved": final_state.get("owner_approved", False),
        "agent4_social_count": len(final_state.get("agent4_result", {}).get("created_social_ids", [])),
        "errors": final_state.get("errors", [])
    }


def run_approved_content_social_workflow(content_id: int) -> Dict[str, Any]:
    """
    Standalone workflow triggered when Business Owner approves content.
    Agent 4 consumes the approved content to stage social drafts.
    """
    from ai_app.models import AgentContent

    try:
        content = AgentContent.objects.get(id=content_id)
        if content.status not in ['approved', 'wp_draft_created']:
            return {
                "status": "error",
                "message": f"Content #{content_id} has not been approved by the Business Owner (status: {content.status})."
            }

        title = content.revised_title or content.blog_draft_title
        body = content.revised_body or content.blog_draft_body

        res = agent4.generate_social_drafts_for_content({
            "content_id": content.id,
            "approved_content": {
                "title": title,
                "body_markdown": body
            },
            "platforms": ["Facebook", "Instagram", "LinkedIn", "YouTube"]
        })
        return {
            "status": "success",
            "content_id": content_id,
            "social_drafts_created": len(res.get("created_social_ids", [])),
            "social_ids": res.get("created_social_ids", [])
        }
    except AgentContent.DoesNotExist:
        return {"status": "error", "message": f"AgentContent with id {content_id} not found."}
    except Exception as exc:
        logger.error(f"Error in approved content social workflow: {exc}")
        return {"status": "error", "message": str(exc)}


def run_customer_enquiry_workflow(enquiries: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """
    Dedicated standalone workflow: Processes customer enquiries, performs sentiment
    and priority analysis, and stages suggested replies with strict human review rules.
    NEVER sends replies automatically.
    """
    logger.info("Executing Customer Enquiry Analysis & Reply Suggestion Workflow")
    return agent4.process_customer_enquiries(enquiries)


if __name__ == "__main__":
    res = run_full_cycle()
    output(res)

