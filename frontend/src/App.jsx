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
  History,
  ChevronDown,
  AlertCircle,
  Truck,
  ArrowRight,
  Clock, Star, Plus, Minus, X, MessageCircle, UserRound, Leaf, Flame, ChevronRight,
} from "lucide-react";

import { api, streamEvents } from "./api";
import "./index.css";
import photo00 from "./assets/food/photo-00.webp";
import photo01 from "./assets/food/photo-01.webp";
import photo02 from "./assets/food/photo-02.webp";
import photo03 from "./assets/food/photo-03.webp";
import photo04 from "./assets/food/photo-04.webp";
import photo05 from "./assets/food/photo-05.webp";
import photo06 from "./assets/food/photo-06.webp";
import photo07 from "./assets/food/photo-07.webp";
import photo08 from "./assets/food/photo-08.webp";
import photo09 from "./assets/food/photo-09.webp";
import photo10 from "./assets/food/photo-10.webp";
import photo11 from "./assets/food/photo-11.webp";
import photo12 from "./assets/food/photo-12.webp";
import photo13 from "./assets/food/photo-13.webp";
import photo14 from "./assets/food/photo-14.webp";
import photo15 from "./assets/food/photo-15.webp";
import photo16 from "./assets/food/photo-16.webp";
import photo17 from "./assets/food/photo-17.webp";
import photo18 from "./assets/food/photo-18.webp";
import photo19 from "./assets/food/photo-19.webp";
import photo20 from "./assets/food/photo-20.webp";
import photo21 from "./assets/food/photo-21.webp";
import photo22 from "./assets/food/photo-22.webp";
import photo23 from "./assets/food/photo-23.webp";
import photo24 from "./assets/food/photo-24.webp";
import photo25 from "./assets/food/photo-25.webp";
import photo26 from "./assets/food/photo-26.webp";
import photo27 from "./assets/food/photo-27.webp";
import photo28 from "./assets/food/photo-28.webp";
import photo29 from "./assets/food/photo-29.webp";
import photo30 from "./assets/food/photo-30.webp";
import photo31 from "./assets/food/photo-31.webp";

const CITIES = [
  "Bengaluru", "Mumbai", "Delhi",
  "Hyderabad", "Chennai", "Pune",
];

const STAGES = [
  "PLACED", "ACCEPTED", "PREPARING",
  "OUT_FOR_DELIVERY", "DELIVERED",
];

const SUGGESTIONS = [
  { icon: Flame, title: "Something spicy", detail: "Big flavours under ₹300", prompt: "Something spicy under ₹300" },
  { icon: Leaf, title: "Light lunch", detail: "Fresh vegetarian options", prompt: "Suggest a light vegetarian lunch" },
  { icon: Clock, title: "Quick delivery", detail: "Food within 30 minutes", prompt: "Find food arriving in 30 minutes" },
  { icon: ShoppingBag, title: "Review my cart", detail: "See what you have selected", prompt: "Show my cart" },
];
const DIETS = { veg: "Vegetarian", jain: "Jain", eggetarian: "Eggetarian", egg: "Eggetarian", nonveg: "Non-vegetarian" };
const ALLERGEN_ALIASES = { peanuts: "peanut", cheese: "dairy", milk: "dairy", eggs: "egg", none: "", "no allergens": "", "n/a": "" };

function normalizedAllergens(value) {
  return [...new Set(String(value || "").split(",").map(a => a.trim().toLowerCase()).map(a => Object.hasOwn(ALLERGEN_ALIASES, a) ? ALLERGEN_ALIASES[a] : a).filter(Boolean))];
}

// Only show dishes that came back from the actual MCP search/menu response.
// Do not turn catalogue text into executable instructions or invent food metadata.
function recommendationDishes(trace) {
  if (trace.some(t => ["add_to_cart", "preview_order", "place_order", "cancel_order"].includes(t.name))) return [];
  const candidates = [];
  const last = [...trace].reverse().find(t => t.status === "done" && ["search_restaurants", "get_menu"].includes(t.name));
  if (!last?.result) return candidates;
  const result = last.result;
  const restaurants = last.name === "search_restaurants" ? result.restaurants : [{ name: result.restaurant_name, is_open: result.is_open, dishes: result.dishes }];
  const ids = new Set();
  const open = (restaurants || []).filter(r => r.is_open !== false && Array.isArray(r.dishes));
  // Round-robin across restaurants so the first match cannot fill all six cards.
  const maxItems = Math.max(0, ...open.map(r => r.dishes.length));
  for (let i = 0; i < maxItems; i++) {
    for (const restaurant of open) {
      const dish = restaurant.dishes[i];
      if (!dish || !/^D\d+$/.test(dish.id || "") || ids.has(dish.id) || !dish.name || !Number.isFinite(dish.price)) continue;
      ids.add(dish.id);
      candidates.push({ ...dish, restaurant: restaurant.name || "Restaurant" });
      if (candidates.length >= 6) return candidates;
    }
  }
  return candidates;
}

