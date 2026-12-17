"""
================================================================================
SPELLING & TYPO AUDIT + SAFE WORDPRESS AUTO-FIX ENGINE
================================================================================
Detects genuine spelling mistakes in WordPress titles and visible HTML text
while respecting Australian/UK English, brand names, Perth suburbs, technical
lighting terms, URLs, emails, and HTML/shortcode integrity.
================================================================================
"""

import logging
import re
from typing import Any, Dict, List, Optional, Set

import requests
from bs4 import BeautifulSoup, NavigableString
from spellchecker import SpellChecker

from ai_app.common import get_wordpress_auth_header, get_wordpress_site_url

logger = logging.getLogger("ai_app.spell_checker")

REQ_TIMEOUT = 12.0

# Australian/UK English + Perth Garden Lights domain + WordPress/SEO terms
DOMAIN_ALLOWLIST: Set[str] = {
    # AU/UK English variants
    "colour", "colours", "coloured", "colouring",
    "optimise", "optimised", "optimises", "optimising", "optimisation",
    "customise", "customised", "customises", "customising", "customisation",
    "organise", "organised", "organising", "organisation",
    "recognise", "recognised", "recognising",
    "specialise", "specialised", "specialising",
    "utilise", "utilised", "utilising",
    "minimise", "minimised", "maximise", "maximised",
    "analyse", "analysed", "analysing",
    "aluminium", "metre", "metres", "kilometre", "kilometres", "litre", "litres",
    "centre", "centres", "centred", "fibre", "fibres", "theatre",
    "favour", "favours", "favourite", "favourites", "behaviour", "neighbour", "neighbours", "neighbourhood",
    "labour", "harbour", "honour", "flavour", "humour",
    "licence", "licenced", "licensed", "practise", "practised", "programme", "programmes",
    "catalogue", "catalogues", "dialogue", "grey", "tyre", "tyres", "kerb",
    "storey", "storeys", "cheque", "enquire", "enquiries", "enquiry",
    "finalised", "finalise", "finalising", "customizable", "customisable",
    "clientele", "cafe", "cafes", "analytics", "lightings", "lighting",
    "fulfil", "fulfils", "instalment", "jewellery", "plough", "skilful", "woollen",
    "travelling", "travelled", "traveller", "cancelling", "cancelled", "modelling", "modelled",
    "marvellous", "labelled", "labelling", "panelled", "panelling",
    "focussed", "focused", "aging", "ageing", "judgement", "acknowledgement",
    "alright", "onto", "outdoor", "indoors", "backyard", "frontyard",
    # Perth / WA / Australia terms
    "perth", "fremantle", "joondalup", "subiaco", "cottesloe", "mandurah", "rockingham",
    "bunbury", "scarborough", "claremont", "nedlands", "applecross", "mosman", "melville",
    "cockburn", "armadale", "midland", "kalamunda", "wanneroo", "stirling", "bayswater",
    "australia", "australian", "australians", "aussie", "alfresco", "verandah", "pergola",
    # Lighting & electrical domain terms
    "downlight", "downlights", "uplight", "uplights", "uplighting", "downlighting",
    "bollard", "bollards", "festoon", "festoons", "floodlight", "floodlights",
    "spotlight", "spotlights", "pathlight", "pathlights", "steplight", "steplights",
    "weatherproof", "waterproof", "dustproof", "dimmable", "lumens", "lumen", "kelvin",
    "wattage", "watts", "voltage", "volts", "transformer", "transformers",
    "rgbw", "cct", "cri", "ip65", "ip66", "ip67", "ip68", "ik08", "ik10",
    "halogen", "incandescent", "fluorescent", "photocell", "dusk", "timers",
    "anodised", "powdercoated", "anti-glare", "glare", "diffuser", "louvre", "louvres",
    "walkway", "walkways", "driveway", "driveways", "pathway", "pathways", "courtyard",
    "retaining", "decking", "eaves", "soffit", "facade", "facades",
    # Tech / Web / Brands
    "wordpress", "woocommerce", "elementor", "yoast", "litespeed", "webp", "avif",
    "googlebot", "gptbot", "perplexitybot", "bingbot", "schema", "json", "seo", "aeo", "geo",
    "ecommerce", "checkout", "wishlist", "plugin", "plugins", "shortcode", "shortcodes",
    "navbar", "dropdown", "tooltip", "checkbox", "lightbox", "carousel", "faqs",
    "emails", "online", "website", "websites", "webpage", "webpages", "blog", "blogs",
    "youtube", "instagram", "facebook", "linkedin", "pinterest", "tiktok", "whatsapp",
}

