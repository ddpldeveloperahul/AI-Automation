"""
================================================================================
POST-PUBLISHING SEO MONITORING SERVICE (Features A, B & C)
================================================================================
Implements strictly read-only, post-publishing SEO monitoring workflows:
  Feature A: 24-48 Hour Google Indexing Monitoring (Checkpoint A & Checkpoint B)
  Feature B: 7-Day SEO Performance Monitoring (GSC Search Analytics + GA4 Organic)
  Feature C: 30-Day SEO Performance Report (13-section executive payload)

Supports two clearly separated modes:
  - TEST MODE (SEO_MONITORING_MODE='test', SEO_MONITORING_TEST_IMMEDIATE=True):
    Immediately executes any/all workflows via dashboard buttons or authorized API
    without waiting 24h / 7d / 30d and WITHOUT altering production schedules.
  - PRODUCTION MODE (SEO_MONITORING_MODE='production'):
    Follows configured schedule thresholds strictly anchored to publication date.

Strict Accuracy & Safety Guarantees:
  - Monitors ONLY WordPress posts whose status is 'publish'.
  - Never assumes HTTP 200 means a URL is indexed in Google.
  - Never auto-submits URLs for indexing, auto-publishes, or modifies website SEO tags.
  - Validates that GOOGLE_SEARCH_CONSOLE_SITE_URL matches WORDPRESS_SITE_URL before querying GSC.
  - Never fabricates metrics or exposes API keys/tokens/passwords.
================================================================================
"""

import datetime
import logging
import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from django.conf import settings
from django.utils import timezone

from ai_app.common import (
    get_env,
    get_valid_google_access_token,
    get_wordpress_auth_header,
    get_wordpress_site_url,
)

logger = logging.getLogger("ai_app.seo_monitoring")

REQ_TIMEOUT = 10.0

# Separate runtime override storage so API mode toggle never edits code/settings on disk
_runtime_mode_override: Optional[str] = None


# ------------------------------------------------------------------------------
# 1. Configuration & Mode Management
# ------------------------------------------------------------------------------
def get_monitoring_config() -> Dict[str, Any]:
    """Returns active SEO monitoring configuration (Test vs Production)."""
    env_mode = getattr(settings, "SEO_MONITORING_MODE", None) or get_env("SEO_MONITORING_MODE", "test")
    mode = (_runtime_mode_override or str(env_mode or "test")).strip().lower()
    if mode not in ("test", "production"):
        mode = "test"

    test_immediate = bool(getattr(settings, "SEO_MONITORING_TEST_IMMEDIATE", True))
    hours_cfg = getattr(settings, "SEO_INDEXING_CHECK_HOURS", [24, 48])
    if not isinstance(hours_cfg, (list, tuple)) or len(hours_cfg) < 2:
        hours_cfg = [24, 48]

    return {
        "mode": mode,
        "test_immediate": test_immediate if mode == "test" else False,
        "indexing_check_hours": [int(hours_cfg[0]), int(hours_cfg[1])],
        "performance_check_days": int(getattr(settings, "SEO_PERFORMANCE_CHECK_DAYS", 7) or 7),
        "report_interval_days": int(getattr(settings, "SEO_REPORT_INTERVAL_DAYS", 30) or 30),
    }


def set_monitoring_mode(mode: str) -> Dict[str, Any]:
    """Safely switches runtime monitoring mode between 'test' and 'production'."""
    global _runtime_mode_override
    clean = (mode or "").strip().lower()
    if clean not in ("test", "production"):
        raise ValueError("Monitoring mode must be 'test' or 'production'.")
    _runtime_mode_override = clean
    return get_monitoring_config()


def _resolve_mode(mode_override: Optional[str] = None) -> str:
    if mode_override and str(mode_override).strip().lower() in ("test", "production"):
        return str(mode_override).strip().lower()
    return get_monitoring_config()["mode"]


# ------------------------------------------------------------------------------
# 2. Integration Verification (Without Exposing Secrets)
# ------------------------------------------------------------------------------
def _normalize_host(url_or_domain: str) -> str:
    raw = (url_or_domain or "").strip().lower()
    if raw.startswith("sc-domain:"):
        return raw.replace("sc-domain:", "", 1).strip("/")
    parsed = urlparse(raw if "://" in raw else f"https://{raw}")
    host = parsed.netloc.split(":")[0]
    return host[4:] if host.startswith("www.") else host


def _gsc_property_matches_site(gsc_site_url: str, wp_site_url: str) -> Tuple[bool, str]:
    """
    Ensures GOOGLE_SEARCH_CONSOLE_SITE_URL matches the active WordPress site domain.
    Prevents silently pulling metrics from an unrelated website property.
    """
    if not gsc_site_url:
        return False, "GOOGLE_SEARCH_CONSOLE_SITE_URL is not configured."
    if not wp_site_url:
        return False, "WORDPRESS_SITE_URL is not configured."
    gsc_host = _normalize_host(gsc_site_url)
    wp_host = _normalize_host(wp_site_url)
    if not gsc_host or not wp_host:
        return False, "Invalid GSC or WordPress URL format."
    if gsc_host == wp_host:
        return True, f"Verified property domain match ({wp_host})."
    return (
        False,
        f"Property mismatch: GOOGLE_SEARCH_CONSOLE_SITE_URL points to '{gsc_host}' "
        f"while active WordPress site is '{wp_host}'. Update GOOGLE_SEARCH_CONSOLE_SITE_URL.",
    )


def _classify_google_http_error(status_code: int, default_msg: str = "") -> str:
    if status_code == 401:
        return "Authentication Failed"
    if status_code == 403:
        return "Permission Denied"
    return f"API Error" if not default_msg else "API Error"