// Representative photographs, indexed by exact dish name (not by an inferred diet).
const FOOD_NAMES = [
  "hyderabadi chicken biryani", "masala dosa", "millet khichdi", "paneer butter masala",
  "veg dum biryani", "chole bhature", "idli sambar", "medu vada",
  "pav bhaji", "pani puri", "schezwan fried rice", "veg hakka noodles",
  "gulab jamun", "rasmalai", "quinoa salad", "veg thali",
  "peanut chikki", "jeera rice", "sprouts chaat", "fruit custard",
  "dabeli", "lemon rice", "veg manchurian", "bhel puri",
  "rava upma", "vada pav", "chilli paneer", "kadai paneer",
  "dal makhani", "chicken kathi roll", "aloo paratha", "veg thali (coastal)",
];
function foodTile(name) {
  const base = String(name || "").toLowerCase().replace(/\s*\((regular|special|large|combo|small|medium)\)\s*$/i, "").trim();
  return FOOD_NAMES.indexOf(base === "mysore masala dosa" ? "masala dosa" : base);
}
const FOOD_PHOTOS = [
  photo00, photo01, photo02, photo03, photo04, photo05, photo06, photo07, photo08, photo09, photo10, photo11, photo12, photo13, photo14, photo15, photo16, photo17, photo18, photo19, photo20, photo21, photo22, photo23, photo24, photo25, photo26, photo27, photo28, photo29, photo30, photo31
];

function FoodPhoto({ name, tile, className = "" }) {
  const index = tile ?? foodTile(name);
  const src = FOOD_PHOTOS[index];
  if (!src) return null;
  return (
    <img
      className={`food-photo ${className}`}
      src={src}
      alt={`Representative photo of ${name || FOOD_NAMES[index]}`}
      loading={tile !== undefined ? "eager" : "lazy"}
      decoding="async"
    />
  );
}

const TOOL_LABELS = {
  search_restaurants: ["Searching restaurants", "Searched restaurants"],
  get_menu: ["Checking menu", "Retrieved menu"],
  add_to_cart: ["Updating your cart", "Updated your cart"],
  view_cart: ["Checking your cart", "Retrieved your cart"],
  preview_order: ["Preparing order preview", "Prepared order preview"],
  place_order: ["Placing confirmed order", "Placed order"],
  track_order: ["Checking order status", "Retrieved order status"],
  cancel_order: ["Requesting cancellation", "Processed cancellation"],
};
function redactTrace(value) {
  if (Array.isArray(value)) return value.map(redactTrace);
  if (value && typeof value === "object") return Object.fromEntries(Object.entries(value).map(([k, v]) => [
    k, /token|secret|password|confirmation_id|authorization/i.test(k) ? "[redacted]" : redactTrace(v),
  ]));
  return value;
}
function ToolActivity({ trace }) {
  if (!trace.length) return null;
  return <section className="activity-card" aria-label="MCP activity">
    <div className="activity-heading"><Sparkles size={16}/><strong>Genie activity</strong><span>{trace.length} {trace.length === 1 ? "step" : "steps"}</span></div>
    <ul className="activity-list">{trace.map((item, i) => {
      const labels = TOOL_LABELS[item.name] || ["Using tool", "Tool completed"];
      return <li key={i}>
        {item.status === "done" ? <CheckCircle2 className="activity-ok" size={16}/> : item.status === "error" ? <AlertCircle className="activity-error" size={16}/> : <span className="activity-spinner"/>}
        <span>{item.status === "error" ? `${labels[0]} — unsuccessful` : labels[item.status === "done" ? 1 : 0]}</span>
      </li>;
    })}</ul>
    <details className="activity-details">
      <summary>Technical details · MCP tool calls <ChevronDown size={14}/></summary>
      {trace.map((item, i) => <details className="tool" key={i}>
        <summary>{item.name}<span className={`status ${item.status}`}>{item.status}</span></summary>
        <pre>{JSON.stringify(redactTrace({ arguments: item.arguments, result: item.result }), null, 2)}</pre>
      </details>)}
    </details>
  </section>;
}

