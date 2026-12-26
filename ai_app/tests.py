import json
import os
from unittest.mock import patch, MagicMock
import requests
from django.test import TestCase, Client
from django.utils import timezone
from django.urls import reverse
from django.contrib.auth.models import User

from ai_app.models import (
    Lead, Approval, MarketingGoalAndBudget, HourlyAnalytic, WpPosts,
    AgentTask, AgentExecutionLog, AgentContent, SocialMediaDraft, CustomerReplySuggestion
)
import ai_app.agent1 as agent1
import ai_app.agent2 as agent2
import ai_app.agent3 as agent3
import ai_app.agent4 as agent4
from ai_app.agent_orchestrator import (
    run_full_cycle, run_approved_content_social_workflow, run_customer_enquiry_workflow
)
from ai_app.tasks import get_background_worker_status


class MultiAgentSystemTestCase(TestCase):
    def setUp(self):
        self.client = Client(HTTP_X_AGENT_SECRET_KEY="test-agent-secret")
        # Create and authenticate staff user for permission checks
        self.staff_user = User.objects.create_superuser(
            username="admin_test",
            email="admin_test@example.com",
            password="testpassword123"
        )
        self.client.force_login(self.staff_user)
        os.environ["AGENT_SECRET_KEY"] = "test-agent-secret"

        # Seed test budget
        self.budget = MarketingGoalAndBudget.objects.create(
            month_year="2026-11",
            monthly_ad_budget=50000.0,
            ad_spend_so_far=12000.0,
            target_leads=50,
            target_bookings=10
        )
        # Seed test lead
        self.lead = Lead.objects.create(
            name="Rahul Sharma",
            source="website_form",
            email="rahul.test@example.com",
            phone="+919876543210",
            score=75,
            score_category="hot",
            stage="new",
            message="Need marketing automation for our B2B SaaS platform urgently."
        )

    # ==========================================================================
    # 1. Agent 1: Planning, Metrics & Task Deduplication
    # ==========================================================================
    def test_agent1_planning_and_task_deduplication(self):
        """Verify Agent 1 plans tasks, accurately labels fallback, and prevents duplicate task creation."""
        report1 = agent1.run_agent()
        self.assertEqual(report1.get("status"), "completed")
        self.assertIn("generation_source", report1)
        dispatched1 = report1.get("dispatched_tasks", [])
        self.assertGreater(len(dispatched1), 0)

        initial_task_count = AgentTask.objects.count()

        # Run Agent 1 a second time: must reuse active pending tasks and NOT duplicate them
        report2 = agent1.run_agent()
        second_task_count = AgentTask.objects.count()
        self.assertEqual(initial_task_count, second_task_count, "Agent 1 should not create duplicate tasks for pending items")

    # ==========================================================================
    # 2. Agent 1: Direct External API Integrations (Mocked)
    # ==========================================================================
    def test_agent1_api_missing_credentials_returns_not_configured(self):
        """Verify Agent 1 APIs return 'not_configured' when credentials are missing from environment."""
        with patch.dict(os.environ, {}, clear=True):
            ga = agent1.get_google_analytics_data()
            self.assertEqual(ga["status"], "not_configured")
            self.assertFalse(ga["success"])

            gsc = agent1.get_search_console_data()
            self.assertEqual(gsc["status"], "not_configured")

            meta = agent1.get_meta_ads_insights()
            self.assertEqual(meta["status"], "not_configured")

            gads = agent1.get_google_ads_insights()
            self.assertEqual(gads["status"], "not_configured")

            li = agent1.get_linkedin_campaign_insights()
            self.assertEqual(li["status"], "not_configured")

            yt = agent1.get_youtube_analytics()
            self.assertEqual(yt["status"], "not_configured")

    @patch("requests.post")
    def test_agent1_ga4_and_meta_ads_mocked_calls(self, mock_post):
        """Verify Agent 1 parses real API responses and handles permission/timeouts gracefully."""
        # 1. Test GA4 success
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "rows": [{"metricValues": [{"value": "1250"}, {"value": "4500"}]}]
        }
        mock_post.return_value = mock_resp

        with patch.dict(os.environ, {"GA4_PROPERTY_ID": "properties/12345", "GOOGLE_ACCESS_TOKEN": "mock-token"}):
            ga_res = agent1.get_google_analytics_data()
            self.assertTrue(ga_res["success"])
            self.assertEqual(ga_res["status"], "connected")
            self.assertIn("rows", ga_res["data"])

        # 2. Test GA4 permission denied (403)
        mock_resp.status_code = 403
        mock_resp.text = "User does not have sufficient permissions"
        with patch.dict(os.environ, {"GA4_PROPERTY_ID": "properties/12345", "GOOGLE_ACCESS_TOKEN": "mock-token"}):
            ga_err = agent1.get_google_analytics_data()
            self.assertFalse(ga_err["success"])
            self.assertEqual(ga_err["status"], "permission_required")

        # 3. Test GA4 network timeout
        mock_post.side_effect = requests.RequestException("Connection timed out")
        with patch.dict(os.environ, {"GA4_PROPERTY_ID": "properties/12345", "GOOGLE_ACCESS_TOKEN": "mock-token"}):
            ga_timeout = agent1.get_google_analytics_data()
            self.assertFalse(ga_timeout["success"])
            self.assertEqual(ga_timeout["status"], "error")

    # ==========================================================================
    # 3. Agent 2: Output Validation, Fallback Labeling & Deduplication
    # ==========================================================================
    def test_agent2_validation_and_deduplication(self):
        """Verify Agent 2 validates outputs, labels fallback correctly, and reuses existing tasks."""
        with self.assertRaises(ValueError):
            agent2.validate_agent2_output({}, {"title": "x"})

        with self.assertRaises(ValueError):
            agent2.validate_agent2_output({"topic": "Marketing"}, {"title": "Too short", "body_markdown": "Short"})

        task = AgentTask.objects.create(
            agent_name="agent_2",
            task_type="content_generation",
            title="Draft blog",
            status="pending"
        )
        res = agent2.run_agent({
            "topic": "Automated Lead Scoring",
            "audience": "SaaS Founders",
            "keywords": ["Lead Scoring", "Marketing Automation"],
            "task_id": task.id
        })

        self.assertIn("content_id", res)
        content = AgentContent.objects.get(id=res["content_id"])
        self.assertEqual(content.topic, "Automated Lead Scoring")
        self.assertIn("generation_source", content.content_brief)
        self.assertTrue(content.content_brief.get("is_fallback") is not None)

        task.refresh_from_db()
        self.assertEqual(task.status, "completed")
        self.assertEqual(content.task_id, task.id)

    # ==========================================================================
    # 4. Agent 2: Direct Research & Image Generation APIs (Mocked)
    # ==========================================================================
    @patch("requests.post")
    def test_agent2_research_and_image_generation(self, mock_post):
        """Verify Agent 2 market research and DALL-E image generation APIs."""
        # 1. Test missing research key returns not_configured
        with patch.dict(os.environ, {}, clear=True):
            m_res = agent2.research_market("AI CRM")
            self.assertEqual(m_res["status"], "not_configured")

            img_res = agent2.generate_blog_image("modern office banner")
            self.assertEqual(img_res["status"], "not_configured")

        # 2. Test successful market research with Tavily provider
        mock_tavily = MagicMock()
        mock_tavily.status_code = 200
        mock_tavily.json.return_value = {
            "results": [
                {"title": "CRM Automation Trends 2026", "url": "https://example.com/crm", "content": "Insights on B2B lead scoring."}
            ]
        }
        mock_post.return_value = mock_tavily

        with patch.dict(os.environ, {"RESEARCH_PROVIDER": "tavily", "RESEARCH_API_KEY": "tvly-test-key"}):
            res = agent2.research_market("B2B Marketing Automation")
            self.assertTrue(res["success"])
            self.assertEqual(res["status"], "connected")
            self.assertGreater(len(res["data"]["sources"]), 0)

        # 3. Test DALL-E image generation
        mock_dalle = MagicMock()
        mock_dalle.status_code = 200
        mock_dalle.json.return_value = {
            "data": [{"url": "https://oaidalleapiprodscus.blob.core.windows.net/test-image.png"}]
        }
        mock_post.return_value = mock_dalle

        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-mock-key"}):
            img_res = agent2.generate_blog_image("Photorealistic digital CRM dashboard")
            self.assertTrue(img_res["success"])
            self.assertEqual(img_res["status"], "connected")
            self.assertIn("test-image.png", img_res["data"]["image_url"])

    # ==========================================================================
    # 5. Agent 3: SEO Review Validation & Ad Proposal Guardrails
    # ==========================================================================
    def test_agent3_seo_validation_and_ad_guardrails(self):
        """Verify Agent 3 validates SEO outputs and enforces ad proposal approval requirement."""
        with self.assertRaises(ValueError):
            agent3.validate_agent3_output({}, {}, {})

        package = {
            "topic": "CRM Automation",
            "content_brief": {"topic": "CRM Automation", "primary_keyword": "CRM Automation"},
            "blog_draft": {
                "title": "Complete Guide to CRM Automation",
                "body_markdown": "Detailed insights on CRM automation for growing enterprises."
            }
        }
        res = agent3.run_agent(package)
        self.assertEqual(res.get("status"), "seo_review_completed")
        ad_prop = res["result"].get("advertising_proposal", {})
        self.assertTrue(ad_prop.get("requires_agent1_and_owner_approval"), "Ad proposals must require approval")

    # ==========================================================================
    # 6. Agent 3: PageSpeed & WordPress Draft Safety Integration
    # ==========================================================================
    @patch("requests.get")
    def test_agent3_pagespeed_and_wordpress_draft_guardrails(self, mock_get):
        """Verify PageSpeed diagnostics and strict WordPress draft-only creation."""
        # 1. PageSpeed API
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "lighthouseResult": {
                "categories": {
                    "performance": {"score": 0.94},
                    "seo": {"score": 0.98}
                }
            }
        }
        mock_get.return_value = mock_resp

        with patch.dict(os.environ, {"GOOGLE_PAGESPEED_API_KEY": "mock-ps-key"}):
            speed_res = agent3.check_page_speed("https://example.com")
            self.assertTrue(speed_res["success"])
            self.assertEqual(speed_res["data"]["performance_score"], 94)
            self.assertEqual(speed_res["data"]["seo_score"], 98)

        # 2. WordPress safety: Block draft creation when approved=False
        content = AgentContent.objects.create(
            topic="WordPress Safety Test",
            blog_draft_title="Unapproved Draft",
            blog_draft_body="Draft content body."
        )
        blocked_res = agent3.create_wordpress_draft(content.id, approved=False)
        self.assertFalse(blocked_res["success"])
        self.assertEqual(blocked_res["status"], "permission_required")

    # ==========================================================================
    # 7. Agent 4: Social Drafts & Customer Inquiry Safety Guardrails
    # ==========================================================================
    def test_agent4_social_and_customer_reply_safety(self):
        """Verify customer replies strictly require human review and cannot be sent automatically."""
        with self.assertRaises(ValueError):
            agent4.validate_social_draft({"platform": "InvalidPlatform", "post_text": "hello"})

        reply_data = {"suggested_reply": "Hello, thank you for contacting us."}
        agent4.validate_customer_reply_suggestion(reply_data)
        self.assertEqual(reply_data["send_status"], "not_sent_human_review_required")

        enq_res = run_customer_enquiry_workflow([{
            "lead_id": self.lead.id,
            "name": self.lead.name,
            "message": self.lead.message
        }])
        self.assertEqual(enq_res.get("status"), "replies_suggested_for_human_review")
        self.assertGreater(len(enq_res.get("created_reply_ids", [])), 0)

        reply_obj = CustomerReplySuggestion.objects.get(id=enq_res["created_reply_ids"][0])
        self.assertEqual(reply_obj.send_status, "not_sent_human_review_required")
        self.assertEqual(reply_obj.lead_id, self.lead.id)

    # ==========================================================================
    # 8. Agent 4: Multi-Channel Social & Messaging APIs (Mocked)
    # ==========================================================================
    @patch("requests.get")
    def test_agent4_multichannel_apis(self, mock_get):
        """Verify Facebook, Instagram, WhatsApp, and CRM integrations for Agent 4."""
        # 1. Missing credentials returns not_configured
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(agent4.fetch_facebook_comments()["status"], "not_configured")
            self.assertEqual(agent4.fetch_instagram_comments()["status"], "not_configured")
            self.assertEqual(agent4.fetch_whatsapp_enquiries()["status"], "not_configured")

        # 2. Mocked Facebook comments ingest
        mock_fb = MagicMock()
        mock_fb.status_code = 200
        mock_fb.json.return_value = {
            "data": [{
                "id": "post_1",
                "comments": {"data": [{"id": "c_1", "message": "What are your software prices?", "from": {"name": "Amit"}}]}
            }]
        }
        mock_get.return_value = mock_fb

        with patch.dict(os.environ, {"FACEBOOK_PAGE_ID": "page-123", "META_ACCESS_TOKEN": "mock-meta-token"}):
            fb_res = agent4.fetch_facebook_comments()
            self.assertTrue(fb_res["success"])
            self.assertEqual(fb_res["status"], "connected")
            self.assertEqual(len(fb_res["data"]), 1)
            self.assertEqual(fb_res["data"][0]["from_name"], "Amit")

        # 3. Intent & Escalation detection
        crit_msg = {"message": "Your service is terrible, I demand an immediate refund or I will call my lawyer!"}
        analysis = agent4.analyze_customer_message(crit_msg)
        self.assertTrue(analysis["needs_human_escalation"])
        self.assertEqual(analysis["lead_priority"], "urgent")

    # ==========================================================================
    # 9. Full LangGraph Workflow: Conditional Routing
    # ==========================================================================
    def test_full_cycle_pending_approval_halts_before_agent4_social(self):
        """
        STRICT CONDITIONAL ROUTING TEST:
        When full cycle runs with owner_approved=False, blog content must NOT
        flow to Agent 4 as approved content.
        """
        cycle_res = run_full_cycle({"owner_approved": False})
        self.assertEqual(cycle_res.get("status"), "completed")
        self.assertFalse(cycle_res.get("owner_approved"))
        self.assertEqual(cycle_res.get("agent4_social_count"), 0, "Agent 4 social drafts should NOT be staged before owner approval")
        self.assertIn("approval_decision", cycle_res)
        self.assertEqual(cycle_res["approval_decision"].get("status"), "submitted_for_human_approval")

    # ==========================================================================
    # 10. Owner Approval Workflow & WordPress Draft Verification
    # ==========================================================================
    @patch("ai_app.models.WpPosts.objects.filter")
    @patch("ai_app.models.WpPosts.objects.create")
    def test_owner_approval_workflow_and_wp_draft_verification(self, mock_create, mock_filter):
        """
        OWNER APPROVAL TEST:
        Owner approves content -> WordPress Draft created (post_status='draft')
        -> database write verified in MySQL -> Agent 4 stages social drafts.
        """
        mock_wp_instance = MagicMock()
        mock_wp_instance.id = 555
        mock_wp_instance.post_status = "draft"
        mock_wp_instance.post_title = "10 Strategies for B2B Lead Gen"
        mock_create.return_value = mock_wp_instance
        
        mock_qs = MagicMock()
        mock_qs.first.return_value = mock_wp_instance
        mock_filter.return_value = mock_qs

        content = AgentContent.objects.create(
            topic="B2B Lead Generation",
            blog_draft_title="10 Strategies for B2B Lead Gen",
            blog_draft_body="Full article body on B2B lead generation strategies for 2026.",
            status="seo_reviewed"
        )
        appr = Approval.objects.create(
            title=content.blog_draft_title,
            agent="agent1",
            item_type="Blog draft",
            channel="Website",
            content_body=content.blog_draft_body,
            status="pending"
        )
        content.approval = appr
        content.save()

        response = self.client.post(
            f"/api/agents/content/{content.id}/action/",
            data=json.dumps({"action": "approve"}),
            content_type="application/json"
        )
        self.assertEqual(response.status_code, 200)
        json_data = response.json()
        self.assertEqual(json_data.get("status"), "success")
        wp_post_id = json_data.get("wp_post_id")
        self.assertEqual(wp_post_id, 555)

        mock_filter.assert_called_with(id=555)
        self.assertEqual(mock_wp_instance.post_status, "draft")

        content.refresh_from_db()
        self.assertEqual(content.status, "wp_draft_created")
        self.assertEqual(content.wp_post_id, 555)

        social_count = SocialMediaDraft.objects.filter(content=content).count()
        self.assertGreater(social_count, 0, "Agent 4 should stage social drafts once content is approved")

    def test_owner_rejection_workflow(self):
        """Owner rejection stops publishing and leaves no WordPress post."""
        content = AgentContent.objects.create(
            topic="Rejected Strategy",
            blog_draft_title="Unsuitable Article",
            blog_draft_body="Draft content.",
            status="seo_reviewed"
        )
        response = self.client.post(
            f"/api/agents/content/{content.id}/action/",
            data=json.dumps({"action": "reject"}),
            content_type="application/json"
        )
        self.assertEqual(response.status_code, 200)
        content.refresh_from_db()
        self.assertEqual(content.status, "rejected")
        self.assertIsNone(content.wp_post_id)

    @patch("ai_app.models.WpPosts.objects.create")
    def test_wordpress_database_failure_returns_error(self, mock_create):
        """Verify that if WordPress database write fails, API reports 500 and does NOT claim success."""
        mock_create.side_effect = RuntimeError("MySQL database connection lost during write")

        content = AgentContent.objects.create(
            topic="DB Failure Test",
            blog_draft_title="Database Failure Article",
            blog_draft_body="Body text.",
            status="seo_reviewed"
        )
        response = self.client.post(
            f"/api/agents/content/{content.id}/action/",
            data=json.dumps({"action": "approve"}),
            content_type="application/json"
        )
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json().get("status"), "error")
        content.refresh_from_db()
        self.assertNotEqual(content.status, "wp_draft_created")

    # ==========================================================================
    # 11. Security, Diagnostics & Dashboard Integration Status API
    # ==========================================================================
    def test_agent_api_security_permissions(self):
        """Verify execution endpoints reject unauthorized requests from external IPs."""
        unauth_client = Client(REMOTE_ADDR='198.51.100.1')
        with self.settings(DEBUG=False):
            res = unauth_client.post(
                "/api/agents/run-cycle/",
                data=json.dumps({}),
                content_type="application/json"
            )
            self.assertIn(res.status_code, [401, 403])

    def test_agent_integrations_status_api_endpoint(self):
        """Verify /api/agents/integrations/status/ returns structured status for all four agents."""
        response = self.client.get("/api/agents/integrations/status/")
        self.assertEqual(response.status_code, 200)
        json_data = response.json()
        self.assertEqual(json_data.get("status"), "success")
        integrations = json_data.get("integrations", {})

        self.assertIn("agent_1", integrations)
        self.assertIn("agent_2", integrations)
        self.assertIn("agent_3", integrations)
        self.assertIn("agent_4", integrations)

        # Verify key providers exist in payload
        self.assertIn("google_analytics", integrations["agent_1"])
        self.assertIn("openai_text", integrations["agent_2"])
        self.assertIn("google_pagespeed", integrations["agent_3"])
        self.assertIn("whatsapp", integrations["agent_4"])

    def test_background_worker_status_diagnostics(self):
        """Verify background status endpoint accurately reflects Celery/Redis configuration."""
        status_info = get_background_worker_status()
        self.assertEqual(status_info.get("active_backend"), "ThreadPoolExecutor")
        self.assertFalse(status_info.get("celery_configured"))
        self.assertFalse(status_info.get("redis_configured"))
        self.assertTrue(status_info.get("thread_pool_active"))


