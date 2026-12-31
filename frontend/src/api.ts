
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

// ==========================================
// TOKEN STORAGE
// ==========================================

const CUSTOMER_TOKEN_KEY = "twiggy_access_token";
const RESTAURANT_TOKEN_KEY = "twiggy_restaurant_token";
const DELIVERY_TOKEN_KEY = "twiggy_delivery_token";
const ADMIN_TOKEN_KEY = "twiggy_admin_token";

type UserRole = "customer" | "restaurant" | "delivery" | "admin";

function getTokenKey(role: UserRole): string {
  switch (role) {
    case "customer":
      return CUSTOMER_TOKEN_KEY;
    case "restaurant":
      return RESTAURANT_TOKEN_KEY;
    case "delivery":
      return DELIVERY_TOKEN_KEY;
    case "admin":
      return ADMIN_TOKEN_KEY;
  }
}

function getToken(role: UserRole): string | null {
  return sessionStorage.getItem(getTokenKey(role));
}

function saveToken(role: UserRole, token: string): void {
  sessionStorage.setItem(getTokenKey(role), token);
}

function removeToken(role: UserRole): void {
  sessionStorage.removeItem(getTokenKey(role));
}

// ==========================================
// COMMON API REQUEST
// ==========================================

async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  role?: UserRole
): Promise<T> {
  const token = role ? getToken(role) : null;

  const headers = new Headers(options.headers);

  if (
    options.body &&
    !(options.body instanceof FormData)
  ) {
    headers.set("Content-Type", "application/json");
  }

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  let response: Response;

  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers,
    });
  } catch {
    throw new Error(
      "Unable to connect to the server. Please check whether the backend is running."
    );
  }

  const data = await response.json().catch(() => ({}));

  if (response.status === 401 && role) {
    removeToken(role);

    throw new Error(
      "Your session has expired. Please log in again."
    );
  }

  if (!response.ok) {
    const detail =
      data?.detail ||
      data?.message ||
      `Request failed: ${response.status}`;

    throw new Error(
      typeof detail === "string"
        ? detail
        : JSON.stringify(detail)
    );
  }

  return data as T;
}

// ==========================================
// INTERFACES
// ==========================================

export interface Restaurant {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  rating: number;
  is_open: boolean;
  price_band: string | number;
  image_url?: string | null;
}

export interface RestaurantSearchResponse {
  count: number;
  restaurants: Restaurant[];
}

export interface Dish {
  id: string;
  name: string;
  veg_type: string;
  jain_friendly: boolean;
  spice_level: string;
  allergens: string[];
  price: number;
  prep_minutes: number;
  rating: number;
  image_url?: string | null;
}

export interface RestaurantMenuResponse {
  restaurant: {
    id: string;
    name: string;
    city: string;
    cuisine: string;
    is_open: boolean;
  };
  count: number;
  menu: Dish[];
}

export interface ChatResponse {
  reply: string;
  history: unknown[];
}

export interface RegisterRequest {
  full_name: string;
  email: string;
  password: string;
  city: string;
  phone: string;
}

export interface LoginResponse {
  message: string;
  access_token: string;
  token_type: string;
  user_id: string;
  full_name: string | null;
  email: string;
}

export interface DeliveryAddress {
  line1: string;
  line2?: string | null;
  city: string;
  state: string;
  pincode: string;
  latitude?: number | null;
  longitude?: number | null;
}

export interface CustomerProfile {
  user_id: string;
  email: string | null;
  full_name: string | null;
  phone: string | null;
  diet: string;
  allergens: string[];
  city: string;
  budget: number;
  address: DeliveryAddress | null;
}

export interface CustomerProfileUpdateRequest {
  full_name: string;
  phone: string;
  city: string;
  diet: "veg" | "nonveg";
  budget: number;
}

export interface AddressRequest {
  line1: string;
  line2?: string | null;
  city: string;
  state: string;
  pincode: string;
  latitude?: number | null;
  longitude?: number | null;
}

// ==========================================
// ROLE AUTHENTICATION TYPES
// ==========================================

export interface RoleLoginResponse {
  message: string;
  access_token: string;
  token_type: string;
  account_id?: string;
  restaurant_id?: string;
  partner_id?: string;
  full_name?: string;
  city?: string;
  is_available?: boolean;
}

export interface RestaurantRegisterRequest {
  restaurant_id: string;
  email: string;
  password: string;
  full_name: string;
}

export interface DeliveryRegisterRequest {
  full_name: string;
  email: string;
  password: string;
  phone: string;
  city: string;
}

export interface RestaurantAccount {
  account_id: string;
  restaurant_id: string;
  email: string;
  full_name: string;
  restaurant?: Restaurant;
}

export async function getRestaurantAccountProfile(): Promise<RestaurantAccount> {
  return apiRequest<RestaurantAccount>(
    "/api/restaurant/auth/me",
    {},
    "restaurant"
  );
}

export interface DeliveryPartnerProfile {
  partner_id: string;
  full_name: string;
  email: string;
  phone: string;
  city: string;
  is_available: boolean;
  is_active?: boolean;
}

// ==========================================
// ORDER TYPES
// ==========================================

