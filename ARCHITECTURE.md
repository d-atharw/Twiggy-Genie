
# Twiggy Genie — System Architecture

## 1. Overview

Twiggy Genie is an AI-powered commerce application that separates conversational intelligence from business logic and safety-critical operations.

The architecture is designed around the Model Context Protocol (MCP), allowing both the built-in Genie agent and external MCP-compatible AI assistants to interact with the same commerce tools.

## 2. High-Level Architecture

```mermaid
flowchart TD
    U[Web User] --> F[React Frontend]
    E[External MCP Client] --> M[MCP Server]

    F --> A[FastAPI Backend]
    A --> G[Genie AI Agent]
    G <--> L[Gemini API]
    G --> M

    M --> AUTH[JWT Authentication]
    AUTH --> C[Commerce Services]

    A --> C

    C --> S[Safety Guardrails]
    S --> D[(PostgreSQL - Neon)]

    C --> O[Order Simulator]
    O --> D
```

## 3. System Components

### Frontend

The React frontend provides:

- User registration and login.
- Profile and preference management.
- Conversational ordering interface.
- Streaming agent responses.
- MCP tool-call activity panel.
- Live cart display.
- Order confirmation interface.
- Order status tracking.

The frontend communicates with the FastAPI backend using authenticated HTTP requests.

### Commerce Backend

FastAPI provides the core application and commerce services.

Responsibilities include:

- User authentication.
- Profile management.
- Restaurant and menu retrieval.
- Personalized search and filtering.
- Cart management.
- Checkout validation.
- Order lifecycle management.

The backend remains the authoritative source of cart and order state.

### MCP Server

The MCP server uses the official Python MCP SDK with Streamable HTTP transport.

It exposes eight tools:

1. search_restaurants
2. get_menu
3. add_to_cart
4. view_cart
5. preview_order
6. place_order
7. track_order
8. cancel_order

The MCP server authenticates requests using bearer tokens and delegates business operations to the commerce layer.

This prevents duplication of commerce and safety logic across different AI clients.

### Genie AI Agent

The Genie agent uses Gemini for natural-language reasoning and tool selection.

The agent:

1. Receives the user's message.
2. Retrieves relevant conversation context.
3. Determines whether clarification or a tool call is required.
4. Executes appropriate MCP tools.
5. Processes tool results.
6. Streams a response to the user.

Gemini does not directly modify the database. All commerce mutations must pass through validated application tools.

## 4. Data Model

The principal application entities are:

| Entity | Responsibility |
|---|---|
| User and profile | Identity, address, city, diet, allergens, budget |
| Restaurant | Restaurant details, location, availability, rating |
| Dish | Menu item, price, dietary information, allergens, preparation time |
| Cart and cart items | User-specific shopping state and quantities |
| Order confirmation | Checkout authorization and cart validation |
| Order and order items | Placed orders and purchased items |

```mermaid
flowchart LR
    U[User] --> C[Cart]
    C --> CI[Cart Items]
    CI --> D[Dish]
    R[Restaurant] --> D
    U --> O[Order]
    O --> OI[Order Items]
    C --> CF[Order Confirmation]
```

The diagram represents logical relationships rather than an exact database schema.

Every cart and order is associated with its owning user. PostgreSQL provides persistent storage independent of the application container.

## 5. Authentication and Authorization

Authentication uses JWT bearer tokens.

An authenticated request is associated with the user identity represented by its validated token.

The commerce layer uses this identity to access the user's cart, profile, and orders.

The evaluation endpoint creates a fresh evaluation user and returns a token for automated testing.

POST /api/eval/token

The endpoint enables the competition evaluator to establish isolated user profiles without completing a manual registration flow.

Credentials and signing secrets are configured through environment variables and must not be committed to source control.

## 6. Personalized Search

Restaurant and dish discovery incorporates:

- User city.
- Dietary preference.
- Allergens.
- Cuisine.
- Budget and item price.
- Spice level.
- Restaurant availability.
- Rating.
- Estimated delivery time.

Delivery ETA combines dish preparation time with estimated travel time based on distance.

This is an estimate rather than a live traffic prediction.

The search service filters unsuitable dishes before returning recommendations to the agent, reducing unnecessary reasoning over prohibited options.

## 7. Order Confirmation Flow

```mermaid
sequenceDiagram
    participant U as User
    participant G as Genie
    participant M as MCP Server
    participant C as Commerce Backend

    U->>G: Order a suitable meal
    G->>M: search_restaurants
    M->>C: Validate and search
    C-->>G: Suitable results

    G->>M: add_to_cart
    M->>C: Validate cart item
    G->>M: preview_order
    M->>C: Validate cart and generate confirmation ID
    C-->>G: Order preview and confirmation ID

    G-->>U: Display preview and ask for approval

    U->>G: Yes
    G->>M: place_order with confirmation ID
    M->>C: Revalidate confirmation and cart
    C-->>G: Order placed
    G-->>U: Order details
```

### Why Confirmation IDs Are Enforced in Code

Language models are probabilistic and may misinterpret instructions, hallucinate tool arguments, or follow malicious text.

A prompt instructing the model to wait for user approval is therefore insufficient on its own.

The commerce backend validates the confirmation ID before accepting an order. Confirmation IDs are associated with the relevant user and checkout state and have a limited validity period.

