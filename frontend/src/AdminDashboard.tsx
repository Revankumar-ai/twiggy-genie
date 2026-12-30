
import { useCallback, useEffect, useState, type SyntheticEvent } from "react";
import {
  getAdminOverview,
  getAdminOrders,
  getAdminRestaurants,
  getAdminDeliveryPartners,
  getAdminFinance,
  getAdminReports,
  getAdminRestaurantRecoveryRequests,
  reviewAdminRestaurantRecoveryRequest,
  updateAdminRestaurantStatus,
  updateAdminDeliveryPartnerStatus,
  updateAdminOrderStatus,
  logoutAdmin,
  createAdminOffer,
  getAdminOffers,
  updateAdminOffer,
  deleteAdminOffer,
  updateAdminOfferStatus,
  type AdminOffer,
  type AdminOfferPayload,
  type AdminOverview,
  type AdminOrder,
  type AdminRestaurant,
  type AdminDeliveryPartner,
  type AdminFinance,
  type AdminReport,
  type AdminRestaurantRecoveryRequest,
} from "./api";
import "./AdminDashboard.css";

interface AdminDashboardProps {
  onLogout: () => void;
}

type Section =
  | "overview"
  | "orders"
  | "restaurants"
  | "delivery"
  | "finance"
  | "reports"
  | "recovery"
  | "offers";

const money = (value: number | null | undefined) =>
  `₹${Number(value || 0).toLocaleString("en-IN", {
    maximumFractionDigits: 2,
  })}`;

