# ScoutRadar
### AI-Powered API Monitoring & Incident Intelligence Platform

> **Monitor APIs. Detect anomalies. Investigate incidents. Keep your applications healthy.**

**Project Type:** Full-Stack SaaS Application  
**Primary Domain:** Backend Engineering, API Observability, Incident Management and Generative AI  
**Development Approach:** Modular Monolith with Asynchronous Background Processing  
**Project Status:** Initial Development / MVP Planning  
**Repository:** [GitHub Repository URL]

---

# 1. Project Overview

## 1.1 What is ScoutRadar?

ScoutRadar is an AI-powered API monitoring and incident intelligence platform designed to help developers and engineering teams monitor the health, availability and performance of their backend APIs.

The platform allows developers to register API endpoints, execute scheduled health checks, collect performance metrics, detect failures and anomalies, and investigate incidents through a centralized dashboard.

It will eventually include an AI-powered incident assistant that analyzes monitoring results, application logs, error information and technical documentation to provide evidence-based incident summaries and investigation suggestions.

### 1.2 Problem Statement

Developers often discover API failures through customer complaints, manual checks or disconnected monitoring tools.

When an API becomes unavailable or experiences performance degradation, developers need to:

- Identify which service is experiencing problems.
- Understand when the problem started.
- Determine the severity and potential impact.
- Examine relevant logs and historical metrics.
- Identify possible causes.
- Track the incident until the service recovers.

Without centralized monitoring and incident management, this investigation can become time-consuming and inefficient.

**ScoutRadar aims to solve this problem by providing a centralized system for API health monitoring, performance analytics, automated incident detection and AI-assisted investigation.**

### 1.3 Product Vision

Build a developer-friendly platform that moves beyond basic uptime monitoring and helps engineers understand what is happening inside their applications.

The long-term vision is to combine:

1. API availability monitoring.
2. Performance and latency analytics.
3. Automated anomaly detection.
4. Incident lifecycle management.
5. Evidence-based AI investigation.
6. Actionable notifications and reporting.

### 1.4 Project Goals

The primary goals are:

- Build a functional API monitoring platform.
- Develop a reliable asynchronous monitoring engine.
- Implement a structured incident detection and recovery workflow.
- Design an efficient database architecture for time-based monitoring data.
- Build an interactive dashboard for service health and incident analytics.
- Introduce AI-assisted incident investigation using actual monitoring evidence.
- Follow professional software engineering practices throughout development.

---

# 2. Target Users and Use Cases

## 2.1 Target Users

Primary target users:

- Backend developers.
- Full-stack developers.
- Independent software developers.
- Small engineering teams.
- Startup engineering teams responsible for maintaining APIs.

Initial target audience: Individual developers and small teams managing HTTP/HTTPS APIs.

## 2.2 Main Use Cases

### Use Case 1: Register an API

A developer creates an account, opens the dashboard and registers an API endpoint.

They configure:

- Monitor name.
- Target URL.
- HTTP method.
- Check interval.
- Request timeout.
- Expected HTTP status codes.
- Optional request headers.

### Use Case 2: Monitor API Health

ScoutRadar periodically sends HTTP requests to registered endpoints.

It records:

- HTTP status code.
- Response time.
- Check timestamp.
- Success or failure status.
- Error details when applicable.

### Use Case 3: Detect API Failures

When an endpoint repeatedly fails its health checks, ScoutRadar creates an incident.

The system should avoid creating duplicate incidents for the same ongoing failure.

### Use Case 4: Track Incident Recovery

When an endpoint starts responding successfully again, ScoutRadar detects recovery and updates the incident lifecycle.

### Use Case 5: Analyze API Performance

Developers view historical performance information, including:

- Uptime percentage.
- Average response time.
- P95 response time.
- Error rate.
- Failure frequency.
- Historical availability trends.

### Use Case 6: Investigate Incidents Using AI

A developer opens an incident and asks the AI assistant to investigate.

The assistant should use relevant monitoring results, logs and runbooks to:

- Summarize the incident.
- Identify relevant evidence.
- Explain possible contributing factors.
- Suggest investigation steps.
- Reference the evidence used.

The AI must distinguish confirmed observations from hypotheses. It must never invent a root cause.

---

# 3. Functional Requirements

Organize the product into the following modules.

## 3.1 User Authentication and Workspace Management

- User registration and login.
- Secure password hashing.
- JWT-based authentication.
- User profile management.
- Workspace creation and management.
- Workspace membership and role-based permissions.
- Isolation of data between workspaces.

Initial roles:
- Owner
- Admin
- Member

For the MVP, workspace functionality can initially support one owner per workspace while keeping the schema extensible for collaboration.

## 3.2 Monitor Management

Users should be able to:

