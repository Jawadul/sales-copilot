"""
Uno Platform -- Full Sales Pipeline + Visual Dashboard
Seeds 20 prospects, runs intent pipeline, generates emails, battle cards,
ROI estimates, and outputs a visual HTML dashboard.

Usage: python uno_pipeline_full.py
Opens: uno_dashboard.html in your default browser
"""
import asyncio
import json
import math
import os
import sys
import uuid
import random
import webbrowser
from datetime import datetime, timedelta, timezone
from html import escape

# -- Patch settings before any app imports ------------------------------------
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///uno_pipeline_full.db"
os.environ["DATABASE_URL_SYNC"] = "sqlite:///uno_pipeline_full.db"
os.environ["OPENAI_API_KEY"] = "test"
os.environ["ANTHROPIC_API_KEY"] = "test"

from sqlalchemy import JSON, String as SAString, Text
from sqlalchemy.types import TypeDecorator
import sqlalchemy.dialects.postgresql as pg_dialects

pg_dialects.JSONB = JSON  # type: ignore
pg_dialects.ARRAY = lambda *a, **kw: JSON()  # type: ignore

class FakeUUID(TypeDecorator):
    impl = SAString(36)
    cache_ok = True
    def __init__(self, *a, **kw):
        super().__init__()
    def process_bind_param(self, value, dialect):
        return str(value) if value is not None else value
    def process_result_value(self, value, dialect):
        return value
pg_dialects.UUID = FakeUUID  # type: ignore

import pgvector.sqlalchemy as pgv
class FakeVector(TypeDecorator):
    impl = Text
    cache_ok = True
    def __init__(self, *a, **kw):
        super().__init__()
pgv.Vector = FakeVector  # type: ignore

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from app.models.base import Base
from app.models.account import Account, Person
from app.models.signal import Signal, SignalType

DATABASE_URL = "sqlite+aiosqlite:///uno_pipeline_full.db"
engine = create_async_engine(DATABASE_URL, echo=False)
SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
uid = uuid.uuid4

def sp(text):
    try:
        print(text)
    except UnicodeEncodeError:
        print(text.encode("ascii", errors="replace").decode("ascii"))


def make_linkedin_url(name: str, company_domain: str) -> str:
    """Generate a realistic LinkedIn profile URL from a name."""
    slug = name.lower().replace("dr. ", "").replace("col. ", "").replace(" ", "-").replace("'", "")
    suffix = abs(hash(name + company_domain)) % 900 + 100
    return f"https://www.linkedin.com/in/{slug}-{suffix}"


def build_contact_lookup(prospect: dict) -> dict:
    """Build name -> {email, linkedin} lookup from prospect contacts.
    Supports both 3-tuple (name, title, email) and 4-tuple (name, title, email, linkedin).
    """
    domain = prospect.get("domain", "example.com")
    lookup = {}
    for contact in prospect.get("contacts", []):
        if len(contact) == 4:
            name, title, email, linkedin = contact
        else:
            name, title, email = contact
            linkedin = make_linkedin_url(name, domain)
        lookup[name] = {
            "email": email,
            "linkedin": linkedin,
        }
    return lookup


# =============================================================================
#  PROSPECT DATA (20 companies)
# =============================================================================

from real_prospects import REAL_PROSPECTS
PROSPECTS = REAL_PROSPECTS

