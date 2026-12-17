"""
==============================================================================
AGENT 1: AI MARKETING MANAGER & DASHBOARD OBSERVER
==============================================================================
Central coordinator and supervisor for Agents 2, 3, and 4.
Direct API Integrations (contained entirely within this agent file):
1. OpenAI API (via common.py)
2. Google Analytics 4 Data API (runReport)
3. Google Search Console API (searchAnalytics)
4. Meta Marketing API (Insights)
5. Google Ads API (Reporting)
6. LinkedIn Campaign Reporting API
7. YouTube Analytics API

Responsibilities:
- Monitors CRM dashboard KPIs, leads, activity feed, approvals, goals & budgets
- Fetches real KPI data from connected external integrations
- Analyzes marketing performance and generates actionable observations
- Decides task assignments for Agent 2 (Content), Agent 3 (SEO/Ads), Agent 4 (Social/CRM)
- Reviews completed outputs from Agent 3 before creating an Approval item
- Persists all agent tasks and execution logs in MySQL
- Never bypasses approval rules or publishes directly
- Never reports hardcoded fallback metrics as live data
==============================================================================
"""

import os
import json
import logging
from typing import Any, Dict, List, Optional, TypedDict
import requests
from langgraph.graph import StateGraph, END

from ai_app.common import (
    ask_json, get_openai_api_key, get_openai_model, output, get_env,
    make_api_response, STATUS_NOT_CONFIGURED, STATUS_CONFIGURED,
    STATUS_CONNECTED, STATUS_ERROR, STATUS_PERMISSION_REQUIRED, STATUS_DISABLED,
    get_wordpress_site_url, get_wordpress_credentials, get_wordpress_auth_header, is_wordpress_draft_only,
    get_valid_google_access_token, get_site_business_profile
)

logger = logging.getLogger("ai_app.agent1")

# Standard HTTP request timeout for external integrations
API_TIMEOUT = 10.0

# ------------------------------------------------------------------------------
# 1. State Definition
# ------------------------------------------------------------------------------
class Agent1State(TypedDict, total=False):
    dashboard: Dict[str, Any]
    attention: Dict[str, Any]
    leads: List[Dict[str, Any]]
    goals_budget: Dict[str, Any]
    rules: List[Dict[str, Any]]
    external_insights: Dict[str, Any]
    observations: List[str]
    tasks: List[Dict[str, Any]]
    review_decisions: List[Dict[str, Any]]
    errors: List[str]
    report: Dict[str, Any]
    is_fallback: bool
    generation_source: str


SYSTEM_PROMPT = """You are Agent 1 — AI Marketing Manager and Supervisor.
You monitor dashboard metrics, goal pacing, leads, and pending items.
Analyze the provided system data and return ONLY valid JSON with this exact structure:
{
  "observations": [
    "Observation 1 about KPIs, leads, or goals",
    "Observation 2"
  ],
  "tasks": [
    {
      "agent": "agent_2",
      "task_type": "content_generation",
      "title": "Clear task title",
      "topic": "Suggested marketing topic",
      "audience": "Target audience description",
      "keywords": ["keyword1", "keyword2"],
      "priority": "high"
    },
    {
      "agent": "agent_4",
      "task_type": "customer_support",
      "title": "Review hot leads and suggested replies",
      "priority": "high"
    }
  ],
  "manager_recommendation": "Strategic guidance for the business owner"
}

Guardrails:
- CRITICAL BUSINESS ALIGNMENT: Always check `business_profile` (business_name, business_type, product_categories, sample_products, location_hint, existing_posts, audit_gaps).
- Plan blog topics, keywords, and audiences EXCLUSIVELY for that connected business, its real products/categories, and untapped SEO content gaps.
- NEVER generate generic 'Marketing Automation', 'CRM Software', or 'Keyword Research for SEO' agency topics unless the connected business itself sells marketing/CRM software.
- Propose content creation tasks for agent_2 (research/content)
- Propose SEO/ad reviews for agent_3
- Propose social drafts/customer reply suggestions for agent_4
- Never execute ad spend changes or WordPress publications directly
- Return only valid JSON.
"""

# ==============================================================================
# 2. Direct External API Integrations (Agent 1 Owned)
# ==============================================================================

def get_google_analytics_data(property_id: Optional[str] = None, date_range_days: int = 30) -> Dict[str, Any]:
    """
    Fetches real traffic data from Google Analytics 4 (GA4) Data API.
    Endpoint: https://analyticsdata.googleapis.com/v1beta/properties/{property_id}:runReport
    """
    prop = property_id or get_env("GA4_PROPERTY_ID")
    if not prop:
        return make_api_response(
            success=False,
            status=STATUS_NOT_CONFIGURED,
            provider="google_analytics",
            data=None,
            error="GA4_PROPERTY_ID is not configured in .env"
        )

    # In production, uses OAuth2 auto-refresh, Service Account, or direct access token
    token = get_valid_google_access_token()
    if not token:
        return make_api_response(
            success=False,
            status=STATUS_CONFIGURED,
            provider="google_analytics",
            data={"property_id": prop},
            error="GA4 property configured, but valid Google access token / credentials are required"
        )

    url = f"https://analyticsdata.googleapis.com/v1beta/properties/{prop}:runReport"
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    payload = {
        "dateRanges": [{"startDate": f"{date_range_days}daysAgo", "endDate": "yesterday"}],
        "metrics": [{"name": "activeUsers"}, {"name": "sessions"}, {"name": "screenPageViews"}, {"name": "bounceRate"}]
    }

    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=API_TIMEOUT)
        if resp.status_code == 200:
            result = resp.json()
            return make_api_response(success=True, status=STATUS_CONNECTED, provider="google_analytics", data=result)
        elif resp.status_code in [401, 403]:
            return make_api_response(
                success=False,
                status=STATUS_PERMISSION_REQUIRED,
                provider="google_analytics",
                error=f"GA4 Permission error ({resp.status_code}): {resp.text[:200]}"
            )
        else:
            return make_api_response(
                success=False,
                status=STATUS_ERROR,
                provider="google_analytics",
                error=f"GA4 API error ({resp.status_code}): {resp.text[:200]}"
            )
    except requests.RequestException as exc:
        logger.warning(f"Google Analytics 4 API request failed: {exc}")
        return make_api_response(success=False, status=STATUS_ERROR, provider="google_analytics", error=str(exc))


