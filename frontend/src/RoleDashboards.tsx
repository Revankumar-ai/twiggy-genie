
import React, { useEffect, useState } from "react";

import {
  getDemoRestaurants,
  loginRestaurantDemo,
  loginRestaurant,
  registerRestaurant,
  loginDeliveryPartner,
  registerDeliveryPartner,
  getRestaurantOrders,
  acceptRestaurantOrder,
  rejectRestaurantOrder,
  prepareRestaurantOrder,
  markOrderReady,
  getDeliveryOrders,
  acceptDeliveryOrder,
  pickupDeliveryOrder,
  completeDeliveryOrder,
  updateDeliveryAvailability,
  getDeliveryPartnerProfile,
  logoutRestaurant,
  logoutDeliveryPartner,
  getManagedRestaurantProfile,
  updateManagedRestaurantProfile,
  getRestaurantMenu,
} from "./api";

type Role = "customer" | "restaurant" | "delivery";

interface Props {
  onSelectRole: (role: Role) => void;
}

// --------------------------------------------------
// ROLE SELECTION
// --------------------------------------------------

export function RoleSelection({ onSelectRole }: Props) {
  const roles = [
    {
      id: "customer" as Role,
      icon: "🛍️",
      title: "Customer",
      description: "Discover delicious food and order from your favourite restaurants.",
      action: "Explore Restaurants",
      number: "01",
    },
    {
      id: "restaurant" as Role,
      icon: "🍽️",
      title: "Restaurant Partner",
      description: "Manage your restaurant, handle incoming orders and grow your business.",
      action: "Manage Restaurant",
      number: "02",
    },
    {
      id: "delivery" as Role,
      icon: "🛵",
      title: "Delivery Partner",
      description: "Accept delivery requests, manage your trips and deliver orders.",
      action: "Start Delivering",
      number: "03",
    },
  ];

  return (
    <main className="tg-welcome">
      <nav className="tg-nav">
        <div className="tg-logo">
          <span className="tg-logo-icon">T</span>
          <span>Twiggy <b>Genie</b></span>
        </div>
        <span className="tg-nav-label">FOOD • DELIVERY • EXPERIENCE</span>
      </nav>

      <section className="tg-hero">
        <span className="tg-eyebrow">
          <span className="tg-live-dot" />
          YOUR FOOD JOURNEY STARTS HERE
        </span>

        <h1>
          Good food.
          <br />
          <span>Good mood.</span>
        </h1>

        <p>
          Welcome to Twiggy Genie. Choose your experience
          and let us take care of the rest.
        </p>
      </section>

      <section className="tg-role-section">
        <div className="tg-section-heading">
          <div>
            <h2>How would you like to continue?</h2>
            <p>Select your role to get started.</p>
          </div>
          <span className="tg-secure-label">✦ Simple. Smart. Seamless.</span>
        </div>

        <div className="tg-role-grid">
          {roles.map((role) => (
            <button
              key={role.id}
              type="button"
              className={`tg-role-card tg-${role.id}`}
              onClick={() => onSelectRole(role.id)}
            >
              <div className="tg-card-top">
                <span className="tg-card-number">{role.number}</span>
                <span className="tg-card-arrow">↗</span>
              </div>

              <div className="tg-role-icon">{role.icon}</div>
              <h3>{role.title}</h3>
              <p>{role.description}</p>

              <span className="tg-role-action">
                {role.action} <span>→</span>
              </span>
            </button>
          ))}
        </div>
      </section>

      <footer className="tg-footer">
        <span>© 2026 Twiggy Genie</span>
        <span>Made for a better food experience.</span>
      </footer>
    </main>
  );
}

// --------------------------------------------------
// PARTNER AUTHENTICATION
// --------------------------------------------------

interface AuthProps {
  role: "restaurant" | "delivery";
  onBack: () => void;
  onSuccess: () => void;
}

