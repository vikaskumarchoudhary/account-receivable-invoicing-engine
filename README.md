# account-receivable-invoicing-engine
Enterprise-grade Invoicing &amp; Accounts Receivable Module  Multi-tenant · Multi-currency · Multi-entity · Revenue Recognition · GL Integration

# AR Invoicing & Accounts Receivable Module

[![Python](https://img.shields.io/badge/Python-3.11-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104.1-green.svg)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-blue.svg)](https://www.postgresql.org/)
[![Docker](https://img.shields.io/badge/Docker-24.0-blue.svg)](https://www.docker.com/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Enterprise-grade Invoicing & Accounts Receivable module with multi-tenant, multi-currency, and multi-entity support.

---

## 📋 Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Technology Stack](#technology-stack)
- [Prerequisites](#prerequisites)
- [Installation & Setup](#installation--setup)
  - [Option 1: Docker Setup (Recommended)](#option-1-docker-setup-recommended)
  - [Option 2: Manual Setup](#option-2-manual-setup)
- [Configuration](#configuration)
- [Database Seeding](#database-seeding)
- [Running the Application](#running-the-application)
- [API Documentation](#api-documentation)
- [Testing](#testing)
- [Project Structure](#project-structure)
- [API Endpoints](#api-endpoints)
- [Workflow Examples](#workflow-examples)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)
- [License](#license)

---

## 📖 Overview

This project implements a comprehensive **Invoicing and Accounts Receivable (AR)** module for a multi-tenant ERP system. It demonstrates financial systems understanding with:

- **Multi-tenant isolation** with complete data separation
- **Multi-entity support** (parent company with subsidiaries)
- **Multi-currency handling** with exchange rate management
- **General Ledger (GL) integration** with automated journal entries
- **Complete audit trails** for compliance
- **Partial payments, credit memos, and payment allocation**
- **Aging reports** and revenue recognition

### Key Features

| Feature | Description |
|---------|-------------|
| **Invoicing** | Create, approve, and manage invoices with line items |
| **Multi-Currency** | Support for multiple currencies with exchange rates |
| **Payment Processing** | Record payments with FIFO or manual allocation |
| **GL Integration** | Automatic journal entry generation |
| **Audit Logging** | Complete audit trail for all operations |
| **Aging Reports** | Customer AR aging summary (30/60/90+ days) |
| **Idempotency** | Idempotent payment processing |
| **Multi-Tenant** | Complete data isolation per tenant |

---

## 🛠️ Technology Stack

### Backend
- **Python 3.11** - Core programming language
- **FastAPI** - Modern web framework for APIs
- **SQLAlchemy** - ORM for database interactions
- **Pydantic** - Data validation and serialization
- **Uvicorn** - ASGI server for FastAPI

### Database
- **PostgreSQL 15** - Primary database
- **Redis 7** - Caching and idempotency

### DevOps
- **Docker** & **Docker Compose** - Containerization
- **Pytest** - Testing framework
- **Alembic** - Database migrations

---

## 📋 Prerequisites

### For Docker Setup (Recommended)
- **Docker Desktop** (Windows) or **Docker Engine** (Linux/Mac)
- **Docker Compose** (included with Docker Desktop)
- **Git** (optional, for cloning)

### For Manual Setup
- **Python 3.11** or higher
- **PostgreSQL 15** or higher
- **Redis 7** or higher
- **Git** (optional, for cloning)
- **pip** (Python package manager)

---

## 🚀 Installation & Setup

### Option 1: Docker Setup (Recommended)

This is the easiest way to get started with the project.

#### Step 1: Install Docker Desktop for Windows

1. Download **Docker Desktop** from [docker.com](https://www.docker.com/products/docker-desktop/)
2. Run the installer and follow the installation wizard
3. **Enable WSL 2** when prompted (recommended for better performance)
4. Restart your computer after installation
5. Launch Docker Desktop and ensure it's running (you'll see the whale icon in the system tray)

#### Step 2: Clone the Repository

```bash
# Clone the repository
git clone https://github.com/yourusername/ar-invoicing-prototype.git
cd ar-invoicing-prototype

# Or if you have the zip file, extract it
# cd path/to/extracted/folder

# Start all services using Docker Compose
docker-compose up -d

# Wait for services to start (about 30-60 seconds)

# Check if containers are running
docker-compose ps

# View logs (if needed)
docker-compose logs -f app

# Run the seed script to populate test data
docker-compose exec app python scripts/seed_data.py

🌱 Starting database seeding...
📦 Creating tenant...
🏢 Creating legal entities...
📊 Creating GL accounts...
👥 Creating customers...
💱 Creating exchange rates...
📄 Creating invoices...
🔄 Creating intercompany invoice...
💳 Creating sample payments...

✅ Database seeding completed successfully!

📊 Summary:
   - Tenant: Acme Corporation
   - Legal Entities: 3 (1 Parent, 2 Subsidiaries)
   - GL Accounts: 18
   - Customers: 5
   - Invoices: 13 (including 1 intercompany)
   - Exchange Rates: 7
   - Payments: 1

🚀 You can now run the API server

# Run the test script
docker-compose exec app bash scripts/test_api.sh

Step 6: Access the Application
API Base URL: http://localhost:8000

Interactive API Docs: http://localhost:8000/docs

Alternative API Docs: http://localhost:8000/redoc

Option 2: Manual Setup (Without Docker)
Step 1: Install PostgreSQL
Windows Instructions:

Download PostgreSQL from postgresql.org

Run the installer

Use default installation settings

Set a password for the postgres user (remember this!)

Port: 5432 (default)

Complete the installation

Verify PostgreSQL:

# Open Command Prompt and run:
psql -U postgres -h localhost
# Enter your password when prompted
# You should see the PostgreSQL prompt (postgres=#)
# Type \q to exit

Step 2: Install Redis
Windows Instructions:

Download Redis from github.com/tporadowski/redis/releases

Download the .msi installer (e.g., Redis-x64-7.0.12.msi)

Run the installer

Use default settings (port 6379)

Complete the installation

# Open Command Prompt and run:
redis-cli ping
# Should return: PONG

Step 3: Install Python
Windows Instructions:

Download Python 3.11 from python.org

Run the installer

IMPORTANT: Check "Add Python to PATH" at the bottom

Click "Install Now"

Verify installation:

# Navigate to project directory
cd ar-invoicing-prototype

# Create virtual environment
python -m venv venv

# Activate virtual environment (Windows Command Prompt)
venv\Scripts\activate

# Or if using PowerShell
.\venv\Scripts\Activate.ps1

# You should see (venv) in your prompt

# Install required packages
pip install -r requirements.txt

# Database Configuration
DATABASE_URL=postgresql://postgres:your_password@localhost:5432/ar_db

# Redis Configuration
REDIS_URL=redis://localhost:6379/0

# Application Settings
TENANT_ID=default_tenant
SECRET_KEY=your-super-secret-key-change-this

Step 7: Create Database

# Open PostgreSQL command line
psql -U postgres -h localhost

# Enter your password when prompted
# Then run:
CREATE DATABASE ar_db;

# Verify database created
\l
# Should see ar_db in the list

# Exit PostgreSQL
\q

Step 8: Initialize Database Tables
# Run the database initialization script
python -c "from src.database import Base, engine; Base.metadata.create_all(engine); print('✅ Tables created successfully')"

python scripts/seed_data.py

# Start the FastAPI server
uvicorn src.main:app --host 0.0.0.0 --port 8000 --reload


📚 API Documentation
Once the application is running, access:

Swagger UI: http://localhost:8000/docs

ReDoc: http://localhost:8000/redoc

OpenAPI JSON: http://localhost:8000/openapi.json