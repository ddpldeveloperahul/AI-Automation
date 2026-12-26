# WordPress Companion Plugin Specification (`AI SEO Bridge`)

**Target Plugin Zip:** `ai-seo-bridge.zip`  
**Plugin Slug:** `ai-seo-bridge`  
**REST Namespace:** `/wp-json/ai-seo/v1/`  
**Purpose:** Single lightweight WordPress plugin that gives our Django AI SEO Automation Platform (`AI_Automation`) full, safe, API-based control over Elementor headings/widgets, cache clearing, image `ALT`/`Title` rendering, Yoast/RankMath SEO metadata, and Schema JSON-LD on **any** WordPress website without manual `functions.php` edits or direct MySQL access.

---

## 1. Why This Plugin Is Needed (Problems It Solves)
  
Default WordPress REST API (`/wp-json/wp/v2/...`) cannot:
1. Edit Elementor `_elementor_data` JSON (WordPress returns `HTTP 200` but Elementor silently ignores updates to `H1/H2/H3` heading tags and widget attributes).
2. Clear Elementor CSS/HTML cache or LiteSpeed/Hostinger cache after SEO updates.
3. Force Media Library `alt_text` and `title` onto Elementor Image & Image Carousel widgets (`<img alt="" ...>`) without editing theme `functions.php`.
4. Reliably read/write Yoast SEO or RankMath post meta across all client websites without direct MySQL database credentials.
5. Inject validated Schema (`JSON-LD`) when a site lacks a schema plugin.

This **single plugin** solves all five across **any WordPress website and theme**.

---

## 2. General & Security Requirements (For PHP Developer)

1. **Single Installable Plugin:** Package everything into one clean `.zip` (`ai-seo-bridge.zip`) with standard WordPress plugin headers.
2. **Authentication:** All write/inspect endpoints MUST use WordPress **Application Passwords** (Basic Auth over HTTPS) or logged-in WP REST auth.
   - `permission_callback`:
     - Post/Elementor/Meta endpoints: `current_user_can( 'edit_posts' )` (and `current_user_can( 'edit_post', $post_id )` when `post_id` is provided).
     - Cache clear / Global schema / Settings endpoints: `current_user_can( 'manage_options' )`.
3. **Graceful Compatibility:** Never assume Elementor, Yoast, RankMath, or LiteSpeed is installed. Always guard with:
   - `did_action( 'elementor/loaded' )`
   - `defined( 'WPSEO_VERSION' )` (Yoast) / `defined( 'RANK_MATH_VERSION' )` (RankMath)
   - `class_exists( 'LiteSpeed_Cache_API' )`
4. **Elementor JSON Safety:** Always use `wp_slash( wp_json_encode( $data ) )` before `update_post_meta( $post_id, '_elementor_data', ... )` so WordPress does not strip backslashes/escapes inside Elementor JSON.

---

## 3. Required Modules & REST API Endpoints

### Module 1: Site & Capability Health Check
**Endpoint:** `GET /wp-json/ai-seo/v1/status`  
**Permission:** `current_user_can( 'edit_posts' )`

Returns environment details so our Django Agent knows what tools are active on the client site.

**Sample Response (`200 OK`):**
```json
{
  "plugin_version": "1.0.0",
  "wp_version": "6.7.1",
  "site_url": "https://example.com",
  "theme": "astra",
  "elementor_active": true,
  "elementor_version": "3.26.0",
  "seo_plugin": "yoast",
  "woocommerce_active": true,
  "cache_plugins": ["litespeed-cache"]
}
```

---

### Module 2: Elementor Heading (`H1–H6`) & Widget Inspector + Updater

#### 2A. Inspect Elementor Widgets
**Endpoint:** `GET /wp-json/ai-seo/v1/elementor-inspect?post_id=1070`  
**Permission:** `current_user_can( 'edit_post', $post_id )`

