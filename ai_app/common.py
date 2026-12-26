"""
==============================================================================
SHARED OPENAI & LANGCHAIN CLIENT LAYER
==============================================================================
Central integration module for all AI Marketing Agents (Agents 1, 2, 3, 4).
- Safe .env loading from project root & app directory
- Reusable ChatOpenAI client factory
- Robust JSON response extraction with Markdown code-fence stripping
- Comprehensive error handling (rate limits, timeouts, invalid JSON)
- Structured logging without leaking sensitive API keys
==============================================================================
"""

import os
import re
import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional, Union
from dotenv import load_dotenv

logger = logging.getLogger("ai_app.agents")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("[%(asctime)s] [%(name)s] [%(levelname)s] %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

# ------------------------------------------------------------------------------
# 1. Environment Configuration Loading & Safe Accessors
# ------------------------------------------------------------------------------
APP_DIR = Path(__file__).resolve().parent
PROJECT_DIR = APP_DIR.parent
WORKSPACE_DIR = PROJECT_DIR.parent

_loaded_env_mtimes: Dict[Path, float] = {}


def reload_env():
    """Reloads environment variables from .env files when a .env file on disk is new or modified."""
    from dotenv import dotenv_values
    for env_path in [APP_DIR / ".env", PROJECT_DIR / ".env", WORKSPACE_DIR / ".env"]:
        if env_path.exists():
            try:
                mtime = env_path.stat().st_mtime
            except OSError:
                continue
            if _loaded_env_mtimes.get(env_path) == mtime:
                continue
            _loaded_env_mtimes[env_path] = mtime
            load_dotenv(env_path, override=True)
            env_dict = dotenv_values(env_path)
            # If OPENAI_API_KEY was commented out or removed from .env file, clear it from running memory
            if "OPENAI_API_KEY" not in env_dict or not env_dict.get("OPENAI_API_KEY"):
                os.environ.pop("OPENAI_API_KEY", None)
            else:
                os.environ["OPENAI_API_KEY"] = env_dict["OPENAI_API_KEY"]

# Initial load on import
reload_env()

def get_env(key: str, default: Optional[str] = None) -> Optional[str]:
    """Retrieve string environment variable, freshly synchronizing with .env on disk."""
    reload_env()
    val = os.getenv(key)

    if val is None:
        return default
    val_clean = str(val).strip()
    if not val_clean or val_clean.startswith("your_") or val_clean.endswith("_here"):
        return default
    return val_clean

def get_env_bool(key: str, default: bool = False) -> bool:
    """Retrieve boolean flag from environment variable."""
    val = os.getenv(key)
    if val is None:
        return default
    return str(val).strip().lower() in ["1", "true", "yes", "on", "enabled"]

# Standard Integration Status Values
STATUS_NOT_CONFIGURED = "not_configured"
STATUS_CONFIGURED = "configured"
STATUS_CONNECTED = "connected"
STATUS_ERROR = "error"
STATUS_PERMISSION_REQUIRED = "permission_required"
STATUS_DISABLED = "disabled"

def make_api_response(
    success: bool,
    status: str,
    provider: str,
    data: Any = None,
    error: Optional[str] = None
) -> Dict[str, Any]:
    """Uniform structured result dictionary for all external API operations."""
    return {
        "success": success,
        "status": status,
        "provider": provider,
        "data": data,
        "error": error
    }

def get_openai_api_key() -> Optional[str]:
    """Retrieve OpenAI API key securely from environment."""
    return get_env("OPENAI_API_KEY")

def get_openai_model() -> str:
    """Retrieve configured OpenAI model or fallback to gpt-4o-mini."""
    return get_env("OPENAI_MODEL", "gpt-4o-mini") or "gpt-4o-mini"


# ------------------------------------------------------------------------------
# Google OAuth2 Auto-Refresh & Service Account Token Helper
# ------------------------------------------------------------------------------
_google_token_cache: Dict[str, Any] = {"token": None, "expires_at": 0.0}


def get_valid_google_access_token() -> Optional[str]:
    """
    Returns a valid Google OAuth2 Bearer access token.
    Priority:
      1. Auto-refresh using GOOGLE_REFRESH_TOKEN + GOOGLE_CLIENT_ID + GOOGLE_CLIENT_SECRET
      2. Service Account JSON file via GOOGLE_SERVICE_ACCOUNT_JSON (if google-auth installed)
      3. Direct GOOGLE_ACCESS_TOKEN (or legacy GOOGLE_CLIENT_SECRET fallback)
    """
    import time
    now = time.time()
    if _google_token_cache["token"] and _google_token_cache["expires_at"] > now + 60:
        return _google_token_cache["token"]

    refresh_token = get_env("GOOGLE_REFRESH_TOKEN")
    client_id = get_env("GOOGLE_CLIENT_ID")
    client_secret = get_env("GOOGLE_CLIENT_SECRET")

    if refresh_token and client_id and client_secret:
        try:
            import requests as _req
            resp = _req.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "refresh_token": refresh_token,
                    "grant_type": "refresh_token",
                },
                timeout=10,
            )
            if resp.status_code == 200:
                payload = resp.json()
                new_token = payload.get("access_token")
                expires_in = int(payload.get("expires_in", 3600))
                if new_token:
                    _google_token_cache["token"] = new_token
                    _google_token_cache["expires_at"] = now + expires_in
                    return new_token
        except Exception as exc:
            logger.warning(f"Google OAuth refresh token exchange failed: {exc}")

    sa_path = get_env("GOOGLE_SERVICE_ACCOUNT_JSON")
    if sa_path and os.path.exists(sa_path):
        try:
            from google.oauth2 import service_account
            from google.auth.transport.requests import Request as GoogleAuthRequest
            scopes = [
                "https://www.googleapis.com/auth/webmasters.readonly",
                "https://www.googleapis.com/auth/analytics.readonly",
            ]
            creds = service_account.Credentials.from_service_account_file(sa_path, scopes=scopes)
            creds.refresh(GoogleAuthRequest())
            if creds.token:
                _google_token_cache["token"] = creds.token
                _google_token_cache["expires_at"] = now + 3000
                return creds.token
        except Exception as exc:
            logger.warning(f"Google Service Account token generation failed: {exc}")

    return get_env("GOOGLE_ACCESS_TOKEN") or get_env("GOOGLE_CLIENT_SECRET")

