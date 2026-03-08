"""
Uno Platform Prospect Pipeline -- Sales Copilot CRM
Seeds 10 prospect companies with contacts and buying signals,
runs full intent intelligence pipeline, and outputs a dashboard.

Usage: python seed_uno_pipeline.py
"""
import asyncio
import sys
import uuid
import random
from datetime import datetime, timedelta, timezone

# -- Patch settings before any app imports ------------------------------------
import os
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///uno_pipeline.db"
os.environ["DATABASE_URL_SYNC"] = "sqlite:///uno_pipeline.db"
os.environ["OPENAI_API_KEY"] = "test"
os.environ["ANTHROPIC_API_KEY"] = "test"

from sqlalchemy import JSON, String as SAString, Text
from sqlalchemy.types import TypeDecorator
import sqlalchemy.dialects.postgresql as pg_dialects

pg_dialects.JSONB = JSON  # type: ignore[attr-defined]
pg_dialects.ARRAY = lambda *a, **kw: JSON()  # type: ignore[attr-defined]

class FakeUUID(TypeDecorator):
    impl = SAString(36)
    cache_ok = True
    def __init__(self, *a, **kw):
        super().__init__()
    def process_bind_param(self, value, dialect):
        return str(value) if value is not None else value
    def process_result_value(self, value, dialect):
        return value
pg_dialects.UUID = FakeUUID  # type: ignore[attr-defined]

import pgvector.sqlalchemy as pgv
class FakeVector(TypeDecorator):
    impl = Text
    cache_ok = True
    def __init__(self, *a, **kw):
        super().__init__()
pgv.Vector = FakeVector  # type: ignore[attr-defined]

# -- Now safe to import app modules ------------------------------------------
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from app.models.base import Base
from app.models.account import Account, Person
from app.models.signal import Signal, SignalType
from app.models.intent import IntentTier

DATABASE_URL = "sqlite+aiosqlite:///uno_pipeline.db"
engine = create_async_engine(DATABASE_URL, echo=False)
SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

uid = uuid.uuid4


def safe_print(text: str):
    """Print text safely on Windows by replacing non-ASCII characters."""
    try:
        print(text)
    except UnicodeEncodeError:
        print(text.encode("ascii", errors="replace").decode("ascii"))


# -- Prospect Data ------------------------------------------------------------
# Signal days_ago tuned for realistic score spread via recency decay:
#   - HOT accounts: many recent signals (1-10 days)
#   - WARM accounts: signals spread 5-30 days
#   - COLD accounts: signals mostly old (20-80 days)
# Pattern triggers (within 60 days):
#   - expansion_mode:    hiring >= 3 AND funding >= 1
#   - transformation:    tech_stack_change >= 2 AND leadership_change >= 1
#   - active_evaluation: buying_intent >= 2 OR procurement >= 1