def verify_seo_monitoring_integrations(perform_live_probe: bool = True) -> Dict[str, Any]:
    """
    Verifies actual readiness of WordPress REST API, Google Search Console API,
    GA4 Data API, and PageSpeed Insights API without exposing secrets.
    """
    wp_site = get_wordpress_site_url() or ""
    wp_headers = get_wordpress_auth_header()
    gsc_site = get_env("GOOGLE_SEARCH_CONSOLE_SITE_URL") or ""
    ga4_prop = get_env("GA4_PROPERTY_ID") or ""
    pagespeed_key = get_env("GOOGLE_PAGESPEED_API_KEY") or ""
    google_token = get_valid_google_access_token()
    has_refresh = bool(
        get_env("GOOGLE_REFRESH_TOKEN") and get_env("GOOGLE_CLIENT_ID") and get_env("GOOGLE_CLIENT_SECRET")
    )
    has_sa = bool(get_env("GOOGLE_SERVICE_ACCOUNT_JSON"))

    # 1. WordPress REST API
    wp_info: Dict[str, Any] = {"provider": "WordPress REST API", "site_url": wp_site or None, "status": "Not Configured", "detail": ""}
    if not wp_site or not wp_headers:
        wp_info["detail"] = "WORDPRESS_SITE_URL, username, or application password not configured."
    elif perform_live_probe:
        try:
            r_wp = requests.get(f"{wp_site}/wp-json/wp/v2/users/me?context=edit", headers=wp_headers, timeout=8)
            if r_wp.status_code == 200:
                wp_info["status"] = "Connected"
                wp_info["detail"] = f"Authenticated WordPress REST API on {wp_site}"
            elif r_wp.status_code == 401:
                wp_info["status"] = "Authentication Failed"
                wp_info["detail"] = "WordPress REST returned HTTP 401."
            elif r_wp.status_code == 403:
                wp_info["status"] = "Permission Denied"
                wp_info["detail"] = "WordPress REST returned HTTP 403."
            else:
                wp_info["status"] = "API Error"
                wp_info["detail"] = f"WordPress REST returned HTTP {r_wp.status_code}."
        except requests.RequestException as exc:
            wp_info["status"] = "API Error"
            wp_info["detail"] = f"WordPress connection error: {str(exc)[:140]}"
    else:
        wp_info["status"] = "Connected"
        wp_info["detail"] = "WordPress credentials present (live probe skipped)."

    # 2. Google Search Console API + strict property match
    gsc_info: Dict[str, Any] = {
        "provider": "Google Search Console API",
        "configured_property": gsc_site or None,
        "property_matches_wordpress": False,
        "oauth_auto_refresh": has_refresh or has_sa,
        "status": "Not Configured",
        "detail": "",
    }
    prop_ok, prop_msg = _gsc_property_matches_site(gsc_site, wp_site)
    gsc_info["property_matches_wordpress"] = prop_ok

    if not gsc_site:
        gsc_info["status"] = "Not Configured"
        gsc_info["detail"] = "GOOGLE_SEARCH_CONSOLE_SITE_URL not configured."
    elif not prop_ok:
        gsc_info["status"] = "Permission Denied"
        gsc_info["detail"] = prop_msg
    elif not google_token:
        gsc_info["status"] = "Authentication Failed"
        gsc_info["detail"] = "No valid Google OAuth token or refresh credentials configured."
    elif perform_live_probe:
        try:
            enc = requests.utils.quote(gsc_site, safe="")
            r_gsc = requests.get(
                f"https://searchconsole.googleapis.com/webmasters/v3/sites/{enc}",
                headers={"Authorization": f"Bearer {google_token}"},
                timeout=8,
            )
            if r_gsc.status_code == 200:
                gsc_info["status"] = "Connected"
                gsc_info["detail"] = f"Connected to verified property {gsc_site}"
            elif r_gsc.status_code == 401:
                gsc_info["status"] = "Authentication Failed"
                gsc_info["detail"] = "GSC OAuth token expired or invalid (HTTP 401). Refresh token required."
            elif r_gsc.status_code == 403:
                gsc_info["status"] = "Permission Denied"
                gsc_info["detail"] = "GSC account lacks permission for this property (HTTP 403)."
            else:
                gsc_info["status"] = "API Error"
                gsc_info["detail"] = f"GSC API returned HTTP {r_gsc.status_code}."
        except requests.RequestException as exc:
            gsc_info["status"] = "API Error"
            gsc_info["detail"] = f"GSC request failed: {str(exc)[:140]}"
    else:
        gsc_info["status"] = "Connected"
        gsc_info["detail"] = "GSC property and token configured (live probe skipped)."

    # 3. GA4 Data API
    ga4_info: Dict[str, Any] = {
        "provider": "Google Analytics 4 Data API",
        "property_id": ga4_prop or None,
        "oauth_auto_refresh": has_refresh or has_sa,
        "status": "Not Configured",
        "detail": "",
    }
    if not ga4_prop:
        ga4_info["status"] = "Not Configured"
        ga4_info["detail"] = "GA4_PROPERTY_ID not configured."
    elif not google_token:
        ga4_info["status"] = "Authentication Failed"
        ga4_info["detail"] = "No valid Google OAuth token configured for GA4."
    elif perform_live_probe:
        try:
            r_ga = requests.post(
                f"https://analyticsdata.googleapis.com/v1beta/properties/{ga4_prop}:runReport",
                headers={"Authorization": f"Bearer {google_token}", "Content-Type": "application/json"},
                json={"dateRanges": [{"startDate": "7daysAgo", "endDate": "yesterday"}], "metrics": [{"name": "sessions"}]},
                timeout=8,
            )
            if r_ga.status_code == 200:
                rows = (r_ga.json() or {}).get("rows", [])
                ga4_info["status"] = "Connected" if rows else "No Data Available"
                ga4_info["detail"] = f"GA4 Property {ga4_prop} accessible."
            elif r_ga.status_code == 401:
                ga4_info["status"] = "Authentication Failed"
                ga4_info["detail"] = "GA4 OAuth token expired or invalid (HTTP 401)."
            elif r_ga.status_code == 403:
                ga4_info["status"] = "Permission Denied"
                ga4_info["detail"] = "GA4 Property permission denied (HTTP 403)."
            else:
                ga4_info["status"] = "API Error"
                ga4_info["detail"] = f"GA4 API returned HTTP {r_ga.status_code}."
        except requests.RequestException as exc:
            ga4_info["status"] = "API Error"
            ga4_info["detail"] = f"GA4 request failed: {str(exc)[:140]}"
    else:
        ga4_info["status"] = "Connected"
        ga4_info["detail"] = "GA4 property and token configured (live probe skipped)."

    # 4. PageSpeed Insights API
    ps_info: Dict[str, Any] = {
        "provider": "PageSpeed Insights API",
        "status": "Not Configured",
        "detail": "",
    }
    if not pagespeed_key:
        ps_info["status"] = "Not Configured"
        ps_info["detail"] = "GOOGLE_PAGESPEED_API_KEY is not configured."
    elif perform_live_probe and wp_site:
        try:
            r_ps = requests.get(
                "https://www.googleapis.com/pagespeedonline/v5/runPagespeed",
                params={"url": wp_site, "key": pagespeed_key, "strategy": "mobile", "category": "performance"},
                timeout=10,
            )
            if r_ps.status_code == 200:
                ps_info["status"] = "Connected"
                ps_info["detail"] = "PageSpeed Insights API responded successfully."
            elif r_ps.status_code in (400, 401, 403):
                ps_info["status"] = "Authentication Failed"
                ps_info["detail"] = f"PageSpeed key rejected (HTTP {r_ps.status_code})."
            else:
                ps_info["status"] = "API Error"
                ps_info["detail"] = f"PageSpeed API returned HTTP {r_ps.status_code}."
        except requests.RequestException as exc:
            ps_info["status"] = "API Error"
            ps_info["detail"] = f"PageSpeed request failed: {str(exc)[:140]}"
    else:
        ps_info["status"] = "Connected"
        ps_info["detail"] = "PageSpeed API key present."

    return {
        "wordpress": wp_info,
        "google_search_console": gsc_info,
        "google_analytics_4": ga4_info,
        "pagespeed_insights": ps_info,
    }


# ------------------------------------------------------------------------------
# 3. Published WordPress Post Detection & Eligibility Sync (Strict publish-only)
# ------------------------------------------------------------------------------
def _parse_wp_datetime(raw_dt: str) -> datetime.datetime:
    """Parses ISO WordPress date string safely to timezone-aware UTC datetime."""
    if raw_dt:
        try:
            clean = str(raw_dt).replace("Z", "+00:00")
            dt = datetime.datetime.fromisoformat(clean)
            if timezone.is_naive(dt):
                dt = timezone.make_aware(dt, datetime.timezone.utc)
            return dt
        except Exception:
            pass
    return timezone.now()