Recursively parses `_elementor_data` for `post_id` and returns all Heading widgets (`widgetType === 'heading'`) and Image widgets (`image`, `image-box`, `image-carousel`) with their `element_id`, current `header_size`, `title` text, and `image.alt` / `image.id`.

**Sample Response:**
```json
{
  "post_id": 1070,
  "headings": [
    { "element_id": "abc1234", "widget_type": "heading", "tag": "h3", "text": "What We Do" }
  ],
  "images": [
    { "element_id": "def5678", "widget_type": "image", "media_id": 458, "alt": "" }
  ]
}
```

#### 2B. Update Elementor Widgets
**Endpoint:** `POST /wp-json/ai-seo/v1/elementor-update`  
**Permission:** `current_user_can( 'edit_post', $post_id )`

**Request Body:**
```json
{
  "post_id": 1070,
  "heading_updates": [
    { "element_id": "abc1234", "tag": "h1" }
  ],
  "image_updates": [
    { "element_id": "def5678", "alt": "Landscape Lighting Design Perth", "title": "Landscape Lighting Design Perth" }
  ],
  "clear_cache": true
}
```
**Behavior:**
- Validate `tag` against `['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'div', 'span', 'p']`.
- Recursively update matching `element_id` nodes inside `_elementor_data`.
- Save with `update_post_meta( $post_id, '_elementor_data', wp_slash( wp_json_encode( $elements ) ) )`.
- Automatically regenerate/clear Elementor post CSS (`\Elementor\Plugin::$instance->files_manager->clear_cache()`).

---

### Module 3: Elementor & Page Cache Clear
**Endpoint:** `POST /wp-json/ai-seo/v1/clear-cache`  
**Permission:** `current_user_can( 'manage_options' )`

**Request Body (optional `post_id`):**
```json
{
  "post_id": null
}
```
**Behavior:**
- If Elementor is active: call `\Elementor\Plugin::$instance->files_manager->clear_cache();`
- Call `wp_cache_flush();`
- If LiteSpeed Cache is active: `do_action( 'litespeed_purge_all' );`
- If WP Rocket is active: `rocket_clean_domain();`
- Return `{"status": "cleared", "cleared_layers": ["elementor", "wp_cache", "litespeed"]}`.

---

### Module 4: Automatic Image `ALT` & `Title` Frontend Sync (PHP Hooks)
**No endpoint needed — runs automatically on frontend page render on every theme.**

1. **`wp_get_attachment_image_attributes` (priority `20`):**
   - If `$attr['alt']` is empty -> pull `_wp_attachment_image_alt` from Media Library.
   - If `$attr['title']` is empty -> pull `get_the_title( $attachment->ID )`.
2. **`elementor/frontend/the_content` and `the_content` (priority `20`):**
   - Scan rendered `<img>` tags (skip `data:image/svg+xml` lazy-load placeholders).
   - If `alt` is missing or empty -> derive clean readable text from `src` filename (removing `-300x200`, `-scaled`, `-opt-N`) or Media Library.
   - If `title` is missing or empty -> populate from the resolved `alt` text.
   - Must preserve all existing attributes (`class`, `srcset`, `sizes`, `loading`, `decoding`, `width`, `height`) without breaking HTML layout.

---

### Module 5: Universal SEO Meta Read / Write (Yoast, RankMath & Head Tags)
**Endpoints:**
- `GET /wp-json/ai-seo/v1/seo-meta?post_id=1070`
- `POST /wp-json/ai-seo/v1/seo-meta`  
**Permission:** `current_user_can( 'edit_post', $post_id )`

