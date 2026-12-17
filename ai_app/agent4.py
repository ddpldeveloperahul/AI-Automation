"""
==============================================================================
AGENT 4: SOCIAL MEDIA & CUSTOMER ASSISTANT
==============================================================================
Main Responsibility:
- Direct API Integrations (contained entirely within this agent file):
  1. OpenAI API (via common.py)
  2. Facebook Graph API (Page posts & comments)
  3. Instagram Graph API (Media comments & direct messages)
  4. LinkedIn API (Organization engagement & updates)
  5. YouTube Data API (Video comment threads)
  6. WhatsApp Business Cloud API (Customer enquiry ingestion)
  7. WordPress Comments API (Blog comment threads)
  8. CRM Adapter (Internal Django ORM / External CRM Webhooks)
- Adapts approved content into platform-native social drafts:
  * Facebook post drafts
  * Instagram captions and hashtags
  * LinkedIn professional posts
  * YouTube video descriptions
- Ingests incoming customer enquiries from multi-channel APIs.
- Generates suggested customer replies with intent classification.
- Recommends lead priority (low, medium, high, urgent).
- Flags high-friction / complaint messages for human escalation.
- Saves social drafts into `SocialMediaDraft` and reply suggestions in `CustomerReplySuggestion`.
- STRICT SAFETY RULES:
  * Never automatically send customer replies or WhatsApp messages.
  * Customer replies are strictly suggestions requiring human review and approval.
  * Never publish social media posts automatically.
==============================================================================
"""

import os
import re
import json
import logging
from typing import Any, Dict, List, Optional, TypedDict
import requests
from langgraph.graph import StateGraph, END

from ai_app.common import (
    ask_json, get_openai_api_key, output, get_env, get_env_bool,
    make_api_response, STATUS_NOT_CONFIGURED, STATUS_CONFIGURED,
    STATUS_CONNECTED, STATUS_ERROR, STATUS_PERMISSION_REQUIRED, STATUS_DISABLED,
    get_wordpress_site_url, get_wordpress_credentials, get_wordpress_auth_header, is_wordpress_draft_only,
    get_site_business_profile
)

logger = logging.getLogger("ai_app.agent4")

API_TIMEOUT = 12.0

# ------------------------------------------------------------------------------
# 1. State Definition
# ------------------------------------------------------------------------------
class Agent4State(TypedDict, total=False):
    request: Dict[str, Any]
    social_drafts: List[Dict[str, Any]]
    customer_reply_suggestions: List[Dict[str, Any]]
    external_enquiries: List[Dict[str, Any]]
    task_id: Optional[int]
    created_social_ids: List[int]
    created_reply_ids: List[int]
    error: Optional[str]
    is_fallback: bool
    generation_source: str


SYSTEM_PROMPT = """You are Agent 4 — Social Media & Customer Assistant.
Your dual responsibilities are:
1. Adapting marketing content into platform-specific social media drafts (Facebook, Instagram, LinkedIn, YouTube).
2. Analyzing customer messages, recommending lead priority, and suggesting professional, helpful replies.

Strict Safety Rules:
- Never publish social media posts automatically. All posts remain drafts.
- Customer replies are strictly suggestions requiring human review before sending.
- If a customer expresses dissatisfaction, anger, or complex custom needs, set needs_human_escalation to true.

Return ONLY valid JSON with this exact structure:
{
  "social_drafts": [
    {
      "platform": "Facebook",
      "post_text": "Engaging Facebook post text...",
      "hashtags": ["#marketing", "#businessgrowth"]
    },
    {
      "platform": "Instagram",
      "post_text": "Visual Instagram caption...",
      "hashtags": ["#crm", "#automation", "#salesfunnel"]
    },
    {
      "platform": "LinkedIn",
      "post_text": "Professional LinkedIn thought leadership post...",
      "hashtags": ["#Leadership", "#MarketingAutomation", "#B2B"]
    },
    {
      "platform": "YouTube",
      "post_text": "Video title and detailed video description with chapter outline...",
      "hashtags": ["#Tutorial", "#CRM"]
    }
  ],
  "customer_reply_suggestions": [
    {
      "lead_id": 1,
      "customer_message": "Original message",
      "suggested_reply": "Polite, professional proposed response",
      "intent": "pricing_inquiry",
      "lead_priority": "high",
      "needs_human_escalation": false,
      "escalation_reason": ""
    }
  ],
  "handover_notes": ["All social copy staged in draft status", "Replies staged for human review"]
}
"""

# ==============================================================================
# 2. Direct External API Integrations (Agent 4 Owned)
# ==============================================================================

