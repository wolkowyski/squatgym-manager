<div align="center">

<img src="docs/img/logo.svg" alt="A bar that gets its plates one by one" width="120">

# SquatGym Manager

**It runs a gym with two branches: who can come in, who owes, what is given today and what is left in the kiosk.**

A web app for the front desk, the teachers, the office and the members.<br>FastAPI, PostgreSQL and React, in one Docker image. The interface is in Spanish.

<a href="#on-windows"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/en/download-windows-dark.svg"><img src="docs/img/en/download-windows-light.svg" alt="Run on Windows" height="46"></picture></a>
<a href="#on-linux-and-macos"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/en/download-linux-dark.svg"><img src="docs/img/en/download-linux-light.svg" alt="Run on Linux" height="46"></picture></a>

<a href="https://github.com/wolkowyski/squatgym-manager/releases/latest"><img src="https://img.shields.io/github/v/release/wolkowyski/squatgym-manager?style=flat-square&color=2f81f7&label=version" alt="version"></a>
<a href="https://github.com/wolkowyski/squatgym-manager/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/wolkowyski/squatgym-manager/ci.yml?branch=main&style=flat-square&label=tests" alt="tests"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-6e7681?style=flat-square" alt="license: MIT"></a>

<img src="https://img.shields.io/badge/Python%203.15-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.15">
<img src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI">
<img src="https://img.shields.io/badge/PostgreSQL%2016-4169E1?style=flat-square&logo=postgresql&logoColor=white" alt="PostgreSQL 16">
<img src="https://img.shields.io/badge/SQLAlchemy-D71F00?style=flat-square&logo=sqlalchemy&logoColor=white" alt="SQLAlchemy">
<img src="https://img.shields.io/badge/React%2019-087EA4?style=flat-square&logo=react&logoColor=white" alt="React 19">
<img src="https://img.shields.io/badge/TypeScript-3178C6?style=flat-square&logo=typescript&logoColor=white" alt="TypeScript">
<img src="https://img.shields.io/badge/Mantine-1C7ED6?style=flat-square&logo=mantine&logoColor=white" alt="Mantine">
<img src="https://img.shields.io/badge/pytest-0A9EDC?style=flat-square&logo=pytest&logoColor=white" alt="pytest">
<img src="https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white" alt="Docker">
<img src="https://img.shields.io/badge/GitHub%20Actions-2088FF?style=flat-square&logo=githubactions&logoColor=white" alt="GitHub Actions">

**English** · [Español](README.es.md)