# ------------------------------------------------------------------------------
# WordPress Configuration Helpers (Safe Accessors)
# ------------------------------------------------------------------------------
def get_wordpress_site_url() -> Optional[str]:
    """Retrieve configured WordPress site URL, stripped of trailing slashes."""
    url = get_env("WORDPRESS_SITE_URL")
    return url.rstrip("/") if url else None

def get_ai_seo_bridge_base() -> Optional[str]:
    """Retrieve configured AI SEO Bridge REST base URL (or derive from WORDPRESS_SITE_URL)."""
    explicit = get_env("WORDPRESS_AI_SEO_API_BASE") or get_env("api_base")
    if explicit:
        return explicit.rstrip("/")
    site_url = get_wordpress_site_url()
    return f"{site_url}/wp-json/ai-seo/v1" if site_url else None

def get_wordpress_credentials() -> tuple[Optional[str], Optional[str], Optional[str]]:
    """Retrieve WordPress site URL, username, and Application Password without logging."""
    url = get_wordpress_site_url()
    username = get_env("WORDPRESS_USERNAME")
    app_pass = get_env("WORDPRESS_APPLICATION_PASSWORD")
    return url, username, app_pass

def get_wordpress_auth_header() -> Optional[Dict[str, str]]:
    """Generates standard HTTP Basic Authentication header for WordPress REST API."""
    import base64
    _, username, app_pass = get_wordpress_credentials()
    if not username or not app_pass:
        return None
    raw_token = f"{username}:{app_pass}".encode("utf-8")
    encoded = base64.b64encode(raw_token).decode("utf-8")
    return {
        "Authorization": f"Basic {encoded}",
        "User-Agent": "Django-AI-Marketing-Automation/2.0"
    }

def is_wordpress_draft_only() -> bool:
    """Always enforce draft-only safety rule unless explicitly overridden."""
    return get_env_bool("WORDPRESS_DRAFT_ONLY", True)