FAKE_PROSPECTS = [
    # --- HOT tier targets (very recent signals, many signals) ---
    {
        "name": "AutoDrive Systems", "domain": "autodrivesys.com",
        "industry": "Automotive", "size": "200-500", "dev_team": 35,
        "pain": "Xamarin dealer management app hitting EOL, needs migration path",
        "competitor_eval": ["MAUI", "Flutter"],
        "contacts": [
            ("Jennifer Walsh", "CTO", "jennifer.walsh@autodrivesys.com"),
            ("Miguel Santos", "VP Engineering", "miguel.santos@autodrivesys.com"),
            ("Rachel Kim", ".NET Architect", "rachel.kim@autodrivesys.com"),
            ("Tyler Bennett", "Senior Xamarin Developer", "tyler.bennett@autodrivesys.com"),
            ("Nicole Adams", "Product Manager", "nicole.adams@autodrivesys.com"),
        ],
        "signals": [
            (SignalType.buying_intent, "RFP: Xamarin Migration Framework", 1),
            (SignalType.tech_stack_change, "Xamarin EOL Migration Planning", 2),
            (SignalType.hiring, "Hiring: .NET MAUI/Uno Platform Developer", 3),
            (SignalType.hiring, "Hiring: Cross-Platform Mobile Developer", 4),
            (SignalType.buying_intent, "POC: Uno Platform for Dealer App", 5),
            (SignalType.hiring, "Hiring: Mobile QA Engineer", 6),
            (SignalType.tech_stack_change, ".NET MAUI vs Uno Platform Evaluation", 8),
            (SignalType.funding, "AutoDrive raises $30M Series B", 12),
            (SignalType.leadership_change, "New CTO hired from Tesla", 15),
        ],
    },
    {
        "name": "PrimeVault Banking", "domain": "primevault.com",
        "industry": "Fintech", "size": "200-500", "dev_team": 40,
        "pain": "Desktop trading app needs WebAssembly version for browser access",
        "competitor_eval": ["Blazor", "Avalonia"],
        "contacts": [
            ("Alexander Reed", "CTO", "alexander.reed@primevault.com"),
            ("Catherine Liu", "VP Engineering", "catherine.liu@primevault.com"),
            ("Ryan O'Connor", ".NET Architect", "ryan.oconnor@primevault.com"),
            ("Emily Chang", "Senior .NET Developer", "emily.chang@primevault.com"),
            ("Mark Sullivan", "Head of Product", "mark.sullivan@primevault.com"),
        ],
        "signals": [
            (SignalType.tech_stack_change, "WebAssembly Adoption for Trading Platform", 1),
            (SignalType.hiring, "Hiring: WebAssembly/.NET Developer", 2),
            (SignalType.hiring, "Hiring: .NET Performance Engineer", 4),
            (SignalType.buying_intent, "POC: Uno Platform WASM for Financial Dashboards", 5),
            (SignalType.buying_intent, "Vendor selection: Desktop-to-WASM framework", 7),
            (SignalType.hiring, "Hiring: Front-End .NET Engineer", 8),
            (SignalType.funding, "PrimeVault raises $45M Series C", 10),
            (SignalType.tech_stack_change, "SignalR to gRPC-Web migration", 14),
            (SignalType.leadership_change, "New Head of Product from Robinhood", 16),
        ],
    },
    {
        "name": "Meridian Financial Group", "domain": "meridianfg.com",
        "industry": "Financial Services", "size": "500-1000", "dev_team": 60,
        "pain": "WPF desktop trading platform needs web/mobile expansion",
        "competitor_eval": ["Blazor", "MAUI"],
        "contacts": [
            ("Marcus Chen", "CTO", "marcus.chen@meridianfg.com"),
            ("Priya Sharma", "VP Engineering", "priya.sharma@meridianfg.com"),
            ("David Kowalski", ".NET Architect", "david.kowalski@meridianfg.com"),
            ("Sarah Lin", "Senior .NET Developer", "sarah.lin@meridianfg.com"),
            ("James Mitchell", "IT Director", "james.mitchell@meridianfg.com"),
        ],
        "signals": [
            (SignalType.buying_intent, "RFP: Cross-Platform UI Framework", 2),
            (SignalType.hiring, "Hiring: .NET Developer -- Cross-Platform", 4),
            (SignalType.hiring, "Hiring: WPF to Web Migration Engineer", 6),
            (SignalType.tech_stack_change, "Evaluating WebAssembly for Trading UI", 8),
            (SignalType.buying_intent, "POC Request: Desktop-to-Web Migration", 10),
            (SignalType.funding, "Meridian closes $75M Series D", 18),
            (SignalType.tech_stack_change, "Azure DevOps to GitHub Actions migration", 25),
        ],
    },
    {
        "name": "TransGlobal Logistics", "domain": "transgloballog.com",
        "industry": "Transportation", "size": "1000-5000", "dev_team": 80,
        "pain": ".NET fleet management system needs cross-platform driver apps",
        "competitor_eval": ["MAUI", "Flutter"],
        "contacts": [
            ("William Turner", "CTO", "william.turner@transgloballog.com"),
            ("Maria Gonzalez", "VP Engineering", "maria.gonzalez@transgloballog.com"),
            ("Brian Patel", ".NET Architect", "brian.patel@transgloballog.com"),
            ("Karen Wu", "IT Director", "karen.wu@transgloballog.com"),
            ("Steve Robinson", "Senior .NET Developer", "steve.robinson@transgloballog.com"),
        ],
        "signals": [
            (SignalType.hiring, "Hiring: .NET Developer -- Mobile & IoT", 3),
            (SignalType.tech_stack_change, "Fleet Management Cloud Migration", 5),
            (SignalType.buying_intent, "Vendor Selection: Cross-Platform Fleet App", 7),
            (SignalType.hiring, "Hiring: Xamarin Developer for Driver App", 10),
            (SignalType.tech_stack_change, "Azure migration for .NET workloads", 14),
            (SignalType.leadership_change, "New CTO from FedEx joins TransGlobal", 18),
            (SignalType.funding, "TransGlobal secures $120M growth equity", 22),
        ],
    },
    {
        "name": "NorthStar Insurance", "domain": "northstarins.com",
        "industry": "Insurance", "size": "1000-5000", "dev_team": 55,
        "pain": "Legacy WinForms policy management needs mobile agent app",
        "competitor_eval": ["MAUI", "Avalonia"],
        "contacts": [
            ("Robert Hayes", "CTO", "robert.hayes@northstarins.com"),
            ("Amanda Foster", "VP Engineering", "amanda.foster@northstarins.com"),
            ("Kevin Park", "Senior .NET Developer", "kevin.park@northstarins.com"),
            ("Lisa Rodriguez", ".NET Team Lead", "lisa.rodriguez@northstarins.com"),
        ],
        "signals": [
            (SignalType.tech_stack_change, "WinForms to Modern UI Migration Study", 5),
            (SignalType.hiring, "Hiring: Xamarin/MAUI Developer", 8),
            (SignalType.buying_intent, "Vendor evaluation: Cross-platform .NET", 10),
            (SignalType.hiring, "Hiring: .NET Modernization Architect", 12),
            (SignalType.leadership_change, "New VP Eng joins from Allstate", 16),
            (SignalType.tech_stack_change, ".NET 8 upgrade initiative", 22),
        ],
    },
    # --- WARM tier targets ---
    {
        "name": "RetailEdge Commerce", "domain": "retailedge.com",
        "industry": "Retail", "size": "200-500", "dev_team": 25,
        "pain": "Xamarin POS app reaching EOL, needs cross-platform replacement",
        "competitor_eval": ["MAUI", "Flutter"],
        "contacts": [
            ("Ashley Morgan", "CTO", "ashley.morgan@retailedge.com"),
            ("Derek Simmons", "VP Engineering", "derek.simmons@retailedge.com"),
            ("Vanessa Cruz", ".NET Team Lead", "vanessa.cruz@retailedge.com"),
            ("Jason Lee", "Senior Xamarin Developer", "jason.lee@retailedge.com"),
        ],
        "signals": [
            (SignalType.tech_stack_change, "Xamarin.Forms EOL Migration Planning", 3),
            (SignalType.buying_intent, "Vendor selection: Xamarin replacement", 6),
            (SignalType.hiring, "Hiring: .NET MAUI/Cross-Platform Dev", 9),
            (SignalType.tech_stack_change, "Unified POS Architecture -- Single Codebase", 12),
            (SignalType.buying_intent, "POC: Uno Platform for Retail POS", 15),
            (SignalType.hiring, "Hiring: Mobile DevOps Engineer", 20),
        ],
    },
    {
        "name": "HealthBridge Medical", "domain": "healthbridge.com",
        "industry": "Healthcare", "size": "500-1000", "dev_team": 45,
        "pain": "WPF clinical dashboard needs web access with HIPAA compliance",
        "competitor_eval": ["Blazor"],
        "contacts": [
            ("Dr. Patricia Nguyen", "CTO", "patricia.nguyen@healthbridge.com"),
            ("Andrew Blake", "VP Engineering", "andrew.blake@healthbridge.com"),
            ("Jessica Martinez", ".NET Architect", "jessica.martinez@healthbridge.com"),
            ("Tom Henderson", "Senior .NET Developer", "tom.henderson@healthbridge.com"),
        ],
        "signals": [
            (SignalType.buying_intent, "RFP: HIPAA-Compliant Cross-Platform Framework", 4),
            (SignalType.hiring, "Hiring: .NET Developer -- Healthcare", 8),
            (SignalType.tech_stack_change, "WPF Clinical Dashboard Web Modernization", 12),
            (SignalType.buying_intent, "Vendor eval: Web frameworks for medical apps", 16),
            (SignalType.tech_stack_change, "FHIR API Integration Initiative", 22),
            (SignalType.hiring, "Hiring: Security-Focused .NET Engineer", 28),
        ],
    },
    {
        "name": "EnergyFlow Analytics", "domain": "energyflow.io",
        "industry": "Energy", "size": "100-200", "dev_team": 18,
        "pain": "WPF analytics dashboard needs mobile and web for field engineers",
        "competitor_eval": ["Blazor", "Avalonia"],
        "contacts": [
            ("Olivia Stewart", "CTO", "olivia.stewart@energyflow.io"),
            ("Thomas Garcia", "VP Engineering", "thomas.garcia@energyflow.io"),
            ("Hannah Wright", ".NET Architect", "hannah.wright@energyflow.io"),
            ("Lucas Johnson", "Senior .NET Developer", "lucas.johnson@energyflow.io"),
            ("Sophia Davis", "Product Manager", "sophia.davis@energyflow.io"),
        ],
        "signals": [
            (SignalType.hiring, "Hiring: .NET Developer -- Data Viz", 6),
            (SignalType.buying_intent, "Vendor eval: .NET charting + cross-platform", 10),
            (SignalType.tech_stack_change, "WPF Dashboard Web Modernization", 15),
            (SignalType.tech_stack_change, "Progressive Web App for Field Access", 22),
            (SignalType.funding, "EnergyFlow raises $18M Series A", 30),
            (SignalType.hiring, "Hiring: UX Designer -- Cross-Platform", 35),
        ],
    },
    {
        "name": "ClearView Wealth", "domain": "clearviewwealth.com",
        "industry": "Wealth Management", "size": "100-200", "dev_team": 20,
        "pain": "WPF portfolio dashboard needs iPad app for advisors",
        "competitor_eval": ["MAUI"],
        "contacts": [
            ("Gregory Foster", "CTO", "gregory.foster@clearviewwealth.com"),
            ("Diana Chang", "VP Engineering", "diana.chang@clearviewwealth.com"),
            ("Neil Kapoor", "Senior .NET Developer", "neil.kapoor@clearviewwealth.com"),
        ],
        "signals": [
            (SignalType.buying_intent, "Vendor eval: iPad app framework for .NET", 5),
            (SignalType.tech_stack_change, "WPF to cross-platform migration study", 10),
            (SignalType.hiring, "Hiring: .NET Mobile Developer", 14),
            (SignalType.buying_intent, "RFP: Cross-platform advisor tools", 20),
            (SignalType.tech_stack_change, "Cloud migration for .NET services", 28),
        ],
    },
    {
        "name": "MediTrack Systems", "domain": "meditracksys.com",
        "industry": "Healthcare IT", "size": "200-500", "dev_team": 30,
        "pain": "WinForms patient tracking app needs tablet version for nurses",
        "competitor_eval": ["MAUI", "Blazor"],
        "contacts": [
            ("Sandra Wells", "CTO", "sandra.wells@meditracksys.com"),
            ("Roger Kim", "VP Engineering", "roger.kim@meditracksys.com"),
            ("Laura Chen", ".NET Architect", "laura.chen@meditracksys.com"),
            ("Peter Novak", "Senior .NET Developer", "peter.novak@meditracksys.com"),
        ],
        "signals": [
            (SignalType.tech_stack_change, "WinForms modernization initiative", 4),
            (SignalType.hiring, "Hiring: .NET Cross-Platform Developer", 8),
            (SignalType.buying_intent, "Vendor eval: Tablet UI framework for .NET", 12),
            (SignalType.tech_stack_change, "HIPAA compliance for mobile apps", 18),
            (SignalType.hiring, "Hiring: Mobile App Developer -- Healthcare", 24),
        ],
    },
    # --- COLD / Long-term targets ---
    {
        "name": "GovTech Solutions", "domain": "govtechsol.com",
        "industry": "Government", "size": "500-1000", "dev_team": 50,
        "pain": ".NET internal tools need Linux and web for FedRAMP",
        "competitor_eval": ["Avalonia", "Blazor"],
        "contacts": [
            ("Richard Hoffman", "IT Director", "richard.hoffman@govtechsol.com"),
            ("Diana Price", "CTO", "diana.price@govtechsol.com"),
            ("Nathan Young", ".NET Architect", "nathan.young@govtechsol.com"),
            ("Michelle Carter", "Senior .NET Developer", "michelle.carter@govtechsol.com"),
        ],
        "signals": [
            (SignalType.buying_intent, "RFP: Cross-Platform Framework for Gov Apps", 8),
            (SignalType.tech_stack_change, "Linux Deployment Mandate for .NET", 14),
            (SignalType.hiring, "Hiring: .NET Developer -- Linux", 20),
            (SignalType.tech_stack_change, "FedRAMP Compliance for Web Apps", 30),
            (SignalType.buying_intent, "Vendor eval: .NET UI with Linux support", 40),
        ],
    },
    {
        "name": "BuildForce Construction", "domain": "buildforce.io",
        "industry": "Construction SaaS", "size": "100-200", "dev_team": 12,
        "pain": "WPF project management tool needs web version for field workers",
        "competitor_eval": ["Blazor"],
        "contacts": [
            ("Daniel Cooper", "CTO", "daniel.cooper@buildforce.io"),
            ("Samantha Brooks", ".NET Architect", "samantha.brooks@buildforce.io"),
            ("Chris O'Brien", "Senior .NET Developer", "chris.obrien@buildforce.io"),
        ],
        "signals": [
            (SignalType.hiring, "Hiring: Full-Stack .NET Developer", 15),
            (SignalType.tech_stack_change, "Blazor WASM Investigation", 25),
            (SignalType.buying_intent, "Web version of WPF tool -- vendor research", 35),
            (SignalType.tech_stack_change, "PWA Requirements for Construction Sites", 50),
        ],
    },
    {
        "name": "AeroVista Defense", "domain": "aerovista.com",
        "industry": "Defense & Aerospace", "size": "1000-5000", "dev_team": 90,
        "pain": "WPF mission planning tools need web + Linux for cross-agency use",
        "competitor_eval": ["Avalonia", "Blazor"],
        "contacts": [
            ("Col. James Barrett", "CTO", "james.barrett@aerovista.com"),
            ("Susan Park", "VP Engineering", "susan.park@aerovista.com"),
            ("Michael Torres", ".NET Architect", "michael.torres@aerovista.com"),
            ("Angela Cooper", "Security Lead", "angela.cooper@aerovista.com"),
            ("David Hernandez", "Senior .NET Developer", "david.hernandez@aerovista.com"),
        ],
        "signals": [
            (SignalType.buying_intent, "RFP: Cross-platform framework for defense apps", 3),
            (SignalType.tech_stack_change, "IL2 compliance for web deployment", 6),
            (SignalType.hiring, "Hiring: .NET Developer -- Security Clearance", 9),
            (SignalType.hiring, "Hiring: Cross-Platform UI Engineer", 12),
            (SignalType.tech_stack_change, "Linux-first deployment mandate", 15),
            (SignalType.buying_intent, "Vendor eval: .NET frameworks with FIPS 140-2", 18),
            (SignalType.leadership_change, "New VP Eng from Lockheed Martin", 20),
        ],
    },
    {
        "name": "TelcoStream Networks", "domain": "telcostream.com",
        "industry": "Telecommunications", "size": "500-1000", "dev_team": 45,
        "pain": "WPF network monitoring dashboard needs web + mobile",
        "competitor_eval": ["Blazor", "MAUI"],
        "contacts": [
            ("Kevin O'Malley", "CTO", "kevin.omalley@telcostream.com"),
            ("Rachel Green", "VP Engineering", "rachel.green@telcostream.com"),
            ("Sam Patel", ".NET Architect", "sam.patel@telcostream.com"),
            ("Lisa Wong", "Senior .NET Developer", "lisa.wong@telcostream.com"),
        ],
        "signals": [
            (SignalType.tech_stack_change, "NOC Dashboard Web Modernization", 3),
            (SignalType.hiring, "Hiring: .NET Developer -- Real-Time Systems", 6),
            (SignalType.buying_intent, "Vendor eval: Real-time cross-platform UI", 9),
            (SignalType.tech_stack_change, "WebSocket to SignalR migration", 14),
            (SignalType.hiring, "Hiring: Full-Stack .NET Engineer", 18),
            (SignalType.buying_intent, "POC: Cross-platform NOC dashboard", 22),
        ],
    },
    {
        "name": "FieldForce Energy", "domain": "fieldforce.energy",
        "industry": "Oil & Gas", "size": "500-1000", "dev_team": 35,
        "pain": "WPF SCADA dashboards need tablet app for field inspectors",
        "competitor_eval": ["MAUI"],
        "contacts": [
            ("Robert Chen", "CTO", "robert.chen@fieldforce.energy"),
            ("Maria Santos", "VP Engineering", "maria.santos@fieldforce.energy"),
            ("James Taylor", ".NET Architect", "james.taylor@fieldforce.energy"),
            ("Anna Kowalski", "Senior .NET Developer", "anna.kowalski@fieldforce.energy"),
        ],
        "signals": [
            (SignalType.tech_stack_change, "WPF SCADA to modern UI migration", 5),
            (SignalType.hiring, "Hiring: .NET Developer -- Industrial IoT", 10),
            (SignalType.buying_intent, "Vendor eval: Tablet UI for field inspection", 15),
            (SignalType.tech_stack_change, "Offline-first mobile architecture study", 22),
            (SignalType.funding, "FieldForce secures $55M growth round", 28),
        ],
    },
    {
        "name": "CloudBridge SaaS", "domain": "cloudbridge.io",
        "industry": "B2B SaaS", "size": "100-200", "dev_team": 22,
        "pain": "Xamarin mobile app EOL, need unified web + mobile platform",
        "competitor_eval": ["Flutter", "MAUI"],
        "contacts": [
            ("Emily Watson", "CTO", "emily.watson@cloudbridge.io"),
            ("Jason Park", "VP Product", "jason.park@cloudbridge.io"),
            ("Amy Liu", ".NET Team Lead", "amy.liu@cloudbridge.io"),
        ],
        "signals": [
            (SignalType.tech_stack_change, "Xamarin EOL impact assessment", 2),
            (SignalType.hiring, "Hiring: Cross-Platform Developer", 5),
            (SignalType.buying_intent, "Vendor eval: Xamarin replacement", 8),
            (SignalType.hiring, "Hiring: .NET MAUI Developer", 12),
            (SignalType.tech_stack_change, "Unified mobile + web architecture", 16),
            (SignalType.buying_intent, "POC: Uno Platform for SaaS app", 20),
        ],
    },
    {
        "name": "QuantEdge Capital", "domain": "quantedge.com",
        "industry": "Hedge Fund", "size": "50-100", "dev_team": 15,
        "pain": "WPF quant trading dashboard needs WebAssembly for remote traders",
        "competitor_eval": ["Blazor"],
        "contacts": [
            ("Dr. Alan Frost", "CTO", "alan.frost@quantedge.com"),
            ("Megan Zhao", "Head of Engineering", "megan.zhao@quantedge.com"),
            ("Chris Walsh", "Senior .NET Developer", "chris.walsh@quantedge.com"),
        ],
        "signals": [
            (SignalType.tech_stack_change, "WebAssembly evaluation for trading UI", 3),
            (SignalType.buying_intent, "Vendor eval: WASM framework for fintech", 7),
            (SignalType.hiring, "Hiring: .NET/WASM Developer", 12),
            (SignalType.tech_stack_change, "Real-time data grid performance study", 18),
        ],
    },
    {
        "name": "SmartCity Municipal", "domain": "smartcitymuni.gov",
        "industry": "Government/Municipal", "size": "200-500", "dev_team": 25,
        "pain": "WinForms utility management needs web portal for citizens",
        "competitor_eval": ["Blazor", "Avalonia"],
        "contacts": [
            ("Patricia Gomez", "IT Director", "patricia.gomez@smartcitymuni.gov"),
            ("John Baker", "CTO", "john.baker@smartcitymuni.gov"),
            ("Susan Lee", ".NET Architect", "susan.lee@smartcitymuni.gov"),
            ("Robert Martinez", "Senior .NET Developer", "robert.martinez@smartcitymuni.gov"),
        ],
        "signals": [
            (SignalType.tech_stack_change, "WinForms to web portal migration study", 8),
            (SignalType.buying_intent, "RFP: Cross-platform framework for municipal apps", 14),
            (SignalType.hiring, "Hiring: .NET Web Developer", 22),
            (SignalType.tech_stack_change, "Accessibility compliance for web apps", 30),
            (SignalType.buying_intent, "Vendor eval: .NET frameworks with WCAG support", 38),
        ],
    },
    {
        "name": "PharmaCorp Global", "domain": "pharmacorpglobal.com",
        "industry": "Pharmaceutical", "size": "5000+", "dev_team": 120,
        "pain": "WPF lab management suite needs web + tablet for researchers",
        "competitor_eval": ["Blazor", "MAUI"],
        "contacts": [
            ("Dr. Sarah Mitchell", "CTO", "sarah.mitchell@pharmacorpglobal.com"),
            ("David Chen", "VP Engineering", "david.chen@pharmacorpglobal.com"),
            ("Karen Hughes", "IT Director", "karen.hughes@pharmacorpglobal.com"),
            ("James Patel", ".NET Architect", "james.patel@pharmacorpglobal.com"),
            ("Lisa Kim", "Senior .NET Developer", "lisa.kim@pharmacorpglobal.com"),
        ],
        "signals": [
            (SignalType.buying_intent, "RFP: Cross-platform lab management UI", 4),
            (SignalType.tech_stack_change, "WPF lab suite web modernization", 8),
            (SignalType.hiring, "Hiring: .NET Developer -- Life Sciences", 12),
            (SignalType.hiring, "Hiring: Cross-Platform UI Engineer", 16),
            (SignalType.tech_stack_change, "FDA 21 CFR Part 11 compliance for web", 20),
            (SignalType.buying_intent, "Vendor eval: Validated cross-platform UI", 24),
            (SignalType.leadership_change, "New VP Eng from Pfizer IT", 28),
        ],
    },
    {
        "name": "VaultSecure Fintech", "domain": "vaultsecure.io",
        "industry": "Fintech / Crypto", "size": "100-200", "dev_team": 28,
        "pain": "Xamarin mobile wallet app needs web + desktop unification",
        "competitor_eval": ["Flutter", "MAUI"],
        "contacts": [
            ("Alex Rivera", "CTO", "alex.rivera@vaultsecure.io"),
            ("Jenny Lin", "VP Engineering", "jenny.lin@vaultsecure.io"),
            ("Omar Hassan", ".NET Architect", "omar.hassan@vaultsecure.io"),
            ("Natalie Brooks", "Senior .NET Developer", "natalie.brooks@vaultsecure.io"),
        ],
        "signals": [
            (SignalType.tech_stack_change, "Xamarin to modern framework migration", 2),
            (SignalType.hiring, "Hiring: Cross-Platform .NET Developer", 5),
            (SignalType.hiring, "Hiring: Mobile Security Engineer", 8),
            (SignalType.buying_intent, "Vendor eval: Unified mobile + desktop framework", 11),
            (SignalType.tech_stack_change, "Secure enclave integration for mobile", 16),
            (SignalType.buying_intent, "POC: Uno Platform for fintech wallet", 20),
            (SignalType.funding, "VaultSecure raises $22M Series A", 25),
        ],
    },
]