def fetch_facebook_comments(page_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Fetches recent customer comments on company Facebook page posts.
    Endpoint: https://graph.facebook.com/v20.0/{page_id}/feed
    """
    pid = page_id or get_env("FACEBOOK_PAGE_ID")
    token = get_env("META_ACCESS_TOKEN")

    if not pid or not token:
        return make_api_response(
            success=False,
            status=STATUS_NOT_CONFIGURED,
            provider="facebook_graph",
            error="FACEBOOK_PAGE_ID or META_ACCESS_TOKEN is not configured in .env"
        )

    url = f"https://graph.facebook.com/v20.0/{pid}/feed"
    params = {
        "access_token": token,
        "fields": "id,message,created_time,comments{id,message,from,created_time}",
        "limit": 5
    }

    try:
        resp = requests.get(url, params=params, timeout=API_TIMEOUT)
        if resp.status_code == 200:
            posts = resp.json().get("data", [])
            comments = []
            for p in posts:
                for c in p.get("comments", {}).get("data", []):
                    comments.append({
                        "channel": "facebook",
                        "comment_id": c.get("id"),
                        "message": c.get("message"),
                        "from_name": c.get("from", {}).get("name", "Facebook User"),
                        "created_time": c.get("created_time")
                    })
            return make_api_response(success=True, status=STATUS_CONNECTED, provider="facebook_graph", data=comments)
        elif resp.status_code in [401, 403]:
            return make_api_response(success=False, status=STATUS_PERMISSION_REQUIRED, provider="facebook_graph", error="Facebook Graph API token unauthorized or expired")
        else:
            return make_api_response(success=False, status=STATUS_ERROR, provider="facebook_graph", error=f"Facebook API HTTP {resp.status_code}")
    except requests.RequestException as exc:
        return make_api_response(success=False, status=STATUS_ERROR, provider="facebook_graph", error=str(exc))


def fetch_instagram_comments(instagram_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Fetches comments and customer mentions from Instagram Graph API.
    Endpoint: https://graph.facebook.com/v20.0/{instagram_account_id}/media
    """
    ig_id = instagram_id or get_env("INSTAGRAM_BUSINESS_ACCOUNT_ID")
    token = get_env("META_ACCESS_TOKEN")

    if not ig_id or not token:
        return make_api_response(
            success=False,
            status=STATUS_NOT_CONFIGURED,
            provider="instagram_graph",
            error="INSTAGRAM_BUSINESS_ACCOUNT_ID or META_ACCESS_TOKEN not configured"
        )

    url = f"https://graph.facebook.com/v20.0/{ig_id}/media"
    params = {
        "access_token": token,
        "fields": "id,caption,comments{id,text,username,timestamp}",
        "limit": 5
    }

    try:
        resp = requests.get(url, params=params, timeout=API_TIMEOUT)
        if resp.status_code == 200:
            media_list = resp.json().get("data", [])
            comments = []
            for m in media_list:
                for c in m.get("comments", {}).get("data", []):
                    comments.append({
                        "channel": "instagram",
                        "comment_id": c.get("id"),
                        "message": c.get("text"),
                        "from_name": c.get("username", "Instagram User"),
                        "created_time": c.get("timestamp")
                    })
            return make_api_response(success=True, status=STATUS_CONNECTED, provider="instagram_graph", data=comments)
        else:
            return make_api_response(success=False, status=STATUS_ERROR, provider="instagram_graph", error=f"Instagram API HTTP {resp.status_code}")
    except requests.RequestException as exc:
        return make_api_response(success=False, status=STATUS_ERROR, provider="instagram_graph", error=str(exc))


def fetch_linkedin_engagement(organization_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Fetches organizational posts and comments from LinkedIn Community Management API.
    """
    org_id = organization_id or get_env("LINKEDIN_ORGANIZATION_ID")
    token = get_env("LINKEDIN_ACCESS_TOKEN")

    if not org_id or not token:
        return make_api_response(
            success=False,
            status=STATUS_NOT_CONFIGURED,
            provider="linkedin_api",
            error="LINKEDIN_ORGANIZATION_ID or LINKEDIN_ACCESS_TOKEN is not configured"
        )

    url = "https://api.linkedin.com/v2/organizationalEntityAcls"
    headers = {"Authorization": f"Bearer {token}", "X-Restli-Protocol-Version": "2.0.0"}
    params = {"q": "roleAssignee"}

    try:
        resp = requests.get(url, headers=headers, params=params, timeout=API_TIMEOUT)
        if resp.status_code == 200:
            return make_api_response(success=True, status=STATUS_CONNECTED, provider="linkedin_api", data=resp.json().get("elements", []))
        elif resp.status_code in [401, 403]:
            return make_api_response(success=False, status=STATUS_PERMISSION_REQUIRED, provider="linkedin_api", error="LinkedIn authorization token invalid or insufficient scopes")
        else:
            return make_api_response(success=False, status=STATUS_ERROR, provider="linkedin_api", error=f"LinkedIn HTTP {resp.status_code}")
    except requests.RequestException as exc:
        return make_api_response(success=False, status=STATUS_ERROR, provider="linkedin_api", error=str(exc))


def fetch_youtube_comments(channel_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Fetches recent customer comments across channel videos via YouTube Data API v3.
    """
    api_key = get_env("YOUTUBE_API_KEY")
    chan_id = channel_id or get_env("YOUTUBE_CHANNEL_ID")

    if not api_key or not chan_id:
        return make_api_response(
            success=False,
            status=STATUS_NOT_CONFIGURED,
            provider="youtube_data",
            error="YOUTUBE_API_KEY or YOUTUBE_CHANNEL_ID is not configured"
        )

    url = "https://www.googleapis.com/youtube/v3/commentThreads"
    params = {
        "part": "snippet",
        "allThreadsRelatedToChannelId": chan_id,
        "maxResults": 10,
        "key": api_key
    }

    try:
        resp = requests.get(url, params=params, timeout=API_TIMEOUT)
        if resp.status_code == 200:
            items = resp.json().get("items", [])
            comments = []
            for item in items:
                top = item.get("snippet", {}).get("topLevelComment", {}).get("snippet", {})
                comments.append({
                    "channel": "youtube",
                    "comment_id": item.get("id"),
                    "from_name": top.get("authorDisplayName", "YouTube User"),
                    "message": top.get("textDisplay", ""),
                    "published_at": top.get("publishedAt")
                })
            return make_api_response(success=True, status=STATUS_CONNECTED, provider="youtube_data", data=comments)
        else:
            return make_api_response(success=False, status=STATUS_ERROR, provider="youtube_data", error=f"YouTube HTTP {resp.status_code}")
    except requests.RequestException as exc:
        return make_api_response(success=False, status=STATUS_ERROR, provider="youtube_data", error=str(exc))


def fetch_whatsapp_enquiries() -> Dict[str, Any]:
    """
    Ingests customer enquiries from WhatsApp Business Cloud API.
    CRITICAL RULE: Receiving & reading only. Never sends messages automatically.
    """
    phone_id = get_env("WHATSAPP_PHONE_NUMBER_ID")
    token = get_env("WHATSAPP_ACCESS_TOKEN")

    if not phone_id or not token:
        return make_api_response(
            success=False,
            status=STATUS_NOT_CONFIGURED,
            provider="whatsapp_cloud",
            error="WHATSAPP_PHONE_NUMBER_ID or WHATSAPP_ACCESS_TOKEN not configured"
        )

    # In production, incoming WhatsApp messages arrive via Webhook.
    # Cloud API health check probe:
    url = f"https://graph.facebook.com/v20.0/{phone_id}"
    params = {"access_token": token}

    try:
        resp = requests.get(url, params=params, timeout=API_TIMEOUT)
        if resp.status_code == 200:
            return make_api_response(
                success=True,
                status=STATUS_CONNECTED,
                provider="whatsapp_cloud",
                data={"phone_number_id": phone_id, "mode": "ingest_only", "auto_send": False}
            )
        elif resp.status_code in [401, 403]:
            return make_api_response(success=False, status=STATUS_PERMISSION_REQUIRED, provider="whatsapp_cloud", error="WhatsApp Cloud API token unauthorized")
        else:
            return make_api_response(success=False, status=STATUS_ERROR, provider="whatsapp_cloud", error=f"WhatsApp HTTP {resp.status_code}")
    except requests.RequestException as exc:
        return make_api_response(success=False, status=STATUS_ERROR, provider="whatsapp_cloud", error=str(exc))


# ==============================================================================
# WordPress Comments & Customer Inquiries (Agent 4 Owned)
# ==============================================================================

def fetch_wordpress_comments(post_id: Optional[int] = None, status: str = "approve,hold", per_page: int = 10, site_url: Optional[str] = None) -> Dict[str, Any]:
    """
    Fetches blog comments from WordPress REST API for customer inquiry analysis.
    Supports filtering by specific post and moderation status.
    """
    site = site_url or get_wordpress_site_url()
    headers = get_wordpress_auth_header()

    if not site:
        return make_api_response(
            success=False,
            status=STATUS_NOT_CONFIGURED,
            provider="wordpress_comments",
            data=[],
            error="WORDPRESS_SITE_URL is not configured in .env"
        )

    endpoint = f"{site}/wp-json/wp/v2/comments"
    params = {
        "status": status,
        "per_page": min(per_page, 50),
        "_fields": "id,post,author_name,author_email,content,status,date,link"
    }
    if post_id:
        params["post"] = post_id

    try:
        resp = requests.get(endpoint, headers=headers, params=params, timeout=API_TIMEOUT)
        if resp.status_code == 200:
            raw_comments = resp.json()
            cleaned = []
            for c in raw_comments:
                content_html = c.get("content", {}).get("rendered", "") if isinstance(c.get("content"), dict) else str(c.get("content", ""))
                # Strip simple HTML tags for text analysis
                import re
                clean_text = re.sub(r'<[^>]+>', '', content_html).strip()
                cleaned.append({
                    "channel": "wordpress",
                    "comment_id": c.get("id"),
                    "post_id": c.get("post"),
                    "author_name": c.get("author_name", "WordPress Visitor"),
                    "from_name": c.get("author_name", "WordPress Visitor"),
                    "author_email": c.get("author_email", ""),
                    "content": clean_text,
                    "message": clean_text,
                    "status": c.get("status", "approved"),
                    "date": c.get("date", ""),
                    "link": c.get("link", "")
                })
            return make_api_response(
                success=True,
                status=STATUS_CONNECTED,
                provider="wordpress_comments",
                data=cleaned
            )
        elif resp.status_code in [401, 403]:
            return make_api_response(
                success=False,
                status=STATUS_PERMISSION_REQUIRED,
                provider="wordpress_comments",
                data=[],
                error=f"WordPress comments authentication failed ({resp.status_code})"
            )
        else:
            return make_api_response(
                success=False,
                status=STATUS_ERROR,
                provider="wordpress_comments",
                data=[],
                error=f"WordPress comments HTTP {resp.status_code}"
            )
    except requests.RequestException as exc:
        return make_api_response(success=False, status=STATUS_ERROR, provider="wordpress_comments", data=[], error=str(exc))


def fetch_wordpress_comment_details(comment_id: int) -> Dict[str, Any]:
    """Retrieves full details for a single WordPress comment via REST API."""
    site = get_wordpress_site_url()
    headers = get_wordpress_auth_header()

    if not site:
        return make_api_response(success=False, status=STATUS_NOT_CONFIGURED, provider="wordpress_comments", error="WordPress not configured")

    endpoint = f"{site}/wp-json/wp/v2/comments/{comment_id}"
    try:
        resp = requests.get(endpoint, headers=headers, timeout=API_TIMEOUT)
        if resp.status_code == 200:
            return make_api_response(success=True, status=STATUS_CONNECTED, provider="wordpress_comments", data=resp.json())
        return make_api_response(success=False, status=STATUS_ERROR, provider="wordpress_comments", error=f"Comment #{comment_id} HTTP {resp.status_code}")
    except requests.RequestException as exc:
        return make_api_response(success=False, status=STATUS_ERROR, provider="wordpress_comments", error=str(exc))


def identify_comment_post(comment_data: Dict[str, Any]) -> Dict[str, Any]:
    """Identifies the related WordPress blog post for a given comment."""
    post_id = comment_data.get("post_id") or comment_data.get("post")
    if not post_id:
        return {"post_id": None, "title": "Unknown Post", "link": ""}

    site = get_wordpress_site_url()
    headers = get_wordpress_auth_header()
    if site:
        endpoint = f"{site}/wp-json/wp/v2/posts/{post_id}"
        try:
            resp = requests.get(endpoint, headers=headers, timeout=API_TIMEOUT)
            if resp.status_code == 200:
                p_data = resp.json()
                return {
                    "post_id": post_id,
                    "title": p_data.get("title", {}).get("rendered", "") if isinstance(p_data.get("title"), dict) else str(p_data.get("title", "")),
                    "link": p_data.get("link", "")
                }
        except Exception:
            pass

    # Fallback to local MySQL WpPosts
    try:
        from ai_app.models import WpPosts
        post = WpPosts.objects.filter(id=post_id).first()
        if post:
            return {"post_id": post_id, "title": post.post_title, "link": ""}
    except Exception:
        pass

    return {"post_id": post_id, "title": f"Post #{post_id}", "link": ""}


def analyze_wordpress_comment(comment_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Analyzes customer intent, sentiments, urgency, and escalation flags for a WordPress comment.
    """
    text = (comment_data.get("content") or comment_data.get("message") or "").lower()
    author = comment_data.get("author_name") or comment_data.get("from_name") or "Visitor"

    # Intent Classification
    intent = "general_inquiry"
    priority = "medium"
    needs_escalation = False
    escalation_reason = ""

    high_intent_terms = ["price", "cost", "pricing", "quote", "hire", "demo", "buy", "purchase", "services", "contact"]
    urgent_terms = ["urgent", "asap", "broken", "scam", "refund", "not working", "terrible", "complaint", "fail", "lawyer"]
    compliment_terms = ["great article", "thank you", "helpful", "awesome", "loved this", "good read", "nice post"]

    if any(t in text for t in urgent_terms):
        intent = "complaint_or_issue"
        priority = "urgent"
        needs_escalation = True
        escalation_reason = f"High friction or complaint keywords detected in WordPress comment from {author}."
    elif any(t in text for t in high_intent_terms):
        intent = "sales_inquiry"
        priority = "high"
        needs_escalation = False
    elif any(t in text for t in compliment_terms):
        intent = "compliment"
        priority = "low"
        needs_escalation = False

    return {
        "comment_id": comment_data.get("comment_id"),
        "author_name": author,
        "content": comment_data.get("content") or comment_data.get("message"),
        "intent": intent,
        "priority": priority,
        "needs_human_escalation": needs_escalation,
        "escalation_reason": escalation_reason
    }


def generate_wordpress_reply_suggestion(comment_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Generates a courteous, helpful reply suggestion for a WordPress blog comment.
    STRICT RULE: The generated reply is strictly a suggestion. It is NEVER posted automatically.
    """
    analysis = analyze_wordpress_comment(comment_data)
    author = analysis.get("author_name", "there")
    intent = analysis.get("intent")
    content = analysis.get("content", "")

    biz_name = get_site_business_profile().get("business_name", "Our Store")
    api_key = get_openai_api_key()
    if api_key:
        try:
            prompt = f"""You are Agent 4 — Customer Assistant for {biz_name}.
Suggest a friendly, helpful, professional reply to this WordPress blog comment.
Comment author: {author}
Comment text: "{content}"
Intent: {intent}

Strict guidelines:
- Never commit to specific discounts, guarantees, or custom pricing.
- Keep the tone polite, engaging, and encourage connecting via the website contact form or WhatsApp.
- Output ONLY valid JSON: {{"suggested_reply": "text"}}
"""
            res = ask_json(prompt, {}, temperature=0.3)
            reply_text = res.get("suggested_reply")
            if reply_text:
                return {
                    **analysis,
                    "suggested_reply": reply_text,
                    "send_status": "not_sent_human_review_required",
                    "generation_source": "openai_llm"
                }
        except Exception as exc:
            logger.warning(f"LLM reply generation for comment failed: {exc}")

    # Deterministic fallback reply suggestion
    if intent == "sales_inquiry":
        fallback_reply = f"Hi {author}, thank you for reaching out to {biz_name}! We would be happy to help you choose the right products and options for your property. Please visit our Contact page or send us a message anytime."
    elif intent == "complaint_or_issue":
        fallback_reply = f"Hello {author}, we apologize for any inconvenience. Your feedback is very important to us. Please reach out to the {biz_name} team directly so we can resolve this promptly."
    elif intent == "compliment":
        fallback_reply = f"Thank you so much, {author}! We are glad you found this {biz_name} guide helpful. Let us know if you need any product advice!"
    else:
        fallback_reply = f"Hi {author}, thank you for reading and sharing your thoughts! If you have any further questions about this topic, feel free to drop us a note."

    return {
        **analysis,
        "suggested_reply": fallback_reply,
        "send_status": "not_sent_human_review_required",
        "generation_source": "deterministic_fallback"
    }


def save_wordpress_reply_suggestion(comment_data: Dict[str, Any], reply_text: Optional[str] = None) -> Dict[str, Any]:
    """
    Persists a WordPress comment reply suggestion in the Django MySQL database.
    STRICT SAFETY RULE: Always saves with send_status='not_sent_human_review_required'.
    """
    from ai_app.models import CustomerReplySuggestion

    analysis = generate_wordpress_reply_suggestion(comment_data)
    final_reply = reply_text or analysis.get("suggested_reply", "")

    try:
        suggestion_obj = CustomerReplySuggestion.objects.create(
            lead_id=None,
            customer_message=f"[WordPress Comment #{comment_data.get('comment_id', '')}] {analysis.get('author_name')}: {analysis.get('content')}",
            suggested_reply=final_reply,
            intent=analysis.get("intent", "general_inquiry"),
            lead_priority=analysis.get("priority", "medium"),
            needs_human_escalation=analysis.get("needs_human_escalation", False),
            escalation_reason=analysis.get("escalation_reason", ""),
            send_status="not_sent_human_review_required"
        )
        return make_api_response(
            success=True,
            status=STATUS_CONNECTED,
            provider="customer_reply_suggestion",
            data={
                "suggestion_id": suggestion_obj.id,
                "author_name": analysis.get("author_name"),
                "suggested_reply": final_reply,
                "send_status": suggestion_obj.send_status,
                "needs_escalation": suggestion_obj.needs_human_escalation
            }
        )
    except Exception as exc:
        logger.error(f"Failed to persist WordPress comment reply suggestion: {exc}")
        return make_api_response(success=False, status=STATUS_ERROR, provider="customer_reply_suggestion", error=str(exc))


def sync_lead_to_crm(lead_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Syncs verified customer enquiry / lead into CRM.
    Default: Saves to local MySQL Django `Lead` model.
    External: Dispatches to configured CRM webhook / HubSpot API if set.
    """
    provider = (get_env("CRM_PROVIDER") or "internal").lower()

    if provider == "internal":
        from ai_app.models import Lead
        name = lead_data.get("name", "Unknown Contact")
        email = lead_data.get("email", "")
        phone = lead_data.get("phone", "")
        message = lead_data.get("message", "")
        source = lead_data.get("source", "agent4_inquiry")

        lead_obj, created = Lead.objects.get_or_create(
            email=email if email else None,
            phone=phone if phone else None,
            defaults={
                "name": name,
                "source": source,
                "message": message,
                "score": lead_data.get("score", 50),
                "score_category": lead_data.get("score_category", "warm"),
                "stage": "new"
            }
        )
        return make_api_response(success=True, status=STATUS_CONNECTED, provider="internal_crm", data={"lead_id": lead_obj.id, "created": created})

    elif provider in ["hubspot", "webhook"]:
        base_url = get_env("CRM_API_BASE_URL")
        token = get_env("CRM_API_TOKEN")
        if not base_url:
            return make_api_response(success=False, status=STATUS_NOT_CONFIGURED, provider=provider, error="CRM_API_BASE_URL not configured")

        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        try:
            resp = requests.post(base_url, headers=headers, json=lead_data, timeout=API_TIMEOUT)
            if resp.status_code in [200, 201]:
                return make_api_response(success=True, status=STATUS_CONNECTED, provider=provider, data=resp.json())
            else:
                return make_api_response(success=False, status=STATUS_ERROR, provider=provider, error=f"External CRM HTTP {resp.status_code}")
        except requests.RequestException as exc:
            return make_api_response(success=False, status=STATUS_ERROR, provider=provider, error=str(exc))

    return make_api_response(success=False, status=STATUS_ERROR, provider="crm", error=f"Unsupported CRM provider '{provider}'")


def get_agent4_integrations_status() -> Dict[str, Any]:
    """Returns integration status for Agent 4 social, messaging, and CRM providers."""
    return {
        "facebook": fetch_facebook_comments(),
        "instagram": fetch_instagram_comments(),
        "linkedin": fetch_linkedin_engagement(),
        "youtube": fetch_youtube_comments(),
        "whatsapp": fetch_whatsapp_enquiries(),
        "wordpress_comments": fetch_wordpress_comments(),
        "crm": sync_lead_to_crm({"name": "Probe Test", "message": "ping"})
    }


# ==============================================================================
# 3. Output Validation Functions
# ==============================================================================
def validate_social_draft(draft: dict) -> None:
    """Validates social media draft structure and content."""
    if not isinstance(draft, dict):
        raise ValueError("Agent 4 validation error: social draft must be a dictionary.")
    valid_platforms = ['Facebook', 'Instagram', 'LinkedIn', 'YouTube', 'Twitter']
    if draft.get("platform") not in valid_platforms:
        raise ValueError(f"Agent 4 validation error: Invalid platform '{draft.get('platform')}'. Must be one of {valid_platforms}.")
    text = str(draft.get("post_text", "")).strip()
    if len(text) < 5:
        raise ValueError(f"Agent 4 validation error: post_text for {draft.get('platform')} is missing or too short.")


def validate_customer_reply_suggestion(reply: dict) -> None:
    """
    Validates customer reply suggestion.
    Strictly enforces send_status='not_sent_human_review_required'.
    """
    if not isinstance(reply, dict):
        raise ValueError("Agent 4 validation error: reply must be a dictionary.")
    sug = str(reply.get("suggested_reply", "")).strip()
    if len(sug) < 5:
        raise ValueError("Agent 4 validation error: suggested_reply is missing or too short.")
    # HARD REQUIREMENT: Customer replies are suggestions only, never sent automatically
    reply["send_status"] = "not_sent_human_review_required"


# ==============================================================================
# 4. Message Analysis & Lead Classification
# ==============================================================================
def analyze_customer_message(message_data: Dict[str, Any]) -> Dict[str, Any]:
    """Analyzes customer message for intent, friction, and escalation indicators."""
    text = str(message_data.get("message", "")).lower()
    friction_words = ["refund", "angry", "terrible", "cancel", "cheat", "scam", "broken", "complaint", "lawyer"]
    pricing_words = ["price", "cost", "quote", "pricing", "budget", "package", "how much"]

    needs_escalation = any(w in text for w in friction_words)
    is_pricing = any(w in text for w in pricing_words)

    intent = "complaint" if needs_escalation else ("pricing_inquiry" if is_pricing else "general_inquiry")
    priority = "urgent" if needs_escalation else ("high" if is_pricing else "medium")

    return {
        "intent": intent,
        "lead_priority": priority,
        "needs_human_escalation": needs_escalation,
        "escalation_reason": "Customer expressed strong dissatisfaction or complaint" if needs_escalation else ""
    }


def identify_potential_lead(message_data: Dict[str, Any]) -> Dict[str, Any]:
    """Evaluates message sender as a potential CRM lead."""
    analysis = analyze_customer_message(message_data)
    score = 75 if analysis["intent"] == "pricing_inquiry" else 50
    return {
        "name": message_data.get("name") or message_data.get("from_name", "Inbound Prospect"),
        "email": message_data.get("email"),
        "phone": message_data.get("phone"),
        "message": message_data.get("message", ""),
        "source": message_data.get("source", "social_enquiry"),
        "score": score,
        "score_category": "hot" if score >= 70 else "warm",
        "analysis": analysis
    }


def generate_reply_suggestion(message_data: Dict[str, Any]) -> Dict[str, Any]:
    """Generates polite, professional response suggestion requiring human review."""
    analysis = analyze_customer_message(message_data)
    biz_name = get_site_business_profile().get("business_name", "Our Team")
    name = message_data.get("name") or "there"
    msg = message_data.get("message", "")

    if analysis["needs_human_escalation"]:
        suggestion = f"Hello {name}, thank you for reaching out. We take this matter seriously. A senior manager from {biz_name} has been alerted and will contact you directly as soon as possible."
    elif analysis["intent"] == "pricing_inquiry":
        suggestion = f"Hello {name}, thank you for your interest in {biz_name}! We would be happy to share product pricing and options with you. Let us know your requirements and we will send details right away."
    else:
        suggestion = f"Hello {name}, thank you for contacting {biz_name}! We have received your query regarding '{msg[:40]}...' and our team will be happy to assist you shortly."

    reply_dict = {
        "lead_id": message_data.get("lead_id"),
        "customer_message": msg,
        "suggested_reply": suggestion,
        "intent": analysis["intent"],
        "lead_priority": analysis["lead_priority"],
        "needs_human_escalation": analysis["needs_human_escalation"],
        "escalation_reason": analysis["escalation_reason"],
        "send_status": "not_sent_human_review_required"
    }
    validate_customer_reply_suggestion(reply_dict)
    return reply_dict


def prepare_social_media_draft(content_package: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Creates platform-native social media drafts for Facebook, Instagram, LinkedIn, and YouTube.
    All items are marked status='draft'. Never auto-publishes.
    """
    biz = get_site_business_profile()
    biz_name = biz.get("business_name", "Our Brand")
    title = content_package.get("blog_draft_title") or content_package.get("topic") or biz.get("recommended_topic", "New Guide")
    body = content_package.get("blog_draft_body", "")
    tag_base = re.sub(r"[^A-Za-z0-9]", "", biz_name) or "Business"

    drafts = [
        {
            "platform": "Facebook",
            "post_text": f"📢 New Guide from {biz_name}: {title}!\n\nExplore practical tips, product insights, and expert recommendations tailored for your project.\n\nRead the full article on our blog today! 👇",
            "hashtags": [f"#{tag_base}", "#ProductGuide", "#QualitySolutions"]
        },
        {
            "platform": "Instagram",
            "post_text": f"✨ Fresh on the {biz_name} blog:\n\n{title}\n\nLooking for reliable products and clear advice before buying? Check out our latest breakdown — link in bio! 📌",
            "hashtags": [f"#{tag_base.lower()}", "#buyersguide", "#quality", "#tips"]
        },
        {
            "platform": "LinkedIn",
            "post_text": f"New article from {biz_name}: '{title}'.\n\nWe share actionable buying considerations, key specs to compare, and best-practice setup advice for homeowners and trade professionals.\n\nRead the full guide and share your thoughts.",
            "hashtags": [f"#{tag_base}", "#IndustryInsights", "#BestPractices"]
        },
        {
            "platform": "YouTube",
            "post_text": f"{title} | {biz_name} Guide\n\nIn this walkthrough, we cover key buying tips, specifications to look for, and practical installation considerations from {biz_name}.\n\nSubscribe for more product guides and tips!",
            "hashtags": [f"#{tag_base}", "#ProductGuide", "#HowTo"]
        }
    ]

    for d in drafts:
        validate_social_draft(d)

    return drafts


# ==============================================================================
# 5. Dedicated Workflows: Social Drafting on Approval & Enquiry Processing
# ==============================================================================
def generate_social_drafts_for_content(content_ref: Any) -> Dict[str, Any]:
    """
    Stages social media drafts for an approved AgentContent record.
    Triggered ONLY after owner approval is verified.
    """
    from ai_app.models import AgentContent, SocialMediaDraft, ActivityLog

    cid = content_ref.get("content_id") if isinstance(content_ref, dict) else content_ref
    try:
        content = AgentContent.objects.get(id=cid)
    except AgentContent.DoesNotExist:
        return {"status": "error", "message": f"Content #{cid} not found."}

    drafts = prepare_social_media_draft({
        "blog_draft_title": content.revised_title or content.blog_draft_title,
        "blog_draft_body": content.revised_body or content.blog_draft_body,
        "topic": content.topic
    })

    created_ids = []
    for d in drafts:
        obj = SocialMediaDraft.objects.create(
            content=content,
            platform=d["platform"],
            post_text=d["post_text"],
            hashtags=d["hashtags"],
            status="draft" # STRICT GUARDRAIL: DRAFT ONLY
        )
        created_ids.append(obj.id)

    ActivityLog.objects.create(
        agent="social",
        category="social",
        what=f"Agent 4 prepared {len(created_ids)} platform drafts for: <b>{content.blog_draft_title}</b>",
        why="Content approved by Business Owner; drafts staged for Facebook, Instagram, LinkedIn, YouTube",
        workflow_path=["Agent 1 Approval", "Agent 4 Social", "Staged Drafts"],
        chips=[["Social Staged", "blue"], [f"{len(created_ids)} Platforms", "green"]]
    )

    return {
        "status": "success",
        "created_draft_ids": created_ids,
        "content_id": content.id
    }


def process_customer_enquiries(enquiries_list: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Processes incoming enquiries, saves leads, and generates suggested replies.
    CRITICAL: send_status remains 'not_sent_human_review_required'.
    """
    from ai_app.models import CustomerReplySuggestion, ActivityLog

    created_ids = []
    for enq in enquiries_list:
        reply_dict = generate_reply_suggestion(enq)
        r_obj = CustomerReplySuggestion.objects.create(
            lead_id=enq.get("lead_id"),
            customer_message=reply_dict["customer_message"],
            suggested_reply=reply_dict["suggested_reply"],
            intent=reply_dict["intent"],
            lead_priority=reply_dict["lead_priority"],
            needs_human_escalation=reply_dict["needs_human_escalation"],
            escalation_reason=reply_dict["escalation_reason"],
            send_status="not_sent_human_review_required"
        )
        created_ids.append(r_obj.id)

    ActivityLog.objects.create(
        agent="support",
        category="follow",
        what=f"Agent 4 prepared {len(created_ids)} suggested customer replies",
        why="New incoming customer enquiries processed; queued for human review before sending",
        workflow_path=["CRM Inbound", "Agent 4 Customer Assistant", "Human Review Queue"],
        chips=[["Suggestions Staged", "blue"], ["Human Review Required", "amber"]]
    )

    return {
        "status": "replies_suggested_for_human_review",
        "created_reply_ids": created_ids
    }


# ==============================================================================
# 6. LangGraph Generation & Persistence Nodes
# ==============================================================================
def generate_social_and_replies_node(state: Agent4State) -> Agent4State:
    req = state.get("request", {})
    content_pkg = req.get("content_package", {})
    incoming_enquiries = req.get("enquiries", [])

    # Fetch available external comments & WhatsApp enquiries
    external_enquiries = []
    fb_res = fetch_facebook_comments()
    if fb_res.get("success") and fb_res.get("data"):
        external_enquiries.extend(fb_res["data"])

    yt_res = fetch_youtube_comments()
    if yt_res.get("success") and yt_res.get("data"):
        external_enquiries.extend(yt_res["data"])

    wp_res = fetch_wordpress_comments()
    if wp_res.get("success") and wp_res.get("data"):
        external_enquiries.extend(wp_res["data"])

    all_enquiries = list(incoming_enquiries) + external_enquiries

    api_key = get_openai_api_key()

    if api_key and (content_pkg or all_enquiries):
        try:
            payload = {"content_package": content_pkg, "customer_enquiries": all_enquiries}
            parsed = ask_json(SYSTEM_PROMPT, payload, temperature=0.3)
            drafts = parsed.get("social_drafts", [])
            replies = parsed.get("customer_reply_suggestions", [])

            for d in drafts:
                validate_social_draft(d)
            for r in replies:
                validate_customer_reply_suggestion(r)

            return {
                **state,
                "social_drafts": drafts,
                "customer_reply_suggestions": replies,
                "external_enquiries": external_enquiries,
                "is_fallback": False,
                "generation_source": "openai_llm"
            }
        except Exception as exc:
            logger.warning(f"Agent 4 LLM generation failed, using deterministic: {exc}")
            state["error"] = str(exc)

    # Deterministic fallback
    drafts = prepare_social_media_draft(content_pkg) if content_pkg else []
    replies = [generate_reply_suggestion(enq) for enq in all_enquiries]

    return {
        **state,
        "social_drafts": drafts,
        "customer_reply_suggestions": replies,
        "external_enquiries": external_enquiries,
        "is_fallback": True,
        "generation_source": "deterministic_fallback"
    }


def persist_social_and_replies_node(state: Agent4State) -> Agent4State:
    from ai_app.models import AgentTask, AgentExecutionLog, SocialMediaDraft, CustomerReplySuggestion, AgentContent, ActivityLog

    req = state.get("request", {})
    task_id = req.get("task_id")
    drafts = state.get("social_drafts", [])
    replies = state.get("customer_reply_suggestions", [])
    is_fallback = state.get("is_fallback", True)
    source_lbl = state.get("generation_source", "deterministic_fallback")

    created_social_ids = []
    created_reply_ids = []

    try:
        # Prevent duplicate tasks
        task_obj = None
        if task_id:
            task_obj = AgentTask.objects.filter(id=task_id).first()

        if not task_obj:
            task_obj = AgentTask.objects.filter(
                agent_name="agent_4",
                task_type__in=["social_media", "customer_support"],
                status__in=["pending", "running"]
            ).first()

        task_output = {
            "social_drafts_count": len(drafts),
            "replies_count": len(replies),
            "generation_source": source_lbl,
            "is_fallback": is_fallback
        }

        if task_obj:
            task_obj.status = "completed"
            task_obj.output_data = task_output
            task_obj.save(update_fields=['status', 'output_data', 'updated_at'])
            logger.info(f"Updated existing AgentTask #{task_obj.id} for Agent 4")
        else:
            task_obj = AgentTask.objects.create(
                agent_name="agent_4",
                task_type="social_and_support",
                title="Social Media Drafts & Customer Inquiries",
                description=f"Generated {len(drafts)} social drafts and {len(replies)} suggested replies",
                input_data=req,
                output_data=task_output,
                status="completed",
                priority="medium"
            )

        state["task_id"] = task_obj.id

        content_id = req.get("content_package", {}).get("content_id")
        content_record = None
        if content_id:
            content_record = AgentContent.objects.filter(id=content_id).first()

        # Save social drafts
        for d in drafts:
            validate_social_draft(d)
            s_obj = SocialMediaDraft.objects.create(
                content=content_record,
                platform=d["platform"],
                post_text=d["post_text"],
                hashtags=d.get("hashtags", []),
                status="draft" # STRICT GUARDRAIL: DRAFT ONLY
            )
            created_social_ids.append(s_obj.id)

        # Save customer reply suggestions
        for rep in replies:
            validate_customer_reply_suggestion(rep)
            r_obj = CustomerReplySuggestion.objects.create(
                lead_id=rep.get("lead_id"),
                customer_message=rep.get("customer_message", ""),
                suggested_reply=rep.get("suggested_reply", ""),
                intent=rep.get("intent", "general_inquiry"),
                lead_priority=rep.get("lead_priority", "medium"),
                needs_human_escalation=rep.get("needs_human_escalation", False),
                escalation_reason=rep.get("escalation_reason", ""),
                send_status="not_sent_human_review_required"
            )
            created_reply_ids.append(r_obj.id)

        # Execution log
        AgentExecutionLog.objects.create(
            task=task_obj,
            agent_name="agent_4",
            action="social_and_replies_staged" if not is_fallback else "fallback_drafts_staged",
            message=f"Agent 4 created {len(created_social_ids)} social drafts and {len(created_reply_ids)} reply suggestions [{source_lbl}].",
            level="SUCCESS" if not is_fallback else "WARNING",
            details={
                "social_ids": created_social_ids,
                "reply_ids": created_reply_ids,
                "generation_source": source_lbl,
                "is_fallback": is_fallback
            }
        )

        state["created_social_ids"] = created_social_ids
        state["created_reply_ids"] = created_reply_ids

    except Exception as exc:
        logger.error(f"Failed to persist Agent 4 outputs: {exc}")
        state["error"] = f"DB persistence error: {str(exc)}"

    return state


# ==============================================================================
# 7. LangGraph Workflow Construction
# ==============================================================================
def build_agent():
    graph = StateGraph(Agent4State)
    graph.add_node("generate", generate_social_and_replies_node)
    graph.add_node("persist", persist_social_and_replies_node)

    graph.set_entry_point("generate")
    graph.add_edge("generate", "persist")
    graph.add_edge("persist", END)

    return graph.compile()


def run_agent(request: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Main invocation entry point for Agent 4."""
    req = request or {
        "content_package": {
            "topic": "Marketing Automation and Lead CRM",
            "blog_draft_title": "The Complete Guide to Marketing Automation in 2026",
            "blog_draft_body": "Detailed insights on scaling marketing funnels."
        },
        "enquiries": []
    }

    workflow = build_agent()
    result = workflow.invoke({"request": req})

    return {
        "agent": "Agent 4",
        "status": "drafts_staged_for_review",
        "task_id": result.get("task_id"),
        "created_social_ids": result.get("created_social_ids", []),
        "created_reply_ids": result.get("created_reply_ids", []),
        "social_drafts_count": len(result.get("social_drafts", [])),
        "reply_suggestions_count": len(result.get("customer_reply_suggestions", [])),
        "guardrails": {
            "social": "draft_only; publishing disabled",
            "customer_replies": "suggestions only; human sends"
        }
    }


if __name__ == "__main__":
    res = run_agent()
    output(res)
