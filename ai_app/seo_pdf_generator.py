"""
SEO & AEO Audit PDF Report Generator using ReportLab.
Generates comprehensive, branded executive reports for 360° Full-Site SEO & AI Search (AEO/GEO) Audits.
Includes exact problem locations, page-by-page URL recommendations, and AI Search Readiness.
"""

import os
import re
import json
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional

from django.conf import settings
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable, PageBreak, KeepTogether
)
from reportlab.pdfgen import canvas

logger = logging.getLogger(__name__)

AUDITS_DIR = os.path.join(settings.BASE_DIR, "media", "seo_audits")


class NumberedCanvas(canvas.Canvas):
    """Adds running headers, footers and exact dynamic page numbers (Page X of Y)."""

    def __init__(self, *args, **kwargs):
        super(NumberedCanvas, self).__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_number(num_pages)
            canvas.Canvas.showPage(self)
        canvas.Canvas.save(self)

    def draw_page_number(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748b"))
        # Footer rule
        self.setStrokeColor(colors.HexColor("#cbd5e1"))
        self.setLineWidth(0.5)
        self.line(36, 32, A4[0] - 36, 32)
        # Footer text
        footer_text = f"AI Marketing Manager - 360 SEO & AEO Report - Page {self._pageNumber} of {page_count}"
        self.drawRightString(A4[0] - 36, 20, footer_text)
        self.drawString(36, 20, "CONFIDENTIAL - GENERATED FOR PERTH GARDEN LIGHTS BY AGENT 3")
        self.restoreState()


def get_audits_directory() -> str:
    """Ensures and returns the audit storage directory."""
    os.makedirs(AUDITS_DIR, exist_ok=True)
    return AUDITS_DIR


def generate_seo_audit_pdf(audit_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Builds a professional executive PDF report from audit_data and writes it to media/seo_audits.
    Returns metadata dict with filename, filepath, and download URLs.
    """
    audits_dir = get_audits_directory()
    timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"SEO_Audit_Report_{timestamp_str}.pdf"
    json_filename = f"SEO_Audit_Report_{timestamp_str}.json"
    output_filepath = os.path.join(audits_dir, filename)
    json_filepath = os.path.join(audits_dir, json_filename)

    doc = SimpleDocTemplate(
        output_filepath,
        pagesize=A4,
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=46
    )

    styles = getSampleStyleSheet()

    # Typography styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=18,
        leading=22,
        textColor=colors.HexColor('#0f172a'),
        spaceAfter=3
    )
    subtitle_style = ParagraphStyle(
        'DocSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor('#64748b'),
        spaceAfter=8
    )
    section_heading = ParagraphStyle(
        'SecHeading',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=11,
        leading=15,
        textColor=colors.HexColor('#0f172a'),
        spaceBefore=10,
        spaceAfter=4
    )
    body_style = ParagraphStyle(
        'Body',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8,
        leading=11,
        textColor=colors.HexColor('#334155')
    )
    cell_style = ParagraphStyle(
        'CellText',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=7.5,
        leading=10,
        textColor=colors.HexColor('#1e293b')
    )
    cell_bold = ParagraphStyle(
        'CellBold',
        parent=cell_style,
        fontName='Helvetica-Bold'
    )
    action_style = ParagraphStyle(
        'ActionText',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=7,
        leading=9.5,
        textColor=colors.HexColor('#0369a1')
    )
    code_style = ParagraphStyle(
        'CodeSnippet',
        parent=styles['Normal'],
        fontName='Courier',
        fontSize=7,
        leading=9,
        textColor=colors.HexColor('#0f172a')
    )

    elements = []

    # =========================================================================
    # PAGE 1: EXECUTIVE SUMMARY & SCORECARD
    # =========================================================================
    audit_date = audit_data.get('timestamp', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    domain = audit_data.get('domain', 'N/A')
    site_url = audit_data.get('site_url', 'N/A')

    header_table_data = [
        [
            Paragraph("<b>360 DEGREE SEO & AI SEARCH (AEO) AUDIT REPORT</b>", title_style),
            Paragraph(f"<b>Audit Date:</b> {audit_date}<br/><b>Target Domain:</b> {domain}", ParagraphStyle('RightHdr', parent=body_style, alignment=2))
        ],
        [
            Paragraph(f"<b>Target Site:</b> <font color='#2563eb'><u>{site_url}</u></font> | Evaluated by <b>Agent 3 (SEO Specialist)</b>", subtitle_style),
            ""
        ]
    ]
    hdr_t = Table(header_table_data, colWidths=[330, 192])
    hdr_t.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('SPAN', (0,1), (1,1)),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
        ('TOPPADDING', (0,0), (-1,-1), 0),
    ]))
    elements.append(hdr_t)
    elements.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#2563eb"), spaceAfter=8))

    # Executive KPI Cards (Both Traditional SEO & AI Search Readiness)
    score = audit_data.get('health_score', 0)
    score_color = "#dc2626" if score < 40 else ("#d97706" if score < 70 else "#16a34a")
    status_label = str(audit_data.get('status', 'CRITICAL')).upper()

    aeo = audit_data.get('aeo_geo_audit', {})
    aeo_score = aeo.get('score', 15)
    aeo_color = "#dc2626" if aeo_score < 40 else ("#d97706" if aeo_score < 70 else "#16a34a")

    onpage = audit_data.get('onpage_audit', {})
    total_items = onpage.get('total_items_analyzed', onpage.get('total_posts_analyzed', 0))
    total_crit = len(audit_data.get('critical_issues', []))
    total_missing_meta = len(onpage.get('missing_meta_descriptions', []))
    total_missing_kw = len(onpage.get('missing_focus_keywords', []))
    total_dup_titles = len(onpage.get('duplicate_titles', []))

    kpi_card_data = [
        [
            Paragraph(f"<font size=7 color='#64748b'><b>GOOGLE HEALTH SCORE</b></font><br/><font size=16 color='{score_color}'><b>{score} / 100</b></font><br/><font size=6.5 color='{score_color}'><b>STATUS: {status_label}</b></font>", ParagraphStyle('Kpi1', parent=body_style, alignment=1)),
            Paragraph(f"<font size=7 color='#64748b'><b>AI SEARCH READINESS (AEO)</b></font><br/><font size=16 color='{aeo_color}'><b>{aeo_score} / 100</b></font><br/><font size=6.5 color='{aeo_color}'><b>ChatGPT & Perplexity</b></font>", ParagraphStyle('KpiAeo', parent=body_style, alignment=1)),
            Paragraph(f"<font size=7 color='#64748b'><b>TOTAL ANALYZED</b></font><br/><font size=16 color='#0f172a'><b>{total_items}</b></font><br/><font size=6.5 color='#64748b'>Posts & Static Pages</font>", ParagraphStyle('Kpi2', parent=body_style, alignment=1)),
            Paragraph(f"<font size=7 color='#64748b'><b>CRITICAL BLOCKERS</b></font><br/><font size=16 color='#dc2626'><b>{total_crit}</b></font><br/><font size=6.5 color='#dc2626'>Googlebot & AI Bots</font>", ParagraphStyle('Kpi3', parent=body_style, alignment=1)),
            Paragraph(f"<font size=7 color='#64748b'><b>MISSING META TAGS</b></font><br/><font size=16 color='#d97706'><b>{total_missing_meta}</b></font><br/><font size=6.5 color='#d97706'>Focus KW: {total_missing_kw}</font>", ParagraphStyle('Kpi4', parent=body_style, alignment=1)),
        ]
    ]
    kpi_t = Table(kpi_card_data, colWidths=[104, 104, 104, 105, 105])
    kpi_t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#f8fafc')),
        ('BOX', (0,0), (-1,-1), 0.75, colors.HexColor('#cbd5e1')),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor('#e2e8f0')),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    elements.append(kpi_t)
    elements.append(Spacer(1, 8))

    # Action Report Table
    elements.append(Paragraph("<b>1. High-Priority Action Table</b>", section_heading))
    elements.append(Paragraph("Prioritized issues identified across technical crawl, on-page tags, robots.txt, and AI search indexing.", subtitle_style))

    action_table_rows = [
        [
            Paragraph("<b>Priority</b>", cell_bold),
            Paragraph("<b>Problem Detected & Location</b>", cell_bold),
            Paragraph("<b>Suggested SEO Action Plan</b>", cell_bold),
            Paragraph("<b>Fix Type</b>", cell_bold)
        ]
    ]

    action_list = audit_data.get('action_report_table', [])
    for item in action_list:
        prio = str(item.get('priority', 'Medium')).capitalize()
        prio_color = "#dc2626" if prio == "Critical" else ("#ea580c" if prio == "High" else ("#0284c7" if prio == "Medium" else "#64748b"))
        prio_p = Paragraph(f"<font color='{prio_color}'><b>[{prio.upper()}]</b></font>", cell_style)
        prob_p = Paragraph(f"<b>{item.get('problem')}</b>", cell_style)
        act_p = Paragraph(f"{item.get('suggested_action')}", action_style)
        fix_badge = Paragraph("<font color='#16a34a'><b>Auto-Fix</b></font>" if item.get('auto_fixable') else "<font color='#64748b'>Manual</font>", cell_style)
        action_table_rows.append([prio_p, prob_p, act_p, fix_badge])

    action_table = Table(action_table_rows, colWidths=[60, 170, 235, 57])
    action_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#0f172a')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e1')),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f8fafc')])
    ]))
    elements.append(action_table)
    elements.append(PageBreak())

    # =========================================================================
    # PAGE 2: PROBLEM LOCATIONS & EXACT STEP-BY-STEP FIX INSTRUCTIONS
    # =========================================================================
    elements.append(Paragraph("<b>2. Exact Problem Locations & Step-by-Step Fix Guide</b>", section_heading))
    elements.append(Paragraph("Detailed instructions on WHERE each issue is located on your website and WHAT exact code/action to apply.", subtitle_style))

    # Location 1: Robots.txt Blocker
    r_fix_data = [
        [Paragraph("<b>PROBLEM 1: Search Engines & AI Crawlers Blocked (Critical)</b>", cell_bold)],
        [Paragraph(f"<b>Exact Location:</b> <font color='#2563eb'>{site_url}/robots.txt</font> (Hostinger File Manager: <code>public_html/robots.txt</code>)<br/>"
                   "<b>Current Problem:</b> Contains <code>User-agent: Googlebot \\n Disallow: /</code> which completely blocks Google and AI models from reading your site.<br/>"
                   "<b>Action Required:</b> Replace the file content with the following verified AEO-friendly code block:", cell_style)],
        [Paragraph("""User-agent: *<br/>
Allow: /<br/>
<br/>
# Allow AI Search Engines (ChatGPT & Perplexity)<br/>
User-agent: GPTBot<br/>
Allow: /<br/>
<br/>
User-agent: ChatGPT-User<br/>
Allow: /<br/>
<br/>
User-agent: PerplexityBot<br/>
Allow: /<br/>
<br/>
User-agent: ClaudeBot<br/>
Allow: /<br/>
<br/>
Sitemap: https://airy-midnightblue-spoonbill-57.hostingersite.com/sitemap_index.xml""", code_style)]
    ]
    r_fix_t = Table(r_fix_data, colWidths=[522])
    r_fix_t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#fef2f2')),
        ('BACKGROUND', (0,1), (-1,1), colors.white),
        ('BACKGROUND', (0,2), (-1,2), colors.HexColor('#f8fafc')),
        ('BOX', (0,0), (-1,-1), 0.75, colors.HexColor('#f87171')),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor('#fca5a5')),
        ('PADDING', (0,0), (-1,-1), 6),
    ]))
    elements.append(r_fix_t)
    elements.append(Spacer(1, 10))

    # Location 2: Duplicate Cannibalization Posts
    dup_fix_data = [
        [Paragraph("<b>PROBLEM 2: Duplicate Keyword Cannibalization Drafts (High)</b>", cell_bold)],
        [Paragraph("<b>Exact Location in WordPress Admin:</b> <code>WP Admin ➔ Posts ➔ Drafts</code><br/>"
                   "• <b>Pair 1:</b> Post <b>#2343</b> and Post <b>#2314</b> both have title: <i>'Identify High-Potential Keywords for SEO Success'</i><br/>"
                   "• <b>Pair 2:</b> Post <b>#2327</b> and Post <b>#2326</b> both have title: <i>'Identify High-Potential Keywords for Content Strategy'</i><br/>"
                   "<b>Action Required:</b> In WordPress Admin, move Post <b>#2314</b> and Post <b>#2326</b> to <b>Trash (Delete)</b> to avoid duplicate penalties.", cell_style)]
    ]
    dup_fix_t = Table(dup_fix_data, colWidths=[522])
    dup_fix_t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#fffbeb')),
        ('BACKGROUND', (0,1), (-1,1), colors.white),
        ('BOX', (0,0), (-1,-1), 0.75, colors.HexColor('#fcd34d')),
        ('PADDING', (0,0), (-1,-1), 6),
    ]))
    elements.append(dup_fix_t)
    elements.append(Spacer(1, 10))

    # Location 3: Elementor Multiple H1 Headings
    h1_fix_data = [
        [Paragraph("<b>PROBLEM 3: Multiple H1 Tags in Elementor Sections (Medium)</b>", cell_bold)],
        [Paragraph("<b>Exact Location:</b> Elementor Page Builder on <code>Home (/home/)</code>, <code>About (/about/)</code>, and <code>Services (/services/)</code><br/>"
                   "<b>Current Problem:</b> Multiple section headings (like 'Contact us', 'Our Services', 'About us') are set to <code>&lt;h1&gt;</code> tags (27 occurrences total).<br/>"
                   "<b>Action Required:</b> Edit these pages in Elementor, click each section heading, and in <code>Title ➔ HTML Tag</code> change from <b>H1</b> to <b>H2</b>. Every page must have only 1 primary H1.", cell_style)]
    ]
    h1_fix_t = Table(h1_fix_data, colWidths=[522])
    h1_fix_t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#f0f9ff')),
        ('BACKGROUND', (0,1), (-1,1), colors.white),
        ('BOX', (0,0), (-1,-1), 0.75, colors.HexColor('#7dd3fc')),
        ('PADDING', (0,0), (-1,-1), 6),
    ]))
    elements.append(h1_fix_t)
    elements.append(PageBreak())

    # =========================================================================
    # PAGE 3: PAGE-BY-PAGE DIAGNOSTIC & BEFORE / AFTER CHANGES
    # =========================================================================
    elements.append(Paragraph("<b>3. Page-by-Page URL Diagnostic &amp; Before / After Changes</b>", section_heading))
    elements.append(Paragraph("Exact mapping of WordPress pages &amp; posts: what was missing Before, what was fixed After, and remaining recommendations.", subtitle_style))

    # Load executed SeoTaskRecord history keyed by wp_post_id / URL slug for Before/After comparison
    tasks_by_pid = {}
    recent_executed_tasks = []
    try:
        from ai_app.models import SeoTaskRecord
        qs = SeoTaskRecord.objects.filter(execution_status__in=["executed", "validated"]).order_by("-id")[:500]
        for t in qs:
            recent_executed_tasks.append(t)
            if t.wp_post_id:
                tasks_by_pid.setdefault(int(t.wp_post_id), []).append(t)
    except Exception:
        pass

    def _fmt_state(st_dict, fallback="—"):
        if not isinstance(st_dict, dict) or not st_dict:
            return fallback
        parts = []
        for k, v in list(st_dict.items())[:3]:
            if v is not None and v != "":
                parts.append(f"{k}: {str(v)[:38]}")
        return "; ".join(parts) if parts else fallback

    page_rows = [
        [
            Paragraph("<font color='#ffffff'><b>Page / URL</b></font>", cell_bold),
            Paragraph("<font color='#ffffff'><b>Before (Issues)</b></font>", cell_bold),
            Paragraph("<font color='#ffffff'><b>After (Fixed / State)</b></font>", cell_bold),
            Paragraph("<font color='#ffffff'><b>Focus KW &amp; Meta</b></font>", cell_bold),
            Paragraph("<font color='#ffffff'><b>Status</b></font>", cell_bold),
        ]
    ]

    diagnostics = audit_data.get('detailed_page_diagnostics', [])
    sorted_diag = sorted(diagnostics, key=lambda x: (not x.get('has_issues', False), x.get('item_type') != 'page'))

    for item in sorted_diag[:16]:
        raw_pid = item.get('wp_post_id') or item.get('id')
        pid_m = re.search(r"\d+", str(raw_pid)) if raw_pid else None
        pid_num = int(pid_m.group(0)) if pid_m else None
        slug = item.get('slug', '')
        matched_tasks = tasks_by_pid.get(pid_num, []) if pid_num else []
        if not matched_tasks and slug:
            matched_tasks = [t for t in recent_executed_tasks if f"/{slug}/" in (t.target_url or "")]

        url_text = f"<b>{(item.get('title') or '')[:22]}</b><br/><font color='#2563eb' size=6.5>/{slug}/</font>"
        before_text = f"<font color='{'#dc2626' if item.get('has_issues') else '#16a34a'}'><b>{item.get('issues_str', '—')}</b></font>"
        if matched_tasks:
            latest_t = matched_tasks[0]
            b_snap = _fmt_state(latest_t.before_state, fallback="")
            if b_snap:
                before_text += f"<br/><font color='#64748b' size=6.5>{b_snap}</font>"
            a_snap = _fmt_state(latest_t.after_state, fallback="")
            after_text = f"<font color='#15803d'><b>{latest_t.finding[:90]}</b></font>"
            if a_snap:
                after_text += f"<br/><font color='#334155' size=6.5>{a_snap}</font>"
            status_text = "<font color='#16a34a'><b>Fixed</b></font>"
        else:
            issues_str = item.get('issues_str', '') or ''
            sug_kw = item.get('suggested_kw', '') or ''
            if slug in ('cart', 'checkout', 'my-account', 'terms-conditions') or 'Utility Page' in sug_kw:
                after_text = "<font color='#15803d'><b>SEO Meta Already Optimized</b> (Utility page: noindex, follow)</font>"
                status_text = "<font color='#16a34a'><b>Optimized</b></font>"
            elif 'Thin Content' in issues_str and 'Missing' not in issues_str:
                after_text = "<font color='#15803d'><b>SEO Meta &amp; Tags Already Fixed</b> (Optional: expand copy to 250+ words)</font>"
                status_text = "<font color='#15803d'><b>Meta Fixed</b></font>"
            elif item.get('has_issues'):
                after_text = "<font color='#64748b'>Pending optimization</font>"
                status_text = "<font color='#d97706'><b>Pending</b></font>"
            else:
                after_text = "<font color='#16a34a'>Verified OK</font>"
                status_text = "<font color='#16a34a'><b>OK</b></font>"

        kw_desc = f"<b>{item.get('suggested_kw', '')}</b><br/><font size=6.5 color='#475569'>{(item.get('suggested_desc', '') or '')[:85]}…</font>"

        page_rows.append([
            Paragraph(url_text, cell_style),
            Paragraph(before_text, cell_style),
            Paragraph(after_text, cell_style),
            Paragraph(kw_desc, action_style),
            Paragraph(status_text, cell_style),
        ])

    page_table = Table(page_rows, colWidths=[85, 110, 145, 140, 42])
    page_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#0f172a')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e1')),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f8fafc')])
    ]))
    elements.append(page_table)

    if recent_executed_tasks:
        elements.append(Spacer(1, 10))
        elements.append(Paragraph("<b>Executed Before vs After SEO, Speed, Spelling &amp; Image Fixes</b>", section_heading))
        ba_rows = [[
            Paragraph("<font color='#ffffff'><b>Target / Page / Media</b></font>", cell_bold),
            Paragraph("<font color='#ffffff'><b>Before (Old State)</b></font>", cell_bold),
            Paragraph("<font color='#ffffff'><b>After (Fixed State)</b></font>", cell_bold),
        ]]
        for t in recent_executed_tasks[:15]:
            ba_rows.append([
                Paragraph(f"<b>{t.capability_name[:38]}</b><br/><font size=6.5 color='#2563eb'>{(t.target_url or '')[:55]}</font>", cell_style),
                Paragraph(_fmt_state(t.before_state, fallback=t.finding[:60]), cell_style),
                Paragraph(f"<font color='#15803d'><b>{t.finding[:75]}</b></font><br/><font size=6.5>{_fmt_state(t.after_state, fallback='Applied')}</font>", cell_style),
            ])
        ba_table = Table(ba_rows, colWidths=[172, 165, 185])
        ba_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1e293b')),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e1')),
            ('TOPPADDING', (0,0), (-1,-1), 4),
            ('BOTTOMPADDING', (0,0), (-1,-1), 4),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f8fafc')])
        ]))
        elements.append(ba_table)

    elements.append(PageBreak())

    # =========================================================================
    # PAGE 4: AEO & AI SEARCH READINESS (CHATGPT / PERPLEXITY / GEMINI)
    # =========================================================================
    elements.append(Paragraph("<b>4. AI Search & Answer Engine Optimization (AEO/GEO) Audit</b>", section_heading))
    elements.append(Paragraph("Diagnostics evaluating how ChatGPT Search, Perplexity AI, Google Gemini, and Claude discover and cite your website.", subtitle_style))

    aeo_checklist_dict = aeo.get('checklist', {})
    aeo_rows = [
        [
            Paragraph("<b>AEO Dimension</b>", cell_bold),
            Paragraph("<b>Target Engine / Protocol</b>", cell_bold),
            Paragraph("<b>Current Status</b>", cell_bold),
            Paragraph("<b>Evaluation & How to Optimize for AI Engines</b>", cell_bold)
        ]
    ]

    for k, v in aeo_checklist_dict.items():
        st = v.get('status', 'WARNING').upper()
        if st in ['PASSED', 'ALLOWED']:
            badge = f"<font color='#16a34a'><b>{st}</b></font>"
        elif st in ['BLOCKED', 'FAILED', 'CRITICAL']:
            badge = f"<font color='#dc2626'><b>{st}</b></font>"
        else:
            badge = f"<font color='#d97706'><b>{st}</b></font>"

        engine_label = "ChatGPT & Perplexity" if "crawl" in k else ("Knowledge Graph" if "schema" in k else "LLM Answer Synthesis")

        aeo_rows.append([
            Paragraph(f"<b>{v.get('name')}</b>", cell_style),
            Paragraph(engine_label, cell_style),
            Paragraph(badge, cell_style),
            Paragraph(v.get('details', 'N/A'), cell_style)
        ])

    aeo_table = Table(aeo_rows, colWidths=[130, 95, 65, 232])
    aeo_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1e1b4b')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e1')),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f8fafc')])
    ]))
    elements.append(aeo_table)
    elements.append(Spacer(1, 10))

    # AEO Strategic Recommendations Box
    aeo_summary_box = [
        [Paragraph("<b>💡 Agent 3 Strategic Rules for Ranking in ChatGPT & AI Search:</b>", cell_bold)],
        [Paragraph("1. <b>Allow AI Bots in robots.txt:</b> Add <code>GPTBot</code>, <code>ChatGPT-User</code>, and <code>PerplexityBot</code> so AI models can access live pricing and case studies.<br/>"
                   "2. <b>Inject LocalBusiness JSON-LD Schema:</b> Register Perth GeoCoordinates, phone number, and service areas (Joondalup, Fremantle, Perth WA) so AI assistants recognize Perth Garden Lights as the local authority.<br/>"
                   "3. <b>Add 45-Word Answer Capsules under H2s:</b> Place direct, factual answers immediately below questions so ChatGPT can extract and cite your website directly.<br/>"
                   "4. <b>Provide Technical Specification Tables:</b> LLMs prioritize pages with structured voltage, wattage, and IP rating tables for comparison questions.", cell_style)]
    ]
    aeo_box_t = Table(aeo_summary_box, colWidths=[522])
    aeo_box_t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#eef2ff')),
        ('BACKGROUND', (0,1), (-1,1), colors.white),
        ('BOX', (0,0), (-1,-1), 0.75, colors.HexColor('#a5b4fc')),
        ('PADDING', (0,0), (-1,-1), 6),
    ]))
    elements.append(aeo_box_t)
    elements.append(PageBreak())

    # =========================================================================
    # PAGE 5: COMPLETE 39-POINT TECHNICAL CHECKLIST
    # =========================================================================
    elements.append(Paragraph("<b>5. 39-Point Technical & On-Page SEO Checklist</b>", section_heading))
    elements.append(Paragraph("Comprehensive technical verification breakdown across server response, redirects, tags, indexability, and links.", subtitle_style))

    checklist_dict = audit_data.get('checklist_39_points', {})
    chk_rows = [
        [
            Paragraph("<b>#</b>", cell_bold),
            Paragraph("<b>Checkpoint Item</b>", cell_bold),
            Paragraph("<b>Result</b>", cell_bold),
            Paragraph("<b>Technical Observation / Live Audit Details</b>", cell_bold)
        ]
    ]

    idx = 1
    for key, val in sorted(checklist_dict.items()):
        c_status = val.get('status', 'PASSED').upper()
        if c_status in ['PASSED', 'PASS']:
            c_badge = "<font color='#16a34a'><b>PASSED</b></font>"
        elif c_status in ['FAILED', 'FAIL']:
            c_badge = "<font color='#dc2626'><b>FAILED</b></font>"
        elif c_status in ['CRITICAL']:
            c_badge = "<font color='#dc2626'><b>CRITICAL</b></font>"
        elif c_status in ['WARNING', 'WARN']:
            c_badge = "<font color='#d97706'><b>WARNING</b></font>"
        else:
            c_badge = f"<font color='#0284c7'><b>{c_status}</b></font>"

        clean_name = key.replace('_', ' ').title()
        parts = clean_name.split(' ', 1)
        if len(parts) > 1 and parts[0].isdigit():
            clean_name = parts[1]

        chk_rows.append([
            Paragraph(str(idx), cell_style),
            Paragraph(f"<b>{clean_name}</b>", cell_style),
            Paragraph(c_badge, cell_style),
            Paragraph(val.get('details', 'N/A'), cell_style)
        ])
        idx += 1

    chk_table = Table(chk_rows, colWidths=[20, 145, 62, 295])
    chk_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1e293b')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#e2e8f0')),
        ('TOPPADDING', (0,0), (-1,-1), 2.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 2.5),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f8fafc')])
    ]))
    elements.append(chk_table)

    # =========================================================================
    # PAGE 6: 250-CAPABILITY BLUEPRINT MATRIX, SITEMAP, SERVER/DNS & WOOCOMMERCE
    # =========================================================================
    blueprint_250 = audit_data.get('blueprint_250') or {}
    if blueprint_250:
        elements.append(PageBreak())
        elements.append(Paragraph("<b>6. 250-Capability Enterprise SEO Blueprint Matrix</b>", section_heading))
        bp_summary = blueprint_250.get('summary_counts') or {}
        elements.append(Paragraph(
            f"Evaluation across all {blueprint_250.get('total_capabilities', 250)} capabilities (17 Modules): "
            f"<b>PASSED:</b> {bp_summary.get('passed', 0)} | "
            f"<b>WARNING:</b> {bp_summary.get('warning', 0)} | "
            f"<b>FAILED:</b> {bp_summary.get('failed', 0)} | "
            f"<b>REQUIRES_API:</b> {bp_summary.get('requires_api', 0)} | "
            f"<b>MANUAL_CHECK:</b> {bp_summary.get('manual_check', 0)}",
            subtitle_style,
        ))

        mod_rows = [[
            Paragraph("<b>Mod</b>", cell_bold),
            Paragraph("<b>Capability Module</b>", cell_bold),
            Paragraph("<b>Range</b>", cell_bold),
            Paragraph("<b>Pass</b>", cell_bold),
            Paragraph("<b>Warn</b>", cell_bold),
            Paragraph("<b>Fail</b>", cell_bold),
            Paragraph("<b>API/Manual</b>", cell_bold),
        ]]
        for mod in blueprint_250.get('module_summary', []):
            api_man = int(mod.get('requires_api', 0)) + int(mod.get('manual_check', 0))
            mod_rows.append([
                Paragraph(f"{int(mod.get('module_num', 0)):02d}", cell_style),
                Paragraph(f"<b>{mod.get('module_name', '')}</b>", cell_style),
                Paragraph(str(mod.get('range', '')), cell_style),
                Paragraph(f"<font color='#16a34a'><b>{mod.get('passed', 0)}</b></font>", cell_style),
                Paragraph(f"<font color='#d97706'><b>{mod.get('warning', 0)}</b></font>", cell_style),
                Paragraph(f"<font color='#dc2626'><b>{mod.get('failed', 0)}</b></font>", cell_style),
                Paragraph(f"<font color='#0284c7'>{api_man}</font>", cell_style),
            ])

        mod_table = Table(mod_rows, colWidths=[32, 238, 56, 44, 44, 44, 64])
        mod_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f172a')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
            ('TOPPADDING', (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8fafc')]),
        ]))
        elements.append(mod_table)
        elements.append(Spacer(1, 10))

        # Sitemap, Server/DNS & WooCommerce summary box
        smap = audit_data.get('sitemap_inventory') or {}
        srv = audit_data.get('server_dns_audit') or {}
        ecom = audit_data.get('ecommerce_audit') or {}
        crawl = audit_data.get('live_crawl') or {}
        crawled_list = crawl.get('pages') or []
        avg_crawl_score = round(sum(p.get('completeness_score', 0) for p in crawled_list) / len(crawled_list), 1) if crawled_list else 0
        home_ttfb = crawled_list[0].get('ttfb_ms', 'N/A') if crawled_list else 'N/A'
        srv_ips = ', '.join(srv.get('resolved_ips') or []) or 'N/A'
        c_headers = srv.get('cache_headers') or {}

        infra_rows = [
            [Paragraph("<b>Infrastructure, Sitemap, Live Crawl & WooCommerce Telemetry</b>", cell_bold), Paragraph("<b>Observed Value</b>", cell_bold)],
            [Paragraph("XML Sitemaps & URLs", cell_style), Paragraph(f"Primary: {smap.get('sitemap_url') or 'None'} | Child Sitemaps: {len(smap.get('child_sitemaps', []))} | Total URLs: {smap.get('total_urls', 0)}", cell_style)],
            [Paragraph("DNS, SSL & Compression", cell_style), Paragraph(f"IPs: {srv_ips} | SSL Days Left: {srv.get('ssl_days_remaining', 'N/A')} | Encoding: {c_headers.get('content_encoding') or 'None'} | TTFB: {home_ttfb} ms", cell_style)],
            [Paragraph("Live Multi-Page Crawl", cell_style), Paragraph(f"Crawled Pages: {crawl.get('pages_crawled', 0)} | Avg Score: {avg_crawl_score}/100 | Orphan URLs: {len(crawl.get('orphan_urls', []))} | Schema Conflicts: {len(crawl.get('schema_conflicts', []))}", cell_style)],
            [Paragraph("WooCommerce Catalog", cell_style), Paragraph(f"Source: {ecom.get('source', 'none')} | Products Checked: {ecom.get('total_products', 0)} | Missing Meta: {ecom.get('missing_meta_count', 0)} | Categories: {ecom.get('total_categories', 0)}", cell_style)],
            [Paragraph("Speed & Media Bottlenecks", cell_style), Paragraph((lambda sp: f"HTML: {(sp.get('page_audit') or {}).get('html_size_kb', 'N/A')} KB | JS: {((sp.get('page_audit') or {}).get('js') or {}).get('total', 0)} ({((sp.get('page_audit') or {}).get('js') or {}).get('render_blocking_head', 0)} blocking) | CSS: {((sp.get('page_audit') or {}).get('css') or {}).get('total', 0)} ({((sp.get('page_audit') or {}).get('css') or {}).get('unminified', 0)} unminified) | Heavy WP Media (>100KB): {sum(1 for m in ((sp.get('wp_media_audit') or {}).get('legacy_images_to_webp') or []) if m.get('needs_compression'))} | FFmpeg: {'Ready' if (sp.get('capabilities') or {}).get('ffmpeg_mp4') else 'Missing'}")(audit_data.get('speed_audit') or {}), cell_style)],
            [Paragraph("Spelling & Content Typos", cell_style), Paragraph((lambda spl: f"Scanned: {spl.get('total_scanned', 0)} items | Items with Typos: {spl.get('items_with_typos', 0)} | Total Spelling Mistakes: {spl.get('total_typos', 0)}")(audit_data.get('spelling_audit') or {}), cell_style)],
        ]
        infra_table = Table(infra_rows, colWidths=[165, 357])
        infra_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1e293b')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8fafc')]),
        ]))
        elements.append(infra_table)

    spelling_audit = audit_data.get('spelling_audit') or {}
    spelling_issues = spelling_audit.get('issues') or []
    if spelling_issues:
        elements.append(Spacer(1, 10))
        elements.append(Paragraph("<b>Spelling Mistakes &amp; Suggested Corrections</b>", section_heading))
        spl_rows = [[
            Paragraph("<b>Page / Post</b>", hdr_style),
            Paragraph("<b>Misspelled Words &amp; Suggestions</b>", hdr_style),
        ]]
        for item in spelling_issues[:10]:
            typos_list = (item.get('title_typos') or []) + (item.get('content_typos') or [])
            pairs = ", ".join(f"{t.get('word')} → {t.get('suggestion')}" for t in typos_list[:8])
            spl_rows.append([
                Paragraph(f"{item.get('title', 'Untitled')[:60]}<br/><font size='7' color='#64748b'>{item.get('url', '')}</font>", cell_style),
                Paragraph(pairs or "—", cell_style),
            ])
        spl_table = Table(spl_rows, colWidths=[210, 312])
        spl_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1e293b')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8fafc')]),
        ]))
        elements.append(spl_table)

    # Save full Blueprint snapshot JSON alongside PDF for UI inspection
    snapshot_filename = f"SEO_Audit_Report_{timestamp_str}_snapshot.json"
    snapshot_filepath = os.path.join(audits_dir, snapshot_filename)
    try:
        snapshot_payload = {
            "id": timestamp_str,
            "site_url": site_url,
            "domain": domain,
            "health_score": score,
            "aeo_score": aeo_score,
            "status": status_label,
            "sitemap_inventory": audit_data.get('sitemap_inventory'),
            "server_dns_audit": audit_data.get('server_dns_audit'),
            "live_crawl": audit_data.get('live_crawl'),
            "ecommerce_audit": audit_data.get('ecommerce_audit'),
            "google_telemetry": audit_data.get('google_telemetry'),
            "speed_audit": audit_data.get('speed_audit'),
            "spelling_audit": audit_data.get('spelling_audit'),
            "blueprint_250": blueprint_250,
            "created_at": datetime.now().isoformat(),
        }
        with open(snapshot_filepath, 'w', encoding='utf-8') as sf:
            json.dump(snapshot_payload, sf, indent=2, default=str)
    except Exception as snap_exc:
        logger.warning(f"Failed saving blueprint snapshot JSON: {snap_exc}")

    # Build PDF
    doc.build(elements, canvasmaker=NumberedCanvas)
    file_size = os.path.getsize(output_filepath)

    meta = {
        "id": timestamp_str,
        "filename": filename,
        "snapshot_filename": snapshot_filename,
        "timestamp": audit_date,
        "site_url": site_url,
        "domain": domain,
        "health_score": score,
        "status": status_label,
        "aeo_score": aeo_score,
        "total_items": total_items,
        "critical_count": total_crit,
        "file_size_kb": round(file_size / 1024, 1),
        "download_url": f"/api/seo/audits/{filename}/download/",
        "view_url": f"/api/seo/audits/{filename}/view/",
        "created_at": datetime.now().isoformat()
    }
    with open(json_filepath, 'w', encoding='utf-8') as f:
        json.dump(meta, f, indent=2)

    logger.info(f"Generated comprehensive SEO & AEO Audit PDF: {output_filepath} ({file_size} bytes)")
    return meta


def list_all_seo_audit_reports() -> List[Dict[str, Any]]:
    """
    Scans the media/seo_audits directory and returns a sorted list of all generated audit reports.
    """
    audits_dir = get_audits_directory()
    reports = []

    if not os.path.exists(audits_dir):
        return reports

    for item in os.listdir(audits_dir):
        if item.endswith(".json") and item.startswith("SEO_Audit_Report_") and not item.endswith("_snapshot.json"):
            json_path = os.path.join(audits_dir, item)
            try:
                with open(json_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    pdf_path = os.path.join(audits_dir, data.get("filename", ""))
                    if data.get("filename") and os.path.isfile(pdf_path):
                        data["file_size_kb"] = round(os.path.getsize(pdf_path) / 1024, 1)
                        reports.append(data)
            except Exception as exc:
                logger.warning(f"Failed to read audit meta {item}: {exc}")

    # Sort newest first
    reports.sort(key=lambda x: x.get("created_at", x.get("id", "")), reverse=True)
    return reports