# =============================================================================
#  COMPETITIVE BATTLE CARDS
# =============================================================================

BATTLE_CARDS = {
    "MAUI": {
        "name": ".NET MAUI",
        "verdict": "Uno Platform wins on platform reach and XAML maturity",
        "uno_wins": [
            "Web (WASM) + Linux support -- MAUI has neither",
            "Pixel-perfect UI via Skia rendering (no native control mapping issues)",
            "WinUI 3 / WPF XAML compatibility -- reuse existing XAML as-is",
            "Hot Reload works across ALL platforms including WASM",
            "Single rendering engine = consistent UI everywhere",
        ],
        "competitor_wins": [
            "Microsoft-backed (first-party support perception)",
            "Native platform controls (some prefer native look & feel)",
            "Slightly larger ecosystem of third-party libraries",
        ],
        "when_uno": "Team has existing WPF/XAML code, needs web + mobile + desktop from one codebase, or needs Linux/WASM",
        "when_competitor": "Team only needs iOS + Android + Windows and prefers native controls",
        "deal_killer": "MAUI has NO WebAssembly and NO Linux support",
    },
    "Avalonia": {
        "name": "Avalonia UI",
        "verdict": "Uno Platform wins on mobile + WASM + enterprise tooling",
        "uno_wins": [
            "Full mobile support (iOS, Android) -- Avalonia mobile is early-stage",
            "WebAssembly support for browser deployment",
            "WinUI 3 XAML dialect (vs Avalonia's custom XAML dialect)",
            "Studio Pro tooling ($39/mo) with Hot Reload + design-time data",
            "Larger enterprise customer base and case studies",
        ],
        "competitor_wins": [
            "Fully open-source (MIT license, no paid tier)",
            "Strong Linux desktop support (longer track record)",
            "Lighter weight for desktop-only scenarios",
        ],
        "when_uno": "Team needs mobile + web + desktop, wants WinUI XAML compatibility, or needs enterprise support",
        "when_competitor": "Desktop-only (Windows + Linux + macOS) with no mobile/web requirement, budget-constrained",
        "deal_killer": "Avalonia's mobile support is not production-ready",
    },
    "Flutter": {
        "name": "Flutter (Google)",
        "verdict": "Uno Platform wins for .NET/C# teams with existing investment",
        "uno_wins": [
            "C# + XAML (team's existing skills) vs Dart (new language to learn)",
            "Reuse existing .NET business logic and NuGet packages",
            "WPF/WinForms migration path (Flutter has none)",
            "Native Windows integration via WinUI 3",
            ".NET ecosystem (Entity Framework, SignalR, etc.)",
        ],
        "competitor_wins": [
            "Larger community and package ecosystem",
            "More mature mobile rendering engine",
            "Google-backed with strong mobile-first tooling",
            "Hot reload is best-in-class",
        ],
        "when_uno": "Team is .NET/C# skilled, has WPF/Xamarin code to migrate, or needs Windows desktop integration",
        "when_competitor": "Greenfield project, team is open to Dart, primary target is mobile",
        "deal_killer": "Flutter requires Dart -- .NET teams must retrain entirely",
    },
    "Blazor": {
        "name": "Blazor (Microsoft)",
        "verdict": "Uno Platform wins on native performance + mobile + desktop",
        "uno_wins": [
            "True native apps (iOS, Android, Windows, macOS, Linux) -- Blazor is web-only",
            "XAML for rich UI (vs HTML/CSS in Blazor)",
            "Native performance (AOT compiled) vs browser-based rendering",
            "Offline-first mobile apps with native APIs",
            "Desktop apps without Electron wrapper",
        ],
        "competitor_wins": [
            "Familiar web tech (HTML, CSS, JS interop)",
            "Server-side rendering option (Blazor Server)",
            "Easier for web developers to adopt",
            "Microsoft first-party with strong docs",
        ],
        "when_uno": "Team needs native mobile/desktop apps, performance-critical UI, or XAML-based design",
        "when_competitor": "Team is web-focused, only needs browser deployment, prefers HTML/CSS",
        "deal_killer": "Blazor Hybrid still wraps a WebView -- not truly native",
    },
}