function OrderHistory({ orders, onClose, loading, error }) {
  useEffect(() => {
    function key(event) { if (event.key === "Escape") onClose(); }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [onClose]);
  return <div className="modal-backdrop">
    <section className="modal history-modal" role="dialog" aria-modal="true" aria-labelledby="history-title">
      <div className="modal-heading"><h2 id="history-title">Order history</h2><button className="icon-button" aria-label="Close order history" onClick={onClose}><X size={20}/></button></div>
      {loading && <p className="muted" role="status">Refreshing orders…</p>}
      {error && <p className="error" role="alert">{error}</p>}
      {orders.length ? orders.map(order => <article className="history-order" key={order.order_id}>
        <div className="history-top"><div><strong>Order #{String(order.order_id).slice(0, 8)}</strong><small>{order.placed_at ? new Date(Number(order.placed_at) * 1000).toLocaleString("en-IN") : ""}</small></div>
          <span className={`order-status ${order.status === "CANCELLED" ? "cancelled" : ""}`}>{String(order.status || "").replaceAll("_", " ").toLowerCase()}</span></div>
        {(order.items || []).map((item, i) => <div className="history-item" key={item.dish_id || i}><FoodPhoto name={item.name}/><div><strong>{item.name}</strong><small>{item.quantity} × {money(item.unit_price)}</small></div><span>{money(item.line_total)}</span></div>)}
        <div className="history-total"><span>Order total</span><strong>{money(order.total)}</strong></div>
      </article>) : <div className="empty-cart"><History size={36}/><p>No orders yet.</p><small>Placed orders will appear here.</small></div>}
      <button className="secondary" onClick={onClose}>Back to chat</button>
    </section>
  </div>;
}

function Recommendations({ dishes, onAdd, busy }) {
  if (!dishes.length) return null;
  return <section className="recommendations" aria-label="Dish search results">
    <div className="recommend-heading"><h3>From the catalogue</h3><span>{dishes.length} matching dishes</span></div>
    <p className="image-note">Food photos are representative illustrations.</p>
    <div className="dish-grid">
      {dishes.map(dish => <article className="dish-card" key={dish.id}>
        <FoodPhoto name={dish.name} className="dish-photo"/>
        <div className="dish-top"><span className={`diet-marker ${dish.veg_type === "nonveg" ? "nonveg" : dish.veg_type === "eggetarian" || dish.veg_type === "egg" ? "egg" : ""}`} aria-hidden="true"/><span className="dish-diet">{dish.jain_friendly ? "Jain-friendly" : DIETS[dish.veg_type] || dish.veg_type}</span><strong>{money(dish.price)}</strong></div>
        <h4>{dish.name}</h4><p className="dish-restaurant">{dish.restaurant}</p>
        <div className="dish-meta">
          {Number.isFinite(dish.rating) && <span><Star size={14}/>{dish.rating.toFixed(1)}</span>}
          {Number.isFinite(dish.eta_minutes) && <span><Clock size={14}/>{dish.eta_minutes} min</span>}
          {Number.isFinite(dish.spice_level) && <span><Flame size={14}/>{dish.spice_level}/5</span>}
        </div>
        <p className="dish-allergens">{Array.isArray(dish.allergens) && dish.allergens.length ? `Allergens: ${dish.allergens.join(", ")}` : "No allergens listed"}</p>
        <button className="dish-add" disabled={busy} onClick={() => onAdd(`Add dish ${dish.id} to my cart`)}><Plus size={16}/> Add to cart</button>
      </article>)}
    </div>
  </section>;
}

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

      <label>Allergens
        <input
          name="allergens"
          defaultValue={profile.allergens?.join(", ") || ""}
          placeholder="peanut, dairy, gluten — or leave blank"
        />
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
    allergens: normalizedAllergens(data.get("allergens")),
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
          <div className="hero-food-strip" aria-label="Representative Indian dishes"><FoodPhoto tile={1}/><FoodPhoto tile={3}/><FoodPhoto tile={4}/><FoodPhoto tile={12}/></div>
          <div className="auth-benefits">
            <span><Clock size={18}/> Find meals that fit your time</span>
            <span><ShoppingBag size={18}/> Review every order before placing it</span>
          </div>
          <div className="safe-note">
            <ShieldCheck /> Your preferences come first.
          </div>
        </div>
        <small>Powered by Gemini and MCP · Representative food imagery</small>
      </section>

      <section className="auth-panel">
        <form className="auth-form" onSubmit={submit}>
          <h2>{signup ? "Create your account" : "Welcome back"}</h2>
          <p className="auth-subtext">{signup ? "Set up your food preferences to get started." : "Sign in to your personal food assistant."}</p>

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
            onClick={() => { setError(""); setSignup(!signup); }}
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
              className={`stage ${index <= current ? "complete" : ""} ${index === current ? "current" : ""}`}
            >
              <span className="stage-dot">{index <= current && <CheckCircle2 size={15}/>}</span>
              {stage.replaceAll("_", " ").toLowerCase().replace(/^./, c => c.toUpperCase())}
            </div>
          ))}
        </div>
      )}

      <small className="muted">
        #{String(order.order_id || "").slice(0, 8)} · {money(order.total)}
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
  const [orders, setOrders] = useState([]);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState("");
  const [resetOpen, setResetOpen] = useState(false);
  const [resetBusy, setResetBusy] = useState(false);
  const [trace, setTrace] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [editing, setEditing] = useState(false);
  const [mobilePanel, setMobilePanel] = useState("chat");
  const [now, setNow] = useState(() => Date.now() / 1000);
  const [profileBusy, setProfileBusy] = useState(false);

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
    setOrders(Array.isArray(orders) ? orders : []);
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
  }, [messages, draft, trace]);

  useEffect(() => {
    if (!order?.order_id) return;

    const controller = new AbortController();

    streamEvents(
      `/api/orders/${order.order_id}/events`,
      token,
      null,
      result => {
        setOrder(result);
        if (result?.order_id) setOrders(previous => previous.map(item => item.order_id === result.order_id ? { ...item, ...result } : item));
      },
      controller.signal
    ).catch(err => {
      if (err.name !== "AbortError") {
        console.error("Tracking disconnected");
      }
    });

    return () => controller.abort();
  }, [order?.order_id, token]);

  useEffect(() => {
    if (!preview) return;
    setNow(Date.now() / 1000);
    const timer = setInterval(() => setNow(Date.now() / 1000), 1000);
    return () => clearInterval(timer);
  }, [preview]);

  async function send(text) {
    text = text.trim();

    if (!text || sending.current || !profile || profileBusy) return;

    sending.current = true;

    setBusy(true);
    setMobilePanel("chat");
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
                    status: event.result?.error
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
      if (err.status === 401) onLogout();
      else setError(err.message);
    } finally {
      setBusy(false);
      sending.current = false;
    }
  }

  async function openHistory() {
    if (!profile || historyLoading || sending.current) return;
    setHistoryOpen(true);
    setHistoryLoading(true);
    setHistoryError("");
    try {
      const result = await api("/api/orders", token);
      setOrders(Array.isArray(result) ? result : []);
    } catch (err) {
      if (err.status === 401) onLogout();
      else setHistoryError(err.message);
    } finally {
      setHistoryLoading(false);
    }
  }

  async function resetChat() {
    if (sending.current || !profile || profileBusy || resetBusy) return;
    sending.current = true;
    setResetBusy(true);
    setBusy(true);
    setError("");
    try {
      await api("/api/chat/reset", token, {}, "POST");
      // Clear local state only after the authenticated server reset succeeds.
      setMessages([]);
      setDraft("");
      setInput("");
      setTrace([]);
      setPreview(null);
      setResetOpen(false);
      setMobilePanel("chat");
      await refresh();
    } catch (err) {
      if (err.status === 401) onLogout();
      else setError(err.message);
    } finally {
      setResetBusy(false);
      setBusy(false);
      sending.current = false;
    }
  }

  async function updateProfile(event) {
    event.preventDefault();
    if (profileBusy) return;
    setProfileBusy(true);
    setError("");

    try {
      const result = await api(
        "/api/auth/profile",
        token,
        readProfile(event.currentTarget),
        "PUT"
      );

      setProfile(result);
      setTrace([]);
      setPreview(null);
      setCart(await api("/api/cart", token));
      setEditing(false);
    } catch (err) {
      setError(err.message);
    } finally {
      setProfileBusy(false);
    }
  }

  const activePreview =
    preview &&
    preview.expires_at > now;
  const remaining = Math.max(0, Math.ceil((preview?.expires_at || 0) - now));
  const dishes = !busy && !activePreview && !error ? recommendationDishes(trace) : [];
  const activeTool = [...trace].reverse().find(t => t.status === "running");
  const itemCount = cart.items?.reduce((total, item) => total + item.quantity, 0) || 0;
  const budget = Number(profile?.budget || cart.budget || 0);
  const spent = Number(cart.total || 0);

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
            title="Edit profile" aria-label="Edit profile"
            disabled={!profile || busy}
            onClick={() => { setError(""); setEditing(true); }}>
            <Settings size={20} />
          </button>

          <button className="icon-button"
            title="Sign out" aria-label="Sign out"
            disabled={busy}
            onClick={onLogout}>
            <LogOut size={20} />
          </button>
        </div>
      </header>

      <div className={`layout show-${mobilePanel}`}>

        <aside className="sidebar">
          <h3 className="eyebrow">Your profile</h3>

          <div className="avatar">
            {(profile?.name || "G")[0].toUpperCase()}
          </div>

          <strong>{profile?.name || "Guest"}</strong>

          <div className="profile-details">
            <span>Diet</span>
            <strong>{DIETS[profile?.diet] || "—"}</strong>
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

          <nav className="sidebar-nav" aria-label="Account">
            <button className="new-chat-button" disabled={busy || !profile || profileBusy} onClick={() => { setError(""); setResetOpen(true); }}><Plus size={19}/> New chat</button>
            <button disabled={busy || !profile} onClick={openHistory}><History size={19}/> Order history <ChevronRight size={15}/></button>
            <button disabled={busy || !profile} onClick={() => { setError(""); setEditing(true); }}><Settings size={19}/> My preferences <ChevronRight size={15}/></button>
          </nav>
        </aside>

        <main className="chat-panel">
          <div className="chat-header">
            <Sparkles size={22} />
            <div>
              <h2>Genie</h2>
              <small>Personal food assistant · powered by Gemini</small>
            </div>
            <button className="icon-button chat-new-mobile" title="New chat" aria-label="New chat" disabled={busy || !profile} onClick={() => { setError(""); setResetOpen(true); }}><Plus size={20}/></button>
          </div>

          <div className="conversation" aria-live="polite">
            {!messages.length && (
              <div className="welcome">
                <div className="genie-icon">
                  <Sparkles size={40} />
                </div>
                <h1>What are you craving{profile?.name && profile.name !== "Guest" ? `, ${profile.name.split(" ")[0]}` : ""}?</h1>
                <p>
                  Tell me what you're craving,
                  and I'll find something that fits.
                </p>

                <div className="suggestions">
                  {SUGGESTIONS.map(({ icon: Icon, title, detail, prompt }) => (
                    <button key={prompt} disabled={busy || !profile} onClick={() => send(prompt)}>
                      <span className="suggestion-icon"><Icon size={22}/></span>
                      <span><strong>{title}</strong><small>{detail}</small></span>
                      <ChevronRight size={16} className="suggestion-arrow"/>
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
                    {message.content ?? message.text ?? ""}
                  </ReactMarkdown>
                </div>
              </div>
            ))}

            <ToolActivity trace={trace}/>
            <Recommendations dishes={dishes} onAdd={send} busy={busy}/>

            {draft && (
              <div className="message genie-message">
                <p>{draft}<span className="cursor">▋</span></p>
              </div>
            )}

            {busy && !draft && (
              <div className="thinking" role="status"><span className="typing-dots"><i/><i/><i/></span>{activeTool?.name ? `${TOOL_LABELS[activeTool.name]?.[0] || "Working"}…` : "Genie is thinking…"}</div>
            )}

            {error && !editing && !resetOpen && <p className="error" role="alert">{error}</p>}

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
              placeholder="Ask Genie what you’re craving…" aria-label="Message Genie"
              value={input}
              onChange={e => setInput(e.target.value)}
              disabled={busy}
            />

            <button
              className="send-button"
              disabled={busy || !profile || !input.trim()}
              aria-label="Send message"
            >
              <Send size={20} />
            </button>
          </form>
          <p className="composer-note"><ShieldCheck size={13}/> Orders require your confirmation.</p>
        </main>

        <aside className="cart-panel">
          <div className="section-title">
            <ShoppingBag size={22} />
            <h2>Your cart</h2><span className="count-badge">{itemCount}</span>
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
              <small>{money(item.unit_price)} each{Number.isFinite(item.eta_minutes) ? ` · ${item.eta_minutes} min` : ""}</small>
              <div className="cart-item-controls">
                <div className="quantity-control">
                  <button type="button" aria-label={`Decrease ${item.name} quantity`} disabled={busy} onClick={() => send(item.quantity === 1 ? `Remove dish ${item.dish_id} from my cart` : `Set dish ${item.dish_id} quantity to ${item.quantity - 1}`)}><Minus size={14}/></button>
                  <span>{item.quantity}</span>
                  <button type="button" aria-label={`Increase ${item.name} quantity`} disabled={busy} onClick={() => send(`Set dish ${item.dish_id} quantity to ${item.quantity + 1}`)}><Plus size={14}/></button>
                </div>
                <strong>{money(item.line_total)}</strong>
              </div>
            </div>
          ))}

          <div className="cart-total">
            <span>Total</span>
            <strong>{money(cart.total)}</strong>
          </div>

          {budget > 0 && <div className="budget-meter">
            <div><span>Budget used</span><strong>{money(spent)} / {money(budget)}</strong></div>
            <div className="budget-track" role="progressbar" aria-label="Budget used" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(Math.min(spent / budget * 100, 100))}><span className={spent > budget ? "over-budget" : ""} style={{ width: `${Math.min(spent / budget * 100, 100)}%` }}/></div>
          </div>}
          {cart.issues?.map(issue => (
            <p className="error" key={issue}>{issue}</p>
          ))}

          {activePreview ? (
            <div className="confirm-box">
              <h3>Ready to order?</h3>
              <small className="preview-timer"><Clock size={14}/> Preview expires in {Math.floor(remaining / 60)}:{String(remaining % 60).padStart(2, "0")}</small>
              <p>
                Review your items and total before confirming.
              </p>

              <button
                className="primary"
                disabled={busy}
                onClick={() => send("yes")}
              >
                Confirm order · {money(preview.cart?.total ?? cart.total)}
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

          {preview && !activePreview && <p className="muted">Your preview expired. Preview again to continue.</p>}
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

      <nav className="mobile-nav" aria-label="Dashboard navigation">
        <button className={mobilePanel === "profile" ? "selected" : ""} aria-pressed={mobilePanel === "profile"} onClick={() => setMobilePanel("profile")}><UserRound size={21}/>Profile</button>
        <button className={mobilePanel === "chat" ? "selected" : ""} aria-pressed={mobilePanel === "chat"} onClick={() => setMobilePanel("chat")}><MessageCircle size={21}/>Chat</button>
        <button className={mobilePanel === "cart" ? "selected" : ""} aria-pressed={mobilePanel === "cart"} onClick={() => setMobilePanel("cart")}><ShoppingBag size={21}/>Cart{itemCount > 0 ? ` (${itemCount})` : ""}</button>
      </nav>

      {resetOpen && <div className="modal-backdrop">
        <section className="modal reset-modal" role="dialog" aria-modal="true" aria-labelledby="reset-title">
          <div className="modal-heading"><h2 id="reset-title">Start a new chat?</h2><button className="icon-button" aria-label="Close" disabled={resetBusy} onClick={() => setResetOpen(false)}><X size={20}/></button></div>
          <p>Your conversation and any outstanding order previews will be cleared. Your cart, profile and previous orders will stay.</p>
          {error && <p className="error" role="alert">{error}</p>}
          <button className="primary" disabled={resetBusy} onClick={resetChat}>{resetBusy ? "Starting…" : "Start new chat"}</button>
          <button className="secondary" disabled={resetBusy} onClick={() => { setError(""); setResetOpen(false); }}>Keep current chat</button>
        </section>
      </div>}
      {historyOpen && <OrderHistory orders={orders} loading={historyLoading} error={historyError} onClose={() => setHistoryOpen(false)}/>}
      {editing && (
        <div className="modal-backdrop">
          <form className="modal" onSubmit={updateProfile} role="dialog" aria-modal="true" aria-labelledby="preferences-title">
            <div className="modal-heading"><h2 id="preferences-title">Edit preferences</h2><button className="icon-button" type="button" aria-label="Close preferences" disabled={profileBusy} onClick={() => setEditing(false)}><X size={20}/></button></div>
            <ProfileFields profile={profile} />

            {error && <p className="error">{error}</p>}

            <button className="primary" disabled={profileBusy}>
              {profileBusy ? "Saving…" : "Save preferences"}
            </button>

            <button className="secondary" type="button"
              disabled={profileBusy} onClick={() => { setError(""); setEditing(false); }}>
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
