# WordPress REST API Integration Guide — AI Marketing Automation & Autonomous CRM

## 1. Architecture Overview

This platform integrates your WordPress business website with the existing Django AI Marketing Automation system. In accordance with strict architectural requirements:

- **Exactly Four AI Agents** own their respective WordPress API interactions directly inside their existing files.
- **No separate `integrations/` folder**: All WordPress API functions are co-located within the agent file that uses them.
- `common.py` is reserved strictly for shared environment loading, HTTP Basic Auth formatting, and safe utility functions.

```text
ai_app/
├── agent1.py              # WordPress Connection Testing, Account Status & Governance Monitoring
├── agent2.py              # WordPress Content Research, Inventory Auditing & Content Gap Analysis
├── agent3.py              # WordPress SEO Plugin Detection, Featured Image Upload & Draft Creation
├── agent4.py              # WordPress Blog Comment Ingestion, Intent Analysis & Reply Suggestions
├── agent_orchestrator.py  # 4-Agent Workflow Coordination & Conditional Safety Gates
├── common.py              # Shared Configuration, Auth Headers & Safe Formatting
├── models.py              # MySQL Database Models (AgentContent, WpPosts, etc.)
├── views.py               # REST API Endpoints (/api/wordpress/...)
├── urls.py                # URL Routing
└── tests.py               # Comprehensive 32-Test Suite
```

---

## 2. Agent Responsibilities & WordPress Functions

### Agent 1 — Marketing Manager & Governance Monitor (`agent1.py`)
| Function | Endpoint / Target | Description |
| :--- | :--- | :--- |
| `check_wordpress_connection()` | `/wp-json/wp/v2/users/me` | Performs real HTTP test to verify site URL, Application Password, user role, and `edit_posts` capability. |
| `get_wordpress_account_status()` | `/wp-json/wp/v2/users/me` | Returns user display name, slug, roles, and capability matrix. |
| `get_wordpress_posts_status()` | `/wp-json/wp/v2/posts` | Summarizes total published and draft posts across the site. |
| `get_wordpress_draft_status()` | `/wp-json/wp/v2/posts?status=draft` | Tracks active drafts currently staged in WordPress. |
| `get_wordpress_categories()` | `/wp-json/wp/v2/categories` | Retrieves all defined WordPress post categories. |
| `get_wordpress_tags()` | `/wp-json/wp/v2/tags` | Retrieves all WordPress post tags. |
| `monitor_wordpress_publishing()` | MySQL `AgentContent` | Identifies approved articles staged as drafts awaiting manual owner publishing. |
| `review_wordpress_workflow()` | MySQL `AgentContent` | Verifies end-to-end audit trail for a specific content item. |

### Agent 2 — Research & Content Creation (`agent2.py`)
| Function | Endpoint / Target | Description |
| :--- | :--- | :--- |
| `fetch_existing_wordpress_posts()` | `/wp-json/wp/v2/posts` | Fetches existing blog posts for situational awareness. |
| `fetch_wordpress_pages()` | `/wp-json/wp/v2/pages` | Fetches cornerstone pages to avoid duplicate topics. |
| `fetch_wordpress_categories()` | `/wp-json/wp/v2/categories` | Fetches categories for automated topic tagging. |
| `fetch_wordpress_tags()` | `/wp-json/wp/v2/tags` | Fetches tags for automated keyword tagging. |
| `research_existing_content()` | Combined | Builds complete content inventory (posts, drafts, categories, tags). |
| `identify_content_gaps()` | Algorithmic Audit | Compares proposed topics against existing articles to detect cannibalization risks or clear gaps. |
| `prepare_wordpress_content_package()` | Multi-step Workflow | Synthesizes research, matches category and tag IDs, and generates blog draft with metadata. |

### Agent 3 — SEO & Advertising (`agent3.py`)
| Function | Endpoint / Target | Description |
| :--- | :--- | :--- |
| `check_wordpress_seo_plugin()` | `/wp-json/` Namespaces & Schema | Detects Rank Math (`rankmath/v1`), Yoast (`yoast/v1`), Elementor, and Gutenberg. |
| `get_wordpress_post_details()` | `/wp-json/wp/v2/posts/{id}` | Inspects remote WordPress post details, status, and metadata. |
| `get_wordpress_page_details()` | `/wp-json/wp/v2/pages/{id}` | Inspects remote WordPress page details. |
| `upload_wordpress_featured_image()` | `/wp-json/wp/v2/media` | Uploads binary image attachments and updates title / alt text. |
| `prepare_wordpress_seo_metadata()` | SEO Mapping | Maps title, meta description, and focus keyword into plugin-specific meta fields. |
| `create_wordpress_draft()` | `/wp-json/wp/v2/posts` (POST) | **Strict Safety Gate**: Requires `approved=True`. Stages post as `draft` only. Attaches categories, tags, image, and meta. |
| `update_wordpress_draft()` | `/wp-json/wp/v2/posts/{id}` (POST) | Updates existing draft while enforcing `status='draft'`. |
| `verify_wordpress_draft()` | Database / REST Verification | Verifies draft existence and confirms status is strictly `draft`. |

### Agent 4 — Social Media & Customer Assistant (`agent4.py`)
| Function | Endpoint / Target | Description |
| :--- | :--- | :--- |
| `fetch_wordpress_comments()` | `/wp-json/wp/v2/comments` | Fetches blog comments for inbound enquiry ingestion. |
| `fetch_wordpress_comment_details()` | `/wp-json/wp/v2/comments/{id}` | Retrieves full thread details for a single comment. |
| `identify_comment_post()` | `/wp-json/wp/v2/posts/{id}` | Identifies the blog post associated with a comment. |
| `analyze_wordpress_comment()` | Intent Classification | Categorizes customer inquiries, detects complaints, and assigns priority. |
| `generate_wordpress_reply_suggestion()` | LLM / Rule-Based | Generates polite, helpful response suggestions. |
| `save_wordpress_reply_suggestion()` | `CustomerReplySuggestion` | **Strict Safety Rule**: Saves reply with `send_status='not_sent_human_review_required'`. Never auto-posted. |

