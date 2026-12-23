# VeriPlace

Campus placements backed by proof. Students prove skills, officers publish rules they can defend,
and recruiters search verified skills without seeing names. Built from
`docs/veriplace_blueprint_v4.1.md`.

## Start it on Windows (no Docker, no Node.js)

Open this folder in Antigravity or any terminal and run:

```powershell
.\run.bat
```

The first run needs internet and downloads what it needs (a few hundred MB) as Python packages. Then the website opens at
http://localhost:3000. Keep the terminal open; Ctrl+C stops it. `.\run.bat --reset` deletes the demo data and loads it afresh.

### What needs Docker

Unknown code runs only inside Docker's isolation, so in this mode the app refuses it instead of running it unprotected:

- **Verify SQL** accepts the answer pattern under "Five-minute demo", written as shown there. A differently written
  query gets a message that Docker is needed, even if it is right.
- Verifying your own Python or JavaScript function is refused, and mock drive coding answers are not graded.

Everything else works the same.

## Start it online (GitHub Codespaces, every feature)

Put this folder in a GitHub repository. On its page choose Code, Codespaces, Create codespace. The first start
takes several minutes, then the website opens in your browser. If it does not, open port 3000 from the Ports tab.
Keep port 3000 private unless you want anyone with the link to enter: demo sign-in has no passwords. Stop the
codespace when you finish, because it uses your GitHub allowance while it runs.

## Start it on Windows with Docker (every feature)

Install and open Docker Desktop, and install [uv](https://docs.astral.sh/uv/) and Node.js 20 or newer. Then, in this folder:

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

It creates `.env`, starts the database, loads the demo data, builds the web app and opens
http://localhost:3000. Add `-ResetDemo` to delete the demo database and load it afresh.

On macOS or Linux: `cp .env.example .env`, then `make up migrate seed web-build`, then `make api` and
`make web` in two terminals. API docs are at http://localhost:8000/docs.

If port 5432 is taken, add `POSTGRES_PORT=5433` to `.env` and change the port in both database URLs.

## Five-minute demo

Figures are for freshly loaded data.

1. **Officer.** Overview, then Drives, then CloudNova Labs. 30 students qualify and the fairness check
   fails at 0.17. Move the CGPA slider and watch the counts change. Publishing with a failing ratio needs a
   written reason. Open the audit trail and press Verify chain.
2. **Student: Rahul Sharma.** FinStack is closed because SQL is not verified. Choose Verify SQL and
   change the query using the city and limits **in the task on screen** (they change each time):

   ```sql
   SELECT c.name, SUM(o.amount) AS total
   FROM customers c
   JOIN orders o ON o.customer_id = c.id
   WHERE c.city = 'CITY' AND o.status = 'PAID'
   GROUP BY c.id, c.name
   HAVING COUNT(o.amount) >= MIN_ORDERS AND SUM(o.amount) >= MIN_TOTAL
   ORDER BY total DESC, c.id;
   ```

   Submit, then explain the line it asks about in at least 12 words, using a word from that line. FinStack opens.
3. **Student under 18.** Everything is locked until the officer records a guardian's consent.
4. **Recruiter.** Filter by SQL, open a candidate, shortlist, then turn blind mode off to see the name.
5. **Faculty mentor.** First send work as Rahul from Verify a skill, CAD Modelling. Then co-sign it here.
6. **Admin of another college.** None of the first college's records are visible.

## Accounts

The login page has three ways in: log in, create an account, or enter as a demo role. A new account is a request.
Each role gives different proof, and an officer of the chosen college decides under Approvals, New accounts.

| Role | Proof asked for |
| :--- | :--- |
| Student | Roll number, branch, graduation year, date of birth, CGPA, backlogs, gender, category |
| T&P officer | Employee ID, designation, appointment letter number, office phone, college page |
| Faculty mentor | Employee ID, department, designation, college page |
| Recruiter | Company name, job title, company website (must match the email address), professional profile |
| College admin | Employee ID, designation, AISHE code, authorisation letter number |

Everyone except students needs a college or company email address. To try it, create an account for VPPCOE & VA, enter as
the demo T&P officer, approve it, then log in.

## Checks

| Command | What it covers |
| :--- | :--- |
| `make test` | API, tenant isolation, consent, audit chain, sandbox. Uses its own database |
| `make lint` | Ruff, schema drift, TypeScript, ESLint |
| `make e2e` | Browser flows, page widths, failure states. Needs `make web-build` and `npx playwright install chromium` in `apps/web`. Uses its own database |

Without `make`, run the commands listed in `Makefile`.

## How it is put together

- `apps/api`: FastAPI and PostgreSQL. The API signs in to the database as `veriplace_app`, which cannot bypass
  row-level security; only migrations and seeding use the admin URL.
- `apps/web`: Next.js. The browser never sees the session token; the web server keeps it in an httpOnly cookie.
  Set `API_URL` if the API is not at `http://127.0.0.1:8000/api/v1`.
- Submitted code runs in Docker with no network, a read-only disk, no privileges, and memory and time limits.
- Agents only write proposals. An officer's decision is what changes a record.
- After changing an API schema, export `openapi.json` and run `npm run types` in `apps/web`.

## Limits to know about

- All people, scores and outcomes are synthetic.
- The "68%" forecast is the average readiness score from a weighted formula. A LightGBM model takes over only after
  200 recorded outcomes; there are none in the demo.
- Agents and grading use built-in rules (`MOCK_LLM=true`). Gemini support exists but has not been tested against the live service.
- GitHub import, automatic renewal from new commits, and the 15-minute baseline diagnostic are not built.
- Redis is started but not used yet.
- The audit chain shows edits to individual entries. Someone with full database control could rebuild the whole chain.
- Demo sign-in has no passwords, so while it is on anyone can enter as the demo officer and approve accounts.
  Set `DEMO_MODE=false` anywhere real.
- No email is sent: addresses are not confirmed, and there is no password reset. VeriPlace does not check proof itself;
  the officer must. A new college's first officer has to be added to the database by hand.
- Designed for the DPDP Act 2023 and Rules 2025, but not certified. Get legal review before real use.
