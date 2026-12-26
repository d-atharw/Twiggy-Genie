
# Twiggy Genie

An MCP-powered AI food ordering platform built for India AI Open — AccioJob, Round 2, AI Engineer Build Challenge.

Twiggy Genie allows users to discover, customize, and order food through natural-language conversations while respecting dietary preferences, allergies, budgets, and delivery time constraints.

## Live Deployment

- Web Application: https://twiggy-genie-p3j1.onrender.com
- MCP Endpoint: https://twiggy-genie-p3j1.onrender.com/mcp
- API Documentation: https://twiggy-genie-p3j1.onrender.com/docs
- Health Check: https://twiggy-genie-p3j1.onrender.com/health

## Features

- Natural-language food ordering powered by Gemini.
- 120 restaurants and 3,000 dishes across six Indian cities.
- User registration, authentication, and personalized profiles.
- Vegetarian, non-vegetarian, Jain, and eggetarian preferences.
- Allergen-aware restaurant and dish recommendations.
- Budget, cuisine, spice level, and delivery ETA filtering.
- Multi-turn conversations and cart modifications.
- Live shopping cart with order previews.
- Explicit user confirmation before order placement.
- Simulated order lifecycle and cancellation.
- Readable MCP tool-call activity.
- Code-enforced dietary, allergen, and checkout guardrails.
- Remote MCP connectivity through Streamable HTTP.

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | React, Vite |
| Backend | Python, FastAPI |
| Database | PostgreSQL, Neon |
| ORM | SQLAlchemy |
| AI Model | Gemini 3.5 Flash-Lite |
| AI Integration | Google GenAI SDK |
| MCP Server | Official Python MCP SDK |
| Authentication | JWT Bearer Tokens |
| Deployment | Docker, Render |
| Testing | Pytest, MCP Inspector |

## Architecture

The application consists of three primary components:

1. Twiggy Commerce API: manages restaurants, menus, users, carts, and orders.
2. Twiggy MCP Server: exposes authenticated commerce tools to external AI assistants.
3. Genie Web Agent: uses Gemini and the same MCP tools to perform conversational ordering.

See [ARCHITECTURE.md](ARCHITECTURE.md) for the detailed architecture and design decisions.

## MCP Tools

| Tool | Description |
|---|---|
| search_restaurants | Find suitable restaurants and dishes |
| get_menu | Retrieve a restaurant's menu |
| add_to_cart | Manage items and quantities in the cart |
| view_cart | Retrieve the current user's cart |
| preview_order | Validate the cart and generate a confirmation ID |
| place_order | Place an order using a valid confirmation ID |
| track_order | Retrieve an order's current status |
| cancel_order | Cancel an eligible order |

All MCP tools operate within the authenticated user's context.

## Connecting an External MCP Client

Endpoint:

https://twiggy-genie-p3j1.onrender.com/mcp

Transport: Streamable HTTP

Authentication: Bearer token

### Generate an Evaluation Token

The evaluation endpoint creates a fresh user with the supplied profile.

POST /api/eval/token

Example request body:

```json
{
  "diet": "veg",
  "allergens": ["peanut"],
  "city": "Bengaluru",
  "budget": 500
}
```

Example PowerShell request:

```powershell
$base = "https://twiggy-genie-p3j1.onrender.com"

$response = Invoke-RestMethod `
  -Uri "$base/api/eval/token" `
  -Method POST `
  -ContentType "application/json" `
  -Body '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'

$token = $response.token
```

The endpoint returns a JSON object containing the token.

Configure the MCP client with the following HTTP header:

```
Authorization: Bearer YOUR_TOKEN
```

### MCP Inspector

Start MCP Inspector:

```bash
npx @modelcontextprotocol/inspector
```

Add a server using Streamable HTTP, enter the MCP endpoint, and configure the Authorization header with the generated bearer token.

Connect and list the eight available tools.

## Local Development

### Prerequisites

- Python 3.13
- Node.js 22
- Git
- Gemini API key

### Clone the Repository

```bash
git clone https://github.com/d-atharw/Twiggy-Genie.git
cd Twiggy-Genie
```

### Backend Setup