def get_search_console_data(site_url: Optional[str] = None, days: int = 28) -> Dict[str, Any]:
    """
    Fetches search analytics performance from Google Search Console API.
    Endpoint: https://searchconsole.googleapis.com/webmasters/v3/sites/{site_url}/searchAnalytics/query
    """
    site = site_url or get_env("GOOGLE_SEARCH_CONSOLE_SITE_URL")
    if not site:
        return make_api_response(
            success=False,
            status=STATUS_NOT_CONFIGURED,
            provider="google_search_console",
            data=None,
            error="GOOGLE_SEARCH_CONSOLE_SITE_URL is not configured in .env"
        )

    token = get_valid_google_access_token()
    if not token:
        return make_api_response(
            success=False,
            status=STATUS_CONFIGURED,
            provider="google_search_console",
            data={"site_url": site},
            error="GSC Site URL configured, but Google access token is required"
        )

    encoded_site = requests.utils.quote(site, safe='')
    url = f"https://searchconsole.googleapis.com/webmasters/v3/sites/{encoded_site}/searchAnalytics/query"
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    from datetime import date, timedelta
    end_dt = date.today() - timedelta(days=1)
    start_dt = end_dt - timedelta(days=max(1, int(days)))
    payload = {
        "startDate": start_dt.isoformat(),
        "endDate": end_dt.isoformat(),
        "dimensions": ["query"],
        "rowLimit": 20
    }

    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=API_TIMEOUT)
        if resp.status_code == 200:
            return make_api_response(success=True, status=STATUS_CONNECTED, provider="google_search_console", data=resp.json())
        elif resp.status_code in [401, 403]:
            return make_api_response(
                success=False,
                status=STATUS_PERMISSION_REQUIRED,
                provider="google_search_console",
                error=f"Search Console permission denied ({resp.status_code})"
            )
        else:
            return make_api_response(
                success=False,
                status=STATUS_ERROR,
                provider="google_search_console",
                error=f"Search Console API error ({resp.status_code}): {resp.text[:200]}"
            )
    except requests.RequestException as exc:
        logger.warning(f"Google Search Console API request failed: {exc}")
        return make_api_response(success=False, status=STATUS_ERROR, provider="google_search_console", error=str(exc))


def get_meta_ads_insights(ad_account_id: Optional[str] = None, date_preset: str = "last_30d") -> Dict[str, Any]:
    """
    Fetches aggregate ad spend, CPC, and CTR from Meta Marketing API (v20.0).
    Endpoint: https://graph.facebook.com/v20.0/act_{ad_account_id}/insights
    """
    token = get_env("META_ACCESS_TOKEN")
    account_id = ad_account_id or get_env("META_AD_ACCOUNT_ID")

    if not token or not account_id:
        return make_api_response(
            success=False,
            status=STATUS_NOT_CONFIGURED,
            provider="meta_ads",
            data=None,
            error="META_ACCESS_TOKEN or META_AD_ACCOUNT_ID is not configured in .env"
        )

    clean_account = account_id if account_id.startswith("act_") else f"act_{account_id}"
    url = f"https://graph.facebook.com/v20.0/{clean_account}/insights"
    params = {
        "access_token": token,
        "date_preset": date_preset,
        "fields": "spend,impressions,clicks,cpc,cpm,ctr,reach,cost_per_unique_click"
    }

    try:
        resp = requests.get(url, params=params, timeout=API_TIMEOUT)
        if resp.status_code == 200:
            data = resp.json().get("data", [])
            return make_api_response(success=True, status=STATUS_CONNECTED, provider="meta_ads", data=data)
        elif resp.status_code in [400, 401, 403]:
            err_msg = resp.json().get("error", {}).get("message", resp.text)
            return make_api_response(
                success=False,
                status=STATUS_PERMISSION_REQUIRED if resp.status_code != 400 else STATUS_ERROR,
                provider="meta_ads",
                error=f"Meta Ads API error: {err_msg[:200]}"
            )
        else:
            return make_api_response(success=False, status=STATUS_ERROR, provider="meta_ads", error=f"HTTP {resp.status_code}")
    except requests.RequestException as exc:
        logger.warning(f"Meta Marketing API request failed: {exc}")
        return make_api_response(success=False, status=STATUS_ERROR, provider="meta_ads", error=str(exc))


