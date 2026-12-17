"""
Django Management Command for Production & Test SEO Monitoring Runs.

Usage:
  Production (Windows Task Scheduler / cron):
    python manage.py run_seo_monitoring --mode production --check all

  Immediate test execution:
    python manage.py run_seo_monitoring --mode test --check all
"""

import json
from django.core.management.base import BaseCommand
from ai_app.seo_monitoring import (
    generate_30d_seo_report,
    run_7d_performance_monitoring,
    run_all_seo_monitoring,
    run_indexing_monitoring,
)


class Command(BaseCommand):
    help = "Executes post-publishing SEO monitoring workflows (24h/48h indexing, 7d performance, 30d report)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--mode",
            choices=["test", "production"],
            default=None,
            help="Override execution mode ('test' runs immediately; 'production' respects schedule intervals).",
        )
        parser.add_argument(
            "--check",
            choices=["all", "24h", "48h", "7d", "30d"],
            default="all",
            help="Which monitoring check to execute.",
        )
        parser.add_argument(
            "--limit",
            type=int,
            default=20,
            help="Maximum number of published WordPress posts to inspect.",
        )

    def handle(self, *args, **options):
        mode = options["mode"]
        check = options["check"]
        limit = options["limit"]

        if check == "24h":
            res = run_indexing_monitoring(checkpoint="24h", mode=mode, limit=limit)
        elif check == "48h":
            res = run_indexing_monitoring(checkpoint="48h", mode=mode, limit=limit)
        elif check == "7d":
            res = run_7d_performance_monitoring(mode=mode, limit=limit)
        elif check == "30d":
            res = generate_30d_seo_report(mode=mode, limit=limit)
        else:
            res = run_all_seo_monitoring(mode=mode, limit=limit)

        self.stdout.write(json.dumps(res, indent=2, default=str))