function RoleAuth({ role, onBack, onSuccess }: AuthProps) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [demoMode, setDemoMode] = useState(true);

  const [name, setName] = useState("");
  const [restaurantId, setRestaurantId] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [phone, setPhone] = useState("");
  const [city, setCity] = useState("Hyderabad");

  const [restaurants, setRestaurants] = useState<any[]>([]);
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<any>(null);

  const [loading, setLoading] = useState(false);
  const [loadingRestaurants, setLoadingRestaurants] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (role !== "restaurant" || mode !== "login" || !demoMode) return;

    let cancelled = false;

    async function loadRestaurants() {
      setLoadingRestaurants(true);
      setError("");

      try {
        const result = await getDemoRestaurants();

        if (!cancelled) {
          setRestaurants(result.restaurants || []);
        }
      } catch (err: any) {
        if (!cancelled) {
          setError(err?.message || "Unable to load restaurants.");
        }
      } finally {
        if (!cancelled) {
          setLoadingRestaurants(false);
        }
      }
    }

    loadRestaurants();

    return () => {
      cancelled = true;
    };
  }, [role, mode, demoMode]);

  const filteredRestaurants = restaurants.filter((restaurant) =>
    `${restaurant.name} ${restaurant.city} ${restaurant.cuisine}`
      .toLowerCase()
      .includes(search.toLowerCase())
  );

  async function enterDemo() {
    if (!selected) {
      setError("Please select a restaurant first.");
      return;
    }

    setLoading(true);
    setError("");

    try {
      await loginRestaurantDemo(String(selected.id));
      onSuccess();
    } catch (err: any) {
      setError(err?.message || "Demo login failed.");
    } finally {
      setLoading(false);
    }
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError("");

    try {
      if (role === "restaurant") {
        if (mode === "login") {
          await loginRestaurant(email, password);
        } else {
          await registerRestaurant({
            restaurant_id: restaurantId,
            email,
            password,
            full_name: name,
          });

          await loginRestaurant(email, password);
        }
      } else {
        if (mode === "login") {
          await loginDeliveryPartner(email, password);
        } else {
          await registerDeliveryPartner({
            full_name: name,
            email,
            password,
            phone,
            city,
          });

          await loginDeliveryPartner(email, password);
        }
      }

      onSuccess();
    } catch (err: any) {
      setError(err?.message || "Something went wrong. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  const isRestaurant = role === "restaurant";
  const showDemo = isRestaurant && mode === "login" && demoMode;

  return (
    <main className="partner-auth-page">
      <div className="partner-auth-card">
        <button type="button" className="partner-back" onClick={onBack}>
          <span>←</span> Back to role selection
        </button>

        <div className="partner-auth-heading">
          <div className="partner-auth-icon">
            {isRestaurant ? "🍽️" : "🛵"}
          </div>

          <span className="partner-eyebrow">TWIGGY GENIE PARTNERS</span>

          <h1>
            {isRestaurant ? "Restaurant Portal" : "Delivery Portal"}
          </h1>

          <p>
            {isRestaurant
              ? "Manage your restaurant and customer orders."
              : "Sign in to manage your delivery assignments."}
          </p>
        </div>

        <div className="partner-auth-tabs">
          <button
            type="button"
            className={mode === "login" ? "active" : ""}
            onClick={() => {
              setMode("login");
              setError("");
            }}
          >
            Sign in
          </button>

          <button
            type="button"
            className={mode === "register" ? "active" : ""}
            onClick={() => {
              setMode("register");
              setError("");
            }}
          >
            Create account
          </button>
        </div>

        {showDemo && (
          <>
            <div className="partner-access-switch">
              <button
                type="button"
                className={demoMode ? "active" : ""}
                onClick={() => {
                  setDemoMode(true);
                  setError("");
                }}
              >
                Demo access
              </button>

              <button
                type="button"
                className={!demoMode ? "active" : ""}
                onClick={() => {
                  setDemoMode(false);
                  setError("");
                }}
              >
                Email login
              </button>
            </div>

            <section className="partner-demo-section">
              <div className="partner-demo-heading">
                <div>
                  <h2>Choose your restaurant</h2>
                  <p>Search and select a restaurant to continue.</p>
                </div>

                <span className="partner-count">
                  {restaurants.length} available
                </span>
              </div>

              <div className="partner-search">
                <span>⌕</span>
                <input
                  type="search"
                  placeholder="Search by restaurant, city or cuisine..."
                  value={search}
                  onChange={(e) => {
                    setSearch(e.target.value);
                    setSelected(null);
                  }}
                />

                {search && (
                  <button
                    type="button"
                    onClick={() => {
                      setSearch("");
                      setSelected(null);
                    }}
                  >
                    ×
                  </button>
                )}
              </div>

              <div className="partner-restaurant-list">
                {loadingRestaurants ? (
                  <div className="partner-empty">
                    <span>⏳</span>
                    <p>Loading restaurants...</p>
                  </div>
                ) : filteredRestaurants.length === 0 ? (
                  <div className="partner-empty">
                    <span>🔎</span>
                    <p>No restaurants found.</p>
                    <small>Try another restaurant name or cuisine.</small>
                  </div>
                ) : (
                  filteredRestaurants.map((restaurant) => (
                    <button
                      type="button"
                      key={restaurant.id}
                      className={`partner-restaurant-item ${
                        selected?.id === restaurant.id ? "selected" : ""
                      }`}
                      onClick={() => {
                        setSelected(restaurant);
                        setError("");
                      }}
                    >
                      <span className="partner-restaurant-icon">🍴</span>

                      <span className="partner-restaurant-info">
                        <strong>{restaurant.name}</strong>
                        <small>
                          {restaurant.city || "City unavailable"} ·{" "}
                          {restaurant.cuisine || "Cuisine unavailable"}
                        </small>
                      </span>

                      <span className="partner-restaurant-status">
                        <small className={restaurant.is_open ? "open" : "closed"}>
                          {restaurant.is_open ? "Open" : "Closed"}
                        </small>
                        <span>
                          {selected?.id === restaurant.id ? "✓" : "›"}
                        </span>
                      </span>
                    </button>
                  ))
                )}
              </div>

              {selected && (
                <div className="partner-selected">
                  <div>
                    <small>SELECTED RESTAURANT</small>
                    <strong>{selected.name}</strong>
                    <span>
                      {selected.city} · {selected.cuisine}
                    </span>
                  </div>
                  <span className="partner-selected-check">✓</span>
                </div>
              )}

              {error && <p className="partner-error">{error}</p>}

              <button
                type="button"
                className="partner-submit"
                onClick={enterDemo}
                disabled={!selected || loading}
              >
                {loading ? "Opening your dashboard..." : "Continue to dashboard →"}
              </button>

              <p className="partner-demo-note">
                Demo environment · Select a restaurant to explore its portal.
              </p>
            </section>
          </>
        )}

        {!showDemo && (
          <form className="partner-form" onSubmit={submit}>
            {mode === "register" && (
              <>
                <label>
                  Full name
                  <input
                    placeholder="Enter your full name"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    required
                  />
                </label>

                {isRestaurant ? (
                  <label>
                    Restaurant ID
                    <input
                      placeholder="Enter your restaurant ID"
                      value={restaurantId}
                      onChange={(e) => setRestaurantId(e.target.value)}
                      required
                    />
                  </label>
                ) : (
                  <>
                    <label>
                      Phone number
                      <input
                        type="tel"
                        placeholder="Enter phone number"
                        value={phone}
                        onChange={(e) => setPhone(e.target.value)}
                        required
                      />
                    </label>

                    <label>
                      City
                      <input
                        placeholder="Enter your city"
                        value={city}
                        onChange={(e) => setCity(e.target.value)}
                        required
                      />
                    </label>
                  </>
                )}
              </>
            )}

            <label>
              Email address
              <input
                type="email"
                placeholder="Enter your email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </label>

            <label>
              Password
              <input
                type="password"
                placeholder="Enter your password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                minLength={8}
                required
              />
            </label>

            {error && <p className="partner-error">{error}</p>}

            <button type="submit" className="partner-submit" disabled={loading}>
              {loading
                ? "Please wait..."
                : mode === "login"
                  ? "Sign in →"
                  : "Create account →"}
            </button>
          </form>
        )}

        <div className="partner-auth-footer">
          <span>Powered by</span> Twiggy Genie
        </div>
      </div>
    </main>
  );
}

// --------------------------------------------------
// RESTAURANT DASHBOARD
// --------------------------------------------------

export function RestaurantDashboard({
  onBack,
}: {
  onBack: () => void;
}) {
  const [authenticated, setAuthenticated] = useState(false);
  const [orders, setOrders] = useState<any[]>([]);
  const [profile, setProfile] = useState<any>(null);
  const [menu, setMenu] = useState<any[]>([]);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState("");
  const [loading, setLoading] = useState(true);

  const [section, setSection] = useState<
    "overview" | "orders" | "menu" | "profile"
  >("overview");

  async function refreshOrders() {
    try {
      const result = await getRestaurantOrders();
      setOrders(Array.isArray(result) ? result : []);
    } catch (err: any) {
      setMessage(err?.message || "Unable to load orders.");
    }
  }

  async function loadDashboard() {
    setLoading(true);

    try {
      const [restaurant, orderResult] = await Promise.all([
        getManagedRestaurantProfile(),
        getRestaurantOrders(),
      ]);

      setProfile(restaurant);
      setOrders(Array.isArray(orderResult) ? orderResult : []);

      if (restaurant?.restaurant_id) {
        const menuResult = await getRestaurantMenu(
          restaurant.restaurant_id
        );
        setMenu(menuResult?.menu || []);
      }
    } catch (err: any) {
      setMessage(err?.message || "Unable to load dashboard.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (!authenticated) return;

    loadDashboard();

    const timer = window.setInterval(refreshOrders, 5000);

    return () => window.clearInterval(timer);
  }, [authenticated]);

  async function perform(
    id: string,
    action: () => Promise<any>,
    success: string
  ) {
    setBusy(id);
    setMessage("");

    try {
      await action();
      await refreshOrders();
      setMessage(success);
    } catch (err: any) {
      setMessage(err?.message || "Action failed.");
    } finally {
      setBusy("");
    }
  }

  async function markReady(orderId: string) {
    await perform(
      orderId,
      () => markOrderReady(orderId),
      "Order is ready for pickup. Delivery partners can now accept it."
    );
  }

  async function toggleRestaurant() {
    if (!profile) return;

    try {
      const updated = await updateManagedRestaurantProfile({
        is_open: !profile.is_open,
      });

      setProfile((previous: any) => ({
        ...previous,
        ...updated,
        is_open: updated?.is_open ?? !profile.is_open,
      }));

      setMessage(
        !profile.is_open
          ? "Restaurant is now open."
          : "Restaurant is now closed."
      );
    } catch (err: any) {
      setMessage(err?.message || "Unable to update restaurant status.");
    }
  }

  if (!authenticated) {
    return (
      <RoleAuth
        role="restaurant"
        onBack={onBack}
        onSuccess={() => setAuthenticated(true)}
      />
    );
  }

  if (loading && !profile) {
    return (
      <main className="restaurant-dashboard">
        <p>Loading restaurant dashboard...</p>
      </main>
    );
  }

  const totalOrders = orders.length;

  const activeOrders = orders.filter((order) =>
    ["PLACED", "ACCEPTED", "PREPARING", "READY_FOR_PICKUP"].includes(
      order.status
    )
  ).length;

  const completedOrders = orders.filter(
    (order) => order.status === "DELIVERED"
  ).length;

  const rejectedOrders = orders.filter(
    (order) => order.status === "REJECTED"
  ).length;

  const sales = orders
    .filter((order) => order.status === "DELIVERED")
    .reduce((sum, order) => sum + Number(order.total || 0), 0);

  function orderId(order: any) {
    return String(order.order_id ?? order.id);
  }

  function renderOrder(order: any) {
    const id = orderId(order);

    return (
      <article className="restaurant-order-card" key={id}>
        <div className="restaurant-order-top">
          <div>
            <span className="restaurant-muted">ORDER</span>
            <h3>#{id}</h3>
          </div>

          <span className={`order-status status-${String(order.status).toLowerCase()}`}>
            {String(order.status).replaceAll("_", " ")}
          </span>
        </div>

        <div className="restaurant-order-items">
          {order.items?.map((item: any, index: number) => (
            <div className="restaurant-order-item" key={index}>
              <span>
                {item.dish_name} × {item.quantity}
              </span>
              <strong>
                ₹{Number(
                  item.item_total ?? item.unit_price * item.quantity
                ).toFixed(2)}
              </strong>
            </div>
          ))}
        </div>

        <div className="restaurant-order-total">
          <span>Order total</span>
          <strong>₹{Number(order.total || 0).toFixed(2)}</strong>
        </div>

        <p className="restaurant-muted">
          Delivery address:{" "}
          {typeof order.delivery_address === "string"
            ? order.delivery_address
            : order.delivery_address
              ? JSON.stringify(order.delivery_address)
              : "Not provided"}
        </p>

        {order.delivery?.partner_name && (
          <p>
            Delivery partner: <strong>{order.delivery.partner_name}</strong>
          </p>
        )}

        <div className="restaurant-order-actions">
          {order.status === "PLACED" && (
            <>
              <button
                className="restaurant-primary-button"
                disabled={busy === id}
                onClick={() =>
                  perform(
                    id,
                    () => acceptRestaurantOrder(id),
                    "Order accepted."
                  )
                }
              >
                Accept Order
              </button>

              <button
                className="restaurant-danger-button"
                disabled={busy === id}
                onClick={() =>
                  perform(
                    id,
                    () => rejectRestaurantOrder(id),
                    "Order rejected."
                  )
                }
              >
                Reject
              </button>
            </>
          )}

          {order.status === "ACCEPTED" && (
            <button
              className="restaurant-primary-button"
              disabled={busy === id}
              onClick={() =>
                perform(
                  id,
                  () => prepareRestaurantOrder(id),
                  "Food preparation started."
                )
              }
            >
              Start Preparing
            </button>
          )}

          {order.status === "PREPARING" && (
            <div className="restaurant-preparing-actions">
              <p>
                Order is being prepared. Delivery partners can accept
                this order after it is ready for pickup.
              </p>

              <button
                className="restaurant-primary-button"
                disabled={busy === id}
                onClick={() => markReady(id)}
              >
                {busy === id ? "Updating..." : "Mark Ready for Pickup"}
              </button>
            </div>
          )}

          {order.status === "READY_FOR_PICKUP" && (
            <p className="restaurant-success-text">
              Order is ready. Waiting for a delivery partner to accept it.
            </p>
          )}

          {order.status === "DELIVERED" && (
            <p className="restaurant-success-text">
              Order delivered successfully.
            </p>
          )}
        </div>

        {busy === id && (
          <p className="restaurant-muted">Updating order...</p>
        )}
      </article>
    );
  }

  return (
    <main className="restaurant-dashboard">
      <aside className="restaurant-sidebar">
        <div className="restaurant-brand">
          <span>🍽️</span>
          <div>
            <strong>Twiggy Genie</strong>
            <small>Restaurant Partner</small>
          </div>
        </div>

        <nav className="restaurant-navigation">
          <button
            className={section === "overview" ? "selected" : ""}
            onClick={() => setSection("overview")}
          >
            ◫ Overview
          </button>

          <button
            className={section === "orders" ? "selected" : ""}
            onClick={() => setSection("orders")}
          >
            🧾 Orders
          </button>

          <button
            className={section === "menu" ? "selected" : ""}
            onClick={() => setSection("menu")}
          >
            🍛 Menu
          </button>

          <button
            className={section === "profile" ? "selected" : ""}
            onClick={() => setSection("profile")}
          >
            ⚙️ Restaurant Profile
          </button>
        </nav>

        <button
          className="restaurant-logout"
          onClick={() => {
            logoutRestaurant();
            onBack();
          }}
        >
          ↪ Logout
        </button>
      </aside>

      <section className="restaurant-main">
        <header className="restaurant-topbar">
          <div>
            <span className="restaurant-muted">RESTAURANT MANAGEMENT</span>
            <h1>
              {section === "overview"
                ? "Dashboard Overview"
                : section === "orders"
                  ? "Manage Orders"
                  : section === "menu"
                    ? "Your Menu"
                    : "Restaurant Profile"}
            </h1>
            <p>
              {profile?.name || "Your Restaurant"}
              {profile?.city ? ` · ${profile.city}` : ""}
            </p>
          </div>

          <div className="restaurant-topbar-actions">
            <span
              className={
                profile?.is_open
                  ? "restaurant-open-badge"
                  : "restaurant-closed-badge"
              }
            >
              {profile?.is_open ? "● Open" : "● Closed"}
            </span>

            <button
              className="restaurant-outline-button"
              onClick={loadDashboard}
            >
              ↻ Refresh
            </button>
          </div>
        </header>

        {message && (
          <div className="restaurant-message" role="status">
            {message}
            <button onClick={() => setMessage("")}>×</button>
          </div>
        )}

        {section === "overview" && (
          <>
            <div className="restaurant-welcome">
              <div>
                <h2>Welcome back! 👋</h2>
                <p>Here is your restaurant's order activity.</p>
              </div>

              <button
                className={
                  profile?.is_open
                    ? "restaurant-danger-button"
                    : "restaurant-primary-button"
                }
                onClick={toggleRestaurant}
              >
                {profile?.is_open ? "Close Restaurant" : "Open Restaurant"}
              </button>
            </div>

            <div className="restaurant-stats">
              <article className="restaurant-stat-card">
                <span>Total Orders</span>
                <strong>{totalOrders}</strong>
                <small>All recorded orders</small>
              </article>

              <article className="restaurant-stat-card">
                <span>Active Orders</span>
                <strong>{activeOrders}</strong>
                <small>Currently being processed</small>
              </article>

              <article className="restaurant-stat-card">
                <span>Delivered</span>
                <strong>{completedOrders}</strong>
                <small>Successfully completed</small>
              </article>

              <article className="restaurant-stat-card">
                <span>Delivered Sales</span>
                <strong>₹{sales.toFixed(2)}</strong>
                <small>Delivered orders only</small>
              </article>
            </div>

            <div className="restaurant-section-heading">
              <div>
                <h2>Recent Orders</h2>
                <p>Latest orders from your customers.</p>
              </div>

              <button
                className="restaurant-outline-button"
                onClick={() => setSection("orders")}
              >
                View All
              </button>
            </div>

            {orders.length === 0 ? (
              <div className="restaurant-empty">
                <span>🧾</span>
                <h3>No orders yet</h3>
                <p>New customer orders will appear here.</p>
              </div>
            ) : (
              <div className="restaurant-order-grid">
                {orders.slice(0, 4).map(renderOrder)}
              </div>
            )}

            <p className="restaurant-muted">
              Rejected orders: {rejectedOrders}. Orders refresh every 5 seconds.
            </p>
          </>
        )}

        {section === "orders" && (
          <>
            <div className="restaurant-section-heading">
              <div>
                <h2>All Orders</h2>
                <p>Accept orders and update their preparation status.</p>
              </div>
              <strong>{orders.length} orders</strong>
            </div>

            {orders.length === 0 ? (
              <div className="restaurant-empty">
                <span>📦</span>
                <h3>No orders available</h3>
                <p>Orders will appear when customers place them.</p>
              </div>
            ) : (
              <div className="restaurant-order-grid">
                {orders.map(renderOrder)}
              </div>
            )}
          </>
        )}

        {section === "menu" && (
          <>
            <div className="restaurant-section-heading">
              <div>
                <h2>Menu Items</h2>
                <p>Your current menu from the restaurant database.</p>
              </div>
              <strong>{menu.length} items</strong>
            </div>

            <div className="restaurant-menu-grid">
              {menu.map((dish: any) => (
                <article className="restaurant-menu-card" key={dish.id}>
                  <div className="restaurant-menu-card-top">
                    <span>
                      {dish.veg_type === "veg" ? "🟢" : "🔴"}
                    </span>
                    <strong>₹{Number(dish.price).toFixed(2)}</strong>
                  </div>

                  <h3>{dish.name}</h3>

                  <p>
                    {dish.jain_friendly ? "Jain friendly" : "Regular"}
                    {" · "}
                    {dish.spice_level || "Spice level not specified"}
                  </p>

                  <small>
                    Preparation: {dish.prep_minutes ?? "—"} minutes
                  </small>
                </article>
              ))}

              {menu.length === 0 && (
                <div className="restaurant-empty">
                  <h3>No menu items found</h3>
                  <p>Your restaurant menu is currently empty.</p>
                </div>
              )}
            </div>

            <p className="restaurant-muted">
              Menu editing is not available in the current backend.
            </p>
          </>
        )}

        {section === "profile" && (
          <div className="restaurant-profile-card">
            <h2>Restaurant Information</h2>

            <div className="restaurant-profile-row">
              <span>Restaurant name</span>
              <strong>{profile?.name || "—"}</strong>
            </div>

            <div className="restaurant-profile-row">
              <span>Restaurant ID</span>
              <strong>{profile?.restaurant_id || "—"}</strong>
            </div>

            <div className="restaurant-profile-row">
              <span>City</span>
              <strong>{profile?.city || "—"}</strong>
            </div>

            <div className="restaurant-profile-row">
              <span>Cuisine</span>
              <strong>{profile?.cuisine || "—"}</strong>
            </div>

            <div className="restaurant-profile-row">
              <span>Rating</span>
              <strong>{profile?.rating ?? "—"}</strong>
            </div>

            <div className="restaurant-profile-row">
              <span>Price range</span>
              <strong>{profile?.price_band || "—"}</strong>
            </div>

            <div className="restaurant-profile-row">
              <span>Opening hours</span>
              <strong>{profile?.open_hours || "Not specified"}</strong>
            </div>

            <div className="restaurant-profile-row">
              <span>Description</span>
              <strong>{profile?.description || "Not specified"}</strong>
            </div>

            <button
              className={
                profile?.is_open
                  ? "restaurant-danger-button"
                  : "restaurant-primary-button"
              }
              onClick={toggleRestaurant}
            >
              {profile?.is_open ? "Close Restaurant" : "Open Restaurant"}
            </button>
          </div>
        )}
      </section>
    </main>
  );
}

// --------------------------------------------------
// DELIVERY PARTNER DASHBOARD
// --------------------------------------------------

export function DeliveryDashboard({
  onBack,
}: {
  onBack: () => void;
}) {
  const [authenticated, setAuthenticated] = useState(false);
  const [profile, setProfile] = useState<any>(null);
  const [openRequests, setOpenRequests] = useState<any[]>([]);
  const [activeOrders, setActiveOrders] = useState<any[]>([]);
  const [available, setAvailable] = useState(true);
  const [availabilityLoading, setAvailabilityLoading] = useState(false);
  const [busy, setBusy] = useState("");
  const [message, setMessage] = useState("");

  const [section, setSection] = useState<
    "overview" | "requests" | "active" | "history" | "profile"
  >("overview");

  async function refresh() {
    try {
      const result = await getDeliveryOrders();

      setOpenRequests(result.open_requests || []);
      setActiveOrders(result.active_orders || []);

      if (typeof result.is_available === "boolean") {
        setAvailable(result.is_available);
      }
    } catch (err: any) {
      setMessage(err?.message || "Unable to refresh delivery data.");
    }
  }

  async function loadDashboard() {
    try {
      const result = await getDeliveryPartnerProfile();

      setProfile(result);
      setAvailable(Boolean(result.is_available));

      await refresh();
    } catch (err: any) {
      setMessage(err?.message || "Unable to load your profile.");
    }
  }

  useEffect(() => {
    if (!authenticated) return;

    loadDashboard();

    const timer = window.setInterval(refresh, 5000);

    return () => window.clearInterval(timer);
  }, [authenticated]);

  async function perform(
    orderId: string,
    action: () => Promise<any>,
    successMessage: string
  ) {
    setBusy(orderId);
    setMessage("");

    try {
      await action();
      await refresh();
      setMessage(successMessage);
    } catch (err: any) {
      setMessage(err?.message || "Action failed. Please try again.");
      await refresh();
    } finally {
      setBusy("");
    }
  }

  async function toggleAvailability() {
    if (availabilityLoading) return;

    setAvailabilityLoading(true);
    setMessage("");

    try {
      const next = !available;

      await updateDeliveryAvailability(next);
      setAvailable(next);
      await refresh();

      setMessage(
        next
          ? "You are online and can receive delivery requests."
          : "You are offline."
      );
    } catch (err: any) {
      setMessage(err?.message || "Unable to update availability.");
    } finally {
      setAvailabilityLoading(false);
    }
  }

  if (!authenticated) {
    return (
      <RoleAuth
        role="delivery"
        onBack={onBack}
        onSuccess={() => setAuthenticated(true)}
      />
    );
  }

  const completedOrders = activeOrders.filter(
    (order) => order.assignment_status === "DELIVERED"
  );

  const currentOrders = activeOrders.filter((order) =>
    ["ACCEPTED", "PICKED_UP"].includes(order.assignment_status)
  );

  function addressText(address: any) {
    if (!address) return "Address not provided";

    if (typeof address === "string") return address;

    return [
      address.line1,
      address.line2,
      address.city,
      address.state,
      address.pincode,
    ]
      .filter(Boolean)
      .join(", ") || "Address not provided";
  }

  function renderOrder(order: any, type: "request" | "active") {
    const id = String(order.order_id);
    const isBusy = busy === id;

    return (
      <article className="dp-order-card" key={id}>
        <div className="dp-order-heading">
          <div>
            <span className="dp-muted">ORDER NUMBER</span>
            <h3>#{id}</h3>
          </div>

          <span
            className={`dp-status ${
              order.assignment_status === "PICKED_UP"
                ? "dp-status-pickup"
                : "dp-status-normal"
            }`}
          >
            {type === "request"
              ? "New request"
              : String(order.assignment_status).replaceAll("_", " ")}
          </span>
        </div>

        <div className="dp-order-details">
          <div className="dp-detail">
            <span>Restaurant</span>
            <strong>
              {order.restaurant_name || "Restaurant details unavailable"}
            </strong>
          </div>

          <div className="dp-detail">
            <span>Customer delivery address</span>
            <strong>{addressText(order.delivery_address)}</strong>
          </div>

          <div className="dp-detail">
            <span>Order value</span>
            <strong>₹{Number(order.total || 0).toFixed(2)}</strong>
          </div>

          {order.delivery_fee != null && (
            <div className="dp-detail">
              <span>Delivery fee</span>
              <strong>₹{Number(order.delivery_fee).toFixed(2)}</strong>
            </div>
          )}
        </div>

        {type === "request" && (
          <button
            className="dp-primary-button"
            disabled={isBusy || !available}
            onClick={() =>
              perform(
                id,
                () => acceptDeliveryOrder(id),
                "Delivery accepted! This order is now assigned to you."
              )
            }
          >
            {isBusy ? "Accepting..." : "Accept Delivery →"}
          </button>
        )}

        {type === "active" &&
          order.assignment_status === "ACCEPTED" && (
            <button
              className="dp-primary-button"
              disabled={isBusy}
              onClick={() =>
                perform(
                  id,
                  () => pickupDeliveryOrder(id),
                  "Pickup confirmed. You can now deliver the order."
                )
              }
            >
              {isBusy ? "Updating..." : "Confirm Restaurant Pickup"}
            </button>
          )}

        {type === "active" &&
          order.assignment_status === "PICKED_UP" && (
            <button
              className="dp-delivered-button"
              disabled={isBusy}
              onClick={() =>
                perform(
                  id,
                  () => completeDeliveryOrder(id),
                  "Delivery completed successfully!"
                )
              }
            >
              {isBusy ? "Updating..." : "Mark Order Delivered ✓"}
            </button>
          )}

        {type === "active" &&
          order.assignment_status === "DELIVERED" && (
            <p className="dp-completed-text">
              <span>✓</span> Delivery completed
            </p>
          )}
      </article>
    );
  }

  return (
    <main className="dp-layout">
      <aside className="dp-sidebar">
        <div className="dp-brand">
          <span className="dp-brand-icon">T</span>
          <div>
            <strong>Twiggy Genie</strong>
            <small>Delivery Partner</small>
          </div>
        </div>

        <div className="dp-profile-mini">
          <div className="dp-avatar">
            {(profile?.full_name || "D").charAt(0).toUpperCase()}
          </div>
          <div>
            <strong>{profile?.full_name || "Delivery Partner"}</strong>
            <small>{profile?.city || "City unavailable"}</small>
          </div>
        </div>

        <nav className="dp-navigation">
          {[
            ["overview", "▦", "Overview"],
            ["requests", "＋", "Available Requests"],
            ["active", "🛵", "Active Deliveries"],
            ["history", "◷", "Delivery History"],
            ["profile", "⚙", "My Profile"],
          ].map(([key, icon, label]) => (
            <button
              key={key}
              className={section === key ? "active" : ""}
              onClick={() => setSection(key as typeof section)}
            >
              <span>{icon}</span>
              {label}

              {key === "requests" && openRequests.length > 0 && (
                <small className="dp-nav-count">
                  {openRequests.length}
                </small>
              )}
            </button>
          ))}
        </nav>

        <div className="dp-sidebar-bottom">
          <button
            className="dp-logout"
            onClick={() => {
              logoutDeliveryPartner();
              onBack();
            }}
          >
            ↪ Logout
          </button>
        </div>
      </aside>

      <section className="dp-main">
        <header className="dp-topbar">
          <div>
            <span className="dp-muted">DELIVERY PARTNER PORTAL</span>
            <h1>
              {section === "overview"
                ? "Your dashboard"
                : section === "requests"
                  ? "Available requests"
                  : section === "active"
                    ? "Active deliveries"
                    : section === "history"
                      ? "Delivery history"
                      : "My profile"}
            </h1>
            <p>Manage your deliveries and track your progress.</p>
          </div>

          <div className="dp-top-actions">
            <span className={`dp-online-badge ${available ? "online" : "offline"}`}>
              <span />
              {available ? "Online" : "Offline"}
            </span>

            <button className="dp-refresh" onClick={refresh}>
              ↻ Refresh
            </button>
          </div>
        </header>

        {message && (
          <div className="dp-message" role="status">
            {message}
            <button onClick={() => setMessage("")}>×</button>
          </div>
        )}

        {section === "overview" && (
          <>
            <section className="dp-welcome">
              <div>
                <span className="dp-welcome-label">
                  YOUR DELIVERY WORKSPACE
                </span>
                <h2>
                  Hello, {profile?.full_name?.split(" ")[0] || "Partner"} 👋
                </h2>
                <p>
                  {available
                    ? "You're online. New delivery requests can come in."
                    : "You're offline. Go online when you're ready to work."}
                </p>
              </div>

              <button
                className={available ? "dp-go-offline" : "dp-go-online"}
                onClick={toggleAvailability}
                disabled={availabilityLoading}
              >
                {availabilityLoading
                  ? "Updating..."
                  : available
                    ? "Go Offline"
                    : "Go Online"}
              </button>
            </section>

            <div className="dp-stats-grid">
              <article className="dp-stat-card">
                <span className="dp-stat-icon orange">＋</span>
                <span>Available requests</span>
                <strong>{openRequests.length}</strong>
                <small>In your delivery area</small>
              </article>

              <article className="dp-stat-card">
                <span className="dp-stat-icon blue">🛵</span>
                <span>Active deliveries</span>
                <strong>{currentOrders.length}</strong>
                <small>Currently assigned to you</small>
              </article>

              <article className="dp-stat-card">
                <span className="dp-stat-icon green">✓</span>
                <span>Completed deliveries</span>
                <strong>{completedOrders.length}</strong>
                <small>Available history records</small>
              </article>

              <article className="dp-stat-card">
                <span className="dp-stat-icon purple">₹</span>
                <span>Earnings</span>
                <strong>—</strong>
                <small>Payout tracking not configured</small>
              </article>
            </div>

            <section className="dp-panel">
              <div className="dp-panel-heading">
                <div>
                  <h2>New delivery requests</h2>
                  <p>Requests available for partners in your city.</p>
                </div>
                <button onClick={() => setSection("requests")}>
                  View all →
                </button>
              </div>

              {openRequests.length === 0 ? (
                <div className="dp-empty">
                  <span>🛵</span>
                  <h3>No new requests right now</h3>
                  <p>
                    {available
                      ? "Stay online. New requests will appear automatically."
                      : "Go online to receive delivery requests."}
                  </p>
                </div>
              ) : (
                <div className="dp-orders-grid">
                  {openRequests.slice(0, 3).map((order) =>
                    renderOrder(order, "request")
                  )}
                </div>
              )}
            </section>

            <section className="dp-panel">
              <div className="dp-panel-heading">
                <div>
                  <h2>Your active deliveries</h2>
                  <p>Orders you have already accepted.</p>
                </div>
                <button onClick={() => setSection("active")}>
                  View all →
                </button>
              </div>

              {currentOrders.length === 0 ? (
                <div className="dp-empty compact">
                  <p>You don't have any active deliveries.</p>
                </div>
              ) : (
                <div className="dp-orders-grid">
                  {currentOrders.slice(0, 3).map((order) =>
                    renderOrder(order, "active")
                  )}
                </div>
              )}
            </section>
          </>
        )}

        {section === "requests" && (
          <section className="dp-panel">
            <div className="dp-panel-heading">
              <div>
                <h2>Available delivery requests</h2>
                <p>
                  The first partner to accept a request gets the delivery.
                </p>
              </div>
              <strong>{openRequests.length} requests</strong>
            </div>

            {!available && (
              <div className="dp-notice">
                You're offline. Go online to accept new requests.
              </div>
            )}

            {openRequests.length === 0 ? (
              <div className="dp-empty">
                <span>📭</span>
                <h3>No available requests</h3>
                <p>New requests will appear here automatically.</p>
              </div>
            ) : (
              <div className="dp-orders-grid">
                {openRequests.map((order) =>
                  renderOrder(order, "request")
                )}
              </div>
            )}
          </section>
        )}

        {section === "active" && (
          <section className="dp-panel">
            <div className="dp-panel-heading">
              <div>
                <h2>Active deliveries</h2>
                <p>Confirm pickup and update delivery completion.</p>
              </div>
              <strong>{currentOrders.length} active</strong>
            </div>

            {currentOrders.length === 0 ? (
              <div className="dp-empty">
                <span>🛵</span>
                <h3>No active deliveries</h3>
                <p>Accept a request to start a delivery.</p>
              </div>
            ) : (
              <div className="dp-orders-grid">
                {currentOrders.map((order) =>
                  renderOrder(order, "active")
                )}
              </div>
            )}
          </section>
        )}

        {section === "history" && (
          <section className="dp-panel">
            <div className="dp-panel-heading">
              <div>
                <h2>Completed deliveries</h2>
                <p>Your completed delivery records.</p>
              </div>
              <strong>{completedOrders.length} completed</strong>
            </div>

            {completedOrders.length === 0 ? (
              <div className="dp-empty">
                <span>📋</span>
                <h3>No completed deliveries yet</h3>
                <p>Your completed deliveries will appear here.</p>
              </div>
            ) : (
              <div className="dp-orders-grid">
                {completedOrders.map((order) =>
                  renderOrder(order, "active")
                )}
              </div>
            )}
          </section>
        )}

        {section === "profile" && (
          <section className="dp-panel dp-profile-panel">
            <div className="dp-panel-heading">
              <div>
                <h2>Partner information</h2>
                <p>Your registered delivery partner details.</p>
              </div>
            </div>

            <div className="dp-profile-avatar">
              {(profile?.full_name || "D").charAt(0).toUpperCase()}
            </div>

            {[
              ["Full name", profile?.full_name],
              ["Email", profile?.email],
              ["Phone", profile?.phone],
              ["City", profile?.city],
              ["Account status", profile?.is_active ? "Active" : "Inactive"],
              ["Availability", available ? "Online" : "Offline"],
            ].map(([label, value]) => (
              <div className="dp-profile-row" key={label}>
                <span>{label}</span>
                <strong>{value || "Not available"}</strong>
              </div>
            ))}

            <button
              className={available ? "dp-go-offline" : "dp-go-online"}
              onClick={toggleAvailability}
              disabled={availabilityLoading}
            >
              {available ? "Go Offline" : "Go Online"}
            </button>
          </section>
        )}

        <footer className="dp-footer">
          <span>Twiggy Genie · Delivery Partner</span>
          <span>Orders refresh automatically every 5 seconds.</span>
        </footer>
      </section>
    </main>
  );
}