- Create monitors.
- View all registered monitors.
- View individual monitor details.
- Update monitor configurations.
- Pause and resume monitoring.
- Delete monitors.
- Configure monitoring intervals.
- Configure request timeouts.
- Define expected HTTP response codes.

Initial supported protocol: HTTP/HTTPS.

Initial supported method: GET.

Additional HTTP methods can be introduced when required.

## 3.3 Monitoring Engine

Implement an independent background worker responsible for executing scheduled API health checks.

Responsibilities:

1. Retrieve due monitors.
2. Execute HTTP requests asynchronously.
3. Apply configured timeouts.
4. Record response metadata.
5. Classify check outcomes.
6. Persist results.
7. Trigger incident evaluation.

Possible check statuses:

- HEALTHY
- UNHEALTHY
- TIMEOUT
- CONNECTION_ERROR
- DNS_ERROR

The worker must continue processing other monitors even when one endpoint fails.

## 3.4 Event and Metrics Collection

Store monitoring results and calculate useful metrics.

Required metrics:

- Total checks.
- Successful checks.
- Failed checks.
- Uptime percentage.
- Average response time.
- Minimum and maximum response time.
- P95 latency.
- Error rate.
- Request volume over time.

Keep raw monitoring results separate from aggregated analytical results.

## 3.5 Incident Management

Implement an incident lifecycle.

Initial incident states:

- OPEN
- ACKNOWLEDGED
- RESOLVED

Incident creation rules should be configurable.

Suggested initial default:

- Create an incident after three consecutive failed checks.
- Avoid duplicate incidents while an existing incident remains open.
- Resolve an incident after two consecutive successful checks.

These are initial product assumptions and should be configurable.

Each incident should contain:

- Incident ID.
- Related monitor.
- Incident title.
- Severity.
- Status.
- Start timestamp.
- Acknowledgement timestamp.
- Resolution timestamp.
- Relevant error information.
- Related check results.

Maintain a chronological incident event history.

## 3.6 Alert Management

Provide an alert engine that can:

- Detect new incidents.
- Notify users about incidents.
- Notify users when incidents are resolved.
- Maintain notification history.
- Avoid sending duplicate notifications.

Initial notification channels:

- In-app notifications.
- Email notifications.

Future integrations:

- Slack.
- Microsoft Teams.
- Webhooks.

## 3.7 Dashboard and Analytics

The dashboard should display:

- Total monitors.
- Healthy monitors.
- Unhealthy monitors.
- Open incidents.
- Overall uptime.
- Recent performance trends.
- Recent incidents.
- Monitor status distribution.

Users should be able to filter information by monitor and time range.

## 3.8 AI Incident Assistant

This is an advanced feature and should be implemented after the core monitoring and incident workflows are reliable.

Use a Gemini API integration initially.

The assistant should receive structured incident context containing:

- Monitor information.
- Recent check results.
- Response-time history.
- Error messages.
- Incident timeline.
- Relevant application logs, if available.
- Relevant runbook documents.

Required capabilities:

- Incident summarization.
- Evidence retrieval.
- Possible cause identification.
- Suggested debugging steps.
- Runbook-based recommendations.

Use RAG for runbook and documentation retrieval.

The assistant must:

- Reference the evidence supporting its conclusions.
- Clearly identify missing information.
- Avoid claiming certainty without sufficient evidence.
- Never execute destructive actions or modify monitored applications.

---

# 4. Non-Functional Requirements

## 4.1 Performance

- Monitoring checks should execute asynchronously.
- Avoid blocking the FastAPI request-response cycle.
- Apply configurable HTTP timeouts.
- Use database indexes for frequently queried fields.
- Paginate historical check results.
- Avoid loading large monitoring histories into memory.

## 4.2 Reliability

- A failed monitoring request must not crash the worker.
- Monitoring results should be persisted reliably.
- Failed background tasks should be logged.
- Duplicate incident creation must be prevented.
- The worker should recover gracefully after restarting.
- Scheduling should account for missed or delayed executions.

## 4.3 Scalability

Design the application so that:

- Additional monitoring workers can be introduced.
- Monitoring workloads can be distributed.
- Database queries remain efficient as historical data grows.
- Background jobs can eventually use Redis and Celery.
- Analytical workloads can be separated from transactional workloads when necessary.

Do not introduce distributed infrastructure before the MVP requires it.

## 4.4 Maintainability

- Follow modular architecture.
- Separate API routes, business logic, database models and background processing.
- Use type hints.
- Follow consistent naming conventions.
- Maintain reusable service classes.
- Write automated tests.
- Document architectural decisions.

## 4.5 Usability

- Provide a clean developer-focused interface.
- Make service health easy to understand.
- Make incidents easy to investigate.
- Provide meaningful error messages.
- Support responsive layouts.