# =============================================================================
#  OUTREACH TEMPLATES
# =============================================================================

OUTREACH_CONFIG = {
    "WPF": {
        "subject": "Bring your WPF app to web & mobile without a rewrite",
        "cta": "Free 30-min WPF-to-Web migration assessment",
        "pain_hook": "WPF modernization",
        "case_study": "How [Financial Services Co] shipped their WPF trading app to WASM in 8 weeks",
    },
    "WinForms": {
        "subject": "Modernize your WinForms apps -- keep your .NET investment",
        "cta": "WinForms modernization roadmap session",
        "pain_hook": "WinForms legacy modernization",
        "case_study": "How [Insurance Co] migrated WinForms to cross-platform in 12 weeks",
    },
    "Xamarin": {
        "subject": "Xamarin EOL is here -- your migration path is ready",
        "cta": "Free Xamarin-to-Uno migration assessment + POC",
        "pain_hook": "Xamarin EOL migration",
        "case_study": "How [Automotive Co] migrated Xamarin.Forms to Uno Platform in 6 weeks",
    },
    "WebAssembly": {
        "subject": "Ship your .NET desktop app to the browser via WebAssembly",
        "cta": "Live WASM demo with your app's data model",
        "pain_hook": "WebAssembly adoption",
        "case_study": "How [Fintech Co] delivered browser-based trading via Uno WASM",
    },
    "Linux": {
        "subject": ".NET apps on Linux + Web -- single codebase, FedRAMP ready",
        "cta": "Linux deployment proof-of-concept workshop",
        "pain_hook": "Linux/.NET deployment",
        "case_study": "How [Gov Agency] deployed .NET tools on Linux with Uno Platform",
    },
    "cross-platform": {
        "subject": "One C#/XAML codebase, every platform -- see how",
        "cta": "Uno Platform technical overview + Studio Pro trial",
        "pain_hook": "cross-platform .NET",
        "case_study": "How [Enterprise Co] consolidated 3 codebases into 1 with Uno Platform",
    },
}