PROSPECTS = [
    {
        "name": "AutoDrive Systems",
        "domain": "autodrivesys.com",
        "industry": "Automotive",
        "size": "200-500",
        "pain": "Xamarin dealer management app hitting EOL, needs migration path",
        "contacts": [
            ("Jennifer Walsh", "CTO", "jennifer.walsh@autodrivesys.com"),
            ("Miguel Santos", "VP Engineering", "miguel.santos@autodrivesys.com"),
            ("Rachel Kim", ".NET Architect", "rachel.kim@autodrivesys.com"),
            ("Tyler Bennett", "Senior Xamarin Developer", "tyler.bennett@autodrivesys.com"),
            ("Nicole Adams", "Product Manager", "nicole.adams@autodrivesys.com"),
        ],
        "signals": [
            # 3 hiring (recent) + 1 funding -> expansion_mode
            # 2 tech_stack + 1 leadership -> transformation
            # 2 buying_intent -> active_evaluation
            (SignalType.buying_intent, "RFP: Xamarin Migration Framework", "Need framework supporting incremental migration from Xamarin", 1),
            (SignalType.tech_stack_change, "Xamarin EOL Migration Planning", "Evaluating migration from Xamarin.Forms to modern framework", 2),
            (SignalType.hiring, "Hiring: .NET MAUI/Uno Platform Developer", "New role for cross-platform mobile development", 3),
            (SignalType.hiring, "Hiring: Cross-Platform Mobile Developer", "Replacing Xamarin expertise with modern cross-platform skills", 4),
            (SignalType.buying_intent, "POC: Uno Platform for Dealer App", "Testing Uno Platform as Xamarin replacement", 5),
            (SignalType.hiring, "Hiring: Mobile QA Engineer", "Quality assurance for cross-platform dealer app", 6),
            (SignalType.tech_stack_change, ".NET MAUI vs Uno Platform Evaluation", "Head-to-head comparison for dealer management app", 8),
            (SignalType.funding, "AutoDrive Systems raises $30M Series B", "Investment in digital dealer platform", 12),
            (SignalType.leadership_change, "New CTO hired from Tesla", "Focus on mobile-first dealer experience", 15),
        ],
    },
    {
        "name": "PrimeVault Banking",
        "domain": "primevault.com",
        "industry": "Fintech",
        "size": "200-500",
        "pain": "Desktop trading app needs WebAssembly version for browser access",
        "contacts": [
            ("Alexander Reed", "CTO", "alexander.reed@primevault.com"),
            ("Catherine Liu", "VP Engineering", "catherine.liu@primevault.com"),
            ("Ryan O'Connor", ".NET Architect", "ryan.oconnor@primevault.com"),
            ("Emily Chang", "Senior .NET Developer", "emily.chang@primevault.com"),
            ("Mark Sullivan", "Head of Product", "mark.sullivan@primevault.com"),
        ],
        "signals": [
            (SignalType.tech_stack_change, "WebAssembly Adoption for Trading Platform", "Evaluating WASM for real-time trading in browser", 1),
            (SignalType.hiring, "Hiring: WebAssembly/.NET Developer", "Building browser-based trading experience", 2),
            (SignalType.hiring, "Hiring: .NET Performance Engineer", "Optimizing WASM rendering for financial data", 4),
            (SignalType.buying_intent, "POC: Uno Platform WASM for Financial Dashboards", "Testing Uno Platform's WebAssembly output", 5),
            (SignalType.buying_intent, "Vendor selection: Desktop-to-WASM framework", "Need single codebase for desktop + web trading app", 7),
            (SignalType.hiring, "Hiring: Front-End .NET Engineer", "Browser-based trading UI development", 8),
            (SignalType.funding, "PrimeVault raises $45M Series C", "Expanding digital trading platform", 10),
            (SignalType.tech_stack_change, "SignalR to gRPC-Web migration", "Performance optimization for real-time data feeds", 14),
            (SignalType.leadership_change, "New Head of Product from Robinhood", "Focus on modern web-based trading UX", 16),
        ],
    },
    {
        "name": "Meridian Financial Group",
        "domain": "meridianfg.com",
        "industry": "Financial Services",
        "size": "500-1000",
        "pain": "WPF desktop trading platform needs web/mobile expansion",
        "contacts": [
            ("Marcus Chen", "CTO", "marcus.chen@meridianfg.com"),
            ("Priya Sharma", "VP Engineering", "priya.sharma@meridianfg.com"),
            ("David Kowalski", ".NET Architect", "david.kowalski@meridianfg.com"),
            ("Sarah Lin", "Senior .NET Developer", "sarah.lin@meridianfg.com"),
            ("James Mitchell", "IT Director", "james.mitchell@meridianfg.com"),
        ],
        "signals": [
            (SignalType.buying_intent, "RFP: Cross-Platform UI Framework for Financial Apps", "Evaluating frameworks for multi-platform trading tools", 2),
            (SignalType.hiring, "Hiring: .NET Developer -- Cross-Platform Focus", "Looking for .NET devs with web and mobile experience", 4),
            (SignalType.hiring, "Hiring: WPF to Web Migration Engineer", "Need engineers to migrate WPF trading screens to web", 6),
            (SignalType.tech_stack_change, "Evaluating WebAssembly for Trading UI", "Research spike on Blazor/WASM for real-time dashboards", 8),
            (SignalType.buying_intent, "POC Request: Desktop-to-Web Migration Framework", "Proof of concept for migrating WPF to web+mobile", 10),
            (SignalType.funding, "Meridian Financial closes $75M Series D", "Funding earmarked for digital transformation", 18),
            (SignalType.tech_stack_change, "Azure DevOps to GitHub Actions migration", "Modernizing CI/CD pipeline for cross-platform builds", 25),
        ],
    },
    {
        "name": "TransGlobal Logistics",
        "domain": "transgloballog.com",
        "industry": "Transportation",
        "size": "1000-5000",
        "pain": ".NET fleet management system needs cross-platform driver apps",
        "contacts": [
            ("William Turner", "CTO", "william.turner@transgloballog.com"),
            ("Maria Gonzalez", "VP Engineering", "maria.gonzalez@transgloballog.com"),
            ("Brian Patel", ".NET Architect", "brian.patel@transgloballog.com"),
            ("Karen Wu", "IT Director", "karen.wu@transgloballog.com"),
            ("Steve Robinson", "Senior .NET Developer", "steve.robinson@transgloballog.com"),
        ],
        "signals": [
            (SignalType.hiring, "Hiring: .NET Developer -- Mobile & IoT", "Cross-platform development for fleet tracking", 3),
            (SignalType.tech_stack_change, "Fleet Management Cloud Migration", "Moving .NET Framework apps to .NET 8 + cloud", 5),
            (SignalType.buying_intent, "Vendor Selection: Cross-Platform Fleet App Framework", "Evaluating frameworks for driver-facing mobile apps", 7),
            (SignalType.hiring, "Hiring: Xamarin Developer for Driver App", "Mobile app for truck drivers", 10),
            (SignalType.tech_stack_change, "Azure migration for .NET workloads", "Cloud-native transformation underway", 14),
            (SignalType.leadership_change, "New CTO from FedEx joins TransGlobal", "Mandate to modernize tech stack", 18),
            (SignalType.funding, "TransGlobal secures $120M growth equity", "Investing in technology modernization", 22),
        ],
    },
    {
        "name": "NorthStar Insurance",
        "domain": "northstarins.com",
        "industry": "Insurance",
        "size": "1000-5000",
        "pain": "Legacy WinForms policy management system needs mobile agent app",
        "contacts": [
            ("Robert Hayes", "CTO", "robert.hayes@northstarins.com"),
            ("Amanda Foster", "VP Engineering", "amanda.foster@northstarins.com"),
            ("Kevin Park", "Senior .NET Developer", "kevin.park@northstarins.com"),
            ("Lisa Rodriguez", ".NET Team Lead", "lisa.rodriguez@northstarins.com"),
        ],
        "signals": [
            (SignalType.tech_stack_change, "WinForms to Modern UI Migration Study", "Evaluating options to replace aging WinForms apps", 5),
            (SignalType.hiring, "Hiring: Xamarin/MAUI Developer", "Mobile app development for field agents", 8),
            (SignalType.buying_intent, "Vendor evaluation: Cross-platform .NET frameworks", "Comparing MAUI, Avalonia, Uno Platform", 10),
            (SignalType.hiring, "Hiring: .NET Modernization Architect", "Legacy system modernization initiative", 12),
            (SignalType.leadership_change, "New VP Engineering joins from Allstate", "Bringing mobile-first mindset from previous role", 16),
            (SignalType.tech_stack_change, ".NET 8 upgrade initiative", "Upgrading from .NET Framework 4.8 to .NET 8", 22),
        ],
    },
    {
        "name": "RetailEdge Commerce",
        "domain": "retailedge.com",
        "industry": "Retail",
        "size": "200-500",
        "pain": "Xamarin POS app reaching EOL, needs modern cross-platform replacement",
        "contacts": [
            ("Ashley Morgan", "CTO", "ashley.morgan@retailedge.com"),
            ("Derek Simmons", "VP Engineering", "derek.simmons@retailedge.com"),
            ("Vanessa Cruz", ".NET Team Lead", "vanessa.cruz@retailedge.com"),
            ("Jason Lee", "Senior Xamarin Developer", "jason.lee@retailedge.com"),
        ],
        "signals": [
            (SignalType.tech_stack_change, "Xamarin.Forms EOL Migration Planning", "POS app must migrate before Xamarin support ends", 3),
            (SignalType.buying_intent, "Vendor selection: Xamarin replacement framework", "Evaluating MAUI, Uno Platform, Flutter", 6),
            (SignalType.hiring, "Hiring: .NET MAUI/Cross-Platform Developer", "Replacing Xamarin POS development team", 9),
            (SignalType.tech_stack_change, "Unified POS Architecture -- Single Codebase", "Want one codebase for iOS, Android, Windows POS", 12),
            (SignalType.buying_intent, "POC: Uno Platform for Retail POS", "Testing touch-optimized UI on multiple devices", 15),
            (SignalType.hiring, "Hiring: Mobile DevOps Engineer", "CI/CD for cross-platform POS builds", 20),
        ],
    },
    {
        "name": "HealthBridge Medical",
        "domain": "healthbridge.com",
        "industry": "Healthcare",
        "size": "500-1000",
        "pain": "WPF clinical dashboard needs web access with strict compliance",
        "contacts": [
            ("Dr. Patricia Nguyen", "CTO", "patricia.nguyen@healthbridge.com"),
            ("Andrew Blake", "VP Engineering", "andrew.blake@healthbridge.com"),
            ("Jessica Martinez", ".NET Architect", "jessica.martinez@healthbridge.com"),
            ("Tom Henderson", "Senior .NET Developer", "tom.henderson@healthbridge.com"),
        ],
        "signals": [
            (SignalType.buying_intent, "RFP: HIPAA-Compliant Cross-Platform Framework", "Framework must support audit logging and encryption", 4),
            (SignalType.hiring, "Hiring: .NET Developer -- Healthcare", "HIPAA-compliant application development", 8),
            (SignalType.tech_stack_change, "WPF Clinical Dashboard Web Modernization", "Need browser-based access to clinical tools", 12),
            (SignalType.buying_intent, "Vendor evaluation: Web frameworks for medical apps", "Security and compliance are top criteria", 16),
            (SignalType.tech_stack_change, "FHIR API Integration Initiative", "Modernizing data exchange standards", 22),
            (SignalType.hiring, "Hiring: Security-Focused .NET Engineer", "Building compliant cross-platform apps", 28),
        ],
    },
    {
        "name": "EnergyFlow Analytics",
        "domain": "energyflow.io",
        "industry": "Energy",
        "size": "100-200",
        "pain": "WPF analytics dashboard needs mobile and web for field engineers",
        "contacts": [
            ("Olivia Stewart", "CTO", "olivia.stewart@energyflow.io"),
            ("Thomas Garcia", "VP Engineering", "thomas.garcia@energyflow.io"),
            ("Hannah Wright", ".NET Architect", "hannah.wright@energyflow.io"),
            ("Lucas Johnson", "Senior .NET Developer", "lucas.johnson@energyflow.io"),
            ("Sophia Davis", "Product Manager", "sophia.davis@energyflow.io"),
        ],
        "signals": [
            (SignalType.hiring, "Hiring: .NET Developer -- Data Visualization", "Building cross-platform energy analytics dashboards", 6),
            (SignalType.buying_intent, "Vendor evaluation: .NET charting + cross-platform", "Need rich data visualization across platforms", 10),
            (SignalType.tech_stack_change, "WPF Dashboard Web Modernization", "Need browser access to analytics for field engineers", 15),
            (SignalType.tech_stack_change, "Progressive Web App for Field Access", "Offline-capable analytics for remote energy sites", 22),
            (SignalType.funding, "EnergyFlow Analytics raises $18M Series A", "Accelerating product development", 30),
            (SignalType.hiring, "Hiring: UX Designer -- Cross-Platform", "Designing unified experience across desktop/mobile/web", 35),
        ],
    },
    {
        "name": "GovTech Solutions",
        "domain": "govtechsol.com",
        "industry": "Government",
        "size": "500-1000",
        "pain": ".NET internal tools need Linux and web deployment for FedRAMP",
        "contacts": [
            ("Richard Hoffman", "IT Director", "richard.hoffman@govtechsol.com"),
            ("Diana Price", "CTO", "diana.price@govtechsol.com"),
            ("Nathan Young", ".NET Architect", "nathan.young@govtechsol.com"),
            ("Michelle Carter", "Senior .NET Developer", "michelle.carter@govtechsol.com"),
        ],
        "signals": [
            (SignalType.buying_intent, "RFP: Cross-Platform Framework for Government Apps", "Must support Windows, Linux, and Web targets", 8),
            (SignalType.tech_stack_change, "Linux Deployment Mandate for .NET Apps", "Government requires Linux-compatible .NET applications", 14),
            (SignalType.hiring, "Hiring: .NET Developer -- Cross-Platform/Linux", "Building Linux-deployable .NET tools", 20),
            (SignalType.tech_stack_change, "FedRAMP Compliance for Web Applications", "Web deployment required for cloud authorization", 30),
            (SignalType.buying_intent, "Vendor evaluation: .NET UI frameworks with Linux support", "Comparing Avalonia, Uno Platform, Blazor", 40),
        ],
    },
    {
        "name": "BuildForce Construction",
        "domain": "buildforce.io",
        "industry": "Construction SaaS",
        "size": "100-200",
        "pain": "WPF project management tool needs web version for field workers",
        "contacts": [
            ("Daniel Cooper", "CTO", "daniel.cooper@buildforce.io"),
            ("Samantha Brooks", ".NET Architect", "samantha.brooks@buildforce.io"),
            ("Chris O'Brien", "Senior .NET Developer", "chris.obrien@buildforce.io"),
        ],
        "signals": [
            (SignalType.hiring, "Hiring: Full-Stack .NET Developer", "Web and desktop development for construction SaaS", 15),
            (SignalType.tech_stack_change, "Blazor WebAssembly Investigation", "Evaluating Blazor WASM for field-worker web app", 25),
            (SignalType.buying_intent, "Web version of WPF tool -- vendor research", "Looking for frameworks to bring WPF app to browsers", 35),
            (SignalType.tech_stack_change, "PWA Requirements for Construction Sites", "Need offline-capable web app for field use", 50),
        ],
    },
]

