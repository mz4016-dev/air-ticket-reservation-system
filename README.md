# Air Ticket Reservation & Analytics System

A full-stack relational database and business intelligence web application built with **Python (Flask)**, **MySQL**, and **Chart.js**. The platform supports public flight search and status tracking alongside role-based portals for **Customers**, **Booking Agents**, and **Airline Staff** (Operator & Admin permissions).

## Key Features

- **Public Flight Discovery:** Search upcoming flights by airport code or city and departure date; track real-time flight status by airline, flight number, and date.
- **Role-Based Access Control (RBAC):** Secure session management with distinct workflows for Customers, Booking Agents, and Airline Staff (`Operator` and `Admin` permission tiers).
- **Ticket Purchasing & Capacity Enforcement:** Validates flight status (`upcoming`), verifies booking agent airline authorization, enforces airplane seat capacity limits against sold ticket counts, and generates transactional ticket records.
- **Customer Dashboard:** View upcoming and historical flights with multi-criteria filtering, plus automated 1-year total spending and 6-month (or custom date range) monthly spending breakdowns.
- **Booking Agent Portal:** Book tickets on behalf of customers for authorized airlines, track 10% commission metrics (total, average, tickets sold), and rank top customers by volume (6 months) and commission (1 year).
- **Airline Staff Operations & BI Analytics:**
  - **Operator:** Update flight statuses (`upcoming`, `in-progress`, `delayed`).
  - **Admin:** Create flights (with timestamp and fleet validation), register airplanes and airports, grant staff permissions, and onboard booking agents.
  - **Executive Analytics (Chart.js):** Interactive monthly ticket sales bar charts, direct vs. indirect revenue pie charts (1-month and 1-year), top 3 destinations (3-month and 1-year), top booking agents, and most frequent customer insights.

## Tech Stack

- **Backend:** Python 3, Flask, PyMySQL
- **Database:** MySQL (`AirTicketReservation` relational schema)
- **Frontend:** HTML5, CSS3, Jinja2 Templates, Chart.js

## Project Structure

```text
├── app.py                        # Main Flask application, session management, RBAC, and parameterized SQL queries
├── requirements.txt              # Python dependencies (Flask, PyMySQL)
├── docs/
│   └── queries.md                # Full catalog of parameterized SQL queries mapped by route and user role
├── static/
│   ├── background.jpg            # Application background asset
│   └── style.css                 # Custom responsive styling, tables, forms, and chart containers
└── templates/
    ├── index.html                # Public landing page, flight search, flight status, and ticket purchase forms
    ├── login.html                # Multi-role authentication portal
    ├── register.html             # Role-specific registration forms (Customer, Booking Agent, Airline Staff)
    ├── customer_home.html        # Customer flight history and spending analytics dashboard
    ├── agent_home.html           # Booking agent flight management, commission metrics, and top customer rankings
    └── staff_home.html           # Airline staff operations, admin controls, and Chart.js BI dashboards