def _upsert_monitor_record(
    site_url: str,
    wp_post_id: int,
    title: str,
    url: str,
    published_at: datetime.datetime,
    cfg: Dict[str, Any],
):
    from ai_app.models import PostPublishMonitorRecord

    hours = cfg["indexing_check_hours"]
    sched_24 = published_at + datetime.timedelta(hours=hours[0])
    sched_48 = published_at + datetime.timedelta(hours=hours[1])
    sched_7d = published_at + datetime.timedelta(days=cfg["performance_check_days"])
    sched_30d = published_at + datetime.timedelta(days=cfg["report_interval_days"])

    rec, created = PostPublishMonitorRecord.objects.get_or_create(
        site_url=site_url,
        wp_post_id=wp_post_id,
        defaults={
            "post_title": title[:500],
            "published_url": url[:500],
            "post_status": "publish",
            "published_at": published_at,
            "scheduled_24h_at": sched_24,
            "scheduled_48h_at": sched_48,
            "scheduled_7d_at": sched_7d,
            "scheduled_30d_at": sched_30d,
        },
    )
    if not created:
        changed_fields = []
        if rec.post_title != title[:500]:
            rec.post_title = title[:500]
            changed_fields.append("post_title")
        if rec.published_url != url[:500]:
            rec.published_url = url[:500]
            changed_fields.append("published_url")
        if not rec.published_at and published_at:
            rec.published_at = published_at
            rec.scheduled_24h_at = sched_24
            rec.scheduled_48h_at = sched_48
            rec.scheduled_7d_at = sched_7d
            rec.scheduled_30d_at = sched_30d
            changed_fields.extend(
                ["published_at", "scheduled_24h_at", "scheduled_48h_at", "scheduled_7d_at", "scheduled_30d_at"]
            )
        if changed_fields:
            rec.save(update_fields=changed_fields + ["updated_at"])
    return rec


def sync_published_wordpress_posts(
    limit: int = 20,
    post_ids: Optional[List[int]] = None,
) -> Dict[str, Any]:
    """
    Detects ONLY WordPress posts with actual status == 'publish'.
    Excludes drafts, pending, private, and scheduled-but-unpublished posts.
    Reports exact WordPress REST connection errors if the remote call fails.
    """
    from ai_app.models import PostPublishMonitorRecord, WpPosts

    cfg = get_monitoring_config()
    if post_ids:
        post_ids = [int(x) for x in post_ids]
    site_url = get_wordpress_site_url() or ""
    headers = get_wordpress_auth_header()

    if not site_url:
        return {
            "success": False,
            "status": "Not Configured",
            "error": "WORDPRESS_SITE_URL is not configured.",
            "monitors": [],
        }

    records: List[PostPublishMonitorRecord] = []
    excluded_non_publish = 0

    if headers:
        endpoint = f"{site_url}/wp-json/wp/v2/posts"
        params = {
            "status": "publish",
            "per_page": min(int(limit), 50),
            "orderby": "date",
            "order": "desc",
            "_fields": "id,date,date_gmt,status,link,title",
        }
        try:
            resp = requests.get(endpoint, headers=headers, params=params, timeout=REQ_TIMEOUT)
            if resp.status_code == 200 and isinstance(resp.json(), list):
                for p in resp.json():
                    # Strict guardrail: monitor only status == 'publish'
                    if str(p.get("status", "")).lower() != "publish":
                        excluded_non_publish += 1
                        continue
                    pid = int(p.get("id"))
                    if post_ids and pid not in post_ids:
                        continue
                    raw_title = (p.get("title") or {}).get("rendered", "") if isinstance(p.get("title"), dict) else str(p.get("title", ""))
                    clean_title = re.sub(r"<[^>]+>", "", raw_title).strip() or f"Post #{pid}"
                    pub_url = str(p.get("link") or "").strip()
                    if not pub_url.startswith("http"):
                        continue
                    pub_dt = _parse_wp_datetime(p.get("date_gmt") or p.get("date") or "")
                    rec = _upsert_monitor_record(site_url, pid, clean_title, pub_url, pub_dt, cfg)
                    records.append(rec)

                # Remove any stale records whose post is no longer published if post_ids not filtering
                return {
                    "success": True,
                    "status": "Connected",
                    "source": "wordpress_rest_api",
                    "published_count": len(records),
                    "excluded_non_publish": excluded_non_publish,
                    "monitors": records,
                }
            err_msg = f"WordPress REST API returned HTTP {resp.status_code}: {resp.text[:200]}"
            return {
                "success": False,
                "status": "Authentication Failed" if resp.status_code == 401 else ("Permission Denied" if resp.status_code == 403 else "API Error"),
                "error": err_msg,
                "monitors": list(PostPublishMonitorRecord.objects.filter(site_url=site_url, post_status="publish")[:limit]),
            }
        except requests.RequestException as exc:
            return {
                "success": False,
                "status": "API Error",
                "error": f"WordPress REST connection failed: {exc}",
                "monitors": list(PostPublishMonitorRecord.objects.filter(site_url=site_url, post_status="publish")[:limit]),
            }

    # If REST auth headers aren't configured, inspect local MySQL publish-only posts safely
    try:
        qs = WpPosts.objects.filter(post_type="post", post_status="publish").order_by("-post_date")
        for wp in qs[:limit]:
            if post_ids and wp.id not in post_ids:
                continue
            slug = (wp.post_name or "").strip("/")
            pub_url = f"{site_url.rstrip('/')}/{slug}/" if slug else f"{site_url.rstrip('/')}/?p={wp.id}"
            pub_dt = wp.post_date_gmt or wp.post_date or timezone.now()
            if timezone.is_naive(pub_dt):
                pub_dt = timezone.make_aware(pub_dt, datetime.timezone.utc)
            rec = _upsert_monitor_record(site_url, int(wp.id), wp.post_title or f"Post #{wp.id}", pub_url, pub_dt, cfg)
            records.append(rec)
    except Exception as db_exc:
        return {
            "success": False,
            "status": "API Error",
            "error": f"WordPress credentials not configured and DB query failed: {db_exc}",
            "monitors": [],
        }

    return {
        "success": bool(records),
        "status": "Connected" if records else "No Data Available",
        "source": "local_mysql_publish_only",
        "published_count": len(records),
        "excluded_non_publish": excluded_non_publish,
        "monitors": records,
    }


# ------------------------------------------------------------------------------
# 4. Technical Page Probe + GSC URL Inspection (Feature A Helper)
# ------------------------------------------------------------------------------
def _inspect_live_url_technical(url: str, sitemap_urls: Optional[set] = None) -> Dict[str, Any]:
    """
    Strictly read-only live HTML & HTTP header probe for indexing eligibility.
    NOTE: HTTP 200 NEVER implies Google indexing.
    """
    tech: Dict[str, Any] = {
        "http_status_code": 0,
        "accessible": False,
        "canonical_url": "",
        "meta_robots": "",
        "x_robots_tag": "",
        "noindex": False,
        "in_sitemap": (url.rstrip("/") in sitemap_urls) if sitemap_urls is not None else None,
        "h1_count": 0,
        "title": "",
        "error": None,
    }
    try:
        r = requests.get(url, timeout=REQ_TIMEOUT, allow_redirects=True)
        tech["http_status_code"] = r.status_code
        tech["accessible"] = r.status_code == 200
        hdrs = {k.lower(): v for k, v in r.headers.items()}
        x_rob = hdrs.get("x-robots-tag", "")
        tech["x_robots_tag"] = x_rob

        if r.status_code == 200:
            soup = BeautifulSoup(r.text, "html.parser")
            can_el = soup.find("link", rel=lambda v: v and "canonical" in [x.lower() for x in (v if isinstance(v, list) else [v])])
            tech["canonical_url"] = can_el.get("href", "").strip() if can_el else ""
            rob_el = soup.find("meta", attrs={"name": re.compile("^robots$", re.I)})
            m_rob = rob_el.get("content", "").strip() if rob_el else ""
            tech["meta_robots"] = m_rob
            tech["h1_count"] = len(soup.find_all("h1"))
            t_el = soup.find("title")
            tech["title"] = t_el.get_text(strip=True) if t_el else ""
            tech["noindex"] = ("noindex" in m_rob.lower()) or ("noindex" in x_rob.lower())
    except requests.RequestException as exc:
        tech["error"] = str(exc)
    return tech


