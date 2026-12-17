"""
==============================================================================
AGENT 2: RESEARCH & CONTENT AGENT
==============================================================================
Main Responsibility:
- Researches marketing topics, target audiences, and keyword opportunities.
- Direct API Integrations (contained entirely within this agent file):
  1. OpenAI Text Generation API (via common.py)
  2. OpenAI Image Generation API (DALL-E 3)
  3. Approved Search/Research Provider API (Tavily / SerpAPI / Google Search / Perplexity)
  4. Google Trends (via SerpAPI or Authorized Trends Feed)
  5. Google Ads Keyword Planner (via Google Ads API)
- Prepares structured content briefs with verified research.
- Generates high-quality, SEO-friendly blog drafts.
- Produces social media copy seeds and AI image assets.
- Persists content package in MySQL (AgentContent, AgentTask, AgentExecutionLog).
- Submits completed packages to Agent 3 for SEO review.
- NEVER publishes content directly. Draft status only.
- Clearly distinguishes researched facts from AI-generated suggestions.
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
    ask_json, get_openai_api_key, output, get_env,
    make_api_response, STATUS_NOT_CONFIGURED, STATUS_CONFIGURED,
    STATUS_CONNECTED, STATUS_ERROR, STATUS_PERMISSION_REQUIRED, STATUS_DISABLED,
    get_wordpress_site_url, get_wordpress_credentials, get_wordpress_auth_header, is_wordpress_draft_only,
    get_valid_google_access_token, get_site_business_profile, clamp_seo_title
)

logger = logging.getLogger("ai_app.agent2")

API_TIMEOUT = 12.0

# ------------------------------------------------------------------------------
# 1. State Definition
# ------------------------------------------------------------------------------
class Agent2State(TypedDict, total=False):
    request: Dict[str, Any]
    market_research: Dict[str, Any]
    keyword_research: Dict[str, Any]
    trends_data: Dict[str, Any]
    content_brief: Dict[str, Any]
    blog_draft: Dict[str, Any]
    social_copy_seeds: List[str]
    image_prompt: str
    generated_image_url: Optional[str]
    content_id: Optional[int]
    task_id: Optional[int]
    error: Optional[str]
    is_fallback: bool
    generation_source: str
    wp_category_ids: Optional[List[int]]
    wp_tag_ids: Optional[List[int]]


SYSTEM_PROMPT = """You are Agent 2 — Research & Content Agent.
Your role is to create comprehensive, engaging, SEO-friendly marketing content.

Requirements:
1. STRICT BUSINESS ALIGNMENT: Read `business_profile` (business_name, business_type, product_categories, sample_products, location_hint, existing_posts) from the input payload and write the ENTIRE article specifically for that business, its real products/categories, and target customers.
2. NEVER write generic digital-marketing agency content ('Keyword Research for SEO', 'Marketing Automation', 'CRM Software') unless `business_profile.business_type` is literally a marketing agency.
3. Avoid repeating topics already present in `business_profile.existing_posts`; target the provided topic and `discovered_keywords` cleanly.
4. Suggest primary and secondary SEO keywords tailored to the business and location.
5. Write a high-quality blog draft with an engaging title, excerpt, full markdown body (mentioning relevant product categories or specifications from `business_profile` without inventing fake prices), slug, and brand-specific CTA.
6. Create social media content ideas and a product/niche-accurate image generation prompt.

Never invent company pricing, fake testimonials, or unverifiable factual claims.
Return ONLY valid JSON matching this exact structure:
{
  "content_brief": {
    "topic": "Topic Name",
    "audience": "Target Audience Profile",
    "primary_keyword": "Main Focus Keyword",
    "secondary_keywords": ["keyword 1", "keyword 2", "keyword 3"],
    "key_points": ["Point 1", "Point 2", "Point 3"],
    "outline": ["Introduction", "Main Benefits", "Implementation Steps", "Conclusion"]
  },
  "blog_draft": {
    "title": "Compelling SEO Title strictly under 60 characters (45-58 chars)",
    "excerpt": "Short summary (1-2 sentences)",
    "body_markdown": "Full Markdown article starting directly with ## H2 sections (NO # H1 title inside body since WordPress renders title as H1). Include at least 2-3 ### H3 subsections nested under your ## H2 sections (e.g., ## Product Types -> ### Option 1, ### Option 2); never skip from H2 to H4.",
    "slug": "url-friendly-slug",
    "call_to_action": "Clear next-step CTA"
  },
  "social_copy_seeds": [
    "Short teaser for LinkedIn",
    "Instagram caption idea",
    "Twitter/X thread hook"
  ],
  "image_prompt": "Photorealistic editorial banner image description...",
  "assumptions_or_questions": []
}