---

# 5. Recommended Technology Stack

Use the following technologies unless there is a clear technical reason to change them.

| Layer | Technology | Reason |
|---|---|---|
| Backend | Python + FastAPI | Modern asynchronous API development |
| Frontend | React + TypeScript | Maintainable, component-based UI |
| Styling | Tailwind CSS | Consistent and responsive interface |
| Database | PostgreSQL | Reliable relational and time-based data storage |
| ORM | SQLAlchemy 2.x | Database modelling and queries |
| Migrations | Alembic | Version-controlled database schema |
| HTTP Client | HTTPX | Asynchronous health checks |
| Validation | Pydantic | Request and configuration validation |
| Testing | Pytest | Backend unit and integration testing |
| Frontend Testing | Vitest + React Testing Library | Component and UI testing |
| Charts | Recharts | Monitoring and performance visualizations |
| AI | Google Gemini API | Incident investigation and summarization |
| Embeddings | Sentence Transformers or compatible embedding API | Runbook retrieval |
| Deployment | Docker | Consistent application environments |
| CI/CD | GitHub Actions | Automated testing and build pipelines |

## 5.1 Background Processing

Initial implementation:

- Separate Python monitoring worker.
- PostgreSQL-backed scheduling and task state.
- HTTPX for asynchronous HTTP requests.

Future implementation:

- Redis for caching and queue coordination.
- Celery for distributed background task execution.

Do not introduce Redis and Celery in the first development milestone unless a demonstrated requirement justifies them.

## 5.2 Database Hosting

Local development:

- PostgreSQL through Docker Compose.

Cloud development and initial deployment:

- Neon PostgreSQL free tier, subject to current usage limits.

Keep the database provider configurable through environment variables.

Avoid provider-specific database features unless necessary.

---

# 6. System Architecture

## 6.1 Architectural Approach

Use a **Modular Monolith with a Separate Background Worker**.

The backend should be organized into independent business modules while sharing one application codebase and PostgreSQL database.

This approach is preferred over microservices because:

- The project is initially developed by one person.
- It reduces operational complexity.
- It makes local development easier.
- It allows clear module boundaries.
- Individual components can be separated later if needed.

## 6.2 High-Level Architecture

```text
                 DEVELOPER
                     |
                     v
           REACT + TYPESCRIPT UI
                     |
                     v
              FASTAPI BACKEND
                     |
       +-------------+-------------+
       |             |             |
       v             v             v
   AUTH MODULE   MONITOR MODULE  INCIDENT MODULE
       |             |             |
       +-------------+-------------+
                     |
                     v
                POSTGRESQL
                     |
                     |
             MONITORING WORKER
                     |
                     v
                HTTPX CLIENT
                     |
                     v
             EXTERNAL API TARGETS
                     |
                     v
             CHECK RESULT STORAGE
                     |
                     v
              INCIDENT ENGINE
                     |
           +---------+---------+
           |                   |
           v                   v
      ALERT ENGINE       ANALYTICS ENGINE
           |                   |
           v                   v
    EMAIL / IN-APP       DASHBOARD METRICS
           |
           v
        REACT UI


             FUTURE AI LAYER
                    |
                    v
          INCIDENT CONTEXT BUILDER
                    |
          +---------+----------+
          |                    |
          v                    v
     POSTGRESQL DATA       RUNBOOK DOCUMENTS
          |                    |
          +---------+----------+
                    |
                    v
             RAG RETRIEVAL
                    |
                    v
              GEMINI API
                    |
                    v
          EVIDENCE-BASED RESPONSE
```

## 6.3 Core Backend Modules

Organize the backend into these modules:

1. Authentication
2. Users and Workspaces
3. Monitor Management
4. Monitoring Execution
5. Check Results
6. Incident Management
7. Alert Management
8. Analytics
9. AI Investigation
10. Shared Core Infrastructure

Each module should have clearly defined responsibilities.

Avoid putting all business logic inside FastAPI route handlers.

---

# 7. Database Design

Use PostgreSQL as the primary transactional database.

Use UUIDs for primary identifiers and timezone-aware timestamps.

All timestamps should be stored in UTC.

## 7.1 Initial Tables

### users

Stores registered users.

Suggested columns:

- id
- name
- email
- password_hash
- is_active
- created_at
- updated_at

Constraints:
- Email must be unique.

### workspaces

Stores user organizations or projects.

Suggested columns:

- id
- name
- slug
- owner_id
- created_at
- updated_at

### workspace_members

Connects users with workspaces.

Suggested columns:

- id
- workspace_id
- user_id
- role
- joined_at

Constraints:
- Unique workspace_id and user_id combination.

### monitors

Stores registered API endpoints.

Suggested columns:

