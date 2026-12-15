# EquiTrack: Stock Portfolio Monitoring Service

EquiTrack provides stock search, watchlists, virtual portfolio transactions,
weighted-average holdings, price alerts, notifications, MongoDB persistence,
Docker, Jenkins and Kubernetes support.

## Run the complete mock-backed app
```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m dev.mock_server                              # http://localhost:5000  (in-memory data)
```
The mock catalog supports AAPL, INFY, TCS, RELIANCE, MSFT, AMZN, GOOGL, NVDA and TSLA.
These prices are simulated. The Docker Compose app also defaults to the mock provider and
is available at `http://localhost:5001`.

## Login and Google sign-in

The full Flask app (`app:create_app()`) now requires an account. Create a local email/password
account at `/auth/register`; your watchlist, portfolio, alerts and notifications are scoped to
that account. Existing records owned by `local-user` are intentionally not migrated or shared.

For a local full-app run, copy `.env.example` to `.env`, set a long random `SECRET_KEY`, and
ensure MongoDB is running and `MONGODB_URI` names the `equitrack` database. Then run:

```powershell
python -c "from app import create_app; create_app().run(host='127.0.0.1', port=5001)"
```

Google sign-in is optional until OAuth credentials are configured. In Google Cloud Console,
configure the OAuth consent screen, create an OAuth client ID for a Web application, and add:

- Authorized JavaScript origin: `http://localhost:5001`
- Authorized redirect URI: `http://localhost:5001/auth/google/callback`

Put the client ID and secret in `.env` as `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`.
Keep both values private. The app checks Google's verified email and uses OAuth state validation.
If the credentials are absent, email/password login remains available and the Google button is
not shown. For HTTPS deployments, set `SESSION_COOKIE_SECURE=true` and configure the exact
public callback URL in both Google Cloud Console and `GOOGLE_REDIRECT_URI`.

To use Alpha Vantage with Docker Compose, copy `.env.example` to `.env`, set
`ALPHA_VANTAGE_API_KEY`, `STOCK_DATA_PROVIDER=alpha` and `ENABLE_PRICE_OVERRIDE=false`,
then run `docker compose up --build`. Search for a symbol and use the exact symbol returned
by the provider; market-data availability and API limits depend on your Alpha Vantage plan.
Alpha Vantage currently documents 25 requests per day for its standard free service; each
search and quote/refresh request can consume a call. Restarting EquiTrack does not reset that
provider quota. Provider error messages are surfaced in the app so access restrictions and
quota exhaustion can be distinguished. See [Alpha Vantage support](https://www.alphavantage.co/support/).
The Alpha Vantage provider now reuses search metadata and avoids an extra provider lookup
after a price refresh.

For the in-memory demo, run `python -m dev.mock_server` and open
`http://localhost:5000`. To force a simulated refresh price, for example:
`curl -X POST localhost:5000/api/stocks/AAPL/refresh -H "Content-Type: application/json" -d '{"price": 2005}'`.

## Tests and lint
```bash
python -m pytest -v
flake8 app tests dev
```

GitHub Actions runs lint and the pytest suite on pull requests and pushes to
`main`. Pull-request checks run without live market-data credentials; test
reports are uploaded as workflow artifacts.

## Docker
```bash
cp .env.example .env     # set SECRET_KEY; add provider and optional Google credentials
docker compose up --build
```

## Kubernetes (Minikube)
```bash
minikube start
docker build -t equitrack:v1 . && minikube image load equitrack:v1
kubectl create secret generic equitrack-secrets \
  --from-literal=ALPHA_VANTAGE_API_KEY=<key> \
  --from-literal=SECRET_KEY=<random-secret> \
  --from-literal=MONGODB_URI=mongodb://mongo:27017/equitrack
kubectl apply -f k8s/
kubectl set image deployment/equitrack-app app=equitrack:v1
minikube service equitrack-service
```

## Jenkins
Create a pipeline job from this repo's `Jenkinsfile`. Add a *Secret text* credential with id `alpha-vantage-key`.
Also add a *Secret text* credential named `equitrack-secret-key`. Google OAuth can be enabled in
Kubernetes by adding `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` to the `equitrack-secrets`
Secret and setting `GOOGLE_REDIRECT_URI` in `k8s/configmap.yaml` to the public callback URL.
The agent needs Python 3, Docker, `kubectl` and `minikube` on its PATH.
## Local run requirements

Running the real Flask application with `app:create_app()` requires a
reachable MongoDB instance. Set `MONGODB_URI` in `.env` before starting it.

For an in-memory demo that does not require MongoDB, use:

    python -m dev.mock_server