_SKIP_PARENT_TAGS = {"script", "style", "code", "pre", "noscript", "svg", "textarea"}
_WORD_RE = re.compile(r"\b[A-Za-z][A-Za-z'\u2019]{2,28}\b")
_URL_EMAIL_RE = re.compile(r"(https?://\S+|www\.\S+|\S+@\S+\.\S+|\[/?[a-zA-Z0-9_-]+[^\]]*\])")

_SPELL_ENGINE: Optional[SpellChecker] = None


def _get_spell_engine() -> SpellChecker:
    global _SPELL_ENGINE
    if _SPELL_ENGINE is None:
        sc = SpellChecker(language="en", distance=2)
        sc.word_frequency.load_words(DOMAIN_ALLOWLIST)
        _SPELL_ENGINE = sc
    return _SPELL_ENGINE


def _preserve_case(original: str, replacement: str) -> str:
    if original.isupper():
        return replacement.upper()
    if original.istitle():
        return replacement.capitalize()
    return replacement


_HONORIFIC_RE = re.compile(r"(?:^|\s)(?:Mr|Mrs|Ms|Miss|Dr|Prof|Sir|By)\.?[\s]+$", re.I)


def _is_candidate_token(token: str, raw_text: str, start_idx: int, end_idx: int) -> bool:
    """
    Filters out human names, proper nouns, acronyms, contractions, and short noise
    so only genuine English spelling mistakes are flagged.
    """
    if len(token) < 4:
        return False
    if "'" in token or "\u2019" in token:
        return False
    if token.isupper():
        return False
    # Skip CamelCase words (e.g. WooCommerce, PageSpeed)
    if any(c.isupper() for c in token[1:]):
        return False
    if token[0].isupper():
        prefix = raw_text[max(0, start_idx - 12):start_idx]
        # Skip honorific / byline names (e.g. Dr. Joseff, By Rahul)
        if _HONORIFIC_RE.search(prefix):
            return False
        # Skip consecutive Capitalized multi-word names even at sentence start (e.g. "Joseff Puckett")
        if re.match(r"^\s+[A-Z][a-z]{1,25}\b", raw_text[end_idx:]):
            return False
        # Skip capitalized words near review stars
        if any(star in raw_text[end_idx:end_idx + 35] for star in ("★", "⭐")):
            return False
        # Skip capitalized words not at sentence start (likely brand/suburb/person names)
        if start_idx > 0 and not re.search(r"[.!?\n]\s*$", prefix[-4:]):
            return False
    return True


def check_text_spelling(text: str, extra_allowlist: Optional[Set[str]] = None) -> List[Dict[str, Any]]:
    """
    Checks plain text for spelling mistakes and returns high-confidence suggestions.
    """
    if not text or not text.strip():
        return []

    cleaned = _URL_EMAIL_RE.sub(" ", text)
    sc = _get_spell_engine()
    allow = DOMAIN_ALLOWLIST | ({w.lower() for w in extra_allowlist} if extra_allowlist else set())

    found_map: Dict[str, Dict[str, Any]] = {}
    for m in _WORD_RE.finditer(cleaned):
        tok = m.group(0)
        if not _is_candidate_token(tok, cleaned, m.start(), m.end()):
            continue
        low = tok.lower()
        if low in allow or low in sc:
            continue
        # Check if unknown to dictionary
        if low not in sc.unknown([low]):
            continue
        sug = sc.correction(low)
        if not sug or sug == low or " " in sug:
            continue
        # Skip accent-only differences (e.g. cafe -> café, clientele -> clientèle)
        import unicodedata
        sug_ascii = unicodedata.normalize("NFKD", sug).encode("ascii", "ignore").decode("ascii")
        if sug_ascii.lower() == low:
            continue

        ctx_start = max(0, m.start() - 25)
        ctx_end = min(len(cleaned), m.end() + 25)
        snippet = re.sub(r"\s+", " ", cleaned[ctx_start:ctx_end]).strip()

        if low not in found_map:
            found_map[low] = {
                "word": tok,
                "suggestion": _preserve_case(tok, sug),
                "count": 1,
                "context": snippet,
            }
        else:
            found_map[low]["count"] += 1

    return list(found_map.values())


def _extract_visible_text_from_html(html: str) -> str:
    if not html:
        return ""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.find_all(list(_SKIP_PARENT_TAGS)):
        tag.decompose()
    return soup.get_text(" ", strip=True)