- id
- workspace_id
- name
- description
- target_url
- http_method
- check_interval_seconds
- timeout_seconds
- expected_status_codes
- is_active
- last_checked_at
- next_check_at
- created_at
- updated_at

### check_results

Stores individual monitoring executions.

Suggested columns:

- id
- monitor_id
- status
- http_status_code
- response_time_ms
- error_type
- error_message
- checked_at
- created_at

Indexes:
- monitor_id
- checked_at
- status
- Composite index on monitor_id and checked_at.

### incidents

Stores detected incidents.

Suggested columns:

- id
- workspace_id
- monitor_id
- title
- description
- severity
- status
- started_at
- acknowledged_at
- resolved_at
- created_at
- updated_at

### incident_events

Stores chronological incident activity.

Suggested columns:

- id
- incident_id
- event_type
- description
- metadata
- created_at

### notifications

Stores user notification history.

Suggested columns:

- id
- workspace_id
- user_id
- incident_id
- channel
- status
- message
- sent_at
- created_at

## 7.2 Future Tables

Introduce these only when their corresponding features are implemented:

- api_keys
- monitor_headers
- monitor_check_history
- runbooks
- documents
- document_chunks
- ai_investigations
- ai_investigation_evidence
- aggregated_metrics
- audit_logs

## 7.3 Database Design Instructions

Before implementing models:

1. Define entity relationships.
2. Identify primary and foreign keys.
3. Define uniqueness constraints.
4. Identify useful indexes.
5. Define deletion behavior.
6. Consider historical data retention.
7. Document important design decisions.

Use SQLAlchemy 2.x and Alembic migrations.

Do not manually modify the database schema outside migrations.

---

# 8. API Design

Use RESTful APIs with versioning.

Base URL:

`/api/v1`

Suggested initial endpoints:

## Authentication

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /auth/register | Register user |
| POST | /auth/login | Authenticate user |
| GET | /auth/me | Get current user |

## Workspaces

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /workspaces | Create workspace |
| GET | /workspaces | List workspaces |
| GET | /workspaces/{id} | Get workspace |
| PATCH | /workspaces/{id} | Update workspace |

## Monitors

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /monitors | Create monitor |
| GET | /monitors | List monitors |
| GET | /monitors/{id} | Get monitor |
| PATCH | /monitors/{id} | Update monitor |
| DELETE | /monitors/{id} | Delete monitor |
| POST | /monitors/{id}/pause | Pause monitor |
| POST | /monitors/{id}/resume | Resume monitor |

## Monitoring Results

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /monitors/{id}/checks | Get check history |
| GET | /monitors/{id}/metrics | Get performance metrics |
| GET | /monitors/{id}/status | Get current health |

## Incidents

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /incidents | List incidents |
| GET | /incidents/{id} | Get incident details |
| POST | /incidents/{id}/acknowledge | Acknowledge incident |
| POST | /incidents/{id}/resolve | Resolve incident |

## Dashboard

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /dashboard/summary | Get dashboard overview |
| GET | /dashboard/uptime | Get uptime statistics |
| GET | /dashboard/performance | Get performance trends |

These are proposed contracts. Refine request and response schemas before implementing them.

Use consistent error responses, pagination and filtering.

---

# 9. Monitoring Engine Design

This is one of the most important engineering components of ScoutRadar.

## 9.1 Execution Workflow

1. Retrieve active monitors that are due for execution.
2. Acquire a safe execution claim to prevent duplicate checks.
3. Validate the configured target.
4. Execute the HTTP request using HTTPX.
5. Measure response time.
6. Classify the result.
7. Persist the check result.
8. Update the monitor's last and next check timestamps.
9. Trigger incident evaluation.
10. Release the execution claim.

## 9.2 Scheduling

Each monitor should have its own configured interval.

Suggested defaults:

- Check interval: 60 seconds.
- Request timeout: 10 seconds.
- Consecutive failures before incident: 3.
- Consecutive successful checks before recovery: 2.

All values should be configurable.

The scheduling implementation must account for:

- Multiple worker processes.
- Concurrent monitor execution.
- Worker restarts.
- Missed scheduled checks.
- Duplicate task execution.
- Long-running HTTP requests.

Use database transactions and an appropriate locking or claiming strategy.

Do not assume that an in-memory scheduler alone provides reliable distributed execution.

## 9.3 Incident Detection

Example:

```text
Monitor: Payment API

Check 1: HTTP 200 -> HEALTHY
Check 2: HTTP 500 -> UNHEALTHY
Check 3: HTTP 500 -> UNHEALTHY
Check 4: TIMEOUT -> UNHEALTHY

Result:
Create OPEN incident.

Later:

Check 5: HTTP 200 -> HEALTHY
Check 6: HTTP 200 -> HEALTHY

Result:
Resolve incident.
```

