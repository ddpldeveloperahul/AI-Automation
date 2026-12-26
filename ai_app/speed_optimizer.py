"""
================================================================================
WEBSITE SPEED, MEDIA (WEBP / MP4) & RENDERING OPTIMIZATION ENGINE
================================================================================
Provides real, measurable website speed diagnostics and safe WordPress optimizations:
  1. Image Compression & WebP Conversion (Pillow):
     Compresses heavy JPG/PNG assets into .webp strictly under 50-100 KB.
  2. Video (MP4) Inspection & FFmpeg Compression:
     Detects self-hosted MP4/video files; compresses via FFmpeg when installed
     and enforces preload="none" + lazy iframe loading on embeds.
  3. JS, CSS & Frame Rendering Audit:
     Identifies render-blocking <script> tags, unminified JS/CSS, missing
     preconnect/preload hints, CLS-risk images without width/height, and
     provides safe Hostinger/LiteSpeed JS/CSS defer/minify configurations.
  4. Safe HTML Content Speed Patching:
     Adds loading="lazy", decoding="async" (skipping hero LCP image),
     iframe loading="lazy", and video preload="none" with SeoTaskRecord logs.
================================================================================
"""

import io
import logging
import os
import re
import shutil
import subprocess
import tempfile
import time
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from ai_app.common import get_wordpress_auth_header, get_wordpress_site_url

logger = logging.getLogger("ai_app.speed_optimizer")

REQ_TIMEOUT = 12.0


# ------------------------------------------------------------------------------
# 1. Pillow Image -> WebP Compressor (Target <= 100 KB, e.g. 50-100 KB)
# ------------------------------------------------------------------------------
def compress_image_to_webp(
    image_bytes: bytes,
    target_kb: int = 95,
    max_dimension: int = 1600,
) -> Dict[str, Any]:
    """
    Compresses raw JPG/PNG/WebP bytes into WebP format strictly targeting <= target_kb
    (default 95 KB -> 50-100 KB range) while preserving aspect ratio cleanly.
    """
    from PIL import Image

    if not image_bytes:
        return {"success": False, "error": "Empty image bytes"}

    orig_kb = round(len(image_bytes) / 1024, 1)
    img = Image.open(io.BytesIO(image_bytes))
    # Preserve transparency if RGBA/LA/P, otherwise convert cleanly to RGB
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        img = img.convert("RGBA")
    elif img.mode != "RGB":
        img = img.convert("RGB")

    # Initial cap on overly huge dimensions (e.g. 3x upscaled PNGs)
    cur_img = img.copy()
    if max(cur_img.size) > max_dimension:
        cur_img.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)

    best_bytes = b""
    best_quality = 80

    # Try quality ladder first, then gently step down dimensions until <= target_kb
    for dim_limit in (max_dimension, 1280, 1024, 800, 640, 480):
        work_img = img.copy()
        if max(work_img.size) > dim_limit:
            work_img.thumbnail((dim_limit, dim_limit), Image.Resampling.LANCZOS)
        for q in (82, 72, 62, 52, 42, 34, 28):
            buf = io.BytesIO()
            work_img.save(buf, format="WEBP", quality=q, method=6)
            data = buf.getvalue()
            best_bytes = data
            best_quality = q
            cur_img = work_img
            if len(data) <= target_kb * 1024:
                final_kb = round(len(data) / 1024, 1)
                savings = round(((orig_kb - final_kb) / orig_kb) * 100, 1) if orig_kb > 0 else 0.0
                return {
                    "success": True,
                    "webp_bytes": data,
                    "original_kb": orig_kb,
                    "final_kb": final_kb,
                    "savings_pct": savings,
                    "width": cur_img.size[0],
                    "height": cur_img.size[1],
                    "quality": best_quality,
                    "under_target": True,
                }

    final_kb = round(len(best_bytes) / 1024, 1)
    savings = round(((orig_kb - final_kb) / orig_kb) * 100, 1) if orig_kb > 0 else 0.0
    return {
        "success": True,
        "webp_bytes": best_bytes,
        "original_kb": orig_kb,
        "final_kb": final_kb,
        "savings_pct": savings,
        "width": cur_img.size[0],
        "height": cur_img.size[1],
        "quality": best_quality,
        "under_target": final_kb <= target_kb,
    }