export interface OrderItem {
  id?: string;
  dish_id?: string;
  dish_name?: string;
  name?: string;
  quantity: number;
  unit_price?: number;
  price?: number;
}

export interface RestaurantOrder {
  id: string;
  order_id?: string;
  user_id?: string;
  restaurant_id?: string;
  status: string;
  subtotal: number;
  delivery_fee: number;
  total: number;
  delivery_address?: DeliveryAddress | Record<string, unknown>;
  created_at?: string;
  items?: OrderItem[];

  delivery?: {
    assignment_id?: string;
    assignment_status?: string;
    partner_id?: string;
    partner_name?: string;
  } | null;

  delivery_assignment?: {
    id?: string;
    status: string;
    partner_id?: string;
    partner_name?: string;
  } | null;
}

export interface DeliveryOrder {
  assignment_id?: string | null;
  order_id: string;
  assignment_status: string;
  order_status: string;
  total: number;
  delivery_fee?: number;
  delivery_address: DeliveryAddress | Record<string, unknown>;
  assigned_at?: string | null;
  restaurant_id?: string | null;
  restaurant_name?: string | null;
  restaurant_address?: string | null;
  customer_name?: string | null;
  customer_phone?: string | null;
  request_type?: "OPEN" | "ACTIVE";
}

export interface DeliveryOrdersResponse {
  partner_id: string;
  is_available: boolean;
  total: number;
  open_requests: DeliveryOrder[];
  active_orders: DeliveryOrder[];
  orders?: DeliveryOrder[];
}

// ==========================================
// CUSTOMER AUTHENTICATION
// ==========================================

export function isLoggedIn(): boolean {
  return Boolean(getToken("customer"));
}

export function logout(): void {
  removeToken("customer");
}

export async function registerCustomer(
  details: RegisterRequest
): Promise<{
  message: string;
  user_id: string;
  full_name: string;
  email: string;
}> {
  return apiRequest("/api/auth/register", {
    method: "POST",
    body: JSON.stringify(details),
  });
}

export async function loginCustomer(
  email: string,
  password: string
): Promise<LoginResponse> {
  const data = await apiRequest<LoginResponse>(
    "/api/auth/login",
    {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }
  );

  saveToken("customer", data.access_token);

  return data;
}

// ==========================================
// CUSTOMER PROFILE
// ==========================================

export async function getCustomerProfile(): Promise<CustomerProfile> {
  return apiRequest(
    "/api/me",
    {},
    "customer"
  );
}

export async function updateCustomerProfile(
  details: CustomerProfileUpdateRequest
): Promise<CustomerProfile> {
  return apiRequest<CustomerProfile>(
    "/api/me/profile",
    {
      method: "PUT",
      body: JSON.stringify(details),
    },
    "customer"
  );
}

export async function updateCustomerBudget(
  budget: number
): Promise<{
  success: boolean;
  message: string;
  budget: number;
}> {
  return apiRequest(
    "/api/me/budget",
    {
      method: "PUT",
      body: JSON.stringify({ budget }),
    },
    "customer"
  );
}

export async function updateDeliveryAddress(
  address: AddressRequest
): Promise<{
  message: string;
  address: DeliveryAddress;
}> {
  return apiRequest(
    "/api/me/address",
    {
      method: "PUT",
      body: JSON.stringify(address),
    },
    "customer"
  );
}

// ==========================================
// RESTAURANT SEARCH
// ==========================================

export async function searchRestaurants(
  city: string,
  cuisine?: string,
  minRating: number = 0,
  isOpen: boolean = true
): Promise<RestaurantSearchResponse> {
  const params = new URLSearchParams({
    city,
    min_rating: String(minRating),
    is_open: String(isOpen),
  });

  if (cuisine?.trim()) {
    params.append("cuisine", cuisine.trim());
  }

  return apiRequest(
    `/api/restaurants/search?${params.toString()}`
  );
}

// ==========================================
// RESTAURANT MENU
// ==========================================

export async function getRestaurantMenu(restaurantId: string) {
  return apiRequest<any>(
    `/api/restaurants/${encodeURIComponent(restaurantId)}/menu`
  );
}

// ==========================================
// TWIGGY GENIE AI CHAT
// ==========================================

export async function chatWithGenie(
  message: string,
  history: unknown[] = []
): Promise<ChatResponse> {
  return apiRequest(
    "/api/chat",
    {
      method: "POST",
      body: JSON.stringify({ message, history }),
    },
    "customer"
  );
}

// ==========================================
// RESTAURANT AUTHENTICATION
// ==========================================

export async function registerRestaurant(
  details: RestaurantRegisterRequest
): Promise<{
  message: string;
  account_id: string;
  restaurant_id: string;
}> {
  return apiRequest(
    "/api/restaurant/auth/signup",
    {
      method: "POST",
      body: JSON.stringify(details),
    }
  );
}

export async function loginRestaurant(
  email: string,
  password: string
): Promise<RoleLoginResponse> {
  const data = await apiRequest<RoleLoginResponse>(
    "/api/restaurant/auth/login",
    {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }
  );

  saveToken("restaurant", data.access_token);

  return data;
}


export interface RestaurantRecoveryRequest {
  restaurant_id: string;
  new_email: string;
  new_password: string;
  reason: string;
}