Ensure incident creation and resolution are transactionally safe.

---

# 10. UI/UX Direction

## 10.1 Design Philosophy

Build a modern SaaS dashboard with a developer-focused visual identity.

Design references:

- Linear
- Vercel
- Better Stack
- Grafana

These are visual and interaction references, not products to copy.

Preferred design direction:

- Clean and minimal interface.
- Dark-first theme with optional light mode.
- Clear information hierarchy.
- Compact data tables.
- Readable performance charts.
- Consistent spacing and typography.
- Meaningful status indicators.
- Responsive layout.

Avoid excessive gradients, unnecessary animations and decorative components that reduce usability.

## 10.2 Main Screens

### Screen 1: Login and Registration

Include:

- Email.
- Password.
- Login.
- Registration.
- Form validation.
- Authentication error messages.

### Screen 2: Dashboard

Display:

- Total monitors.
- Healthy monitors.
- Unhealthy monitors.
- Active incidents.
- Uptime overview.
- Response-time trend.
- Recent incidents.
- Recent monitoring activity.

### Screen 3: Monitors

Display:

- Monitor name.
- Target URL.
- Current status.
- HTTP status.
- Response time.
- Last checked.
- Check interval.

Actions:

- Add monitor.
- Edit monitor.
- Pause monitor.
- Resume monitor.
- Delete monitor.

### Screen 4: Monitor Details

Display:

- Current service status.
- Availability history.
- Response-time chart.
- P95 latency.
- Error rate.
- Historical check results.
- Related incidents.

### Screen 5: Incident Management

Display:

- Incident title.
- Related monitor.
- Severity.
- Current status.
- Start time.
- Duration.
- Incident timeline.

Actions:

- Acknowledge.
- Resolve.
- View evidence.
- Open AI investigation.

### Screen 6: Incident Investigation

Display:

- Incident summary.
- Relevant monitoring results.
- Error messages.
- Performance changes.
- AI-generated investigation.
- Supporting evidence.
- Suggested debugging steps.

### Screen 7: Settings

Include:

- Profile settings.
- Workspace settings.
- Notification preferences.
- API keys.
- Security settings.

## 10.3 UI Implementation Rules

- Use reusable React components.
- Use TypeScript interfaces for API responses.
- Keep API communication separate from UI components.
- Implement loading, empty and error states.
- Add pagination to historical data.
- Use accessible labels and controls.
- Avoid unnecessary global state.
- Use charts only when they improve understanding.

---

# 11. Security Requirements

Security must be considered from the beginning rather than added at the end.

## 11.1 Authentication and Authorization

- Hash passwords using Argon2id or bcrypt.
- Use secure JWT handling.
- Validate authentication on protected endpoints.
- Implement workspace-level authorization.
- Enforce role-based access control.
- Prevent cross-workspace data access.

## 11.2 API Security

- Validate all incoming request data.
- Use Pydantic schemas.
- Apply request-size limits.
- Implement rate limiting.
- Protect sensitive endpoints.
- Avoid exposing stack traces or secrets.
- Configure CORS explicitly.
- Store secrets in environment variables.

## 11.3 SSRF Protection

Because ScoutRadar sends HTTP requests to user-provided URLs, Server-Side Request Forgery (SSRF) is a critical security risk.

Implement:

- Allow only HTTP and HTTPS schemes.
- Block localhost and loopback addresses.
- Block private and link-local IP ranges.
- Block cloud metadata endpoints.
- Resolve and validate DNS addresses.
- Revalidate addresses after DNS resolution.
- Validate redirect destinations.
- Prevent redirects to internal or prohibited destinations.
- Restrict unsupported ports.
- Apply request timeouts.
- Apply network-level outbound restrictions.

Never assume that validating a URL string alone prevents SSRF.

## 11.4 Data Protection

- Never commit `.env` files.
- Provide `.env.example`.
- Do not store plain-text passwords.
- Protect API keys.
- Avoid logging authorization headers.
- Use HTTPS in production.
- Apply appropriate data retention policies.

---

# 12. Testing Strategy

Testing should be integrated throughout development.

## 12.1 Backend Unit Tests

Test:

- Monitor validation.
- Check result classification.
- Response-time calculations.
- Uptime calculations.
- Incident creation conditions.
- Incident resolution conditions.
- Authorization rules.

## 12.2 Integration Tests

Test:

- User registration and login.
- Workspace creation.
- Monitor CRUD operations.
- Database persistence.
- Monitoring worker execution.
- Incident lifecycle.
- Notification creation.

Use a separate test database.

## 12.3 Monitoring Engine Tests

Simulate:

- HTTP 200.
- HTTP 404.
- HTTP 500.
- Connection failure.
- DNS failure.
- Timeout.
- Invalid URL.
- Redirects.
- Unexpected response codes.