def _call_gsc_url_inspection(url: str, gsc_site: str, wp_site: str, token: Optional[str]) -> Dict[str, Any]:
    """
    Calls Google Search Console URL Inspection API (`urlInspection/index:inspect`).
    Returns one of the exact required indexing statuses without fabrication.
    """
    if not gsc_site:
        return {
            "indexing_status": "API Not Configured",
            "api_status": "Not Configured",
            "detail": "GOOGLE_SEARCH_CONSOLE_SITE_URL is missing.",
            "raw_inspection": {},
        }

    prop_ok, prop_msg = _gsc_property_matches_site(gsc_site, wp_site)
    if not prop_ok:
        return {
            "indexing_status": "Permission Denied",
            "api_status": "Permission Denied",
            "detail": prop_msg,
            "raw_inspection": {},
        }

    if not token:
        return {
            "indexing_status": "Authentication Failed",
            "api_status": "Authentication Failed",
            "detail": "Valid Google OAuth access token or refresh token is missing/expired.",
            "raw_inspection": {},
        }

    try:
        r = requests.post(
            "https://searchconsole.googleapis.com/v1/urlInspection/index:inspect",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json={"inspectionUrl": url, "siteUrl": gsc_site},
            timeout=12,
        )
        if r.status_code == 200:
            body = r.json() or {}
            idx_res = ((body.get("inspectionResult") or {}).get("indexStatusResult")) or {}
            verdict = str(idx_res.get("verdict") or "").upper()
            cov_state = str(idx_res.get("coverageState") or "")
            last_crawl = idx_res.get("lastCrawlTime")
            if verdict == "PASS":
                idx_status = "Indexed"
            elif verdict in ("FAIL", "NEUTRAL"):
                idx_status = "Not Indexed" if "not indexed" in cov_state.lower() or verdict == "FAIL" else "Indexing Unknown"
            else:
                idx_status = "Indexing Unknown"
            return {
                "indexing_status": idx_status,
                "api_status": "Connected",
                "detail": cov_state or f"Verdict: {verdict or 'UNKNOWN'}",
                "last_crawl_time": last_crawl,
                "raw_inspection": idx_res,
            }
        if r.status_code == 401:
            return {
                "indexing_status": "Authentication Failed",
                "api_status": "Authentication Failed",
                "detail": "Google Search Console URL Inspection API returned HTTP 401 (OAuth expired/invalid).",
                "raw_inspection": {},
            }
        if r.status_code == 403:
            return {
                "indexing_status": "Permission Denied",
                "api_status": "Permission Denied",
                "detail": "Google Search Console URL Inspection API returned HTTP 403 (insufficient property permission).",
                "raw_inspection": {},
            }
        return {
            "indexing_status": "API Error",
            "api_status": "API Error",
            "detail": f"GSC URL Inspection HTTP {r.status_code}: {r.text[:180]}",
            "raw_inspection": {},
        }
    except requests.RequestException as exc:
        return {
            "indexing_status": "API Error",
            "api_status": "API Error",
            "detail": f"GSC URL Inspection request failed: {exc}",
            "raw_inspection": {},
        }


# ------------------------------------------------------------------------------
# 5. Feature A — 24-48 Hour Indexing Monitoring
# ------------------------------------------------------------------------------
def run_indexing_monitoring(
    checkpoint: str = "24h",
    mode: Optional[str] = None,
    post_ids: Optional[List[int]] = None,
    limit: int = 10,
) -> Dict[str, Any]:
    """
    Runs Checkpoint A ('24h') or Checkpoint B ('48h') Google Indexing Monitoring.
    In test mode, runs immediately without waiting 24/48 hours and never modifies
    production schedule timestamps.
    """
    from ai_app.models import SeoMonitoringRunRecord
    from ai_app.seo_blueprint import discover_sitemap_urls

    cp = "48h" if str(checkpoint).lower().startswith("48") else "24h"
    cp_label = "Checkpoint B: 48-hour indexing check" if cp == "48h" else "Checkpoint A: 24-hour indexing check"
    mon_type = f"indexing_{cp}"
    active_mode = _resolve_mode(mode)
    is_test = active_mode == "test"
    now = timezone.now()

    sync_res = sync_published_wordpress_posts(limit=limit, post_ids=post_ids)
    monitors = sync_res.get("monitors", [])
    if not sync_res.get("success") and not monitors:
        return {
            "status": "error",
            "monitoring_type": mon_type,
            "checkpoint_label": cp_label,
            "execution_mode": active_mode,
            "executed_at": now.isoformat(),
            "error": sync_res.get("error", "No eligible published posts found."),
            "results": [],
        }

    site_url = get_wordpress_site_url() or ""
    gsc_site = get_env("GOOGLE_SEARCH_CONSOLE_SITE_URL") or ""
    token = get_valid_google_access_token()

    # Load sitemap inventory once per batch for accurate availability check
    sitemap_url_set: Optional[set] = None
    try:
        if site_url:
            sm = discover_sitemap_urls(site_url, max_urls=150)
            sitemap_url_set = {u["url"].rstrip("/") for u in sm.get("urls", []) if u.get("url")}
    except Exception:
        sitemap_url_set = None

    date_bucket = now.strftime("%Y-%m-%d")
    results: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []

    for mon in monitors:
        sched_dt = mon.scheduled_48h_at if cp == "48h" else mon.scheduled_24h_at
        if not is_test and sched_dt and now < sched_dt:
            skipped.append({
                "wp_post_id": mon.wp_post_id,
                "url": mon.published_url,
                "reason": f"Production checkpoint {cp} scheduled for {sched_dt.isoformat()}",
            })
            continue

        tech = _inspect_live_url_technical(mon.published_url, sitemap_urls=sitemap_url_set)
        gsc_insp = _call_gsc_url_inspection(mon.published_url, gsc_site, site_url, token)

        # IMPORTANT: HTTP 200 never means Indexed
        indexing_status = gsc_insp["indexing_status"]
        idem_key = (
            f"prod:{mon.wp_post_id}:{mon_type}"
            if active_mode == "production"
            else f"test:{mon.wp_post_id}:{mon_type}:{date_bucket}"
        )

        metrics_payload = {
            "http_status_code": tech["http_status_code"],
            "accessible": tech["accessible"],
            "canonical_url": tech["canonical_url"],
            "meta_robots": tech["meta_robots"],
            "x_robots_tag": tech["x_robots_tag"],
            "noindex": tech["noindex"],
            "in_sitemap": tech["in_sitemap"],
            "h1_count": tech["h1_count"],
            "gsc_coverage_state": gsc_insp.get("detail"),
            "gsc_last_crawl_time": gsc_insp.get("last_crawl_time"),
        }

        rec, _ = SeoMonitoringRunRecord.objects.update_or_create(
            idempotency_key=idem_key,
            defaults={
                "monitor": mon,
                "wp_post_id": mon.wp_post_id,
                "site_url": site_url,
                "target_url": mon.published_url,
                "monitoring_type": mon_type,
                "checkpoint_label": cp_label,
                "execution_mode": active_mode,
                "simulated_checkpoint": is_test,
                "actual_executed_at": now,
                "scheduled_for_at": sched_dt,
                "indexing_status": indexing_status,
                "api_provider": "google_search_console+live_http",
                "api_response_status": gsc_insp["api_status"],
                "metrics_json": metrics_payload,
                "report_payload": {
                    "technical": tech,
                    "gsc_inspection": gsc_insp.get("raw_inspection", {}),
                },
                "error_details": gsc_insp["detail"] if gsc_insp["api_status"] != "Connected" else (tech.get("error") or ""),
                "report_status": "completed" if gsc_insp["api_status"] == "Connected" else "partial",
            },
        )

        # Update observed timestamps only (NEVER touch scheduled_*_at in test mode)
        mon.last_indexing_status = indexing_status
        if cp == "48h":
            mon.last_48h_checked_at = now
            mon.save(update_fields=["last_indexing_status", "last_48h_checked_at", "updated_at"])
        else:
            mon.last_24h_checked_at = now
            mon.save(update_fields=["last_indexing_status", "last_24h_checked_at", "updated_at"])

        results.append({
            "record_id": rec.id,
            "wp_post_id": mon.wp_post_id,
            "post_title": mon.post_title,
            "url": mon.published_url,
            "published_at": mon.published_at.isoformat() if mon.published_at else None,
            "checkpoint_label": cp_label,
            "simulated_checkpoint": is_test,
            "actual_executed_at": now.isoformat(),
            "indexing_status": indexing_status,
            "api_response_status": gsc_insp["api_status"],
            "technical": tech,
            "detail": gsc_insp["detail"],
        })

    return {
        "status": "success",
        "monitoring_type": mon_type,
        "checkpoint_label": cp_label,
        "execution_mode": active_mode,
        "simulated_checkpoint": is_test,
        "actual_executed_at": now.isoformat(),
        "checked_count": len(results),
        "skipped_count": len(skipped),
        "skipped": skipped,
        "wordpress_sync": {"status": sync_res.get("status"), "error": sync_res.get("error")},
        "results": results,
    }