export interface RestaurantRecoveryResponse {
  message: string;
  request_id: string;
  restaurant_id: string;
  status: string;
}

export async function requestRestaurantAccountRecovery(
  details: RestaurantRecoveryRequest
): Promise<RestaurantRecoveryResponse> {
  return apiRequest<RestaurantRecoveryResponse>(
    "/api/restaurant/auth/recovery/request",
    {
      method: "POST",
      body: JSON.stringify(details),
    }
  );
}

export async function getRestaurantProfile(): Promise<RestaurantAccount> {
  return apiRequest(
    "/api/restaurant/auth/me",
    {},
    "restaurant"
  );
}

export function isRestaurantLoggedIn(): boolean {
  return Boolean(getToken("restaurant"));
}

export function logoutRestaurant(): void {
  removeToken("restaurant");
}


// ==========================================
// CUSTOMER AVAILABLE OFFERS
// ==========================================

export interface CustomerOffer {
  id: string;
  title: string;
  description: string | null;

  offer_category: string;
  target: "FOOD" | "DELIVERY";
  trigger_type: "COUPON" | "AUTOMATIC";
  code: string | null;

  discount_type: "FIXED" | "PERCENTAGE";
  discount_value: number;
  max_discount: number | null;
  min_order_value: number;

  start_at: string | null;
  end_at: string | null;

  restaurant_id: string | null;
  restaurant_name: string | null;

  eligibility_type: string;
}

export interface CustomerOffersResponse {
  total_offers: number;
  offers: CustomerOffer[];
}

export async function getAvailableCustomerOffers(): Promise<CustomerOffersResponse> {
  return apiRequest<CustomerOffersResponse>(
    "/api/offers/available",
    {},
    "customer"
  );
}

// ==========================================
// RESTAURANT OFFER MANAGEMENT
// ==========================================

export interface RestaurantOffer {
  offer_id: string;
  title: string;
  description: string | null;
  offer_category: string;
  target: "FOOD" | "DELIVERY";
  trigger_type: "COUPON" | "AUTOMATIC";
  code: string | null;
  discount_type: "FIXED" | "PERCENTAGE";
  discount_value: number;
  max_discount: number | null;
  min_order_value: number;
  start_at: string | null;
  end_at: string | null;
  offer_type: "DISCOUNT" | "BOGO";
  platform_funding_percent: number;
  restaurant_funding_percent: number;
  restaurant_participation_required: boolean;
  participation_status:
    | "ACCEPTED"
    | "DECLINED"
    | "NOT_RESPONDED";
}

export interface RestaurantOffersResponse {
  restaurant_id: string;
  total_offers: number;
  offers: RestaurantOffer[];
}

export async function getRestaurantOffers(): Promise<RestaurantOffersResponse> {
  return apiRequest(
    "/api/restaurant/manage/offers",
    {},
    "restaurant"
  );
}

export async function updateRestaurantOfferParticipation(
  offerId: string,
  status: "ACCEPTED" | "DECLINED"
) {
  return apiRequest(
    `/api/restaurant/manage/offers/${encodeURIComponent(offerId)}/participation`,
    {
      method: "POST",
      body: JSON.stringify({ status }),
    },
    "restaurant"
  );
}
// ==========================================
// RESTAURANT ORDER MANAGEMENT
// ==========================================

export async function getRestaurantOrders(): Promise<RestaurantOrder[]> {
  const data = await apiRequest<any>(
    "/api/restaurant/manage/orders",
    {},
    "restaurant"
  );

  return Array.isArray(data)
    ? data
    : data.orders || [];
}

export async function acceptRestaurantOrder(orderId: string) {
  return apiRequest(
    `/api/restaurant/manage/orders/${encodeURIComponent(orderId)}/accept`,
    { method: "POST" },
    "restaurant"
  );
}

export async function rejectRestaurantOrder(orderId: string) {
  return apiRequest(
    `/api/restaurant/manage/orders/${encodeURIComponent(orderId)}/reject`,
    { method: "POST" },
    "restaurant"
  );
}

export async function prepareRestaurantOrder(orderId: string) {
  return apiRequest(
    `/api/restaurant/manage/orders/${encodeURIComponent(orderId)}/prepare`,
    { method: "POST" },
    "restaurant"
  );
}

export async function assignDeliveryPartner(orderId: string) {
  return apiRequest(
    `/api/restaurant/manage/orders/${encodeURIComponent(orderId)}/assign-delivery`,
    { method: "POST" },
    "restaurant"
  );
}

export async function markOrderReady(orderId: string) {
  return apiRequest(
    `/api/restaurant/manage/orders/${encodeURIComponent(orderId)}/ready`,
    { method: "POST" },
    "restaurant"
  );
}

// ==========================================
// DELIVERY PARTNER AUTHENTICATION
// ==========================================

export async function registerDeliveryPartner(
  details: DeliveryRegisterRequest
): Promise<{
  message: string;
  partner_id: string;
}> {
  return apiRequest(
    "/api/delivery/auth/signup",
    {
      method: "POST",
      body: JSON.stringify(details),
    }
  );
}

export async function loginDeliveryPartner(
  email: string,
  password: string
): Promise<RoleLoginResponse> {
  const data = await apiRequest<RoleLoginResponse>(
    "/api/delivery/auth/login",
    {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }
  );

  saveToken("delivery", data.access_token);

  return data;
}