def match_outreach(pain: str) -> dict:
    pain_l = pain.lower()
    for kw, cfg in OUTREACH_CONFIG.items():
        if kw.lower() in pain_l:
            return cfg
    return OUTREACH_CONFIG["cross-platform"]


def generate_emails(prospect: dict, top_dm: dict, outreach: dict, tier: str) -> list[dict]:
    """Generate 3-touch email sequence."""
    name = prospect["name"]
    dm_first = top_dm.get("name", "there").split()[0]
    pain = prospect["pain"]

    emails = [
        {
            "touch": 1,
            "day": 1,
            "type": "Cold Outreach",
            "subject": outreach["subject"],
            "body": (
                f"Hi {dm_first},\n\n"
                f"I noticed {name} is working on {outreach['pain_hook']}. "
                f"Many .NET teams in {prospect['industry']} face this exact challenge.\n\n"
                f"Uno Platform lets your team use their existing C#/XAML skills to ship to "
                f"Web, iOS, Android, macOS, Linux, and Windows from a single codebase -- "
                f"no rewrite required.\n\n"
                f"Would a {outreach['cta']} be helpful?\n\n"
                f"Best,\n[Your Name]"
            ),
        },
        {
            "touch": 2,
            "day": 4,
            "type": "Case Study Follow-up",
            "subject": f"Re: {outreach['subject']}",
            "body": (
                f"Hi {dm_first},\n\n"
                f"Following up on my note about {outreach['pain_hook']}. "
                f"Wanted to share a relevant case study:\n\n"
                f"  \"{outreach['case_study']}\"\n\n"
                f"The results: 60% faster time-to-market, single codebase across "
                f"all platforms, and the team kept their .NET skills.\n\n"
                f"Worth a 15-min chat to see if this applies to {name}?\n\n"
                f"Best,\n[Your Name]"
            ),
        },
        {
            "touch": 3,
            "day": 8,
            "type": "Direct Ask",
            "subject": f"Quick question about {name}'s {outreach['pain_hook']}",
            "body": (
                f"Hi {dm_first},\n\n"
                f"Last note on this -- I know {outreach['pain_hook']} is a big initiative. "
                f"I'd love to show you how Uno Platform + Studio Pro ($39/mo/seat) "
                f"can accelerate your timeline.\n\n"
                f"Are you available for a 20-min demo this week or next?\n\n"
                f"If the timing isn't right, no worries -- happy to reconnect when "
                f"you're further along in the evaluation.\n\n"
                f"Best,\n[Your Name]"
            ),
        },
    ]
    return emails


# =============================================================================
#  ROI CALCULATOR
# =============================================================================

def calculate_roi(prospect: dict) -> dict:
    """Calculate ROI estimates for Uno Platform adoption."""
    team_size = prospect.get("dev_team", 20)
    pain = prospect.get("pain", "").lower()

    # Estimate current state costs
    avg_dev_salary = 130000  # USD/year
    monthly_dev_cost = (avg_dev_salary / 12) * team_size

    # Estimate multi-platform overhead without Uno
    if "xamarin" in pain:
        codebases = 2.5  # iOS + Android + some shared
        migration_months = 3
    elif "wpf" in pain or "winforms" in pain:
        codebases = 3  # Desktop + Web + Mobile
        migration_months = 4
    elif "webassembly" in pain:
        codebases = 2  # Desktop + Web
        migration_months = 2
    else:
        codebases = 3
        migration_months = 4

    # Without Uno: maintain separate codebases
    annual_cost_without = monthly_dev_cost * 12 * (codebases / 2)  # extra effort ratio

    # With Uno: single codebase + Studio Pro licensing
    studio_pro_annual = 39 * 12 * team_size  # $39/mo per seat
    codebase_savings = 0.45  # 45% reduction in code to maintain
    annual_cost_with = (monthly_dev_cost * 12 * (1 - codebase_savings)) + studio_pro_annual

    annual_savings = annual_cost_without - annual_cost_with
    roi_percent = (annual_savings / annual_cost_with) * 100 if annual_cost_with > 0 else 0

    # Time-to-market improvement
    ttm_without = migration_months * codebases
    ttm_with = migration_months * 1.2  # slight overhead for learning curve
    ttm_savings_pct = ((ttm_without - ttm_with) / ttm_without) * 100

    return {
        "team_size": team_size,
        "annual_cost_without_uno": round(annual_cost_without),
        "annual_cost_with_uno": round(annual_cost_with),
        "studio_pro_annual": round(studio_pro_annual),
        "annual_savings": round(annual_savings),
        "roi_percent": round(roi_percent),
        "ttm_without_months": round(ttm_without, 1),
        "ttm_with_months": round(ttm_with, 1),
        "ttm_savings_pct": round(ttm_savings_pct),
        "codebases_eliminated": codebases - 1,
        "payback_months": round(studio_pro_annual / (annual_savings / 12)) if annual_savings > 0 else 99,
    }


# =============================================================================
#  DATABASE SEEDING
# =============================================================================

async def create_tables():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def seed_all(db: AsyncSession) -> list[str]:
    now = datetime.now(timezone.utc)
    account_ids = []
    for p in PROSPECTS:
        aid = uid()
        account_ids.append(str(aid))
        db.add(Account(id=aid, name=p["name"], domain=p["domain"],
                        industry=p["industry"], size=p["size"]))
        for contact in p["contacts"]:
            if len(contact) == 4:
                name, title, email, linkedin = contact
            else:
                name, title, email = contact
            db.add(Person(id=uid(), account_id=aid, name=name, email=email, title=title))
        for sig in p["signals"]:
            sig_type, title, days_ago = sig[0], sig[1], sig[2]
            db.add(Signal(id=uid(), account_id=aid, type=sig_type, title=title,
                          summary="", source="web",
                          relevance_score=round(random.uniform(0.65, 0.95), 2),
                          created_at=now - timedelta(days=days_ago)))
    await db.commit()
    return account_ids


# =============================================================================
#  PIPELINE + HTML GENERATION
# =============================================================================

async def run_pipeline(db: AsyncSession, account_ids: list[str]):
    from app.workflows.intent_refresh import refresh_all_intents
    from app.intent_engine.committee import build_buying_committee, rank_decision_makers
    from app.intent_engine.detector import detect_buying_pattern, detect_hiring_spike, detect_intent_momentum

    sp("  [3a] Scoring intents...")
    results = await refresh_all_intents(db)
    sp(f"       Scored {len(results)} accounts")

    sp("  [3b] Building committees & detecting patterns...")
    data = {}
    for i, aid in enumerate(account_ids):
        p = PROSPECTS[i]
        committee = await build_buying_committee(aid, db)
        ranked = await rank_decision_makers(aid, db)
        pats = await detect_buying_pattern(aid, db)
        spike = await detect_hiring_spike(aid, db, threshold=3)
        mom = await detect_intent_momentum(aid, db, days=30)
        outreach = match_outreach(p.get("pain", ""))
        roi = calculate_roi(p)
        top_dm = ranked[0] if ranked else {}
        emails = generate_emails(p, top_dm, outreach, "")
        comp_evals = p.get("competitor_eval", [])
        cards = [BATTLE_CARDS[c] for c in comp_evals if c in BATTLE_CARDS]

        data[aid] = {
            "prospect": p,
            "committee": committee,
            "rankings": ranked,
            "patterns": pats,
            "spike": spike,
            "momentum": mom,
            "outreach": outreach,
            "roi": roi,
            "emails": emails,
            "battle_cards": cards,
        }

    scored = sorted(results, key=lambda r: r["intent_score"], reverse=True)

    sp("  [3c] Generating HTML dashboard...")
    html = generate_html(scored, data, account_ids)

    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uno_dashboard.html")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    sp(f"       Dashboard written to: {out_path}")
    return out_path