# ------------------------------------------------------------------------------
# 6. Shared GSC Search Analytics & GA4 Organic Fetchers (Features B & C)
# ------------------------------------------------------------------------------
def _fetch_gsc_page_and_query_metrics(
    page_url: str,
    gsc_site: str,
    wp_site: str,
    token: Optional[str],
    start_date: datetime.date,
    end_date: datetime.date,
) -> Dict[str, Any]:
    """Fetches real page-level & query-level GSC Search Analytics for an exact date window."""
    if not gsc_site:
        return {"api_status": "Not Configured", "error": "GOOGLE_SEARCH_CONSOLE_SITE_URL not configured.", "metrics": None, "queries": []}

    prop_ok, prop_msg = _gsc_property_matches_site(gsc_site, wp_site)
    if not prop_ok:
        return {"api_status": "Permission Denied", "error": prop_msg, "metrics": None, "queries": []}

    if not token:
        return {"api_status": "Authentication Failed", "error": "Google OAuth token missing or expired.", "metrics": None, "queries": []}

    encoded_site = requests.utils.quote(gsc_site, safe="")
    endpoint = f"https://searchconsole.googleapis.com/webmasters/v3/sites/{encoded_site}/searchAnalytics/query"
    hdrs = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    # 1. Page-level metrics
    page_payload = {
        "startDate": start_date.isoformat(),
        "endDate": end_date.isoformat(),
        "dimensions": ["page"],
        "dimensionFilterGroups": [{
            "filters": [{"dimension": "page", "operator": "equals", "expression": page_url}]
        }],
        "rowLimit": 1,
    }
    try:
        r_page = requests.post(endpoint, headers=hdrs, json=page_payload, timeout=12)
        if r_page.status_code == 401:
            return {"api_status": "Authentication Failed", "error": "GSC Search Analytics returned HTTP 401.", "metrics": None, "queries": []}
        if r_page.status_code == 403:
            return {"api_status": "Permission Denied", "error": "GSC Search Analytics returned HTTP 403.", "metrics": None, "queries": []}
        if r_page.status_code != 200:
            return {"api_status": "API Error", "error": f"GSC HTTP {r_page.status_code}: {r_page.text[:160]}", "metrics": None, "queries": []}

        rows = (r_page.json() or {}).get("rows", [])
        if not rows:
            metrics = None
        else:
            row0 = rows[0]
            metrics = {
                "clicks": row0.get("clicks", 0),
                "impressions": row0.get("impressions", 0),
                "ctr": round(float(row0.get("ctr", 0)) * 100, 2),
                "position": round(float(row0.get("position", 0)), 2),
            }

        # 2. Query-level breakdown for the specific page
        queries_list: List[Dict[str, Any]] = []
        q_payload = {
            "startDate": start_date.isoformat(),
            "endDate": end_date.isoformat(),
            "dimensions": ["query"],
            "dimensionFilterGroups": [{
                "filters": [{"dimension": "page", "operator": "equals", "expression": page_url}]
            }],
            "rowLimit": 10,
        }
        try:
            r_q = requests.post(endpoint, headers=hdrs, json=q_payload, timeout=10)
            if r_q.status_code == 200:
                for qrow in (r_q.json() or {}).get("rows", []):
                    keys = qrow.get("keys") or []
                    queries_list.append({
                        "query": keys[0] if keys else "",
                        "clicks": qrow.get("clicks", 0),
                        "impressions": qrow.get("impressions", 0),
                        "ctr": round(float(qrow.get("ctr", 0)) * 100, 2),
                        "position": round(float(qrow.get("position", 0)), 2),
                    })
        except requests.RequestException:
            pass

        return {
            "api_status": "Connected" if metrics is not None or queries_list else "No Data Available",
            "error": "",
            "metrics": metrics,
            "queries": queries_list,
        }
    except requests.RequestException as exc:
        return {"api_status": "API Error", "error": f"GSC Search Analytics failed: {exc}", "metrics": None, "queries": []}


