# Software Requirements Specification: EquiTrack

## 1. Purpose and scope

EquiTrack is a web application for searching supported stocks, maintaining a
virtual portfolio and watchlist, and receiving notifications when a saved
price alert is met. It is an educational project-management and DevOps
micro-project; it does not place trades or provide investment advice.

The application consists of a Flask REST backend, a browser-based single-page
frontend, MongoDB persistence, and a configurable market-data provider. The
repository also contains Docker, Jenkins, and Kubernetes deployment
configuration.

## 2. Users and operating environment

### User classes

- **Registered investor:** signs in with an email/password account or a
  configured Google OAuth account; manages their own watchlist, portfolio,
  alerts, and notifications.
- **Demonstrator/developer:** runs the app locally or uses the mock provider
  to test the application without consuming live-provider requests.
- **Operator:** configures secrets, database access, CI, containers, and
  deployment infrastructure.

### Environment

- Modern desktop or mobile browser with JavaScript enabled.
- Flask application and MongoDB database reachable over the configured
  network.
- Optional external market-data provider credentials. Mock mode is available
  for offline demonstrations.
- Docker, Jenkins, and Kubernetes/Minikube are optional deployment tools and
  are not required for local development.

## 3. Functional requirements

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-01 | Account registration and sign-in | A user can register with a valid email and strong password, sign in, and sign out. Passwords are stored as hashes. |
| FR-02 | Google authentication | When OAuth credentials are configured, a user can authenticate using a verified Google identity. If credentials are absent, local authentication remains usable. |
| FR-03 | Account data isolation | Portfolio, watchlist, alert, and notification operations are scoped to the signed-in user. Existing `local-user` demo data is not automatically transferred. |
| FR-04 | Stock search and details | A signed-in user can search the configured provider/catalog and view symbol, name, exchange, currency, latest available price, timestamp, and source when available. |
| FR-05 | Watchlist management | A user can add a valid symbol, view saved symbols, and remove their own entries. Duplicate additions are rejected. |
| FR-06 | Virtual portfolio | A user can record buys and sells, view holdings and transaction history, and see weighted-average cost and realized/unrealized results. Selling more shares than owned is rejected. |
| FR-07 | Price alerts | A user can create `ABOVE` or `BELOW` threshold alerts, edit, reset, list, and delete their own alerts. |
| FR-08 | Alert notifications | After a successful price refresh, a matching active alert generates one notification. Repeated refreshes do not duplicate a triggered alert. |
| FR-09 | Dashboard | A user can review their portfolio summary, watchlist, active alerts, and recent notifications. |
| FR-10 | Market data fallback | If a provider request fails and a saved quote exists, the app may display it as cached and must indicate the provider issue; it must not present cached data as a fresh quote. |
| FR-11 | Health endpoints | `/health` reports process liveness and `/ready` reports whether MongoDB can be reached. |

## 4. Non-functional requirements

| ID | Requirement |
|---|---|
| NFR-01 | Security: keep API keys, OAuth secrets, and Flask session secret out of source control and container images. |
| NFR-02 | Security: protect form/API state-changing requests against CSRF and use secure session-cookie settings appropriate to the deployment scheme. |
| NFR-03 | Privacy: user-owned records must not be readable or mutable by another authenticated account. |
| NFR-04 | Reliability: invalid prices and invalid alert input are rejected; concurrent refreshes must not create duplicate alert notifications. |
| NFR-05 | Data clarity: displayed prices identify currency, source, timestamp, and cached status where applicable. Mixed-currency portfolio amounts are displayed separately rather than added as if they shared a currency. |
| NFR-06 | Testability: provider, service, repository, API, and integration behavior can be validated with automated tests without live market-data credentials. |
| NFR-07 | Deployability: application dependencies are declared and the app can be containerized; Kubernetes probes reflect app and database readiness. |
| NFR-08 | Usability: responsive pages provide clear validation/errors, keyboard focus, and useful empty states. |

## 5. Business rules and constraints

1. A portfolio is virtual; EquiTrack does not execute trades.
2. `ABOVE` triggers when the quote is greater than or equal to its target;
   `BELOW` triggers when it is less than or equal to its target.
3. An alert triggers once until reset or edited.
4. Market-data freshness and request limits depend on the selected provider
   and account. A successful API response is not a guarantee of exchange
   real-time data.
5. The configured provider catalog is not a complete list of all exchange
   securities.
6. User-owned data is isolated by authenticated user ID. Stock catalog and
   price snapshots are shared market data.
7. Google sign-in requires a Google OAuth Web client and an exact registered
   callback URI.

## 6. Main use cases

### Manage watchlist

1. User signs in and opens **Find stocks** or **Watchlist**.
2. User searches for a symbol and selects a result.
3. User adds it to the watchlist.
4. The system validates the symbol and saves the entry for that user.

### Create and trigger a price alert

1. User creates an alert for a symbol, condition, and positive target.
2. User refreshes the quote (or refreshes a watched symbol).
3. The system stores a successful quote and evaluates active alerts for the
   requesting user.
4. A matching alert is atomically marked triggered and one notification is
   saved for that user.

### Record a virtual transaction

1. User records a buy or sell for a supported symbol, positive integer
   quantity, and positive price.
2. The system validates ownership and quantity constraints.
3. The system updates the holding and records the transaction.
4. The portfolio view shows cost basis, latest available valuation, and
   profit/loss in each holding's currency.

## 7. Verification and traceability

Automated tests cover input validation, user isolation, portfolio calculations,
alert triggering/duplicate prevention, provider request behavior, and API
integration. Run:

```powershell
python -m pytest -q
python -m flake8 app tests dev
```

For project submission, map Jira stories to the FR/NFR IDs above and retain
evidence of reviewed GitHub pull requests, successful Jenkins runs, Docker
image tags, Kubernetes pod/service status, and the working application.

## 8. Out of scope

- Real-money trading, brokerage integration, or investment recommendations.
- Guaranteed real-time quotes without a provider plan that grants the required
  market-data entitlement.
- Email/SMS delivery of alert notifications.
- Automatic migration or merging of legacy `local-user` records into
  registered accounts.
