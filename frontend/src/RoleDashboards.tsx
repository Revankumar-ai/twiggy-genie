
import React, { useEffect, useState } from "react";
import PasswordRecovery from "./PasswordRecovery";

import {
  getDemoRestaurants,
  loginRestaurantDemo,
  loginRestaurant,
  requestRestaurantAccountRecovery,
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
  collectCODPayment,
  getDeliveryEarnings,
  updateDeliveryAvailability,
  getDeliveryPartnerProfile,
  logoutRestaurant,
  logoutDeliveryPartner,
  getManagedRestaurantProfile,
  updateManagedRestaurantProfile,
  getManagedRestaurantMenu,
  addRestaurantDish,
  updateRestaurantDish,
  deleteRestaurantDish,
  uploadRestaurantDishImage,
  updateRestaurantDishAvailability,
  getRestaurantOffers,
  updateRestaurantOfferParticipation,
} from "./api";

type Role = "customer" | "restaurant" | "delivery" | "admin";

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
    {
      id: "admin" as Role,
      icon: "🛡️",
      title: "Admin",
      description: "Monitor orders, manage partners and track platform performance.",
      action: "Open Admin Portal",
      number: "04",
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
  const [showForgotPassword, setShowForgotPassword] = useState(false);
  const [showRestaurantRecovery, setShowRestaurantRecovery] = useState(false);
  const [recoveryRestaurantId, setRecoveryRestaurantId] = useState("");
  const [recoveryEmail, setRecoveryEmail] = useState("");
  const [recoveryPassword, setRecoveryPassword] = useState("");
  const [recoveryReason, setRecoveryReason] = useState("");
  const [recoveryMessage, setRecoveryMessage] = useState("");
  const [demoMode, setDemoMode] = useState(false);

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

  async function submitRestaurantRecovery(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError("");
    setRecoveryMessage("");

    try {
      const result = await requestRestaurantAccountRecovery({
        restaurant_id: recoveryRestaurantId.trim(),
        new_email: recoveryEmail.trim().toLowerCase(),
        new_password: recoveryPassword,
        reason: recoveryReason.trim(),
      });

      setRecoveryMessage(
        result.message ||
        "Recovery request submitted. Waiting for admin approval."
      );

      setRecoveryRestaurantId("");
      setRecoveryEmail("");
      setRecoveryPassword("");
      setRecoveryReason("");
    } catch (err: any) {
      setError(
        err?.message || "Unable to submit recovery request."
      );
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
              setShowForgotPassword(false);
              setShowRestaurantRecovery(false);
              setError("");
              setRecoveryMessage("");
            }}
          >
            Sign In
          </button>

          <button
            type="button"
            className={mode === "register" ? "active" : ""}
            onClick={() => {
              setMode("register");
              setShowForgotPassword(false);
              setShowRestaurantRecovery(false);
              setError("");
              setRecoveryMessage("");
            }}
          >
            Create Account
          </button>
        </div>

        {showDemo && !showForgotPassword && (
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

        {!showDemo && !showForgotPassword && !showRestaurantRecovery && (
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

            {mode === "login" && (
              <>
                <button
                  type="button"
                  className="forgot-password-link"
                  onClick={() => {
                    setShowForgotPassword(true);
                    setError("");
                  }}
                >
                  Forgot Password?
                </button>

                {isRestaurant && (
                  <button
                    type="button"
                    className="forgot-password-link"
                    onClick={() => {
                      setShowRestaurantRecovery(true);
                      setError("");
                      setRecoveryMessage("");
                    }}
                  >
                    Can't access your old email? Recover restaurant account
                  </button>
                )}
              </>
            )}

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
        
        {showRestaurantRecovery && isRestaurant && (
          <form
            className="partner-form"
            onSubmit={submitRestaurantRecovery}
          >
            <h2>Restaurant Account Recovery</h2>

            <p>
              Enter your restaurant details and new login credentials.
              Your request will be reviewed by an admin.
            </p>

            <label>
              Restaurant ID
              <input
                value={recoveryRestaurantId}
                onChange={(e) => setRecoveryRestaurantId(e.target.value)}
                placeholder="Enter your restaurant ID"
                required
              />
            </label>

            <label>
              New email address
              <input
                type="email"
                value={recoveryEmail}
                onChange={(e) => setRecoveryEmail(e.target.value)}
                placeholder="Enter your new email"
                required
              />
            </label>

            <label>
              New password
              <input
                type="password"
                value={recoveryPassword}
                onChange={(e) => setRecoveryPassword(e.target.value)}
                placeholder="Enter a new password"
                minLength={8}
                required
              />
            </label>

            <label>
              Reason for recovery
              <textarea
                value={recoveryReason}
                onChange={(e) => setRecoveryReason(e.target.value)}
                placeholder="Explain why you cannot access your old email"
                minLength={10}
                maxLength={500}
                required
              />
            </label>

            {error && <p className="partner-error">{error}</p>}

            {recoveryMessage && (
              <p role="status">{recoveryMessage}</p>
            )}

            <button
              type="submit"
              className="partner-submit"
              disabled={loading}
            >
              {loading ? "Submitting..." : "Submit recovery request"}
            </button>

            <button
              type="button"
              className="forgot-password-link"
              onClick={() => {
                setShowRestaurantRecovery(false);
                setError("");
                setRecoveryMessage("");
              }}
            >
              Back to restaurant login
            </button>
          </form>
        )}

        {showForgotPassword && (
          <PasswordRecovery
            accountType={role}
            onBack={() => {
              setShowForgotPassword(false);
              setError("");
            }}
          />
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
  const [offers, setOffers] = useState<any[]>([]);
  const [offersLoading, setOffersLoading] = useState(false);
  const [offerBusy, setOfferBusy] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState("");
  const [loading, setLoading] = useState(true);
  const [menuLoading, setMenuLoading] = useState(false);
  const [menuError, setMenuError] = useState("");
  const [editingDishId, setEditingDishId] = useState<string | null>(null);

  const [dishForm, setDishForm] = useState({
    name: "",
    description: "",
    image_url: "",
    veg_type: "veg",
    jain_friendly: false,
    spice_level: 1,
    allergens: "",
    price: 0,
    prep_minutes: 15,
  });

  const [section, setSection] = useState<
    "overview" | "orders" | "menu" | "profile" | "earnings" | "offers"
  >("overview");

  const [selectedDishImage, setSelectedDishImage] = useState<File | null>(null);

  async function refreshOrders() {
    try {
      const result = await getRestaurantOrders();
      setOrders(Array.isArray(result) ? result : []);
    } catch (err: any) {
      setMessage(err?.message || "Unable to load orders.");
    }
  }
  
  async function refreshMenu() {
    setMenuLoading(true);
    setMenuError("");

    try {
      const result: any = await getManagedRestaurantMenu();

      setMenu(
        Array.isArray(result)
          ? result
          : Array.isArray(result.items)
            ? result.items
            : []
      );
    } catch (err: any) {
      setMenuError(err?.message || "Unable to load menu.");
    } finally {
      setMenuLoading(false);
    }
  }

  async function refreshOffers() {
    setOffersLoading(true);

    try {
      const result = await getRestaurantOffers();
      setOffers(Array.isArray(result.offers) ? result.offers : []);
    } catch (err: any) {
      setMessage(err?.message || "Unable to load offers.");
    } finally {
      setOffersLoading(false);
    }
  }

  async function handleOfferParticipation(
    offerId: string,
    status: "ACCEPTED" | "DECLINED"
  ) {
    setOfferBusy(offerId);
    setMessage("");

    try {
      await updateRestaurantOfferParticipation(offerId, status);
      await refreshOffers();

      setMessage(
        status === "ACCEPTED"
          ? "You have accepted this offer."
          : "You have declined this offer."
      );
    } catch (err: any) {
      setMessage(err?.message || "Unable to update offer participation.");
    } finally {
      setOfferBusy("");
    }
  }

  function resetDishForm() {
    setEditingDishId(null);
    setSelectedDishImage(null);
    setDishForm({
      name: "",
      description: "",
      image_url: "",
      veg_type: "veg",
      jain_friendly: false,
      spice_level: 1,
      allergens: "",
      price: 0,
      prep_minutes: 15,
    });
  }

  async function handleSaveDish() {
    if (!dishForm.name.trim() || dishForm.price <= 0) {
      setMenuError("Enter a dish name and a valid price.");
      return;
    }

    setMenuLoading(true);
    setMenuError("");

    const payload = {
      ...dishForm,
      name: dishForm.name.trim(),
      description: dishForm.description.trim(),
      allergens: dishForm.allergens
        .split(",")
        .map((item) => item.trim())
        .filter(Boolean),
    };

    try {
      let savedDish: any;

      if (editingDishId) {
        savedDish = await updateRestaurantDish(editingDishId, payload);
      } else {
        savedDish = await addRestaurantDish(payload);
      }

      if (selectedDishImage) {
        const dishId = editingDishId || savedDish.id;

        if (!dishId) {
          throw new Error("Dish saved, but its ID was not returned.");
        }

        await uploadRestaurantDishImage(dishId, selectedDishImage);
      }

      await refreshMenu();
      await refreshOffers();
      resetDishForm();
      setMessage(
        editingDishId
          ? "Dish updated successfully."
          : "Dish added successfully."
      );
    } catch (err: any) {
      setMenuError(err?.message || "Unable to save dish.");
    } finally {
      setMenuLoading(false);
    }
  }

  async function handleDeleteDish(dishId: string) {
    if (!window.confirm("Are you sure you want to delete this dish?")) {
      return;
    }

    setMenuLoading(true);
    setMenuError("");

    try {
      await deleteRestaurantDish(dishId);
      await refreshMenu();
      setMessage("Dish deleted successfully.");
    } catch (err: any) {
      setMenuError(err?.message || "Unable to delete dish.");
    } finally {
      setMenuLoading(false);
    }
  }

  async function handleDishAvailability(
    dishId: string,
    isAvailable: boolean
  ) {
    setMenuLoading(true);
    setMenuError("");

    try {
      await updateRestaurantDishAvailability(dishId, isAvailable);
      await refreshMenu();
      setMessage("Dish availability updated.");
    } catch (err: any) {
      setMenuError(err?.message || "Unable to update availability.");
    } finally {
      setMenuLoading(false);
    }
  }

  function handleEditDish(dish: any) {
    setEditingDishId(dish.id);

    setDishForm({
      name: dish.name || "",
      description: dish.description || "",
      image_url: dish.image_url || "",
      veg_type: dish.veg_type || "veg",
      jain_friendly: Boolean(dish.jain_friendly),
      spice_level: Number(dish.spice_level ?? 1),
      allergens: Array.isArray(dish.allergens)
        ? dish.allergens.join(", ")
        : "",
      price: Number(dish.price || 0),
      prep_minutes: Number(dish.prep_minutes || 15),
    });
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

      await refreshMenu();
      await refreshOffers();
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

  const deliveredOrders = orders.filter(
    (order) => order.status === "DELIVERED"
  );

  const sales = deliveredOrders.reduce(
    (sum, order) => sum + Number(order.subtotal || 0),
    0
  );

  const commission = deliveredOrders.reduce(
    (sum, order) => sum + Number(order.commission_amount || 0),
    0
  );

  const restaurantEarnings = sales - commission;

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
            className={section === "earnings" ? "selected" : ""}
            onClick={() => setSection("earnings")}
          >
            💰 Earnings
          </button>
          <button
            className={section === "offers" ? "selected" : ""}
            onClick={() => {
              setSection("offers");
              refreshOffers();
            }}
          >
            🎁 Offers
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
                    : section === "earnings"
                      ? "Restaurant Earnings"
                      : section === "menu"
                        ? "Your Menu"
                        : section === "offers"
                          ? "Restaurant Offers"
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
              <article className="restaurant-stat-card">
                <span>Platform Commission</span>
                <strong>₹{commission.toFixed(2)}</strong>
                <small>10% of food sales</small>
              </article>

              <article className="restaurant-stat-card">
                <span>Restaurant Earnings</span>
                <strong>₹{restaurantEarnings.toFixed(2)}</strong>
                <small>After platform commission</small>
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
                <h2>Menu Management</h2>
                <p>Add, edit, remove and manage dish availability.</p>
              </div>
              <strong>{menu.length} items</strong>
            </div>

            {menuError && (
              <p className="error" role="alert">{menuError}</p>
            )}

            <section className="restaurant-dish-form">
              <h3>{editingDishId ? "Edit Dish" : "Add New Dish"}</h3>

              <div className="restaurant-dish-form-grid">
                <input
                  placeholder="Dish name"
                  value={dishForm.name}
                  onChange={(e) =>
                    setDishForm({ ...dishForm, name: e.target.value })
                  }
                />

                <input
                  type="number"
                  min="1"
                  placeholder="Price (₹)"
                  value={dishForm.price || ""}
                  onChange={(e) =>
                    setDishForm({ ...dishForm, price: Number(e.target.value) })
                  }
                />

                <textarea
                  placeholder="Dish description"
                  value={dishForm.description}
                  onChange={(e) =>
                    setDishForm({ ...dishForm, description: e.target.value })
                  }
                />
                <input
                  type="url"
                  placeholder="Food image URL (optional)"
                  value={dishForm.image_url || ""}
                  onChange={(e) =>
                    setDishForm({ ...dishForm, image_url: e.target.value })
                  }
                />
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    if (file) {
                      setSelectedDishImage(file);
                    }
                  }}
                />
                {selectedDishImage && (
                  <small>
                    Selected image: {selectedDishImage.name}
                  </small>
                )}
                <select
                  value={dishForm.veg_type}
                  onChange={(e) =>
                    setDishForm({ ...dishForm, veg_type: e.target.value })
                  }
                >
                  <option value="veg">Vegetarian</option>
                  <option value="nonveg">Non-Vegetarian</option>
                </select>

                <select
                  value={dishForm.spice_level}
                  onChange={(e) =>
                    setDishForm({ ...dishForm, spice_level: Number(e.target.value) })
                  }
                >
                  <option value={0}>No spice</option>
                  <option value={1}>Mild</option>
                  <option value={2}>Medium</option>
                  <option value={3}>Spicy</option>
                  <option value={4}>Very spicy</option>
                  <option value={5}>Extra spicy</option>
                </select>

                <input
                  type="number"
                  min="1"
                  placeholder="Preparation time (minutes)"
                  value={dishForm.prep_minutes}
                  onChange={(e) =>
                    setDishForm({ ...dishForm, prep_minutes: Number(e.target.value) })
                  }
                />

                <input
                  placeholder="Allergens (comma separated)"
                  value={dishForm.allergens}
                  onChange={(e) =>
                    setDishForm({ ...dishForm, allergens: e.target.value })
                  }
                />

                <label className="restaurant-checkbox">
                  <input
                    type="checkbox"
                    checked={dishForm.jain_friendly}
                    onChange={(e) =>
                      setDishForm({
                        ...dishForm,
                        jain_friendly: e.target.checked,
                      })
                    }
                  />
                  Jain friendly
                </label>
              </div>

              <div className="restaurant-dish-form-actions">
                <button
                  type="button"
                  onClick={() => void handleSaveDish()}
                  disabled={menuLoading}
                >
                  {menuLoading
                    ? "Saving..."
                    : editingDishId
                      ? "Update Dish"
                      : "Add Dish"}
                </button>

                {editingDishId && (
                  <button type="button" onClick={resetDishForm}>
                    Cancel Edit
                  </button>
                )}
              </div>
            </section>

            {menuLoading && <p>Loading menu...</p>}

            <div className="restaurant-menu-grid">
              {menu.map((dish: any) => (
                <article className="restaurant-menu-card" key={dish.id}>
                  <div className="restaurant-menu-card-top">
                    <span>
                      {dish.veg_type === "veg" ? "🟢 Veg" : "🔴 Non-veg"}
                    </span>
                    <strong>₹{Number(dish.price).toFixed(2)}</strong>
                  </div>
                  {dish.image_url ? (
                    <img
                      src={
                        dish.image_url.startsWith("http")
                          ? dish.image_url
                          : `${import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"}${dish.image_url}`
                      }
                      alt={dish.name}
                      className="restaurant-menu-dish-image"
                    />
                  ) : (
                    <div className="restaurant-menu-dish-placeholder">
                      🍽️
                    </div>
                  )}
                  <h3>{dish.name}</h3>
                  <p>{dish.description || "No description added."}</p>

                  <small>
                    {dish.jain_friendly ? "Jain friendly" : "Regular"} ·
                    {" "}Spice level: {dish.spice_level}
                  </small>

                  <small>
                    Preparation: {dish.prep_minutes} minutes
                  </small>

                  <span className={dish.is_available ? "open" : "closed"}>
                    {dish.is_available ? "● Available" : "● Unavailable"}
                  </span>

                  <div className="restaurant-dish-actions">
                    <button
                      type="button"
                      onClick={() => handleEditDish(dish)}
                      disabled={menuLoading}
                    >
                      Edit
                    </button>

                    <button
                      type="button"
                      onClick={() =>
                        void handleDishAvailability(
                          dish.id,
                          !dish.is_available
                        )
                      }
                      disabled={menuLoading}
                    >
                      {dish.is_available ? "Mark Unavailable" : "Make Available"}
                    </button>

                    <button
                      type="button"
                      onClick={() => void handleDeleteDish(dish.id)}
                      disabled={menuLoading}
                    >
                      Delete
                    </button>
                  </div>
                </article>
              ))}

              {menu.length === 0 && !menuLoading && (
                <div className="restaurant-empty">
                  <h3>No menu items found</h3>
                  <p>Add your first dish using the form above.</p>
                </div>
              )}
            </div>
          </>
        )}

        {section === "earnings" && (
          <>
            <section className="restaurant-earnings-section">
              <div className="restaurant-section-heading">
                <div>
                  <span className="restaurant-muted">FINANCIAL SUMMARY</span>
                  <h2>Restaurant Earnings History</h2>
                  <p>Food sales and platform commission for delivered orders.</p>
                </div>
              </div>

              <div className="restaurant-earnings-list">
                {orders
                  .filter((order: any) => order.status === "DELIVERED")
                  .map((order: any) => (
                    <article
                      className="restaurant-earning-card"
                      key={order.order_id || order.id}
                    >
                      <div>
                        <strong>
                          Order #{String(order.order_id || order.id).slice(0, 8)}
                        </strong>
                        <small>Delivered order</small>
                      </div>

                      <div>
                        <span>Food Sales</span>
                        <strong>₹{Number(order.subtotal || 0).toFixed(2)}</strong>
                      </div>

                      <div>
                        <span>Platform Commission</span>
                        <strong>
                          ₹{Number(order.commission_amount || 0).toFixed(2)}
                        </strong>
                      </div>

                      <div>
                        <span>Your Earnings</span>
                        <strong className="restaurant-earning-total">
                          ₹{Number(order.restaurant_earning || 0).toFixed(2)}
                        </strong>
                      </div>
                    </article>
                  ))}

                {orders.filter(
                  (order: any) => order.status === "DELIVERED"
                ).length === 0 && (
                  <p>No delivered orders yet.</p>
                )}
              </div>
            </section>
          </>
        )}
        
        {section === "offers" && (
          <section className="restaurant-offers-section">
            <div className="restaurant-section-heading">
              <div>
                <h2>Available Offers</h2>
                <p>
                  Review promotional offers created by Twiggy Genie Admin.
                </p>
              </div>
              <button
                className="restaurant-outline-button"
                onClick={refreshOffers}
                disabled={offersLoading}
              >
                ↻ Refresh
              </button>
            </div>

            {offersLoading ? (
              <div className="restaurant-empty">
                <p>Loading offers...</p>
              </div>
            ) : offers.length === 0 ? (
              <div className="restaurant-empty">
                <span>🎁</span>
                <h3>No offers available</h3>
                <p>New promotional offers will appear here.</p>
              </div>
            ) : (
              <div className="restaurant-offers-grid">
                {offers.map((offer: any) => {
                  const requiresParticipation =
                    offer.restaurant_participation_required &&
                    Number(offer.restaurant_funding_percent) > 0;

                  const accepted = offer.participation_status === "ACCEPTED";
                  const declined = offer.participation_status === "DECLINED";
                  const busyOffer = offerBusy === offer.offer_id;

                  return (
                    <article
                      className="restaurant-offer-card"
                      key={offer.offer_id}
                    >
                      <div className="restaurant-offer-heading">
                        <div>
                          <span className="restaurant-muted">
                            {offer.offer_category}
                          </span>
                          <h3>{offer.title}</h3>
                        </div>

                        <span className="order-status">
                          {offer.offer_type === "BOGO"
                            ? "BUY 1 GET OFFER"
                            : offer.discount_type === "PERCENTAGE"
                              ? `${offer.discount_value}% OFF`
                              : `₹${offer.discount_value} OFF`}
                        </span>
                      </div>

                      <p>{offer.description || "Special promotion for customers."}</p>

                      {offer.code && (
                        <p>
                          Coupon code: <strong>{offer.code}</strong>
                        </p>
                      )}

                      <div className="restaurant-offer-details">
                        <div>
                          <span>Offer target</span>
                          <strong>{offer.target}</strong>
                        </div>

                        <div>
                          <span>Minimum order</span>
                          <strong>₹{Number(offer.min_order_value || 0).toFixed(2)}</strong>
                        </div>

                        <div>
                          <span>Platform contribution</span>
                          <strong>{Number(offer.platform_funding_percent || 0)}%</strong>
                        </div>

                        <div>
                          <span>Restaurant contribution</span>
                          <strong>{Number(offer.restaurant_funding_percent || 0)}%</strong>
                        </div>
                      </div>

                      <div className="restaurant-offer-status">
                        {!requiresParticipation ? (
                          <p className="restaurant-success-text">
                            ✓ No restaurant participation required.
                          </p>
                        ) : accepted ? (
                          <p className="restaurant-success-text">
                            ✓ You accepted this offer.
                          </p>
                        ) : declined ? (
                          <p className="restaurant-muted">
                            You declined this offer.
                          </p>
                        ) : (
                          <p className="restaurant-muted">
                            Participation required. Please accept or decline.
                          </p>
                        )}
                      </div>

                      {requiresParticipation && (
                        <div className="restaurant-offer-actions">
                          <button
                            className="restaurant-primary-button"
                            disabled={busyOffer}
                            onClick={() =>
                              handleOfferParticipation(
                                offer.offer_id,
                                "ACCEPTED"
                              )
                            }
                          >
                            {busyOffer
                              ? "Updating..."
                              : accepted
                                ? "Accepted"
                                : "Accept Offer"}
                          </button>

                          <button
                            className="restaurant-danger-button"
                            disabled={busyOffer}
                            onClick={() =>
                              handleOfferParticipation(
                                offer.offer_id,
                                "DECLINED"
                              )
                            }
                          >
                            {busyOffer ? "Updating..." : "Decline"}
                          </button>
                        </div>
                      )}
                    </article>
                  );
                })}
              </div>
            )}
          </section>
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
  const [earnings, setEarnings] = useState<any>({
    total_earnings: 0,
    pending_earnings: 0,
    paid_earnings: 0,
    completed_deliveries: 0,
    earnings: [],
  });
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

      // Fetch delivery partner earnings
      const earningsData = await getDeliveryEarnings();
      setEarnings(earningsData);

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
          {type === "active" && order.customer_phone && (
            <div className="dp-detail">
              <span>Customer contact</span>
              <strong>{order.customer_name || "Customer"}</strong>

              <a
                href={`tel:${order.customer_phone}`}
                className="dp-call-customer"
              >
                📞 Call Customer
              </a>
            </div>
          )}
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
          <>
            {order.payment_method === "COD" &&
            order.payment_status !== "PAID" ? (
              <button
                className="dp-delivered-button"
                disabled={isBusy}
                onClick={() =>
                  perform(
                    id,
                    () => collectCODPayment(id),
                    "COD payment collected successfully!"
                  )
                }
              >
                {isBusy ? "Updating..." : "Collect COD Payment ₹" + order.total}
              </button>
            ) : order.payment_status === "PAID" ? (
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
            ) : (
              <p>Waiting for online payment confirmation.</p>
            )}
          </>
        )}

        {type === "active" && order.assignment_status === "DELIVERED" && (
          <>
            <p className="dp-completed-text">
              <span>✓</span> Delivery completed
            </p>

            {(() => {
              const earning = earnings.earnings?.find(
                (item: any) => item.order_id === id
              );

              if (!earning) {
                return (
                  <div className="dp-detail">
                    <span>Delivery earnings</span>
                    <strong>Not available</strong>
                  </div>
                );
              }

              return (
                <div className="dp-earning-breakdown">
                  <h4>Your earnings</h4>

                  <div className="dp-detail">
                    <span>Base pay</span>
                    <strong>₹{Number(earning.base_pay).toFixed(2)}</strong>
                  </div>

                  <div className="dp-detail">
                    <span>Distance ({Number(earning.distance_km).toFixed(2)} km)</span>
                    <strong>₹{Number(earning.distance_pay).toFixed(2)}</strong>
                  </div>

                  <div className="dp-detail">
                    <span>Peak-hour bonus</span>
                    <strong>₹{Number(earning.peak_bonus).toFixed(2)}</strong>
                  </div>

                  <div className="dp-detail">
                    <span>Surge bonus</span>
                    <strong>₹{Number(earning.surge_bonus).toFixed(2)}</strong>
                  </div>

                  <div className="dp-detail">
                    <span>Incentive</span>
                    <strong>₹{Number(earning.incentive).toFixed(2)}</strong>
                  </div>

                  <div className="dp-detail">
                    <span>Customer tip</span>
                    <strong>₹{Number(earning.tip).toFixed(2)}</strong>
                  </div>

                  <div className="dp-detail">
                    <span>Total delivery earnings</span>
                    <strong>₹{Number(earning.total).toFixed(2)}</strong>
                  </div>

                  <p>
                    Payout status: <strong>{earning.payout_status}</strong>
                  </p>
                </div>
              );
            })()}
          </>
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
                <span>Total earnings</span>
                <strong>
                  ₹{Number(earnings.total_earnings || 0).toFixed(2)}
                </strong>
                <small>
                  Pending: ₹{Number(earnings.pending_earnings || 0).toFixed(2)}
                </small>
              </article>

              <article className="dp-stat-card">
                <span className="dp-stat-icon green">₹</span>
                <span>Today's earnings</span>
                <strong>
                  ₹{Number(earnings.today_earnings || 0).toFixed(2)}
                </strong>
                <small>
                  {earnings.today_deliveries || 0} deliveries today
                </small>
              </article>

              <article className="dp-stat-card">
                <span className="dp-stat-icon blue">₹</span>
                <span>This week's earnings</span>
                <strong>
                  ₹{Number(earnings.weekly_earnings || 0).toFixed(2)}
                </strong>
                <small>
                  {earnings.weekly_deliveries || 0} deliveries this week
                </small>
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