def _fetch_wp_items(
    site_url: str,
    headers: Dict[str, str],
    post_ids: Optional[List[int]] = None,
    max_items: int = 20,
    include_products: bool = True,
) -> List[Dict[str, Any]]:
    endpoints = ["posts", "pages"]
    if include_products:
        endpoints.append("product")

    items: List[Dict[str, Any]] = []
    id_set = set(int(x) for x in post_ids) if post_ids else None
    per_ep = max(5, min(max_items, 30))

    for ep in endpoints:
        try:
            r = requests.get(
                f"{site_url}/wp-json/wp/v2/{ep}?status=publish&per_page={per_ep}&context=edit",
                headers=headers,
                timeout=REQ_TIMEOUT,
            )
            if r.status_code != 200 or not isinstance(r.json(), list):
                continue
            for row in r.json():
                pid = row.get("id")
                if id_set and pid not in id_set:
                    continue
                items.append({"endpoint": ep, "row": row})
                if len(items) >= max_items:
                    return items
        except Exception as exc:
            logger.debug(f"Spell fetch skipped for {ep}: {exc}")
    return items


def audit_wordpress_spelling(
    max_items: int = 20,
    include_products: bool = True,
    post_ids: Optional[List[int]] = None,
) -> Dict[str, Any]:
    """
    Audits published WordPress posts, pages, and products for spelling mistakes
    in titles and visible body content.
    """
    site_url = (get_wordpress_site_url() or "").rstrip("/")
    headers = get_wordpress_auth_header()
    if not site_url or not headers:
        return {"status": "error", "error": "WordPress REST credentials not configured", "total_scanned": 0, "total_typos": 0, "issues": []}

    items = _fetch_wp_items(site_url, headers, post_ids=post_ids, max_items=max_items, include_products=include_products)
    issues: List[Dict[str, Any]] = []
    total_typos = 0

    for entry in items:
        ep = entry["endpoint"]
        row = entry["row"]
        pid = row.get("id")
        title_obj = row.get("title") or {}
        title_text = title_obj.get("raw") or title_obj.get("rendered") or ""
        if "<" in title_text:
            title_text = BeautifulSoup(title_text, "html.parser").get_text(" ", strip=True)

        content_obj = row.get("content") or {}
        raw_html = content_obj.get("raw") or content_obj.get("rendered") or ""
        visible_text = _extract_visible_text_from_html(raw_html)

        title_typos = check_text_spelling(title_text)
        content_typos = check_text_spelling(visible_text)
        item_typo_count = sum(t["count"] for t in title_typos) + sum(t["count"] for t in content_typos)

        if item_typo_count > 0:
            total_typos += item_typo_count
            issues.append({
                "wp_post_id": pid,
                "endpoint": ep,
                "title": title_text,
                "url": row.get("link") or f"{site_url}/?p={pid}",
                "typo_count": item_typo_count,
                "title_typos": title_typos,
                "content_typos": content_typos,
            })

    return {
        "status": "success",
        "site_url": site_url,
        "total_scanned": len(items),
        "items_with_typos": len(issues),
        "total_typos": total_typos,
        "issues": issues,
    }


def _replace_typos_in_html_safely(html: str, replacements: Dict[str, str]) -> tuple[str, int]:
    """
    Replaces misspelled words ONLY inside visible HTML text nodes, never touching
    HTML attributes, URLs, shortcodes, scripts, styles, or code blocks.
    """
    if not html or not replacements:
        return html, 0

    soup = BeautifulSoup(html, "html.parser")
    changes = 0
    pattern = re.compile(
        r"\b(" + "|".join(re.escape(k) for k in sorted(replacements.keys(), key=len, reverse=True)) + r")\b",
        flags=re.IGNORECASE,
    )

    for node in list(soup.find_all(string=True)):
        if not isinstance(node, NavigableString):
            continue
        parent = node.parent
        if parent and parent.name and parent.name.lower() in _SKIP_PARENT_TAGS:
            continue
        text_val = str(node)
        if not text_val.strip():
            continue

        def _sub_fn(m: re.Match) -> str:
            nonlocal changes
            orig = m.group(0)
            sug = replacements.get(orig.lower())
            if not sug or sug.lower() == orig.lower():
                return orig
            changes += 1
            return _preserve_case(orig, sug)

        new_val = pattern.sub(_sub_fn, text_val)
        if new_val != text_val:
            node.replace_with(NavigableString(new_val))

    return str(soup), changes