Do not rely exclusively on external websites for tests. Use controlled mock HTTP endpoints.

## 12.4 Frontend Tests

Test:

- Forms.
- Dashboard rendering.
- Monitor creation.
- Monitor status changes.
- Incident actions.
- Error and loading states.

## 12.5 Performance and Load Testing

Use Locust or k6 when the core application is stable.

Measure:

- API response latency.
- Concurrent monitor execution.
- Database query performance.
- Worker throughput.
- Resource consumption.
- Error rates.

Record actual test results before making performance claims.

---

# 13. Deployment and DevOps

## 13.1 Local Development

Use Docker Compose for local infrastructure.

Initial services:

- PostgreSQL.
- FastAPI backend.
- Monitoring worker.

The frontend can run through its standard development server.

## 13.2 Environment Configuration

Create `.env.example` containing:

```env
APP_NAME=ScoutRadar
APP_ENV=development
DEBUG=true

DATABASE_URL=postgresql+asyncpg://postgres:password@localhost:5432/scoutradar

JWT_SECRET_KEY=replace_me
JWT_ALGORITHM=HS256

GEMINI_API_KEY=

FRONTEND_URL=http://localhost:5173
```

Add other variables only when required.

Never commit real credentials.

## 13.3 Deployment Strategy

Suggested initial hosting:

| Component | Hosting |
|---|---|
| Frontend | Vercel |
| FastAPI backend | Render or another suitable container host |
| Monitoring worker | Separate worker service |
| PostgreSQL | Neon |
| Source control | GitHub |
| CI/CD | GitHub Actions |

Check current free-tier limits before deployment.

Do not assume free hosting guarantees continuous monitoring or zero downtime.

## 13.4 CI/CD

Create GitHub Actions workflows for:

- Backend linting.
- Backend tests.
- Frontend linting.
- Frontend tests.
- Docker image build.
- Deployment after successful validation.

---

# 14. Documentation Requirements

Maintain documentation as the project evolves.

Create the following files:

```text
docs/
├── PRD.md
├── architecture.md
├── database-design.md
├── api-contracts.md
├── monitoring-engine.md
├── incident-lifecycle.md
├── security.md
├── testing-strategy.md
├── deployment.md
└── adr/
    ├── 001-modular-monolith.md
    ├── 002-postgresql.md
    └── 003-monitoring-scheduler.md
```

The main README should explain:

- What ScoutRadar does.
- Problem statement.
- Main features.
- Architecture.
- Technology stack.
- Local setup.
- Environment configuration.
- Database migrations.
- Testing.
- Deployment.
- Future roadmap.

Use architecture diagrams where they improve understanding.

Document important technical decisions through Architecture Decision Records (ADRs).

---

# 15. Phased Implementation Roadmap

Build the project incrementally.

Do not attempt to implement every feature simultaneously.

## Phase 0: Product Planning and Engineering Foundation

Tasks:

1. Review this project specification.
2. Inspect the existing repository, if available.
3. Identify missing technical decisions.
4. Finalize the initial MVP scope.
5. Create the repository structure.
6. Write PRD and architecture documentation.
7. Set up Git conventions.
8. Prepare the local development environment.

**Deliverables:**

- Initial repository.
- PRD.md.
- architecture.md.
- Initial folder structure.
- Development setup instructions.

Acceptance criteria:

- Project scope is documented.
- Architecture is understood.
- Local development prerequisites are established.

## Phase 1: Backend Foundation and Database

Tasks:

1. Initialize FastAPI.
2. Configure environment settings.
3. Set up PostgreSQL.
4. Configure SQLAlchemy.
5. Configure Alembic.
6. Create initial database models.
7. Implement database connection management.
8. Add health-check endpoint.
9. Configure logging.
10. Add Pytest and Ruff.

**Deliverables:**

- Running FastAPI backend.
- PostgreSQL connection.
- Initial migrations.
- Initial models.
- Automated tests.

Acceptance criteria:

- Application starts successfully.
- Database connection works.
- Migrations can be applied and rolled back.
- Health endpoint returns a successful response.
- Automated tests pass.

## Phase 2: Authentication and Monitor Management

Tasks:

1. Implement user registration.
2. Implement login.
3. Implement secure password hashing.
4. Add JWT authentication.
5. Create workspace management.
6. Implement workspace authorization.
7. Create monitor CRUD endpoints.
8. Add monitor validation.
9. Add pagination and filtering.
10. Test all endpoints.

**Deliverables:**

- Functional authentication.
- Workspace management.
- Monitor management APIs.
- API documentation.

Acceptance criteria:

- Users can register and log in.
- Users can create workspaces.
- Users can register and manage monitors.
- Users cannot access unauthorized workspace data.