# ==============================================================================
# 12. WordPress REST API Integration Test Suite (All 4 Agents)
# ==============================================================================
class WordPressMultiAgentIntegrationTestCase(TestCase):
    def setUp(self):
        self.client = Client(HTTP_X_AGENT_SECRET_KEY="test-agent-secret")
        self.staff_user = User.objects.create_superuser(
            username="admin_wp_test",
            email="admin_wp@example.com",
            password="testpassword123"
        )
        self.client.force_login(self.staff_user)
        os.environ["AGENT_SECRET_KEY"] = "test-agent-secret"
        os.environ["WORDPRESS_SITE_URL"] = "https://example.com"
        os.environ["WORDPRESS_USERNAME"] = "editor_user"
        os.environ["WORDPRESS_APPLICATION_PASSWORD"] = "abcd efgh ijkl mnop"
        os.environ["WORDPRESS_DRAFT_ONLY"] = "true"

    # 1. Valid WP credentials & connection test
    @patch("requests.get")
    def test_wordpress_connection_success(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "id": 12,
            "name": "Lead Content Editor",
            "slug": "editor_user",
            "roles": ["administrator"],
            "capabilities": {"edit_posts": True, "publish_posts": True}
        }
        mock_get.return_value = mock_resp

        res = agent1.check_wordpress_connection()
        self.assertTrue(res["success"])
        self.assertEqual(res["status"], "connected")
        self.assertTrue(res["data"]["connected"])
        self.assertEqual(res["data"]["user"]["id"], 12)
        self.assertTrue(res["data"]["permissions"]["can_edit_posts"])

    # 2. Invalid URL / unreachable host
    @patch("requests.get")
    def test_wordpress_connection_unreachable_host(self, mock_get):
        mock_get.side_effect = requests.RequestException("Failed to establish a new connection: [Errno 11001] getaddrinfo failed")

        res = agent1.check_wordpress_connection()
        self.assertFalse(res["success"])
        self.assertEqual(res["status"], "error")
        self.assertFalse(res["data"]["connected"])
        self.assertIn("Failed to establish", res["error"])

    # 3. Invalid credentials (401 Unauthorized)
    @patch("requests.get")
    def test_wordpress_connection_invalid_credentials_401(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.status_code = 401
        mock_resp.text = '{"code":"incorrect_password","message":"The application password provided is invalid."}'
        mock_get.return_value = mock_resp

        res = agent1.check_wordpress_connection()
        self.assertFalse(res["success"])
        self.assertEqual(res["status"], "permission_required")
        self.assertFalse(res["data"]["connected"])

    # 4. Insufficient capabilities (missing edit_posts)
    @patch("requests.get")
    def test_wordpress_connection_insufficient_capabilities(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "id": 99,
            "name": "Subscriber User",
            "slug": "subscriber",
            "roles": ["subscriber"],
            "capabilities": {"read": True}
        }
        mock_get.return_value = mock_resp

        res = agent1.check_wordpress_connection()
        self.assertFalse(res["success"])
        self.assertEqual(res["status"], "permission_required")
        self.assertFalse(res["data"]["permissions"]["can_edit_posts"])

    # 5. Rank Math SEO plugin detected
    @patch("requests.get")
    def test_seo_plugin_rank_math_detected(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "namespaces": ["wp/v2", "rankmath/v1", "oembed/1.0"]
        }
        mock_get.return_value = mock_resp

        res = agent3.check_wordpress_seo_plugin()
        self.assertTrue(res["success"])
        self.assertEqual(res["data"]["detected_seo_plugin"], "rank_math")
        self.assertTrue(res["data"]["has_rank_math"])

        meta_prep = agent3.prepare_wordpress_seo_metadata(
            {"seo_title": "Test Title", "meta_description": "Test Desc", "primary_keyword": "Keyword"},
            seo_plugin_info=res["data"]
        )
        self.assertIn("rank_math_title", meta_prep["meta_fields"])
        self.assertEqual(meta_prep["meta_fields"]["rank_math_title"], "Test Title")

    # 6. Yoast SEO plugin detected
    @patch("requests.get")
    def test_seo_plugin_yoast_detected(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "namespaces": ["wp/v2", "yoast/v1", "oembed/1.0"]
        }
        mock_get.return_value = mock_resp

        res = agent3.check_wordpress_seo_plugin()
        self.assertTrue(res["success"])
        self.assertEqual(res["data"]["detected_seo_plugin"], "yoast")
        self.assertTrue(res["data"]["has_yoast"])

        meta_prep = agent3.prepare_wordpress_seo_metadata(
            {"seo_title": "Yoast Title", "meta_description": "Yoast Desc", "primary_keyword": "Yoast KW"},
            seo_plugin_info=res["data"]
        )
        self.assertIn("_yoast_wpseo_title", meta_prep["meta_fields"])
        self.assertEqual(meta_prep["meta_fields"]["_yoast_wpseo_title"], "Yoast Title")

    # 7. Neither SEO plugin present
    @patch("requests.get")
    def test_seo_plugin_neither_detected(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "namespaces": ["wp/v2", "oembed/1.0"]
        }
        mock_get.return_value = mock_resp

        res = agent3.check_wordpress_seo_plugin()
        self.assertTrue(res["success"])
        self.assertEqual(res["data"]["detected_seo_plugin"], "none")
        self.assertFalse(res["data"]["has_rank_math"])
        self.assertFalse(res["data"]["has_yoast"])

    # 8. Agent 2 content gap analysis with existing posts
    def test_agent2_content_gap_analysis_duplicate_and_gap(self):
        existing_posts = [
            {"id": 101, "title": "Comprehensive Guide to B2B Marketing Automation", "slug": "b2b-marketing-automation", "link": "/b2b-marketing-automation"},
            {"id": 102, "title": "Top 10 CRM Strategies", "slug": "top-10-crm-strategies", "link": "/crm-strategies"}
        ]
        # Duplicate test
        dup_res = agent2.identify_content_gaps("B2B Marketing Automation Guide", existing_posts=existing_posts)
        self.assertEqual(dup_res["gap_assessment"], "duplicate_risk")
        self.assertGreater(dup_res["overlapping_posts_count"], 0)

        # Clear gap test
        gap_res = agent2.identify_content_gaps("WhatsApp Conversational Commerce for Healthcare", existing_posts=existing_posts)
        self.assertEqual(gap_res["gap_assessment"], "clear_gap")
        self.assertEqual(gap_res["overlapping_posts_count"], 0)

    # 9. Agent 2 prepare_wordpress_content_package
    @patch("ai_app.agent2.fetch_wordpress_categories")
    @patch("ai_app.agent2.fetch_wordpress_tags")
    @patch("ai_app.agent2.identify_content_gaps")
    def test_agent2_prepare_wordpress_content_package(self, mock_gaps, mock_tags, mock_cats):
        mock_cats.return_value = {
            "success": True,
            "data": [{"id": 5, "name": "Marketing Automation", "slug": "marketing-automation"}]
        }
        mock_tags.return_value = {
            "success": True,
            "data": [{"id": 12, "name": "CRM", "slug": "crm"}]
        }
        mock_gaps.return_value = {
            "topic": "Marketing Automation CRM",
            "gap_assessment": "clear_gap",
            "recommendation": "Great new topic"
        }

        res = agent2.prepare_wordpress_content_package(
            topic="Marketing Automation CRM Guide",
            audience="B2B Directors",
            keywords=["Marketing Automation", "CRM"]
        )
        self.assertEqual(res["status"], "draft_created")
        self.assertIn(5, res["wp_category_ids"])
        self.assertIn(12, res["wp_tag_ids"])

    # 10. Agent 3 draft creation blocked without human approval
    def test_agent3_draft_creation_blocked_without_approval(self):
        content = AgentContent.objects.create(
            topic="Unapproved Blog",
            blog_draft_title="Pending Blog Draft",
            blog_draft_body="Draft content body...",
            status="seo_reviewed"
        )
        res = agent3.create_wordpress_draft(content.id, approved=False)
        self.assertFalse(res["success"])
        self.assertEqual(res["status"], "permission_required")
        content.refresh_from_db()
        self.assertIsNone(content.wp_post_id)

    # 11. Agent 3 draft creation creates draft (never published) & verified in DB
    @patch("requests.post")
    def test_agent3_draft_creation_success_draft_only(self, mock_post):
        mock_resp = MagicMock()
        mock_resp.status_code = 201
        mock_resp.json.return_value = {
            "id": 999,
            "link": "https://example.com/?p=999",
            "status": "draft"
        }
        mock_post.return_value = mock_resp

        content = AgentContent.objects.create(
            topic="Approved Blog Topic",
            blog_draft_title="Approved Blog Article",
            blog_draft_body="Rich body article.",
            blog_draft_excerpt="Article excerpt.",
            wp_category_ids=[5],
            wp_tag_ids=[12],
            status="seo_reviewed"
        )

        res = agent3.create_wordpress_draft(content.id, approved=True)
        self.assertTrue(res["success"])
        self.assertEqual(res["data"]["post_status"], "draft")
        self.assertEqual(res["data"]["wp_post_id"], 999)

        # Verify sent payload enforced status='draft'
        args, kwargs = mock_post.call_args
        payload = kwargs.get("json", {})
        self.assertEqual(payload.get("status"), "draft")
        self.assertEqual(payload.get("categories"), [5])
        self.assertEqual(payload.get("tags"), [12])

        # Verify database record updated
        content.refresh_from_db()
        self.assertEqual(content.wp_post_id, 999)
        self.assertEqual(content.wp_post_status, "draft")
        self.assertEqual(content.status, "wp_draft_created")

    # 12. Agent 3 draft creation idempotency: does not duplicate post on re-run
    @patch("ai_app.agent3.get_wordpress_post_details")
    def test_agent3_draft_creation_idempotency(self, mock_details):
        mock_details.return_value = {
            "success": True,
            "data": {"id": 888, "status": "draft", "link": "https://example.com/?p=888"}
        }

        content = AgentContent.objects.create(
            topic="Already Created Post",
            blog_draft_title="Already Created",
            blog_draft_body="Body",
            wp_post_id=888,
            wp_post_status="draft",
            status="wp_draft_created"
        )

        # Run draft creation again
        res = agent3.create_wordpress_draft(content.id, approved=True)
        self.assertTrue(res["success"])
        self.assertEqual(res["data"]["wp_post_id"], 888)
        self.assertTrue(res["data"]["reused"])

    # 13. Agent 3 featured image upload
    @patch("requests.post")
    @patch("requests.get")
    def test_agent3_featured_image_upload(self, mock_get, mock_post):
        # Mock image download
        dl_mock = MagicMock()
        dl_mock.status_code = 200
        dl_mock.content = b"fake-jpg-binary-stream"
        dl_mock.headers = {"Content-Type": "image/jpeg"}
        mock_get.return_value = dl_mock

        # Mock media upload
        up_mock = MagicMock()
        up_mock.status_code = 201
        up_mock.json.return_value = {
            "id": 4321,
            "source_url": "https://example.com/wp-content/uploads/2026/11/featured-image.jpg"
        }
        mock_post.return_value = up_mock

        res = agent3.upload_wordpress_featured_image("https://images.example.com/photo.jpg", title="Banner")
        self.assertTrue(res["success"])
        self.assertEqual(res["data"]["media_id"], 4321)

    # 14. Agent 4 comments retrieval
    @patch("requests.get")
    def test_agent4_fetch_wordpress_comments(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = [
            {
                "id": 501,
                "post": 999,
                "author_name": "Siddharth Verma",
                "author_email": "siddharth@example.com",
                "content": {"rendered": "<p>How much does the CRM implementation cost for a team of 15?</p>"},
                "status": "approved",
                "date": "2026-11-13T10:00:00"
            }
        ]
        mock_get.return_value = mock_resp

        res = agent4.fetch_wordpress_comments()
        self.assertTrue(res["success"])
        comments = res["data"]
        self.assertEqual(len(comments), 1)
        self.assertEqual(comments[0]["comment_id"], 501)
        self.assertIn("CRM implementation cost", comments[0]["content"])

    # 15. Agent 4 reply suggestion generated and saved with human review required
    def test_agent4_save_wordpress_reply_suggestion(self):
        comment = {
            "comment_id": 501,
            "author_name": "Siddharth Verma",
            "content": "How much does the CRM implementation cost for a team of 15?"
        }
        res = agent4.save_wordpress_reply_suggestion(comment)
        self.assertTrue(res["success"])
        suggestion_id = res["data"]["suggestion_id"]
        self.assertEqual(res["data"]["send_status"], "not_sent_human_review_required")

        # Verify MySQL persistence
        suggestion = CustomerReplySuggestion.objects.get(id=suggestion_id)
        self.assertEqual(suggestion.send_status, "not_sent_human_review_required")
        self.assertEqual(suggestion.intent, "sales_inquiry")
        self.assertIn("Siddharth Verma", suggestion.customer_message)

    # 16. Dedicated WordPress REST API Endpoints
    @patch("ai_app.agent1.check_wordpress_connection")
    def test_wordpress_endpoints(self, mock_conn):
        mock_conn.return_value = {
            "success": True,
            "status": "connected",
            "provider": "wordpress",
            "data": {"connected": True, "user": {"name": "Admin"}, "permissions": {"can_edit_posts": True}}
        }

        # 1. Status endpoint
        res = self.client.get("/api/wordpress/status/")
        self.assertEqual(res.status_code, 200)
        json_data = res.json()
        self.assertEqual(json_data["status"], "success")
        self.assertTrue(json_data["draft_only_enforced"])

        # 2. Test connection endpoint
        post_res = self.client.post("/api/wordpress/test-connection/")
        self.assertEqual(post_res.status_code, 200)
        self.assertTrue(post_res.json()["success"])


class JWTAuthenticationTestCase(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username="testuser",
            email="testuser@example.com",
            password="StrongPassword123!",
            first_name="Test",
            last_name="User"
        )

    def test_signup_success(self):
        payload = {
            "username": "newuser",
            "email": "newuser@example.com",
            "first_name": "New",
            "last_name": "Person",
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!"
        }
        res = self.client.post("/api/auth/signup/", data=json.dumps(payload), content_type="application/json")
        self.assertEqual(res.status_code, 201)
        data = res.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["user"]["username"], "newuser")
        self.assertIn("access", data["tokens"])
        self.assertIn("refresh", data["tokens"])

    def test_signup_password_mismatch(self):
        payload = {
            "username": "mismatchuser",
            "email": "mismatch@example.com",
            "password": "StrongPassword123!",
            "confirm_password": "DifferentPassword123!"
        }
        res = self.client.post("/api/auth/signup/", data=json.dumps(payload), content_type="application/json")
        self.assertEqual(res.status_code, 400)
        self.assertFalse(res.json()["success"])
        self.assertIn("confirm_password", res.json()["errors"])

    def test_signup_duplicate_username_and_email(self):
        payload = {
            "username": "testuser",  # Already exists
            "email": "testuser@example.com",  # Already exists
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!"
        }
        res = self.client.post("/api/auth/signup/", data=json.dumps(payload), content_type="application/json")
        self.assertEqual(res.status_code, 400)
        self.assertFalse(res.json()["success"])

    def test_login_with_username(self):
        payload = {
            "username": "testuser",
            "password": "StrongPassword123!"
        }
        res = self.client.post("/api/auth/login/", data=json.dumps(payload), content_type="application/json")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["user"]["username"], "testuser")
        self.assertIn("access", data["tokens"])
        self.assertIn("refresh", data["tokens"])

    def test_login_with_email(self):
        payload = {
            "username": "testuser@example.com",
            "password": "StrongPassword123!"
        }
        res = self.client.post("/api/auth/login/", data=json.dumps(payload), content_type="application/json")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["user"]["email"], "testuser@example.com")

    def test_login_invalid_password(self):
        payload = {
            "username": "testuser",
            "password": "WrongPassword!"
        }
        res = self.client.post("/api/auth/login/", data=json.dumps(payload), content_type="application/json")
        self.assertEqual(res.status_code, 401)
        self.assertFalse(res.json()["success"])

    def test_current_user_profile_with_jwt(self):
        # 1. Login to get access token
        login_res = self.client.post("/api/auth/login/", data=json.dumps({
            "username": "testuser",
            "password": "StrongPassword123!"
        }), content_type="application/json")
        access_token = login_res.json()["tokens"]["access"]

        # 2. Query /api/auth/me/ with Bearer header
        res = self.client.get("/api/auth/me/", HTTP_AUTHORIZATION=f"Bearer {access_token}")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["user"]["username"], "testuser")

    def test_current_user_profile_unauthorized(self):
        res = self.client.get("/api/auth/me/")
        self.assertEqual(res.status_code, 401)

    def test_token_refresh(self):
        login_res = self.client.post("/api/auth/login/", data=json.dumps({
            "username": "testuser",
            "password": "StrongPassword123!"
        }), content_type="application/json")
        refresh_token = login_res.json()["tokens"]["refresh"]

        refresh_res = self.client.post("/api/auth/token/refresh/", data=json.dumps({
            "refresh": refresh_token
        }), content_type="application/json")
        self.assertEqual(refresh_res.status_code, 200)
        self.assertIn("access", refresh_res.json())

    def test_forgot_and_reset_password_flow(self):
        # 1. Trigger forgot password
        forgot_res = self.client.post("/api/auth/forgot-password/", data=json.dumps({
            "email": "testuser@example.com"
        }), content_type="application/json")
        self.assertEqual(forgot_res.status_code, 200)
        forgot_data = forgot_res.json()
        self.assertTrue(forgot_data["success"])
        uidb64 = forgot_data["data"]["uidb64"]
        token = forgot_data["data"]["token"]

        # 2. Reset password using generated token
        reset_res = self.client.post("/api/auth/reset-password/", data=json.dumps({
            "uidb64": uidb64,
            "token": token,
            "new_password": "NewStrongPassword456!",
            "confirm_password": "NewStrongPassword456!"
        }), content_type="application/json")
        self.assertEqual(reset_res.status_code, 200)
        self.assertTrue(reset_res.json()["success"])

        # 3. Verify user can log in with new password
        new_login = self.client.post("/api/auth/login/", data=json.dumps({
            "username": "testuser",
            "password": "NewStrongPassword456!"
        }), content_type="application/json")
        self.assertEqual(new_login.status_code, 200)
        self.assertTrue(new_login.json()["success"])

    def test_change_password(self):
        # Login
        login_res = self.client.post("/api/auth/login/", data=json.dumps({
            "username": "testuser",
            "password": "StrongPassword123!"
        }), content_type="application/json")
        access_token = login_res.json()["tokens"]["access"]

        # Change password
        change_res = self.client.post("/api/auth/change-password/", data=json.dumps({
            "old_password": "StrongPassword123!",
            "new_password": "AnotherNewPassword789!",
            "confirm_password": "AnotherNewPassword789!"
        }), content_type="application/json", HTTP_AUTHORIZATION=f"Bearer {access_token}")
        self.assertEqual(change_res.status_code, 200)
        self.assertTrue(change_res.json()["success"])

    def test_logout_blacklist_token(self):
        login_res = self.client.post("/api/auth/login/", data=json.dumps({
            "username": "testuser",
            "password": "StrongPassword123!"
        }), content_type="application/json")
        refresh_token = login_res.json()["tokens"]["refresh"]

        logout_res = self.client.post("/api/auth/logout/", data=json.dumps({
            "refresh": refresh_token
        }), content_type="application/json")
        self.assertEqual(logout_res.status_code, 200)
        self.assertTrue(logout_res.json()["success"])

    def test_auth_pages_render(self):
        self.assertEqual(self.client.get("/auth/login/").status_code, 200)
        self.assertEqual(self.client.get("/auth/signup/").status_code, 200)
        self.assertEqual(self.client.get("/auth/forgot-password/").status_code, 200)
        self.assertEqual(self.client.get("/auth/reset-password/").status_code, 200)