Never publish anything. All outputs are draft-only.
"""

# ==============================================================================
# 2. Direct External API Integrations (Agent 2 Owned)
# ==============================================================================

def _extract_keyword_candidates(
    seeds: List[str],
    tavily_sources: List[Dict[str, Any]],
    tavily_answer: str,
    serp_related: List[str],
    serp_paa: List[str],
    serp_autocomplete: List[str],
) -> Dict[str, Any]:
    """Deduplicates and categorizes real SEO keyword candidates from Tavily & SerpAPI."""
    seen = set()
    ordered: List[str] = []

    def _add(phrase: str):
        clean = re.sub(r"\s+", " ", (phrase or "").strip(" -–|:•·\"'")).strip()
        low = clean.lower()
        if not clean or len(clean) < 3 or len(clean) > 90 or low in seen:
            return
        seen.add(low)
        ordered.append(clean)

    for s in seeds:
        _add(s)
    for kw in serp_autocomplete:
        _add(kw)
    for kw in serp_related:
        _add(kw)
    for src in tavily_sources:
        title = src.get("title") or ""
        # Extract meaningful title segments (split on | - : —)
        for seg in re.split(r"\s*[|:\-–—]\s*", title):
            words = seg.split()
            if 2 <= len(words) <= 8:
                _add(seg)

    long_tail = [k for k in ordered if len(k.split()) >= 3][:15]
    questions = []
    q_seen = set()
    for q in serp_paa:
        qc = (q or "").strip()
        if qc and qc.lower() not in q_seen:
            q_seen.add(qc.lower())
            questions.append(qc)
    if tavily_answer:
        for sentence in re.split(r"[.?]\s+", tavily_answer):
            if "?" in sentence and len(sentence.split()) >= 4:
                qs = sentence.strip() + "?"
                if qs.lower() not in q_seen:
                    q_seen.add(qs.lower())
                    questions.append(qs)

    return {
        "discovered_keywords": ordered[:25],
        "long_tail_keywords": long_tail,
        "question_keywords": questions[:12],
        "related_searches": serp_related[:12],
        "autocomplete_suggestions": serp_autocomplete[:12],
    }


def research_market(topic: str, audience: Optional[str] = None, raw_query: bool = False) -> Dict[str, Any]:
    """
    Executes live web/market research for a given topic using an approved search provider.
    Supported providers: Tavily, SerpAPI, Google Custom Search.
    """
    provider = (get_env("RESEARCH_PROVIDER") or "tavily").lower()
    api_key = get_env("RESEARCH_API_KEY")

    if not api_key:
        return make_api_response(
            success=False,
            status=STATUS_NOT_CONFIGURED,
            provider=f"research_{provider}",
            data=None,
            error="RESEARCH_API_KEY is not configured in .env"
        )

    query = topic.strip() if (raw_query or not audience) else f"{topic} {audience}".strip()

    try:
        if provider == "tavily":
            url = "https://api.tavily.com/search"
            payload = {
                "api_key": api_key,
                "query": query,
                "search_depth": "basic",
                "include_answer": True,
                "max_results": 6,
            }
            resp = requests.post(url, json=payload, timeout=API_TIMEOUT)
            if resp.status_code == 200:
                rdata = resp.json()
                results = rdata.get("results", [])
                snippets = [{"title": r.get("title"), "url": r.get("url"), "content": r.get("content")} for r in results]
                return make_api_response(
                    success=True,
                    status=STATUS_CONNECTED,
                    provider="tavily",
                    data={"query": query, "answer": rdata.get("answer", ""), "sources": snippets},
                )
            elif resp.status_code in [401, 403]:
                return make_api_response(success=False, status=STATUS_PERMISSION_REQUIRED, provider="tavily", error=f"Tavily auth failed ({resp.status_code})")
            else:
                return make_api_response(success=False, status=STATUS_ERROR, provider="tavily", error=f"Tavily error {resp.status_code}")

        elif provider == "serpapi":
            url = "https://serpapi.com/search"
            params = {"api_key": api_key, "q": query, "engine": "google", "num": 6}
            resp = requests.get(url, params=params, timeout=API_TIMEOUT)
            if resp.status_code == 200:
                organic = resp.json().get("organic_results", [])
                snippets = [{"title": r.get("title"), "url": r.get("link"), "content": r.get("snippet")} for r in organic]
                return make_api_response(success=True, status=STATUS_CONNECTED, provider="serpapi", data={"query": query, "sources": snippets})
            else:
                return make_api_response(success=False, status=STATUS_ERROR, provider="serpapi", error=f"SerpAPI HTTP {resp.status_code}")

        elif provider == "google_search":
            cx = get_env("GOOGLE_SEARCH_ENGINE_ID")
            url = "https://www.googleapis.com/customsearch/v1"
            params = {"key": api_key, "cx": cx, "q": query, "num": 6}
            resp = requests.get(url, params=params, timeout=API_TIMEOUT)
            if resp.status_code == 200:
                items = resp.json().get("items", [])
                snippets = [{"title": r.get("title"), "url": r.get("link"), "content": r.get("snippet")} for r in items]
                return make_api_response(success=True, status=STATUS_CONNECTED, provider="google_search", data={"query": query, "sources": snippets})
            else:
                return make_api_response(success=False, status=STATUS_ERROR, provider="google_search", error=f"Google Custom Search HTTP {resp.status_code}")

        else:
            return make_api_response(
                success=False,
                status=STATUS_ERROR,
                provider=f"research_{provider}",
                error=f"Unsupported research provider '{provider}'"
            )

    except requests.RequestException as exc:
        logger.warning(f"Market research provider request failed: {exc}")
        return make_api_response(success=False, status=STATUS_ERROR, provider=f"research_{provider}", error=str(exc))


def research_competitors(topic: str, domain: Optional[str] = None) -> Dict[str, Any]:
    """
    Researches top competitor articles and SERP results for the exact topic without
    appending unrelated generic suffixes.
    """
    comp_query = f"site:{domain} {topic}" if domain else topic.strip()
    res = research_market(comp_query, raw_query=True)
    res["provider"] = "competitor_research"
    return res


def research_keywords(seed_keywords: Optional[List[str]] = None, geo: str = "au") -> Dict[str, Any]:
    """
    Performs live SEO keyword research:
    1) Google Ads Keyword Planner API (exact search volumes) if configured with valid OAuth.
    2) Live Keyword Discovery via Tavily + SerpAPI (Google Search + Related Searches + PAA + Autocomplete).
    Never fabricates search volume metrics when Google Ads Keyword Planner is unavailable.
    """
    seeds = [str(k).strip() for k in (seed_keywords or ["outdoor garden lights perth"]) if str(k).strip()]
    primary_seed = seeds[0] if seeds else "outdoor garden lights perth"

    dev_token = get_env("GOOGLE_ADS_DEVELOPER_TOKEN")
    cust_id = get_env("GOOGLE_ADS_CUSTOMER_ID")
    oauth_token = get_valid_google_access_token()

    if dev_token and cust_id and oauth_token:
        clean_cid = cust_id.replace("-", "")
        url = f"https://googleads.googleapis.com/v17/customers/{clean_cid}:generateKeywordIdeas"
        headers = {
            "developer-token": dev_token,
            "Authorization": f"Bearer {oauth_token}",
            "Content-Type": "application/json"
        }
        payload = {
            "keywordSeed": {"keywords": seeds},
            "geoTargetConstants": ["geoTargetConstants/2840"],
            "keywordPlanNetwork": "GOOGLE_SEARCH"
        }
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=API_TIMEOUT)
            if resp.status_code == 200:
                gdata = resp.json()
                gdata["has_volume_metrics"] = True
                return make_api_response(success=True, status=STATUS_CONNECTED, provider="google_keyword_planner", data=gdata)
        except requests.RequestException as exc:
            logger.warning(f"Google Ads Keyword Planner failed, falling back to Tavily/SerpAPI: {exc}")

    # Fallback: Live Keyword Discovery using Tavily + SerpAPI
    research_provider = (get_env("RESEARCH_PROVIDER") or "tavily").lower()
    research_key = get_env("RESEARCH_API_KEY")
    serp_key = get_env("SERPAPI_API_KEY")

    if not research_key and not serp_key:
        return make_api_response(
            success=False,
            status=STATUS_NOT_CONFIGURED,
            provider="google_keyword_planner",
            data=None,
            error="Neither Google Ads Keyword Planner nor Tavily/SerpAPI keyword keys are configured"
        )

    tavily_sources: List[Dict[str, Any]] = []
    tavily_answer = ""
    serp_related: List[str] = []
    serp_paa: List[str] = []
    serp_autocomplete: List[str] = []
    active_sources: List[str] = []
    errors: List[str] = []

    # 1. Tavily Web & Subtopic Keyword Discovery
    if research_key and research_provider == "tavily":
        try:
            t_resp = requests.post(
                "https://api.tavily.com/search",
                json={
                    "api_key": research_key,
                    "query": f"{primary_seed} guide types benefits",
                    "search_depth": "basic",
                    "include_answer": True,
                    "max_results": 6,
                },
                timeout=API_TIMEOUT,
            )
            if t_resp.status_code == 200:
                tdata = t_resp.json()
                tavily_answer = tdata.get("answer", "") or ""
                tavily_sources = [
                    {"title": r.get("title", ""), "url": r.get("url", ""), "content": (r.get("content") or "")[:240]}
                    for r in tdata.get("results", [])
                ]
                active_sources.append("tavily")
            else:
                errors.append(f"Tavily HTTP {t_resp.status_code}")
        except requests.RequestException as exc:
            errors.append(f"Tavily error: {exc}")

    # 2. SerpAPI Related Searches, PAA & Google Autocomplete
    if serp_key:
        try:
            sr = requests.get(
                "https://serpapi.com/search",
                params={"api_key": serp_key, "q": primary_seed, "engine": "google", "gl": geo, "hl": "en", "num": 10},
                timeout=API_TIMEOUT,
            )
            if sr.status_code == 200:
                sjson = sr.json()
                serp_related = [r.get("query") for r in sjson.get("related_searches", []) if r.get("query")]
                serp_paa = [q.get("question") for q in sjson.get("related_questions", []) if q.get("question")]
                active_sources.append("serpapi_serp")
        except requests.RequestException as exc:
            errors.append(f"SerpAPI search error: {exc}")

        try:
            ar = requests.get(
                "https://serpapi.com/search",
                params={"api_key": serp_key, "q": primary_seed, "engine": "google_autocomplete", "gl": geo, "hl": "en"},
                timeout=API_TIMEOUT,
            )
            if ar.status_code == 200:
                serp_autocomplete = [s.get("value") for s in ar.json().get("suggestions", []) if s.get("value")]
                active_sources.append("serpapi_autocomplete")
        except requests.RequestException as exc:
            errors.append(f"SerpAPI autocomplete error: {exc}")

    if not active_sources:
        return make_api_response(
            success=False,
            status=STATUS_ERROR,
            provider="tavily_serp_keywords",
            data={"seed_keywords": seeds},
            error="; ".join(errors) or "Keyword discovery providers returned no results",
        )

    extracted = _extract_keyword_candidates(
        seeds=seeds,
        tavily_sources=tavily_sources,
        tavily_answer=tavily_answer,
        serp_related=serp_related,
        serp_paa=serp_paa,
        serp_autocomplete=serp_autocomplete,
    )

    return make_api_response(
        success=True,
        status=STATUS_CONNECTED,
        provider="+".join(active_sources),
        data={
            "seed_keywords": seeds,
            "has_volume_metrics": False,
            "active_sources": active_sources,
            "tavily_answer": tavily_answer,
            "sources": tavily_sources,
            **extracted,
            "note": "Live SEO keywords discovered via " + " & ".join(active_sources) + ". Search volume numbers require Google Ads Keyword Planner API.",
        },
    )


def get_trending_topics(niche: Optional[str] = None, geo: str = "US") -> Dict[str, Any]:
    """
    Queries trending search topics via Google Trends (authorized SerpAPI engine or direct RSS).
    """
    serp_key = get_env("RESEARCH_API_KEY") if get_env("RESEARCH_PROVIDER") == "serpapi" else None

    if serp_key:
        url = "https://serpapi.com/search"
        params = {"engine": "google_trends_trending_now", "geo": geo, "api_key": serp_key}
        try:
            resp = requests.get(url, params=params, timeout=API_TIMEOUT)
            if resp.status_code == 200:
                trends = resp.json().get("trending_searches", [])
                return make_api_response(success=True, status=STATUS_CONNECTED, provider="google_trends", data=trends[:10])
        except requests.RequestException:
            pass

    # Public Google Trends RSS fallback probe
    rss_url = f"https://trends.google.com/trends/trendingsearches/daily/rss?geo={geo}"
    try:
        resp = requests.get(rss_url, timeout=API_TIMEOUT)
        if resp.status_code == 200:
            # Parse simple XML tags
            import xml.etree.ElementTree as ET
            root = ET.fromstring(resp.content)
            items = []
            for item in root.findall(".//item")[:10]:
                title = item.find("title")
                if title is not None and title.text:
                    items.append({"title": title.text})
            return make_api_response(success=True, status=STATUS_CONNECTED, provider="google_trends_rss", data=items)
        else:
            return make_api_response(success=False, status=STATUS_ERROR, provider="google_trends", error=f"Google Trends HTTP {resp.status_code}")
    except Exception as exc:
        return make_api_response(success=False, status=STATUS_NOT_CONFIGURED, provider="google_trends", error=str(exc))


def generate_blog_image(image_prompt: str) -> Dict[str, Any]:
    """
    Generates an editorial blog hero image using the official OpenAI Images API (DALL-E 3).
    Endpoint: https://api.openai.com/v1/images/generations
    """
    api_key = get_openai_api_key()
    if not api_key:
        return make_api_response(
            success=False,
            status=STATUS_NOT_CONFIGURED,
            provider="openai_image",
            data=None,
            error="OPENAI_API_KEY is not configured in .env"
        )

    url = "https://api.openai.com/v1/images/generations"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    last_error = "OpenAI image generation failed"
    for model_name in ("gpt-image-1", "gpt-image-1-mini", "dall-e-3"):
        payload: Dict[str, Any] = {
            "model": model_name,
            "prompt": image_prompt[:1000],
            "n": 1,
            "size": "1024x1024",
        }
        if model_name == "dall-e-3":
            payload["quality"] = "standard"

        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=45.0)
            if resp.status_code == 200:
                items = resp.json().get("data", [])
                if not items:
                    last_error = "OpenAI returned empty image data"
                    continue
                first = items[0]
                image_url = first.get("url")
                b64_data = first.get("b64_json")
                local_path = None
                if b64_data:
                    import base64
                    import uuid
                    from django.conf import settings as dj_settings
                    out_dir = os.path.join(getattr(dj_settings, "MEDIA_ROOT", "media"), "generated_images")
                    os.makedirs(out_dir, exist_ok=True)
                    local_path = os.path.join(out_dir, f"ai_img_{uuid.uuid4().hex[:10]}.png")
                    with open(local_path, "wb") as img_f:
                        img_f.write(base64.b64decode(b64_data))
                return make_api_response(
                    success=True,
                    status=STATUS_CONNECTED,
                    provider="openai_image",
                    data={
                        "image_url": image_url or local_path,
                        "local_path": local_path,
                        "model": model_name,
                    },
                )
            elif resp.status_code in [401, 403]:
                return make_api_response(success=False, status=STATUS_PERMISSION_REQUIRED, provider="openai_image", error="Invalid OpenAI API key for image generation")
            else:
                last_error = f"OpenAI Image API error {resp.status_code}: {resp.text[:200]}"
                if "does not exist" in resp.text or "invalid_value" in resp.text:
                    continue
                break
        except requests.RequestException as exc:
            logger.warning(f"OpenAI Image Generation request failed ({model_name}): {exc}")
            last_error = str(exc)

    # Fallback A: SerpAPI Google Images (if SERPAPI_API_KEY is configured)
    serp_key = get_env("SERPAPI_API_KEY")
    if serp_key:
        try:
            clean_q = re.sub(r"[^a-zA-Z0-9\s]", " ", image_prompt)[:90].strip()
            sr = requests.get(
                "https://serpapi.com/search.json",
                params={"engine": "google_images", "q": clean_q, "safe": "active", "api_key": serp_key},
                timeout=15.0,
            )
            if sr.status_code == 200:
                for img_item in (sr.json().get("images_results") or [])[:8]:
                    cand_url = img_item.get("original") or img_item.get("thumbnail")
                    if not cand_url or not str(cand_url).startswith("http"):
                        continue
                    try:
                        chk = requests.get(cand_url, timeout=8.0, headers={"User-Agent": "Mozilla/5.0"})
                        ctype = (chk.headers.get("Content-Type") or "").lower()
                        if chk.status_code == 200 and ctype.startswith("image/") and "svg" not in ctype and len(chk.content) >= 8192:
                            return make_api_response(
                                success=True,
                                status=STATUS_CONNECTED,
                                provider="serpapi_images",
                                data={"image_url": cand_url, "model": "serpapi_google_images"},
                            )
                    except Exception:
                        continue
        except Exception as serp_exc:
            logger.warning(f"SerpAPI image fallback failed: {serp_exc}")

    return make_api_response(success=False, status=STATUS_ERROR, provider="openai_image", error=last_error)


def get_agent2_integrations_status() -> Dict[str, Any]:
    """Returns integration status for all Agent 2 research, trends, generation, and WordPress content providers."""
    return {
        "openai_text": make_api_response(
            success=bool(get_openai_api_key()),
            status=STATUS_CONFIGURED if get_openai_api_key() else STATUS_NOT_CONFIGURED,
            provider="openai_text"
        ),
        "openai_image": make_api_response(
            success=bool(get_openai_api_key()),
            status=STATUS_CONFIGURED if get_openai_api_key() else STATUS_NOT_CONFIGURED,
            provider="openai_image"
        ),
        "research_provider": research_market("marketing test"),
        "google_trends": get_trending_topics(),
        "google_keyword_planner": research_keywords(),
        "wordpress_content": research_existing_content()
    }


# ==============================================================================
# WordPress Content Research & Gap Analysis (Agent 2 Owned)
# ==============================================================================

def fetch_existing_wordpress_posts(per_page: int = 20, status: str = "publish,draft") -> Dict[str, Any]:
    """
    Fetches existing posts from the connected WordPress website for content research and gap analysis.
    """
    site_url = get_wordpress_site_url()
    headers = get_wordpress_auth_header()

    if not site_url or not headers:
        return make_api_response(
            success=False,
            status=STATUS_NOT_CONFIGURED,
            provider="wordpress",
            data=[],
            error="WordPress credentials not configured in .env"
        )

    endpoint = f"{site_url}/wp-json/wp/v2/posts"
    params = {
        "per_page": min(per_page, 100),
        "status": status,
        "_fields": "id,date,modified,slug,status,type,link,title,excerpt,categories,tags,featured_media"
    }

    try:
        resp = requests.get(endpoint, headers=headers, params=params, timeout=API_TIMEOUT)
        if resp.status_code == 200:
            posts_raw = resp.json()
            cleaned_posts = []
            for p in posts_raw:
                cleaned_posts.append({
                    "id": p.get("id"),
                    "title": p.get("title", {}).get("rendered", "") if isinstance(p.get("title"), dict) else str(p.get("title", "")),
                    "slug": p.get("slug", ""),
                    "excerpt": p.get("excerpt", {}).get("rendered", "") if isinstance(p.get("excerpt"), dict) else str(p.get("excerpt", "")),
                    "status": p.get("status", ""),
                    "link": p.get("link", ""),
                    "date": p.get("date", ""),
                    "modified": p.get("modified", ""),
                    "categories": p.get("categories", []),
                    "tags": p.get("tags", []),
                    "featured_media": p.get("featured_media", 0)
                })
            return make_api_response(
                success=True,
                status=STATUS_CONNECTED,
                provider="wordpress",
                data=cleaned_posts
            )
        elif resp.status_code in [401, 403]:
            return make_api_response(
                success=False,
                status=STATUS_PERMISSION_REQUIRED,
                provider="wordpress",
                data=[],
                error=f"WordPress authentication/permission failed ({resp.status_code})"
            )
        else:
            return make_api_response(
                success=False,
                status=STATUS_ERROR,
                provider="wordpress",
                data=[],
                error=f"WordPress error {resp.status_code}: {resp.text[:200]}"
            )
    except requests.RequestException as exc:
        logger.warning(f"WordPress fetch posts failed: {exc}")
        return make_api_response(
            success=False,
            status=STATUS_ERROR,
            provider="wordpress",
            data=[],
            error=str(exc)
        )


def fetch_wordpress_pages(per_page: int = 20) -> Dict[str, Any]:
    """
    Fetches published pages from WordPress to understand existing site structure and cornerstone content.
    """
    site_url = get_wordpress_site_url()
    headers = get_wordpress_auth_header()

    if not site_url or not headers:
        return make_api_response(
            success=False,
            status=STATUS_NOT_CONFIGURED,
            provider="wordpress",
            data=[],
            error="WordPress credentials not configured in .env"
        )

    endpoint = f"{site_url}/wp-json/wp/v2/pages"
    params = {
        "per_page": min(per_page, 100),
        "status": "publish",
        "_fields": "id,title,slug,status,link"
    }

    try:
        resp = requests.get(endpoint, headers=headers, params=params, timeout=API_TIMEOUT)
        if resp.status_code == 200:
            pages_raw = resp.json()
            cleaned_pages = []
            for p in pages_raw:
                cleaned_pages.append({
                    "id": p.get("id"),
                    "title": p.get("title", {}).get("rendered", "") if isinstance(p.get("title"), dict) else str(p.get("title", "")),
                    "slug": p.get("slug", ""),
                    "status": p.get("status", ""),
                    "link": p.get("link", "")
                })
            return make_api_response(
                success=True,
                status=STATUS_CONNECTED,
                provider="wordpress",
                data=cleaned_pages
            )
        elif resp.status_code in [401, 403]:
            return make_api_response(
                success=False,
                status=STATUS_PERMISSION_REQUIRED,
                provider="wordpress",
                data=[],
                error=f"WordPress permission error {resp.status_code}"
            )
        else:
            return make_api_response(
                success=False,
                status=STATUS_ERROR,
                provider="wordpress",
                data=[],
                error=f"WordPress error {resp.status_code}"
            )
    except requests.RequestException as exc:
        return make_api_response(success=False, status=STATUS_ERROR, provider="wordpress", data=[], error=str(exc))


def fetch_wordpress_categories() -> Dict[str, Any]:
    """Fetches categories defined in WordPress."""
    site_url = get_wordpress_site_url()
    headers = get_wordpress_auth_header()

    if not site_url or not headers:
        return make_api_response(success=False, status=STATUS_NOT_CONFIGURED, provider="wordpress", data=[], error="WordPress credentials not configured")

    endpoint = f"{site_url}/wp-json/wp/v2/categories"
    try:
        resp = requests.get(endpoint, headers=headers, params={"per_page": 100, "_fields": "id,name,slug,count,parent"}, timeout=API_TIMEOUT)
        if resp.status_code == 200:
            return make_api_response(success=True, status=STATUS_CONNECTED, provider="wordpress", data=resp.json())
        return make_api_response(success=False, status=STATUS_ERROR, provider="wordpress", data=[], error=f"Status {resp.status_code}")
    except requests.RequestException as exc:
        return make_api_response(success=False, status=STATUS_ERROR, provider="wordpress", data=[], error=str(exc))


def fetch_wordpress_tags() -> Dict[str, Any]:
    """Fetches tags defined in WordPress."""
    site_url = get_wordpress_site_url()
    headers = get_wordpress_auth_header()

    if not site_url or not headers:
        return make_api_response(success=False, status=STATUS_NOT_CONFIGURED, provider="wordpress", data=[], error="WordPress credentials not configured")

    endpoint = f"{site_url}/wp-json/wp/v2/tags"
    try:
        resp = requests.get(endpoint, headers=headers, params={"per_page": 100, "_fields": "id,name,slug,count"}, timeout=API_TIMEOUT)
        if resp.status_code == 200:
            return make_api_response(success=True, status=STATUS_CONNECTED, provider="wordpress", data=resp.json())
        return make_api_response(success=False, status=STATUS_ERROR, provider="wordpress", data=[], error=f"Status {resp.status_code}")
    except requests.RequestException as exc:
        return make_api_response(success=False, status=STATUS_ERROR, provider="wordpress", data=[], error=str(exc))


def research_existing_content() -> Dict[str, Any]:
    """
    Audits existing WordPress content (posts, pages, categories, tags)
    to give Agent 2 full situational awareness before drafting new content.
    """
    posts_res = fetch_existing_wordpress_posts(per_page=50)
    pages_res = fetch_wordpress_pages(per_page=50)
    cats_res = fetch_wordpress_categories()
    tags_res = fetch_wordpress_tags()

    posts = posts_res.get("data", []) if posts_res.get("success") else []
    pages = pages_res.get("data", []) if pages_res.get("success") else []
    cats = cats_res.get("data", []) if cats_res.get("success") else []
    tags = tags_res.get("data", []) if tags_res.get("success") else []

    published_posts = [p for p in posts if p.get("status") == "publish"]
    draft_posts = [p for p in posts if p.get("status") == "draft"]

    inventory = {
        "status": STATUS_CONNECTED if posts_res.get("success") else posts_res.get("status", STATUS_NOT_CONFIGURED),
        "total_posts": len(posts),
        "published_count": len(published_posts),
        "draft_count": len(draft_posts),
        "total_pages": len(pages),
        "categories_count": len(cats),
        "tags_count": len(tags),
        "categories": [{"id": c.get("id"), "name": c.get("name"), "slug": c.get("slug"), "count": c.get("count", 0)} for c in cats],
        "tags": [{"id": t.get("id"), "name": t.get("name"), "slug": t.get("slug"), "count": t.get("count", 0)} for t in tags],
        "recent_post_titles": [p.get("title") for p in posts[:10]],
        "existing_slugs": [p.get("slug") for p in posts if p.get("slug")]
    }

    return make_api_response(
        success=posts_res.get("success", False),
        status=inventory["status"],
        provider="wordpress",
        data=inventory,
        error=posts_res.get("error")
    )


def identify_content_gaps(topic: str, existing_posts: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """
    Analyzes whether the proposed topic is already covered on the WordPress site
    and identifies content gaps, potential keyword cannibalization, and new angles.
    """
    if existing_posts is None:
        posts_res = fetch_existing_wordpress_posts(per_page=50)
        existing_posts = posts_res.get("data", []) if posts_res.get("success") else []

    topic_tokens = set(topic.lower().replace("-", " ").split())
    stopwords = {"a", "an", "the", "in", "on", "of", "and", "or", "for", "with", "to", "at", "by", "from", "as", "is", "how", "what", "why"}
    meaningful_tokens = {w for w in topic_tokens if w not in stopwords and len(w) > 2}

    overlapping_posts = []
    for post in existing_posts:
        title = post.get("title", "").lower()
        slug = post.get("slug", "").lower().replace("-", " ")
        combined = f"{title} {slug}"
        post_tokens = set(combined.split())

        overlap = meaningful_tokens.intersection(post_tokens)
        if overlap:
            overlap_ratio = len(overlap) / max(len(meaningful_tokens), 1)
            overlapping_posts.append({
                "id": post.get("id"),
                "title": post.get("title"),
                "slug": post.get("slug"),
                "overlap_ratio": round(overlap_ratio, 2),
                "overlapping_terms": list(overlap),
                "link": post.get("link")
            })

    overlapping_posts.sort(key=lambda x: x["overlap_ratio"], reverse=True)

    if not overlapping_posts:
        gap_assessment = "clear_gap"
        recommendation = f"High opportunity: '{topic}' is not covered by any existing WordPress articles."
    elif overlapping_posts[0]["overlap_ratio"] >= 0.75:
        gap_assessment = "duplicate_risk"
        recommendation = f"Risk of keyword cannibalization with '{overlapping_posts[0]['title']}'. Suggest a more specific subtopic angle."
    else:
        gap_assessment = "expansion_opportunity"
        recommendation = f"Existing related content found ('{overlapping_posts[0]['title']}'). Create complementary deep-dive."

    return {
        "topic": topic,
        "gap_assessment": gap_assessment,
        "recommendation": recommendation,
        "overlapping_posts_count": len(overlapping_posts),
        "overlapping_posts": overlapping_posts[:5]
    }


def prepare_wordpress_content_package(topic: str, audience: Optional[str] = None, keywords: Optional[List[str]] = None) -> Dict[str, Any]:
    """
    End-to-end content package preparation tailored for WordPress:
    1. Audits existing content for gaps.
    2. Matches suitable categories and tags from WordPress.
    3. Runs Agent 2 workflow to draft high-quality content.
    4. Attaches matched category and tag IDs to the AgentContent record.
    """
    gap_analysis = identify_content_gaps(topic)

    cats_res = fetch_wordpress_categories()
    tags_res = fetch_wordpress_tags()
    matched_cat_ids = []
    matched_tag_ids = []

    topic_lower = topic.lower()
    kw_lower = [k.lower() for k in (keywords or [])]

    if cats_res.get("success"):
        for cat in cats_res.get("data", []):
            c_name = cat.get("name", "").lower()
            if c_name and (c_name in topic_lower or any(c_name in kw for kw in kw_lower)):
                matched_cat_ids.append(cat.get("id"))

    if tags_res.get("success"):
        for tag in tags_res.get("data", []):
            t_name = tag.get("name", "").lower()
            if t_name and (t_name in topic_lower or any(t_name in kw for kw in kw_lower)):
                matched_tag_ids.append(tag.get("id"))

    req_payload = {
        "topic": topic,
        "audience": audience,
        "keywords": keywords,
        "wp_category_ids": matched_cat_ids,
        "wp_tag_ids": matched_tag_ids,
        "gap_analysis": gap_analysis
    }
    result = run_agent(req_payload)

    content_id = result.get("content_id")
    if content_id:
        try:
            from ai_app.models import AgentContent
            content = AgentContent.objects.filter(id=content_id).first()
            if content:
                content.wp_category_ids = matched_cat_ids
                content.wp_tag_ids = matched_tag_ids
                content.save(update_fields=['wp_category_ids', 'wp_tag_ids', 'updated_at'])
        except Exception as exc:
            logger.warning(f"Failed to update WordPress category/tag IDs on AgentContent #{content_id}: {exc}")

    result["gap_analysis"] = gap_analysis
    result["wp_category_ids"] = matched_cat_ids
    result["wp_tag_ids"] = matched_tag_ids
    return result


# ==============================================================================
# 3. Output Validation & Generation Functions
# ==============================================================================
def validate_agent2_output(content_brief: dict, blog_draft: dict) -> None:
    """Validates Agent 2 content brief and blog draft before persistence."""
    if not isinstance(content_brief, dict) or not content_brief.get("topic"):
        raise ValueError("Agent 2 validation error: content_brief must include a valid 'topic'.")
    if not isinstance(blog_draft, dict):
        raise ValueError("Agent 2 validation error: blog_draft must be a dictionary.")
    title = str(blog_draft.get("title", "")).strip()
    if len(title) < 5:
        raise ValueError("Agent 2 validation error: blog_draft.title is missing or too short (min 5 chars).")
    body = str(blog_draft.get("body_markdown", "")).strip()
    if len(body) < 50:
        raise ValueError("Agent 2 validation error: blog_draft.body_markdown is missing or too short (min 50 chars).")


def generate_content_brief(topic: str, audience: Optional[str] = None, keywords: Optional[List[str]] = None) -> Dict[str, Any]:
    """Prepares structured content strategy brief grounded in the connected business profile."""
    biz = get_site_business_profile()
    research_data = research_market(topic, audience)
    kw_data = research_keywords(keywords, geo=biz.get("geo", "au"))
    return {
        "topic": topic,
        "business_name": biz.get("business_name"),
        "audience": audience or biz.get("recommended_audience") or "Prospective Customers",
        "primary_keyword": keywords[0] if keywords else (biz.get("recommended_keywords") or ["product guide"])[0],
        "secondary_keywords": keywords[1:] if keywords and len(keywords) > 1 else (biz.get("recommended_keywords") or [])[1:],
        "market_research": research_data.get("data") if research_data.get("success") else None,
        "keyword_insights": kw_data.get("data") if kw_data.get("success") else None
    }


def generate_blog_draft(brief: Dict[str, Any]) -> Dict[str, Any]:
    """Generates blog draft from content brief using OpenAI LLM or deterministic fallback."""
    biz = get_site_business_profile()
    biz_name = brief.get("business_name") or biz.get("business_name") or "Our Store"
    topic = brief.get("topic") or biz.get("recommended_topic") or "Customer Buyer's Guide"
    api_key = get_openai_api_key()
    if api_key:
        try:
            parsed = ask_json(SYSTEM_PROMPT, {"business_profile": biz, "brief": brief, "topic": topic}, temperature=0.3)
            blog = parsed.get("blog_draft", {})
            if blog and blog.get("title") and blog.get("body_markdown"):
                validate_agent2_output(brief, blog)
                return blog
        except Exception as exc:
            logger.warning(f"LLM blog generation failed: {exc}")

    # Deterministic fallback anchored to connected business
    cats_text = ", ".join([c["name"] for c in biz.get("product_categories", [])[:4]])
    prods_text = ", ".join(biz.get("sample_products", [])[:3])
    fallback_blog = {
        "title": clamp_seo_title(f"{topic} | {biz_name}", 59),
        "excerpt": f"Practical buying considerations and setup tips from {biz_name} for {topic.lower()}.",
        "body_markdown": f"""## Why {topic} Matters for Your Property