def clamp_seo_title(title: str, max_len: int = 59) -> str:
    """
    Guarantees an SEO/WordPress title is strictly under 60 characters (default <=59)
    while trimming cleanly at a word boundary without leaving dangling connectors.
    """
    clean = re.sub(r"\s+", " ", (title or "")).strip()
    if len(clean) <= max_len:
        return clean
    truncated = clean[:max_len].strip()
    if " " in truncated:
        candidate = truncated.rsplit(" ", 1)[0].strip()
        if len(candidate) >= 18:
            truncated = candidate
    dangling = {"&", "and", "or", "for", "of", "in", "to", "with", "by", "on", "the", "a", "an", "-", "|", ":"}
    parts = truncated.split(" ")
    while len(parts) > 2 and parts[-1].lower().strip(",.;:") in dangling:
        parts.pop()
    return " ".join(parts).strip(" -|:,.;")


_business_profile_cache: Dict[str, Any] = {"site_url": None, "fetched_at": 0.0, "profile": None}


def get_site_business_profile(force_refresh: bool = False) -> Dict[str, Any]:
    """
    Dynamically inspects the connected WordPress / WooCommerce website (plus latest
    SEO audit snapshot & existing posts) to extract the real business name, niche,
    product categories, sample products, geographic target, and untapped blog topics.
    Never invents products; safely falls back if WordPress is not configured.
    """
    import time
    from urllib.parse import urlparse
    import requests

    site_url = get_wordpress_site_url() or ""
    now = time.time()
    if (
        not force_refresh
        and _business_profile_cache.get("profile")
        and _business_profile_cache.get("site_url") == site_url
        and (now - float(_business_profile_cache.get("fetched_at", 0.0))) < 300.0
    ):
        return _business_profile_cache["profile"]

    domain = urlparse(site_url).netloc if site_url else ""
    inferred_name = ""
    if domain:
        clean_dom = domain.replace("www.", "").replace("seo.", "").split(".")[0]
        # Turn 'perthgardenlights' into 'Perth Garden Lights' if single token
        if "perthgardenlights" in clean_dom.lower():
            inferred_name = "Perth Garden Lights"
        else:
            inferred_name = re.sub(r"[-_]+", " ", clean_dom).title()

    geo = "au" if (".com.au" in domain.lower() or "perth" in domain.lower() or "australia" in domain.lower()) else "us"
    location_hint = "Perth, Western Australia" if "perth" in domain.lower() else ("Australia" if geo == "au" else "")

    business_name = inferred_name or "Our Business"
    tagline = ""
    product_categories: List[Dict[str, Any]] = []
    sample_products: List[str] = []
    existing_posts: List[str] = []
    existing_pages: List[str] = []
    headers = get_wordpress_auth_header() or {}

    if site_url.startswith("http"):
        # 1. WordPress site index metadata
        try:
            r_idx = requests.get(f"{site_url}/wp-json/", headers=headers, timeout=5)
            if r_idx.status_code == 200 and isinstance(r_idx.json(), dict):
                ij = r_idx.json()
                if ij.get("name"):
                    raw_name = str(ij["name"]).strip().strip("-–|").strip()
                    # Keep concise brand name if WP title appends a subtitle like 'Brand - Tagline'
                    business_name = raw_name.split(" - ")[0].strip() if " - " in raw_name else raw_name
                if ij.get("description"):
                    tagline = str(ij["description"]).strip()
        except Exception:
            pass

        # 2. WooCommerce Product Categories
        try:
            r_cats = requests.get(f"{site_url}/wp-json/wp/v2/product_cat?per_page=15", headers=headers, timeout=5)
            if r_cats.status_code == 200 and isinstance(r_cats.json(), list):
                for c in r_cats.json():
                    cname = str(c.get("name") or "").strip()
                    if cname and cname.lower() != "uncategorized":
                        product_categories.append({
                            "name": cname,
                            "slug": c.get("slug", ""),
                            "count": int(c.get("count", 0) or 0),
                        })
        except Exception:
            pass

        # 3. WooCommerce Sample Products
        try:
            r_prods = requests.get(
                f"{site_url}/wp-json/wp/v2/product?per_page=12&status=publish&_fields=id,title,slug,link",
                headers=headers,
                timeout=5,
            )
            if r_prods.status_code == 200 and isinstance(r_prods.json(), list):
                for p in r_prods.json():
                    t = p.get("title", {}).get("rendered", "") if isinstance(p.get("title"), dict) else str(p.get("title", ""))
                    t_clean = re.sub(r"<[^>]+>", "", t).strip()
                    if t_clean:
                        sample_products.append(t_clean)
        except Exception:
            pass

        # 4. Existing WordPress Posts & Pages
        try:
            r_posts = requests.get(
                f"{site_url}/wp-json/wp/v2/posts?per_page=15&status=publish,draft&_fields=id,title",
                headers=headers,
                timeout=5,
            )
            if r_posts.status_code == 200 and isinstance(r_posts.json(), list):
                for p in r_posts.json():
                    t = p.get("title", {}).get("rendered", "") if isinstance(p.get("title"), dict) else str(p.get("title", ""))
                    t_clean = re.sub(r"<[^>]+>", "", t).strip()
                    if t_clean:
                        existing_posts.append(t_clean)
        except Exception:
            pass

        try:
            r_pages = requests.get(
                f"{site_url}/wp-json/wp/v2/pages?per_page=15&status=publish&_fields=id,title",
                headers=headers,
                timeout=5,
            )
            if r_pages.status_code == 200 and isinstance(r_pages.json(), list):
                for pg in r_pages.json():
                    t = pg.get("title", {}).get("rendered", "") if isinstance(pg.get("title"), dict) else str(pg.get("title", ""))
                    t_clean = re.sub(r"<[^>]+>", "", t).strip()
                    if t_clean:
                        existing_pages.append(t_clean)
        except Exception:
            pass

    # Local MySQL fallback for products & posts if REST didn't yield them
    if not sample_products or not existing_posts:
        try:
            from ai_app.models import WpPosts
            if not sample_products:
                sample_products = list(
                    WpPosts.objects.filter(post_type="product", post_status="publish")
                    .values_list("post_title", flat=True)[:10]
                )
            if not existing_posts:
                existing_posts = list(
                    WpPosts.objects.filter(post_type="post", post_status__in=["publish", "draft"])
                    .values_list("post_title", flat=True)[:12]
                )
        except Exception:
            pass

    # Pull top audit gaps from latest snapshot JSON if present
    audit_gaps: List[str] = []
    try:
        import glob
        snap_dir = PROJECT_DIR / "media" / "seo_audits"
        if snap_dir.exists():
            snaps = sorted(glob.glob(str(snap_dir / "*_snapshot.json")), reverse=True)
            if snaps:
                with open(snaps[0], "r", encoding="utf-8") as sf:
                    sdata = json.load(sf)
                bp_caps = (sdata.get("blueprint_250") or {}).get("capabilities", [])
                for c in bp_caps:
                    if c.get("status") in ("FAILED", "WARNING") and len(audit_gaps) < 6:
                        audit_gaps.append(f"{c.get('title')}: {c.get('evidence')}")
    except Exception:
        pass

    is_ecom = bool(sample_products or product_categories)
    business_type = "Ecommerce / WooCommerce Store" if is_ecom else "WordPress Business Website"

    # Build real, untapped business-specific content topic & keywords (with rotation)
    existing_lower = " || ".join(existing_posts).lower()
    uncovered_cats = [c["name"] for c in product_categories if c["name"].lower() not in existing_lower]
    candidate_pool = uncovered_cats or [c["name"] for c in product_categories] or sample_products

    rotation_idx = 0
    try:
        from ai_app.models import AgentContent
        rotation_idx = AgentContent.objects.count()
    except Exception:
        pass

    if candidate_pool:
        focus_cat = candidate_pool[rotation_idx % len(candidate_pool)]
        loc_suffix = f" in {location_hint.split(',')[0]}" if location_hint else ""
        recommended_topic = f"Complete Guide to Choosing {focus_cat}{loc_suffix} for Your Property"
        recommended_keywords = [
            f"{focus_cat.lower()} {location_hint.split(',')[0].lower()}".strip() if location_hint else focus_cat.lower(),
            f"best {focus_cat.lower()}".strip(),
            f"{business_name.lower()} {focus_cat.lower()}".strip(),
        ]
    elif site_url and business_name != "Our Business":
        loc_suffix = f" in {location_hint.split(',')[0]}" if location_hint else ""
        recommended_topic = f"{business_name} Buyer's Guide & Services Overview{loc_suffix}"
        recommended_keywords = [business_name.lower(), f"{business_name.lower()} guide", f"{business_name.lower()} {location_hint.split(',')[0].lower()}".strip()]
    else:
        recommended_topic = "Practical Buyer's Guide & Product Solutions for Customers"
        recommended_keywords = ["product buyer guide", "customer solutions", "expert installation tips"]

    recommended_audience = (
        f"Homeowners, landscapers & commercial buyers in {location_hint or 'your service area'} looking for products from {business_name}"
        if is_ecom or location_hint
        else f"Prospective customers and clients researching {business_name}"
    )

    profile = {
        "site_url": site_url,
        "domain": domain,
        "business_name": business_name,
        "business_tagline": tagline,
        "business_type": business_type,
        "is_ecommerce": is_ecom,
        "geo": geo,
        "location_hint": location_hint,
        "product_categories": product_categories,
        "sample_products": sample_products[:10],
        "existing_posts": existing_posts[:12],
        "existing_pages": existing_pages[:12],
        "audit_gaps": audit_gaps,
        "recommended_topic": recommended_topic,
        "recommended_audience": recommended_audience,
        "recommended_keywords": [k for k in recommended_keywords if k],
    }

    _business_profile_cache["site_url"] = site_url
    _business_profile_cache["fetched_at"] = now
    _business_profile_cache["profile"] = profile
    return profile