## Phase 3: Monitoring Engine

Tasks:

1. Design the monitoring scheduler.
2. Implement due-monitor selection.
3. Implement safe task claiming.
4. Build asynchronous HTTP checks using HTTPX.
5. Implement timeout handling.
6. Classify check results.
7. Persist monitoring results.
8. Update monitor execution timestamps.
9. Handle worker failures.
10. Add monitoring engine tests.

**Deliverables:**

- Independent monitoring worker.
- Automated API health checks.
- Persisted check results.
- Monitoring execution logs.

Acceptance criteria:

- Registered monitors are checked automatically.
- Results are saved in PostgreSQL.
- Failed endpoints do not crash the worker.
- Multiple workers cannot accidentally execute the same scheduled check concurrently.

## Phase 4: Incident and Alert Management

Tasks:

1. Design incident lifecycle.
2. Implement consecutive-failure evaluation.
3. Implement incident creation.
4. Prevent duplicate incidents.
5. Implement incident acknowledgement.
6. Implement recovery detection.
7. Implement incident resolution.
8. Create incident event history.
9. Implement in-app notifications.
10. Add email notifications.

**Deliverables:**

- Incident engine.
- Incident management APIs.
- Notification module.
- Incident history.

Acceptance criteria:

- Repeated failures create incidents.
- Duplicate open incidents are prevented.
- Recovery resolves incidents.
- Incident activity is recorded chronologically.

## Phase 5: Frontend Development

Tasks:

1. Set up React and TypeScript.
2. Configure Tailwind CSS.
3. Create application layout.
4. Build authentication screens.
5. Build dashboard.
6. Build monitor management screens.
7. Build monitor detail pages.
8. Build incident management pages.
9. Integrate backend APIs.
10. Add loading and error states.
11. Add charts and historical metrics.
12. Make the UI responsive.

**Deliverables:**

- Functional web application.
- Dashboard.
- Monitor management interface.
- Incident management interface.

Acceptance criteria:

- Users can manage monitors through the UI.
- Dashboard reflects backend data.
- Historical metrics are visible.
- Incident actions work correctly.

## Phase 6: Analytics and Performance Improvements

Tasks:

1. Calculate uptime.
2. Calculate average latency.
3. Calculate P95 latency.
4. Calculate error rates.
5. Implement historical aggregation.
6. Optimize database queries.
7. Add indexes where needed.
8. Add retention policies.
9. Introduce caching only where useful.
10. Perform load testing.

**Deliverables:**

- Analytics APIs.
- Performance dashboards.
- Database optimization.
- Load-test report.

Acceptance criteria:

- Metrics are calculated consistently.
- Historical data can be queried efficiently.
- Performance characteristics are measured and documented.

## Phase 7: AI Incident Intelligence

Tasks:

1. Design incident context representation.
2. Integrate Gemini API.
3. Prepare incident evidence for AI analysis.
4. Add runbook document ingestion.
5. Implement document chunking.
6. Generate embeddings.
7. Implement semantic retrieval.
8. Build RAG-based investigation.
9. Add evidence references.
10. Add AI response evaluation.
11. Handle unavailable or failed AI services.

**Deliverables:**

- AI incident assistant.
- Runbook retrieval.
- Incident summaries.
- Evidence-based investigation reports.

Acceptance criteria:

- AI can summarize an incident using actual data.
- Responses identify their supporting evidence.
- The assistant distinguishes observations from hypotheses.
- The assistant does not invent root causes.

## Phase 8: Production Readiness

Tasks:

1. Complete security review.
2. Test SSRF protections.
3. Add rate limiting.
4. Verify workspace isolation.
5. Add frontend tests.
6. Complete backend integration tests.
7. Containerize services.
8. Configure GitHub Actions.
9. Deploy frontend.
10. Deploy backend.
11. Deploy monitoring worker.
12. Connect managed PostgreSQL.
13. Configure production logging.
14. Document deployment and recovery procedures.

**Deliverables:**

- Deployed ScoutRadar application.
- CI/CD pipelines.
- Security documentation.
- Test reports.
- Production setup guide.

Acceptance criteria:

- Application is deployed.
- Monitoring works in the deployed environment.
- Security protections are verified.
- Tests pass.
- Setup and deployment are documented.

---

# 16. MVP Scope and Feature Prioritization

Keep the first release focused.

| Feature | Priority | Release |
|---|---|---|
| User authentication | Critical | MVP |
| Workspace management | High | MVP |
| Monitor CRUD | Critical | MVP |
| Scheduled health checks | Critical | MVP |
| Check result storage | Critical | MVP |
| Incident detection | Critical | MVP |
| Incident recovery | Critical | MVP |
| Dashboard | Critical | MVP |
| Historical metrics | High | MVP |
| In-app notifications | High | MVP |
| Email alerts | Medium | MVP / Next |
| Advanced anomaly detection | Medium | Next |
| AI incident assistant | High | Next |
| RAG-based runbook retrieval | Medium | Next |
| Slack integration | Low | Future |
| Distributed tracing | Low | Future |
| Automatic remediation | Low | Future |