def fix_wordpress_spelling_mistakes(
    post_ids: Optional[List[int]] = None,
    max_fixes: int = 10,
    include_products: bool = True,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Checks WordPress posts/pages/products for spelling mistakes and safely
    fixes them in WordPress while recording before/after state in SeoTaskRecord.
    """
    from ai_app.models import SeoTaskRecord

    site_url = (get_wordpress_site_url() or "").rstrip("/")
    headers = get_wordpress_auth_header()
    if not site_url or not headers:
        return {"status": "error", "error": "WordPress REST credentials not configured"}

    items = _fetch_wp_items(site_url, headers, post_ids=post_ids, max_items=max_fixes * 2, include_products=include_products)
    fixed_items: List[Dict[str, Any]] = []
    errors: List[str] = []

    for entry in items:
        if len(fixed_items) >= max_fixes:
            break
        ep = entry["endpoint"]
        row = entry["row"]
        pid = row.get("id")
        title_obj = row.get("title") or {}
        orig_title = title_obj.get("raw") or title_obj.get("rendered") or ""
        if "<" in orig_title:
            orig_title = BeautifulSoup(orig_title, "html.parser").get_text(" ", strip=True)

        content_obj = row.get("content") or {}
        raw_html = content_obj.get("raw") or content_obj.get("rendered") or ""
        visible_text = _extract_visible_text_from_html(raw_html)

        title_typos = check_text_spelling(orig_title)
        content_typos = check_text_spelling(visible_text)
        if not title_typos and not content_typos:
            continue

        title_map = {t["word"].lower(): t["suggestion"].lower() for t in title_typos}
        content_map = {t["word"].lower(): t["suggestion"].lower() for t in content_typos}

        new_title = orig_title
        title_changes = 0
        if title_map:
            t_pat = re.compile(r"\b(" + "|".join(re.escape(k) for k in title_map.keys()) + r")\b", re.IGNORECASE)
            def _t_sub(m: re.Match) -> str:
                nonlocal title_changes
                orig = m.group(0)
                sug = title_map.get(orig.lower())
                if not sug:
                    return orig
                title_changes += 1
                return _preserve_case(orig, sug)
            new_title = t_pat.sub(_t_sub, orig_title)

        new_html, content_changes = _replace_typos_in_html_safely(raw_html, content_map)
        total_changes = title_changes + content_changes
        if total_changes == 0:
            continue

        if not dry_run:
            payload: Dict[str, Any] = {}
            if content_changes > 0:
                payload["content"] = new_html
            if title_changes > 0:
                payload["title"] = new_title

            up = requests.post(
                f"{site_url}/wp-json/wp/v2/{ep}/{pid}",
                headers=headers,
                json=payload,
                timeout=REQ_TIMEOUT,
            )
            if up.status_code not in (200, 201):
                errors.append(f"{ep}/{pid} update HTTP {up.status_code}")
                continue

            try:
                SeoTaskRecord.objects.create(
                    capability_id=23,
                    capability_name="Readability and clarity (Spelling Auto-Fix)",
                    module_name="02. Advanced On-Page SEO & Search Intent",
                    site_url=site_url,
                    target_url=row.get("link") or f"{site_url}/?p={pid}",
                    wp_post_id=pid,
                    page_type=ep.rstrip("s"),
                    finding=f"Fixed {total_changes} spelling mistake(s) safely.",
                    evidence={"title_typos": title_typos, "content_typos": content_typos[:15]},
                    why_it_matters="Spelling mistakes hurt credibility, readability, and user trust.",
                    priority="medium",
                    proposed_action="Review updated copy on live page.",
                    approval_status="approved",
                    execution_status="executed",
                    before_state={"title": orig_title, "content_length": len(raw_html)},
                    after_state={"title": new_title, "content_length": len(new_html), "fixes_applied": total_changes},
                )
            except Exception:
                pass

        fixed_items.append({
            "wp_post_id": pid,
            "endpoint": ep,
            "url": row.get("link") or f"{site_url}/?p={pid}",
            "fixes_applied": total_changes,
            "replacements": title_typos + content_typos,
            "dry_run": dry_run,
        })

    return {
        "status": "success",
        "dry_run": dry_run,
        "fixed_items_count": len(fixed_items),
        "total_fixes_applied": sum(i["fixes_applied"] for i in fixed_items),
        "fixed": fixed_items,
        "errors": errors,
    }