# ------------------------------------------------------------------------------
# 2. FFmpeg MP4 Video Compressor (Honest availability check)
# ------------------------------------------------------------------------------
def get_ffmpeg_path() -> Optional[str]:
    """Returns ffmpeg executable path if installed on PATH or via imageio_ffmpeg."""
    path = shutil.which("ffmpeg")
    if path:
        return path
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def compress_mp4_video(video_bytes: bytes, crf: int = 28, max_width: int = 1280) -> Dict[str, Any]:
    """
    Compresses MP4 video bytes using FFmpeg (H.264 + faststart) when available.
    Never fabricates compression when FFmpeg is not installed.
    """
    ffmpeg_bin = get_ffmpeg_path()
    orig_kb = round(len(video_bytes) / 1024, 1)
    if not ffmpeg_bin:
        return {
            "success": False,
            "ffmpeg_available": False,
            "original_kb": orig_kb,
            "error": "FFmpeg binary not found on system. Install FFmpeg to compress MP4 files locally.",
        }

    with tempfile.TemporaryDirectory() as tmpdir:
        in_path = os.path.join(tmpdir, "input.mp4")
        out_path = os.path.join(tmpdir, "output.mp4")
        with open(in_path, "wb") as f:
            f.write(video_bytes)

        cmd = [
            ffmpeg_bin,
            "-y",
            "-i", in_path,
            "-vcodec", "libx264",
            "-crf", str(crf),
            "-preset", "fast",
            "-vf", f"scale='min({max_width},iw)':-2",
            "-movflags", "+faststart",
            "-acodec", "aac",
            "-b:a", "96k",
            out_path,
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            if proc.returncode != 0 or not os.path.exists(out_path):
                return {
                    "success": False,
                    "ffmpeg_available": True,
                    "original_kb": orig_kb,
                    "error": f"FFmpeg exited with code {proc.returncode}: {(proc.stderr or '')[:200]}",
                }
            with open(out_path, "rb") as of:
                out_bytes = of.read()
            final_kb = round(len(out_bytes) / 1024, 1)
            savings = round(((orig_kb - final_kb) / orig_kb) * 100, 1) if orig_kb > 0 else 0.0
            return {
                "success": True,
                "ffmpeg_available": True,
                "compressed_bytes": out_bytes,
                "original_kb": orig_kb,
                "final_kb": final_kb,
                "savings_pct": savings,
            }
        except Exception as exc:
            return {
                "success": False,
                "ffmpeg_available": True,
                "original_kb": orig_kb,
                "error": str(exc),
            }


# ------------------------------------------------------------------------------
# 3. Live Website Speed & Media Bottleneck Audit (JS, CSS, Images, Videos)
# ------------------------------------------------------------------------------
def audit_website_speed_and_assets(site_url: Optional[str] = None, max_media: int = 25) -> Dict[str, Any]:
    """
    Audits homepage HTML, JS/CSS render-blocking scripts, images (legacy formats + >100KB),
    video/iframe frame-loading bottlenecks, and WordPress Media Library heavy files.
    """
    target_site = (site_url or get_wordpress_site_url() or "").rstrip("/")
    headers = get_wordpress_auth_header() or {}
    if not target_site:
        return {"status": "error", "error": "WORDPRESS_SITE_URL not configured"}

    page_audit: Dict[str, Any] = {
        "url": target_site,
        "http_status": 0,
        "ttfb_ms": 0.0,
        "html_size_kb": 0.0,
        "content_encoding": "None",
        "cache_control": "Missing",
        "litespeed_cache": "Not detected",
        "js": {"total": 0, "render_blocking_head": 0, "unminified": 0, "blocking_samples": []},
        "css": {"total": 0, "unminified": 0, "samples": []},
        "images": {"total": 0, "legacy_jpg_png": 0, "missing_lazy": 0, "missing_dims": 0, "heavy_over_100kb": []},
        "videos_and_frames": {"video_tags": 0, "videos_without_preload_none": 0, "iframes": 0, "iframes_without_lazy": 0},
        "preconnect_hints": 0,
    }

    try:
        t0 = time.time()
        r = requests.get(f"{target_site}/", timeout=REQ_TIMEOUT, allow_redirects=True)
        page_audit["ttfb_ms"] = round((time.time() - t0) * 1000, 1)
        page_audit["http_status"] = r.status_code
        page_audit["html_size_kb"] = round(len(r.content) / 1024, 1)
        hdrs = {k.lower(): v for k, v in r.headers.items()}
        page_audit["content_encoding"] = hdrs.get("content-encoding", "None")
        page_audit["cache_control"] = hdrs.get("cache-control", "Missing")
        page_audit["litespeed_cache"] = hdrs.get("x-litespeed-cache", "Not detected")

        if r.status_code == 200:
            soup = BeautifulSoup(r.text, "html.parser")
            head = soup.find("head")

            # JS analysis
            all_scripts = soup.find_all("script", src=True)
            head_scripts = head.find_all("script", src=True) if head else []
            blocking = [
                sc.get("src", "")
                for sc in head_scripts
                if sc.get("defer") is None and sc.get("async") is None and sc.get("type") != "module"
            ]
            unmin_js = [sc.get("src", "") for sc in all_scripts if ".min.js" not in (sc.get("src", "").lower())]
            page_audit["js"] = {
                "total": len(all_scripts),
                "render_blocking_head": len(blocking),
                "unminified": len(unmin_js),
                "blocking_samples": blocking[:10],
            }

            # CSS analysis
            css_links = soup.find_all("link", rel=lambda v: v and "stylesheet" in [x.lower() for x in (v if isinstance(v, list) else [v])])
            unmin_css = [lk.get("href", "") for lk in css_links if ".min.css" not in (lk.get("href", "").lower())]
            page_audit["css"] = {
                "total": len(css_links),
                "unminified": len(unmin_css),
                "samples": [lk.get("href", "") for lk in css_links[:10]],
            }

            # Images analysis (sample HEAD sizes for legacy assets)
            imgs = soup.find_all("img")
            legacy = 0
            miss_lazy = 0
            miss_dims = 0
            heavy_imgs = []
            probed = 0
            for idx, img in enumerate(imgs):
                src = img.get("src") or img.get("data-src") or ""
                if any(ext in src.lower() for ext in (".jpg", ".jpeg", ".png")):
                    legacy += 1
                if idx > 0 and (img.get("loading") or "").lower() != "lazy":
                    miss_lazy += 1
                if not img.get("width") or not img.get("height"):
                    miss_dims += 1
                if src.startswith("http") and probed < 12:
                    probed += 1
                    try:
                        ih = requests.head(src, timeout=3, allow_redirects=True)
                        kb = round(int(ih.headers.get("Content-Length", 0) or 0) / 1024, 1)
                        if kb > 100.0:
                            heavy_imgs.append({"url": src, "size_kb": kb})
                    except Exception:
                        pass

            page_audit["images"] = {
                "total": len(imgs),
                "legacy_jpg_png": legacy,
                "missing_lazy": miss_lazy,
                "missing_dims": miss_dims,
                "heavy_over_100kb": heavy_imgs,
            }

            # Videos & Frames (<iframe>)
            vids = soup.find_all("video")
            iframes = soup.find_all("iframe")
            page_audit["videos_and_frames"] = {
                "video_tags": len(vids),
                "videos_without_preload_none": sum(1 for v in vids if (v.get("preload") or "").lower() != "none"),
                "iframes": len(iframes),
                "iframes_without_lazy": sum(1 for fr in iframes if (fr.get("loading") or "").lower() != "lazy"),
            }
            page_audit["preconnect_hints"] = len(
                soup.find_all("link", attrs={"rel": re.compile("preconnect|preload", re.I)})
            )
    except Exception as exc:
        page_audit["error"] = str(exc)

    # Scan WordPress Media Library for heavy JPG/PNG & MP4 files
    wp_media_audit: Dict[str, Any] = {
        "total_scanned": 0,
        "legacy_images_to_webp": [],
        "videos_found": [],
        "error": None,
    }
    if headers:
        try:
            rm = requests.get(
                f"{target_site}/wp-json/wp/v2/media?per_page={min(max_media, 50)}",
                headers=headers,
                timeout=REQ_TIMEOUT,
            )
            if rm.status_code == 200 and isinstance(rm.json(), list):
                items = rm.json()
                wp_media_audit["total_scanned"] = len(items)
                for m in items:
                    mime = str(m.get("mime_type") or "").lower()
                    src = str(m.get("source_url") or "")
                    details = m.get("media_details") or {}
                    fsize_bytes = details.get("filesize") or 0
                    if not fsize_bytes and src.startswith("http"):
                        try:
                            mh = requests.head(src, timeout=3, allow_redirects=True)
                            fsize_bytes = int(mh.headers.get("Content-Length", 0) or 0)
                        except Exception:
                            fsize_bytes = 0
                    kb = round(fsize_bytes / 1024, 1) if fsize_bytes else None

                    if mime in ("image/jpeg", "image/jpg", "image/png"):
                        wp_media_audit["legacy_images_to_webp"].append({
                            "media_id": m.get("id"),
                            "mime_type": mime,
                            "url": src,
                            "size_kb": kb,
                            "needs_compression": bool(kb is None or kb > 100.0),
                        })
                    elif mime.startswith("video/"):
                        wp_media_audit["videos_found"].append({
                            "media_id": m.get("id"),
                            "mime_type": mime,
                            "url": src,
                            "size_kb": kb,
                        })
        except Exception as exc:
            wp_media_audit["error"] = str(exc)

    recommendations = []
    if page_audit["js"]["render_blocking_head"] > 0 or page_audit["js"]["total"] > 15:
        recommendations.append(
            f"Found {page_audit['js']['total']} JS files ({page_audit['js']['render_blocking_head']} render-blocking in <head>). Enable LiteSpeed Cache -> Page Optimization -> JS Minify + Load JS Deferred (exclude jquery.min.js & elementor-frontend if needed)."
        )
    if page_audit["css"]["total"] > 15:
        recommendations.append(
            f"Found {page_audit['css']['total']} CSS stylesheets ({page_audit['css']['unminified']} unminified). Enable LiteSpeed CSS Minify + CSS Combine / UCSS safely and verify layout."
        )
    if wp_media_audit["legacy_images_to_webp"] or page_audit["images"]["legacy_jpg_png"] > 0:
        recommendations.append(
            "Convert heavy JPG/PNG assets to compressed WebP (<= 50-100 KB) via /api/seo/speed/optimize-media/ and enable LiteSpeed Image Optimization WebP replacement."
        )
    if page_audit["images"]["missing_lazy"] > 0 or page_audit["videos_and_frames"]["iframes_without_lazy"] > 0:
        recommendations.append(
            "Run /api/seo/speed/optimize-html/ to safely apply loading='lazy', decoding='async', and video preload='none' across posts & pages."
        )

    return {
        "status": "success",
        "site_url": target_site,
        "capabilities": {
            "pillow_webp": True,
            "ffmpeg_mp4": bool(get_ffmpeg_path()),
        },
        "page_audit": page_audit,
        "wp_media_audit": wp_media_audit,
        "recommendations": recommendations,
    }


# ------------------------------------------------------------------------------
# 4. Optimize WordPress Media Library Images to WebP (<= 100 KB)
# ------------------------------------------------------------------------------
def optimize_wordpress_media_to_webp(
    media_ids: Optional[List[int]] = None,
    max_items: int = 5,
    target_kb: int = 95,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Downloads heavy JPG/PNG media items from WordPress, compresses them to WebP
    targeting <= target_kb (50-100 KB), and uploads the WebP versions to WordPress
    Media Library while logging SeoTaskRecord rows.
    """
    from ai_app.models import SeoTaskRecord

    site_url = (get_wordpress_site_url() or "").rstrip("/")
    headers = get_wordpress_auth_header()
    if not site_url or not headers:
        return {"status": "error", "error": "WordPress REST credentials not configured"}

    try:
        rm = requests.get(f"{site_url}/wp-json/wp/v2/media?per_page=40", headers=headers, timeout=REQ_TIMEOUT)
        if rm.status_code != 200 or not isinstance(rm.json(), list):
            return {"status": "error", "error": f"Failed fetching media library: HTTP {rm.status_code}"}
    except Exception as exc:
        return {"status": "error", "error": str(exc)}

    target_ids = [int(x) for x in media_ids] if media_ids else None
    optimized: List[Dict[str, Any]] = []
    errors: List[str] = []

    for m in rm.json():
        if len(optimized) >= max_items:
            break
        mid = int(m.get("id"))
        if target_ids and mid not in target_ids:
            continue
        mime = str(m.get("mime_type") or "").lower()
        if mime not in ("image/jpeg", "image/jpg", "image/png"):
            continue
        src = str(m.get("source_url") or "")
        if not src.startswith("http"):
            continue

        try:
            dl = requests.get(src, timeout=15)
            if dl.status_code != 200 or not dl.content:
                errors.append(f"Media #{mid} download HTTP {dl.status_code}")
                continue
            comp = compress_image_to_webp(dl.content, target_kb=target_kb)
            if not comp.get("success"):
                errors.append(f"Media #{mid} compress failed: {comp.get('error')}")
                continue

            base_name = os.path.splitext(os.path.basename(urlparse(src).path))[0] or f"media-{mid}"
            webp_name = f"{base_name}-opt.webp"
            alt_txt = str(m.get("alt_text") or base_name.replace("-", " ").title())
            title_txt = (m.get("title") or {}).get("rendered", "") if isinstance(m.get("title"), dict) else str(m.get("title") or base_name)

            webp_id = None
            webp_url = None
            if not dry_run:
                up_hdrs = dict(headers)
                up_hdrs["Content-Disposition"] = f'attachment; filename="{webp_name}"'
                up_hdrs["Content-Type"] = "image/webp"
                up = requests.post(
                    f"{site_url}/wp-json/wp/v2/media",
                    headers=up_hdrs,
                    data=comp["webp_bytes"],
                    timeout=30,
                )
                if up.status_code not in (200, 201):
                    errors.append(f"Media #{mid} WebP upload failed HTTP {up.status_code}")
                    continue
                uj = up.json()
                webp_id = uj.get("id")
                webp_url = uj.get("source_url")
                if alt_txt and webp_id:
                    try:
                        requests.post(
                            f"{site_url}/wp-json/wp/v2/media/{webp_id}",
                            headers=headers,
                            json={"alt_text": alt_txt, "title": title_txt},
                            timeout=8,
                        )
                    except Exception:
                        pass

                try:
                    SeoTaskRecord.objects.create(
                        capability_id=8,
                        capability_name="Image file and delivery optimization",
                        module_name="01. Basic SEO & Website Foundations",
                        site_url=site_url,
                        target_url=webp_url or src,
                        wp_post_id=mid,
                        page_type="media",
                        finding=f"Compressed {mime} ({comp['original_kb']} KB) to WebP ({comp['final_kb']} KB, {comp['savings_pct']}% saved)",
                        evidence={"original_media_id": mid, "original_url": src, "webp_media_id": webp_id, "webp_url": webp_url},
                        why_it_matters="Smaller WebP images under 100 KB reduce LCP and page weight without breaking layouts.",
                        priority="high",
                        proposed_action="Use generated WebP URL in pages/posts where heavy JPG/PNG is embedded.",
                        approval_status="approved",
                        execution_status="executed",
                        before_state={"media_id": mid, "url": src, "size_kb": comp["original_kb"]},
                        after_state={"media_id": webp_id, "url": webp_url, "size_kb": comp["final_kb"]},
                    )
                except Exception:
                    pass

            optimized.append({
                "original_media_id": mid,
                "original_url": src,
                "original_kb": comp["original_kb"],
                "webp_media_id": webp_id,
                "webp_url": webp_url,
                "webp_kb": comp["final_kb"],
                "savings_pct": comp["savings_pct"],
                "under_target_kb": comp["under_target"],
                "dry_run": dry_run,
            })
        except Exception as exc:
            errors.append(f"Media #{mid} error: {exc}")

    return {
        "status": "success",
        "dry_run": dry_run,
        "target_kb": target_kb,
        "optimized_count": len(optimized),
        "optimized": optimized,
        "errors": errors,
    }


# ------------------------------------------------------------------------------
# 5. Safe Content-Level HTML Speed Optimization (Lazy Images, Frames & Video)
# ------------------------------------------------------------------------------
def optimize_wordpress_content_speed_html(
    post_ids: Optional[List[int]] = None,
    max_items: int = 10,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Safely patches WordPress posts & pages to improve frame/rendering speed:
      - Adds loading="lazy" and decoding="async" on non-hero <img> tags
      - Adds loading="lazy" on <iframe> embeds
      - Adds preload="none" on <video> tags
    Never alters theme JS/CSS files; logs before/after state to SeoTaskRecord.
    """
    from ai_app.models import SeoTaskRecord

    site_url = (get_wordpress_site_url() or "").rstrip("/")
    headers = get_wordpress_auth_header()
    if not site_url or not headers:
        return {"status": "error", "error": "WordPress REST credentials not configured"}

    target_ids = [int(x) for x in post_ids] if post_ids else None
    updated_items: List[Dict[str, Any]] = []
    errors: List[str] = []

    for ep in ("posts", "pages"):
        if len(updated_items) >= max_items:
            break
        try:
            r = requests.get(f"{site_url}/wp-json/wp/v2/{ep}?status=publish,draft&per_page=25&context=edit", headers=headers, timeout=REQ_TIMEOUT)
            if r.status_code != 200 or not isinstance(r.json(), list):
                continue
        except Exception as exc:
            errors.append(f"Fetch {ep} failed: {exc}")
            continue

        for item in r.json():
            if len(updated_items) >= max_items:
                break
            pid = int(item.get("id"))
            if target_ids and pid not in target_ids:
                continue
            raw_html = (item.get("content") or {}).get("raw") or (item.get("content") or {}).get("rendered") or ""
            if not raw_html:
                continue

            soup = BeautifulSoup(raw_html, "html.parser")
            changes = 0
            for idx, img in enumerate(soup.find_all("img")):
                if idx > 0 and not img.get("loading"):
                    img["loading"] = "lazy"
                    changes += 1
                if not img.get("decoding"):
                    img["decoding"] = "async"
                    changes += 1
            for fr in soup.find_all("iframe"):
                if not fr.get("loading"):
                    fr["loading"] = "lazy"
                    changes += 1
            for vid in soup.find_all("video"):
                if (vid.get("preload") or "").lower() != "none":
                    vid["preload"] = "none"
                    changes += 1

            if changes == 0:
                continue

            new_html = str(soup)
            if not dry_run:
                up = requests.post(
                    f"{site_url}/wp-json/wp/v2/{ep}/{pid}",
                    headers=headers,
                    json={"content": new_html},
                    timeout=REQ_TIMEOUT,
                )
                if up.status_code not in (200, 201):
                    errors.append(f"{ep}/{pid} update HTTP {up.status_code}")
                    continue
                try:
                    SeoTaskRecord.objects.create(
                        capability_id=220,
                        capability_name="Resource loading, lazy images & frame optimization",
                        module_name="15. Advanced Technical SEO & Server Intelligence",
                        site_url=site_url,
                        target_url=item.get("link") or f"{site_url}/?p={pid}",
                        wp_post_id=pid,
                        page_type=ep.rstrip("s"),
                        finding=f"Applied {changes} lazy-load/async/video-preload speed attribute(s) safely.",
                        why_it_matters="Prevents offscreen images, iframes, and videos from blocking initial page load.",
                        priority="medium",
                        proposed_action="Verify visual rendering in browser.",
                        approval_status="approved",
                        execution_status="executed",
                        before_state={"endpoint_type": ep, "content_length": len(raw_html)},
                        after_state={"endpoint_type": ep, "content_length": len(new_html), "attributes_added": changes},
                    )
                except Exception:
                    pass

            updated_items.append({
                "wp_post_id": pid,
                "endpoint": ep,
                "url": item.get("link", ""),
                "attributes_added": changes,
                "dry_run": dry_run,
            })

    return {
        "status": "success",
        "dry_run": dry_run,
        "updated_count": len(updated_items),
        "updated": updated_items,
        "errors": errors,
    }


def _derive_image_label(src_or_slug: str, fallback_title: str = "") -> str:
    """Derive a clean, human-readable image ALT/Title label from a filename or fallback title."""
    raw = str(src_or_slug or "").split("?")[0].rstrip("/").split("/")[-1]
    stem = raw.rsplit(".", 1)[0] if "." in raw else raw
    # Strip common WP dimension/opt suffixes like -300x200, -scaled, -opt-1
    import re
    stem = re.sub(r'-(?:\d+x\d+|scaled|opt-\d+|rotated)$', '', stem, flags=re.IGNORECASE)
    cleaned = re.sub(r'[-_]+', ' ', stem).strip()
    if cleaned and not cleaned.isdigit() and len(cleaned) >= 3:
        label = cleaned.title()
    elif fallback_title:
        label = re.sub(r'<[^>]+>', '', fallback_title).strip()
    else:
        label = "Perth Garden Lights Outdoor Lighting"
    if "perth" not in label.lower() and "lighting" not in label.lower() and "light" not in label.lower():
        label = f"{label} - Outdoor Lighting Perth"
    return label[:120]


def fix_wordpress_images_alt_and_title(
    max_items: Optional[int] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Scans ALL paginated WordPress Media Library items AND Posts/Pages/Products HTML <img> tags
    for missing/generic ALT or Title attributes and populates them via WP REST API.
    """
    from ai_app.models import SeoTaskRecord

    site_url = (get_wordpress_site_url() or "").rstrip("/")
    headers = get_wordpress_auth_header()
    if not site_url or not headers:
        return {"status": "error", "error": "WordPress REST credentials not configured"}

    media_updated: List[Dict[str, Any]] = []
    content_updated: List[Dict[str, Any]] = []
    errors: List[str] = []
    total_media_scanned = 0

    def _is_generic_title(t: str) -> bool:
        low = t.lower().strip()
        if not low:
            return True
        if low.endswith((".jpg", ".jpeg", ".png", ".webp", ".gif")):
            return True
        if "-" in low and " " not in low:
            return True
        if low.startswith(("img_", "dsc_", "pxl_", "pexels-", "untitled", "whatsapp image")):
            return True
        return False

    # 1. Media Library (ALL pages): fix missing alt_text or generic/missing title
    page_num = 1
    while True:
        if max_items is not None and len(media_updated) >= max_items:
            break
        try:
            rm = requests.get(
                f"{site_url}/wp-json/wp/v2/media?per_page=100&page={page_num}",
                headers=headers,
                timeout=REQ_TIMEOUT,
            )
            if rm.status_code == 400:
                break
            if rm.status_code != 200 or not isinstance(rm.json(), list) or not rm.json():
                break
            items = rm.json()
            total_pages = int(rm.headers.get("X-WP-TotalPages", page_num) or page_num)
        except Exception as exc:
            errors.append(f"Media Library scan page {page_num} failed: {exc}")
            break

        for m in items:
            if max_items is not None and len(media_updated) >= max_items:
                break
            mid = m.get("id")
            if not mid:
                continue
            mime = str(m.get("mime_type") or "")
            if mime and not mime.startswith("image/"):
                continue
            total_media_scanned += 1
            curr_alt = str(m.get("alt_text") or "").strip()
            curr_title = str((m.get("title") or {}).get("rendered") or "").strip()
            src_url = str(m.get("source_url") or "")
            label = _derive_image_label(src_url or m.get("slug", ""))

            needs_alt = not bool(curr_alt)
            needs_title = _is_generic_title(curr_title)
            if not (needs_alt or needs_title):
                continue

            payload = {}
            if needs_alt:
                payload["alt_text"] = label
            if needs_title:
                payload["title"] = label

            if not dry_run:
                up = requests.post(f"{site_url}/wp-json/wp/v2/media/{mid}", headers=headers, json=payload, timeout=REQ_TIMEOUT)
                if up.status_code not in (200, 201):
                    errors.append(f"Media #{mid} HTTP {up.status_code}")
                    continue
                try:
                    SeoTaskRecord.objects.create(
                        capability_id=8,
                        capability_name="Image ALT & Title Optimization",
                        module_name="01. Basic SEO & Website Foundations",
                        site_url=site_url,
                        target_url=src_url or f"{site_url}/?attachment_id={mid}",
                        wp_post_id=int(mid),
                        page_type="media",
                        finding=f"Populated missing Media Library {'ALT' if needs_alt else ''}{' & ' if (needs_alt and needs_title) else ''}{'Title' if needs_title else ''}.",
                        why_it_matters="Descriptive image ALT and Title attributes improve image search indexing and accessibility.",
                        priority="medium",
                        proposed_action="Verify image ALT & Title in WordPress Media Library.",
                        approval_status="approved",
                        execution_status="executed",
                        before_state={"media_id": mid, "alt_text": curr_alt, "title": curr_title},
                        after_state={"media_id": mid, "alt_text": payload.get("alt_text", curr_alt), "title": payload.get("title", curr_title)},
                    )
                except Exception:
                    pass

            media_updated.append({
                "media_id": mid,
                "alt_text": payload.get("alt_text", curr_alt),
                "title": payload.get("title", curr_title),
                "dry_run": dry_run,
            })

        if page_num >= total_pages:
            break
        page_num += 1

    # 2. Posts / Pages / Products HTML <img> tags (ALL pages): add missing alt="..." and title="..."
    for ep in ("posts", "pages", "product"):
        ep_page = 1
        while True:
            if max_items is not None and len(content_updated) >= max_items:
                break
            try:
                r = requests.get(
                    f"{site_url}/wp-json/wp/v2/{ep}?status=publish,draft&per_page=100&page={ep_page}&context=edit",
                    headers=headers,
                    timeout=REQ_TIMEOUT,
                )
                if r.status_code == 400:
                    break
                if r.status_code != 200 or not isinstance(r.json(), list) or not r.json():
                    break
                ep_items = r.json()
                ep_total_pages = int(r.headers.get("X-WP-TotalPages", ep_page) or ep_page)
            except Exception as exc:
                errors.append(f"Fetch {ep} page {ep_page} for image attributes failed: {exc}")
                break

            for item in ep_items:
                if max_items is not None and len(content_updated) >= max_items:
                    break
                pid = int(item.get("id"))
                raw_html = (item.get("content") or {}).get("raw") or (item.get("content") or {}).get("rendered") or ""
                if not raw_html or "<img" not in raw_html.lower():
                    continue
                item_title = str((item.get("title") or {}).get("rendered") or "")

                soup = BeautifulSoup(raw_html, "html.parser")
                img_changes = 0
                for img in soup.find_all("img"):
                    src = img.get("src") or img.get("data-src") or ""
                    label = _derive_image_label(src, fallback_title=item_title)
                    if not str(img.get("alt") or "").strip():
                        img["alt"] = label
                        img_changes += 1
                    if not str(img.get("title") or "").strip():
                        img["title"] = label
                        img_changes += 1

                if img_changes == 0:
                    continue

                new_html = str(soup)
                if not dry_run:
                    up = requests.post(f"{site_url}/wp-json/wp/v2/{ep}/{pid}", headers=headers, json={"content": new_html}, timeout=REQ_TIMEOUT)
                    if up.status_code not in (200, 201):
                        errors.append(f"{ep}/{pid} img alt/title update HTTP {up.status_code}")
                        continue
                    try:
                        SeoTaskRecord.objects.create(
                            capability_id=8,
                            capability_name="Image ALT & Title Optimization",
                            module_name="01. Basic SEO & Website Foundations",
                            site_url=site_url,
                            target_url=item.get("link") or f"{site_url}/?p={pid}",
                            wp_post_id=pid,
                            page_type=ep.rstrip("s"),
                            finding=f"Added {img_changes} missing <img> alt/title attribute(s) in {ep} content.",
                            why_it_matters="Ensures rendered HTML <img> elements carry both alt and title attributes for SEO checkers.",
                            priority="medium",
                            proposed_action="Check post/page HTML source or SEO extension.",
                            approval_status="approved",
                            execution_status="executed",
                            before_state={"endpoint_type": ep, "content_length": len(raw_html)},
                            after_state={"endpoint_type": ep, "content_length": len(new_html), "img_attributes_added": img_changes},
                        )
                    except Exception:
                        pass

                content_updated.append({
                    "wp_post_id": pid,
                    "endpoint": ep,
                    "url": item.get("link", ""),
                    "img_attributes_added": img_changes,
                    "dry_run": dry_run,
                })

            if ep_page >= ep_total_pages:
                break
            ep_page += 1

    return {
        "status": "success",
        "dry_run": dry_run,
        "total_media_scanned": total_media_scanned,
        "media_updated_count": len(media_updated),
        "content_updated_count": len(content_updated),
        "total_updated": len(media_updated) + len(content_updated),
        "media_updated": media_updated,
        "content_updated": content_updated,
        "errors": errors,
    }