def _fetch_ga4_organic_page_metrics(
    page_url: str,
    ga4_prop: str,
    token: Optional[str],
    start_date: datetime.date,
    end_date: datetime.date,
) -> Dict[str, Any]:
    """Fetches real GA4 organic traffic metrics for a published URL over an exact date range."""
    if not ga4_prop:
        return {"api_status": "Not Configured", "error": "GA4_PROPERTY_ID not configured.", "metrics": None, "trend": []}
    if not token:
        return {"api_status": "Authentication Failed", "error": "Google OAuth token missing or expired.", "metrics": None, "trend": []}

    page_path = urlparse(page_url).path or "/"
    url = f"https://analyticsdata.googleapis.com/v1beta/properties/{ga4_prop}:runReport"
    hdrs = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    # Filter specifically to Organic Search channel AND this page path
    payload = {
        "dateRanges": [{"startDate": start_date.isoformat(), "endDate": end_date.isoformat()}],
        "dimensions": [{"name": "date"}],
        "metrics": [
            {"name": "sessions"},
            {"name": "activeUsers"},
            {"name": "screenPageViews"},
            {"name": "averageSessionDuration"},
            {"name": "engagementRate"},
        ],
        "dimensionFilter": {
            "andGroup": {
                "expressions": [
                    {
                        "filter": {
                            "fieldName": "sessionDefaultChannelGroup",
                            "stringFilter": {"matchType": "EXACT", "value": "Organic Search"},
                        }
                    },
                    {
                        "filter": {
                            "fieldName": "pagePath",
                            "stringFilter": {"matchType": "BEGINS_WITH", "value": page_path},
                        }
                    },
                ]
            }
        },
        "orderBys": [{"dimension": {"dimensionName": "date"}}],
    }

    try:
        resp = requests.post(url, headers=hdrs, json=payload, timeout=12)
        if resp.status_code == 401:
            return {"api_status": "Authentication Failed", "error": "GA4 API returned HTTP 401.", "metrics": None, "trend": []}
        if resp.status_code == 403:
            return {"api_status": "Permission Denied", "error": "GA4 API returned HTTP 403.", "metrics": None, "trend": []}
        if resp.status_code != 200:
            return {"api_status": "API Error", "error": f"GA4 HTTP {resp.status_code}: {resp.text[:160]}", "metrics": None, "trend": []}

        rows = (resp.json() or {}).get("rows", [])
        if not rows:
            return {"api_status": "No Data Available", "error": "", "metrics": None, "trend": []}

        tot_sessions = 0
        tot_users = 0
        tot_views = 0
        dur_vals: List[float] = []
        eng_vals: List[float] = []
        trend: List[Dict[str, Any]] = []

        for r in rows:
            dim = (r.get("dimensionValues") or [{}])[0].get("value", "")
            mvals = [v.get("value", "0") for v in (r.get("metricValues") or [])]
            s = int(float(mvals[0])) if len(mvals) > 0 else 0
            u = int(float(mvals[1])) if len(mvals) > 1 else 0
            pv = int(float(mvals[2])) if len(mvals) > 2 else 0
            dur = float(mvals[3]) if len(mvals) > 3 else 0.0
            eng = float(mvals[4]) if len(mvals) > 4 else 0.0
            tot_sessions += s
            tot_users += u
            tot_views += pv
            dur_vals.append(dur)
            eng_vals.append(eng)
            trend.append({"date": dim, "organic_sessions": s, "organic_users": u, "page_views": pv})

        metrics = {
            "organic_sessions": tot_sessions,
            "organic_users": tot_users,
            "screen_page_views": tot_views,
            "avg_session_duration_sec": round(sum(dur_vals) / len(dur_vals), 2) if dur_vals else 0.0,
            "engagement_rate_pct": round((sum(eng_vals) / len(eng_vals)) * 100, 2) if eng_vals else 0.0,
        }
        return {"api_status": "Connected", "error": "", "metrics": metrics, "trend": trend}
    except requests.RequestException as exc:
        return {"api_status": "API Error", "error": f"GA4 request failed: {exc}", "metrics": None, "trend": []}


# ------------------------------------------------------------------------------
# 7. Feature B — 7-Day SEO Performance Monitoring
# ------------------------------------------------------------------------------
def run_7d_performance_monitoring(
    mode: Optional[str] = None,
    post_ids: Optional[List[int]] = None,
    limit: int = 10,
) -> Dict[str, Any]:
    """
    Retrieves real 7-day GSC & GA4 organic performance per published post.
    In test mode runs immediately; if post age < 7 days, reports insufficient
    historical coverage honestly without fabricating comparisons.
    """
    from ai_app.models import SeoMonitoringRunRecord

    cfg = get_monitoring_config()
    days = cfg["performance_check_days"]
    active_mode = _resolve_mode(mode)
    is_test = active_mode == "test"
    now = timezone.now()

    end_date = now.date() - datetime.timedelta(days=1)
    start_date = end_date - datetime.timedelta(days=max(days - 1, 0))

    sync_res = sync_published_wordpress_posts(limit=limit, post_ids=post_ids)
    monitors = sync_res.get("monitors", [])
    if not sync_res.get("success") and not monitors:
        return {
            "status": "error",
            "monitoring_type": "performance_7d",
            "execution_mode": active_mode,
            "actual_executed_at": now.isoformat(),
            "error": sync_res.get("error", "No eligible published posts found."),
            "results": [],
        }

    site_url = get_wordpress_site_url() or ""
    gsc_site = get_env("GOOGLE_SEARCH_CONSOLE_SITE_URL") or ""
    ga4_prop = get_env("GA4_PROPERTY_ID") or ""
    token = get_valid_google_access_token()

    date_bucket = now.strftime("%Y-%m-%d")
    results: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []

    for mon in monitors:
        if not is_test and mon.scheduled_7d_at and now < mon.scheduled_7d_at:
            skipped.append({
                "wp_post_id": mon.wp_post_id,
                "url": mon.published_url,
                "reason": f"Production 7-day check scheduled for {mon.scheduled_7d_at.isoformat()}",
            })
            continue

        pub_dt = mon.published_at or now
        post_age_days = max(0, (now - pub_dt).days)
        insufficient_age = post_age_days < days
        coverage_note = (
            f"Insufficient historical coverage: post is {post_age_days} day(s) old (< {days} days)."
            if insufficient_age
            else f"Full {days}-day historical window available ({start_date} to {end_date})."
        )

        gsc_res = _fetch_gsc_page_and_query_metrics(mon.published_url, gsc_site, site_url, token, start_date, end_date)
        ga4_res = _fetch_ga4_organic_page_metrics(mon.published_url, ga4_prop, token, start_date, end_date)

        gsc_m = gsc_res.get("metrics") or {}
        ga4_m = ga4_res.get("metrics") or {}
        combined_metrics = {
            "clicks": gsc_m.get("clicks"),
            "impressions": gsc_m.get("impressions"),
            "ctr": gsc_m.get("ctr"),
            "average_position": gsc_m.get("position"),
            "queries": gsc_res.get("queries", []),
            "organic_sessions": ga4_m.get("organic_sessions"),
            "organic_users": ga4_m.get("organic_users"),
            "screen_page_views": ga4_m.get("screen_page_views"),
            "avg_session_duration_sec": ga4_m.get("avg_session_duration_sec"),
            "engagement_rate_pct": ga4_m.get("engagement_rate_pct"),
            "organic_trend": ga4_res.get("trend", []),
            "post_age_days": post_age_days,
            "insufficient_historical_coverage": insufficient_age,
            "data_coverage_note": coverage_note,
        }

        errs = []
        if gsc_res.get("error"):
            errs.append(f"GSC: {gsc_res['error']}")
        if ga4_res.get("error"):
            errs.append(f"GA4: {ga4_res['error']}")
        err_text = " | ".join(errs)

        if gsc_res["api_status"] == "Connected" and ga4_res["api_status"] == "Connected":
            overall_api_status = "Connected"
            rep_status = "insufficient_historical_coverage" if insufficient_age else "completed"
        elif gsc_res["api_status"] == "Connected" or ga4_res["api_status"] == "Connected":
            overall_api_status = "Connected"
            rep_status = "partial"
        else:
            overall_api_status = gsc_res["api_status"] if gsc_res["api_status"] != "No Data Available" else ga4_res["api_status"]
            rep_status = "insufficient_historical_coverage" if insufficient_age else "partial"

        idem_key = (
            f"prod:{mon.wp_post_id}:performance_7d"
            if active_mode == "production"
            else f"test:{mon.wp_post_id}:performance_7d:{date_bucket}"
        )

        rec, _ = SeoMonitoringRunRecord.objects.update_or_create(
            idempotency_key=idem_key,
            defaults={
                "monitor": mon,
                "wp_post_id": mon.wp_post_id,
                "site_url": site_url,
                "target_url": mon.published_url,
                "monitoring_type": "performance_7d",
                "checkpoint_label": "7-Day SEO Performance Monitoring",
                "execution_mode": active_mode,
                "simulated_checkpoint": is_test,
                "actual_executed_at": now,
                "scheduled_for_at": mon.scheduled_7d_at,
                "date_range_start": start_date,
                "date_range_end": end_date,
                "api_provider": "google_search_console+ga4",
                "api_response_status": overall_api_status,
                "metrics_json": combined_metrics,
                "report_payload": {
                    "gsc": gsc_res,
                    "ga4": ga4_res,
                },
                "error_details": err_text,
                "report_status": rep_status,
            },
        )

        mon.last_7d_checked_at = now
        mon.save(update_fields=["last_7d_checked_at", "updated_at"])

        results.append({
            "record_id": rec.id,
            "wp_post_id": mon.wp_post_id,
            "post_title": mon.post_title,
            "url": mon.published_url,
            "published_at": mon.published_at.isoformat() if mon.published_at else None,
            "execution_mode": active_mode,
            "simulated_checkpoint": is_test,
            "actual_executed_at": now.isoformat(),
            "date_range": {"start": start_date.isoformat(), "end": end_date.isoformat()},
            "gsc_status": gsc_res["api_status"],
            "ga4_status": ga4_res["api_status"],
            "metrics": combined_metrics,
            "error_details": err_text,
        })

    return {
        "status": "success",
        "monitoring_type": "performance_7d",
        "execution_mode": active_mode,
        "simulated_checkpoint": is_test,
        "actual_executed_at": now.isoformat(),
        "date_range": {"start": start_date.isoformat(), "end": end_date.isoformat()},
        "checked_count": len(results),
        "skipped_count": len(skipped),
        "skipped": skipped,
        "results": results,
    }