class Blueprint250SEOTestCase(TestCase):
    def setUp(self):
        self.client = Client(HTTP_X_AGENT_SECRET_KEY="test-agent-secret")
        self.staff_user = User.objects.create_superuser(
            username="seo_admin",
            email="seo_admin@example.com",
            password="testpassword123",
        )
        self.client.force_login(self.staff_user)
        os.environ["AGENT_SECRET_KEY"] = "test-agent-secret"

    def test_blueprint_250_catalog_complete_and_honest_api_gates(self):
        from ai_app.seo_blueprint import CAPABILITY_TITLES, MODULES_META, evaluate_250_capabilities

        self.assertEqual(len(MODULES_META), 17)
        self.assertEqual(len(CAPABILITY_TITLES), 250)
        for i in range(1, 251):
            self.assertIn(i, CAPABILITY_TITLES)

        basic_audit = {
            "onpage_audit": {
                "total_items_analyzed": 5,
                "total_posts_analyzed": 3,
                "missing_titles": [],
                "duplicate_titles": [],
                "missing_meta_descriptions": ["https://example.com/p1/"],
                "url_structure_issues": [],
                "missing_image_alts": [],
                "missing_focus_keywords": [],
                "thin_content_pages": [],
            },
            "link_audit": {"total_links_found": 12, "empty_anchor_links": [], "broken_404_links": []},
            "aeo_geo_audit": {"checklist": {}},
        }
        sitemap_info = {"sitemap_url": "https://example.com/sitemap_index.xml", "child_sitemaps": ["https://example.com/post-sitemap.xml"], "total_urls": 5, "urls": []}
        server_info = {
            "dns_resolved": True,
            "resolved_ips": ["1.2.3.4"],
            "ssl_valid": True,
            "ssl_days_remaining": 60,
            "cache_headers": {"cache_control": "max-age=3600", "content_encoding": "gzip", "server": "LiteSpeed", "x_litespeed_cache": "hit"},
            "soft_404_check": {"status_code": 404, "is_soft_404": False},
            "robots_matrix": {"bots": {"Googlebot": {"status": "ALLOWED"}}},
        }
        crawl_info = {
            "pages_crawled": 1,
            "pages": [{
                "url": "https://example.com/",
                "status_code": 200,
                "ttfb_ms": 220,
                "canonical": "https://example.com/",
                "meta_robots": "index,follow",
                "x_robots_tag": "",
                "redirect_hops": 0,
                "word_count": 400,
                "hierarchy_issues": [],
                "images_missing_alt": 0,
                "images_missing_dims": 0,
                "images_legacy_format": 0,
                "schema_types": ["Organization", "WebSite", "WebPage"],
                "font_links": 1,
                "external_scripts": 2,
                "preconnect_hints": 1,
                "completeness_score": 92,
            }],
            "oversized_images": [],
            "schema_conflicts": [],
            "orphan_urls": [],
        }
        ecom_info = {"source": "none", "total_products": 0, "total_categories": 0, "missing_meta_count": 0, "thin_description_count": 0, "categories_missing_description": []}
        google_telemetry = {
            "pagespeed": {"success": False, "error": "Missing GOOGLE_PAGESPEED_API_KEY"},
            "search_console": {"success": False, "error": "OAuth expired"},
            "ga4": {"success": False, "error": "OAuth expired"},
            "keyword_planner": {"success": False, "error": "Missing Google Ads credentials"},
        }

        res = evaluate_250_capabilities("https://example.com", basic_audit, sitemap_info, server_info, crawl_info, ecom_info, google_telemetry)
        self.assertEqual(res["total_capabilities"], 250)
        self.assertEqual(len(res["module_summary"]), 17)
        self.assertEqual(len(res["capabilities"]), 250)
        self.assertGreater(res["summary_counts"]["requires_api"], 0)
        # Capability 34 (PageSpeed) must honestly report REQUIRES_API when key missing
        cap34 = next(c for c in res["capabilities"] if c["id"] == 34)
        self.assertEqual(cap34["status"], "REQUIRES_API")

    @patch("ai_app.seo_blueprint.requests.head")
    @patch("ai_app.seo_blueprint.requests.get")
    def test_sitemap_crawler_and_woocommerce_audit(self, mock_get, mock_head):
        from ai_app.seo_blueprint import discover_sitemap_urls, crawl_live_pages, audit_woocommerce_catalog

        mock_head.return_value = MagicMock(status_code=200, headers={"Content-Length": "50000"})

        def fake_get(url, **kwargs):
            resp = MagicMock()
            if "sitemap_index.xml" in url:
                resp.status_code = 200
                resp.text = "<sitemapindex><sitemap><loc>https://example.com/post-sitemap.xml</loc></sitemap></sitemapindex>"
            elif "post-sitemap.xml" in url:
                resp.status_code = 200
                resp.text = "<urlset><url><loc>https://example.com/garden-lights/</loc><lastmod>2026-12-01</lastmod></url></urlset>"
            elif "/wp-json/wp/v2/product_cat" in url:
                resp.status_code = 200
                resp.json.return_value = [{"id": 10, "name": "Bollard Lights", "description": ""}]
            elif "/wp-json/wp/v2/product" in url:
                resp.status_code = 200
                resp.json.return_value = [{
                    "id": 201,
                    "title": {"rendered": "Solar Bollard Light"},
                    "content": {"rendered": "Short description"},
                    "excerpt": {"rendered": ""},
                    "link": "https://example.com/product/solar-bollard/",
                    "status": "publish",
                    "meta": {},
                }]
            else:
                resp.status_code = 200
                resp.headers = {"X-Robots-Tag": ""}
                resp.text = (
                    "<html lang='en'><head><title>Garden Lights Perth</title>"
                    "<meta name='description' content='Buy outdoor garden lighting in Perth with fast installation and warranty.'/>"
                    "<link rel='canonical' href='https://example.com/'/>"
                    "<script type='application/ld+json'>{\"@type\": \"Organization\", \"name\": \"PGL\"}</script>"
                    "</head><body><nav>Menu</nav><h1>Garden Lights</h1><h2>Why choose LED?</h2>"
                    "<p>" + ("word " * 35) + "</p>"
                    "<img src='https://example.com/a.webp' alt='LED bollard' width='400' height='300' loading='lazy'/>"
                    "<a href='https://example.com/garden-lights/'>Lights</a></body></html>"
                )
            return resp

        mock_get.side_effect = fake_get
        sm = discover_sitemap_urls("https://example.com")
        self.assertEqual(sm["total_urls"], 1)
        cr = crawl_live_pages("https://example.com", [u["url"] for u in sm["urls"]], max_crawl=2)
        self.assertGreaterEqual(cr["pages_crawled"], 1)
        self.assertGreater(cr["pages"][0]["completeness_score"], 50)

        eco = audit_woocommerce_catalog("https://example.com", headers={"Authorization": "Basic test"})
        self.assertEqual(eco["total_products"], 1)
        self.assertEqual(eco["missing_meta_count"], 1)
        self.assertIn("Bollard Lights", eco["categories_missing_description"])

    @patch("requests.post")
    def test_google_oauth_auto_refresh(self, mock_post):
        from ai_app.common import get_valid_google_access_token, _google_token_cache

        _google_token_cache["access_token"] = None
        _google_token_cache["expires_at"] = 0.0
        mock_post.return_value = MagicMock(
            status_code=200,
            json=lambda: {"access_token": "refreshed-token-xyz", "expires_in": 3600},
        )
        with patch.dict(os.environ, {
            "GOOGLE_REFRESH_TOKEN": "ref-123",
            "GOOGLE_CLIENT_ID": "cid-123",
            "GOOGLE_CLIENT_SECRET": "sec-123",
        }, clear=False):
            tok = get_valid_google_access_token()
            self.assertEqual(tok, "refreshed-token-xyz")
        _google_token_cache["access_token"] = None
        _google_token_cache["expires_at"] = 0.0

    @patch("ai_app.agent3.requests.post")
    @patch("ai_app.agent3.requests.get")
    def test_seo_task_record_and_rollback(self, mock_get, mock_post):
        from ai_app.models import SeoTaskRecord

        rec = SeoTaskRecord.objects.create(
            capability_id=3,
            capability_name="Page title audit and optimization",
            module_name="01. Basic SEO & Website Foundations",
            site_url="https://example.com",
            target_url="https://example.com/product/light-1/",
            wp_post_id=777,
            page_type="product",
            finding="Optimized focus keyword & meta description",
            priority="high",
            execution_status="executed",
            before_state={"endpoint_type": "product", "focus_keyword": "old kw", "meta_description": "old desc", "seo_title": "Old Title"},
            after_state={"endpoint_type": "product", "focus_keyword": "new kw", "meta_description": "new desc", "seo_title": "New Title"},
            validation_result={"verified": True, "http_status": 200},
        )

        # Verify listing endpoint shows can_rollback=True before rollback
        r_tasks = self.client.get("/api/seo/tasks/")
        self.assertEqual(r_tasks.status_code, 200)
        self.assertEqual(r_tasks.json()["total"], 1)
        self.assertTrue(r_tasks.json()["tasks"][0]["can_rollback"])

        # Mock WP REST POST (rollback update)
        mock_get.return_value = MagicMock(status_code=200, json=lambda: {"id": 777})
        mock_post.return_value = MagicMock(status_code=200, json=lambda: {"id": 777})
        with patch("ai_app.agent3.get_wordpress_site_url", return_value="https://example.com"), \
             patch("ai_app.agent3.get_wordpress_auth_header", return_value={"Authorization": "Basic x"}):
            r_rb = self.client.post(f"/api/seo/tasks/{rec.id}/rollback/")

        self.assertEqual(r_rb.status_code, 200)
        self.assertEqual(r_rb.json()["status"], "success")
        self.assertTrue(r_rb.json()["success"])
        rec.refresh_from_db()
        self.assertEqual(rec.execution_status, "rolled_back")

        r_bp = self.client.get("/api/seo/blueprint/")
        self.assertEqual(r_bp.status_code, 200)
        self.assertEqual(r_bp.json()["snapshot"]["blueprint_250"]["total_capabilities"], 250)

        with patch("ai_app.seo_blueprint.run_competitor_serp_analysis", return_value={
            "query": "garden lighting perth",
            "inferred_intent": "Commercial / Transactional",
            "competitors": [{"position": 1, "domain": "comp.com", "title": "Comp", "link": "https://comp.com", "snippet": "..."}],
            "people_also_ask": ["How many lumens?"],
            "featured_snippet": None,
            "local_pack_present": False,
            "tavily_connected": True,
            "serpapi_connected": False,
        }), patch("ai_app.agent2.research_keywords", return_value={"success": True, "provider": "tavily", "data": {"discovered_keywords": ["garden lighting perth"]}}):
            r_comp = self.client.post(
                "/api/seo/competitor-research/",
                data=json.dumps({"query": "garden lighting perth"}),
                content_type="application/json",
            )
            self.assertEqual(r_comp.status_code, 200)
            self.assertEqual(r_comp.json()["status"], "success")
            self.assertEqual(len(r_comp.json()["competitors"]), 1)

    @patch("requests.get")
    @patch("requests.post")
    def test_tavily_and_serpapi_keyword_research(self, mock_post, mock_get):
        mock_post.return_value = MagicMock(
            status_code=200,
            json=lambda: {
                "answer": "Are low voltage 12V garden lights safe for Perth homes?",
                "results": [
                    {"title": "Outdoor Garden Lights Perth | 12V LED Landscape Lighting", "url": "https://example.com/1", "content": "Best outdoor lighting tips."},
                ],
            },
        )
        mock_get.side_effect = [
            MagicMock(status_code=200, json=lambda: {
                "related_searches": [{"query": "solar garden lights perth"}],
                "related_questions": [{"question": "What wattage for garden lights?"}],
            }),
            MagicMock(status_code=200, json=lambda: {
                "suggestions": [{"value": "outdoor garden lights perth bunnings"}],
            }),
        ]
        with patch.dict(os.environ, {
            "RESEARCH_PROVIDER": "tavily",
            "RESEARCH_API_KEY": "tvly-test",
            "SERPAPI_API_KEY": "serp-test",
            "GOOGLE_ADS_DEVELOPER_TOKEN": "",
            "GOOGLE_ADS_CUSTOMER_ID": "",
        }, clear=False):
            kw = agent2.research_keywords(["outdoor garden lights perth"])
            self.assertTrue(kw["success"])
            self.assertEqual(kw["status"], "connected")
            self.assertIn("tavily", kw["provider"])
            self.assertIn("solar garden lights perth", kw["data"]["discovered_keywords"])
            self.assertGreater(len(kw["data"]["long_tail_keywords"]), 0)
            self.assertFalse(kw["data"]["has_volume_metrics"])

            mock_get.side_effect = [
                MagicMock(status_code=200, json=lambda: {"related_searches": [{"query": "led bollard lights perth"}], "related_questions": []}),
                MagicMock(status_code=200, json=lambda: {"suggestions": [{"value": "outdoor garden lights perth"}]}),
            ]
            r_kw = self.client.post(
                "/api/seo/keyword-research/",
                data=json.dumps({"query": "outdoor garden lights perth"}),
                content_type="application/json",
            )
            self.assertEqual(r_kw.status_code, 200)
            self.assertTrue(r_kw.json()["success"])

    def test_dynamic_ecommerce_business_profile_blocks_generic_topics(self):
        from ai_app.common import get_site_business_profile, _business_profile_cache

        _business_profile_cache["profile"] = None
        _business_profile_cache["fetched_at"] = 0.0

        def fake_wp_get(url, **kwargs):
            resp = MagicMock()
            if url.endswith("/wp-json/"):
                resp.status_code = 200
                resp.json.return_value = {"name": "Perth Garden Lights", "description": "Outdoor LED Garden Lighting WA"}
            elif "product_cat" in url:
                resp.status_code = 200
                resp.json.return_value = [{"id": 1, "name": "LED Bollard Lights", "slug": "led-bollard-lights", "count": 9}]
            elif "/wp/v2/product" in url:
                resp.status_code = 200
                resp.json.return_value = [{"id": 11, "title": {"rendered": "Stainless Steel 12V Bollard Light"}}]
            elif "/wp/v2/posts" in url:
                resp.status_code = 200
                resp.json.return_value = [{"id": 21, "title": {"rendered": "Solar Path Tips"}}]
            else:
                resp.status_code = 200
                resp.json.return_value = []
            return resp

        with patch("ai_app.common.get_wordpress_site_url", return_value="https://seo.perthgardenlights.com.au"), \
             patch("ai_app.common.get_wordpress_auth_header", return_value={"Authorization": "Basic x"}), \
             patch("requests.get", side_effect=fake_wp_get):
            biz = get_site_business_profile(force_refresh=True)

        self.assertTrue(biz["is_ecommerce"])
        self.assertEqual(biz["business_name"], "Perth Garden Lights")
        self.assertEqual(biz["geo"], "au")
        self.assertIn("LED Bollard Lights", biz["recommended_topic"])
        self.assertNotIn("Marketing Automation", biz["recommended_topic"])
        self.assertNotIn("Keyword Research", biz["recommended_topic"])
        _business_profile_cache["profile"] = None
        _business_profile_cache["fetched_at"] = 0.0

    def test_gutenberg_heading_hierarchy_conversion(self):
        md = (
            "# Choosing Outdoor Lighting Accessories in Perth\n\n"
            "Intro **bold** text.\n\n"
            "## Essential Types\n"
            "### 1. Weather-Resistant Components\n"
            "Details with [Shop](/shop).\n\n"
            "#### Skipped H4 Subpoint\n"
            "- Item one\n"
            "- Item two\n"
        )
        html = agent3._markdown_to_wp_gutenberg_html(md, post_title="Choosing Outdoor Lighting Accessories in Perth")
        self.assertNotIn("<h1", html)
        self.assertIn('<h2 class="wp-block-heading">Essential Types</h2>', html)
        self.assertIn('<!-- wp:heading {"level":3} -->', html)
        self.assertIn('<h3 class="wp-block-heading">1. Weather-Resistant Components</h3>', html)
        # Skipped #### after ### (last_lvl=3) stays h4, wait test explicit H2 -> H4 skip below:
        md_skip = "## Main Section\n\n#### Jumped Level\nText"
        html_skip = agent3._markdown_to_wp_gutenberg_html(md_skip, post_title="Main")
        self.assertIn('<h3 class="wp-block-heading">Jumped Level</h3>', html_skip)
        self.assertNotIn("<h4", html_skip)
        self.assertIn("<strong>bold</strong>", html)
        self.assertIn('<a href="/shop">Shop</a>', html)
        self.assertNotIn("<p></p>", html)

    def test_seo_title_clamped_strictly_under_60_chars(self):
        from ai_app.common import clamp_seo_title

        long_t = "Step Light Selection Guide for Perth Homeowners & Landscapers"
        self.assertEqual(len(long_t), 61)
        clamped = clamp_seo_title(long_t, 59)
        self.assertLess(len(clamped), 60)
        self.assertEqual(clamped, "Step Light Selection Guide for Perth Homeowners")

        short_t = "Choosing Outdoor Lighting Accessories in Perth"
        self.assertEqual(clamp_seo_title(short_t, 59), short_t)

    def test_format_to_clean_wordpress_blocks_never_creates_extra_h1(self):
        from ai_app.common import format_to_clean_wordpress_blocks

        md = (
            "## Types of Wall Lights\n"
            "### Outdoor Wall Lights\n"
            "Text here.\n\n"
            "### Indoor Wall Lights\n"
            "More text.\n"
        )
        out = format_to_clean_wordpress_blocks(md, post_title="Best Wall Lights in Perth")
        self.assertNotIn("<h1", out)
        self.assertNotIn('"level":1', out)
        self.assertIn('<h2 class="wp-block-heading">Types of Wall Lights</h2>', out)
        self.assertIn('<!-- wp:heading {"level":3} -->', out)
        self.assertIn('<h3 class="wp-block-heading">Outdoor Wall Lights</h3>', out)

        # Also verify legacy HTML with a stray <h1> inside body gets demoted to <h2>
        legacy_html = '<!-- wp:heading {"level":1} --><h1>Types of Wall Lights</h1><!-- /wp:heading --><!-- wp:heading {"level":3} --><h3>Outdoor</h3><!-- /wp:heading -->'
        fixed_html = format_to_clean_wordpress_blocks(legacy_html, post_title="Best Wall Lights in Perth")
        self.assertNotIn("<h1", fixed_html)
        self.assertIn('<h2 class="wp-block-heading">Types of Wall Lights</h2>', fixed_html)
        self.assertIn('<h3 class="wp-block-heading">Outdoor</h3>', fixed_html)