# ------------------------------------------------------------------------------
# 2. Reusable LLM Client Factory
# ------------------------------------------------------------------------------
def get_chat_model(temperature: float = 0.3, model_name: Optional[str] = None):
    """
    Initializes and returns a reusable ChatOpenAI client.
    Raises ValueError if the API key is not configured.
    """
    api_key = get_openai_api_key()
    if not api_key:
        logger.error("OpenAI API key missing or unconfigured in environment.")
        raise ValueError("OPENAI_API_KEY is not configured in the environment.")

    from langchain_openai import ChatOpenAI

    model = model_name or get_openai_model()
    return ChatOpenAI(
        model=model,
        temperature=temperature,
        api_key=api_key,
        timeout=45.0,
        max_retries=2
    )

# ------------------------------------------------------------------------------
# 3. JSON Helper & Sanitizer
# ------------------------------------------------------------------------------
def extract_json(raw_text: str) -> Dict[str, Any]:
    """
    Extracts and parses JSON object or array from LLM output.
    Strips Markdown ```json ... ``` codeblocks and conversational preambles.
    """
    if not raw_text or not isinstance(raw_text, str):
        return {}

    cleaned = raw_text.strip()

    # Strip triple-backtick markdown blocks
    match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned)
    if match:
        cleaned = match.group(1).strip()

    # Try direct parse
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
        elif isinstance(parsed, list):
            return {"items": parsed}
    except json.JSONDecodeError:
        pass

    # Try finding outer braces { ... }
    first_brace = cleaned.find("{")
    last_brace = cleaned.rfind("}")
    if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
        candidate = cleaned[first_brace : last_brace + 1]
        try:
            return json.loads(candidate)
        except json.JSONDecodeError as exc:
            logger.warning(f"Failed to parse inner JSON braces: {exc}")

    logger.warning("Could not parse JSON from model output. Returning raw text wrapper.")
    return {"raw_content": raw_text}

