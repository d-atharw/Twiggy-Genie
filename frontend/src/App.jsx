import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { useEffect, useRef, useState } from "react";
import {
  Utensils,
  Sparkles,
  Send,
  ShoppingBag,
  MapPin,
  ShieldCheck,
  LogOut,
  Settings,
  CheckCircle2,
  Terminal,
  Truck,
  ArrowRight,
} from "lucide-react";

import { api, streamEvents } from "./api";

const CITIES = [
  "Bengaluru", "Mumbai", "Delhi",
  "Hyderabad", "Chennai", "Pune",
];

const STAGES = [
  "PLACED", "ACCEPTED", "PREPARING",
  "OUT_FOR_DELIVERY", "DELIVERED",
];

const SUGGESTIONS = [
  "Something spicy under ₹300",
  "Suggest a light vegetarian lunch",
  "Find food arriving in 30 minutes",
  "Show my cart",
];

const money = amount =>
  `₹${Number(amount || 0).toLocaleString("en-IN")}`;

function Brand() {
  return (
    <div className="brand">
      <div className="brand-icon"><Utensils /></div>
      <span>twiggy<span className="accent">genie</span></span>
    </div>
  );
}

function ProfileFields({ profile = {} }) {
  return (
    <>
      <label>Delivery city
        <select name="city" defaultValue={profile.city || "Bengaluru"}>
          {CITIES.map(city => (
            <option key={city}>{city}</option>
          ))}
        </select>
      </label>

      <label>Delivery address
        <input
          name="address"
          defaultValue={profile.address || ""}
          placeholder="Your delivery address"
          required
          minLength={5}
        />
      </label>

      <label>Dietary preference
        <select name="diet" defaultValue={profile.diet || "veg"}>
          <option value="veg">Vegetarian</option>
          <option value="jain">Jain</option>
          <option value="eggetarian">Eggetarian</option>
          <option value="nonveg">Non-vegetarian</option>
        </select>
      </label>

      <label>
        Allergens (optional)
        <input
          name="allergens"
          defaultValue={profile.allergens?.join(", ") || ""}
          placeholder="Leave blank if none"
        />
        <small className="muted">
          Supported categories include peanut, dairy,
          gluten, egg, soy, tree_nut and shellfish.
          Separate multiple allergens with commas.
        </small>
      </label>

      <label>Default budget (₹)
        <input
          name="budget"
          type="number"
          min="1"
          required
          defaultValue={profile.budget || 500}
        />
      </label>
    </>
  );
}

function readProfile(form) {
  const data = new FormData(form);

  return {
    city: data.get("city"),
    address: data.get("address"),
    diet: data.get("diet"),
    allergens: String(data.get("allergens") || "")
      .split(",")
      .map(a => a.trim())
      .filter(Boolean),
    budget: Number(data.get("budget")),
  };
}

