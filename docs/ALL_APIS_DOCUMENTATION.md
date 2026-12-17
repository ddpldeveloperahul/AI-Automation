# Complete External & WordPress API Documentation Guide — AI Marketing Automation

This document provides the complete reference for all **WordPress Core REST APIs** and **External Marketing/Social Service APIs** that connect to the four AI Marketing Agents.

---

## Table of Contents

- [1. WordPress Core REST API (All 8 Built-in Endpoints)](#1-wordpress-core-rest-api-all-8-built-in-endpoints)
- [2. External Marketing & Social APIs](#2-external-marketing--social-apis)
  - [2.1 Agent 1 — Marketing Manager APIs](#21-agent-1--marketing-manager-apis)
  - [2.2 Agent 2 — Research & Trends (Free Built-in Methods & Optional APIs)](#22-agent-2--research--trends-free-built-in-methods--optional-apis)
  - [2.3 Agent 3 — SEO & Advertising Audit APIs](#23-agent-3--seo--advertising-audit-apis)
  - [2.4 Agent 4 — Social Media & Customer Care APIs](#24-agent-4--social-media--customer-care-apis)
- [3. Summary Comparison Table (All APIs)](#3-summary-comparison-table-all-apis)
- [4. Quick WordPress Setup & Credentials Configuration Guide](#4-quick-wordpress-setup--credentials-configuration-guide)

---

## 1. WordPress Core REST API (All 8 Built-in Endpoints)

* **Cost:** **100% FREE** (Built directly into WordPress core; no external plugins or paid subscriptions required)
* **Authentication Method:** HTTP Basic Auth using **WordPress Application Passwords**
* **Required `.env` Variables:**
  ```env
  WORDPRESS_SITE_URL=https://your-wordpress-site.com
  WORDPRESS_USERNAME=your_username
  WORDPRESS_APPLICATION_PASSWORD=abcd efgh ijkl mnop qrst uvwx
  WORDPRESS_DRAFT_ONLY=true
  ```

---

### Detailed Breakdown of All 8 WordPress Endpoints Used:

#### 1. User Verification & Capability Probe
* **Endpoint:** `GET /wp-json/wp/v2/users/me`
* **Agent:** Agent 1 (`ai_app/agent1.py`) ➔ `check_wordpress_connection()`
* **Purpose:** Verifies connection, validates credentials, and confirms that the user account possesses the `edit_posts` capability (Administrator or Editor role).
* **Sample Response:**
  ```json
  {
    "id": 1,
    "name": "Admin",
    "slug": "admin",
    "roles": ["administrator"],
    "capabilities": {"edit_posts": true, "upload_files": true}
  }
  ```

#### 2. Post Reading & Content Gap Analysis
* **Endpoint:** `GET /wp-json/wp/v2/posts?per_page=20&status=publish,draft`
* **Agents:** Agent 1 (`get_wordpress_posts_status()`) & Agent 2 (`fetch_existing_wordpress_posts()`)
* **Purpose:** Audits existing articles, calculates published vs draft post counts, and analyzes keyword overlap to prevent content duplication or cannibalization.

#### 3. Draft Post Creation
* **Endpoint:** `POST /wp-json/wp/v2/posts`
* **Agent:** Agent 3 (`ai_app/agent3.py`) ➔ `create_wordpress_draft()`
* **Purpose:** Creates a new article in WordPress after Business Owner approval.
* **Strict Safety Gate:** Always sets `"status": "draft"`. Never publishes live directly.
* **Payload Structure:**
  ```json
  {
    "title": "Optimized Blog Title",
    "content": "Full markdown/HTML article body...",
    "excerpt": "Short summary...",
    "status": "draft",
    "categories": [5],
    "tags": [12, 18],
    "featured_media": 451,
    "meta": {
      "rank_math_title": "SEO Title",
      "rank_math_description": "Meta description...",
      "rank_math_focus_keyword": "Focus Keyword"
    }
  }
  ```

#### 4. Cornerstone Pages Reading
* **Endpoint:** `GET /wp-json/wp/v2/pages?per_page=20`
* **Agent:** Agent 2 (`ai_app/agent2.py`) ➔ `fetch_wordpress_pages()`
* **Purpose:** Understands cornerstone site structure (Services, About, Pricing) to avoid drafting duplicate educational topics.

#### 5. Categories Taxonomy
* **Endpoint:** `GET /wp-json/wp/v2/categories?per_page=100`
* **Agents:** Agent 1 (`get_wordpress_categories()`) & Agent 2 (`fetch_wordpress_categories()`)
* **Purpose:** Retrieves WordPress categories so newly drafted articles are automatically tagged with the best matching category IDs.

#### 6. Tags Taxonomy
* **Endpoint:** `GET /wp-json/wp/v2/tags?per_page=100`
* **Agents:** Agent 1 (`get_wordpress_tags()`) & Agent 2 (`fetch_wordpress_tags()`)
* **Purpose:** Retrieves WordPress tags and maps SEO keywords to existing tag IDs.

#### 7. Media Library Upload (Featured Banner)
* **Endpoint:** `POST /wp-json/wp/v2/media`
* **Agent:** Agent 3 (`ai_app/agent3.py`) ➔ `upload_wordpress_featured_image()`
* **Purpose:** Uploads blog banner images as binary attachments into the WordPress Media Library and sets alt text and title attributes.
* **Headers:**
  ```http
  Content-Disposition: attachment; filename="featured-image.jpg"
  Content-Type: image/jpeg
  Authorization: Basic <base64-credentials>
  ```

#### 8. Blog Comments Ingestion
* **Endpoint:** `GET /wp-json/wp/v2/comments?per_page=10`
* **Agent:** Agent 4 (`ai_app/agent4.py`) ➔ `fetch_wordpress_comments()`
* **Purpose:** Reads customer comments left on blog posts.
* **Safety Gate:** Reply suggestions are saved into MySQL with `send_status="not_sent_human_review_required"`. Never auto-posts comments back without human review.

#### Root Namespace Schema Probe
* **Endpoint:** `GET /wp-json/`
* **Agent:** Agent 3 (`ai_app/agent3.py`) ➔ `check_wordpress_seo_plugin()`
* **Purpose:** Detects active SEO plugins:
  - **Rank Math SEO:** Detected via namespace `rankmath/v1` ➔ maps meta to `rank_math_title`, `rank_math_description`, `rank_math_focus_keyword`.
  - **Yoast SEO:** Detected via namespace `yoast/v1` ➔ maps meta to `_yoast_wpseo_title`, `_yoast_wpseo_metadesc`, `_yoast_wpseo_focuskw`.
  - **Elementor / Gutenberg:** Detects block editor / page builder support.

---

## 2. External Marketing & Social APIs

These APIs connect your marketing channels into the platform. If credentials are not provided in `.env`, the agents automatically use local MySQL data and deterministic fallbacks without crashing.

### 2.1 Agent 1 — Marketing Manager APIs
| Provider | File Function | `.env` Keys | Purpose |
| :--- | :--- | :--- | :--- |
| **Google Analytics 4** | `get_google_analytics_data()` | `GA4_PROPERTY_ID`, `GOOGLE_ACCESS_TOKEN` | Reads session traffic, pageviews, and bounce rate. |
| **Google Search Console** | `get_search_console_data()` | `GOOGLE_SEARCH_CONSOLE_SITE_URL`, `GOOGLE_ACCESS_TOKEN` | Reads search impressions, average position, and CTR. |
| **Meta Marketing API** | `get_meta_ads_insights()` | `META_ACCESS_TOKEN`, `META_AD_ACCOUNT_ID` | Reads Facebook & Instagram ad spend, impressions, and CPC. |
| **Google Ads API** | `get_google_ads_insights()` | `GOOGLE_ADS_CUSTOMER_ID`, `GOOGLE_ADS_DEVELOPER_TOKEN` | Reads Google Ads campaign cost, clicks, and conversions. |
| **LinkedIn Ads API** | `get_linkedin_campaign_insights()` | `LINKEDIN_ACCESS_TOKEN`, `LINKEDIN_ORGANIZATION_ID` | Reads B2B campaign impressions, clicks, and cost. |
| **YouTube Analytics** | `get_youtube_analytics()` | `YOUTUBE_API_KEY`, `YOUTUBE_CHANNEL_ID` | Reads video views, subscribers, and watch time. |

---

### 2.2 Agent 2 — Research & Trends (Free Built-in Methods & Optional APIs)

Agent 2 ko market research aur keyword extraction ke liye kisi bhi **paid ya external API subscription ki bilkul zarurat nahi hai**. System ke andar pehle se hi **100% Free Built-in Research Methods** maujood hain:

#### A. Free Built-in Research Methods (No API Key Required — ₹0 Cost)
1. **WordPress Internal Site Audit & Content Gap Analysis (Built-in)**
   * **File & Function:** `ai_app/agent2.py` ➔ `research_existing_content()` & `identify_content_gaps()`
   * **Source:** Direct WordPress Core REST API (`/wp-json/wp/v2/posts`, `/wp-json/wp/v2/pages`, `/wp-json/wp/v2/categories`, `/wp-json/wp/v2/tags`)
   * **Cost & Setup:** **100% Free** — Koi bahar ki API key nahi chahiye; aapki apni website se direct data scan karta hai.
   * **Kaam:** Website ke existing articles scan karke check karta hai ki kaunse topics cover ho chuke hain aur kaunse missing gaps hain taaki naya article unique aur high-value bane.

2. **Google Trends Direct RSS Feed (Built-in)**
   * **File & Function:** `ai_app/agent2.py` ➔ `get_trending_topics()`
   * **Source:** Public Google Trends XML RSS (`https://trends.google.com/trends/trendingsearches/daily/rss`)
   * **Cost & Setup:** **100% Free** — Zero API key, zero account registration.
   * **Kaam:** Google par aaj ke live trending search topics direct official Google RSS feed se real-time fetch karta hai.

3. **Google Custom Search Engine (Official Google Cloud Free Tier)**
   * **File & Function:** `ai_app/agent2.py` ➔ `research_market()` with `RESEARCH_PROVIDER=google_search`
   * **Source:** Google Cloud Console Custom Search API (`https://www.googleapis.com/customsearch/v1`)
   * **Cost & Setup:** **100 Searches/Day Bilkul Free** (`GOOGLE_SEARCH_ENGINE_ID`, `RESEARCH_API_KEY`).
   * **Kaam:** Google ke direct search results se top 5 web articles ke snippets retrieve karta hai.

4. **Additional Free Research Alternatives (Open Source / Zero Key)**
   * **DuckDuckGo Search:** Free web search without API keys.
   * **Wikipedia Open API:** Free factual definitions, industry history aur background research.
   * **Competitor Blog RSS Feeds:** Free tracking of competitor blog publications.

---

#### B. Optional External Research APIs (For Advanced Scraping / Search Volume)
*Ye sabhi 100% optional hain. Agar inki keys `.env` mein nahi bhi hongi, to bhi Agent 2 upar diye gaye Free Built-in methods aur local intelligence se pura content draft karega:*

| Provider | File Function | `.env` Keys | Purpose | Status |
| :--- | :--- | :--- | :--- | :---: |
| **Tavily Web Search** | `research_market()` | `RESEARCH_PROVIDER=tavily`, `RESEARCH_API_KEY` | Real-time web search for market research & citations. | **Optional** (1,000 free searches/mo) |
| **SerpAPI (Google Trends)** | `get_trending_topics()` | `SERPAPI_API_KEY` | Tracks search interest trends & rising queries. | **Optional** (100 free searches/mo) |
| **Keyword Planner** | `get_keyword_planner_ideas()` | `GOOGLE_ADS_CUSTOMER_ID`, `GOOGLE_ADS_DEVELOPER_TOKEN` | Monthly search volumes & keyword competition. | **Optional** (Free with Google Ads) |

---

### 2.3 Agent 3 — SEO & Advertising Audit APIs
| Provider | File Function | `.env` Keys | Purpose |
| :--- | :--- | :--- | :--- |
| **Google PageSpeed Insights** | `check_page_speed()` | `PAGESPEED_API_KEY` | Core Web Vitals audit (LCP, FID, CLS, Mobile Performance). |
| **Google Ads Audit** | `analyze_google_ads()` | `GOOGLE_ADS_CUSTOMER_ID`, `GOOGLE_ADS_DEVELOPER_TOKEN` | Audits ad copy and CTR performance. |
| **Meta Ads Audit** | `analyze_meta_ads()` | `META_ACCESS_TOKEN`, `META_AD_ACCOUNT_ID` | Audits creative CTR and frequency. |

---

### 2.4 Agent 4 — Social Media & Customer Care APIs
| Provider | File Function | `.env` Keys | Purpose |
| :--- | :--- | :--- | :--- |
| **Facebook Graph API** | `fetch_facebook_comments()` | `FACEBOOK_PAGE_ACCESS_TOKEN`, `FACEBOOK_PAGE_ID` | Ingests comments left on Facebook page posts. |
| **Instagram Graph API** | `fetch_instagram_comments()` | `INSTAGRAM_ACCESS_TOKEN`, `INSTAGRAM_BUSINESS_ACCOUNT_ID` | Ingests comments left on Instagram media. |
| **LinkedIn Page API** | `fetch_linkedin_engagement()` | `LINKEDIN_ACCESS_TOKEN`, `LINKEDIN_ORGANIZATION_ID` | Ingests company page engagement metrics. |
| **YouTube Data API v3** | `fetch_youtube_comments()` | `YOUTUBE_API_KEY`, `YOUTUBE_CHANNEL_ID` | Ingests viewer comment threads on channel videos. |
| **WhatsApp Cloud API** | `fetch_whatsapp_enquiries()` | `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_ACCESS_TOKEN` | Read-only ingest of incoming customer messages. |
| **CRM Adapter** | `sync_lead_to_crm()` | `CRM_PROVIDER`, `CRM_API_BASE_URL`, `CRM_API_TOKEN` | Syncs leads to internal MySQL `Lead` model or external webhook. |

---

## 3. Summary Comparison Table (All APIs)

| # | API / Provider | Type | Which Agent? | Purpose | Cost / Tier |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **1** | **WordPress Core REST API** | Website CMS | Agents 1, 2, 3, 4 | Drafts, Media, Comments, Categories, Tags | **100% Free** (Built into WordPress) |
| **2** | **Research & Trends** | Web / Site Research | Agent 2 | **Built-in:** WP Site Audit & Google Trends RSS (Zero Key)<br>**Optional:** Tavily, SerpAPI, Google Custom Search | **100% Free Built-in** (Optional external APIs available) |
| **3** | **Google Analytics 4** | Web Analytics | Agents 1 & 3 | Visitor traffic, bounce rate | **100% Free** (Google Cloud Console) |
| **4** | **Google Search Console** | SEO Rankings | Agents 1 & 3 | Search queries, average position | **100% Free** (Google Cloud Console) |
| **5** | **Google PageSpeed** | Web Vitals | Agent 3 | Page performance score | **100% Free** (Google API Console) |
| **6** | **Google Ads API** | Ad Campaign Data | Agents 1 & 3 | Spend, clicks, conversions | Free API with active Google Ads account |
| **7** | **Meta Marketing API** | FB/IG Ad Spend | Agents 1 & 3 | Ad set spend & CPC | **100% Free** (Meta for Developers) |
| **8** | **Facebook Graph API** | Page Comments | Agent 4 | Ingest page comments | **100% Free** (Meta for Developers) |
| **9** | **Instagram Graph API** | Media Comments | Agent 4 | Ingest post comments | **100% Free** (Meta for Developers) |
| **10** | **LinkedIn Marketing API** | B2B Performance | Agents 1 & 4 | Page engagement & ads | Free API access |
| **11** | **YouTube Data API v3** | Video Comments | Agents 1 & 4 | Video comments & stats | **100% Free** (Google Cloud Console) |
| **12** | **WhatsApp Cloud API** | Message Ingest | Agent 4 | Inbound customer messages | Free tier (1,000 conversations/mo free) |

---

## 4. Quick WordPress Setup & Credentials Configuration Guide

To connect your WordPress website to all 4 agents, add your credentials into your `.env` file:

```env
# ==============================================================================
# WORDPRESS BUSINESS WEBSITE CONFIGURATION (Connects all 4 AI Agents)
# ==============================================================================
WORDPRESS_SITE_URL=https://your-wordpress-site.com
WORDPRESS_USERNAME=your_username
WORDPRESS_APPLICATION_PASSWORD=abcd efgh ijkl mnop qrst uvwx
WORDPRESS_DRAFT_ONLY=true
```

### How to Generate the WordPress Application Password (1 Minute):
1. Log in to your WordPress Admin dashboard (`https://your-site.com/wp-admin`).
2. Navigate to **Users** ➔ **Profile** (or edit an Administrator/Editor user).
3. Scroll down to the **Application Passwords** section.
4. Set name: `Django AI Agents`.
5. Click **Add New Application Password**.
6. Copy the generated 24-character code (e.g. `abcd efgh ijkl mnop qrst uvwx`).
7. Paste into `.env` as `WORDPRESS_APPLICATION_PASSWORD` and save.