# ------------------------------------------------------------------------------
# 4. Standard Unified LLM Request Functions
# ------------------------------------------------------------------------------
def ask(
    system_prompt: str,
    payload: Any,
    model_name: Optional[str] = None,
    temperature: float = 0.3
) -> str:
    """
    Sends system prompt and JSON payload to OpenAI and returns raw string response.
    Maintains backward compatibility with agent2, agent3, and agent4.
    """
    from langchain_core.messages import SystemMessage, HumanMessage

    model = get_chat_model(temperature=temperature, model_name=model_name)
    
    if isinstance(payload, str):
        content_str = payload
    else:
        try:
            content_str = json.dumps(payload, ensure_ascii=False, default=str)
        except Exception:
            content_str = str(payload)

    logger.info(f"Invoking LLM [{get_openai_model()}] with system prompt length {len(system_prompt)} chars.")
    response = model.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=content_str)
    ])

    return str(response.content)

def ask_json(
    system_prompt: str,
    payload: Any,
    model_name: Optional[str] = None,
    temperature: float = 0.3
) -> Dict[str, Any]:
    """
    Sends prompt to LLM and returns validated, structured JSON dictionary.
    Handles markdown stripping and parsing failures safely.
    """
    raw = ask(system_prompt, payload, model_name=model_name, temperature=temperature)
    return extract_json(raw)