# -- Uno Platform-specific outreach recommendations --------------------------

OUTREACH_BY_PAIN = {
    "WPF": {
        "strategy": (
            "Uno Platform enables reusing existing WPF/XAML skills and code to target Web (WASM), "
            "iOS, Android, macOS, and Linux -- no rewrite needed. Offer a migration assessment."
        ),
        "subject_line": "Bring your WPF app to web & mobile without a rewrite",
        "cta": "Free 30-min WPF-to-Web migration assessment",
    },
    "WinForms": {
        "strategy": (
            "Uno Platform provides a modern XAML-based UI that .NET teams can adopt incrementally. "
            "Highlight the path from WinForms to XAML to cross-platform with shared business logic."
        ),
        "subject_line": "Modernize your WinForms apps -- keep your .NET investment",
        "cta": "WinForms modernization roadmap session",
    },
    "Xamarin": {
        "strategy": (
            "Uno Platform is the natural Xamarin.Forms successor with broader reach (Web + Desktop). "
            "Emphasize seamless migration, XAML compatibility, and Uno Studio Pro tooling ($39/mo)."
        ),
        "subject_line": "Xamarin EOL is here -- your migration path is ready",
        "cta": "Free Xamarin-to-Uno migration assessment + POC",
    },
    "WebAssembly": {
        "strategy": (
            "Uno Platform's WebAssembly head delivers near-native performance in the browser. "
            "Demo the WASM playground and highlight real-time data rendering capabilities."
        ),
        "subject_line": "Ship your .NET desktop app to the browser via WebAssembly",
        "cta": "Live WASM demo with your app's data model",
    },
    "Linux": {
        "strategy": (
            "Uno Platform targets Linux via Skia, enabling .NET apps on Linux desktops and web. "
            "Key for government/compliance: single codebase, multiple deployment targets."
        ),
        "subject_line": ".NET apps on Linux + Web -- single codebase, FedRAMP ready",
        "cta": "Linux deployment proof-of-concept workshop",
    },
    "cross-platform": {
        "strategy": (
            "Uno Platform: single C#/XAML codebase for Windows, Web, iOS, Android, macOS, Linux. "
            "Studio Pro ($39/mo/seat) adds Hot Reload, design-time data, and XAML productivity tools."
        ),
        "subject_line": "One C#/XAML codebase, every platform -- see how",
        "cta": "Uno Platform technical overview + Studio Pro trial",
    },
}