export async function getDeliveryPartnerProfile(): Promise<DeliveryPartnerProfile> {
  return apiRequest(
    "/api/delivery/auth/me",
    {},
    "delivery"
  );
}

export function isDeliveryLoggedIn(): boolean {
  return Boolean(getToken("delivery"));
}

export function logoutDeliveryPartner(): void {
  removeToken("delivery");
}

export interface DeliveryEarning {
  order_id: string;
  distance_km: number;
  base_pay: number;
  distance_pay: number;
  peak_bonus: number;
  surge_bonus: number;
  incentive: number;
  tip: number;
  total: number;
  payout_status: string;
  created_at: string;
}

export interface DeliveryEarningsResponse {
  total_earnings: number;
  pending_earnings: number;
  paid_earnings: number;

  today_earnings: number;
  weekly_earnings: number;

  today_deliveries: number;
  weekly_deliveries: number;

  completed_deliveries: number;
  earnings: DeliveryEarning[];
}

export async function getDeliveryEarnings(): Promise<DeliveryEarningsResponse> {
  return apiRequest(
    "/api/delivery/earnings",
    {},
    "delivery"
  );
}
// ==========================================
// DELIVERY PARTNER ORDER MANAGEMENT
// ==========================================

export async function getDeliveryOrders(): Promise<DeliveryOrdersResponse> {
  const data = await apiRequest<any>(
    "/api/delivery/orders",
    {},
    "delivery"
  );

  // Supports both the old array response and the new dashboard response.
  if (Array.isArray(data)) {
    return {
      partner_id: "",
      is_available: true,
      total: data.length,
      open_requests: data.filter(
        (order) =>
          order.assignment_status === "ASSIGNED" ||
          order.assignment_status === "OPEN"
      ),
      active_orders: data.filter(
        (order) =>
          ["ACCEPTED", "PICKED_UP"].includes(order.assignment_status)
      ),
    };
  }

  return {
    partner_id: data.partner_id || "",
    is_available: Boolean(data.is_available),
    total: Number(data.total || 0),
    open_requests: data.open_requests || [],
    active_orders: data.active_orders || [],
    orders: data.orders || [],
  };
}

// ADMIN AUTHENTICATION

export interface AdminLoginResponse {
  message: string;
  access_token: string;
  token_type: string;
  admin: {
    id: string;
    full_name: string;
    email: string;
  };
}

export interface AdminProfile {
  id: string;
  full_name: string;
  email: string;
  is_active: boolean;
}

export async function loginAdmin(
  email: string,
  password: string
): Promise<AdminLoginResponse> {
  const data = await apiRequest<AdminLoginResponse>(
    "/api/admin/auth/login",
    {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }
  );

  saveToken("admin", data.access_token);
  return data;
}

export async function getAdminProfile(): Promise<AdminProfile> {
  return apiRequest("/api/admin/auth/me", {}, "admin");
}

export function isAdminLoggedIn(): boolean {
  return Boolean(getToken("admin"));
}

export function logoutAdmin(): void {
  removeToken("admin");
}



export async function acceptDeliveryOrder(orderId: string) {
  return apiRequest(
    `/api/delivery/orders/${encodeURIComponent(orderId)}/accept`,
    { method: "POST" },
    "delivery"
  );
}

export async function pickupDeliveryOrder(orderId: string) {
  return apiRequest(
    `/api/delivery/orders/${encodeURIComponent(orderId)}/pickup`,
    { method: "POST" },
    "delivery"
  );
}

export async function completeDeliveryOrder(orderId: string) {
  return apiRequest(
    `/api/delivery/orders/${encodeURIComponent(orderId)}/deliver`,
    { method: "POST" },
    "delivery"
  );
}

export async function collectCODPayment(orderId: string) {
  return apiRequest(
    `/api/delivery/orders/${encodeURIComponent(orderId)}/cash-collected`,
    { method: "POST" },
    "delivery"
  );
}

// ==========================================
// DELIVERY AVAILABILITY
// ==========================================

export async function updateDeliveryAvailability(
  isAvailable: boolean
) {
  return apiRequest(
    `/api/delivery/availability?is_available=${isAvailable}`,
    {
      method: "PUT",
    },
    "delivery"
  );
}

export interface CustomerOrder {
  order_id: string;
  status: string;

  // Order price details
  subtotal: number;
  delivery_fee: number;
  peak_fee: number;
  surge_fee: number;
  delivery_distance_km: number;
  offer_discount: number;
  offer_code?: string | null;
  total: number;

  delivery_address: DeliveryAddress | Record<string, unknown>;
  created_at: string | null;

  // Restaurant details
  restaurant: {
    restaurant_id: string;
    name: string;
    city: string;
    cuisine: string;
  } | null;

  // Ordered food items
  items: OrderItem[];

  // Payment details
  payment: {
    method: string;
    status: string;
    provider: string | null;
    amount_paise: number | null;
    razorpay_payment_id: string | null;

    // Refund details
    refund_status: "NONE" | "PENDING" | "PROCESSED" | "FAILED";
    razorpay_refund_id: string | null;
    refunded_at: string | null;
  } | null;