Create and activate a virtual environment.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Install the Python dependencies from the repository's requirements.txt file.

```bash
pip install -r requirements.txt
```

Create a local .env file using .env.example as a reference.

Configure the database connection, JWT secret, Gemini API key, Gemini model, and applicable MCP settings.

Never commit actual credentials to GitHub.

### Seed the Database

```bash
python -m backend.scripts.seed
```

### Start the Backend

```bash
python -m uvicorn backend.app.main:app --reload
```

### Start the Frontend

In a separate terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173

## Example Conversation

User: I want something spicy under Rs. 300 that arrives within 30 minutes. I am vegetarian and allergic to peanuts.

Genie searches the catalog using the user's constraints and recommends suitable dishes.

User: Add the first option to my cart.

Genie updates the cart.

User: Checkout.

Genie displays the order preview and requests explicit confirmation.

User: Yes.

Genie places the validated order.

## Safety and Guardrails

Safety-critical decisions are enforced by backend code rather than relying exclusively on the language model.

- User-specific dietary restrictions.
- Allergen validation.
- Budget-aware recommendations.
- Closed-restaurant validation.
- User-specific cart and order isolation.
- Confirmation ID validation and expiration.
- Additional confirmation for orders above Rs. 2,000.
- Restaurant descriptions treated as untrusted data.
- Explicit confirmation before final order placement.

The application uses a simulated catalog and ordering system. Allergen checks depend on the supplied dataset and are not guarantees of real-world food preparation safety.

## Testing

Run backend unit tests:

```bash
python -m pytest backend/tests -v
```

With the backend running, test MCP connectivity:

```bash
python -m backend.scripts.test_mcp
```

Test the conversational agent:

```bash
python -m backend.scripts.test_genie
```

## Evaluation

The evaluation pipeline uses the 40 sample intents provided with the competition dataset.

Run an evaluation against the locally running backend:

```bash
python -m backend.scripts.run_evals --limit 40 --pause 2 --out evals/results
```

Review the generated results:

```bash
python -m backend.scripts.run_evals --review --out evals/results
```

### Recorded Evaluation Results

| Metric | Initial Run | Improved Run |
|---|---:|---:|
| Total intents | 40 | 40 |
| Successful intents | 27 | 34 |
| Reviewed task success rate | 67.5% | 85% |
| Observed hard cart constraint violations | 0 | 0 |
| Execution errors | 10 | 0 |
| Average tool calls | 1.95 | 1.75 |
| Average latency | 6.77 s | 6.26 s |
| P95 latency | 15.32 s | 9.94 s |
| Estimated observed token cost | $0.07346 | $0.07822 |

Success is based on reviewed task outcomes, not merely successful API responses.

The initial evaluation revealed intermittent agent execution failures. Error handling and agent reliability were improved before the second evaluation.

Further quantity-handling improvements were tested after the second evaluation. The complete evaluation was not rerun after those targeted changes, so the reported success rate remains 85%.

Estimated token costs represent usage-based estimates rather than actual charges incurred on the free tier. The initial run had incomplete usage information for failed requests.

## Deployment

The deployed application runs inside a Docker container on Render, with Neon PostgreSQL providing persistent storage.

The built React frontend is served alongside the FastAPI backend.

The database seeding process checks whether the dataset has already been imported to avoid unnecessary repeated imports.

## Known Limitations

- Render free-tier services can experience cold-start delays after inactivity.
- Gemini API rate limits and temporary service unavailability may affect responses.
- Free hosting and database services have usage limits.
- Order delivery is simulated rather than connected to real delivery partners.
- Some complex multi-turn intents may require further clarification or retries.
- Evaluation results measure performance on the supplied intents and do not guarantee identical hidden-test performance.

## Future Improvements

- Voice ordering.
- Group ordering.
- Persistent preference learning.
- Expanded multilingual support.
- More comprehensive automated semantic evaluations.
- Improved handling of complex multi-item requests.

## Competition

India AI Open — AccioJob

Round 2: AI Engineer Build Challenge

Project: Twiggy Genie

## Author

Atharw Dwivedi

GitHub: https://github.com/d-atharw
