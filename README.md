# BorrowBuddy — "Don't Buy It. Borrow It."
### Complete, Production-Quality Peer-to-Peer Resource-Sharing Platform

BorrowBuddy is a full-stack peer-to-peer resource-sharing web application built with Python and Django. Designed with a college-community-first architecture, it connects people who own useful items (electronics, textbooks, tools, cameras, sports gear) with peers who temporarily need them.

---

## 1. Product Features & Implemented Architecture

### 1.1 Visual Identity & Design System
- Nature-inspired palette: **Primary Forest Green (`#244B3C`)**, **Secondary Sage Green (`#A8B8A0`)**, **Warm Ivory Background (`#F8F7F2`)**, **Surface White (`#FFFFFF`)**, and **Terracotta Accent (`#D58B68`)**.
- Professional typography hierarchy pairing **Manrope** for confident headings and **Inter** for readable body and interface controls.
- Consistent Lucide SVG icons, restrained shadows, clean pill search bars, and responsive grid layouts.

### 1.2 Modular Django Applications
1. **`accounts`**: Custom User model (`AbstractUser`), phone/email verification, transparent dynamic TrustScore computation (0–100%), editable profile with avatar, and public trust profile.
2. **`listings`**: Category management, comprehensive item listing system (condition, daily fee, free borrowing option, rules, pickup instructions, duration limits), and saved bookmarks.
3. **`borrowing`**: Date-range booking workflow, **transactional double-booking prevention**, short-lived QR code handover & return confirmation, interactive calendar, and digital **Borrow Passport** lifecycle history.
4. **`communities`**: Campus, hostel, apartment, and neighbourhood sharing circles with admin/moderator roles, member rosters, and community-exclusive item listings.
5. **`messaging`**: Private 1-to-1 conversation threads with item and request context, image attachments, and unread counters.
6. **`reviews`**: Post-return 1–5 star peer ratings with written feedback, role-based review prevention, and automatic TrustScore recalculation.
7. **`notifications`**: In-app notification centre with instant counters for requests, approvals, reminders, and messages.
8. **`ai_assistant`**: Floating Smart Borrowing Assistant with natural language database querying and **AI Scan & Find** equipment image matching.
9. **`payments`**: Future-ready escrow and security deposit architecture (disabled initially for MVP peer sharing).
10. **`core`**: Global branding, context processors, live environmental impact metrics (CO₂ saved, money saved), safety guidelines, community rules, and static pages.

---

## 2. Database Models and Relationships

```mermaid
erDiagram
    User ||--o{ Item : "owns"
    User ||--o{ BorrowRequest : "borrows"
    User ||--o{ Review : "writes/receives"
    User ||--o{ CommunityMembership : "joins"
    Community ||--o{ Item : "contains"
    Category ||--o{ Item : "classifies"
    Item ||--o{ BorrowRequest : "booked in"
    Item ||--o{ BorrowPassport : "has history"
    BorrowRequest ||--o| HandoverVerification : "verified by"
    BorrowRequest ||--o| Review : "produces"
    Conversation ||--o{ Message : "contains"
```

---

## 3. Quick Start & Installation

### 3.1 Prerequisites
- Python 3.11+
- Virtual environment tool (`venv`)
- Git

### 3.2 Setup Instructions

```bash
# 1. Clone repository or enter directory
cd c:\Users\Ashish\Downloads\djangoproject

# 2. Create and activate a Python virtual environment
python -m venv venv
.\venv\Scripts\activate   # On Windows
# source venv/bin/activate  # On Linux/macOS

# 3. Install required packages
pip install -r requirements.txt

# 4. Copy environment configuration
copy .env.example .env

# 5. Run Database Migrations
python manage.py makemigrations
python manage.py migrate

# 6. Seed Realistic Sample Data (10+ Users, 8 Categories, 4 Communities, 20+ Items)
python manage.py seed_data

# 7. Collect Static Files
python manage.py collectstatic --noinput

# 8. Start the Development Server
python manage.py runserver 127.0.0.1:8000
```

---

## 4. Default Demo Accounts

All demo accounts are pre-seeded with the password: `borrowbuddy123`

| Username | Role | Location | TrustScore |
|---|---|---|---|
| `aryan` | Owner (MacBook M1, Camping Tent) | LPU BH-4 | 96% (Exceptional) |
| `sneha` | Owner (GATE Exam Prep Kit) | LPU GH-2 | 94% (Excellent) |
| `kartik` | Owner (Canon EOS 200D DSLR) | LPU BH-2 | 95% (Exceptional) |
| `diya` | Owner (Yonex Badminton Set) | Block 34 | 98% (Exceptional) |
| `admin` | Superuser / Platform Admin | Central Campus | 100% |

*Admin panel credentials: Username `admin` / Password `adminpassword123` (or `borrowbuddy123`).*

---

## 5. Automated Test Suite

Run the built-in test suite to verify end-to-end booking workflows:

```bash
python manage.py test tests
```

Tests verified:
- Homepage rendering and search bar
- Marketplace filtering, category browsing, and search queries
- Borrower registration and login authentication
- Request placement and **transactional double-booking prevention**
- QR handover confirmation, return verification, and digital Borrow Passport logging
- Review submission and dynamic TrustScore updating

---

## 6. Deployment Architecture

- **Web Server**: Gunicorn / Daphne ASGI behind Nginx reverse proxy.
- **Database**: PostgreSQL (simply set `DATABASE_URL` in `.env`).
- **Media Assets**: Cloudinary or AWS S3 via `django-storages`.
- **Static Assets**: WhiteNoise handles caching and compression automatically.