  // Delivery partner details
  delivery: {
    assignment_status: string;
    partner_id: string | null;
    partner_name: string | null;
    partner_phone: string | null;
    assigned_at: string | null;
    picked_up_at: string | null;
    delivered_at: string | null;
  } | null;
}


export async function getCustomerOrders(): Promise<CustomerOrder[]> {
  const data = await apiRequest<{
    total_orders: number;
    orders: CustomerOrder[];
  }>(
    "/api/orders",
    {},
    "customer"
  );

  return data.orders;
}

export async function getCustomerOrder(
  orderId: string
): Promise<CustomerOrder> {
  return apiRequest(
    `/api/orders/${encodeURIComponent(orderId)}`,
    {},
    "customer"
  );
}

export async function cancelOrder(orderId: string) {
  return apiRequest(
    `/api/cart/orders/${encodeURIComponent(orderId)}/cancel`,
    {
      method: "POST",
    },
    "customer"
  );
}

// ==========================================
// CUSTOMER CART + CHECKOUT
// ==========================================
export interface CartItem {
  dish_id: string; dish_name: string; quantity: number; unit_price: number; line_total: number; is_available?: boolean;
}
export interface CartResponse {
  cart_id?: string; restaurant_id?: string | null; items: CartItem[]; subtotal: number; message?: string;
}
export interface CartPreviewResponse extends CartResponse { confirmation_id: string; expires_at: string; requires_confirmation: boolean; }
export interface PlaceCartOrderResponse {
  message: string;
  order_id: string;
  status: string;
  subtotal: number;
  delivery_fee: number;
  total: number;

  payment: {
    method: "RAZORPAY" | "COD";
    status: string;
    amount: number;
    currency: string;
    message?: string;
    razorpay_key_id?: string;
    razorpay_order_id?: string;
    payment_id?: string;
  };

  items: CartItem[];
}
export async function getCart(): Promise<CartResponse> {
  return apiRequest<CartResponse>("/api/cart", {}, "customer");
}
export async function updateCartQuantity(dishId: string, quantity: number) {
  return apiRequest(
    `/api/cart/items/${encodeURIComponent(dishId)}`,
    {
      method: "PATCH",
      body: JSON.stringify({ quantity }),
    },
    "customer"
  );
}

export async function removeCartItem(dishId: string) {
  return apiRequest(
    `/api/cart/items/${encodeURIComponent(dishId)}`,
    { method: "DELETE" },
    "customer"
  );
}

export async function clearCart() {
  return apiRequest(
    "/api/cart/clear",
    { method: "DELETE" },
    "customer"
  );
}
export async function addToCart(dishId: string, quantity = 1): Promise<{message: string}> {
  return apiRequest("/api/cart/add", { method: "POST", body: JSON.stringify({ dish_id: dishId, quantity }) }, "customer");
}
export async function previewCartOrder(): Promise<CartPreviewResponse> {
  return apiRequest("/api/cart/preview", { method: "POST" }, "customer");
}
export type PaymentMethod = "RAZORPAY" | "COD";

export async function placeCartOrder(
  confirmationId: string,
  paymentMethod: PaymentMethod = "RAZORPAY"
): Promise<PlaceCartOrderResponse> {
  return apiRequest(
    "/api/cart/place-order",
    {
      method: "POST",
      body: JSON.stringify({
        confirmation_id: confirmationId,
        payment_method: paymentMethod,
      }),
    },
    "customer"
  );
}


export interface VerifyPaymentRequest {
  order_id: string;
  razorpay_order_id: string;
  razorpay_payment_id: string;
  razorpay_signature: string;
}

export interface VerifyPaymentResponse {
  message: string;
  order_id: string;
  payment_status: string;
  order_status: string;
}

export async function verifyRazorpayPayment(
  details: VerifyPaymentRequest
): Promise<VerifyPaymentResponse> {
  return apiRequest<VerifyPaymentResponse>(
    "/api/payments/verify",
    {
      method: "POST",
      body: JSON.stringify(details),
    },
    "customer"
  );
}

export async function trackCartOrder(orderId: string): Promise<CustomerOrder> {
  return apiRequest(`/api/cart/orders/${encodeURIComponent(orderId)}/track`, {}, "customer");
}


export async function getManagedRestaurantProfile() {
  return apiRequest<any>("/api/restaurant/manage/profile", {}, "restaurant");
}

export async function updateRestaurantEmail(
  newEmail: string,
  password: string
) {
  return apiRequest<{
    message: string;
    account_id: string;
    restaurant_id: string;
    new_email: string;
  }>(
    "/api/restaurant/auth/email",
    {
      method: "PATCH",
      body: JSON.stringify({
        new_email: newEmail,
        password,
      }),
    },
    "restaurant"
  );
}

export async function updateManagedRestaurantProfile(data: {
  description?: string;
  open_hours?: string;
  is_open?: boolean;
}) {
  return apiRequest<any>(
    "/api/restaurant/manage/profile",
    {
      method: "PUT",
      body: JSON.stringify(data),
    },
    "restaurant"
  );
}


// ==========================================
// RESTAURANT DEMO LOGIN
// ==========================================