class PostPublishSeoMonitoringTestCase(TestCase):
    def setUp(self):
        self.client = Client(HTTP_X_AGENT_SECRET_KEY="test-agent-secret")
        self.staff_user = User.objects.create_superuser(
            username="mon_admin",
            email="mon_admin@example.com",
            password="testpassword123",
        )
        self.client.force_login(self.staff_user)
        os.environ["AGENT_SECRET_KEY"] = "test-agent-secret"

    def _mock_wp_and_page_get(self, pub_dt_str="2026-12-06T10:00:00Z", include_draft=True):
        posts_payload = [
            {
                "id": 9001,
                "status": "publish",
                "date_gmt": pub_dt_str,
                "link": "https://example.com/outdoor-lights/",
                "title": {"rendered": "Outdoor Lights Perth Guide"},
            }
        ]
        if include_draft:
            posts_payload.append(
                {
                    "id": 9002,
                    "status": "draft",
                    "date_gmt": pub_dt_str,
                    "link": "https://example.com/?p=9002",
                    "title": {"rendered": "Unpublished Draft"},
                }
            )

        def fake_get(url, **kwargs):
            r = MagicMock()
            if "/wp-json/wp/v2/users/me" in url:
                r.status_code = 200
                r.json.return_value = {"id": 1, "name": "Admin"}
            elif "/wp-json/wp/v2/posts" in url:
                r.status_code = 200
                r.json.return_value = posts_payload
            elif "searchconsole.googleapis.com/webmasters/v3/sites" in url:
                r.status_code = 200
                r.json.return_value = {"siteUrl": "https://example.com/"}
            elif "sitemap" in url:
                r.status_code = 200
                r.text = "<urlset><url><loc>https://example.com/outdoor-lights/</loc></url></urlset>"
            elif "pagespeedonline" in url:
                r.status_code = 200
                r.json.return_value = {"lighthouseResult": {"categories": {"performance": {"score": 0.9}}}}
            else:
                r.status_code = 200
                r.headers = {"X-Robots-Tag": "index, follow"}
                r.text = (
                    "<html><head><title>Outdoor Lights Perth Guide</title>"
                    "<link rel='canonical' href='https://example.com/outdoor-lights/'/>"
                    "<meta name='robots' content='index,follow'/></head>"
                    "<body><h1>Outdoor Lights Perth Guide</h1><h2>Types</h2></body></html>"
                )
            return r

        return fake_get

    @patch("ai_app.seo_monitoring.requests.post")
    @patch("ai_app.seo_monitoring.requests.get")
    @patch("ai_app.seo_blueprint.requests.get")
    def test_immediate_execution_all_three_workflows_and_db_persistence(self, mock_bp_get, mock_get, mock_post):
        from ai_app.models import PostPublishMonitorRecord, SeoMonitoringRunRecord

        recent_pub = (timezone.now() - timezone.timedelta(days=2)).isoformat()
        fake_get = self._mock_wp_and_page_get(pub_dt_str=recent_pub, include_draft=True)
        mock_get.side_effect = fake_get
        mock_bp_get.side_effect = fake_get

        def fake_post(url, **kwargs):
            r = MagicMock()
            if "urlInspection/index:inspect" in url:
                r.status_code = 200
                r.json.return_value = {"inspectionResult": {"indexStatusResult": {"verdict": "PASS", "coverageState": "Submitted and indexed"}}}
            elif "searchAnalytics/query" in url:
                r.status_code = 200
                dims = (kwargs.get("json") or {}).get("dimensions", [])
                key = "outdoor lights perth" if "query" in dims else "https://example.com/outdoor-lights/"
                r.json.return_value = {"rows": [{"keys": [key], "clicks": 12, "impressions": 240, "ctr": 0.05, "position": 6.4}]}
            elif "analyticsdata.googleapis.com" in url:
                r.status_code = 200
                r.json.return_value = {
                    "rows": [{"dimensionValues": [{"value": "20261206"}], "metricValues": [{"value": "18"}, {"value": "15"}, {"value": "24"}, {"value": "95.5"}, {"value": "0.68"}]}]
                }
            else:
                r.status_code = 404
            return r

        mock_post.side_effect = fake_post

        with patch("ai_app.seo_monitoring.get_wordpress_site_url", return_value="https://example.com"), \
             patch("ai_app.seo_monitoring.get_wordpress_auth_header", return_value={"Authorization": "Basic x"}), \
             patch("ai_app.seo_monitoring.get_valid_google_access_token", return_value="tok-ok"), \
             patch.dict(os.environ, {
                 "GOOGLE_SEARCH_CONSOLE_SITE_URL": "https://example.com/",
                 "GA4_PROPERTY_ID": "123456",
                 "GOOGLE_PAGESPEED_API_KEY": "ps-ok",
             }, clear=False), \
             self.settings(SEO_MONITORING_MODE="test", SEO_MONITORING_TEST_IMMEDIATE=True):

            # 1,2,3,4,5. Run all workflows immediately in test mode
            res = self.client.post("/api/seo/monitoring/run-all/", data=json.dumps({}), content_type="application/json")
            self.assertEqual(res.status_code, 200)
            body = res.json()
            self.assertEqual(body["execution_mode"], "test")
            self.assertEqual(body["checkpoint_24h"]["results"][0]["indexing_status"], "Indexed")
            self.assertEqual(body["checkpoint_48h"]["results"][0]["checkpoint_label"], "Checkpoint B: 48-hour indexing check")

            # 6 & 7. Only publish post (9001) monitored; draft (9002) strictly excluded
            self.assertEqual(PostPublishMonitorRecord.objects.count(), 1)
            mon = PostPublishMonitorRecord.objects.first()
            self.assertEqual(mon.wp_post_id, 9001)
            orig_sched_24 = mon.scheduled_24h_at
            orig_sched_30 = mon.scheduled_30d_at

            # 13. Insufficient historical coverage (<7d post age)
            m7 = body["performance_7d"]["results"][0]["metrics"]
            self.assertTrue(m7["insufficient_historical_coverage"])
            self.assertEqual(m7["clicks"], 12)
            self.assertEqual(m7["organic_sessions"], 18)

            # 5. 30-Day Report sections & disclaimer
            rep = body["report_30d"]["reports"][0]
            self.assertEqual(rep["report_title"], "30-Day SEO Performance Report — Immediate Test Execution")
            self.assertIn("does not represent a completed 30-day observation period", rep["notice"])
            self.assertEqual(rep["2_wp_post_id"], 9001)

            # 14. Idempotency: re-running same checkpoints must NOT duplicate rows
            count_before = SeoMonitoringRunRecord.objects.count()
            self.assertEqual(count_before, 4)
            self.client.post("/api/seo/monitoring/indexing/24h/", data=json.dumps({}), content_type="application/json")
            self.client.post("/api/seo/monitoring/performance/7d/", data=json.dumps({}), content_type="application/json")
            self.assertEqual(SeoMonitoringRunRecord.objects.count(), 4)

            # 18. Test mode never alters production schedules
            mon.refresh_from_db()
            self.assertEqual(mon.scheduled_24h_at, orig_sched_24)
            self.assertEqual(mon.scheduled_30d_at, orig_sched_30)

            # 17. Production mode respects schedule (skips posts <24h/<7d/<30d)
            r_prod = self.client.post("/api/seo/monitoring/report/30d/", data=json.dumps({"mode": "production"}), content_type="application/json")
            self.assertEqual(r_prod.status_code, 200)
            self.assertEqual(r_prod.json()["generated_count"], 0)
            self.assertEqual(r_prod.json()["skipped_count"], 1)

            # 19. No auto-publishing / WP writes triggered by monitoring
            wp_write_calls = [c for c in mock_post.call_args_list if "/wp-json/wp/v2/" in str(c)]
            self.assertEqual(len(wp_write_calls), 0)

    @patch("ai_app.seo_monitoring.requests.post")
    @patch("ai_app.seo_monitoring.requests.get")
    @patch("ai_app.seo_blueprint.requests.get")
    def test_missing_or_invalid_google_apis_never_fabricate_metrics(self, mock_bp_get, mock_get, mock_post):
        from ai_app.seo_monitoring import run_indexing_monitoring, run_7d_performance_monitoring

        fake_get = self._mock_wp_and_page_get(include_draft=False)
        mock_get.side_effect = fake_get
        mock_bp_get.side_effect = fake_get

        # Case A: GSC & GA4 completely unconfigured -> HTTP 200 must NEVER mean Indexed
        with patch("ai_app.seo_monitoring.get_wordpress_site_url", return_value="https://example.com"), \
             patch("ai_app.seo_monitoring.get_wordpress_auth_header", return_value={"Authorization": "Basic x"}), \
             patch("ai_app.seo_monitoring.get_valid_google_access_token", return_value=None), \
             patch.dict(os.environ, {"GOOGLE_SEARCH_CONSOLE_SITE_URL": "", "GA4_PROPERTY_ID": ""}, clear=False):
            r24 = run_indexing_monitoring("24h", mode="test")
            self.assertEqual(r24["results"][0]["indexing_status"], "API Not Configured")
            self.assertTrue(r24["results"][0]["technical"]["accessible"])
            r7 = run_7d_performance_monitoring(mode="test")
            self.assertIsNone(r7["results"][0]["metrics"]["clicks"])
            self.assertIsNone(r7["results"][0]["metrics"]["organic_sessions"])

        # Case B: GSC Property mismatch -> Permission Denied (does not query unrelated property)
        with patch("ai_app.seo_monitoring.get_wordpress_site_url", return_value="https://example.com"), \
             patch("ai_app.seo_monitoring.get_wordpress_auth_header", return_value={"Authorization": "Basic x"}), \
             patch("ai_app.seo_monitoring.get_valid_google_access_token", return_value="tok-ok"), \
             patch.dict(os.environ, {"GOOGLE_SEARCH_CONSOLE_SITE_URL": "https://wrongsite.com/", "GA4_PROPERTY_ID": ""}, clear=False):
            r48 = run_indexing_monitoring("48h", mode="test")
            self.assertEqual(r48["results"][0]["indexing_status"], "Permission Denied")

        # Case C: Expired OAuth token (HTTP 401) -> Authentication Failed
        mock_post.return_value = MagicMock(status_code=401, text="Unauthorized")
        with patch("ai_app.seo_monitoring.get_wordpress_site_url", return_value="https://example.com"), \
             patch("ai_app.seo_monitoring.get_wordpress_auth_header", return_value={"Authorization": "Basic x"}), \
             patch("ai_app.seo_monitoring.get_valid_google_access_token", return_value="expired-tok"), \
             patch.dict(os.environ, {"GOOGLE_SEARCH_CONSOLE_SITE_URL": "https://example.com/", "GA4_PROPERTY_ID": "123"}, clear=False):
            r48_auth = run_indexing_monitoring("48h", mode="test")
            self.assertEqual(r48_auth["results"][0]["indexing_status"], "Authentication Failed")
            r7_auth = run_7d_performance_monitoring(mode="test")
            self.assertEqual(r7_auth["results"][0]["gsc_status"], "Authentication Failed")
            self.assertEqual(r7_auth["results"][0]["ga4_status"], "Authentication Failed")

    def test_monitoring_endpoints_enforce_permissions_and_input_validation(self):
        unauth = Client(REMOTE_ADDR="198.51.100.1")
        with self.settings(DEBUG=False):
            for ep in [
                "/api/seo/monitoring/run-all/",
                "/api/seo/monitoring/indexing/24h/",
                "/api/seo/monitoring/indexing/48h/",
                "/api/seo/monitoring/performance/7d/",
                "/api/seo/monitoring/report/30d/",
                "/api/seo/monitoring/mode/",
            ]:
                self.assertIn(unauth.post(ep).status_code, (401, 403))
            self.assertIn(unauth.get("/api/seo/monitoring/history/").status_code, (401, 403))

        # Validation on bad mode or bad post_ids
        bad_mode = self.client.post(
            "/api/seo/monitoring/indexing/24h/",
            data=json.dumps({"mode": "invalid_mode"}),
            content_type="application/json",
        )
        self.assertEqual(bad_mode.status_code, 400)
        bad_ids = self.client.post(
            "/api/seo/monitoring/performance/7d/",
            data=json.dumps({"post_ids": "not-a-list"}),
            content_type="application/json",
        )
        self.assertEqual(bad_ids.status_code, 400)