# ------------------------------------------------------------------------------
# 8. Feature C — 30-Day SEO Performance Report (13 Required Sections)
# ------------------------------------------------------------------------------
def generate_30d_seo_report(
    mode: Optional[str] = None,
    post_ids: Optional[List[int]] = None,
    limit: int = 10,
) -> Dict[str, Any]:
    """
    Generates the 13-section 30-Day SEO Performance Report immediately in test mode
    or after 30 days in production mode. Never fabricates 30-day metrics.
    """
    from ai_app.models import SeoMonitoringRunRecord
    from ai_app.seo_blueprint import discover_sitemap_urls

    cfg = get_monitoring_config()
    days = cfg["report_interval_days"]
    active_mode = _resolve_mode(mode)
    is_test = active_mode == "test"
    now = timezone.now()

    end_date = now.date() - datetime.timedelta(days=1)
    start_date = end_date - datetime.timedelta(days=max(days - 1, 0))

    report_title = (
        "30-Day SEO Performance Report — Immediate Test Execution"
        if is_test
        else "30-Day SEO Performance Report"
    )
    execution_notice = (
        "This is an immediate test execution. It does not represent a completed 30-day observation period."
        if is_test
        else f"Production 30-day evaluation window: {start_date.isoformat()} to {end_date.isoformat()}."
    )

    sync_res = sync_published_wordpress_posts(limit=limit, post_ids=post_ids)
    monitors = sync_res.get("monitors", [])
    if not sync_res.get("success") and not monitors:
        return {
            "status": "error",
            "report_title": report_title,
            "notice": execution_notice,
            "execution_mode": active_mode,
            "actual_executed_at": now.isoformat(),
            "error": sync_res.get("error", "No eligible published posts found."),
            "reports": [],
        }

    site_url = get_wordpress_site_url() or ""
    gsc_site = get_env("GOOGLE_SEARCH_CONSOLE_SITE_URL") or ""
    ga4_prop = get_env("GA4_PROPERTY_ID") or ""
    token = get_valid_google_access_token()
    integrations = verify_seo_monitoring_integrations(perform_live_probe=True)

    sitemap_url_set: Optional[set] = None
    try:
        if site_url:
            sm = discover_sitemap_urls(site_url, max_urls=150)
            sitemap_url_set = {u["url"].rstrip("/") for u in sm.get("urls", []) if u.get("url")}
    except Exception:
        sitemap_url_set = None

    missing_apis = []
    for key, info in integrations.items():
        if info["status"] != "Connected":
            missing_apis.append({"integration": info["provider"], "status": info["status"], "detail": info["detail"]})

    date_bucket = now.strftime("%Y-%m-%d")
    reports: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []

    for mon in monitors:
        if not is_test and mon.scheduled_30d_at and now < mon.scheduled_30d_at:
            skipped.append({
                "wp_post_id": mon.wp_post_id,
                "url": mon.published_url,
                "reason": f"Production 30-day report scheduled for {mon.scheduled_30d_at.isoformat()}",
            })
            continue

        pub_dt = mon.published_at or now
        post_age_days = max(0, (now - pub_dt).days)
        tech = _inspect_live_url_technical(mon.published_url, sitemap_urls=sitemap_url_set)
        gsc_res = _fetch_gsc_page_and_query_metrics(mon.published_url, gsc_site, site_url, token, start_date, end_date)
        ga4_res = _fetch_ga4_organic_page_metrics(mon.published_url, ga4_prop, token, start_date, end_date)

        # Build honest errors, warnings & read-only recommendations (never auto-applied!)
        errors_and_warnings: List[Dict[str, str]] = []
        recommendations: List[str] = []

        if not tech["accessible"]:
            errors_and_warnings.append({"severity": "error", "message": f"Published URL returned HTTP {tech['http_status_code']}."})
            recommendations.append("Investigate server routing/permalink so published URL returns HTTP 200.")
        if tech["noindex"]:
            errors_and_warnings.append({"severity": "error", "message": "Page is marked noindex via Meta Robots or X-Robots-Tag."})
            recommendations.append("Remove noindex directive manually if this article should appear in Google Search.")
        if not tech["canonical_url"]:
            errors_and_warnings.append({"severity": "warning", "message": "Canonical link tag missing in HTML head."})
            recommendations.append("Verify Yoast SEO canonical setting for this post.")
        if tech["h1_count"] != 1:
            errors_and_warnings.append({"severity": "warning", "message": f"Expected exactly 1 H1 tag, found {tech['h1_count']}."})
            recommendations.append("Ensure post body contains no extra H1 headings and theme renders title as single H1.")
        if tech["in_sitemap"] is False:
            errors_and_warnings.append({"severity": "warning", "message": "Published URL not found in sampled XML sitemaps."})
            recommendations.append("Verify Yoast XML sitemap settings include posts and regenerate sitemap.")
        if tech["title"] and len(tech["title"]) >= 60:
            errors_and_warnings.append({"severity": "warning", "message": f"HTML <title> length is {len(tech['title'])} chars (>= 60)."})
            recommendations.append("Shorten SEO title under 60 characters manually or via approved SEO review.")

        if not recommendations:
            recommendations.append("Continue monitoring GSC impressions and internal links; do not alter published metadata without review.")

        limitations = [execution_notice]
        if post_age_days < days:
            limitations.append(
                f"Post age is {post_age_days} day(s), which is less than a full {days}-day observation period."
            )
        if missing_apis:
            limitations.append(
                "One or more external Google APIs are unavailable/mismatched; unavailable metrics are omitted rather than fabricated."
            )

        report_13 = {
            "report_title": report_title,
            "notice": execution_notice,
            "1_post_title": mon.post_title,
            "2_wp_post_id": mon.wp_post_id,
            "3_published_url": mon.published_url,
            "4_publication_date": pub_dt.isoformat(),
            "5_indexing_status": mon.last_indexing_status or "Indexing Unknown",
            "6_technical_seo_audit": tech,
            "7_gsc_metrics": {
                "date_range": {"start": start_date.isoformat(), "end": end_date.isoformat()},
                "api_status": gsc_res["api_status"],
                "error": gsc_res["error"],
                "metrics": gsc_res["metrics"],
                "top_queries": gsc_res["queries"],
            },
            "8_ga4_organic_metrics": {
                "date_range": {"start": start_date.isoformat(), "end": end_date.isoformat()},
                "api_status": ga4_res["api_status"],
                "error": ga4_res["error"],
                "metrics": ga4_res["metrics"],
            },
            "9_historical_trends": {
                "ga4_daily_organic_trend": ga4_res.get("trend", []),
                "note": "Daily organic breakdown included where GA4 returned real rows." if ga4_res.get("trend") else "No historical trend rows returned.",
            },
            "10_seo_errors_and_warnings": errors_and_warnings,
            "11_recommendations_read_only": recommendations,
            "12_missing_api_integrations": missing_apis,
            "13_data_coverage_and_limitations": limitations,
        }

        idem_key = (
            f"prod:{mon.wp_post_id}:report_30d"
            if active_mode == "production"
            else f"test:{mon.wp_post_id}:report_30d:{date_bucket}"
        )
        rep_status = "completed" if not missing_apis else "partial"

        rec, _ = SeoMonitoringRunRecord.objects.update_or_create(
            idempotency_key=idem_key,
            defaults={
                "monitor": mon,
                "wp_post_id": mon.wp_post_id,
                "site_url": site_url,
                "target_url": mon.published_url,
                "monitoring_type": "report_30d",
                "checkpoint_label": report_title,
                "execution_mode": active_mode,
                "simulated_checkpoint": is_test,
                "actual_executed_at": now,
                "scheduled_for_at": mon.scheduled_30d_at,
                "date_range_start": start_date,
                "date_range_end": end_date,
                "indexing_status": mon.last_indexing_status or "",
                "api_provider": "wordpress+gsc+ga4+live_audit",
                "api_response_status": "Connected" if not missing_apis else "Partial / API Missing",
                "metrics_json": {
                    "gsc": gsc_res.get("metrics"),
                    "ga4": ga4_res.get("metrics"),
                    "errors_count": len([e for e in errors_and_warnings if e["severity"] == "error"]),
                    "warnings_count": len([e for e in errors_and_warnings if e["severity"] == "warning"]),
                },
                "report_payload": report_13,
                "error_details": "; ".join(m["detail"] for m in missing_apis),
                "report_status": rep_status,
            },
        )

        mon.last_30d_report_at = now
        mon.save(update_fields=["last_30d_report_at", "updated_at"])

        reports.append({"record_id": rec.id, **report_13})

    return {
        "status": "success",
        "monitoring_type": "report_30d",
        "report_title": report_title,
        "notice": execution_notice,
        "execution_mode": active_mode,
        "simulated_checkpoint": is_test,
        "actual_executed_at": now.isoformat(),
        "date_range": {"start": start_date.isoformat(), "end": end_date.isoformat()},
        "generated_count": len(reports),
        "skipped_count": len(skipped),
        "skipped": skipped,
        "reports": reports,
    }