The MVP is complete when a user can register an API, monitor it automatically, view historical results, receive an incident notification and track recovery.

---

# 17. Instructions for Claude: How to Work on This Project

You are acting as a Senior Software Engineer, Backend Architect and Technical Lead responsible for helping plan and implement ScoutRadar.

Your goal is not simply to generate code. Your goal is to help build a maintainable, secure and properly engineered software product.

Follow these instructions throughout the project.

## 17.1 Understand Before Implementing

Before writing code:

1. Read this README completely.
2. Inspect the existing repository and its files.
3. Identify technologies already configured.
4. Identify missing components.
5. Understand the existing implementation before changing it.
6. Identify inconsistencies between the implementation and this specification.

Do not overwrite existing work without understanding it.

## 17.2 Identify Missing Decisions

Some project-specific details are not yet finalized:

- [Project domain or production URL]
- [Final branding and visual identity]
- [Initial deployment provider]
- [Authentication strategy details]
- [Notification provider]
- [Monitoring interval limits]
- [Historical data retention period]
- [AI model and embedding model selection]
- [Expected number of monitors]
- [Expected monitoring frequency and workload]

Identify these details when they become relevant.

For each missing decision:

1. Explain why the decision matters.
2. Recommend a sensible default.
3. State the assumptions.
4. Explain important trade-offs.
5. Ask only questions that materially affect implementation.

Do not block development for decisions that can safely use reasonable defaults.

Do not invent business requirements or claim that a feature exists before implementing it.

## 17.3 Implementation Principles

Follow these principles:

- Prefer simple, maintainable solutions.
- Use modular architecture.
- Avoid unnecessary abstractions.
- Avoid premature microservices.
- Avoid introducing dependencies without a clear reason.
- Use asynchronous processing where appropriate.
- Follow Python and TypeScript best practices.
- Use type hints.
- Validate all external inputs.
- Handle errors explicitly.
- Write tests alongside features.
- Use database migrations.
- Never hardcode secrets.
- Keep business logic out of API route handlers.
- Keep database operations separate from HTTP concerns.

## 17.4 Work in Small, Verifiable Milestones

For every development milestone:

1. Explain the objective.
2. Identify the files that need to be created or modified.
3. Explain the implementation approach.
4. Implement the feature.
5. Explain important code decisions.
6. Add automated tests.
7. Run the tests and report the actual results.
8. Update documentation.
9. Summarize completed work.
10. Identify the next milestone.

Do not claim tests passed unless they were actually executed successfully.

Do not generate the entire application in one response.

## 17.5 Engineering Documentation

Keep the following updated:

- README.md
- PRD.md
- architecture.md
- database-design.md
- api-contracts.md
- testing documentation
- ADRs

Whenever an architectural decision changes, document why.

## 17.6 Teaching and Knowledge Transfer

Explain important engineering concepts as they arise.

For example:

- Why use SQLAlchemy?
- Why use Alembic?
- Why separate the monitoring worker from FastAPI?
- How does asynchronous HTTP execution work?
- How do database transactions prevent duplicate incidents?
- How should scheduled jobs handle worker restarts?
- How do we protect the monitoring engine from SSRF?
- How do we calculate P95 latency?
- How should we structure an incident lifecycle?

The objective is to build the product while developing a strong understanding of professional software engineering.

---

# 18. First Task: Start the Project

Begin with **Phase 0: Product Planning and Engineering Foundation**.

Your first response should:

1. Summarize your understanding of ScoutRadar.
2. Review the specification for technical gaps or contradictions.
3. Identify the essential decisions required before implementation.
4. Recommend the initial repository structure.
5. Propose the first set of development tasks.
6. Define measurable acceptance criteria for Phase 0.

Then proceed to Phase 1.

**Important:** Do not jump directly into implementing the entire application. Work incrementally and make sure each milestone is functional, tested and documented.

---

# Final Product Vision

ScoutRadar should become more than an uptime checker.

It should be a reliable developer tool that helps engineers answer three important questions:

1. **What is broken?**  
   Identify unhealthy APIs and performance degradation.

2. **When and how did it happen?**  
   Understand the timeline, metrics and incident history.

3. **What should I investigate next?**  
   Use monitoring evidence and AI-assisted analysis to guide debugging.

Build the core monitoring system first. Make it reliable. Then make it intelligent.

**ScoutRadar: Catch issues early. Understand incidents faster. Build reliable software.**