def get_outreach(pain: str) -> dict:
    """Match pain point keywords to Uno-specific outreach."""
    pain_lower = pain.lower()
    for keyword, data in OUTREACH_BY_PAIN.items():
        if keyword.lower() in pain_lower:
            return data
    return OUTREACH_BY_PAIN["cross-platform"]


# -- Seeding ------------------------------------------------------------------

async def create_tables():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def seed_all(db: AsyncSession) -> list[str]:
    """Seed all 10 prospect accounts with contacts and signals. Returns account IDs."""
    now = datetime.now(timezone.utc)
    account_ids = []

    for p in PROSPECTS:
        account_id = uid()
        account_ids.append(str(account_id))

        db.add(Account(
            id=account_id, name=p["name"], domain=p["domain"],
            industry=p["industry"], size=p["size"],
        ))

        for name, title, email in p["contacts"]:
            db.add(Person(
                id=uid(), account_id=account_id,
                name=name, email=email, title=title,
            ))

        for sig_type, title, summary, days_ago in p["signals"]:
            db.add(Signal(
                id=uid(), account_id=account_id, type=sig_type,
                title=title, summary=summary, source="web",
                relevance_score=round(random.uniform(0.65, 0.95), 2),
                created_at=now - timedelta(days=days_ago),
            ))

    await db.commit()
    total_contacts = sum(len(p["contacts"]) for p in PROSPECTS)
    total_signals = sum(len(p["signals"]) for p in PROSPECTS)
    safe_print(f"  Seeded {len(PROSPECTS)} accounts, {total_contacts} contacts, {total_signals} signals")
    return account_ids