function AuthPage({ onLogin }) {
  const [signup, setSignup] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();

    setBusy(true);
    setError("");

    try {
      const form = event.currentTarget;
      const data = new FormData(form);

      const body = {
        email: data.get("email"),
        password: data.get("password"),
        ...(signup
          ? {
              name: data.get("name"),
              ...readProfile(form),
            }
          : {}),
      };

      const result = await api(
        signup
          ? "/api/auth/signup"
          : "/api/auth/login",
        null,
        body
      );

      onLogin(result.token);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function demo() {
    setBusy(true);
    setError("");

    try {
      const result = await api(
        "/api/eval/token",
        null,
        {
          city: "Bengaluru",
          diet: "veg",
          allergens: ["peanut"],
          budget: 500,
        }
      );

      onLogin(result.token);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-intro">
        <Brand />
        <div className="auth-headline">
          <Sparkles size={36} />
          <h1>Good food starts with a conversation.</h1>
          <p>
            Discover, customize and order meals with
            your personal AI food assistant.
          </p>
          <div className="safe-note">
            <ShieldCheck /> Your preferences come first.
          </div>
        </div>
        <small>Powered by Gemini and MCP</small>
      </section>

      <section className="auth-panel">
        <form className="auth-form" onSubmit={submit}>
          <h2>{signup ? "Create your account" : "Welcome back"}</h2>

          {signup && (
            <label>Name
              <input name="name" required />
            </label>
          )}

          <label>Email
            <input name="email" type="email" required />
          </label>

          <label>Password
            <input name="password" type="password" required
              minLength={signup ? 8 : 1} />
          </label>

          {signup && <ProfileFields />}

          {error && <p className="error">{error}</p>}

          <button className="primary" disabled={busy}>
            {busy ? "Please wait..." : signup ? "Create account" : "Sign in"}
          </button>

          <button
            className="secondary"
            type="button"
            disabled={busy}
            onClick={demo}
          >
            Try the demo <ArrowRight size={16} />
          </button>

          <button
            className="text-button"
            type="button"
            onClick={() => setSignup(!signup)}
          >
            {signup
              ? "Already registered? Sign in"
              : "New here? Create an account"}
          </button>
        </form>
      </section>
    </main>
  );
}

function Tracking({ order }) {
  if (!order) return null;

  const current = STAGES.indexOf(order.status);

  return (
    <section className="tracking">
      <div className="section-title">
        <Truck size={19} />
        <h3>Order tracking</h3>
      </div>

      <p className="muted">
        {order.status.replaceAll("_", " ")}
      </p>

      {order.status === "CANCELLED" ? (
        <p className="error">Order cancelled</p>
      ) : (
        <div className="timeline">
          {STAGES.map((stage, index) => (
            <div
              key={stage}
              className={`stage ${index <= current ? "complete" : ""}`}
            >
              <span className="stage-dot" />
              {stage.replaceAll("_", " ")}
            </div>
          ))}
        </div>
      )}

      <small className="muted">
        #{order.order_id.slice(0, 8)} · {money(order.total)}
      </small>
    </section>
  );
}

function Dashboard({ token, onLogout }) {
  const [profile, setProfile] = useState(null);
  const [messages, setMessages] = useState([]);
  const [draft, setDraft] = useState("");
  const [input, setInput] = useState("");
  const [cart, setCart] = useState({ items: [], total: 0 });
  const [preview, setPreview] = useState(null);
  const [order, setOrder] = useState(null);
  const [trace, setTrace] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [editing, setEditing] = useState(false);

  const sending = useRef(false);
  const bottom = useRef(null);

  async function refresh() {
    const [user, currentCart, chat, orders] =
      await Promise.all([
        api("/api/auth/me", token),
        api("/api/cart", token),
        api("/api/chat/state", token),
        api("/api/orders", token),
      ]);

    setProfile(user);
    setCart(currentCart);
    setMessages(chat.history || []);
    setPreview(chat.preview);
    setOrder(orders[0] || null);
  }

  useEffect(() => {
    refresh().catch(err => {
      if (err.status === 401) onLogout();
      else setError(err.message);
    });
  }, [token]);

  useEffect(() => {
    bottom.current?.scrollIntoView({
      behavior: "smooth",
    });
  }, [messages, draft]);

  useEffect(() => {
    if (!order?.order_id) return;

    const controller = new AbortController();

    streamEvents(
      `/api/orders/${order.order_id}/events`,
      token,
      null,
      result => setOrder(result),
      controller.signal
    ).catch(err => {
      if (err.name !== "AbortError") {
        console.error("Tracking disconnected");
      }
    });

    return () => controller.abort();
  }, [order?.order_id, token]);

  async function send(text) {
    text = text.trim();

    if (!text || sending.current) return;

    sending.current = true;

    setBusy(true);
    setError("");
    setInput("");
    setDraft("");
    setTrace([]);
    setPreview(null);

    setMessages(old => [
      ...old,
      { role: "user", text },
    ]);

    try {
      await streamEvents(
        "/api/chat",
        token,
        { message: text },
        event => {
          switch (event.type) {
            case "text_delta":
              setDraft(old => old + event.text);
              break;

            case "tool_call":
              setTrace(old => [
                ...old,
                {
                  name: event.name,
                  arguments: event.arguments,
                  status: "running",
                },
              ]);
              break;

            case "tool_result":
              setTrace(old => {
                const updated = [...old];

                const index = updated.findIndex(
                  item =>
                    item.name === event.name &&
                    item.status === "running"
                );

                if (index >= 0) {
                  updated[index] = {
                    ...updated[index],
                    result: event.result,
                    status: event.result.error
                      ? "error"
                      : "done",
                  };
                }

                return updated;
              });
              break;

            case "cart":
              setCart(event.cart);
              break;

            case "preview":
              setPreview(event);
              setCart(event.cart);
              break;

            case "order":
              setOrder(event.order);
              setPreview(null);
              setCart({ items: [], total: 0 });
              break;

            case "message":
              setMessages(old => [
                ...old,
                { role: "model", text: event.text },
              ]);
              setDraft("");
              break;

            case "error":
              setError(event.message);
              break;

            default:
              break;
          }
        }
      );

      await refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
      sending.current = false;
    }
  }

  async function updateProfile(event) {
    event.preventDefault();

    try {
      const result = await api(
        "/api/auth/profile",
        token,
        readProfile(event.currentTarget),
        "PUT"
      );

      setProfile(result);
      setPreview(null);
      setCart(await api("/api/cart", token));
      setEditing(false);
    } catch (err) {
      setError(err.message);
    }
  }

  const activePreview =
    preview &&
    preview.expires_at > Date.now() / 1000;

  return (
    <div className="dashboard">
      <header className="topbar">
        <Brand />

        <div className="header-actions">
          <span className="location">
            <MapPin size={17} />
            {profile?.city || "Loading"}
          </span>

          <button className="icon-button"
            title="Edit profile"
            disabled={!profile || busy}
            onClick={() => setEditing(true)}>
            <Settings size={20} />
          </button>

          <button className="icon-button"
            title="Sign out"
            disabled={busy}
            onClick={onLogout}>
            <LogOut size={20} />
          </button>
        </div>
      </header>

      <div className="layout">

        <aside className="sidebar">
          <h3>Your profile</h3>

          <div className="avatar">
            {(profile?.name || "G")[0].toUpperCase()}
          </div>

          <strong>{profile?.name || "Guest"}</strong>

          <div className="profile-details">
            <span>Diet</span>
            <strong>{profile?.diet || "—"}</strong>
            <span>Budget</span>
            <strong>{money(profile?.budget)}</strong>
            <span>Allergens</span>
            <strong>
              {profile?.allergens?.join(", ") || "None"}
            </strong>
          </div>

          <div className="guardrail-note">
            <ShieldCheck size={21} />
            Dietary and allergy guardrails are active.
          </div>

          <section className="tools-panel">
            <div className="section-title">
              <Terminal size={17} />
              <h3>MCP activity</h3>
            </div>

            {!trace.length && (
              <p className="muted">Tool calls will appear here.</p>
            )}

            {trace.map((item, index) => (
              <details className="tool" key={index}>
                <summary>
                  {item.name}
                  <span className={`status ${item.status}`}>
                    {item.status === "done"
                      ? <CheckCircle2 size={14} />
                      : item.status}
                  </span>
                </summary>
                <pre>
                  {JSON.stringify(
                    item.result || item.arguments,
                    null, 2
                  )}
                </pre>
              </details>
            ))}
          </section>
        </aside>

        <main className="chat-panel">
          <div className="chat-header">
            <Sparkles size={22} />
            <div>
              <h2>Genie</h2>
              <small>AI food assistant</small>
            </div>
          </div>

          <div className="conversation">
            {!messages.length && (
              <div className="welcome">
                <div className="genie-icon">
                  <Sparkles size={40} />
                </div>
                <h1>What's on your mind?</h1>
                <p>
                  Tell me what you're craving,
                  and I'll find something that fits.
                </p>

                <div className="suggestions">
                  {SUGGESTIONS.map(suggestion => (
                    <button
                      key={suggestion}
                      disabled={busy}
                      onClick={() => send(suggestion)}
                    >
                      {suggestion}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((message, index) => (
              <div
                key={index}
                className={`message ${message.role === "user"
                  ? "user-message" : "genie-message"}`}
              >
                <small>
                  {message.role === "user" ? "You" : "Genie"}
                </small>
                <div className="markdown-content">
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>
                    {message.text}
                  </ReactMarkdown>
                </div>
              </div>
            ))}

            {draft && (
              <div className="message genie-message">
                <small>Genie</small>
                <div className="markdown-content">
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>
                    {draft}
                  </ReactMarkdown>
                  <span className="cursor">▋</span>
                </div>
              </div>
            )}

            {busy && !draft && (
              <div className="thinking">Genie is working...</div>
            )}

            {error && <p className="error">{error}</p>}

            <div ref={bottom} />
          </div>

          <form
            className="composer"
            onSubmit={event => {
              event.preventDefault();
              send(input);
            }}
          >
            <input
              placeholder="Ask Genie for anything..."
              value={input}
              onChange={e => setInput(e.target.value)}
              disabled={busy}
            />

            <button
              className="send-button"
              disabled={busy || !input.trim()}
              aria-label="Send message"
            >
              <Send size={20} />
            </button>
          </form>
        </main>

        <aside className="cart-panel">
          <div className="section-title">
            <ShoppingBag size={22} />
            <h2>Your cart</h2>
          </div>

          {!cart.items?.length && (
            <div className="empty-cart">
              <ShoppingBag size={36} />
              <p>Your cart is empty.</p>
              <small>Ask Genie to add something delicious.</small>
            </div>
          )}

          {cart.items?.map(item => (
            <div className="cart-item" key={item.dish_id}>
              <strong>{item.name}</strong>
              <small>
                {item.quantity} × {money(item.unit_price)}
              </small>
              <span>{money(item.line_total)}</span>
            </div>
          ))}

          <div className="cart-total">
            <span>Total</span>
            <strong>{money(cart.total)}</strong>
          </div>

          {cart.issues?.map(issue => (
            <p className="error" key={issue}>{issue}</p>
          ))}

          {activePreview ? (
            <div className="confirm-box">
              <h3>Ready to order?</h3>
              <p>
                Review your items and total before confirming.
              </p>

              <button
                className="primary"
                disabled={busy}
                onClick={() => send("yes")}
              >
                Confirm order · {money(preview.cart.total)}
              </button>

              <button
                className="secondary"
                disabled={busy}
                onClick={() => send("no")}
              >
                Not now
              </button>
            </div>
          ) : (
            <button
              className="primary"
              disabled={busy || !cart.items?.length}
              onClick={() => send("checkout")}
            >
              Preview order
            </button>
          )}

          <Tracking order={order} />

          {order &&
            ["PLACED", "ACCEPTED"].includes(order.status) && (
              <button
                className="secondary"
                disabled={busy}
                onClick={() =>
                  send(`cancel order ${order.order_id}`)
                }
              >
                Cancel order
              </button>
            )}
        </aside>
      </div>

      {editing && (
        <div className="modal-backdrop">
          <form className="modal" onSubmit={updateProfile}>
            <h2>Edit preferences</h2>
            <ProfileFields profile={profile} />

            {error && <p className="error">{error}</p>}

            <button className="primary">
              Save preferences
            </button>

            <button className="secondary" type="button"
              onClick={() => setEditing(false)}>
              Cancel
            </button>
          </form>
        </div>
      )}
    </div>
  );
}

export default function App() {
  const [token, setToken] = useState(
    () => sessionStorage.getItem("twiggy_token")
  );

  function login(value) {
    sessionStorage.setItem("twiggy_token", value);
    setToken(value);
  }

  function logout() {
    sessionStorage.removeItem("twiggy_token");
    setToken(null);
  }

  return token
    ? <Dashboard token={token} onLogout={logout} />
    : <AuthPage onLogin={login} />;
}