Choosing the right setup starts with matching durability, weather resistance, and design to your space.

{f"### Explore {biz_name} Categories & Solutions" + chr(10) + f"Key categories on our store include: **{cats_text}**." if cats_text else ""}
{f"Popular range options include: **{prods_text}**." if prods_text else ""}

### Key Selection Criteria
1. **Material & Weather Rating:** Compare corrosion resistance and outdoor IP protection before ordering.
2. **Sizing & Placement:** Plan layout spacing and power/installation requirements upfront.
3. **Long-Term Reliability:** Choose products backed by local support and spare availability.

### Next Steps
Explore our full product range on {biz.get('site_url') or biz_name} or contact our team for tailored product recommendations.
""",
        "slug": re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-"),
        "call_to_action": f"Visit {biz_name} or contact our team for tailored product guidance today."
    }
    validate_agent2_output(brief, fallback_blog)
    return fallback_blog


def generate_social_content(blog_draft: Dict[str, Any]) -> List[str]:
    """Produces teaser copy ideas for social media channels."""
    biz_name = get_site_business_profile().get("business_name", "Our Store")
    title = blog_draft.get("title", "New Product Guide")
    return [
        f"✨ New from {biz_name}: '{title}' — check out practical buying tips on our blog!",
        f"💡 Planning your next upgrade? Read our latest {biz_name} buyer's guide before you shop."
    ]


# ==============================================================================
# 4. Content Generation Node (LangGraph Node)
# ==============================================================================
def generate_content_node(state: Agent2State) -> Agent2State:
    req = state.get("request") or {}
    biz = req.get("business_profile") or get_site_business_profile()
    topic = req.get("topic") or biz.get("recommended_topic") or "Customer Buyer's Guide"
    audience = req.get("audience") or biz.get("recommended_audience") or "Prospective Customers"
    keywords = req.get("keywords") or biz.get("recommended_keywords") or [biz.get("business_name", "products")]
    biz_name = biz.get("business_name", "Our Store")

    # 1. Fetch live external research and keyword metrics for the actual business niche
    market_res = research_market(topic, None, raw_query=True)
    trends_res = get_trending_topics(geo=biz.get("geo", "au").upper())
    kw_res = research_keywords(keywords, geo=biz.get("geo", "au"))

    api_key = get_openai_api_key()

    if api_key:
        try:
            payload = {
                "business_profile": {
                    "business_name": biz_name,
                    "site_url": biz.get("site_url"),
                    "business_type": biz.get("business_type"),
                    "business_tagline": biz.get("business_tagline"),
                    "location_hint": biz.get("location_hint"),
                    "product_categories": [c["name"] for c in biz.get("product_categories", [])],
                    "sample_products": biz.get("sample_products", []),
                    "existing_posts_to_avoid_duplicating": biz.get("existing_posts", []),
                    "top_seo_audit_gaps": biz.get("audit_gaps", []),
                },
                "topic": topic,
                "audience": audience,
                "preferred_keywords": keywords,
                "discovered_keywords": kw_res.get("data"),
                "market_research_sources": market_res.get("data"),
                "trending_topics": trends_res.get("data"),
                "instructions": req.get(
                    "instructions",
                    f"Write a genuinely helpful, conversion-focused SEO article for {biz_name} that matches their actual website niche, product categories, and customer intent."
                )
            }
            parsed = ask_json(SYSTEM_PROMPT, payload, temperature=0.3)

            brief = parsed.get("content_brief", {})
            blog = parsed.get("blog_draft", {})
            social_seeds = parsed.get("social_copy_seeds", [])
            image_p = parsed.get("image_prompt", "")

            if blog and blog.get("title") and blog.get("body_markdown"):
                blog["title"] = clamp_seo_title(blog["title"], 59)
                brief["business_name"] = biz_name
                brief["generation_source"] = "openai_llm"
                brief["is_fallback"] = False
                validate_agent2_output(brief, blog)

                # Attempt live image generation by default (unless explicitly disabled)
                image_url = None
                if req.get("generate_image", True) and (image_p or blog.get("title")):
                    img_res = generate_blog_image(image_p or blog.get("title", ""))
                    if img_res.get("success"):
                        image_url = img_res["data"].get("image_url")

                return {
                    **state,
                    "market_research": market_res,
                    "keyword_research": kw_res,
                    "trends_data": trends_res,
                    "content_brief": brief,
                    "blog_draft": blog,
                    "social_copy_seeds": social_seeds,
                    "image_prompt": image_p,
                    "generated_image_url": image_url,
                    "is_fallback": False,
                    "generation_source": "openai_llm"
                }
        except Exception as exc:
            logger.warning(f"Agent 2 LLM generation failed, falling back to deterministic: {exc}")
            state["error"] = str(exc)

    # Deterministic fallback draft anchored to the actual business profile
    logger.info(f"Using clearly labeled deterministic content generator for Agent 2 ({biz_name}).")
    fallback_brief = {
        "topic": topic,
        "business_name": biz_name,
        "audience": audience,
        "primary_keyword": keywords[0] if keywords else biz_name.lower(),
        "secondary_keywords": keywords[1:] if len(keywords) > 1 else [biz_name, "buyer guide"],
        "key_points": [
            f"Choosing the right options from {biz_name}",
            "Key durability, safety & performance specs to compare",
            "Practical installation & maintenance guidance"
        ],
        "outline": ["Introduction", "Comparison & Key Features", "How to Choose", "Next Steps"],
        "generation_source": "deterministic_fallback",
        "is_fallback": True
    }

    fallback_blog = generate_blog_draft(fallback_brief)
    fallback_social = generate_social_content(fallback_blog)
    fallback_image = f"Photorealistic editorial hero photograph showcasing {topic} for {biz_name}, natural lighting, clean modern aesthetic."

    validate_agent2_output(fallback_brief, fallback_blog)

    return {
        **state,
        "market_research": market_res,
        "keyword_research": kw_res,
        "trends_data": trends_res,
        "content_brief": fallback_brief,
        "blog_draft": fallback_blog,
        "social_copy_seeds": fallback_social,
        "image_prompt": fallback_image,
        "generated_image_url": None,
        "is_fallback": True,
        "generation_source": "deterministic_fallback"
    }


# ==============================================================================
# 5. Database Persistence Node (With Output Validation & Task Deduplication)
# ==============================================================================
def persist_content_node(state: Agent2State) -> Agent2State:
    from ai_app.models import AgentContent, AgentTask, AgentExecutionLog, ActivityLog

    req = state.get("request", {})
    topic = req.get("topic", "Marketing Automation")
    audience = req.get("audience", "Business Owners")
    brief = state.get("content_brief", {})
    blog = state.get("blog_draft", {})
    seeds = state.get("social_copy_seeds", [])
    img_prompt = state.get("image_prompt", "")
    img_url = state.get("generated_image_url")
    if img_url and isinstance(brief, dict):
        brief["generated_image_url"] = img_url
        if img_prompt:
            brief["image_prompt"] = img_prompt
    is_fallback = state.get("is_fallback", True)
    source_lbl = state.get("generation_source", "deterministic_fallback")

    try:
        # 1. Output Validation
        validate_agent2_output(brief, blog)

        # 2. Prevent duplicate task creation: Reuse dispatched task if provided or pending
        task_id = req.get("task_id")
        task_obj = None
        if task_id:
            task_obj = AgentTask.objects.filter(id=task_id).first()

        if not task_obj:
            task_obj = AgentTask.objects.filter(
                agent_name="agent_2",
                task_type="content_generation",
                status__in=["pending", "running"]
            ).first()

        task_output = {
            "brief": brief,
            "blog_title": blog.get("title"),
            "social_seeds_count": len(seeds),
            "generated_image_url": img_url,
            "generation_source": source_lbl,
            "is_fallback": is_fallback
        }

        if task_obj:
            task_obj.status = "completed"
            task_obj.output_data = task_output
            task_obj.save(update_fields=['status', 'output_data', 'updated_at'])
            logger.info(f"Updated existing AgentTask #{task_obj.id} for Agent 2")
        else:
            task_obj = AgentTask.objects.create(
                agent_name="agent_2",
                task_type="content_generation",
                title=f"Content Generation: {blog.get('title', topic)}",
                description=f"Generated blog draft and research brief for topic '{topic}'",
                input_data=req,
                output_data=task_output,
                status="completed",
                priority=req.get("priority", "medium")
            )

        wp_cat_ids = req.get("wp_category_ids") or state.get("wp_category_ids") or []
        wp_t_ids = req.get("wp_tag_ids") or state.get("wp_tag_ids") or []

        # 3. Create AgentContent record
        content_obj = AgentContent.objects.create(
            task=task_obj,
            topic=topic,
            audience=audience,
            content_brief=brief,
            blog_draft_title=blog.get("title", f"Guide to {topic}"),
            blog_draft_excerpt=blog.get("excerpt", ""),
            blog_draft_body=blog.get("body_markdown", ""),
            image_prompt=img_prompt,
            social_copy_seeds=seeds,
            wp_category_ids=wp_cat_ids,
            wp_tag_ids=wp_t_ids,
            status="draft_created"
        )

        # 4. Execution Log
        AgentExecutionLog.objects.create(
            task=task_obj,
            agent_name="agent_2",
            action="content_draft_created" if not is_fallback else "fallback_content_used",
            message=f"Agent 2 generated blog draft '{content_obj.blog_draft_title}' [{source_lbl}].",
            level="SUCCESS" if not is_fallback else "WARNING",
            details={
                "content_id": content_obj.id,
                "slug": blog.get("slug"),
                "generation_source": source_lbl,
                "is_fallback": is_fallback
            }
        )

        # 5. Activity Feed Log
        ActivityLog.objects.create(
            agent="content",
            category="content",
            what=f"Agent 2 drafted new SEO article: <b>{content_obj.blog_draft_title}</b>",
            why=f"Targeting audience '{audience}' [{source_lbl}]",
            workflow_path=["Research", "Agent 2", "Draft Created"],
            chips=[["Draft Ready", "blue"], ["SEO Content", "green"], [source_lbl, "amber" if is_fallback else "green"]]
        )

        state["content_id"] = content_obj.id
        state["task_id"] = task_obj.id

    except Exception as exc:
        logger.error(f"Failed to persist Agent 2 content: {exc}")
        state["error"] = f"DB persistence error: {str(exc)}"

    return state


# ==============================================================================
# 6. LangGraph Workflow Construction
# ==============================================================================
def build_agent():
    graph = StateGraph(Agent2State)
    graph.add_node("generate_content", generate_content_node)
    graph.add_node("persist_content", persist_content_node)

    graph.set_entry_point("generate_content")
    graph.add_edge("generate_content", "persist_content")
    graph.add_edge("persist_content", END)

    return graph.compile()


def run_agent(request: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Main invocation entry point for Agent 2. Automatically loads real site business profile when topic is omitted."""
    req = dict(request or {})
    if not req.get("topic"):
        biz = get_site_business_profile()
        req["topic"] = biz.get("recommended_topic")
        req.setdefault("audience", biz.get("recommended_audience"))
        req.setdefault("keywords", biz.get("recommended_keywords"))
        req.setdefault("business_profile", biz)
    workflow = build_agent()
    result = workflow.invoke({"request": req})

    if result.get("error") and not result.get("blog_draft"):
        return {
            "agent": "Agent 2",
            "status": "error",
            "error": result["error"]
        }

    return {
        "agent": "Agent 2",
        "status": "draft_created",
        "content_id": result.get("content_id"),
        "task_id": result.get("task_id"),
        "package": {
            "content_id": result.get("content_id"),
            "topic": req.get("topic"),
            "content_brief": result.get("content_brief", {}),
            "blog_draft": result.get("blog_draft", {}),
            "social_copy_seeds": result.get("social_copy_seeds", []),
            "image_prompt": result.get("image_prompt", ""),
            "generated_image_url": result.get("generated_image_url")
        }
    }


if __name__ == "__main__":
    res = run_agent()
    output(res)