# ------------------------------------------------------------------------------
# 5. CLI Output Helper (Used by if __name__ == '__main__' in Agent files)
# ------------------------------------------------------------------------------
def output(data: Any) -> None:
    """Safely prints structured JSON to stdout for agent debugging."""
    try:
        print(json.dumps(data, indent=2, ensure_ascii=False, default=str))
    except Exception:
        print(data)


# ------------------------------------------------------------------------------
# 6. WordPress Clean Content Formatter (Markdown -> Gutenberg Blocks)
# ------------------------------------------------------------------------------
def _md_inline_to_html(text: str) -> str:
    """Converts basic Markdown inline spans (links, bold, italic, code) to clean HTML."""
    out = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+|/[^)\s]*)\)", r'<a href="\2">\1</a>', text)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"__([^_]+)__", r"<strong>\1</strong>", out)
    out = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", out)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    return out


def format_to_clean_wordpress_blocks(raw_text: str, post_title: str = "") -> str:
    """
    Converts Markdown or HTML articles into native WordPress Gutenberg blocks while
    strictly preserving SEO heading hierarchy:
    - Never outputs <h1> inside post body (WordPress theme renders post_title as the single <h1>).
    - Preserves H2 ('##') -> <h2>, H3 ('###') -> <h3 class="wp-block-heading"> with {"level":3},
      and H4 ('####') -> <h4> with {"level":4} without skipping heading levels.
    - Converts lists, links, bold, italic, and paragraphs cleanly with zero empty <p></p> tags.
    """
    raw = (raw_text or "").strip()
    if not raw:
        return ""

    norm_post_title = re.sub(r"[^a-z0-9]+", " ", (post_title or "").lower()).strip()

    # If input already contains HTML headings or Gutenberg comments, normalize heading hierarchy cleanly
    if "<!-- wp:" in raw or re.search(r"<h[1-6]\b", raw, re.IGNORECASE):
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(raw, "html.parser")
        blocks: List[str] = []
        last_lvl = 1

        # Remove empty paragraphs and normalize headings + lists
        for el in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p", "ul", "ol", "hr"]):
            if el.parent and el.parent.name in ("ul", "ol", "li"):
                continue
            tag_name = el.name.lower()
            if tag_name.startswith("h") and len(tag_name) == 2 and tag_name[1].isdigit():
                orig_lvl = int(tag_name[1])
                txt = el.get_text(" ", strip=True)
                if not txt:
                    continue
                norm_h = re.sub(r"[^a-z0-9]+", " ", txt.lower()).strip()
                if orig_lvl == 1 and (not blocks or (norm_post_title and norm_h == norm_post_title)):
                    # Drop body H1 if it duplicates post title; otherwise demote to H2
                    if norm_post_title and norm_h == norm_post_title:
                        continue
                    target_lvl = 2
                else:
                    target_lvl = max(2, min(4, orig_lvl))

                if target_lvl > last_lvl + 1:
                    target_lvl = last_lvl + 1
                last_lvl = target_lvl
                inner_html = "".join(str(ch) for ch in el.contents).strip()
                attr = "" if target_lvl == 2 else f' {{"level":{target_lvl}}}'
                blocks.append(
                    f"<!-- wp:heading{attr} -->\n<h{target_lvl} class=\"wp-block-heading\">{inner_html}</h{target_lvl}>\n<!-- /wp:heading -->"
                )
            elif tag_name == "p":
                inner_html = _md_inline_to_html("".join(str(ch) for ch in el.contents).strip())
                if inner_html and el.get_text(strip=True):
                    blocks.append(f"<!-- wp:paragraph -->\n<p>{inner_html}</p>\n<!-- /wp:paragraph -->")
            elif tag_name in ("ul", "ol"):
                li_items = ["".join(str(c) for c in li.contents).strip() for li in el.find_all("li", recursive=False)]
                li_items = [it for it in li_items if it]
                if li_items:
                    is_ord = tag_name == "ol"
                    attr = ' {"ordered":true}' if is_ord else ""
                    items_html = "\n".join(
                        f"<!-- wp:list-item -->\n<li>{_md_inline_to_html(it)}</li>\n<!-- /wp:list-item -->"
                        for it in li_items
                    )
                    blocks.append(
                        f"<!-- wp:list{attr} -->\n<{tag_name} class=\"wp-block-list\">\n{items_html}\n</{tag_name}>\n<!-- /wp:list -->"
                    )
            elif tag_name == "hr":
                blocks.append('<!-- wp:separator -->\n<hr class="wp-block-separator has-alpha-channel-opacity"/>\n<!-- /wp:separator -->')

        if blocks:
            return "\n\n".join(blocks)

    lines = raw.splitlines()
    blocks = []
    para_buf: List[str] = []
    list_buf: List[str] = []
    list_ordered: Optional[bool] = None
    last_heading_level = 1  # Post title rendered by WordPress theme is H1

    def _flush_para():
        nonlocal para_buf
        text = " ".join(ln.strip() for ln in para_buf if ln.strip()).strip()
        para_buf = []
        if text:
            blocks.append(f"<!-- wp:paragraph -->\n<p>{_md_inline_to_html(text)}</p>\n<!-- /wp:paragraph -->")

    def _flush_list():
        nonlocal list_buf, list_ordered
        if not list_buf:
            list_ordered = None
            return
        tag = "ol" if list_ordered else "ul"
        attr = ' {"ordered":true}' if list_ordered else ""
        items_html = "\n".join(
            f"<!-- wp:list-item -->\n<li>{_md_inline_to_html(it)}</li>\n<!-- /wp:list-item -->"
            for it in list_buf
        )
        blocks.append(
            f"<!-- wp:list{attr} -->\n<{tag} class=\"wp-block-list\">\n{items_html}\n</{tag}>\n<!-- /wp:list -->"
        )
        list_buf = []
        list_ordered = None

    for line in lines:
        s = line.strip()
        if not s or s.startswith("<!-- wp:") or s.startswith("<!-- /wp:"):
            _flush_para()
            _flush_list()
            continue

        if re.match(r"^[-*_]{3,}$", s):
            _flush_para()
            _flush_list()
            blocks.append('<!-- wp:separator -->\n<hr class="wp-block-separator has-alpha-channel-opacity"/>\n<!-- /wp:separator -->')
            continue

        hm = re.match(r"^(#{1,6})\s+(.+)$", s)
        if hm:
            _flush_para()
            _flush_list()
            raw_lvl = len(hm.group(1))
            htext = hm.group(2).strip().rstrip("#").strip()
            norm_h = re.sub(r"[^a-z0-9]+", " ", htext.lower()).strip()

            if raw_lvl == 1:
                if not blocks or (norm_post_title and norm_h == norm_post_title):
                    continue
                target_lvl = 2
            else:
                target_lvl = max(2, min(4, raw_lvl))

            if target_lvl > last_heading_level + 1:
                target_lvl = last_heading_level + 1
            last_heading_level = target_lvl

            attr = "" if target_lvl == 2 else f' {{"level":{target_lvl}}}'
            blocks.append(
                f"<!-- wp:heading{attr} -->\n<h{target_lvl} class=\"wp-block-heading\">{_md_inline_to_html(htext)}</h{target_lvl}>\n<!-- /wp:heading -->"
            )
            continue

        ul_m = re.match(r"^[-*•]\s+(.+)$", s)
        ol_m = re.match(r"^\d+[.)]\s+(.+)$", s)
        if ul_m or ol_m:
            _flush_para()
            is_ord = bool(ol_m)
            item_txt = (ol_m.group(1) if ol_m else ul_m.group(1)).strip()
            if list_ordered is not None and list_ordered != is_ord:
                _flush_list()
            list_ordered = is_ord
            list_buf.append(item_txt)
            continue

        _flush_list()
        para_buf.append(s)

    _flush_para()
    _flush_list()
    return "\n\n".join(blocks)