---

## 3. Strict Safety & Governance Guardrails

1. **Draft-Only Mode Enforced**:
   - Every WordPress post created by Agent 3 is created with `status="draft"`.
   - The platform strictly blocks automatic publishing. The Business Owner must review and click "Publish" inside WordPress Admin (`wp-admin/edit.php`).
2. **Approval Gate Requirement**:
   - `create_wordpress_draft()` unconditionally rejects requests where `approved=False` with status `permission_required`.
   - Content flows from Agent 2 → Agent 3 → Owner Review Queue. Only after the owner records approval can a WordPress draft be staged.
3. **Idempotency & Deduplication**:
   - If `content.wp_post_id` already exists, `create_wordpress_draft()` verifies the existing post and returns it with `"reused": True`. It never creates duplicate posts.
4. **Customer Comment Protection**:
   - Customer replies generated by Agent 4 are strictly suggestions.
   - All reply records are persisted with `send_status="not_sent_human_review_required"`. The system never posts automated replies back to WordPress without human review.
5. **Credential Security**:
   - Application Passwords are never returned in REST API responses, never rendered in dashboard HTML, and never logged in console outputs.

---

## 4. Configuration: WordPress Application Password Setup

### Step 1: Create an Application Password in WordPress
1. Log in to your WordPress Admin dashboard (`https://your-site.com/wp-admin`).
2. Go to **Users** → **Profile** (or edit an existing Editor/Admin user).
3. Scroll down to the **Application Passwords** section.
4. Enter a name for the application (e.g. `Django AI Marketing Automation`).
5. Click **Add New Application Password**.
6. Copy the generated 24-character password (e.g., `abcd efgh ijkl mnop qrst uvwx`).

### Step 2: Configure Backend `.env` File
In `c:\Users\Dell Pc\Desktop\AI Authomations\AI_Automation\.env`:

```env
# WordPress Business Website Integration
WORDPRESS_SITE_URL=https://your-wordpress-site.com
WORDPRESS_USERNAME=your_wp_username
WORDPRESS_APPLICATION_PASSWORD=abcd efgh ijkl mnop qrst uvwx
WORDPRESS_DRAFT_ONLY=true
```

> **Note:** The connected WordPress account must have at least the **Editor** or **Administrator** role (or custom role with `edit_posts` and `upload_files` capabilities).

---

## 5. SEO Plugin Detection & Meta Field Mapping

Agent 3 automatically inspects the `/wp-json/` API namespaces on your WordPress site:

### 1. Rank Math SEO (`rankmath/v1`)
When Rank Math is detected, Agent 3 maps SEO recommendations to the following post metadata:
- **SEO Title:** `rank_math_title`
- **Meta Description:** `rank_math_description`
- **Focus Keyword:** `rank_math_focus_keyword`

### 2. Yoast SEO (`yoast/v1`)
When Yoast SEO is detected, Agent 3 maps SEO recommendations to:
- **SEO Title:** `_yoast_wpseo_title`
- **Meta Description:** `_yoast_wpseo_metadesc`
- **Focus Keyword:** `_yoast_wpseo_focuskw`

### 3. Fallback Mode (No Third-Party Plugin)
If neither plugin is detected, standard WordPress `title` and `excerpt` fields are used.

---

## 6. REST API Endpoints

The platform provides dedicated endpoints for testing, inspecting, and monitoring WordPress:

| Method | Endpoint | Query / Body | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/wordpress/status/` | — | Consolidated diagnostic status: connection, account details, SEO plugin, post counts. |
| `POST` | `/api/wordpress/test-connection/` | — | Executes immediate live connection test via `/wp-json/wp/v2/users/me`. |
| `GET` | `/api/wordpress/categories/` | `?search=marketing` | Lists WordPress categories with post counts. |
| `GET` | `/api/wordpress/tags/` | `?search=crm` | Lists WordPress tags with post counts. |
| `GET` | `/api/wordpress/posts/` | `?per_page=10&status=draft` | Returns existing WordPress articles with slugs, status, and dates. |

---

## 7. Verification & Testing

The integration is fully covered by automated unit tests in `ai_app/tests.py`:

```powershell
# Run the entire test suite
python manage.py test ai_app
```

### Verified Test Cases (32 Tests Passing):
- ✅ Valid WordPress credentials return `connected` and user permissions.
- ✅ Invalid credentials return HTTP 401 `permission_required` without crashing.
- ✅ Unreachable host returns clean error response without crashing.
- ✅ User lacking `edit_posts` capability is flagged with `permission_required`.
- ✅ Rank Math SEO plugin namespace detected and meta fields mapped.
- ✅ Yoast SEO plugin namespace detected and meta fields mapped.
- ✅ Neither SEO plugin handled cleanly with standard metadata fallback.
- ✅ Agent 2 content gap analysis identifies duplicate topics vs clear gaps.
- ✅ Agent 3 creates posts with `status='draft'` only (never publishes).
- ✅ Agent 3 draft creation blocked without explicit human approval.
- ✅ Agent 3 draft creation is idempotent (re-running does not duplicate).
- ✅ Agent 3 featured image uploaded to `/wp-json/wp/v2/media` and attached.
- ✅ Agent 4 blog comment retrieval, intent classification, and escalation flags.
- ✅ Agent 4 reply suggestions saved with `not_sent_human_review_required`.
- ✅ Dedicated `/api/wordpress/...` endpoints respond with status code 200.