[The problem](#-the-problem) &nbsp;·&nbsp;
[What it does](#-what-it-does) &nbsp;·&nbsp;
[Installation](#-installation) &nbsp;·&nbsp;
[Features](#-features) &nbsp;·&nbsp;
[How it works](#-how-it-works) &nbsp;·&nbsp;
[From the requirements to the code](#-from-the-requirements-to-the-code) &nbsp;·&nbsp;
[Limits](#-limits)

<picture>
  <source media="(max-width: 600px)" srcset="docs/img/entry-phone.webp">
  <img src="docs/img/entry.webp" alt="The entry screen says in red that Santiago cannot come in because he owes a month. He pays it on his phone, his card says that he can come in, and the entry screen turns green" width="100%">
</picture>

<sub>Santiago owes a month and cannot come in. He pays on his phone, and the same screen lets him pass.</sub>

</div>

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/problem-dark.svg"><img src="docs/img/icons/problem-light.svg" alt="" width="26" align="absmiddle"></picture> The problem

SquatGym has two branches and no system: attendance, payments and classes are kept on paper and in Google Drive. In the [interviews](docs/tpi-2025), its owners said what that costs them:

| <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/lock-dark.svg"><img src="docs/img/icons/lock-light.svg" alt="" width="36" align="absmiddle"></picture><br>Who can come in? | <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/branch-dark.svg"><img src="docs/img/icons/branch-light.svg" alt="" width="36" align="absmiddle"></picture><br>Two branches, two records | <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/bars-dark.svg"><img src="docs/img/icons/bars-light.svg" alt="" width="36" align="absmiddle"></picture><br>No numbers |
|:---:|:---:|:---:|
| Payments are written down by hand and nobody controls who comes in, so at the door it is not known who owes. | What happens in one does not show in the other. Putting it together is one more job. | There is no control of the places in each class, and no reports on payments, attendance or the machines that break. |

It is a fictional case that the course of Systems Analysis gave to its students. The project ended with the requirements; this is the system.

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/what-dark.svg"><img src="docs/img/icons/what-light.svg" alt="" width="26" align="absmiddle"></picture> What it does

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/img/en/account-phone-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/img/en/account-phone-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/en/account-dark.svg">
  <img src="docs/img/en/account-light.svg" alt="An account is up to date or in arrears. It goes into arrears when the 10th passes without a payment, and comes back when every month owed is paid. Up to date, the member comes in; in arrears, they stay out and the screen says how much they owe" width="100%">
</picture>

Everything turns around that question at the door. Each person sees only what their job needs:

| Role | What they do |
|---|---|
| **Management** | Compare both branches and periods, reports, users, audit log |
| **Branch manager** | Schedule classes, staff and their hours, tasks, restock orders, coupons, void a payment |
| **Secretary** | Members and their documents, payments with a PDF receipt, kiosk, messages |
| **Floor advisor** | The entry, the hours of the staff, broken machines |
| **Teacher** | Their schedule, the attendance and the plan of each class |
| **Maintenance** | The record of each machine, its incidents, service and warranty |
| **Member** | Their card, their account, online payment, a place in a class, health declaration |

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/install-dark.svg"><img src="docs/img/icons/install-light.svg" alt="" width="26" align="absmiddle"></picture> Installation

You need [Docker](https://www.docker.com/products/docker-desktop/). The image is already built, and the demo comes with six months of data.

### On Windows

With Docker Desktop open, in PowerShell:

```powershell
git clone https://github.com/wolkowyski/squatgym-manager.git
cd squatgym-manager
docker compose up -d --wait
start http://localhost:8000
```

### On Linux and macOS

```bash
git clone https://github.com/wolkowyski/squatgym-manager.git
cd squatgym-manager
docker compose up -d --wait
```

Open [localhost:8000](http://localhost:8000) and pick a user from the list. All of them have the password `squatgym`:

`gerencia` · `encargado` · `secretaria` · `asesor` · `profesora` · `mantenimiento` · `socio`

If something else uses port 8000, set another one first: `$env:PORT=8010` in PowerShell, or `export PORT=8010`. `docker compose down -v` stops everything and deletes the database.

<details>
<summary><b>With your own data</b></summary>

| What it controls | Default |
|---|---|
| The PostgreSQL database<br>`DATABASE_URL` | the one of Compose |
| Public users and secret, only for the demo<br>`DEMO_MODE` | `false` |
| Signs the sessions: a random text of 32 characters or more. Without it, the app does not start<br>`JWT_SECRET` | none |
| Loads the demo if the database is empty<br>`SEED_DEMO` | `false` |
| Day of the month when the fee is due<br>`FEE_DUE_DAY` | `10` |
| Days that a member in arrears can still come in<br>`DEBT_GRACE_DAYS` | `0` |
| Surcharge of an overdue month, in percent. The demo uses 10<br>`LATE_FEE_PERCENT` | `0` |

[`render.yaml`](render.yaml) prepares the same image for [Render](https://render.com) with an external PostgreSQL. For a backup: `pg_dump "$DATABASE_URL" -Fc -f squatgym.dump`.

</details>

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/features-dark.svg"><img src="docs/img/icons/features-light.svg" alt="" width="26" align="absmiddle"></picture> Features

### How are the two branches doing?

<picture>
  <source media="(max-width: 600px)" srcset="docs/img/dashboard-phone.webp">
  <img src="docs/img/dashboard.webp" alt="The dashboard: a bar loaded with one plate for each activity, bigger the more members it has; the figures of each branch with their change; the hours when people come, and the demand of each class" width="100%">
</picture>

The members of each branch are drawn as a loaded bar, with one plate for each activity. Every figure says how much it changed from the period before, and the grid shows at what time people come, to decide the shifts. Below are the classes that fill up and the ones that hardly anybody takes.

### Can members do it on their own?

<picture>
  <source media="(max-width: 600px)" srcset="docs/img/portal-phone.webp">
  <img src="docs/img/portal.webp" alt="Four screens of the portal on a phone: the card with its barcode, the schedule with the button to take a place, the attendance and the health declaration" width="100%">
</picture>

The barcode of the card is their ID, so any reader types it in the entry screen. From the same place they pay, take a place in a class and fill in the health declaration that the front desk used to ask for on paper.

### What if two people sell the last one?

<picture>
  <source media="(max-width: 600px)" srcset="docs/img/sale-phone.webp">
  <img src="docs/img/sale.webp" alt="A sale at the kiosk: four products, a coupon that takes 10 % off, the message with the total, and the sales of the day by way of paying" width="100%">
</picture>

One sale goes through and the other one gets a clear message: each sale locks the stock it touches. The same happens with the last place of a class, a room at the same hour and a payment sent twice. The sales of each shift are added up by way of paying, to close the till. If the shelf does not match the system, whoever counts it fixes the stock and the managers hear of the difference.

### Who came to class?

<picture>
  <source media="(max-width: 600px)" srcset="docs/img/classes-phone.webp">
  <img src="docs/img/classes.webp" alt="The week of classes by hour, with how full each one is; then one class, where the attendance is marked and saved" width="100%">
</picture>

The week shows how full each class is. The teacher marks who came and prepares the exercises. If the teacher is missing, the list says who is free at that hour, and the members who had a place get a notice of any change.

### What does somebody who is not a member yet see?

<picture>
  <source media="(max-width: 600px)" srcset="docs/img/cover-phone.webp">
  <img src="docs/img/cover.webp" alt="The cover of the gym: two branches, four activities and the classes of the week, and below what each activity costs and its days" width="100%">
</picture>

The activities, their prices, their days and the two addresses, as they are in the system today. The office can put a photo of its own on each activity and on each product of the kiosk; until then, each one has a drawing.

### Can it look different?

<picture>
  <source media="(max-width: 600px)" srcset="docs/img/group-phone.webp">
  <img src="docs/img/group.webp" alt="The dashboard in the HexaCode look: a bar across the top, white sheets with round corners and titles in two tones" width="100%">
</picture>

This is *HexaCode*, the design that the group drew for its [prototype](https://github.com/wolkowyski/SquatGym), the first version of this gym. There are six more:

<picture>
  <source media="(max-width: 600px)" srcset="docs/img/looks-phone.webp">
  <img src="docs/img/looks.webp" alt="The same page in the other six looks: petrol, iron with red, chalk with a light menu, navy, rubber with yellow and bronze" width="100%">
</picture>

Each person picks one, light or dark, and their browser remembers it. *Hierro* is the original. Red for what is wrong and the colors of the activities stay the same in all of them.

<table><tr><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/report-dark.svg"><img src="docs/img/icons/report-light.svg" alt="" width="22" align="absmiddle"></picture> &nbsp;<b>Eleven&nbsp;reports</b></td><td>Attendance, payments, who owes, sales, staff and more, to Excel or PDF.</td></tr><tr><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/activity-dark.svg"><img src="docs/img/icons/activity-light.svg" alt="" width="22" align="absmiddle"></picture> &nbsp;<b>Notices</b></td><td>Fees and certificates about to end, members who stopped coming, low stock, warranties, and a machine that breaks often.</td></tr><tr><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/terminal-dark.svg"><img src="docs/img/icons/terminal-light.svg" alt="" width="22" align="absmiddle"></picture> &nbsp;<b>Search</b></td><td>Ctrl+K finds a member or a page from anywhere, with or without accents.</td></tr><tr><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/notes-dark.svg"><img src="docs/img/icons/notes-light.svg" alt="" width="22" align="absmiddle"></picture> &nbsp;<b>Audit&nbsp;log</b></td><td>Who changed what, with the value before and after.</td></tr><tr><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/lock-dark.svg"><img src="docs/img/icons/lock-light.svg" alt="" width="22" align="absmiddle"></picture> &nbsp;<b>Passwords</b></td><td>After five wrong ones there is a wait, and a temporary one can only be changed.</td></tr></table>

<details>
<summary><b>A member, a machine and the dark theme</b></summary>

<picture>
  <source media="(max-width: 600px)" srcset="docs/img/member-phone.webp">
  <img src="docs/img/member.webp" alt="The page of a member: cannot come in, owes 24200 pesos with the surcharge, the last twelve months as plates and their payments" width="100%">
</picture>

<picture>
  <source media="(max-width: 600px)" srcset="docs/img/machine-phone.webp">
  <img src="docs/img/machine.webp" alt="A treadmill out of service, with its three incidents and its maintenance" width="100%">
</picture>

<picture>
  <source media="(max-width: 600px)" srcset="docs/img/dashboard-dark-phone.webp">
  <img src="docs/img/dashboard-dark.webp" alt="The dashboard in the dark theme" width="100%">
</picture>

</details>

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/how-dark.svg"><img src="docs/img/icons/how-light.svg" alt="" width="26" align="absmiddle"></picture> How it works

One container has everything: FastAPI serves the API and the built React app. Each route names the permission it needs, and all of them are in [`permissions.py`](backend/app/permissions.py). The rules live apart from HTTP, in [`services/`](backend/app/services), so they are tested on their own.

### An online payment

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/img/en/payment-phone-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/img/en/payment-phone-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/en/payment-dark.svg">
  <img src="docs/img/en/payment-light.svg" alt="The API locks the row of the member, reads the months owed, charges the card, saves one payment for each month and releases the lock. A second request of the same debt waits and finds nothing to pay" width="100%">
</picture>

### The main tables

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/img/en/tables-phone-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/img/en/tables-phone-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/en/tables-dark.svg">
  <img src="docs/img/en/tables-light.svg" alt="The central tables. A member has payments, entries and enrolments; a class has an activity, a teacher and enrolments; each branch has its employees and its stock of each product" width="100%">
</picture>

These are ten of the 32 tables in [`models.py`](backend/app/models.py). A partial unique index allows only one valid payment for each member and month, so a payment that was voided can be entered again.

<details>
<summary><b>The rules of the fee</b></summary>

- The fee of each month is due on the 10th. The first one is due on the day the member joins, if that is later.
- A month is overdue when its due date passed and it has no valid payment. One overdue month blocks the entry.
- The account has two states, up to date and in arrears, written with the State pattern of the [2026 design](docs/diseno-2026). The state is not stored: it is worked out from the payments, so the two can never disagree.
- Whoever leaves and comes back starts again: the months away are not charged.
- The day is the one of Argentina, even if the server runs in another time zone.

</details>

<details>
<summary><b>How the code is organized</b></summary>

```text
backend/app/
  routers/        the API, one file for each part of the gym
  services/       fees, account, entry, coupons, reports, notices, PDF
  models.py       32 tables, each one with the requirement it stores
  permissions.py  what each role can do
  seed.py         the demo data
backend/alembic/  migrations
backend/tests/    against a real PostgreSQL
frontend/src/     React, one file for each page
docs/             requirements, design, model and traceability
```

</details>

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/report-dark.svg"><img src="docs/img/icons/report-light.svg" alt="" width="26" align="absmiddle"></picture> From the requirements to the code

The requirements were written before the code, in three university projects (UTN FRRe). The [traceability matrix](docs/trazabilidad.md) links each one to the code that does it and the test that checks it: of 84, **75 are done, 7 partly and 2 were left out**.

| Work | Who |
|---|---|
| [Interviews and requirements](docs/tpi-2025), IEEE 830, 2025 | Group 7 of Systems Analysis |
| [Use cases, State pattern, reports and prototype](docs/diseno-2026), 2026 | HexaCode, Systems Design |
| [Model](docs/modelo.md), code and tests, 2026 | [Braian Wolkowyski](https://github.com/wolkowyski), member of both groups |

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/limits-dark.svg"><img src="docs/img/icons/limits-light.svg" alt="" width="26" align="absmiddle"></picture> Limits

- **No real money.** The bank is simulated: `4242 4242 4242 4242` is approved and `4000 0000 0000 9995` has no funds. Only the last four digits are kept.
- **No real messages.** WhatsApp and e-mail go to an outbox with their recipients.
- **No online demo.** It is ready for Render, but today the way to try it is Docker.
- **A branch manager can change classes and staff of both branches.** Their reports, restock orders and notes are only for their own.

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/dev-dark.svg"><img src="docs/img/icons/dev-light.svg" alt="" width="26" align="absmiddle"></picture> Contributing

```bash
docker compose up -d db                 # PostgreSQL on port 5433
cd backend
python -m venv .venv
source .venv/bin/activate               # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
export DEMO_MODE=true                   # Windows: $env:DEMO_MODE="true"
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload           # the API; its docs are in /docs

cd ../frontend                          # in another terminal
npm ci
npm run dev                             # the web, on port 5173
```

`python -m pytest` runs 161 tests against a real PostgreSQL in about 12 seconds: each requirement, each role, the hours around midnight and the requests that arrive together. `npm run test:pages` opens every page with every role on a computer and on a phone, and the main ones in each look, and fails if something breaks, does not fit or is hard to read. `ruff check .` and `npm run lint` also limit the size of the functions. GitHub Actions repeats all of it, builds the image and waits for it to answer.

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/license-dark.svg"><img src="docs/img/icons/license-light.svg" alt="" width="26" align="absmiddle"></picture> License

[MIT](LICENSE) © 2026 Braian Leonel Wolkowyski, for the code.

The license does not cover the university projects: [`docs/tpi-2025`](docs/tpi-2025) belongs to Group 7 of Systems Analysis (2025), and [`docs/diseno-2026`](docs/diseno-2026) to HexaCode, of Systems Design (2026).

<sub>The pictures were recorded from the running app. The people and their data are invented.</sub>