export async function getDemoRestaurants(): Promise<RestaurantSearchResponse> {
  return apiRequest<RestaurantSearchResponse>(
    "/api/restaurant/auth/demo/restaurants"
  );
}

export async function loginRestaurantDemo(
  restaurantId: string
): Promise<RoleLoginResponse> {
  const data = await apiRequest<RoleLoginResponse>(
    `/api/restaurant/auth/demo/login/${encodeURIComponent(restaurantId)}`,
    { method: "POST" }
  );

  saveToken("restaurant", data.access_token);

  return data;
}


export async function getManagedRestaurantMenu() {
  return apiRequest("/api/restaurant/manage/menu", {}, "restaurant");
}

export async function uploadRestaurantDishImage(
  dishId: string,
  file: File
) {
  const formData = new FormData();
  formData.append("file", file);

  return apiRequest(
    `/api/restaurant/manage/menu/${encodeURIComponent(dishId)}/image`,
    {
      method: "POST",
      body: formData,
    },
    "restaurant"
  );
}
export async function addRestaurantDish(data: {
  name: string;
  description: string;
  image_url?: string | null;
  veg_type: string;
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  price: number;
  prep_minutes: number;
}) {
  return apiRequest(
    "/api/restaurant/manage/menu",
    {
      method: "POST",
      body: JSON.stringify(data),
    },
    "restaurant"
  );
}

export async function updateRestaurantDish(
  dishId: string,
  data: Record<string, unknown>
) {
  return apiRequest(
    `/api/restaurant/manage/menu/${encodeURIComponent(dishId)}`,
    {
      method: "PUT",
      body: JSON.stringify(data),
    },
    "restaurant"
  );
}

export async function deleteRestaurantDish(dishId: string) {
  return apiRequest(
    `/api/restaurant/manage/menu/${encodeURIComponent(dishId)}`,
    { method: "DELETE" },
    "restaurant"
  );
}

export async function updateRestaurantDishAvailability(
  dishId: string,
  isAvailable: boolean
) {
  return apiRequest(
    `/api/restaurant/manage/menu/${encodeURIComponent(dishId)}/availability`,
    {
      method: "PATCH",
      body: JSON.stringify({ is_available: isAvailable }),
    },
    "restaurant"
  );
}

// ==========================================
// PASSWORD RECOVERY (CUSTOMER / RESTAURANT / DELIVERY)
// ==========================================

export type PasswordResetRole =
  "customer" | "restaurant" | "delivery" | "admin";

export interface ForgotPasswordResponse {
  message: string;
}

export interface VerifyOTPResponse {
  message: string;
  reset_token: string;
}

export interface ResetPasswordResponse {
  message: string;
}

export async function requestPasswordOTP(
  accountType: PasswordResetRole,
  email: string
): Promise<ForgotPasswordResponse> {
  return apiRequest("/api/auth/password/forgot", {
    method: "POST",
    body: JSON.stringify({
      account_type: accountType,
      email,
    }),
  });
}

export async function verifyPasswordOTP(
  accountType: PasswordResetRole,
  email: string,
  otp: string
): Promise<VerifyOTPResponse> {
  return apiRequest("/api/auth/password/verify", {
    method: "POST",
    body: JSON.stringify({
      account_type: accountType,
      email,
      otp,
    }),
  });
}

export async function resetPassword(
  accountType: PasswordResetRole,
  email: string,
  resetToken: string,
  newPassword: string
): Promise<ResetPasswordResponse> {
  return apiRequest("/api/auth/password/reset", {
    method: "POST",
    body: JSON.stringify({
      account_type: accountType,
      email,
      reset_token: resetToken,
      new_password: newPassword,
    }),
  });
}


// ==========================================
// ADMIN DASHBOARD APIs
// ==========================================

export interface AdminOverview {
  total_customers: number;
  total_restaurants: number;
  total_restaurant_accounts: number;
  total_delivery_partners: number;
  available_delivery_partners: number;
  total_orders: number;
  admin: string;
}

export interface AdminOrder {
  order_id: string;
  status: string;
  restaurant_id: string;
  restaurant_name: string | null;
  customer_id: string;
  subtotal: number;
  delivery_fee: number;
  peak_fee: number;
  surge_fee: number;
  delivery_distance_km: number;
  commission_rate: number;
  commission_amount: number;
  restaurant_earning: number;
  total: number;
  payment_method: string | null;
  payment_status: string | null;
  delivery_partner: string | null;
  delivery_status: string | null;
  created_at: string | null;
}

export interface AdminRestaurant {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  rating: number;
  is_open: boolean;
  price_band: string | number;
}

export interface AdminDeliveryPartner {
  id: string;
  full_name: string;
  email: string;
  phone: string;
  city: string;
  is_available: boolean;
  is_active: boolean;
}

export interface AdminFinance {
  total_food_sales: number;
  total_restaurant_commission: number;
  total_restaurant_earnings: number;
  total_customer_delivery_charges: number;
  total_customer_payments_received: number;
  delivery_partner_paid: number;
  delivery_partner_pending: number;
  currency: string;
  note: string;
}

export interface AdminReport {
  orders: number;
  food_sales: number;
  delivery_charges: number;
  restaurant_commission: number;
  restaurant_earnings: number;
  customer_order_total: number;
}