# ------------------------------------------------------------------------------
# 9. Unified Run-All & History Readers
# ------------------------------------------------------------------------------
def run_all_seo_monitoring(
    mode: Optional[str] = None,
    post_ids: Optional[List[int]] = None,
    limit: int = 10,
) -> Dict[str, Any]:
    """Executes all 3 post-publishing SEO workflows synchronously and returns full results."""
    active_mode = _resolve_mode(mode)
    integrations = verify_seo_monitoring_integrations(perform_live_probe=True)
    res_24h = run_indexing_monitoring(checkpoint="24h", mode=active_mode, post_ids=post_ids, limit=limit)
    res_48h = run_indexing_monitoring(checkpoint="48h", mode=active_mode, post_ids=post_ids, limit=limit)
    res_7d = run_7d_performance_monitoring(mode=active_mode, post_ids=post_ids, limit=limit)
    res_30d = generate_30d_seo_report(mode=active_mode, post_ids=post_ids, limit=limit)
    return {
        "status": "success",
        "execution_mode": active_mode,
        "executed_at": timezone.now().isoformat(),
        "integrations": integrations,
        "checkpoint_24h": res_24h,
        "checkpoint_48h": res_48h,
        "performance_7d": res_7d,
        "report_30d": res_30d,
    }


def get_seo_monitoring_dashboard_state(limit: int = 25, probe_integrations: bool = False) -> Dict[str, Any]:
    """Returns current config, integration statuses, monitored posts, and recent history."""
    from ai_app.models import PostPublishMonitorRecord, SeoMonitoringRunRecord
    from ai_app.serializers import PostPublishMonitorRecordSerializer, SeoMonitoringRunRecordSerializer

    cfg = get_monitoring_config()
    integrations = verify_seo_monitoring_integrations(perform_live_probe=probe_integrations)
    monitors = PostPublishMonitorRecord.objects.all()[:limit]
    runs = SeoMonitoringRunRecord.objects.all()[:limit]

    latest_24h = SeoMonitoringRunRecord.objects.filter(monitoring_type="indexing_24h").first()
    latest_48h = SeoMonitoringRunRecord.objects.filter(monitoring_type="indexing_48h").first()
    latest_7d = SeoMonitoringRunRecord.objects.filter(monitoring_type="performance_7d").first()
    latest_30d = SeoMonitoringRunRecord.objects.filter(monitoring_type="report_30d").first()

    return {
        "status": "success",
        "config": cfg,
        "integrations": integrations,
        "published_posts": PostPublishMonitorRecordSerializer(monitors, many=True).data,
        "latest": {
            "indexing_24h": SeoMonitoringRunRecordSerializer(latest_24h).data if latest_24h else None,
            "indexing_48h": SeoMonitoringRunRecordSerializer(latest_48h).data if latest_48h else None,
            "performance_7d": SeoMonitoringRunRecordSerializer(latest_7d).data if latest_7d else None,
            "report_30d": SeoMonitoringRunRecordSerializer(latest_30d).data if latest_30d else None,
        },
        "history": SeoMonitoringRunRecordSerializer(runs, many=True).data,
    }