def generate_html(scored: list[dict], data: dict, account_ids: list[str]) -> str:
    """Generate self-contained HTML dashboard."""
    hot = sum(1 for r in scored if r["tier"] == "hot")
    warm = sum(1 for r in scored if r["tier"] == "warm")
    cold = sum(1 for r in scored if r["tier"] == "cold")
    total_contacts = sum(len(data[r["account_id"]]["prospect"]["contacts"]) for r in scored)
    total_signals = sum(len(data[r["account_id"]]["prospect"]["signals"]) for r in scored)

    # Build account cards HTML
    account_cards = ""
    scores_json = []
    labels_json = []

    for rank, r in enumerate(scored, 1):
        aid = r["account_id"]
        d = data[aid]
        p = d["prospect"]
        tier = r["tier"]
        score = r["intent_score"]
        mom = d["momentum"]
        roi = d["roi"]
        outreach = d["outreach"]
        rankings = d["rankings"]
        patterns = d["patterns"]
        spike = d["spike"]
        emails = d["emails"]
        cards = d["battle_cards"]
        committee = d["committee"]

        scores_json.append(round(score, 3))
        labels_json.append(p["name"][:20])

        tier_color = {"hot": "#ef4444", "warm": "#f59e0b", "cold": "#6b7280"}[tier]
        tier_bg = {"hot": "#fef2f2", "warm": "#fffbeb", "cold": "#f9fafb"}[tier]
        mom_icon = {"accelerating": "&#9650;", "decelerating": "&#9660;", "stable": "&#9654;"}.get(mom.get("direction", "stable"), "&#9654;")
        mom_color = {"accelerating": "#22c55e", "decelerating": "#ef4444", "stable": "#6b7280"}.get(mom.get("direction", "stable"), "#6b7280")

        # Rankings HTML
        rankings_html = ""
        node_names = {n["person_id"]: n["name"] for n in committee.get("nodes", [])}
        contact_lookup = build_contact_lookup(p)
        for dm in rankings[:4]:
            approach = escape(str(dm.get("recommended_approach", "")).replace("\u2014", "--"))
            dm_badge = ' <span class="badge badge-dm">DM</span>' if dm.get("is_decision_maker") else ""
            champ_badge = ' <span class="badge badge-ch">CHAMPION</span>' if dm.get("authority_level") == "champion" else ""
            dm_name = dm.get('name', '')
            contact_info = contact_lookup.get(dm_name, {})
            linkedin_url = contact_info.get("linkedin", "#")
            email_addr = contact_info.get("email", "")
            contact_links = f'''<div class="dm-links">
              <a href="{linkedin_url}" target="_blank" class="link-linkedin" title="LinkedIn Profile">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="#0A66C2"><path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433a2.062 2.062 0 01-2.063-2.065 2.064 2.064 0 112.063 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z"/></svg>
                LinkedIn
              </a>
              <a href="mailto:{email_addr}" class="link-email" title="Send Email">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="#6b7280"><path d="M20 4H4c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V6c0-1.1-.9-2-2-2zm0 4l-8 5-8-5V6l8 5 8-5v2z"/></svg>
                {escape(email_addr)}
              </a>
            </div>'''
            rankings_html += f"""
            <div class="dm-row">
              <span class="dm-rank">#{dm['rank']}</span>
              <span class="dm-name">{escape(dm_name)}{dm_badge}{champ_badge}</span>
              <span class="dm-title">{escape(dm.get('title',''))}</span>
              <span class="dm-score">{dm['authority_score']:.2f}</span>
            </div>
            {contact_links}
            <div class="dm-approach">{approach}</div>
            """

        # Committee edges
        edges_html = ""
        for e in committee.get("edges", [])[:5]:
            fn = escape(node_names.get(e["from_person_id"], "?"))
            tn = escape(node_names.get(e["to_person_id"], "?"))
            edges_html += f'<div class="edge">{fn} <span class="edge-type">{e["edge_type"]}</span> {tn}</div>'

        # Patterns HTML
        patterns_html = ""
        for pat in patterns:
            sev = str(pat.severity).upper()
            sev_class = "sev-critical" if sev == "CRITICAL" else "sev-high"
            patterns_html += f'<div class="pattern {sev_class}"><span class="sev">{sev}</span> {escape(pat.event_type)}: {escape(pat.title)}</div>'
        if spike:
            patterns_html += f'<div class="pattern sev-high"><span class="sev">HIGH</span> hiring_spike: {spike["count"]} postings in 30 days</div>'
        if not patterns_html:
            patterns_html = '<div class="pattern" style="color:#9ca3af">No patterns detected yet</div>'

        # Emails HTML
        emails_html = ""
        for em in emails:
            emails_html += f"""
            <div class="email-card">
              <div class="email-header">
                <span class="email-touch">Touch {em['touch']}</span>
                <span class="email-day">Day {em['day']}</span>
                <span class="email-type">{escape(em['type'])}</span>
              </div>
              <div class="email-subject">Subject: {escape(em['subject'])}</div>
              <pre class="email-body">{escape(em['body'])}</pre>
            </div>
            """

        # Battle cards HTML
        battle_html = ""
        for card in cards:
            wins_html = "".join(f"<li>{escape(w)}</li>" for w in card["uno_wins"])
            comp_wins_html = "".join(f"<li>{escape(w)}</li>" for w in card["competitor_wins"])
            battle_html += f"""
            <div class="battle-card">
              <h4>Uno Platform vs {escape(card['name'])}</h4>
              <div class="verdict">{escape(card['verdict'])}</div>
              <div class="battle-cols">
                <div class="battle-col win">
                  <h5>Uno Platform Wins</h5>
                  <ul>{wins_html}</ul>
                </div>
                <div class="battle-col lose">
                  <h5>{escape(card['name'])} Wins</h5>
                  <ul>{comp_wins_html}</ul>
                </div>
              </div>
              <div class="battle-when"><strong>Use Uno when:</strong> {escape(card['when_uno'])}</div>
              <div class="battle-killer"><strong>Deal killer for {escape(card['name'])}:</strong> {escape(card['deal_killer'])}</div>
            </div>
            """

        # ROI HTML
        savings_formatted = f"${roi['annual_savings']:,}"
        cost_without = f"${roi['annual_cost_without_uno']:,}"
        cost_with = f"${roi['annual_cost_with_uno']:,}"
        studio_cost = f"${roi['studio_pro_annual']:,}"

        account_cards += f"""
        <div class="account-card" style="border-left: 5px solid {tier_color}; background: {tier_bg}">
          <div class="card-header">
            <div class="card-rank">#{rank}</div>
            <div class="card-info">
              <h3>{escape(p['name'])}</h3>
              <div class="card-meta">
                {escape(p['industry'])} | {escape(p['size'])} employees | {p.get('dev_team', '?')} devs
              </div>
            </div>
            <div class="card-score">
              <div class="score-value">{score:.3f}</div>
              <div class="tier-badge" style="background:{tier_color}">{tier.upper()}</div>
              <div class="momentum" style="color:{mom_color}">{mom_icon} {mom.get('direction','stable')}</div>
            </div>
          </div>
          <div class="card-pain"><strong>Pain:</strong> {escape(p['pain'])}</div>
          <div class="card-links">
            {'<a href="' + escape(p.get('linkedin_company', '#')) + '" target="_blank" class="link-linkedin"><svg width="14" height="14" viewBox="0 0 24 24" fill="#0A66C2"><path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433a2.062 2.062 0 01-2.063-2.065 2.064 2.064 0 112.063 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z"/></svg> Company LinkedIn</a>' if p.get('linkedin_company') else ''}
            {'<a href="' + escape(p.get('source', '#')) + '" target="_blank" style="color:#64748b;font-size:12px">Source</a>' if p.get('source') else ''}
          </div>

          <div class="card-tabs">
            <button class="tab-btn active" onclick="showTab(this, 'team-{rank}')">Team</button>
            <button class="tab-btn" onclick="showTab(this, 'patterns-{rank}')">Patterns</button>
            <button class="tab-btn" onclick="showTab(this, 'emails-{rank}')">Emails</button>
            <button class="tab-btn" onclick="showTab(this, 'battle-{rank}')">Battle Cards</button>
            <button class="tab-btn" onclick="showTab(this, 'roi-{rank}')">ROI</button>
          </div>

          <div id="team-{rank}" class="tab-content active">
            <h4>Buying Committee</h4>
            {rankings_html}
            <h4 style="margin-top:12px">Org Relationships</h4>
            {edges_html}
          </div>

          <div id="patterns-{rank}" class="tab-content">
            <h4>Detected Buying Patterns</h4>
            {patterns_html}
            <div class="momentum-detail">
              Momentum: <strong style="color:{mom_color}">{mom.get('direction','?')}</strong>
              (recent: {mom.get('recent_count',0)} signals, prior: {mom.get('prior_count',0)})
            </div>
          </div>

          <div id="emails-{rank}" class="tab-content">
            <h4>3-Touch Outreach Sequence</h4>
            <div class="outreach-meta">
              <strong>CTA:</strong> {escape(outreach['cta'])}<br>
              <strong>First Contact:</strong> {escape(rankings[0].get('name','?') if rankings else '?')}
              ({escape(rankings[0].get('title','?') if rankings else '?')})
            </div>
            {emails_html}
          </div>

          <div id="battle-{rank}" class="tab-content">
            <h4>Competitive Battle Cards</h4>
            <div class="eval-note">Evaluating: {', '.join(escape(c) for c in p.get('competitor_eval', ['Unknown']))}</div>
            {battle_html if battle_html else '<div style="color:#9ca3af">No specific competitor evaluation detected</div>'}
          </div>

          <div id="roi-{rank}" class="tab-content">
            <h4>ROI Estimate</h4>
            <div class="roi-grid">
              <div class="roi-item">
                <div class="roi-label">Team Size</div>
                <div class="roi-value">{roi['team_size']} devs</div>
              </div>
              <div class="roi-item">
                <div class="roi-label">Annual Cost (Without Uno)</div>
                <div class="roi-value red">{cost_without}</div>
              </div>
              <div class="roi-item">
                <div class="roi-label">Annual Cost (With Uno)</div>
                <div class="roi-value green">{cost_with}</div>
              </div>
              <div class="roi-item">
                <div class="roi-label">Studio Pro License</div>
                <div class="roi-value">{studio_cost}/yr</div>
              </div>
              <div class="roi-item highlight">
                <div class="roi-label">Annual Savings</div>
                <div class="roi-value green big">{savings_formatted}</div>
              </div>
              <div class="roi-item highlight">
                <div class="roi-label">ROI</div>
                <div class="roi-value green big">{roi['roi_percent']}%</div>
              </div>
              <div class="roi-item">
                <div class="roi-label">Time-to-Market (Without)</div>
                <div class="roi-value">{roi['ttm_without_months']} months</div>
              </div>
              <div class="roi-item">
                <div class="roi-label">Time-to-Market (With Uno)</div>
                <div class="roi-value green">{roi['ttm_with_months']} months ({roi['ttm_savings_pct']}% faster)</div>
              </div>
              <div class="roi-item">
                <div class="roi-label">Codebases Eliminated</div>
                <div class="roi-value">{roi['codebases_eliminated']}</div>
              </div>
              <div class="roi-item">
                <div class="roi-label">Payback Period</div>
                <div class="roi-value">{roi['payback_months']} months</div>
              </div>
            </div>
          </div>
        </div>
        """

    # 30-day plan HTML
    plan_html = ""
    week_map = {"HOT_EVAL": [], "HOT_OTHER": [], "WARM": [], "COLD": []}
    for r in scored:
        aid = r["account_id"]
        d = data[aid]
        tier = r["tier"].upper()
        pat_types = [p.event_type for p in d["patterns"]]
        if tier == "HOT" and "active_evaluation" in pat_types:
            week_map["HOT_EVAL"].append((r, d))
        elif tier == "HOT":
            week_map["HOT_OTHER"].append((r, d))
        elif tier == "WARM":
            week_map["WARM"].append((r, d))
        else:
            week_map["COLD"].append((r, d))

    for week_key, week_label, week_desc in [
        ("HOT_EVAL", "Week 1 (Days 1-7)", "IMMEDIATE: Active Evaluators -- send cold outreach NOW"),
        ("HOT_OTHER", "Week 2 (Days 8-14)", "HIGH PRIORITY: Transforming Accounts"),
        ("WARM", "Week 3 (Days 15-21)", "NURTURE: Share case studies + schedule intro calls"),
        ("COLD", "Week 4 (Days 22-30)", "LONG-TERM: Add to drip campaign, monitor signals"),
    ]:
        items = week_map[week_key]
        items_html = ""
        for r, d in items:
            p = d["prospect"]
            top = d["rankings"][0] if d["rankings"] else {}
            items_html += f"""
            <div class="plan-item">
              <strong>{escape(p['name'])}</strong> (score: {r['intent_score']:.3f})<br>
              Contact: {escape(top.get('name','?'))} ({escape(top.get('title','?'))})<br>
              Subject: "{escape(d['outreach']['subject'])}"
            </div>
            """
        if not items_html:
            items_html = '<div class="plan-item" style="color:#9ca3af">No accounts in this tier</div>'

        plan_html += f"""
        <div class="plan-week">
          <h4>{week_label}</h4>
          <div class="plan-desc">{week_desc}</div>
          {items_html}
        </div>
        """

    scores_js = json.dumps(scores_json)
    labels_js = json.dumps(labels_json)
    tier_counts_js = json.dumps([hot, warm, cold])
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Uno Platform -- Sales Pipeline Dashboard</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.4/dist/chart.umd.min.js"></script>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: #f1f5f9; color: #1e293b; }}
  .header {{ background: linear-gradient(135deg, #7c3aed 0%, #4f46e5 100%); color: white; padding: 32px; text-align: center; }}
  .header h1 {{ font-size: 28px; margin-bottom: 8px; }}
  .header p {{ opacity: 0.9; font-size: 16px; }}
  .container {{ max-width: 1200px; margin: 0 auto; padding: 24px; }}
  .stats-row {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 16px; margin-bottom: 32px; }}
  .stat-card {{ background: white; border-radius: 12px; padding: 20px; text-align: center; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }}
  .stat-value {{ font-size: 32px; font-weight: 700; color: #4f46e5; }}
  .stat-label {{ font-size: 13px; color: #64748b; margin-top: 4px; }}
  .charts-row {{ display: grid; grid-template-columns: 2fr 1fr; gap: 24px; margin-bottom: 32px; }}
  .chart-card {{ background: white; border-radius: 12px; padding: 24px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }}
  .chart-card h3 {{ margin-bottom: 16px; font-size: 16px; }}
  .section-title {{ font-size: 22px; font-weight: 700; margin: 32px 0 16px; padding-bottom: 8px; border-bottom: 2px solid #e2e8f0; }}
  .account-card {{ background: white; border-radius: 12px; padding: 24px; margin-bottom: 20px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }}
  .card-header {{ display: flex; align-items: center; gap: 16px; margin-bottom: 12px; }}
  .card-rank {{ font-size: 24px; font-weight: 700; color: #94a3b8; min-width: 40px; }}
  .card-info {{ flex: 1; }}
  .card-info h3 {{ font-size: 18px; }}
  .card-meta {{ font-size: 13px; color: #64748b; }}
  .card-score {{ text-align: right; }}
  .score-value {{ font-size: 28px; font-weight: 700; color: #1e293b; }}
  .tier-badge {{ display: inline-block; padding: 2px 10px; border-radius: 12px; color: white; font-weight: 600; font-size: 12px; }}
  .momentum {{ font-size: 12px; margin-top: 4px; }}
  .card-pain {{ font-size: 14px; color: #475569; margin-bottom: 8px; padding: 8px 12px; background: #f8fafc; border-radius: 8px; }}
  .card-links {{ display: flex; gap: 16px; margin-bottom: 16px; padding: 0 12px; }}
  .card-links a {{ display: inline-flex; align-items: center; gap: 5px; font-size: 12px; text-decoration: none; padding: 4px 10px; border-radius: 6px; border: 1px solid #e2e8f0; transition: background 0.2s; }}
  .card-links a:hover {{ background: #f1f5f9; }}
  .card-tabs {{ display: flex; gap: 4px; border-bottom: 2px solid #e2e8f0; margin-bottom: 16px; }}
  .tab-btn {{ padding: 8px 16px; border: none; background: none; cursor: pointer; font-size: 13px; font-weight: 600; color: #64748b; border-bottom: 2px solid transparent; margin-bottom: -2px; transition: all 0.2s; }}
  .tab-btn:hover {{ color: #4f46e5; }}
  .tab-btn.active {{ color: #4f46e5; border-bottom-color: #4f46e5; }}
  .tab-content {{ display: none; }}
  .tab-content.active {{ display: block; }}
  .tab-content h4 {{ font-size: 15px; margin-bottom: 12px; color: #334155; }}
  .dm-row {{ display: flex; align-items: center; gap: 12px; padding: 6px 0; border-bottom: 1px solid #f1f5f9; }}
  .dm-rank {{ font-weight: 700; color: #94a3b8; min-width: 30px; }}
  .dm-name {{ font-weight: 600; flex: 1; }}
  .dm-title {{ color: #64748b; font-size: 13px; flex: 1; }}
  .dm-score {{ font-weight: 600; color: #4f46e5; }}
  .dm-approach {{ font-size: 12px; color: #64748b; padding: 2px 0 8px 42px; }}
  .dm-links {{ display: flex; gap: 16px; padding: 4px 0 2px 42px; flex-wrap: wrap; }}
  .dm-links a {{ display: inline-flex; align-items: center; gap: 5px; font-size: 12px; text-decoration: none; padding: 3px 8px; border-radius: 6px; transition: background 0.2s; }}
  .dm-links a:hover {{ background: #f1f5f9; }}
  .link-linkedin {{ color: #0A66C2; }}
  .link-email {{ color: #6b7280; }}
  .badge {{ display: inline-block; padding: 1px 6px; border-radius: 4px; font-size: 10px; font-weight: 700; }}
  .badge-dm {{ background: #dbeafe; color: #1d4ed8; }}
  .badge-ch {{ background: #dcfce7; color: #16a34a; }}
  .edge {{ font-size: 13px; color: #64748b; padding: 3px 0; }}
  .edge-type {{ display: inline-block; padding: 1px 8px; background: #f1f5f9; border-radius: 4px; font-size: 11px; font-weight: 600; color: #475569; }}
  .pattern {{ padding: 6px 10px; border-radius: 6px; margin-bottom: 6px; font-size: 13px; }}
  .sev {{ font-weight: 700; font-size: 11px; display: inline-block; padding: 1px 6px; border-radius: 4px; margin-right: 6px; }}
  .sev-critical {{ background: #fef2f2; }}
  .sev-critical .sev {{ background: #ef4444; color: white; }}
  .sev-high {{ background: #fffbeb; }}
  .sev-high .sev {{ background: #f59e0b; color: white; }}
  .momentum-detail {{ margin-top: 12px; font-size: 13px; color: #64748b; }}
  .outreach-meta {{ background: #f8fafc; padding: 12px; border-radius: 8px; margin-bottom: 16px; font-size: 13px; }}
  .email-card {{ border: 1px solid #e2e8f0; border-radius: 8px; padding: 16px; margin-bottom: 12px; }}
  .email-header {{ display: flex; gap: 12px; margin-bottom: 8px; align-items: center; }}
  .email-touch {{ font-weight: 700; color: #4f46e5; }}
  .email-day {{ color: #64748b; font-size: 12px; }}
  .email-type {{ font-size: 12px; background: #f1f5f9; padding: 2px 8px; border-radius: 4px; }}
  .email-subject {{ font-weight: 600; margin-bottom: 8px; }}
  .email-body {{ font-size: 13px; line-height: 1.6; white-space: pre-wrap; color: #475569; background: #f8fafc; padding: 12px; border-radius: 6px; font-family: inherit; }}
  .eval-note {{ font-size: 13px; color: #64748b; margin-bottom: 12px; }}
  .battle-card {{ border: 1px solid #e2e8f0; border-radius: 8px; padding: 16px; margin-bottom: 16px; }}
  .battle-card h4 {{ font-size: 15px; margin-bottom: 6px; }}
  .verdict {{ font-weight: 600; color: #16a34a; margin-bottom: 12px; font-size: 13px; }}
  .battle-cols {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 12px; }}
  .battle-col h5 {{ font-size: 13px; margin-bottom: 6px; }}
  .battle-col ul {{ font-size: 12px; padding-left: 16px; }}
  .battle-col ul li {{ margin-bottom: 4px; }}
  .battle-col.win {{ background: #f0fdf4; padding: 12px; border-radius: 8px; }}
  .battle-col.lose {{ background: #fef2f2; padding: 12px; border-radius: 8px; }}
  .battle-when, .battle-killer {{ font-size: 12px; color: #475569; margin-bottom: 4px; }}
  .battle-killer {{ color: #dc2626; }}
  .roi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; }}
  .roi-item {{ background: #f8fafc; padding: 12px; border-radius: 8px; }}
  .roi-item.highlight {{ background: #f0fdf4; border: 1px solid #86efac; }}
  .roi-label {{ font-size: 12px; color: #64748b; }}
  .roi-value {{ font-size: 18px; font-weight: 700; margin-top: 4px; }}
  .roi-value.red {{ color: #dc2626; }}
  .roi-value.green {{ color: #16a34a; }}
  .roi-value.big {{ font-size: 24px; }}
  .plan-week {{ background: white; border-radius: 12px; padding: 20px; margin-bottom: 16px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }}
  .plan-week h4 {{ font-size: 16px; margin-bottom: 4px; }}
  .plan-desc {{ font-size: 13px; color: #64748b; margin-bottom: 12px; }}
  .plan-item {{ padding: 10px 12px; background: #f8fafc; border-radius: 8px; margin-bottom: 8px; font-size: 13px; line-height: 1.5; }}
  .footer {{ text-align: center; padding: 32px; color: #94a3b8; font-size: 13px; }}
  @media (max-width: 768px) {{
    .charts-row {{ grid-template-columns: 1fr; }}
    .battle-cols {{ grid-template-columns: 1fr; }}
    .card-header {{ flex-wrap: wrap; }}
  }}
</style>
</head>
<body>

<div class="header">
  <h1>Uno Platform -- Sales Pipeline Dashboard</h1>
  <p>Product: Uno Platform + Studio Pro ($39/mo per seat) | Generated: {now_str}</p>
</div>

<div class="container">

  <div class="stats-row">
    <div class="stat-card"><div class="stat-value">{len(scored)}</div><div class="stat-label">Total Accounts</div></div>
    <div class="stat-card"><div class="stat-value" style="color:#ef4444">{hot}</div><div class="stat-label">HOT</div></div>
    <div class="stat-card"><div class="stat-value" style="color:#f59e0b">{warm}</div><div class="stat-label">WARM</div></div>
    <div class="stat-card"><div class="stat-value" style="color:#6b7280">{cold}</div><div class="stat-label">COLD</div></div>
    <div class="stat-card"><div class="stat-value">{total_contacts}</div><div class="stat-label">Contacts</div></div>
    <div class="stat-card"><div class="stat-value">{total_signals}</div><div class="stat-label">Signals</div></div>
  </div>

  <div class="charts-row">
    <div class="chart-card">
      <h3>Intent Scores by Account</h3>
      <canvas id="scoresChart" height="80"></canvas>
    </div>
    <div class="chart-card">
      <h3>Pipeline Distribution</h3>
      <canvas id="tierChart" height="160"></canvas>
    </div>
  </div>

  <h2 class="section-title">Ranked Accounts</h2>
  {account_cards}

  <h2 class="section-title">30-Day Action Plan</h2>
  {plan_html}

</div>

<div class="footer">
  Uno Platform Sales Pipeline Dashboard | Generated by Sales Copilot CRM | {now_str}
</div>

<script>
function showTab(btn, id) {{
  const card = btn.closest('.account-card');
  card.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  card.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
  btn.classList.add('active');
  document.getElementById(id).classList.add('active');
}}

new Chart(document.getElementById('scoresChart'), {{
  type: 'bar',
  data: {{
    labels: {labels_js},
    datasets: [{{
      label: 'Intent Score',
      data: {scores_js},
      backgroundColor: {scores_js}.map(s => s >= 0.7 ? '#ef4444' : s >= 0.4 ? '#f59e0b' : '#6b7280'),
      borderRadius: 6,
    }}]
  }},
  options: {{
    responsive: true,
    plugins: {{ legend: {{ display: false }} }},
    scales: {{ y: {{ beginAtZero: true, max: 1.0 }} }}
  }}
}});

new Chart(document.getElementById('tierChart'), {{
  type: 'doughnut',
  data: {{
    labels: ['HOT', 'WARM', 'COLD'],
    datasets: [{{
      data: {tier_counts_js},
      backgroundColor: ['#ef4444', '#f59e0b', '#6b7280'],
      borderWidth: 0,
    }}]
  }},
  options: {{
    responsive: true,
    plugins: {{ legend: {{ position: 'bottom' }} }},
    cutout: '60%',
  }}
}});
</script>

</body>
</html>"""
    return html


# =============================================================================
#  MAIN
# =============================================================================

async def main():
    sp("=" * 70)
    sp("  Uno Platform -- Full Sales Pipeline Builder")
    sp("  Product: Uno Platform + Studio Pro ($39/mo per seat)")
    sp("=" * 70)

    db_path = "uno_pipeline_full.db"
    if os.path.exists(db_path):
        os.remove(db_path)

    sp("\n  [1/4] Initializing database...")
    await create_tables()

    sp("  [2/4] Seeding 20 prospect accounts...")
    async with SessionLocal() as db:
        account_ids = await seed_all(db)
        sp(f"       Seeded {len(PROSPECTS)} accounts, "
           f"{sum(len(p['contacts']) for p in PROSPECTS)} contacts, "
           f"{sum(len(p['signals']) for p in PROSPECTS)} signals")

        sp("  [3/4] Running full intent pipeline...")
        out_path = await run_pipeline(db, account_ids)

    sp("  [4/4] Cleaning up database...")
    await engine.dispose()
    try:
        os.remove(db_path)
    except OSError:
        pass

    sp(f"\n  Done! Opening dashboard in browser...")
    webbrowser.open(f"file:///{out_path.replace(os.sep, '/')}")


if __name__ == "__main__":
    asyncio.run(main())