export interface AdminRestaurantRecoveryRequest {
  request_id: string;
  restaurant_id: string;
  restaurant_name: string | null;
  new_email: string;
  reason: string;
  status: string;
  created_at: string | null;
  reviewed_at: string | null;
}

export interface AdminRestaurantRecoveryResponse {
  total_requests: number;
  requests: AdminRestaurantRecoveryRequest[];
}

export interface AdminRestaurantRecoveryReviewResponse {
  message: string;
  request_id: string;
  restaurant_id: string;
  status: string;
}


export async function getAdminOverview(): Promise<AdminOverview> {
  return apiRequest("/api/admin/overview", {}, "admin");
}

export async function getAdminOrders(
  search = "",
  status = "ALL"
) {
  const params = new URLSearchParams();

  if (search.trim()) {
    params.set("search", search.trim());
  }

  if (status !== "ALL") {
    params.set("status", status);
  }

  const query = params.toString();

  return apiRequest<{
    total_orders: number;
    orders: AdminOrder[];
  }>(
    `/api/admin/orders${query ? `?${query}` : ""}`,
    {},
    "admin"
  );
}

export async function getAdminRestaurants() {
  return apiRequest<{
    total_restaurants: number;
    restaurants: AdminRestaurant[];
  }>("/api/admin/restaurants", {}, "admin");
}

export async function getAdminDeliveryPartners() {
  return apiRequest<{
    total_delivery_partners: number;
    delivery_partners: AdminDeliveryPartner[];
  }>("/api/admin/delivery-partners", {}, "admin");
}


export async function updateAdminRestaurantStatus(
  restaurantId: string,
  isOpen: boolean
) {
  return apiRequest<{
    message: string;
    restaurant_id: string;
    restaurant_name: string;
    is_open: boolean;
  }>(
    `/api/admin/restaurants/${restaurantId}/status`,
    {
      method: "PATCH",
      body: JSON.stringify({ is_open: isOpen }),
    },
    "admin"
  );
}

export async function updateAdminDeliveryPartnerStatus(
  partnerId: string,
  isActive: boolean
) {
  return apiRequest<{
    message: string;
    partner_id: string;
    full_name: string;
    is_active: boolean;
    is_available: boolean;
  }>(
    `/api/admin/delivery-partners/${partnerId}/status`,
    {
      method: "PATCH",
      body: JSON.stringify({ is_active: isActive }),
    },
    "admin"
  );
}

export async function updateAdminOrderStatus(
  orderId: string,
  status: string
) {
  return apiRequest<{
    message: string;
    order_id: string;
    previous_status: string;
    status: string;
  }>(
    `/api/admin/orders/${orderId}/status`,
    {
      method: "PATCH",
      body: JSON.stringify({ status }),
    },
    "admin"
  );
}

export async function getAdminFinance(): Promise<AdminFinance> {
  return apiRequest("/api/admin/finance", {}, "admin");
}

export async function getAdminReports(
  period: "daily" | "weekly" | "monthly"
) {
  return apiRequest<{
    period: string;
    reports: Record<string, AdminReport>;
  }>(
    `/api/admin/reports?period=${period}`,
    {},
    "admin"
  );
}


export async function getAdminRestaurantRecoveryRequests(
  status = "PENDING"
): Promise<AdminRestaurantRecoveryResponse> {
  return apiRequest<AdminRestaurantRecoveryResponse>(
    `/api/admin/restaurant-recovery-requests?status=${encodeURIComponent(status)}`,
    {},
    "admin"
  );
}

export async function reviewAdminRestaurantRecoveryRequest(
  requestId: string,
  status: "APPROVED" | "REJECTED",
  ownershipVerified = false
): Promise<AdminRestaurantRecoveryReviewResponse> {
  return apiRequest<AdminRestaurantRecoveryReviewResponse>(
    `/api/admin/restaurant-recovery-requests/${encodeURIComponent(requestId)}/review`,
    {
      method: "PATCH",
      body: JSON.stringify({
        status,
        ownership_verified: ownershipVerified,
      }),
    },
    "admin"
  );
}

// ==========================================
// ADMIN OFFER MANAGEMENT
// ==========================================


export interface AdminOffer {
  id: string;
  title: string;
  description: string | null;

  offer_category: string;
  target: "FOOD" | "DELIVERY";
  trigger_type: "COUPON" | "AUTOMATIC";
  code: string | null;

  discount_type: "FIXED" | "PERCENTAGE";
  discount_value: number;
  max_discount: number | null;
  min_order_value: number;

  start_at: string;
  end_at: string;
  usage_limit: number | null;
  usage_count: number;
  is_active: boolean;

  // Advanced promotion settings
  eligibility_type:
    | "ALL_CUSTOMERS"
    | "NEW_CUSTOMERS"
    | "EXISTING_CUSTOMERS";

  per_user_limit: number | null;
  restaurant_id: string | null;

  offer_type: "DISCOUNT" | "BOGO";
  buy_quantity: number | null;
  free_quantity: number | null;

  platform_funding_percent: number;
  restaurant_funding_percent: number;
  restaurant_participation_required: boolean;
  allow_platform_only: boolean;