# -- Pipeline Execution -------------------------------------------------------

async def run_pipeline(db: AsyncSession, account_ids: list[str]):
    """Run full intent pipeline and print dashboard."""
    from app.workflows.intent_refresh import refresh_all_intents
    from app.intent_engine.committee import build_buying_committee, rank_decision_makers
    from app.intent_engine.detector import (
        detect_buying_pattern, detect_hiring_spike, detect_intent_momentum,
    )

    # Step 1: Refresh all intent scores + authority scores
    safe_print("\n  Running intent scoring engine...")
    results = await refresh_all_intents(db)
    safe_print(f"  Scored {len(results)} accounts")

    # Step 2: Build committees, rank decision makers, detect patterns
    safe_print("  Building buying committees & detecting patterns...")
    committees = {}
    rankings = {}
    patterns = {}
    spikes = {}
    momentums = {}
    for aid in account_ids:
        committees[aid] = await build_buying_committee(aid, db)
        rankings[aid] = await rank_decision_makers(aid, db)
        patterns[aid] = await detect_buying_pattern(aid, db)
        spikes[aid] = await detect_hiring_spike(aid, db, threshold=3)
        momentums[aid] = await detect_intent_momentum(aid, db, days=30)

    # -- Build lookup maps ---
    scored = sorted(results, key=lambda r: r["intent_score"], reverse=True)
    id_to_prospect = {}
    for i, p in enumerate(PROSPECTS):
        id_to_prospect[account_ids[i]] = p

    # =========================================================================
    #                         DASHBOARD OUTPUT
    # =========================================================================
    safe_print("\n")
    safe_print("=" * 90)
    safe_print("    UNO PLATFORM -- PROSPECT PIPELINE DASHBOARD")
    safe_print("    Product: Uno Platform + Studio Pro ($39/mo per seat)")
    safe_print("    Generated: " + datetime.now().strftime("%Y-%m-%d %H:%M"))
    safe_print("=" * 90)

    # -- SECTION 1: RANKED ACCOUNTS -------------------------------------------
    safe_print("\n" + "=" * 90)
    safe_print("  SECTION 1: RANKED ACCOUNTS BY INTENT SCORE")
    safe_print("=" * 90)

    for rank, r in enumerate(scored, 1):
        aid = r["account_id"]
        prospect = id_to_prospect.get(aid, {})
        tier = r["tier"].upper()
        score = r["intent_score"]
        bar = "#" * int(score * 40)
        tier_icon = {"HOT": ">>>", "WARM": ">> ", "COLD": ">  "}.get(tier, "   ")
        mom = momentums.get(aid, {})
        direction = mom.get("direction", "stable")
        mom_arrow = {"accelerating": " ^", "decelerating": " v", "stable": " ="}.get(direction, "")

        safe_print(f"\n  {tier_icon} #{rank:<2}  {prospect.get('name', '?')}")
        safe_print(f"        Score: {score:.3f} [{tier}]{mom_arrow}  {bar}")
        safe_print(f"        Industry: {prospect.get('industry', 'N/A')}  |  Size: {prospect.get('size', 'N/A')}")
        safe_print(f"        Pain: {prospect.get('pain', 'N/A')}")
        safe_print(f"        Signals: {r.get('contacts_scored', '?')} contacts scored  |  Momentum: {direction}")

    # -- SECTION 2: BUYING COMMITTEE & DECISION MAKERS -------------------------
    safe_print("\n" + "=" * 90)
    safe_print("  SECTION 2: BUYING COMMITTEES & DECISION MAKERS")
    safe_print("=" * 90)

    for r in scored:
        aid = r["account_id"]
        prospect = id_to_prospect.get(aid, {})
        ranked = rankings.get(aid, [])
        committee = committees.get(aid, {})
        nodes = committee.get("nodes", [])
        edges = committee.get("edges", [])
        tier = r["tier"].upper()

        safe_print(f"\n  --- {prospect.get('name', '?')} [{tier}] ---")
        safe_print(f"  Committee: {len(nodes)} members, {len(edges)} relationships")

        # Build a name lookup from nodes
        node_names = {}
        for n in nodes:
            node_names[n["person_id"]] = n["name"]

        # Show ranked members
        for dm in ranked:
            level = dm.get("authority_level", "?")
            markers = ""
            if dm.get("is_decision_maker"):
                markers += " [DECISION MAKER]"
            if level == "champion":
                markers += " [CHAMPION]"

            # Sanitize recommended_approach for Windows encoding
            approach = dm.get("recommended_approach", "")
            approach = approach.replace("\u2014", "--").replace("\u2013", "-")

            safe_print(f"    #{dm['rank']}  {dm['name']:<28} {dm.get('title', 'N/A'):<25} auth={dm['authority_score']:.2f}{markers}")
            safe_print(f"         Approach: {approach}")

        # Show key relationships
        if edges:
            safe_print(f"  Org relationships:")
            for e in edges[:6]:
                from_name = node_names.get(e["from_person_id"], e["from_person_id"][:8])
                to_name = node_names.get(e["to_person_id"], e["to_person_id"][:8])
                rel = e["edge_type"]
                safe_print(f"    {from_name} --[{rel}]--> {to_name}")

    # -- SECTION 3: BUYING PATTERNS & SIGNALS ----------------------------------
    safe_print("\n" + "=" * 90)
    safe_print("  SECTION 3: DETECTED BUYING PATTERNS & HIRING SPIKES")
    safe_print("=" * 90)

    any_pattern = False
    for r in scored:
        aid = r["account_id"]
        prospect = id_to_prospect.get(aid, {})
        pats = patterns.get(aid, [])
        spike = spikes.get(aid)
        mom = momentums.get(aid, {})

        if pats or spike:
            any_pattern = True
            safe_print(f"\n  {prospect.get('name', '?')} [{r['tier'].upper()}]")

            for p in pats:
                sev = str(p.severity).upper()
                safe_print(f"    [{sev:^8}] {p.event_type}: {p.title}")
                if p.detail:
                    safe_print(f"              {p.detail}")

            if spike:
                safe_print(f"    [  HIGH  ] hiring_spike: {spike['count']} job postings in 30 days")
                if spike.get("titles"):
                    titles_str = ", ".join(spike["titles"][:5])
                    safe_print(f"              Roles: {titles_str}")

            safe_print(f"    Momentum: {mom.get('direction', '?')} "
                       f"(recent={mom.get('recent_count', 0)}, prior={mom.get('prior_count', 0)})")

    if not any_pattern:
        safe_print("\n  No patterns detected across accounts.")

    # -- SECTION 4: UNO PLATFORM OUTREACH STRATEGY ----------------------------
    safe_print("\n" + "=" * 90)
    safe_print("  SECTION 4: UNO PLATFORM -- OUTREACH STRATEGY PER ACCOUNT")
    safe_print("=" * 90)

    for r in scored:
        aid = r["account_id"]
        prospect = id_to_prospect.get(aid, {})
        pain = prospect.get("pain", "")
        outreach = get_outreach(pain)
        tier = r["tier"].upper()
        ranked = rankings.get(aid, [])

        # Find the top decision maker
        top_dm = ranked[0] if ranked else {}

        safe_print(f"\n  [{tier:^4}] {prospect.get('name', '?')}")
        safe_print(f"  Pain: {pain}")
        safe_print(f"  Strategy: {outreach['strategy']}")
        safe_print(f"  Email Subject: \"{outreach['subject_line']}\"")
        safe_print(f"  CTA: {outreach['cta']}")
        if top_dm:
            safe_print(f"  First Contact: {top_dm.get('name', '?')} ({top_dm.get('title', '?')})")

    # -- SECTION 5: 30-DAY PRIORITIZED ACTION PLAN ----------------------------
    safe_print("\n" + "=" * 90)
    safe_print("  SECTION 5: 30-DAY PRIORITIZED ACTION PLAN")
    safe_print("=" * 90)

    week1 = []  # HOT with active_evaluation
    week2 = []  # HOT with transformation/expansion
    week3 = []  # WARM accounts
    week4 = []  # COLD accounts + follow-ups

    for r in scored:
        aid = r["account_id"]
        prospect = id_to_prospect.get(aid, {})
        pats = patterns.get(aid, [])
        pat_types = [p.event_type for p in pats]
        tier = r["tier"].upper()
        ranked_list = rankings.get(aid, [])
        top_dm = ranked_list[0] if ranked_list else {}
        outreach = get_outreach(prospect.get("pain", ""))

        entry = {
            "name": prospect.get("name", "?"),
            "tier": tier,
            "score": r["intent_score"],
            "patterns": pat_types,
            "top_dm": top_dm,
            "outreach": outreach,
            "pain": prospect.get("pain", ""),
        }

        if tier == "HOT" and "active_evaluation" in pat_types:
            week1.append(entry)
        elif tier == "HOT":
            week2.append(entry)
        elif tier == "WARM":
            week3.append(entry)
        else:
            week4.append(entry)

    safe_print("\n  WEEK 1 (Days 1-7) -- IMMEDIATE: Active Evaluators")
    safe_print("  " + "-" * 60)
    if week1:
        for e in week1:
            dm_name = e["top_dm"].get("name", "?")
            dm_title = e["top_dm"].get("title", "?")
            safe_print(f"    [{e['tier']}] {e['name']} (score: {e['score']:.3f})")
            safe_print(f"      -> Email {dm_name} ({dm_title})")
            safe_print(f"         Subject: \"{e['outreach']['subject_line']}\"")
            safe_print(f"         CTA: {e['outreach']['cta']}")
            safe_print(f"         Why now: Actively evaluating solutions + {', '.join(e['patterns'])}")
    else:
        safe_print("    (none)")

    safe_print(f"\n  WEEK 2 (Days 8-14) -- HIGH PRIORITY: Transforming Accounts")
    safe_print("  " + "-" * 60)
    if week2:
        for e in week2:
            dm_name = e["top_dm"].get("name", "?")
            dm_title = e["top_dm"].get("title", "?")
            safe_print(f"    [{e['tier']}] {e['name']} (score: {e['score']:.3f})")
            safe_print(f"      -> Email {dm_name} ({dm_title})")
            safe_print(f"         Subject: \"{e['outreach']['subject_line']}\"")
            safe_print(f"         Patterns: {', '.join(e['patterns']) if e['patterns'] else 'strong signals'}")
    else:
        safe_print("    (none)")

    safe_print(f"\n  WEEK 3 (Days 15-21) -- NURTURE: Warm Accounts")
    safe_print("  " + "-" * 60)
    if week3:
        for e in week3:
            dm_name = e["top_dm"].get("name", "?")
            dm_title = e["top_dm"].get("title", "?")
            safe_print(f"    [{e['tier']}] {e['name']} (score: {e['score']:.3f})")
            safe_print(f"      -> Email {dm_name} ({dm_title})")
            safe_print(f"         Subject: \"{e['outreach']['subject_line']}\"")
            safe_print(f"         Action: Share case study + schedule intro call")
    else:
        safe_print("    (none)")

    safe_print(f"\n  WEEK 4 (Days 22-30) -- LONG-TERM: Cold Accounts + Follow-ups")
    safe_print("  " + "-" * 60)
    if week4:
        for e in week4:
            safe_print(f"    [{e['tier']}] {e['name']} (score: {e['score']:.3f})")
            safe_print(f"         Action: Add to drip campaign, monitor for new signals")
    else:
        safe_print("    (none -- all accounts are WARM or HOT!)")
    safe_print(f"    Follow-up: Re-engage Week 1 accounts that haven't responded")
    safe_print(f"    Follow-up: Send technical content to Week 2 champions")

    # -- SUMMARY STATS --------------------------------------------------------
    hot = sum(1 for r in scored if r["tier"] == "hot")
    warm = sum(1 for r in scored if r["tier"] == "warm")
    cold = sum(1 for r in scored if r["tier"] == "cold")
    total_contacts = sum(len(p["contacts"]) for p in PROSPECTS)
    total_signals = sum(len(p["signals"]) for p in PROSPECTS)
    total_patterns = sum(len(patterns.get(aid, [])) for aid in account_ids)
    total_spikes = sum(1 for aid in account_ids if spikes.get(aid))

    safe_print(f"\n{'=' * 90}")
    safe_print(f"  PIPELINE SUMMARY")
    safe_print(f"  {'=' * 50}")
    safe_print(f"  Accounts:   {len(scored):>3}   (HOT: {hot}  |  WARM: {warm}  |  COLD: {cold})")
    safe_print(f"  Contacts:   {total_contacts:>3}   (decision makers identified per account)")
    safe_print(f"  Signals:    {total_signals:>3}   (buying signals seeded)")
    safe_print(f"  Patterns:   {total_patterns:>3}   (expansion + transformation + active eval)")
    safe_print(f"  Spikes:     {total_spikes:>3}   (hiring spike detections)")
    safe_print(f"  {'=' * 50}")
    safe_print(f"  Product: Uno Platform + Studio Pro @ $39/mo per seat")
    safe_print(f"  Target: .NET/C#/XAML teams migrating WPF, WinForms, Xamarin")
    safe_print(f"  Top Prospect: {scored[0].get('account_id', '?')[:8]}... "
               f"({id_to_prospect.get(scored[0]['account_id'], {}).get('name', '?')})")
    safe_print(f"{'=' * 90}")


# -- Main ---------------------------------------------------------------------

async def main():
    safe_print("=" * 90)
    safe_print("    Uno Platform -- Prospect Pipeline Builder")
    safe_print("    Selling: Uno Platform + Studio Pro ($39/mo per seat)")
    safe_print("=" * 90)

    # Clean up any previous run
    if os.path.exists("uno_pipeline.db"):
        os.remove("uno_pipeline.db")

    safe_print("\n  [1/4] Initializing database...")
    await create_tables()

    async with SessionLocal() as db:
        safe_print("  [2/4] Seeding prospect data...")
        account_ids = await seed_all(db)
        safe_print("  [3/4] Running intent intelligence pipeline...")
        await run_pipeline(db, account_ids)

    safe_print("\n  [4/4] Cleaning up...")
    await engine.dispose()
    try:
        if os.path.exists("uno_pipeline.db"):
            os.remove("uno_pipeline.db")
    except OSError:
        pass

    safe_print("\n  Done. Pipeline complete.")


if __name__ == "__main__":
    asyncio.run(main())