**Request Body (`POST`):**
```json
{
  "post_id": 1070,
  "seo_title": "Landscape Lighting Installation Perth | Expert Services",
  "meta_description": "Explore expert garden lighting services across Perth: low-voltage LED setups, custom outdoor design, and fast repairs.",
  "focus_keyword": "Landscape Lighting Installation Perth",
  "meta_keywords": "landscape lighting perth, garden light installation, 12v led outdoor lighting",
  "meta_author": "Perth Garden Lights Editorial Team",
  "meta_publisher": "https://seo.perthgardenlights.com.au/",
  "canonical_url": "",
  "noindex": false
}
```
**Behavior:**
- Auto-detect active SEO plugin (Yoast vs RankMath), or accept `"provider": "yoast" | "rankmath"`.
- Update:
  - **Yoast keys:** `_yoast_wpseo_title`, `_yoast_wpseo_metadesc`, `_yoast_wpseo_focuskw`, `_yoast_wpseo_canonical`, `_yoast_wpseo_meta-robots-noindex`
  - **RankMath keys:** `rank_math_title`, `rank_math_description`, `rank_math_focus_keyword`, `rank_math_canonical_url`, `rank_math_robots`
  - **Agent-Editable Head Tags (stored in post meta & rendered in `wp_head`):**
    - `_ai_seo_meta_keywords` -> `<meta name="keywords" content="..." />`
    - `_ai_seo_meta_author` -> `<meta name="author" content="..." />`
    - `_ai_seo_meta_publisher` -> `<link rel="publisher" href="..." />`
  - *(Note: Using `post_meta` instead of hardcoded `functions.php` ensures our Django AI Agent can inspect, set, and edit per-page keywords, author, and publisher anytime via API!)*
- Return the saved before/after values.

---

### Module 6: Agent-Editable Schema (`JSON-LD`) Manager
**Endpoints:**
- `GET /wp-json/ai-seo/v1/schema?scope=post&post_id=327` (inspect current schema)
- `POST /wp-json/ai-seo/v1/schema` (create or update schema)
- `DELETE /wp-json/ai-seo/v1/schema?scope=post&post_id=327` (remove custom schema)  
**Permission:** `current_user_can( 'manage_options' )`

**Request Body (`POST`):**
```json
{
  "scope": "post",
  "post_id": 327,
  "schema_json": {
    "@context": "https://schema.org",
    "@type": "LocalBusiness",
    "name": "Perth Garden Lights",
    "url": "https://seo.perthgardenlights.com.au/",
    "areaServed": "Perth, Western Australia"
  }
}
```
**Behavior:**
- Validate JSON cleanly (`json_decode` / `wp_json_encode`); support both single schema objects and `@graph` arrays (e.g., `LocalBusiness`, `Service`, `Product`, `FAQPage`, `Article`, `Person`, `Organization`, `BreadcrumbList`).
- If `scope === "global"`, store in `wp_options` (`ai_seo_global_schema`); if `scope === "post"`, store in post meta (`_ai_seo_schema_json`).
- Hook `wp_head` (priority `5`) to output `<script type="application/ld+json">...</script>` cleanly.
- Because schema is stored in DB (`wp_options` / `post_meta`) and exposed via `GET`/`POST`/`DELETE`, the AI Agent can dynamically generate, audit, and edit any page's Schema anytime without touching PHP code.

---

## 4. Developer Acceptance & Verification Checklist

Before delivering `ai-seo-bridge.zip`, verify:
- [ ] Activates cleanly on WordPress 6.x with **zero** PHP warnings/notices (`WP_DEBUG = true`).
- [ ] Activates cleanly even when **Elementor** or **Yoast** is deactivated.
- [ ] Unauthenticated requests (`curl` without App Password) return `401` / `403`.
- [ ] `GET /wp-json/ai-seo/v1/status` returns valid JSON with theme, builder, and SEO plugin info.
- [ ] `POST /wp-json/ai-seo/v1/elementor-update` updates a Heading widget from `h3` -> `h1` and survives Elementor editor reload.
- [ ] `POST /wp-json/ai-seo/v1/clear-cache` clears Elementor CSS/HTML cache without errors.
- [ ] Frontend `<img>` tags (including Elementor Image Carousel) render non-empty `alt` and `title` attributes without affecting layout or SVG placeholders.