  platform_budget: number | null;
  platform_spent: number;
  platform_reserved: number;

  created_at: string;
}

export interface AdminOfferPayload {
  title: string;
  description?: string | null;

  offer_category: string;
  target: "FOOD" | "DELIVERY";
  trigger_type: "COUPON" | "AUTOMATIC";
  code?: string | null;

  discount_type: "FIXED" | "PERCENTAGE";
  discount_value: number;
  max_discount?: number | null;
  min_order_value: number;

  start_at: string;
  end_at: string;
  usage_limit?: number | null;
  is_active: boolean;

  // Advanced promotion settings
  eligibility_type:
    | "ALL_CUSTOMERS"
    | "NEW_CUSTOMERS"
    | "EXISTING_CUSTOMERS";

  per_user_limit?: number | null;
  restaurant_id?: string | null;

  offer_type: "DISCOUNT" | "BOGO";
  buy_quantity?: number | null;
  free_quantity?: number | null;

  platform_funding_percent: number;
  restaurant_funding_percent: number;
  restaurant_participation_required: boolean;
  allow_platform_only: boolean;

  platform_budget?: number | null;
}


export interface AdminOffer {
  id: string;
  title: string;
  description: string | null;

  offer_category: string;
  target: "FOOD" | "DELIVERY";
  trigger_type: "COUPON" | "AUTOMATIC";
  code: string | null;

  discount_type: "FIXED" | "PERCENTAGE";
  discount_value: number;
  max_discount: number | null;
  min_order_value: number;

  start_at: string;
  end_at: string;
  usage_limit: number | null;
  usage_count: number;
  is_active: boolean;

  // Advanced promotion settings
  eligibility_type:
    | "ALL_CUSTOMERS"
    | "NEW_CUSTOMERS"
    | "EXISTING_CUSTOMERS";

  per_user_limit: number | null;
  restaurant_id: string | null;

  offer_type: "DISCOUNT" | "BOGO";
  buy_quantity: number | null;
  free_quantity: number | null;

  platform_funding_percent: number;
  restaurant_funding_percent: number;
  restaurant_participation_required: boolean;
  allow_platform_only: boolean;

  platform_budget: number | null;
  platform_spent: number;
  platform_reserved: number;

  created_at: string;
}

export interface AdminOfferPayload {
  title: string;
  description?: string | null;

  offer_category: string;
  target: "FOOD" | "DELIVERY";
  trigger_type: "COUPON" | "AUTOMATIC";
  code?: string | null;

  discount_type: "FIXED" | "PERCENTAGE";
  discount_value: number;
  max_discount?: number | null;
  min_order_value: number;

  start_at: string;
  end_at: string;
  usage_limit?: number | null;
  is_active: boolean;

  // Advanced promotion settings
  eligibility_type:
    | "ALL_CUSTOMERS"
    | "NEW_CUSTOMERS"
    | "EXISTING_CUSTOMERS";

  per_user_limit?: number | null;
  restaurant_id?: string | null;

  offer_type: "DISCOUNT" | "BOGO";
  buy_quantity?: number | null;
  free_quantity?: number | null;

  platform_funding_percent: number;
  restaurant_funding_percent: number;
  restaurant_participation_required: boolean;
  allow_platform_only: boolean;

  platform_budget?: number | null;
}


export interface AdminOffersResponse {
  total_offers: number;
  offers: AdminOffer[];
}

export interface AdminOfferMutationResponse {
  message: string;
  offer: AdminOffer;
}

export interface AdminOfferStatusResponse {
  message: string;
  offer_id: string;
  is_active: boolean;
}

export interface AdminOfferDeleteResponse {
  message: string;
}

export async function createAdminOffer(
  details: AdminOfferPayload
): Promise<AdminOfferMutationResponse> {
  return apiRequest(
    "/api/admin/offers",
    {
      method: "POST",
      body: JSON.stringify(details),
    },
    "admin"
  );
}

export async function getAdminOffers(): Promise<AdminOffersResponse> {
  return apiRequest(
    "/api/admin/offers",
    {},
    "admin"
  );
}

export async function getAdminOffer(
  offerId: string
): Promise<AdminOffer> {
  return apiRequest(
    `/api/admin/offers/${encodeURIComponent(offerId)}`,
    {},
    "admin"
  );
}

export async function updateAdminOffer(
  offerId: string,
  details: AdminOfferPayload
): Promise<AdminOfferMutationResponse> {
  return apiRequest(
    `/api/admin/offers/${encodeURIComponent(offerId)}`,
    {
      method: "PUT",
      body: JSON.stringify(details),
    },
    "admin"
  );
}

export async function deleteAdminOffer(
  offerId: string
): Promise<AdminOfferDeleteResponse> {
  return apiRequest<AdminOfferDeleteResponse>(
    `/api/admin/offers/${offerId}`,
    {
      method: "DELETE",
    },
    "admin"
  );
}

export async function updateAdminOfferStatus(
  offerId: string,
  isActive: boolean
): Promise<AdminOfferStatusResponse> {
  return apiRequest<AdminOfferStatusResponse>(
    `/api/admin/offers/${offerId}/status`,
    {
      method: "PATCH",
      body: JSON.stringify({ is_active: isActive }),
    },
    "admin"
  );
}