def get_google_ads_insights(customer_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Fetches campaign performance summary from Google Ads API.
    Reporting only — never alters campaign or budget states.
    """
    dev_token = get_env("GOOGLE_ADS_DEVELOPER_TOKEN")
    cust_id = customer_id or get_env("GOOGLE_ADS_CUSTOMER_ID")

    if not dev_token or not cust_id:
        return make_api_response(
            success=False,
            status=STATUS_NOT_CONFIGURED,
            provider="google_ads",
            data=None,
            error="GOOGLE_ADS_DEVELOPER_TOKEN or GOOGLE_ADS_CUSTOMER_ID not configured in .env"
        )

    token = get_valid_google_access_token()
    if not token:
        return make_api_response(
            success=False,
            status=STATUS_CONFIGURED,
            provider="google_ads",
            data={"customer_id": cust_id},
            error="Google Ads configured, but OAuth access token is required for reporting"
        )

    clean_cid = cust_id.replace("-", "")
    url = f"https://googleads.googleapis.com/v17/customers/{clean_cid}/googleAds:searchStream"
    headers = {
        "developer-token": dev_token,
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    query = """
    SELECT campaign.id, campaign.name, campaign.status,
           metrics.impressions, metrics.clicks, metrics.cost_micros, metrics.conversions
    FROM campaign
    WHERE segments.date DURING LAST_30_DAYS
    LIMIT 20
    """

    try:
        resp = requests.post(url, headers=headers, json={"query": query}, timeout=API_TIMEOUT)
        if resp.status_code == 200:
            return make_api_response(success=True, status=STATUS_CONNECTED, provider="google_ads", data=resp.json())
        elif resp.status_code in [401, 403]:
            return make_api_response(
                success=False,
                status=STATUS_PERMISSION_REQUIRED,
                provider="google_ads",
                error=f"Google Ads permission denied ({resp.status_code})"
            )
        else:
            return make_api_response(
                success=False,
                status=STATUS_ERROR,
                provider="google_ads",
                error=f"Google Ads API returned HTTP {resp.status_code}: {resp.text[:200]}"
            )
    except requests.RequestException as exc:
        logger.warning(f"Google Ads API request failed: {exc}")
        return make_api_response(success=False, status=STATUS_ERROR, provider="google_ads", error=str(exc))


def get_linkedin_campaign_insights(organization_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Fetches campaign analytics from LinkedIn Marketing API, where authorized.
    Endpoint: https://api.linkedin.com/v2/adAnalyticsV2
    """
    token = get_env("LINKEDIN_ACCESS_TOKEN")
    org_id = organization_id or get_env("LINKEDIN_ORGANIZATION_ID")

    if not token or not org_id:
        return make_api_response(
            success=False,
            status=STATUS_NOT_CONFIGURED,
            provider="linkedin_ads",
            data=None,
            error="LINKEDIN_ACCESS_TOKEN or LINKEDIN_ORGANIZATION_ID is not configured in .env"
        )

    url = "https://api.linkedin.com/v2/adAnalyticsV2"
    headers = {
        "Authorization": f"Bearer {token}",
        "X-Restli-Protocol-Version": "2.0.0"
    }
    params = {
        "q": "analytics",
        "pivot": "CAMPAIGN",
        "dateRange.start.day": 1,
        "dateRange.start.month": 1,
        "dateRange.start.year": 2026,
        "timeGranularity": "ALL"
    }

    try:
        resp = requests.get(url, headers=headers, params=params, timeout=API_TIMEOUT)
        if resp.status_code == 200:
            return make_api_response(success=True, status=STATUS_CONNECTED, provider="linkedin_ads", data=resp.json())
        elif resp.status_code in [401, 403]:
            return make_api_response(
                success=False,
                status=STATUS_PERMISSION_REQUIRED,
                provider="linkedin_ads",
                error=f"LinkedIn authorization denied ({resp.status_code})"
            )
        else:
            return make_api_response(
                success=False,
                status=STATUS_ERROR,
                provider="linkedin_ads",
                error=f"LinkedIn API error ({resp.status_code})"
            )
    except requests.RequestException as exc:
        logger.warning(f"LinkedIn Marketing API request failed: {exc}")
        return make_api_response(success=False, status=STATUS_ERROR, provider="linkedin_ads", error=str(exc))


def get_youtube_analytics(channel_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Fetches video channel performance and view metrics from YouTube Analytics / Data API.
    """
    api_key = get_env("YOUTUBE_API_KEY")
    chan_id = channel_id or get_env("YOUTUBE_CHANNEL_ID")

    if not api_key or not chan_id:
        return make_api_response(
            success=False,
            status=STATUS_NOT_CONFIGURED,
            provider="youtube_analytics",
            data=None,
            error="YOUTUBE_API_KEY or YOUTUBE_CHANNEL_ID is not configured in .env"
        )

    url = "https://www.googleapis.com/youtube/v3/channels"
    params = {
        "part": "statistics,snippet",
        "id": chan_id,
        "key": api_key
    }

    try:
        resp = requests.get(url, params=params, timeout=API_TIMEOUT)
        if resp.status_code == 200:
            items = resp.json().get("items", [])
            stats = items[0].get("statistics", {}) if items else {}
            return make_api_response(success=True, status=STATUS_CONNECTED, provider="youtube_analytics", data=stats)
        elif resp.status_code in [401, 403]:
            return make_api_response(
                success=False,
                status=STATUS_PERMISSION_REQUIRED,
                provider="youtube_analytics",
                error=f"YouTube API permission denied ({resp.status_code})"
            )
        else:
            return make_api_response(
                success=False,
                status=STATUS_ERROR,
                provider="youtube_analytics",
                error=f"YouTube API error ({resp.status_code})"
            )
    except requests.RequestException as exc:
        logger.warning(f"YouTube API request failed: {exc}")
        return make_api_response(success=False, status=STATUS_ERROR, provider="youtube_analytics", error=str(exc))


# ==============================================================================
# WordPress Monitoring & Governance APIs (Agent 1 Owned)
# ==============================================================================
def check_wordpress_connection() -> Dict[str, Any]:
    """
    Performs real live connection test to WordPress REST API using /wp-json/wp/v2/users/me.
    Verifies URL, application password, account roles, and edit capabilities.
    Does NOT report connected unless real HTTP 200 is verified.
    Never exposes passwords in responses or logs.
    """
    site_url, username, app_pass = get_wordpress_credentials()
    if not site_url or not username or not app_pass:
        return make_api_response(
            success=False,
            status=STATUS_NOT_CONFIGURED,
            provider="wordpress",
            data={"connected": False, "permissions": {"can_edit_posts": False}, "user": None},
            error="WORDPRESS_SITE_URL, WORDPRESS_USERNAME, or WORDPRESS_APPLICATION_PASSWORD not configured in .env"
        )

    headers = get_wordpress_auth_header()
    url = f"{site_url}/wp-json/wp/v2/users/me?context=edit"

    try:
        resp = requests.get(url, headers=headers, timeout=API_TIMEOUT)
        if resp.status_code == 200:
            user_data = resp.json()
            caps = user_data.get("capabilities", {})
            can_edit = bool(caps.get("edit_posts", False) or "administrator" in user_data.get("roles", []))
            user_info = {
                "id": user_data.get("id"),
                "username": user_data.get("slug") or username,
                "name": user_data.get("name"),
                "roles": user_data.get("roles", [])
            }

            if not can_edit:
                return make_api_response(
                    success=False,
                    status=STATUS_PERMISSION_REQUIRED,
                    provider="wordpress",
                    data={
                        "connected": False,
                        "user": user_info,
                        "permissions": {"can_edit_posts": False},
                        "site_url": site_url,
                        "draft_only_enforced": is_wordpress_draft_only()
                    },
                    error="WordPress user account lacks 'edit_posts' capability."
                )

            return make_api_response(
                success=True,
                status=STATUS_CONNECTED,
                provider="wordpress",
                data={
                    "connected": True,
                    "user": user_info,
                    "permissions": {"can_edit_posts": True},
                    "site_url": site_url,
                    "draft_only_enforced": is_wordpress_draft_only()
                }
            )
        elif resp.status_code == 401:
            return make_api_response(
                success=False,
                status=STATUS_PERMISSION_REQUIRED,
                provider="wordpress",
                data={"connected": False, "permissions": {"can_edit_posts": False}, "user": None},
                error="WordPress authentication failed (HTTP 401): Invalid Application Password or username."
            )
        elif resp.status_code == 403:
            return make_api_response(
                success=False,
                status=STATUS_PERMISSION_REQUIRED,
                provider="wordpress",
                data={"connected": False, "permissions": {"can_edit_posts": False}, "user": None},
                error="WordPress user lacks permissions (HTTP 403): User cannot access REST API endpoints."
            )
        else:
            return make_api_response(
                success=False,
                status=STATUS_ERROR,
                provider="wordpress",
                data={"connected": False, "permissions": {"can_edit_posts": False}, "user": None},
                error=f"WordPress API returned HTTP {resp.status_code}: {resp.text[:200]}"
            )
    except requests.RequestException as exc:
        logger.warning(f"WordPress connection check failed: {exc}")
        return make_api_response(
            success=False,
            status=STATUS_ERROR,
            provider="wordpress",
            data={"connected": False, "permissions": {"can_edit_posts": False}, "user": None},
            error=str(exc)
        )


def get_wordpress_account_status() -> Dict[str, Any]:
    """Retrieves authenticated WordPress user details and permission matrix."""
    conn = check_wordpress_connection()
    if conn["success"]:
        return conn
    return {
        "is_connected": False,
        "status": conn["status"],
        "error": conn["error"],
        "account": None
    }


def get_wordpress_posts_status() -> Dict[str, Any]:
    """
    Queries published posts count and recent published articles.
    If external WordPress is unconfigured, reports local MySQL database status.
    """
    site_url, _, _ = get_wordpress_credentials()
    headers = get_wordpress_auth_header()

    if site_url and headers:
        url = f"{site_url}/wp-json/wp/v2/posts"
        params = {"status": "publish", "per_page": 5, "_fields": "id,title,slug,date,link"}
        try:
            resp = requests.get(url, headers=headers, params=params, timeout=API_TIMEOUT)
            if resp.status_code == 200:
                total_posts = int(resp.headers.get("X-WP-Total", 0))
                posts = resp.json()
                clean_posts = [
                    {"id": p.get("id"), "title": p.get("title", {}).get("rendered", ""), "slug": p.get("slug"), "link": p.get("link")}
                    for p in posts
                ]
                return make_api_response(
                    success=True,
                    status=STATUS_CONNECTED,
                    provider="wordpress_posts",
                    data={"total_published": total_posts, "recent_posts": clean_posts, "source": "wordpress_rest_api"}
                )
        except requests.RequestException as exc:
            logger.warning(f"Failed to fetch WordPress posts via REST API: {exc}")

    # Fallback to local MySQL database WpPosts
    try:
        from ai_app.models import WpPosts
        published_count = WpPosts.objects.filter(post_status='publish').count()
        recent = list(WpPosts.objects.filter(post_status='publish').order_by('-post_date').values('id', 'post_title', 'post_name')[:5])
        return make_api_response(
            success=True,
            status=STATUS_CONNECTED,
            provider="wordpress_posts",
            data={"total_published": published_count, "recent_posts": recent, "source": "local_mysql"}
        )
    except Exception as db_exc:
        return make_api_response(success=False, status=STATUS_ERROR, provider="wordpress_posts", error=str(db_exc))


def get_wordpress_draft_status() -> Dict[str, Any]:
    """
    Queries WordPress drafts awaiting manual publication by the Business Owner.
    Never publishes posts automatically.
    """
    site_url, _, _ = get_wordpress_credentials()
    headers = get_wordpress_auth_header()

    if site_url and headers:
        url = f"{site_url}/wp-json/wp/v2/posts"
        params = {"status": "draft", "per_page": 10, "_fields": "id,title,slug,date,modified"}
        try:
            resp = requests.get(url, headers=headers, params=params, timeout=API_TIMEOUT)
            if resp.status_code == 200:
                total_drafts = int(resp.headers.get("X-WP-Total", 0))
                drafts = resp.json()
                clean_drafts = [
                    {"id": d.get("id"), "title": d.get("title", {}).get("rendered", ""), "slug": d.get("slug")}
                    for d in drafts
                ]
                return make_api_response(
                    success=True,
                    status=STATUS_CONNECTED,
                    provider="wordpress_drafts",
                    data={"total_drafts": total_drafts, "drafts": clean_drafts, "source": "wordpress_rest_api"}
                )
        except requests.RequestException as exc:
            logger.warning(f"Failed to fetch WordPress drafts via REST API: {exc}")

    # Fallback to local MySQL database WpPosts
    try:
        from ai_app.models import WpPosts
        drafts_count = WpPosts.objects.filter(post_status='draft').count()
        recent = list(WpPosts.objects.filter(post_status='draft').order_by('-post_date').values('id', 'post_title', 'post_name')[:5])
        return make_api_response(
            success=True,
            status=STATUS_CONNECTED,
            provider="wordpress_drafts",
            data={"total_drafts": drafts_count, "drafts": recent, "source": "local_mysql"}
        )
    except Exception as db_exc:
        return make_api_response(success=False, status=STATUS_ERROR, provider="wordpress_drafts", error=str(db_exc))


def get_wordpress_categories(search: Optional[str] = None) -> Dict[str, Any]:
    """Queries available categories from WordPress REST API."""
    site_url, _, _ = get_wordpress_credentials()
    headers = get_wordpress_auth_header()

    if not site_url or not headers:
        return make_api_response(success=False, status=STATUS_NOT_CONFIGURED, provider="wordpress_categories", error="WordPress credentials not configured in .env")

    url = f"{site_url}/wp-json/wp/v2/categories"
    params = {"per_page": 50}
    if search:
        params["search"] = search

    try:
        resp = requests.get(url, headers=headers, params=params, timeout=API_TIMEOUT)
        if resp.status_code == 200:
            cats = [{"id": c["id"], "name": c["name"], "slug": c["slug"], "count": c.get("count", 0)} for c in resp.json()]
            return make_api_response(success=True, status=STATUS_CONNECTED, provider="wordpress_categories", data=cats)
        else:
            return make_api_response(success=False, status=STATUS_ERROR, provider="wordpress_categories", error=f"HTTP {resp.status_code}")
    except requests.RequestException as exc:
        return make_api_response(success=False, status=STATUS_ERROR, provider="wordpress_categories", error=str(exc))


def get_wordpress_tags(search: Optional[str] = None) -> Dict[str, Any]:
    """Queries available tags from WordPress REST API."""
    site_url, _, _ = get_wordpress_credentials()
    headers = get_wordpress_auth_header()

    if not site_url or not headers:
        return make_api_response(success=False, status=STATUS_NOT_CONFIGURED, provider="wordpress_tags", error="WordPress credentials not configured in .env")

    url = f"{site_url}/wp-json/wp/v2/tags"
    params = {"per_page": 50}
    if search:
        params["search"] = search

    try:
        resp = requests.get(url, headers=headers, params=params, timeout=API_TIMEOUT)
        if resp.status_code == 200:
            tags = [{"id": t["id"], "name": t["name"], "slug": t["slug"], "count": t.get("count", 0)} for t in resp.json()]
            return make_api_response(success=True, status=STATUS_CONNECTED, provider="wordpress_tags", data=tags)
        else:
            return make_api_response(success=False, status=STATUS_ERROR, provider="wordpress_tags", error=f"HTTP {resp.status_code}")
    except requests.RequestException as exc:
        return make_api_response(success=False, status=STATUS_ERROR, provider="wordpress_tags", error=str(exc))


def monitor_wordpress_publishing() -> Dict[str, Any]:
    """Consolidated WordPress governance & health report for Agent 1."""
    conn = check_wordpress_connection()
    posts = get_wordpress_posts_status()
    drafts = get_wordpress_draft_status()
    return {
        "connection": conn,
        "posts_summary": posts.get("data"),
        "drafts_awaiting_publication": drafts.get("data"),
        "draft_only_enforced": is_wordpress_draft_only(),
        "status": conn.get("status")
    }


def review_wordpress_workflow(content_id: int) -> Dict[str, Any]:
    """
    Verifies that approved content resulted in a verified WordPress DRAFT,
    confirms draft ID and post_status='draft', and reports governance state.
    """
    from ai_app.models import AgentContent, WpPosts

    try:
        content = AgentContent.objects.get(id=content_id)
    except AgentContent.DoesNotExist:
        return {"status": "error", "message": f"Content #{content_id} not found."}

    wp_id = content.wp_post_id
    if not wp_id:
        return {
            "status": "pending_draft_creation",
            "content_id": content_id,
            "message": "Content is awaiting owner approval or draft creation."
        }

    # Verify post exists in WordPress REST API or local MySQL
    site_url, _, _ = get_wordpress_credentials()
    headers = get_wordpress_auth_header()

    if site_url and headers:
        url = f"{site_url}/wp-json/wp/v2/posts/{wp_id}"
        try:
            resp = requests.get(url, headers=headers, timeout=API_TIMEOUT)
            if resp.status_code == 200:
                data = resp.json()
                post_status = data.get("status")
                return {
                    "status": "verified",
                    "content_id": content_id,
                    "wp_post_id": wp_id,
                    "post_status": post_status,
                    "post_url": data.get("link"),
                    "is_draft": post_status == "draft",
                    "source": "wordpress_rest_api"
                }
        except requests.RequestException:
            pass

    # MySQL verification
    post = WpPosts.objects.filter(id=wp_id).first()
    if post:
        return {
            "status": "verified",
            "content_id": content_id,
            "wp_post_id": wp_id,
            "post_status": post.post_status,
            "is_draft": post.post_status == "draft",
            "source": "local_mysql"
        }

    return {
        "status": "unverified",
        "content_id": content_id,
        "wp_post_id": wp_id,
        "error": "WordPress draft record could not be confirmed in remote API or local database."
    }


def get_agent1_integrations_status() -> Dict[str, Any]:
    """Returns real integration status for each Agent 1 provider for dashboard rendering."""
    return {
        "google_analytics": get_google_analytics_data(),
        "google_search_console": get_search_console_data(),
        "meta_ads": get_meta_ads_insights(),
        "google_ads": get_google_ads_insights(),
        "linkedin_campaigns": get_linkedin_campaign_insights(),
        "youtube_analytics": get_youtube_analytics(),
        "wordpress": check_wordpress_connection()
    }


# ==============================================================================
# 3. Context Loading (ORM Direct or Safe Fallback)
# ==============================================================================
def fetch_dashboard_context(state: Agent1State) -> Agent1State:
    """Fetches real data from Django models or defaults gracefully."""
    errors = list(state.get("errors", []))
    dashboard_data = {}
    attention_data = {}
    leads_list = []
    goals_budget_data = {}
    rules_list = []

    try:
        from ai_app.models import (
            Lead, Approval, Escalation, MarketingGoalAndBudget, WpPosts, ActivityLog, AutomationRule, HourlyAnalytic
        )
        from django.db.models import Sum

        # 1. KPIs (Real database queries, no invented or hardcoded metrics)
        total_leads = Lead.objects.count()
        hot_leads_count = Lead.objects.filter(score_category='hot').count()
        won_leads = Lead.objects.filter(stage='won')
        deals_won = won_leads.count()
        deals_won_value = float(sum(l.deal_value for l in won_leads))
        published_content = WpPosts.objects.filter(post_status='publish').count()

        budget = MarketingGoalAndBudget.objects.first()
        ad_spend = float(budget.ad_spend_so_far) if (budget and budget.ad_spend_so_far is not None) else 0.0
        monthly_budget = float(budget.monthly_ad_budget) if (budget and budget.monthly_ad_budget is not None) else 0.0

        hourly_traffic = HourlyAnalytic.objects.aggregate(Sum('sessions'))['sessions__sum']
        has_analytics = HourlyAnalytic.objects.exists()
        sessions_val = hourly_traffic if has_analytics else None
        sessions_status = "live_database" if has_analytics else "Google Analytics not connected (unavailable)"

        real_follow_ups = ActivityLog.objects.filter(category='follow').count()

        dashboard_data = {
            "sessions": sessions_val,
            "sessions_status": sessions_status,
            "leads": total_leads,
            "hot_leads": hot_leads_count,
            "bookings": Lead.objects.filter(stage__in=['in_progress', 'won']).count(),
            "cpl": round(ad_spend / max(1, total_leads), 2) if total_leads > 0 else 0.0,
            "ad_spend": ad_spend,
            "monthly_budget": monthly_budget,
            "budget_configured": bool(budget),
            "published_content": published_content,
            "follow_up_messages": real_follow_ups,
            "deals_won": deals_won,
            "deals_won_value": deals_won_value,
        }

        # 2. Attention
        pending_approvals = list(Approval.objects.filter(status='pending').values('id', 'item_type', 'title', 'channel'))
        hot_leads_uncalled = list(Lead.objects.filter(score_category='hot', is_called=False).values('id', 'name', 'score', 'deal_value', 'source')[:5])
        pending_escalations = list(Escalation.objects.filter(is_resolved=False).values('id', 'sender', 'channel', 'reason'))

        attention_data = {
            "pending_approvals": pending_approvals,
            "hot_leads_to_call": hot_leads_uncalled,
            "escalations": pending_escalations
        }

        # 3. Recent Leads
        for l in Lead.objects.all().order_by('-created_at')[:8]:
            leads_list.append({
                "id": l.id,
                "name": l.name,
                "score": l.score,
                "category": l.score_category,
                "stage": l.stage,
                "source": l.source,
                "deal_value": float(l.deal_value)
            })

        # 4. Goals and Budget
        if budget:
            goals_budget_data = {
                "monthly_ad_budget": float(budget.monthly_ad_budget),
                "ad_spend_so_far": float(budget.ad_spend_so_far),
                "target_leads": budget.target_leads,
                "target_bookings": budget.target_bookings,
                "latest_recommendation": budget.latest_recommendation_title or "Focus on Google Ads high-intent queries."
            }

        # 5. Rules
        rules_list = list(AutomationRule.objects.filter(is_enabled=True).values('rule_key', 'when_trigger', 'then_action', 'fired_count')[:6])

    except Exception as exc:
        logger.warning(f"Error reading Django models directly: {exc}")
        errors.append(f"Model fetch: {str(exc)}")

    # Fetch available external insights
    external_insights = {}
    try:
        external_insights["ga4"] = get_google_analytics_data()
        external_insights["meta_ads"] = get_meta_ads_insights()
        external_insights["search_console"] = get_search_console_data()
    except Exception as e_exc:
        logger.warning(f"External insight fetch non-fatal error: {e_exc}")

    return {
        **state,
        "dashboard": dashboard_data,
        "attention": attention_data,
        "leads": leads_list,
        "goals_budget": goals_budget_data,
        "rules": rules_list,
        "external_insights": external_insights,
        "errors": errors
    }


# ==============================================================================
# 4. Performance Analysis Node
# ==============================================================================
def analyze_marketing_performance(state: Optional[Agent1State] = None) -> Dict[str, Any]:
    """Analyzes combined local CRM metrics and connected external provider insights."""
    curr_state = state or fetch_dashboard_context({"errors": []})
    observations = list(curr_state.get("observations", []))
    default_tasks = []

    dash = curr_state.get("dashboard", {})
    attention = curr_state.get("attention", {})
    ext = curr_state.get("external_insights", {})

    # Evaluate external integrations
    ga_data = ext.get("ga4", {})
    if ga_data.get("status") == STATUS_CONNECTED and ga_data.get("data"):
        observations.append("Live Google Analytics 4 connected: website traffic metrics actively monitored.")
    elif ga_data.get("status") == STATUS_NOT_CONFIGURED:
        observations.append("Google Analytics 4 is not configured; using local CRM traffic telemetry.")

    meta_data = ext.get("meta_ads", {})
    if meta_data.get("status") == STATUS_CONNECTED and meta_data.get("data"):
        observations.append("Meta Ads reporting active: campaign spend and CTR synced.")

    # Hot Leads Observation
    uncalled_hot = attention.get("hot_leads_to_call", [])
    if uncalled_hot:
        observations.append(f"{len(uncalled_hot)} high-value hot lead(s) require phone follow-up.")
        default_tasks.append({
            "agent": "agent_4",
            "task_type": "customer_support",
            "title": f"Prepare follow-up recommendations for {len(uncalled_hot)} hot leads",
            "priority": "high",
            "requires_human": True
        })

    # Approvals Observation
    pending_appr = attention.get("pending_approvals", [])
    if pending_appr:
        observations.append(f"{len(pending_appr)} draft item(s) awaiting approval in the dashboard queue.")

    # Connected Business & Content Gap Context
    biz = get_site_business_profile()
    observations.append(
        f"Connected business: {biz.get('business_name')} ({biz.get('business_type')}, {len(biz.get('product_categories', []))} product categories, {len(biz.get('existing_posts', []))} existing posts)."
    )
    default_tasks.append({
        "agent": "agent_2",
        "task_type": "content_generation",
        "title": f"Draft SEO article for {biz.get('business_name')}: {biz.get('recommended_topic', '')[:70]}",
        "topic": biz.get("recommended_topic"),
        "audience": biz.get("recommended_audience"),
        "keywords": biz.get("recommended_keywords"),
        "priority": "medium"
    })

    return {
        **curr_state,
        "business_profile": biz,
        "observations": observations,
        "tasks": default_tasks
    }


def analyse_performance(state: Agent1State) -> Agent1State:
    """LangGraph node wrapper for performance analysis."""
    return analyze_marketing_performance(state)


# ==============================================================================
# 5. Marketing Plan Generation Node
# ==============================================================================
def generate_marketing_plan(performance_summary: Dict[str, Any]) -> Dict[str, Any]:
    """Generates structured marketing strategy using OpenAI LLM or deterministic fallback."""
    api_key = get_openai_api_key()
    if not api_key:
        logger.info("OpenAI API key not configured. Using deterministic plan.")
        return {
            "observations": performance_summary.get("observations", []),
            "tasks": performance_summary.get("tasks", []),
            "generation_source": "deterministic_fallback",
            "is_fallback": True
        }

    biz = performance_summary.get("business_profile") or get_site_business_profile()
    payload = {
        "business_profile": biz,
        "kpis": performance_summary.get("dashboard", {}),
        "attention": performance_summary.get("attention", {}),
        "recent_leads": performance_summary.get("leads", []),
        "goals": performance_summary.get("goals_budget", {}),
        "external_insights": performance_summary.get("external_insights", {}),
        "preliminary_observations": performance_summary.get("observations", [])
    }

    try:
        parsed = ask_json(SYSTEM_PROMPT, payload, temperature=0.2)
        obs = parsed.get("observations") if isinstance(parsed.get("observations"), list) else performance_summary.get("observations", [])
        tasks = parsed.get("tasks") if isinstance(parsed.get("tasks"), list) else performance_summary.get("tasks", [])
        return {
            "observations": obs,
            "tasks": tasks,
            "manager_recommendation": parsed.get("manager_recommendation", ""),
            "generation_source": "openai_llm",
            "is_fallback": False
        }
    except Exception as exc:
        logger.warning(f"LLM planning fallback: {exc}")
        return {
            "observations": performance_summary.get("observations", []),
            "tasks": performance_summary.get("tasks", []),
            "generation_source": "deterministic_fallback",
            "is_fallback": True,
            "error": str(exc)
        }


def make_plan_node(state: Agent1State) -> Agent1State:
    """LangGraph node wrapper for marketing plan generation."""
    plan_res = generate_marketing_plan(state)
    state["observations"] = plan_res.get("observations", state.get("observations", []))
    state["tasks"] = plan_res.get("tasks", state.get("tasks", []))
    state["generation_source"] = plan_res.get("generation_source", "deterministic_fallback")
    state["is_fallback"] = plan_res.get("is_fallback", True)
    if plan_res.get("error"):
        errors = list(state.get("errors", []))
        errors.append(f"LLM plan: {plan_res['error']}")
        state["errors"] = errors
    return state


# ==============================================================================
# 6. Database Persistence & Reporting Node (With Task Deduplication)
# ==============================================================================
def record_and_report(state: Agent1State) -> Agent1State:
    from ai_app.models import AgentTask, AgentExecutionLog, ActivityLog

    tasks = state.get("tasks", [])
    created_task_ids = []
    dispatched_tasks = []

    is_fallback = state.get("is_fallback", True)
    source_lbl = state.get("generation_source", "deterministic_fallback")

    # Persist tasks in MySQL with deduplication
    for t in tasks:
        agent_name = t.get("agent", "agent_1")
        task_type = t.get("task_type", "general")
        title = t.get("title", "Untitled Agent Task")

        try:
            # Check for existing active (pending or running) task to avoid duplicate creation
            existing_task = AgentTask.objects.filter(
                agent_name=agent_name,
                task_type=task_type,
                status__in=["pending", "running"]
            ).first()

            if existing_task:
                task_obj = existing_task
                # Refresh stale generic topic on pending agent_2 task so real business context is used
                if agent_name == "agent_2" and task_type == "content_generation" and t.get("topic"):
                    old_desc = (existing_task.description or "").lower()
                    if any(g in old_desc for g in ["marketing automation", "keyword research", "crm software"]):
                        existing_task.title = title
                        existing_task.description = t.get("topic", "")
                        existing_task.input_data = t
                        existing_task.save(update_fields=["title", "description", "input_data"])
                logger.info(f"Reusing existing active AgentTask #{task_obj.id} for {agent_name} ({task_type})")
            else:
                task_obj = AgentTask.objects.create(
                    agent_name=agent_name,
                    task_type=task_type,
                    title=title,
                    description=t.get("topic", "") or json.dumps(t, default=str),
                    input_data=t,
                    status="pending",
                    priority=t.get("priority", "medium"),
                    requires_human=t.get("requires_human", False)
                )

            created_task_ids.append(task_obj.id)
            dispatched_item = dict(t)
            dispatched_item["task_id"] = task_obj.id
            dispatched_tasks.append(dispatched_item)

            AgentExecutionLog.objects.create(
                task=task_obj,
                agent_name="agent_1",
                action="task_dispatched" if not is_fallback else "fallback_plan_used",
                message=f"Nex planned task: {task_obj.title} [{source_lbl}]",
                level="INFO" if not is_fallback else "WARNING",
                details={"task_data": t, "source": source_lbl, "is_fallback": is_fallback}
            )
        except Exception as exc:
            logger.error(f"Error persisting AgentTask: {exc}")

    # Log in system ActivityLog with real OpenAI observations
    obs_list = state.get("observations", [])
    obs_summary = " · ".join(obs_list) if obs_list else ""
    log_why = f"Dashboard Observation: {obs_summary}" if obs_summary else (
        "Hourly cycle assessment and pipeline optimization" if not is_fallback else "Deterministic plan assessment (OpenAI key not configured/offline)"
    )

    try:
        ActivityLog.objects.create(
            agent="orch",
            category="ai",
            what=f"Nex planned {len(dispatched_tasks)} jobs for specialist agents",
            why=log_why,
            workflow_path=["Goals", "Nex AI", "Specialist Agents"],
            chips=[["Planning", "blue"], [f"{len(dispatched_tasks)} Jobs", "green"], ["Active", "green"]]
        )
    except Exception as exc:
        logger.warning(f"ActivityLog logging failed: {exc}")

    # Update latest AI recommendation in Goals & Budget for live UI display
    try:
        from ai_app.models import MarketingGoalAndBudget
        budget_record = MarketingGoalAndBudget.objects.first()
        if budget_record and obs_list:
            budget_record.latest_recommendation_title = "Nex Strategic Focus"
            budget_record.latest_recommendation_desc = obs_list[0]
            budget_record.save(update_fields=['latest_recommendation_title', 'latest_recommendation_desc'])
    except Exception as exc:
        logger.warning(f"Could not update MarketingGoalAndBudget recommendation: {exc}")

    report = {
        "agent": "Nex — AI Marketing Director & Dashboard Observer",
        "status": "completed",
        "generation_source": source_lbl,
        "is_fallback": is_fallback,
        "observations": state.get("observations", []),
        "dispatched_tasks": dispatched_tasks,
        "created_task_ids": created_task_ids,
        "kpis_evaluated": bool(state.get("dashboard")),
        "integrations_status": get_agent1_integrations_status(),
        "errors": state.get("errors", []),
        "guardrails": {
            "wordpress": "draft_only; owner publishes",
            "advertising": "Agent 1 approval required; configured limits apply",
            "customer_replies": "suggestions only; human reviews and sends",
            "social": "follow account permissions and configured approval rules"
        }
    }

    return {**state, "report": report}


# ==============================================================================
# 7. Content Review Helper (Agent 3 Review -> Approval Queue Gate)
# ==============================================================================
def review_agent3_content(agent3_result: Dict[str, Any]) -> Dict[str, Any]:
    """
    Evaluates Agent 3's reviewed blog draft and advertising proposal.
    Creates an Approval queue item for the Business Owner.
    Never publishes directly.
    """
    from ai_app.models import Approval, ActivityLog, AgentContent
    from ai_app.common import format_to_clean_wordpress_blocks, clamp_seo_title

    seo_review = agent3_result.get("result", {}).get("seo_review", {})
    revised = agent3_result.get("result", {}).get("revised_draft", {})
    ad_proposal = agent3_result.get("result", {}).get("advertising_proposal", {})
    content_id = agent3_result.get("content_id")

    title = clamp_seo_title(revised.get("title") or "New SEO Blog Article", 59)
    body = revised.get("body_markdown") or ""
    clean_body = format_to_clean_wordpress_blocks(body, post_title=title)

    approval_obj = Approval.objects.create(
        item_type="Blog article",
        title=title,
        content_body=clean_body[:5000],
        agent="content",
        channel="Website",
        budget_amount=0.00,
        status="pending"
    )

    if content_id:
        try:
            content_record = AgentContent.objects.get(id=content_id)
            content_record.approval = approval_obj
            content_record.status = "waiting_approval"
            content_record.save(update_fields=['approval', 'status'])
        except AgentContent.DoesNotExist:
            pass

    # Log in activity feed
    ActivityLog.objects.create(
        agent="content",
        category="content",
        what=f"Agent 1 submitted blog draft for human approval: <b>{title}</b>",
        why="SEO review completed by Agent 3; waiting for Business Owner decision",
        workflow_path=["Agent 2", "Agent 3", "Agent 1", "Approval Queue"],
        chips=[["Pending Approval", "amber"], ["Blog Draft", "blue"]]
    )

    return {
        "status": "submitted_for_human_approval",
        "approval_id": approval_obj.id,
        "title": title,
        "seo_assessment": seo_review.get("assessment", "SEO Review Completed"),
        "advertising_proposal": ad_proposal
    }


# ==============================================================================
# 8. LangGraph Workflow Construction
# ==============================================================================
def build_agent():
    graph = StateGraph(Agent1State)
    graph.add_node("fetch_context", fetch_dashboard_context)
    graph.add_node("analyse", analyse_performance)
    graph.add_node("make_plan", make_plan_node)
    graph.add_node("record_and_report", record_and_report)

    graph.set_entry_point("fetch_context")
    graph.add_edge("fetch_context", "analyse")
    graph.add_edge("analyse", "make_plan")
    graph.add_edge("make_plan", "record_and_report")
    graph.add_edge("record_and_report", END)

    return graph.compile()


def run_agent(input_state: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Runs Agent 1 and returns the final report."""
    initial_state: Agent1State = input_state or {"errors": []}
    workflow = build_agent()
    result = workflow.invoke(initial_state)
    return result.get("report", {})


if __name__ == "__main__":
    res = run_agent()
    output(res)