function AdminDashboard({ onLogout }: AdminDashboardProps) {
  const [section, setSection] = useState<Section>("overview");
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [orders, setOrders] = useState<AdminOrder[]>([]);
  const [selectedOrder, setSelectedOrder] = useState<AdminOrder | null>(null);
  const [newOrderStatus, setNewOrderStatus] = useState("");
  const [updatingOrder, setUpdatingOrder] = useState(false);
  const [orderSearch, setOrderSearch] = useState("");
  const [orderStatus, setOrderStatus] = useState("ALL");
  const [restaurants, setRestaurants] = useState<AdminRestaurant[]>([]);
  const [partners, setPartners] = useState<AdminDeliveryPartner[]>([]);
  const [finance, setFinance] = useState<AdminFinance | null>(null);
  const [reports, setReports] = useState<Record<string, AdminReport>>({});
  const [recoveryRequests, setRecoveryRequests] = useState<
    AdminRestaurantRecoveryRequest[]
  >([]);
  const [recoveryLoading, setRecoveryLoading] = useState(false);
  const [recoveryActionId, setRecoveryActionId] = useState("");
  const [recoveryStatus, setRecoveryStatus] = useState("PENDING");
  const [recoveryMessage, setRecoveryMessage] = useState("");
  const [period, setPeriod] = useState<"daily" | "weekly" | "monthly">("daily");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const [
        overviewData,
        ordersData,
        restaurantsData,
        partnersData,
        financeData,
        reportsData,
      ] = await Promise.all([
        getAdminOverview(),
        getAdminOrders(),
        getAdminRestaurants(),
        getAdminDeliveryPartners(),
        getAdminFinance(),
        getAdminReports(period),
      ]);

      setOverview(overviewData);
      setOrders(ordersData.orders);
      setRestaurants(restaurantsData.restaurants);
      setPartners(partnersData.delivery_partners);
      setFinance(financeData);
      setReports(reportsData.reports);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load Admin Dashboard."
      );
    } finally {
      setLoading(false);
    }
  }, [period]);
  
  const loadRecoveryRequests = useCallback(async () => {
    try {
      setRecoveryLoading(true);
      setRecoveryMessage("");

      const data = await getAdminRestaurantRecoveryRequests(
        recoveryStatus
      );

      setRecoveryRequests(data.requests);
    } catch (err) {
      setRecoveryMessage(
        err instanceof Error
          ? err.message
          : "Unable to load recovery requests."
      );
    } finally {
      setRecoveryLoading(false);
    }
  }, [recoveryStatus]);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);


  useEffect(() => {
    if (section === "recovery") {
      void loadRecoveryRequests();
    }
  }, [section, loadRecoveryRequests]);

  async function handleRestaurantStatus(restaurant: AdminRestaurant) {
    const nextStatus = !restaurant.is_open;

    try {
      setError("");
      await updateAdminRestaurantStatus(restaurant.id, nextStatus);
      await loadDashboard();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to update restaurant status."
      );
    }
  }

  async function handleDeliveryPartnerStatus(
    partner: AdminDeliveryPartner
  ) {
    const nextStatus = !partner.is_active;

    try {
      setError("");
      await updateAdminDeliveryPartnerStatus(partner.id, nextStatus);
      await loadDashboard();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to update delivery partner status."
      );
    }
  }
  async function handleUpdateOrderStatus() {
    if (!selectedOrder || !newOrderStatus) return;

    try {
      setUpdatingOrder(true);
      setError("");

      await updateAdminOrderStatus(
        selectedOrder.order_id,
        newOrderStatus
      );

      const data = await getAdminOrders(orderSearch, orderStatus);
      setOrders(data.orders);

      const updatedOrder = data.orders.find(
        (order) => order.order_id === selectedOrder.order_id
      );

      if (updatedOrder) {
        setSelectedOrder(updatedOrder);
      } else {
        setSelectedOrder(null);
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to update order status."
      );
    } finally {
      setUpdatingOrder(false);
    }
  }

  async function handleSearchOrders() {
    try {
      setError("");
      setLoading(true);

      const data = await getAdminOrders(orderSearch, orderStatus);
      setOrders(data.orders);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to search orders."
      );
    } finally {
      setLoading(false);
    }
  }
  function handleLogout() {
    logoutAdmin();
    onLogout();
  }
  
  async function handleRecoveryReview(
    request: AdminRestaurantRecoveryRequest,
    decision: "APPROVED" | "REJECTED"
  ) {
    const restaurantName =
      request.restaurant_name || request.restaurant_id;

    if (decision === "APPROVED") {
      const confirmed = window.confirm(
        `Have you independently verified ownership of ${restaurantName}?\n\nOnly approve after checking reliable ownership evidence. Continue?`
      );

      if (!confirmed) return;
    } else {
      const confirmed = window.confirm(
        `Are you sure you want to reject the recovery request for ${restaurantName}?`
      );

      if (!confirmed) return;
    }

    try {
      setRecoveryActionId(request.request_id);
      setRecoveryMessage("");

      const result = await reviewAdminRestaurantRecoveryRequest(
        request.request_id,
        decision,
        decision === "APPROVED"
      );

      setRecoveryMessage(result.message);
      await loadRecoveryRequests();
    } catch (err) {
      setRecoveryMessage(
        err instanceof Error
          ? err.message
          : "Unable to review recovery request."
      );
    } finally {
      setRecoveryActionId("");
    }
  }


  const navigation: {
    id: Section;
    label: string;
    icon: string;
  }[] = [
    { id: "overview", label: "Overview", icon: "📊" },
    { id: "orders", label: "Orders", icon: "📦" },
    { id: "restaurants", label: "Restaurants", icon: "🍽️" },
    { id: "delivery", label: "Delivery Partners", icon: "🛵" },
    { id: "finance", label: "Finance", icon: "💰" },
    { id: "reports", label: "Reports", icon: "📈" },
    { id: "recovery", label: "Recovery Requests", icon: "🔐" },
    { id: "offers", label: "Offers", icon: "🎁" },
  ];

  const titles: Record<Section, string> = {
    overview: "Platform Overview",
    orders: "Order Management",
    restaurants: "Restaurant Management",
    delivery: "Delivery Partner Management",
    finance: "Financial Management",
    reports: "Business Reports",
    recovery: "Restaurant Account Recovery",
    offers: "Offer Management",
  };

  return (
    <div className="admin-dashboard">
      <aside className="admin-sidebar">
        <div className="admin-brand">
          <span>🍃</span>
          <div>
            <strong>Twiggy Genie</strong>
            <small>Admin Portal</small>
          </div>
        </div>

        <div className="admin-nav-label">MAIN MENU</div>

        <nav className="admin-navigation">
          {navigation.map((item) => (
            <button
              key={item.id}
              className={section === item.id ? "active" : ""}
              onClick={() => setSection(item.id)}
            >
              <span>{item.icon}</span>
              {item.label}
            </button>
          ))}
        </nav>

        <button className="admin-logout" onClick={handleLogout}>
          🚪 Logout
        </button>
      </aside>

      <main className="admin-main">
        <header className="admin-topbar">
          <div>
            <span className="admin-eyebrow">TWIGGY GENIE / ADMIN</span>
            <h1>{titles[section]}</h1>
          </div>

          <div className="admin-top-actions">
            <span>🛡️ Administrator</span>
            <button onClick={() => void loadDashboard()}>
              ↻ Refresh
            </button>
          </div>
        </header>

        {error && (
          <div className="admin-error" role="alert">
            {error}
            <button onClick={() => void loadDashboard()}>
              Retry
            </button>
          </div>
        )}

        {loading ? (
          <div className="admin-loading">
            <div className="admin-spinner" />
            <p>Loading dashboard data...</p>
          </div>
        ) : (
          <>
            {section === "overview" && (
              <section>
                <div className="admin-welcome">
                  <div>
                    <h2>Welcome, {overview?.admin || "Admin"} 👋</h2>
                    <p>Here is your platform activity summary.</p>
                  </div>
                  <span className="admin-live">● Live data</span>
                </div>

                <div className="admin-stat-grid">
                  <StatCard icon="📦" title="Total Orders" value={overview?.total_orders} />
                  <StatCard icon="👥" title="Customers" value={overview?.total_customers} />
                  <StatCard icon="🍽️" title="Restaurants" value={overview?.total_restaurants} />
                  <StatCard icon="🛵" title="Delivery Partners" value={overview?.total_delivery_partners} />
                  <StatCard icon="🟢" title="Available Partners" value={overview?.available_delivery_partners} />
                  <StatCard icon="🏪" title="Restaurant Accounts" value={overview?.total_restaurant_accounts} />
                </div>

                <div className="admin-panel">
                  <div className="admin-panel-heading">
                    <h2>Recent Orders</h2>
                    <button onClick={() => setSection("orders")}>
                      View all →
                    </button>
                  </div>
                  <OrderTable
                    orders={orders.slice(0, 5)}
                    onViewOrder={(order) => {
                      setSelectedOrder(order);
                      setNewOrderStatus(
                        order.status === "PLACED"
                          ? "ACCEPTED"
                          : order.status === "ACCEPTED"
                          ? "PREPARING"
                          : order.status === "PREPARING"
                          ? "READY_FOR_PICKUP"
                          : ""
                      );
                    }}
                  />
                </div>
              </section>
            )}

            {section === "orders" && (
              <section className="admin-panel">
                <div className="admin-order-filters">
                    <input
                      type="text"
                      placeholder="Search Order ID, Customer ID or Restaurant ID"
                      value={orderSearch}
                      onChange={(event) => setOrderSearch(event.target.value)}
                    />

                    <select
                      value={orderStatus}
                      onChange={(event) => setOrderStatus(event.target.value)}
                    >
                      <option value="ALL">All Orders</option>
                      <option value="PENDING">Pending</option>
                      <option value="CONFIRMED">Confirmed</option>
                      <option value="PREPARING">Preparing</option>
                      <option value="READY_FOR_PICKUP">Ready for Pickup</option>
                      <option value="PICKED_UP">Picked Up</option>
                      <option value="DELIVERED">Delivered</option>
                      <option value="CANCELLED">Cancelled</option>
                      <option value="REJECTED">Rejected</option>
                    </select>

                    <button onClick={() => void handleSearchOrders()}>
                      Search
                    </button>

                    <button
                      onClick={() => {
                        setOrderSearch("");
                        setOrderStatus("ALL");
                        void getAdminOrders().then((data) => setOrders(data.orders));
                      }}
                    >
                      Clear
                    </button>
                  </div>
                <OrderTable
                  orders={orders}
                  onViewOrder={(order) => {
                    setSelectedOrder(order);
                    setNewOrderStatus(
                      order.status === "PLACED"
                        ? "ACCEPTED"
                        : order.status === "ACCEPTED"
                        ? "PREPARING"
                        : order.status === "PREPARING"
                        ? "READY_FOR_PICKUP"
                        : ""
                    );
                  }}
                />
              </section>
            )}

            {section === "restaurants" && (
              <section className="admin-panel">
                <div className="admin-panel-heading">
                  <h2>Restaurants ({restaurants.length})</h2>
                </div>

                <div className="admin-table-wrap">
                  <table className="admin-table">
                    <thead>
                      <tr>
                        <th>Restaurant</th>
                        <th>City</th>
                        <th>Cuisine</th>
                        <th>Rating</th>
                        <th>Status</th>
                        <th>Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {restaurants.map((restaurant) => (
                        <tr key={restaurant.id}>
                          <td><strong>{restaurant.name}</strong></td>
                          <td>{restaurant.city}</td>
                          <td>{restaurant.cuisine}</td>
                          <td>⭐ {restaurant.rating ?? "—"}</td>
                          <td>
                            <Status value={restaurant.is_open ? "OPEN" : "CLOSED"} />
                          </td>
                          <td>
                            <button
                              className="admin-action-button"
                              onClick={() => void handleRestaurantStatus(restaurant)}
                            >
                              {restaurant.is_open ? "Close Restaurant" : "Open Restaurant"}
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {restaurants.length === 0 && <Empty />}
                </div>
              </section>
            )}

            {section === "delivery" && (
              <section className="admin-panel">
                <div className="admin-panel-heading">
                  <h2>Delivery Partners ({partners.length})</h2>
                </div>

                <div className="admin-table-wrap">
                  <table className="admin-table">
                    <thead>
                      <tr>
                        <th>Name</th>
                        <th>Email</th>
                        <th>Phone</th>
                        <th>City</th>
                        <th>Availability</th>
                        <th>Account</th>
                        <th>Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {partners.map((partner) => (
                        <tr key={partner.id}>
                          <td><strong>{partner.full_name}</strong></td>
                          <td>{partner.email}</td>
                          <td>{partner.phone}</td>
                          <td>{partner.city}</td>
                          <td>
                            <Status value={partner.is_available ? "AVAILABLE" : "OFFLINE"} />
                          </td>
                          <td>
                            <Status value={partner.is_active ? "ACTIVE" : "INACTIVE"} />
                          </td>
                          <td>
                            <button
                              className="admin-action-button"
                              onClick={() => void handleDeliveryPartnerStatus(partner)}
                            >
                              {partner.is_active ? "Deactivate" : "Activate"}
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {partners.length === 0 && <Empty />}
                </div>
              </section>
            )}

            {section === "finance" && finance && (
              <section>
                <div className="admin-stat-grid">
                  <StatCard icon="🍔" title="Total Food Sales" value={money(finance.total_food_sales)} />
                  <StatCard icon="💰" title="Restaurant Commission" value={money(finance.total_restaurant_commission)} />
                  <StatCard icon="🏪" title="Restaurant Earnings" value={money(finance.total_restaurant_earnings)} />
                  <StatCard icon="🚚" title="Customer Delivery Charges" value={money(finance.total_customer_delivery_charges)} />
                  <StatCard icon="💳" title="Payments Received" value={money(finance.total_customer_payments_received)} />
                  <StatCard icon="✅" title="Partner Paid" value={money(finance.delivery_partner_paid)} />
                  <StatCard icon="⏳" title="Partner Pending" value={money(finance.delivery_partner_pending)} />
                </div>

                <div className="admin-notice">
                  <strong>Financial information</strong>
                  <p>{finance.note}</p>
                  These are collection and payout totals, not calculated net platform profit.
                </div>
              </section>
            )}

            {section === "reports" && (
              <section className="admin-panel">
                <div className="admin-panel-heading">
                  <h2>Order Reports</h2>
                    <select
                    value={period}
                    onChange={(event) =>
                        setPeriod(
                        event.target.value as "daily" | "weekly" | "monthly"
                        )
                    }
                    >
                    <option value="daily">Daily Reports</option>
                    <option value="weekly">Weekly Reports</option>
                    <option value="monthly">Monthly Reports</option>
                    </select>
                </div>

                <div className="admin-table-wrap">
                  <table className="admin-table">
                    <thead>
                      <tr>
                        <th>Date / Month</th>
                        <th>Orders</th>
                        <th>Food Sales</th>
                        <th>Delivery Charges</th>
                        <th>Commission</th>
                        <th>Restaurant Earnings</th>
                        <th>Order Total</th>
                      </tr>
                    </thead>
                    <tbody>
                      {Object.entries(reports)
                        .sort(([a], [b]) => b.localeCompare(a))
                        .map(([key, report]) => (
                          <tr key={key}>
                            <td><strong>{key}</strong></td>
                            <td>{report.orders}</td>
                            <td>{money(report.food_sales)}</td>
                            <td>{money(report.delivery_charges)}</td>
                            <td>{money(report.restaurant_commission)}</td>
                            <td>{money(report.restaurant_earnings)}</td>
                            <td>{money(report.customer_order_total)}</td>
                          </tr>
                        ))}
                    </tbody>
                  </table>
                  {Object.keys(reports).length === 0 && <Empty />}
                </div>
              </section>
            )}
            {section === "recovery" && (
              <section className="admin-panel">
                <div className="admin-panel-heading">
                  <h2>
                    Restaurant Recovery Requests ({recoveryRequests.length})
                  </h2>

                  <select
                    value={recoveryStatus}
                    onChange={(event) =>
                      setRecoveryStatus(event.target.value)
                    }
                  >
                    <option value="PENDING">Pending</option>
                    <option value="APPROVED">Approved</option>
                    <option value="REJECTED">Rejected</option>
                    <option value="ALL">All Requests</option>
                  </select>
                </div>

                {recoveryMessage && (
                  <div className="admin-notice" role="status">
                    {recoveryMessage}
                  </div>
                )}

                {recoveryLoading ? (
                  <div className="admin-loading">
                    <div className="admin-spinner" />
                    <p>Loading recovery requests...</p>
                  </div>
                ) : (
                  <div className="admin-table-wrap">
                    <table className="admin-table">
                      <thead>
                        <tr>
                          <th>Restaurant</th>
                          <th>Restaurant ID</th>
                          <th>New Email</th>
                          <th>Reason</th>
                          <th>Requested At</th>
                          <th>Status</th>
                          <th>Actions</th>
                        </tr>
                      </thead>

                      <tbody>
                        {recoveryRequests.map((request) => (
                          <tr key={request.request_id}>
                            <td>
                              <strong>
                                {request.restaurant_name || "Unknown"}
                              </strong>
                            </td>
                            <td>{request.restaurant_id}</td>
                            <td>{request.new_email}</td>
                            <td>{request.reason}</td>
                            <td>
                              {request.created_at
                                ? new Date(
                                    request.created_at
                                  ).toLocaleString("en-IN")
                                : "—"}
                            </td>
                            <td>
                              <Status value={request.status} />
                            </td>
                            <td>
                              {request.status === "PENDING" ? (
                                <>
                                  <button
                                    className="admin-action-button"
                                    disabled={
                                      recoveryActionId === request.request_id
                                    }
                                    onClick={() =>
                                      void handleRecoveryReview(
                                        request,
                                        "APPROVED"
                                      )
                                    }
                                  >
                                    {recoveryActionId === request.request_id
                                      ? "Processing..."
                                      : "Approve"}
                                  </button>

                                  <button
                                    className="admin-action-button"
                                    disabled={
                                      recoveryActionId === request.request_id
                                    }
                                    onClick={() =>
                                      void handleRecoveryReview(
                                        request,
                                        "REJECTED"
                                      )
                                    }
                                  >
                                    Reject
                                  </button>
                                </>
                              ) : (
                                "Reviewed"
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>

                    {recoveryRequests.length === 0 && <Empty />}
                  </div>
                )}
              </section>
            )}
            {section === "offers" && (
              <OffersManagement restaurants={restaurants} />
            )}
          </>
        )}
      </main>
      {selectedOrder && (
        <div className="admin-modal-overlay">
          <div className="admin-order-modal">
            <div className="admin-modal-header">
              <div>
                <h2>Order Details</h2>
                <p>{selectedOrder.order_id}</p>
              </div>

              <button
                className="admin-modal-close"
                onClick={() => setSelectedOrder(null)}
              >
                ×
              </button>
            </div>

            <div className="admin-order-details-grid">
              <div><strong>Status</strong><span>{selectedOrder.status}</span></div>
              <div><strong>Customer ID</strong><span>{selectedOrder.customer_id}</span></div>
              <div><strong>Restaurant</strong><span>{selectedOrder.restaurant_name || selectedOrder.restaurant_id}</span></div>
              <div><strong>Restaurant ID</strong><span>{selectedOrder.restaurant_id}</span></div>

              <div><strong>Subtotal</strong><span>{money(selectedOrder.subtotal)}</span></div>
              <div><strong>Delivery Fee</strong><span>{money(selectedOrder.delivery_fee)}</span></div>
              <div><strong>Peak Fee</strong><span>{money(selectedOrder.peak_fee)}</span></div>
              <div><strong>Surge Fee</strong><span>{money(selectedOrder.surge_fee)}</span></div>
              <div><strong>Total</strong><span>{money(selectedOrder.total)}</span></div>

              <div><strong>Commission Rate</strong><span>{selectedOrder.commission_rate}%</span></div>
              <div><strong>Commission Amount</strong><span>{money(selectedOrder.commission_amount)}</span></div>
              <div><strong>Restaurant Earnings</strong><span>{money(selectedOrder.restaurant_earning)}</span></div>

              <div><strong>Payment Method</strong><span>{selectedOrder.payment_method || "N/A"}</span></div>
              <div><strong>Payment Status</strong><span>{selectedOrder.payment_status || "N/A"}</span></div>
              <div><strong>Delivery Partner</strong><span>{selectedOrder.delivery_partner || "Not assigned"}</span></div>
              <div><strong>Delivery Status</strong><span>{selectedOrder.delivery_status || "N/A"}</span></div>
              <div><strong>Delivery Distance</strong><span>{selectedOrder.delivery_distance_km} km</span></div>
              <div><strong>Created At</strong><span>{selectedOrder.created_at ? new Date(selectedOrder.created_at).toLocaleString() : "N/A"}</span></div>
            </div>

            {/* Admin Order Status Update */}
            {["PLACED", "ACCEPTED", "PREPARING"].includes(
              selectedOrder.status.toUpperCase()
            ) && (
              <div className="admin-order-update">
                <h3>Update Order Status</h3>

                <select
                  value={newOrderStatus}
                  onChange={(event) =>
                    setNewOrderStatus(event.target.value)
                  }
                >
                  {selectedOrder.status.toUpperCase() === "PLACED" && (
                    <option value="ACCEPTED">Accept Order</option>
                  )}

                  {selectedOrder.status.toUpperCase() === "ACCEPTED" && (
                    <option value="PREPARING">Preparing</option>
                  )}

                  {selectedOrder.status.toUpperCase() === "PREPARING" && (
                    <option value="READY_FOR_PICKUP">
                      Ready for Pickup
                    </option>
                  )}
                </select>

                <button
                  className="admin-action-button"
                  disabled={updatingOrder || !newOrderStatus}
                  onClick={() => void handleUpdateOrderStatus()}
                >
                  {updatingOrder ? "Updating..." : "Update Status"}
                </button>
              </div>
            )}

          </div>
        </div>
      )}
    </div>
  );
}

function StatCard({
  icon,
  title,
  value,
}: {
  icon: string;
  title: string;
  value: string | number | undefined;
}) {
  return (
    <div className="admin-stat-card">
      <div className="admin-stat-icon">{icon}</div>
      <p>{title}</p>
      <h2>{value ?? "—"}</h2>
    </div>
  );
}

function Status({ value }: { value: string }) {
  const normalized = value.toLowerCase();
  const className =
    normalized === "open" ||
    normalized === "available" ||
    normalized === "active" ||
    normalized === "delivered"
      ? "success"
      : normalized === "closed" ||
        normalized === "offline" ||
        normalized === "inactive"
      ? "muted"
      : "warning";

  return <span className={`admin-status ${className}`}>{value}</span>;
}

function OrderTable({ orders, onViewOrder, }: { orders: AdminOrder[], onViewOrder: (order: AdminOrder) => void; }) {
  return (
    <div className="admin-table-wrap">
      <table className="admin-table">
        <thead>
          <tr>
            <th>Order ID</th>
            <th>Restaurant</th>
            <th>Status</th>
            <th>Payment</th>
            <th>Total</th>
            <th>Delivery Partner</th>
            <th>Date</th>
            <th>Action</th>
          </tr>
        </thead>
        <tbody>
          {orders.map((order) => (
            <tr key={order.order_id}>
              <td>
                <strong>#{order.order_id.slice(0, 8)}</strong>
              </td>
              <td>{order.restaurant_name || "—"}</td>
              <td><Status value={order.status} /></td>
              <td>
                <Status value={order.payment_status || "UNKNOWN"} />
              </td>
              <td><strong>{money(order.total)}</strong></td>
              <td>{order.delivery_partner || "Not assigned"}</td>
              <td>
                {order.created_at
                  ? new Date(order.created_at).toLocaleDateString("en-IN")
                  : "—"}
              </td>
              <td>
                <button
                  className="admin-action-button"
                  onClick={() => onViewOrder(order)}
                >
                  View Details
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {orders.length === 0 && <Empty />}
    </div>
  );
}


function OffersManagement({
  restaurants,
}: {
  restaurants: AdminRestaurant[];
}) {
  const [offers, setOffers] = useState<AdminOffer[]>([]);
  const [offersLoading, setOffersLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [actionId, setActionId] = useState("");
  const [editingOfferId, setEditingOfferId] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const [formError, setFormError] = useState("");

  
  const emptyForm = {
    title: "",
    description: "",
    offer_category: "COUPON" as AdminOfferPayload["offer_category"],
    target: "DELIVERY" as AdminOfferPayload["target"],
    trigger_type: "COUPON" as AdminOfferPayload["trigger_type"],
    code: "",
    discount_type: "FIXED" as AdminOfferPayload["discount_type"],
    discount_value: "50",
    max_discount: "",
    min_order_value: "0",
    start_at: "",
    end_at: "",
    usage_limit: "",
    is_active: true,

    // Advanced promotion settings
    eligibility_type: "ALL_CUSTOMERS" as AdminOfferPayload["eligibility_type"],
    per_user_limit: "",
    restaurant_id: "",
    offer_type: "DISCOUNT" as AdminOfferPayload["offer_type"],
    buy_quantity: "",
    free_quantity: "",
    platform_funding_percent: "100",
    restaurant_funding_percent: "0",
    restaurant_participation_required: false,
    allow_platform_only: true,
    platform_budget: "",
  };


  const [form, setForm] = useState(emptyForm);

  const loadOffers = useCallback(async () => {
    try {
      setOffersLoading(true);
      const data = await getAdminOffers();
      setOffers(data.offers);
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : "Unable to load offers."
      );
    } finally {
      setOffersLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadOffers();
  }, [loadOffers]);

  function resetForm() {
    setForm(emptyForm);
    setEditingOfferId(null);
    setFormError("");
  }

  function editOffer(offer: AdminOffer) {
    const toLocalDateTime = (value: string) => {
      const date = new Date(value);
      const offset = date.getTimezoneOffset() * 60000;
      return new Date(date.getTime() - offset)
        .toISOString()
        .slice(0, 16);
    };

    setEditingOfferId(offer.id);
    setForm({
      title: offer.title,
      description: offer.description || "",
      offer_category: offer.offer_category,
      target: offer.target,
      trigger_type: offer.trigger_type,
      code: offer.code || "",
      discount_type: offer.discount_type,
      discount_value: String(offer.discount_value),
      max_discount: offer.max_discount === null
        ? ""
        : String(offer.max_discount),
      min_order_value: String(offer.min_order_value),
      start_at: toLocalDateTime(offer.start_at),
      end_at: toLocalDateTime(offer.end_at),
      usage_limit: offer.usage_limit === null
        ? ""
        : String(offer.usage_limit),
      is_active: offer.is_active,
      // Advanced promotion settings
      eligibility_type: offer.eligibility_type,
      per_user_limit: offer.per_user_limit === null
        ? ""
        : String(offer.per_user_limit),
      restaurant_id: offer.restaurant_id || "",
      offer_type: offer.offer_type,
      buy_quantity: offer.buy_quantity === null
        ? ""
        : String(offer.buy_quantity),
      free_quantity: offer.free_quantity === null
        ? ""
        : String(offer.free_quantity),
      platform_funding_percent: String(offer.platform_funding_percent),
      restaurant_funding_percent: String(offer.restaurant_funding_percent),
      restaurant_participation_required: offer.restaurant_participation_required,
      allow_platform_only: offer.allow_platform_only,
      platform_budget: offer.platform_budget === null
        ? ""
        : String(offer.platform_budget),
        });

    setFormError("");
    setMessage("");
  }

  async function handleSaveOffer(
    event: SyntheticEvent<HTMLFormElement>
  ) {
    event.preventDefault();
    setFormError("");
    setMessage("");

    if (!form.start_at || !form.end_at) {
      setFormError("Please select the offer start and end dates.");
      return;
    }

    if (new Date(form.end_at) <= new Date(form.start_at)) {
      setFormError("End date must be after start date.");
      return;
    }

    if (form.trigger_type === "COUPON" && !form.code.trim()) {
      setFormError("Please enter a coupon code.");
      return;
    }

    const platformFunding = Number(form.platform_funding_percent);
    const restaurantFunding = Number(form.restaurant_funding_percent);

    if (
      !Number.isFinite(platformFunding) ||
      !Number.isFinite(restaurantFunding) ||
      platformFunding < 0 ||
      restaurantFunding < 0 ||
      platformFunding + restaurantFunding !== 100
    ) {
      setFormError("Platform and restaurant funding must total 100%.");
      return;
    }

    if (
    restaurantFunding > 0 &&
    !form.restaurant_participation_required
  ) {
    setFormError(
      "Enable Restaurant Participation Required when restaurant funding is above 0%."
    );
    return;
  }

  if (
    form.restaurant_participation_required &&
    restaurantFunding <= 0
  ) {
    setFormError(
      "Restaurant participation requires positive restaurant funding."
    );
    return;
  }

    if (
      form.offer_type === "BOGO" &&
      (
        Number(form.buy_quantity) < 1 ||
        Number(form.free_quantity) < 1
      )
    ) {
      setFormError("BOGO requires valid buy and free quantities.");
      return;
    }

    
    const payload: AdminOfferPayload = {
      title: form.title.trim(),
      description: form.description.trim() || null,

      offer_category: form.offer_category,
      target: form.target,
      trigger_type: form.trigger_type,

      code: form.trigger_type === "COUPON"
        ? form.code.trim().toUpperCase()
        : null,

      discount_type: form.discount_type,
      discount_value: Number(form.discount_value),

      max_discount:
        form.discount_type === "PERCENTAGE" && form.max_discount
          ? Number(form.max_discount)
          : null,

      min_order_value: Number(form.min_order_value),

      start_at: new Date(form.start_at).toISOString(),
      end_at: new Date(form.end_at).toISOString(),

      usage_limit: form.usage_limit
        ? Number(form.usage_limit)
        : null,

      is_active: form.is_active,

      // Advanced promotion settings
      eligibility_type: form.eligibility_type,

      per_user_limit: form.per_user_limit
        ? Number(form.per_user_limit)
        : null,

      restaurant_id: form.restaurant_id.trim() || null,

      offer_type: form.offer_type,

      buy_quantity:
        form.offer_type === "BOGO" && form.buy_quantity
          ? Number(form.buy_quantity)
          : null,

      free_quantity:
        form.offer_type === "BOGO" && form.free_quantity
          ? Number(form.free_quantity)
          : null,

      platform_funding_percent: Number(form.platform_funding_percent),
      restaurant_funding_percent: Number(form.restaurant_funding_percent),

      restaurant_participation_required:
        form.restaurant_participation_required,

      allow_platform_only: form.allow_platform_only,

      platform_budget: form.platform_budget
        ? Number(form.platform_budget)
        : null,
    };


    try {
      setSaving(true);

      const result = editingOfferId
        ? await updateAdminOffer(editingOfferId, payload)
        : await createAdminOffer(payload);

      setMessage(result.message);
      resetForm();
      await loadOffers();
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : "Unable to save offer."
      );
    } finally {
      setSaving(false);
    }
  }

  async function handleToggleStatus(offer: AdminOffer) {
    try {
      setActionId(offer.id);
      setMessage("");
      const result = await updateAdminOfferStatus(
        offer.id,
        !offer.is_active
      );
      setMessage(result.message);
      await loadOffers();
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : "Unable to update offer."
      );
    } finally {
      setActionId("");
    }
  }

  async function handleDeleteOffer(offer: AdminOffer) {
    if (!window.confirm(`Delete offer "${offer.title}"?`)) return;

    try {
      setActionId(offer.id);
      setMessage("");
      const result = await deleteAdminOffer(offer.id);
      setMessage(result.message);
      await loadOffers();
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : "Unable to delete offer."
      );
    } finally {
      setActionId("");
    }
  }

  return (
    <section className="admin-panel">
      <div className="admin-panel-heading">
        <h2>Offer Management ({offers.length})</h2>
        <button onClick={() => void loadOffers()}>Refresh Offers</button>
      </div>

      {message && <div className="admin-notice">{message}</div>}
      {formError && <div className="admin-error">{formError}</div>}

      <h3>{editingOfferId ? "Edit Offer" : "Create New Offer"}</h3>

      <form className="admin-offer-form" onSubmit={handleSaveOffer}>
        <label>
          Offer Title
          <input
            required
            value={form.title}
            onChange={(e) => setForm({ ...form, title: e.target.value })}
          />
        </label>

        <label>
          Description
          <input
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
          />
        </label>

        <label>
          Offer Category
          <select
            value={form.offer_category}
            onChange={(e) => setForm({
              ...form,
              offer_category: e.target.value as AdminOfferPayload["offer_category"],
            })}
          >
            <option value="COUPON">Coupon</option>
            <option value="FESTIVAL">Festival</option>
            <option value="ORDER_VALUE">Order Value</option>
          </select>
        </label>

        <label>
          Discount Target
          <select
            value={form.target}
            onChange={(e) => setForm({
              ...form,
              target: e.target.value as AdminOfferPayload["target"],
            })}
          >
            <option value="DELIVERY">Delivery Fee</option>
            <option value="FOOD">Food Order</option>
          </select>
        </label>

        <label>
          Trigger Type
          <select
            value={form.trigger_type}
            onChange={(e) => setForm({
              ...form,
              trigger_type: e.target.value as AdminOfferPayload["trigger_type"],
            })}
          >
            <option value="COUPON">Coupon Code</option>
            <option value="AUTOMATIC">Automatic</option>
          </select>
        </label>

        {form.trigger_type === "COUPON" && (
          <label>
            Coupon Code
            <input
              value={form.code}
              onChange={(e) => setForm({ ...form, code: e.target.value })}
              placeholder="Example: SAVE50"
              required
            />
          </label>
        )}

        <label>
          Discount Type
          <select
            value={form.discount_type}
            onChange={(e) => setForm({
              ...form,
              discount_type: e.target.value as AdminOfferPayload["discount_type"],
            })}
          >
            <option value="FIXED">Fixed Amount (₹)</option>
            <option value="PERCENTAGE">Percentage (%)</option>
          </select>
        </label>

        <label>
          Discount Value
          <input
            type="number"
            min="0.01"
            step="0.01"
            required
            value={form.discount_value}
            onChange={(e) => setForm({ ...form, discount_value: e.target.value })}
          />
        </label>

        {form.discount_type === "PERCENTAGE" && (
          <label>
            Maximum Discount (₹)
            <input
              type="number"
              min="0.01"
              step="0.01"
              value={form.max_discount}
              onChange={(e) => setForm({ ...form, max_discount: e.target.value })}
            />
          </label>
        )}

        <label>
          Minimum Order Value (₹)
          <input
            type="number"
            min="0"
            value={form.min_order_value}
            onChange={(e) => setForm({ ...form, min_order_value: e.target.value })}
          />
        </label>

        <label>
          Start Date and Time
          <input
            type="datetime-local"
            required
            value={form.start_at}
            onChange={(e) => setForm({ ...form, start_at: e.target.value })}
          />
        </label>

        <label>
          End Date and Time
          <input
            type="datetime-local"
            required
            value={form.end_at}
            onChange={(e) => setForm({ ...form, end_at: e.target.value })}
          />
        </label>

        <label>
          Usage Limit (optional)
          <input
            type="number"
            min="1"
            value={form.usage_limit}
            onChange={(e) => setForm({ ...form, usage_limit: e.target.value })}
          />
        </label>

        <label className="admin-offer-checkbox">
          <input
            type="checkbox"
            checked={form.is_active}
            onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
          />
          Offer Active
        </label>
        
        {/* ADVANCED PROMOTION SETTINGS */}
        <div className="admin-offer-advanced">
          <h4>Advanced Promotion Settings</h4>

          <div className="admin-offer-advanced-grid">
            <label>
              Customer Eligibility
              <select
                value={form.eligibility_type}
                onChange={(e) =>
                  setForm({
                    ...form,
                    eligibility_type: e.target.value as AdminOfferPayload["eligibility_type"],
                  })
                }
              >
                <option value="ALL_CUSTOMERS">All Customers</option>
                <option value="NEW_CUSTOMERS">New Customers Only</option>
                <option value="EXISTING_CUSTOMERS">Existing Customers Only</option>
              </select>
            </label>

            <label>
              Per Customer Usage Limit
              <input
                type="number"
                min="1"
                value={form.per_user_limit}
                placeholder="Unlimited"
                onChange={(e) =>
                  setForm({ ...form, per_user_limit: e.target.value })
                }
              />
            </label>

            <label>
              Offer Type
              <select
                value={form.offer_type}
                onChange={(e) =>
                  setForm({
                    ...form,
                    offer_type: e.target.value as AdminOfferPayload["offer_type"],
                  })
                }
              >
                <option value="DISCOUNT">Normal Discount</option>
                <option value="BOGO">Buy One Get One (BOGO)</option>
              </select>
            </label>

            {form.offer_type === "BOGO" && (
              <>
                <label>
                  Buy Quantity
                  <input
                    type="number"
                    min="1"
                    value={form.buy_quantity}
                    onChange={(e) =>
                      setForm({ ...form, buy_quantity: e.target.value })
                    }
                    required
                  />
                </label>

                <label>
                  Free Quantity
                  <input
                    type="number"
                    min="1"
                    value={form.free_quantity}
                    onChange={(e) =>
                      setForm({ ...form, free_quantity: e.target.value })
                    }
                    required
                  />
                </label>
              </>
            )}

            <label>
              Restaurant Scope
              <select
                value={form.restaurant_id}
                onChange={(e) =>
                  setForm({ ...form, restaurant_id: e.target.value })
                }
              >
                <option value="">All Restaurants (Global Offer)</option>
                {restaurants.map((restaurant) => (
                  <option key={restaurant.id} value={restaurant.id}>
                    {restaurant.name}
                  </option>
                ))}
              </select>
            </label>

            <label>
              Platform Funding (%)
              <input
                type="number"
                min="0"
                max="100"
                value={form.platform_funding_percent}
                onChange={(e) =>
                  setForm({
                    ...form,
                    platform_funding_percent: e.target.value,
                  })
                }
              />
            </label>

            <label>
              Restaurant Funding (%)
              <input
                type="number"
                min="0"
                max="100"
                value={form.restaurant_funding_percent}
                onChange={(e) =>
                  setForm({
                    ...form,
                    restaurant_funding_percent: e.target.value,
                  })
                }
              />
            </label>

            <label>
              Platform Budget (₹)
              <input
                type="number"
                min="0"
                value={form.platform_budget}
                placeholder="Unlimited"
                onChange={(e) =>
                  setForm({ ...form, platform_budget: e.target.value })
                }
              />
            </label>

            <label className="admin-offer-checkbox">
              <input
                type="checkbox"
                checked={form.restaurant_participation_required}
                onChange={(e) =>
                  setForm({
                    ...form,
                    restaurant_participation_required: e.target.checked,
                  })
                }
              />
              Restaurant Participation Required
            </label>

            <label className="admin-offer-checkbox">
              <input
                type="checkbox"
                checked={form.allow_platform_only}
                onChange={(e) =>
                  setForm({
                    ...form,
                    allow_platform_only: e.target.checked,
                  })
                }
              />
              Allow Platform-Only Funding
            </label>
          </div>

          <p className="admin-offer-help">
            Platform and restaurant funding percentages must total 100%.
            Platform budget limits the platform contribution.
          </p>
        </div>

        <div className="admin-offer-form-actions">
          <button type="submit" disabled={saving}>
            {saving
              ? "Saving..."
              : editingOfferId
              ? "Update Offer"
              : "Create Offer"}
          </button>

          {editingOfferId && (
            <button type="button" onClick={resetForm}>
              Cancel Edit
            </button>
          )}
        </div>
      </form>

      <h3>Existing Offers</h3>

      {offersLoading ? (
        <div className="admin-loading">Loading offers...</div>
      ) : offers.length === 0 ? (
        <Empty />
      ) : (
        <div className="admin-table-wrap">
          <table className="admin-table">
            <thead>
              <tr>
                <th>Title</th>
                <th>Code</th>
                <th>Category</th>
                <th>Target</th>
                <th>Discount</th>
                <th>Minimum Order</th>
                <th>Validity</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {offers.map((offer) => (
                <tr key={offer.id}>
                  <td><strong>{offer.title}</strong></td>
                  <td>{offer.code || "Automatic"}</td>
                  <td>{offer.offer_category}</td>
                  <td>{offer.target}</td>
                  <td>
                    {offer.discount_type === "FIXED"
                      ? money(offer.discount_value)
                      : `${offer.discount_value}%`}
                  </td>
                  <td>{money(offer.min_order_value)}</td>
                  <td>
                    {new Date(offer.start_at).toLocaleDateString("en-IN")}
                    {" – "}
                    {new Date(offer.end_at).toLocaleDateString("en-IN")}
                  </td>
                  <td><Status value={offer.is_active ? "ACTIVE" : "INACTIVE"} /></td>
                  <td>
                    <button
                      className="admin-action-button"
                      disabled={actionId === offer.id}
                      onClick={() => editOffer(offer)}
                    >
                      Edit
                    </button>
                    <button
                      className="admin-action-button"
                      disabled={actionId === offer.id}
                      onClick={() => void handleToggleStatus(offer)}
                    >
                      {offer.is_active ? "Deactivate" : "Activate"}
                    </button>
                    <button
                      className="admin-action-button"
                      disabled={actionId === offer.id}
                      onClick={() => void handleDeleteOffer(offer)}
                    >
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}


function Empty() {
  return <div className="admin-empty">No records available.</div>;
}

export default AdminDashboard;