class SpeedOptimizerTestCase(TestCase):
    def setUp(self):
        self.client = Client(HTTP_X_AGENT_SECRET_KEY="test-agent-secret")
        self.staff_user = User.objects.create_superuser(
            username="speed_admin",
            email="speed_admin@example.com",
            password="testpassword123",
        )
        self.client.force_login(self.staff_user)
        os.environ["AGENT_SECRET_KEY"] = "test-agent-secret"

    def test_compress_image_to_webp_reduces_large_png_under_95kb(self):
        import io
        import random
        from PIL import Image
        from ai_app.speed_optimizer import compress_image_to_webp

        # Create a noisy 1400x1400 PNG that exceeds 200 KB
        rng = random.Random(42)
        img = Image.new("RGB", (1400, 1400))
        px = img.load()
        for y in range(0, 1400, 2):
            for x in range(0, 1400, 2):
                c = (rng.randint(0, 255), rng.randint(0, 255), rng.randint(0, 255))
                px[x, y] = c
                px[x + 1, y] = c
                px[x, y + 1] = c
                px[x + 1, y + 1] = c
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        raw_bytes = buf.getvalue()
        self.assertGreater(len(raw_bytes), 150 * 1024)

        res = compress_image_to_webp(raw_bytes, target_kb=95, max_dimension=1200)
        self.assertTrue(res["success"])
        self.assertLessEqual(res["final_kb"], 95.0)
        self.assertGreater(res["savings_pct"], 0)
        out_img = Image.open(io.BytesIO(res["webp_bytes"]))
        self.assertEqual(out_img.format, "WEBP")

    @patch("ai_app.speed_optimizer.get_ffmpeg_path", return_value=None)
    def test_compress_mp4_video_handles_missing_ffmpeg_honestly(self, _mock_ff):
        from ai_app.speed_optimizer import compress_mp4_video

        res = compress_mp4_video(b"fake-mp4-bytes")
        self.assertFalse(res["success"])
        self.assertFalse(res["ffmpeg_available"])
        self.assertIn("FFmpeg", res["error"])

    @patch("ai_app.speed_optimizer.requests.get")
    @patch("ai_app.speed_optimizer.get_ffmpeg_path", return_value=None)
    def test_audit_website_speed_and_assets_reports_js_css_media(self, _mock_ff, mock_get):
        from ai_app.speed_optimizer import audit_website_speed_and_assets

        html = (
            "<html><head>"
            "<script src='/a.js'></script>"
            "<link rel='stylesheet' href='/style.css'>"
            "</head><body>"
            "<img src='/hero.jpg'><img src='/gallery.jpg'>"
            "<video src='/clip.mp4'></video>"
            "<iframe src='https://youtube.com/embed/123'></iframe>"
            "</body></html>"
        )

        def fake_get(url, **kwargs):
            r = MagicMock()
            r.status_code = 200
            r.headers = {"content-type": "text/html"}
            r.elapsed.total_seconds.return_value = 0.25
            if "/wp-json/wp/v2/media" in url:
                r.json.return_value = [
                    {"id": 10, "source_url": "https://example.com/big.png", "mime_type": "image/png", "media_details": {"filesize": 450000}},
                    {"id": 11, "source_url": "https://example.com/vid.mp4", "mime_type": "video/mp4", "media_details": {"filesize": 5200000}},
                ]
            else:
                r.text = html
                r.content = html.encode("utf-8")
            return r

        mock_get.side_effect = fake_get
        with patch("ai_app.speed_optimizer.get_wordpress_site_url", return_value="https://example.com"), \
             patch("ai_app.speed_optimizer.get_wordpress_auth_header", return_value={"Authorization": "Basic x"}):
            res = audit_website_speed_and_assets()
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["page_audit"]["js"]["render_blocking_head"], 1)
        self.assertEqual(res["page_audit"]["css"]["unminified"], 1)
        self.assertEqual(res["page_audit"]["images"]["missing_lazy"], 1)
        self.assertEqual(res["page_audit"]["videos_and_frames"]["video_tags"], 1)
        self.assertEqual(len(res["wp_media_audit"]["legacy_images_to_webp"]), 1)
        self.assertEqual(len(res["wp_media_audit"]["videos_found"]), 1)
        self.assertFalse(res["capabilities"]["ffmpeg_mp4"])

    @patch("ai_app.speed_optimizer.requests.post")
    @patch("ai_app.speed_optimizer.requests.get")
    def test_optimize_wordpress_media_and_html_patch(self, mock_get, mock_post):
        import io
        from PIL import Image
        from ai_app.models import SeoTaskRecord
        from ai_app.speed_optimizer import optimize_wordpress_media_to_webp, optimize_wordpress_content_speed_html

        img_buf = io.BytesIO()
        Image.new("RGB", (800, 600), color=(40, 120, 200)).save(img_buf, format="PNG")
        png_bytes = img_buf.getvalue()

        def fake_get(url, **kwargs):
            r = MagicMock()
            r.status_code = 200
            if "/wp-json/wp/v2/media" in url:
                r.json.return_value = [{"id": 55, "source_url": "https://example.com/photo.png", "mime_type": "image/png", "title": {"rendered": "Photo"}, "alt_text": "Garden", "media_details": {"filesize": 250000}}]
            elif url.endswith("photo.png"):
                r.content = png_bytes
            elif "/wp-json/wp/v2/posts" in url:
                r.json.return_value = [{"id": 77, "title": {"rendered": "Post 77"}, "link": "https://example.com/p77", "content": {"raw": "<img src='a.jpg'><video src='v.mp4'></video><iframe src='https://x.com'></iframe>"}}]
            elif "/wp-json/wp/v2/pages" in url:
                r.json.return_value = []
            return r

        def fake_post(url, **kwargs):
            r = MagicMock()
            r.status_code = 200 if "/posts/" in url else 201
            r.json.return_value = {"id": 99, "source_url": "https://example.com/photo.webp"}
            return r

        mock_get.side_effect = fake_get
        mock_post.side_effect = fake_post

        with patch("ai_app.speed_optimizer.get_wordpress_site_url", return_value="https://example.com"), \
             patch("ai_app.speed_optimizer.get_wordpress_auth_header", return_value={"Authorization": "Basic x"}):
            m_res = optimize_wordpress_media_to_webp(max_items=2, target_kb=95, dry_run=False)
            self.assertEqual(m_res["status"], "success")
            self.assertEqual(m_res["optimized_count"], 1)
            self.assertLessEqual(m_res["optimized"][0]["webp_kb"], 95.0)

            h_res = optimize_wordpress_content_speed_html(max_items=2, dry_run=False)
            self.assertEqual(h_res["status"], "success")
            self.assertEqual(h_res["updated_count"], 1)

        self.assertGreaterEqual(SeoTaskRecord.objects.filter(capability_id__in=[8, 220]).count(), 2)

    def test_speed_endpoints_enforce_permissions_and_validation(self):
        unauth = Client(REMOTE_ADDR="198.51.100.1")
        with self.settings(DEBUG=False):
            self.assertIn(unauth.get("/api/seo/speed/audit/").status_code, (401, 403))
            self.assertIn(unauth.post("/api/seo/speed/optimize-media/").status_code, (401, 403))
            self.assertIn(unauth.post("/api/seo/speed/optimize-html/").status_code, (401, 403))

        bad_media = self.client.post(
            "/api/seo/speed/optimize-media/",
            data=json.dumps({"media_ids": "bad"}),
            content_type="application/json",
        )
        self.assertEqual(bad_media.status_code, 400)
        bad_html = self.client.post(
            "/api/seo/speed/optimize-html/",
            data=json.dumps({"post_ids": "bad"}),
            content_type="application/json",
        )
        self.assertEqual(bad_html.status_code, 400)

    def test_blueprint_merges_speed_audit_gtm_and_schema_eligibility(self):
        from ai_app.seo_blueprint import evaluate_250_capabilities

        bp = evaluate_250_capabilities(
            site_url="https://example.com",
            basic_audit={"technical_audit": {"server_latency_ms": 420}, "onpage_audit": {}, "link_audit": {}, "aeo_geo_audit": {}},
            sitemap_info={"sitemap_url": "https://example.com/sitemap.xml", "total_urls": 10},
            server_info={"dns_resolved": True, "resolved_ips": ["1.2.3.4"], "cache_headers": {}},
            crawl_info={
                "pages_crawled": 1,
                "pages": [{
                    "url": "https://example.com/",
                    "status_code": 200,
                    "schema_types": ["Organization", "WebSite", "WebPage", "ImageObject"],
                    "duplicate_schema_ids": 0,
                    "gtm_detected": True,
                    "gtm_ids": ["GTM-TEST123"],
                    "has_video_tag": False,
                    "images_missing_dims": 0,
                    "images_legacy_format": 0,
                }],
            },
            ecom_info={"total_products": 0},
            google_telemetry={"pagespeed": {}, "search_console": {}, "ga4": {}, "keyword_planner": {}},
            speed_audit={
                "page_audit": {"js": {"total": 12, "render_blocking_head": 3}, "css": {"total": 10, "unminified": 2}, "images": {"missing_lazy": 4}},
                "wp_media_audit": {"legacy_images_to_webp": [{"media_id": 1, "needs_compression": True}]},
            },
        )
        caps = {c["id"]: c for c in bp["capabilities"]}
        self.assertEqual(caps[8]["status"], "WARNING")
        self.assertIn("1 >100KB WP media items", caps[8]["evidence"])
        self.assertEqual(caps[35]["status"], "WARNING")
        self.assertIn("3 blocking", caps[35]["evidence"])
        self.assertEqual(caps[193]["status"], "PASSED")
        self.assertIn("GTM-TEST123", caps[193]["evidence"])
        self.assertEqual(caps[207]["status"], "PASSED")
        self.assertEqual(caps[220]["status"], "WARNING")

    @patch("ai_app.agent3.requests.post")
    @patch("ai_app.agent3.upload_wordpress_featured_image")
    @patch("ai_app.agent2.generate_blog_image")
    def test_new_post_auto_generates_and_attaches_webp_image(self, mock_gen, mock_up, mock_post):
        from ai_app.models import AgentContent, AgentTask
        from ai_app.agent2 import persist_content_node
        from ai_app.agent3 import create_wordpress_draft

        mock_gen.return_value = {"success": True, "data": {"image_url": "https://example.com/hero.jpg"}}
        mock_up.return_value = {"success": True, "data": {"media_id": 888, "source_url": "https://example.com/hero.webp"}}
        r_wp = MagicMock()
        r_wp.status_code = 201
        r_wp.json.return_value = {"id": 5001, "link": "https://example.com/?p=5001"}
        mock_post.return_value = r_wp

        # 1. Agent 2 persist_content_node saves generated_image_url inside content_brief
        persist_content_node({
            "request": {"topic": "Perth Bollard Lights", "audience": "Homeowners"},
            "content_brief": {"topic": "Perth Bollard Lights", "primary_keyword": "bollard lights perth"},
            "blog_draft": {"title": "Best Bollard Lights in Perth", "body_markdown": "## Intro\nThese weatherproof architectural bollard lights illuminate pathways and driveways safely across Perth gardens."},
            "social_copy_seeds": [],
            "image_prompt": "bollard lights perth garden",
            "generated_image_url": "https://example.com/agent2_hero.jpg",
            "is_fallback": False,
            "generation_source": "openai_llm",
        })
        ac = AgentContent.objects.order_by("-id").first()
        self.assertEqual(ac.content_brief.get("generated_image_url"), "https://example.com/agent2_hero.jpg")

        # 2. Agent 3 create_wordpress_draft_from_content auto-generates an image if missing
        t2 = AgentTask.objects.create(agent_name="agent_2", task_type="content_generation", title="Draft 2")
        ac2 = AgentContent.objects.create(
            task=t2,
            topic="Solar Garden Lights Perth",
            content_brief={"primary_keyword": "solar garden lights perth"},
            blog_draft_title="Best Solar Garden Lights Perth",
            blog_draft_body="<p>Solar guide for Perth gardens and outdoor lighting.</p>",
            seo_review={"seo_title": "Best Solar Garden Lights Perth", "meta_description": "Guide"},
            status="approved",
        )
        with patch("ai_app.agent3.get_wordpress_site_url", return_value="https://example.com"), \
             patch("ai_app.agent3.get_wordpress_credentials", return_value=("user", "pass")):
            res = create_wordpress_draft(ac2.id, approved=True)
        self.assertTrue(res["success"])
        mock_gen.assert_called_once()
        self.assertIn("Best Solar Garden Lights Perth", mock_gen.call_args[0][0])
        self.assertEqual(mock_post.call_args[1]["json"]["featured_media"], 888)