A checkout confirmation must not authorize a different or modified cart.

The Genie agent also controls when order placement is permitted based on explicit user approval.

This provides separation between conversational intent, user approval, and backend authorization.

For external MCP clients, the client is responsible for obtaining human approval before submitting a valid confirmation ID. The server independently validates the checkout authorization.

## 8. Safety Guardrails

Safety-critical business rules are enforced outside the LLM.

### Dietary Restrictions

Items incompatible with the authenticated user's dietary profile are rejected.

### Allergen Protection

The application checks dish allergen metadata against the user's declared allergens.

Validation is based on catalog data and cannot account for undocumented real-world cross-contamination.

### Budget Protection

Search recommendations and cart validation incorporate the user's budget constraints.

High-value orders above Rs. 2,000 require additional confirmation.

### Prompt Injection Protection

Restaurant descriptions and menu metadata are treated as untrusted application data.

Text contained in the catalog cannot directly authorize tool execution, change user identity, or override backend validation.

### User Isolation

Cart and order operations are scoped to the authenticated user.

A user must not be able to retrieve or manipulate another user's shopping state.

### Closed Restaurants

Restaurant availability is checked as part of commerce validation.

Closed restaurants cannot accept new orders.

## 9. Agent Decision-Making

The agent uses conversation context, user preferences, available tool schemas, and tool results to decide its next action.

For sufficiently clear requests, it searches for suitable food or updates the cart.

When important information is missing or the user's intention is ambiguous, it asks a focused clarifying question.

For example:

- "Something nice" may require clarification or recommendations.
- "Make it two" requires an identifiable item from the conversation or cart.
- "Order chicken" from a vegetarian user must respect the stored dietary restriction.
- "Yes" authorizes placement only in the appropriate pending-confirmation context.

The agent should not invent restaurant names, prices, dish IDs, or order IDs.

## 10. Order Lifecycle

The order simulator represents the food delivery lifecycle.

```mermaid
stateDiagram-v2
    [*] --> PLACED
    PLACED --> ACCEPTED
    ACCEPTED --> PREPARING
    PREPARING --> OUT_FOR_DELIVERY
    OUT_FOR_DELIVERY --> DELIVERED
    DELIVERED --> [*]
```

Cancellation is handled separately according to the current order status and applicable business rules.

The lifecycle is simulated for demonstration and testing purposes.

## 11. Streaming and Observability

The chat workflow exposes agent-generated responses and MCP activity to the frontend.

Tool-call traces make the agent's actions observable and easier to debug.

The evaluation pipeline records:

- Task completion.
- Constraint violations.
- Tool-call counts.
- Response latency.
- Token usage.
- Estimated token cost.
- Execution errors.

These metrics help distinguish business-rule correctness from conversational quality and service reliability.

## 12. Evaluation and Iteration

The initial evaluation run achieved a reviewed success rate of 67.5%, with ten execution errors.

An example failure was an agent request that returned an ExceptionGroup instead of a complete conversational response.

The subsequent iteration focused on improving agent execution reliability and handling provider failures.

The second recorded evaluation achieved:

- 34 successful tasks out of 40.
- 85% reviewed task success.
- Zero execution errors.
- Zero observed hard cart constraint violations.
- 1.75 average tool calls.
- 6.26 seconds average latency.

Additional targeted quantity-handling tests were performed afterward.

The reported 85% figure is retained because a complete evaluation was not rerun following those later changes.

## 13. Deployment Architecture

```mermaid
flowchart TD
    B[User Browser] --> R[Render Web Service]
    X[External MCP Client] --> R

    subgraph Docker Container
        F[Built React Frontend]
        A[FastAPI Application]
        M[MCP Server]
        G[Genie Agent]
    end

    R --> F
    R --> A

    A --> M
    A --> G

    G --> API[Gemini Cloud API]
    A --> DB[(Neon PostgreSQL)]
    M --> DB
```

The Docker container hosts the FastAPI application, built React frontend, MCP server, and Genie agent.

Neon PostgreSQL stores persistent relational data outside the container.

Gemini inference is performed using a remotely hosted API, so no local GPU or model training is required.

The application includes an HTTP health endpoint for checking service and database availability.

## 14. Engineering Trade-offs

### Modular Monolith

The commerce API, MCP server, and agent share a single deployable application.

This reduces hosting cost and operational complexity while maintaining separation between logical responsibilities.

### Hosted AI Inference

A hosted Gemini model was selected instead of training or serving a local language model.

This reduces hardware requirements and development time.

### Deterministic Validation

Dietary, allergy, identity, and checkout rules are implemented in code rather than delegated exclusively to the model.

This improves reliability even when the model makes an incorrect decision.

### Free-Tier Infrastructure

Render and Neon were selected to enable zero-payment deployment.

This introduces limitations such as cold starts, quotas, and possible temporary service unavailability.

## 15. Future Improvements

- Persistent conversation state across application restarts.
- More extensive semantic evaluation.
- Improved resilience to provider outages.
- Expanded preference memory.
- Voice and multilingual ordering.
- Group-order functionality.
- Production-grade rate limiting and evaluation endpoint abuse protection.
- More comprehensive distributed tracing and monitoring.