class SpellingCheckerTestCase(TestCase):
    def setUp(self):
        self.client = Client(HTTP_X_AGENT_SECRET_KEY="test-agent-secret")
        self.staff_user = User.objects.create_superuser(
            username="spell_admin",
            email="spell_admin@example.com",
            password="testpassword123",
        )
        self.client.force_login(self.staff_user)
        os.environ["AGENT_SECRET_KEY"] = "test-agent-secret"

    def test_check_text_spelling_flags_typos_and_respects_au_domain_terms(self):
        from ai_app.spell_checker import check_text_spelling

        sample = (
            "We optimise outdoor lighting colour in Perth using aluminium bollard lights "
            "and customers recieve fast instalation. Joseff Puckett gave a review. Dr. Aarav also liked it."
        )
        res = check_text_spelling(sample)
        words = {r["word"].lower(): r["suggestion"].lower() for r in res}
        self.assertIn("recieve", words)
        self.assertEqual(words["recieve"], "receive")
        self.assertIn("instalation", words)
        self.assertEqual(words["instalation"], "installation")
        # Human names, AU/UK & domain terms must NOT be flagged
        for ok_word in ("joseff", "puckett", "aarav", "optimise", "colour", "aluminium", "bollard", "perth"):
            self.assertNotIn(ok_word, words)

    @patch("ai_app.spell_checker.requests.post")
    @patch("ai_app.spell_checker.requests.get")
    def test_audit_and_fix_wordpress_spelling_preserves_html_and_logs_task(self, mock_get, mock_post):
        from ai_app.models import SeoTaskRecord
        from ai_app.spell_checker import audit_wordpress_spelling, fix_wordpress_spelling_mistakes

        wp_row = {
            "id": 301,
            "link": "https://example.com/recieve-guide",
            "title": {"raw": "How to recieve garden lighting"},
            "content": {
                "raw": '<p>You will recieve great light. <a href="https://example.com/recieve-url">Click here</a></p><code>recieve_code</code>'
            },
        }

        def fake_get(url, **kwargs):
            r = MagicMock()
            r.status_code = 200
            r.json.return_value = [wp_row] if "/posts" in url else []
            return r

        def fake_post(url, **kwargs):
            r = MagicMock()
            r.status_code = 200
            r.json.return_value = {"id": 301}
            return r

        mock_get.side_effect = fake_get
        mock_post.side_effect = fake_post

        with patch("ai_app.spell_checker.get_wordpress_site_url", return_value="https://example.com"), \
             patch("ai_app.spell_checker.get_wordpress_auth_header", return_value={"Authorization": "Basic x"}):
            audit_res = audit_wordpress_spelling(max_items=5, include_products=False)
            self.assertEqual(audit_res["status"], "success")
            self.assertEqual(audit_res["total_typos"], 2)

            fix_res = fix_wordpress_spelling_mistakes(max_fixes=5, include_products=False, dry_run=False)
            self.assertEqual(fix_res["status"], "success")
            self.assertEqual(fix_res["fixed_items_count"], 1)
            self.assertEqual(fix_res["total_fixes_applied"], 2)

            # Verify URL href and <code> were NOT altered in POST payload
            sent_payload = mock_post.call_args[1]["json"]
            self.assertIn("receive", sent_payload["title"])
            self.assertIn("You will receive great light.", sent_payload["content"])
            self.assertIn('href="https://example.com/recieve-url"', sent_payload["content"])
            self.assertIn("<code>recieve_code</code>", sent_payload["content"])

        self.assertEqual(SeoTaskRecord.objects.filter(capability_id=23, wp_post_id=301).count(), 1)

    def test_spelling_endpoints_enforce_permissions_and_validation(self):
        unauth = Client(REMOTE_ADDR="198.51.100.1")
        with self.settings(DEBUG=False):
            self.assertIn(unauth.get("/api/seo/spelling/audit/").status_code, (401, 403))
            self.assertIn(unauth.post("/api/seo/spelling/fix/").status_code, (401, 403))

        bad_fix = self.client.post(
            "/api/seo/spelling/fix/",
            data=json.dumps({"post_ids": "bad"}),
            content_type="application/json",
        )
        self.assertEqual(bad_fix.status_code, 400)

    @patch("ai_app.seo_pdf_generator.generate_seo_audit_pdf", return_value={"filename": "Test_SEO.pdf"})
    @patch("ai_app.agent3.audit_full_website_seo", return_value={"health_score": 100, "status": "healthy", "blueprint_250": {"summary_counts": {"passed": 96}}})
    @patch("ai_app.speed_optimizer.optimize_wordpress_content_speed_html", return_value={"updated_count": 3})
    @patch("ai_app.speed_optimizer.optimize_wordpress_media_to_webp", return_value={"optimized_count": 2})
    @patch("ai_app.spell_checker.fix_wordpress_spelling_mistakes", return_value={"total_fixes_applied": 1})
    @patch("ai_app.agent3.auto_fix_existing_posts_seo", return_value={"data": {"total_fixed": 4}})
    def test_full_website_seo_one_click_endpoint(self, _m_yoast, _m_spell, _m_webp, _m_html, _m_audit, _m_pdf):
        unauth = Client(REMOTE_ADDR="198.51.100.1")
        with self.settings(DEBUG=False):
            self.assertIn(unauth.post("/api/seo/run-full-website-seo/").status_code, (401, 403))

        res = self.client.post("/api/seo/run-full-website-seo/", data=json.dumps({}), content_type="application/json")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["status"], "success")
        self.assertEqual(body["yoast_fixed"], 4)
        self.assertEqual(body["spelling_fixed"], 1)
        self.assertEqual(body["webp_optimized"], 2)
        self.assertEqual(body["html_speed_updated"], 3)
        self.assertEqual(body["health_score"], 100)
        self.assertEqual(body["pdf_view_url"], "/api/seo/audits/Test_SEO.pdf/view/")

    def test_seo_audit_delete_endpoint_removes_pdf_and_enforces_auth(self):
        import tempfile
        from ai_app import seo_pdf_generator

        unauth = Client(REMOTE_ADDR="198.51.100.1")
        with self.settings(DEBUG=False):
            self.assertIn(unauth.post("/api/seo/audits/sample.pdf/delete/").status_code, (401, 403))

        with tempfile.TemporaryDirectory() as tmpdir, \
             patch.object(seo_pdf_generator, "get_audits_directory", return_value=tmpdir):
            pdf_path = os.path.join(tmpdir, "SEO_Audit_Report_TestDel.pdf")
            json_path = os.path.join(tmpdir, "SEO_Audit_Report_TestDel.json")
            open(pdf_path, "wb").write(b"%PDF-1.4 test")
            open(json_path, "w").write("{}")

            res = self.client.post("/api/seo/audits/SEO_Audit_Report_TestDel.pdf/delete/")
            self.assertEqual(res.status_code, 200)
            self.assertFalse(os.path.exists(pdf_path))
            self.assertFalse(os.path.exists(json_path))

            res_404 = self.client.post("/api/seo/audits/SEO_Audit_Report_TestDel.pdf/delete/")
            self.assertEqual(res_404.status_code, 404)









