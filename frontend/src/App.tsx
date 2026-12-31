import AdminDashboard from "./AdminDashboard";
import { useState, useRef, useEffect } from "react";
import "./App.css";

import {
  RoleSelection,
  RestaurantDashboard,
  DeliveryDashboard,
} from "./RoleDashboards";

import {
  searchRestaurants,
  getAvailableCustomerOffers,
  getRestaurantMenu,
  chatWithGenie,
  loginCustomer,
  registerCustomer,
  isLoggedIn,
  logout,
  getCustomerProfile,
  getCustomerOrders,
  cancelOrder,
  updateDeliveryAddress,
  getCart,
  addToCart,
  updateCartQuantity,
  removeCartItem,
  clearCart,
  previewCartOrder,
  placeCartOrder,
  verifyRazorpayPayment,
  updateCustomerProfile,
  isAdminLoggedIn,
  type CartResponse,
  type Restaurant,
  type Dish,
  type CustomerProfile,
  type AddressRequest,
  type CustomerOffer,
} from "./api";

import AdminAuth from "./AdminAuth";

import PasswordRecovery from "./PasswordRecovery";

import {
  MapContainer,
  TileLayer,
  Marker,
  useMapEvents,
  useMap,
} from "react-leaflet";
import "leaflet/dist/leaflet.css";

interface ChatMessage {
  role: "user" | "assistant";
  text: string;
  orders?: any[];
}

interface LocationInfo {
  latitude: number;
  longitude: number;
  address: string;
  city: string;
  district: string;
  state: string;
  postcode: string;
  accuracy: number;
}

interface AddressMapMarkerProps {
  position: [number, number];
  onPositionChange: (position: [number, number]) => void;
}

function AddressMapMarker({
  position,
  onPositionChange,
}: AddressMapMarkerProps) {
  const map = useMapEvents({
    click(event) {
      const newPosition: [number, number] = [
        event.latlng.lat,
        event.latlng.lng,
      ];

      onPositionChange(newPosition);
      map.flyTo(event.latlng, map.getZoom());
    },
  });

  return (
    <Marker
      position={position}
      draggable
      eventHandlers={{
        dragend(event) {
          const marker = event.target;
          const location = marker.getLatLng();

          onPositionChange([location.lat, location.lng]);
        },
      }}
    />
  );
}

interface AddressMapControllerProps {
  position: [number, number];
}

function AddressMapController({
  position,
}: AddressMapControllerProps) {
  const map = useMap();

  useEffect(() => {
  map.setView(position, 15);
  }, [map, position[0], position[1]]);

  return null;
}

function makeSpeechFriendly(text: string): string {
  return text
    .replace(/\*\*/g, "")
    .replace(/__/g, "")
    .replace(/\*/g, "")
    .replace(/_/g, "")
    .replace(/`{1,3}/g, "")
    .replace(/^#{1,6}\s*/gm, "")
    .replace(/\(Dish ID:\s*[^)]+\)/gi, "")
    .replace(/\bDish ID:\s*[A-Za-z0-9-]+/gi, "")
    .replace(/^\s*[-*•]\s*/gm, "")
    .replace(/^\s*\d+\.\s*/gm, "")
    .replace(/\bx\s*(\d+)\b/gi, "quantity $1")
    .replace(/₹\s*([\d,]+(?:\.\d+)?)/g, "$1 rupees")
    .replace(/\b(\d+(?:\.\d+)?)\s*₹/g, "$1 rupees")
    .replace(/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]/gu, "")
    .replace(/[⚠️✓✔️⭐●🍃]/gu, "")
    .replace(/\s+/g, " ")
    .trim();
}

function foodPhoto(name: string): string {
  const value = name.toLowerCase().replace(/[^a-z0-9 ]/g, " ").replace(/\s+/g, " ").trim();
  // Match specific dishes before broad categories so paneer and chicken biryani
  // do not all display the same generic rice photograph.
  const photos: Array<[string[], string]> = [
    [["paneer biryani", "paneer dum biryani"], "https://images.unsplash.com/photo-1631515243349-e0cb75fb8d3a?w=900&q=85"],
    [["chicken biryani", "hyderabadi chicken biryani", "dum chicken biryani"], "https://images.unsplash.com/photo-1563379091339-03246963d96c?w=900&q=85"],
    [["mutton biryani"], "https://images.unsplash.com/photo-1642821373181-696a54913e93?w=900&q=85"],
    [["veg biryani", "vegetable biryani"], "https://images.unsplash.com/photo-1599043513900-ed6fe01d3833?w=900&q=85"],
    [["biryani"], "https://images.unsplash.com/photo-1589302168068-964664d93dc0?w=900&q=85"],
    [["masala dosa", "mysore dosa", "dosa"], "https://images.unsplash.com/photo-1668236543090-82eba5ee5976?w=900&q=85"],
    [["idli"], "https://images.unsplash.com/photo-1589301760014-d929f3979ddd?w=900&q=85"],
    [["vada", "medu vada"], "https://images.unsplash.com/photo-1601050690597-df0568f70950?w=900&q=85"],
    [["upma"], "https://images.unsplash.com/photo-1606491956689-2ea866880c84?w=900&q=85"],
    [["pizza"], "https://images.unsplash.com/photo-1513104890138-7c749659a591?w=900&q=85"],
    [["burger"], "https://images.unsplash.com/photo-1568901346375-23c9450c58cd?w=900&q=85"],
    [["cake", "dessert", "gulab jamun", "rasmalai"], "https://images.unsplash.com/photo-1551024506-0bccd828d307?w=900&q=85"],
    [["chicken"], "https://images.unsplash.com/photo-1604908176997-125f25cc6f3d?w=900&q=85"],
  ];
  const match = photos.find(([keywords]) => keywords.some((keyword) => value.includes(keyword)));
  return match?.[1] ?? "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=900&q=85";
}

function App() {
  const [selectedRole, setSelectedRole] = useState<
    "customer" | "restaurant" | "delivery" | "admin" | null
  >(null);

  // AUTHENTICATION
  const [adminAuthenticated, setAdminAuthenticated] = useState(isAdminLoggedIn());
  const [authenticated, setAuthenticated] = useState(isLoggedIn());
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [showCustomerRecovery, setShowCustomerRecovery] = useState(false);
  const [authName, setAuthName] = useState("");
  const [authEmail, setAuthEmail] = useState("");
  const [authPhone, setAuthPhone] = useState("");
  const [authPassword, setAuthPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [authCity, setAuthCity] = useState("Hyderabad");
  const [customerName, setCustomerName] = useState("");

  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [authLoading, setAuthLoading] = useState(false);
  const [authError, setAuthError] = useState("");

  // CUSTOMER PROFILE
  const [showProfile, setShowProfile] = useState(false);
    // CUSTOMER ORDER HISTORY
  const [showOrders, setShowOrders] = useState(false);
  const [customerOrders, setCustomerOrders] = useState<any[]>([]);
  const [ordersLoading, setOrdersLoading] = useState(false);
  const [ordersError, setOrdersError] = useState("");
  const [selectedReceipt, setSelectedReceipt] = useState<any>(null);
  const [profile, setProfile] = useState<CustomerProfile | null>(null);
  const [profileLoading, setProfileLoading] = useState(false);
  const [profileSaving, setProfileSaving] = useState(false);
  const [profileError, setProfileError] = useState("");
  const [profileSuccess, setProfileSuccess] = useState("");
  const [editingAddress, setEditingAddress] = useState(false);
  // CUSTOMER PROFILE EDITING
  const [editingProfile, setEditingProfile] = useState(false);
  const [profileName, setProfileName] = useState("");
  const [profilePhone, setProfilePhone] = useState("");
  const [profileCity, setProfileCity] = useState("");
  const [profileDiet, setProfileDiet] = useState<"veg" | "nonveg">("veg");
  const [profileBudget, setProfileBudget] = useState("500");
  const [addressLine1, setAddressLine1] = useState("");
  const [addressLine2, setAddressLine2] = useState("");
  const [addressCity, setAddressCity] = useState("");
  const [addressState, setAddressState] = useState("");
  const [addressPincode, setAddressPincode] = useState("");
  const [addressLatitude, setAddressLatitude] = useState<number | null>(null);
  const [addressLongitude, setAddressLongitude] = useState<number | null>(null);

  const mapPosition: [number, number] =
  addressLatitude !== null && addressLongitude !== null
    ? [addressLatitude, addressLongitude]
    : [17.385, 78.4867]; // Default map position: Hyderabad

async function handleAddressMapPositionChange(
  position: [number, number]
) {
  const [latitude, longitude] = position;

  setAddressLatitude(latitude);
  setAddressLongitude(longitude);

  try {
    const response = await fetch(
      `https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${latitude}&lon=${longitude}&addressdetails=1`
    );

    if (!response.ok) {
      throw new Error("Unable to get address details");
    }

    const data = await response.json();
    const parts = data.address || {};

    const street = [
      parts.house_number,
      parts.road,
    ].filter(Boolean).join(", ");

    if (street) setAddressLine1(street);

    setAddressLine2(
      parts.suburb ||
      parts.neighbourhood ||
      parts.village ||
      ""
    );

    setAddressCity(
      parts.city ||
      parts.town ||
      parts.municipality ||
      parts.county ||
      addressCity
    );

    setAddressState(parts.state || addressState);
    setAddressPincode(parts.postcode || addressPincode);
  } catch (error) {
    console.error("Address lookup failed:", error);
  }
}

  // LOCATION
  const [locationLoading, setLocationLoading] = useState(false);
  const [locationError, setLocationError] = useState("");
  const [locationInfo, setLocationInfo] = useState<LocationInfo | null>(null);
  const [locationVerified, setLocationVerified] = useState(false);
  
  // CUSTOMER AVAILABLE OFFERS
  const [customerOffers, setCustomerOffers] = useState<CustomerOffer[]>([]);
  const [offersLoading, setOffersLoading] = useState(false);
  const [offersError, setOffersError] = useState("");
  // RESTAURANT SEARCH
  const [city, setCity] = useState("Hyderabad");
  const [restaurants, setRestaurants] = useState<Restaurant[]>([]);
  const [dishes, setDishes] = useState<Dish[]>([]);
  const [cart, setCart] = useState<CartResponse | null>(null);
  const [cartBusy, setCartBusy] = useState(false);
  const [cartNotice, setCartNotice] = useState("");
  const [orderPreview, setOrderPreview] = useState<any>(null);
  const [paymentMethod, setPaymentMethod] =
  useState<"RAZORPAY" | "COD">("RAZORPAY");
  const [chatExpanded, setChatExpanded] = useState(false);
  const [selectedRestaurant, setSelectedRestaurant] =
    useState<Restaurant | null>(null);
  const [loading, setLoading] = useState(false);
  const [menuLoading, setMenuLoading] = useState(false);
  const [error, setError] = useState("");

  // GENIE CHAT
  const [message, setMessage] = useState("");
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([
    {
      role: "assistant",
      text: "Hello! I'm Twiggy Genie. What would you like to eat today?",
    },
  ]);

  const [history, setHistory] = useState<unknown[]>([]);
  const [chatLoading, setChatLoading] = useState(false);
  const [chatError, setChatError] = useState("");

  // VOICE ASSISTANT
  const [isListening, setIsListening] = useState(false);
  const [voiceEnabled, setVoiceEnabled] = useState(true);
  const [voiceError, setVoiceError] = useState("");
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [voiceConversation, setVoiceConversation] = useState(false);
  const isMobileDevice =
    /Android|iPhone|iPad|iPod/i.test(navigator.userAgent) ||
    (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);

  const voiceConversationRef = useRef(false);
  const recognitionRef = useRef<any>(null);
  const listeningRef = useRef(false);
  const sendingRef = useRef(false);
  const finalTranscriptRef = useRef("");
  const submitVoiceRef = useRef(false);
  const utteranceRef = useRef<SpeechSynthesisUtterance | null>(null);
  const isSpeakingRef = useRef(false);
  // HUMAN SPEECH DETECTION
  const humanSpeechDetectedRef = useRef(false);
  const humanSpeechTimerRef = useRef<number | null>(null);
  const voiceMonitorStreamRef = useRef<MediaStream | null>(null);
  const voiceMonitorContextRef = useRef<AudioContext | null>(null);
  const voiceMonitorFrameRef = useRef<number | null>(null);
  const voiceMonitorActiveRef = useRef(false);
  const voiceRestartTimerRef = useRef<number | null>(null);
  const voiceSubmitTimerRef = useRef<number | null>(null);


  // STOP ONLY GENIE AUDIO. KEEP THE MICROPHONE ACTIVE.
  function stopGenieSpeaking() {
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    utteranceRef.current = null;
    isSpeakingRef.current = false;
    setIsSpeaking(false);
  }
  // MONITOR HUMAN SPEECH USING THE BROWSER'S ECHO-CANCELLED MIC STREAM.
  async function startHumanVoiceMonitor() {
    if (voiceMonitorStreamRef.current) return;

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });

      // The session may have been stopped while permission was requested.
      if (!voiceConversationRef.current) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }

      const AudioContextClass =
        window.AudioContext ||
        (window as any).webkitAudioContext;

      if (!AudioContextClass) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }

      const audioContext = new AudioContextClass();
      const analyser = audioContext.createAnalyser();

      analyser.fftSize = 512;

      const microphone = audioContext.createMediaStreamSource(stream);
      microphone.connect(analyser);

      voiceMonitorStreamRef.current = stream;
      voiceMonitorContextRef.current = audioContext;
      voiceMonitorActiveRef.current = true;

      const audioData = new Uint8Array(analyser.fftSize);
      let speechFrames = 0;

      const detectHumanSpeech = () => {
        if (!voiceConversationRef.current) return;

        analyser.getByteTimeDomainData(audioData);

        let total = 0;

        for (let i = 0; i < audioData.length; i++) {
          const sample = (audioData[i] - 128) / 128;
          total += sample * sample;
        }

        const volume = Math.sqrt(total / audioData.length);

        // Require several consecutive frames to avoid reacting to tiny noises.
        if (volume > 0.035) {
          speechFrames++;
        } else {
          speechFrames = 0;
        }

        if (speechFrames >= 3) {
          humanSpeechDetectedRef.current = true;

          if (humanSpeechTimerRef.current !== null) {
            window.clearTimeout(humanSpeechTimerRef.current);
          }

          // Keep the speech detection active briefly for delayed recognition results.
          humanSpeechTimerRef.current = window.setTimeout(() => {
            humanSpeechDetectedRef.current = false;
            humanSpeechTimerRef.current = null;
          }, 1200);

          // Interrupt Genie as soon as human speech is detected.
          if (isSpeakingRef.current) {
            stopGenieSpeaking();
          }
        }

        voiceMonitorFrameRef.current =
          window.requestAnimationFrame(detectHumanSpeech);
      };

      detectHumanSpeech();
    } catch (error) {
      // Keep the existing browser recognition as a fallback.
      voiceMonitorActiveRef.current = false;
      console.warn("Human voice monitor unavailable:", error);
    }
  }

  // STOP AND RELEASE THE EXTRA MICROPHONE MONITOR.
  function stopHumanVoiceMonitor() {
    if (voiceMonitorFrameRef.current !== null) {
      window.cancelAnimationFrame(voiceMonitorFrameRef.current);
      voiceMonitorFrameRef.current = null;
    }

    if (humanSpeechTimerRef.current !== null) {
      window.clearTimeout(humanSpeechTimerRef.current);
      humanSpeechTimerRef.current = null;
    }

    humanSpeechDetectedRef.current = false;
    voiceMonitorActiveRef.current = false;

    if (voiceMonitorStreamRef.current) {
      voiceMonitorStreamRef.current
        .getTracks()
        .forEach((track) => track.stop());

      voiceMonitorStreamRef.current = null;
    }

    if (voiceMonitorContextRef.current) {
      void voiceMonitorContextRef.current.close();
      voiceMonitorContextRef.current = null;
    }
  }

  // STOP THE COMPLETE HANDS-FREE SESSION.
  // STOP THE COMPLETE HANDS-FREE SESSION.
  function stopVoiceOrdering() {
    voiceConversationRef.current = false;
    setVoiceConversation(false);
    submitVoiceRef.current = false;
    finalTranscriptRef.current = "";

    if (voiceRestartTimerRef.current !== null) {
      window.clearTimeout(voiceRestartTimerRef.current);
      voiceRestartTimerRef.current = null;
    }

    if (voiceSubmitTimerRef.current !== null) {
      window.clearTimeout(voiceSubmitTimerRef.current);
      voiceSubmitTimerRef.current = null;
    }

    if (recognitionRef.current) {
      const recognition = recognitionRef.current;
      recognitionRef.current = null;
      recognition.abort();
    }

    listeningRef.current = false;
    setIsListening(false);
    setMessage("");

    stopHumanVoiceMonitor();
    stopGenieSpeaking();
  }
  // START OR RESTART MICROPHONE RECOGNITION.
  function startVoiceRecognition() {
    setVoiceError("");
    if (sendingRef.current || listeningRef.current) return;

    if (voiceRestartTimerRef.current !== null) {
      window.clearTimeout(voiceRestartTimerRef.current);
      voiceRestartTimerRef.current = null;
    }

    const browserWindow = window as any;
    const SpeechRecognition =
      browserWindow.SpeechRecognition || browserWindow.webkitSpeechRecognition;

    if (!SpeechRecognition) {
      setVoiceError(
        "Voice recognition is not supported. Please use Google Chrome."
      );

      voiceConversationRef.current = false;
      setVoiceConversation(false);
      stopHumanVoiceMonitor();

      return;
    }

    finalTranscriptRef.current = "";
    submitVoiceRef.current = true;

    const recognition = new SpeechRecognition();
    recognition.lang = "en-IN";
    recognition.continuous = !isMobileDevice;
    recognition.interimResults = !isMobileDevice;
    recognition.maxAlternatives = 1;

    recognition.onstart = () => {
      listeningRef.current = true;
      setIsListening(true);
    };

    recognition.onresult = (event: any) => {
      let finalText = "";
      let interimText = "";

      for (let i = event.resultIndex; i < event.results.length; i++) {
        const result = event.results[i];
        const transcript = result[0].transcript.trim();
        if (result.isFinal) finalText += transcript + " ";
        else interimText += transcript + " ";
      }

      // The first detected speech interrupts Genie immediately.
      // While Genie is speaking, ignore recognition results that appear
      // to come only from Genie's speaker audio.
      if (isSpeakingRef.current) {
        // On desktop, check whether the sound is from the user.
        if (
          voiceMonitorActiveRef.current &&
          !humanSpeechDetectedRef.current
        ) {
          return;
        }

        // User interrupted Genie.
        stopGenieSpeaking();

        if (voiceRestartTimerRef.current !== null) {
          window.clearTimeout(voiceRestartTimerRef.current);
          voiceRestartTimerRef.current = null;
        }
}

      if (finalText.trim()) {
        finalTranscriptRef.current =
          `${finalTranscriptRef.current} ${finalText}`.trim();

        // Automatically send the spoken command after a short pause.
        // This prevents the transcript from staying in the chat box
        // waiting for the user to press Send.
        if (voiceSubmitTimerRef.current !== null) {
          window.clearTimeout(voiceSubmitTimerRef.current);
        }

        voiceSubmitTimerRef.current = window.setTimeout(() => {
          voiceSubmitTimerRef.current = null;
          if (
            voiceConversationRef.current &&
            !sendingRef.current &&
            recognitionRef.current === recognition
          ) {
            submitVoiceRef.current = true;
            recognition.stop();
          }
        }, 700);
      }

      const visibleText = `${finalTranscriptRef.current} ${interimText}`.trim();
      if (visibleText) setMessage(visibleText);
    };

    recognition.onerror = (event: any) => {
      if (
        event.error === "not-allowed" ||
        event.error === "service-not-allowed"
      ) {
        setVoiceError("Please allow microphone access in Chrome settings.");
        voiceConversationRef.current = false;
        setVoiceConversation(false);
        submitVoiceRef.current = false;
        stopHumanVoiceMonitor();
      } else if (
        event.error !== "no-speech" &&
        event.error !== "aborted"
      ) {
        setVoiceError(`Microphone error: ${event.error}`);
      }
    };

    recognition.onend = () => {
      if (voiceSubmitTimerRef.current !== null) {
        window.clearTimeout(voiceSubmitTimerRef.current);
        voiceSubmitTimerRef.current = null;
      }
      listeningRef.current = false;
      setIsListening(false);
      if (recognitionRef.current === recognition) recognitionRef.current = null;

      const transcript = finalTranscriptRef.current.trim();
      const shouldSubmit = submitVoiceRef.current;
      submitVoiceRef.current = false;
      finalTranscriptRef.current = "";

      if (shouldSubmit && transcript && !sendingRef.current) {
        setMessage("");
        void handleSendMessage(transcript);
        return;
      }

      if (
        voiceConversationRef.current &&
        !sendingRef.current &&
        !isSpeakingRef.current
      ) {
        voiceRestartTimerRef.current = window.setTimeout(() => {
          voiceRestartTimerRef.current = null;

          if (
            voiceConversationRef.current &&
            !sendingRef.current &&
            !isSpeakingRef.current
          ) {
            startVoiceRecognition();
          }
        }, 300);
      } else {
        setMessage("");
      }
    };

    recognitionRef.current = recognition;
    try {
      recognition.start();
    } catch {
      recognitionRef.current = null;
      listeningRef.current = false;
      submitVoiceRef.current = false;
      setIsListening(false);
      setVoiceError("Unable to start microphone. Check Chrome microphone permissions.");
    }
  }

  // START HANDS-FREE ORDERING.
  async function startVoiceOrdering() {
    if (voiceConversationRef.current || sendingRef.current) return;

    setVoiceError("");

    voiceConversationRef.current = true;
    setVoiceConversation(true);

    // Avoid opening a second microphone stream on mobile.
    if (!isMobileDevice) {
      await startHumanVoiceMonitor();
    }

    if (!voiceConversationRef.current) return;

    startVoiceRecognition();
  }
  // SPEAK A SHORT RESPONSE WHILE LISTENING FOR INTERRUPTIONS.
  function speakResponse(text: string) {
    if (!voiceConversationRef.current) return;

    const speechText = makeSpeechFriendly(text);

    if (!voiceEnabled || !("speechSynthesis" in window) || !speechText) {
      if (voiceConversationRef.current && !listeningRef.current) {
        startVoiceRecognition();
      }
      return;
    }

    // Stop previous speech.
    stopGenieSpeaking();

    // Prevent microphone from restarting during speech.
    if (voiceRestartTimerRef.current !== null) {
      window.clearTimeout(voiceRestartTimerRef.current);
      voiceRestartTimerRef.current = null;
    }

    isSpeakingRef.current = true;
    setIsSpeaking(true);

    // Pause microphone recognition while Genie speaks.
    if (listeningRef.current && recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch (error) {
        console.log("Recognition stop:", error);
      }
    }

    const speech = new SpeechSynthesisUtterance(speechText);

    utteranceRef.current = speech;
    speech.lang = "en-IN";
    speech.rate = 1.0;
    speech.pitch = 1;

    speech.onstart = () => {
      if (utteranceRef.current === speech) {
        isSpeakingRef.current = true;
        setIsSpeaking(true);
      }
    };

    speech.onend = () => {
      if (utteranceRef.current !== speech) return;

      utteranceRef.current = null;
      isSpeakingRef.current = false;
      setIsSpeaking(false);

      if (
        voiceConversationRef.current &&
        !listeningRef.current &&
        !sendingRef.current
      ) {
        if (voiceRestartTimerRef.current !== null) {
          window.clearTimeout(voiceRestartTimerRef.current);
        }

        voiceRestartTimerRef.current = window.setTimeout(() => {
          voiceRestartTimerRef.current = null;

          if (
            voiceConversationRef.current &&
            !isSpeakingRef.current &&
            !listeningRef.current &&
            !sendingRef.current
          ) {
            startVoiceRecognition();
          }
        }, 500);
      }
    };

    speech.onerror = () => {
      if (utteranceRef.current !== speech) return;

      utteranceRef.current = null;
      isSpeakingRef.current = false;
      setIsSpeaking(false);

      if (
        voiceConversationRef.current &&
        !listeningRef.current &&
        !sendingRef.current
      ) {
        startVoiceRecognition();
      }
    };

    window.speechSynthesis.speak(speech);
  }
  // CLEANUP
  useEffect(() => {
    return () => {
      voiceConversationRef.current = false;
      submitVoiceRef.current = false;
      listeningRef.current = false;

      if (voiceRestartTimerRef.current !== null) {
        window.clearTimeout(voiceRestartTimerRef.current);
      }
      if (voiceSubmitTimerRef.current !== null) {
        window.clearTimeout(voiceSubmitTimerRef.current);
      }

      recognitionRef.current?.abort();
      stopHumanVoiceMonitor();

      if ("speechSynthesis" in window) {
        window.speechSynthesis.cancel();
      }
    };
  }, []);

  useEffect(() => { if (authenticated) void refreshCart(); }, [authenticated]);
  
  // LOAD CUSTOMER AVAILABLE OFFERS
  useEffect(() => {
    if (!authenticated) {
      setCustomerOffers([]);
      return;
    }

    async function loadCustomerOffers() {
      setOffersLoading(true);
      setOffersError("");

      try {
        const response = await getAvailableCustomerOffers();
        setCustomerOffers(response.offers || []);
      } catch (error) {
        setOffersError(
          error instanceof Error
            ? error.message
            : "Unable to load available offers."
        );
      } finally {
        setOffersLoading(false);
      }
    }

    void loadCustomerOffers();
  }, [authenticated]);

  // HYDERABAD SERVICE AREA CHECK
  function isInsideHyderabad(latitude: number, longitude: number) {
    const hyderabadLatitude = 17.385;
    const hyderabadLongitude = 78.4867;

    const toRadians = (value: number) => (value * Math.PI) / 180;

    const dLat = toRadians(latitude - hyderabadLatitude);
    const dLon = toRadians(longitude - hyderabadLongitude);

    const a =
      Math.sin(dLat / 2) ** 2 +
      Math.cos(toRadians(hyderabadLatitude)) *
        Math.cos(toRadians(latitude)) *
        Math.sin(dLon / 2) ** 2;

    const distance =
      6371 * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));

    return distance <= 50;
  }

  // CURRENT LOCATION DETECTION
  function getCurrentLocation() {
    setLocationError("");
    setLocationInfo(null);
    setLocationVerified(false);

    if (!navigator.geolocation) {
      setLocationError("Your browser does not support location services.");
      return;
    }

    setLocationLoading(true);

    navigator.geolocation.getCurrentPosition(
      async (position) => {
        const latitude = position.coords.latitude;
        const longitude = position.coords.longitude;
        const accuracy = position.coords.accuracy;

        try {
          if (accuracy > 5000) {
            throw new Error(
              "Location accuracy is too low. Please enable location services and try again."
            );
          }

          const response = await fetch(
            `https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${latitude}&lon=${longitude}&zoom=10&addressdetails=1`
          );

          if (!response.ok) {
            throw new Error("Unable to retrieve your address.");
          }

          const data = await response.json();
          const address = data.address || {};

          const district =
            address.state_district || address.county || "";

          const detectedCity =
            address.village ||
            address.town ||
            address.city ||
            address.municipality ||
            address.suburb ||
            "Unknown area";

          const detectedState = address.state || "";
          const postcode = address.postcode || "";
          const fullAddress = data.display_name || "Location detected";

          const insideArea =
            district.toLowerCase().includes("hyderabad") &&
            isInsideHyderabad(latitude, longitude);

          setLocationInfo({
            latitude,
            longitude,
            address: fullAddress,
            city: detectedCity,
            district: district || "Unknown district",
            state: detectedState,
            postcode,
            accuracy,
          });

          setLocationVerified(insideArea);

          if (insideArea) {
            setAuthCity("Hyderabad");
            setLocationError("");
          } else {
            setAuthCity(detectedCity);
            setLocationError(
              `Your detected location is ${detectedCity}, ${district || "unknown district"}. Sorry, this location is outside our Hyderabad delivery area.`
            );
          }
        } catch (err) {
          setLocationError(
            err instanceof Error
              ? err.message
              : "Unable to detect your address."
          );
        } finally {
          setLocationLoading(false);
        }
      },
      (err) => {
        const errorMessage =
          err.code === err.PERMISSION_DENIED
            ? "Location permission denied. Please allow location access."
            : err.code === err.TIMEOUT
              ? "Location request timed out. Please try again."
              : "Unable to access your current location.";

        setLocationError(errorMessage);
        setLocationLoading(false);
      },
      {
        enableHighAccuracy: true,
        timeout: 30000,
        maximumAge: 0,
      }
    );
  }

  function handleManualCityChange(value: string) {
    setAuthCity(value);
    setLocationInfo(null);
    setLocationVerified(false);
    setLocationError("");
  }

  // LOAD CUSTOMER PROFILE
  async function loadCustomerProfile() {
    setProfileLoading(true);
    setProfileError("");
    setProfileSuccess("");

    try {
      const data = await getCustomerProfile();

      setProfile(data);
      setCustomerName(data.full_name || data.email || "Customer");
      setCity(data.city || "Hyderabad");

      setAddressLine1(data.address?.line1 || "");
      setAddressLine2(data.address?.line2 || "");
      setAddressCity(data.address?.city || data.city || "");
      setAddressState(data.address?.state || "");
      setAddressPincode(data.address?.pincode || "");
      setAddressLatitude(
        typeof data.address?.latitude === "number"
          ? data.address.latitude
          : null
      );

      setAddressLongitude(
        typeof data.address?.longitude === "number"
          ? data.address.longitude
          : null
      );
    } catch (err) {
      const errorMessage =
        err instanceof Error ? err.message : "Unable to load profile.";

      setProfileError(errorMessage);

      if (errorMessage.toLowerCase().includes("session has expired")) {
        handleLogout();
      }
    } finally {
      setProfileLoading(false);
    }
  }

  // OPEN PROFILE
  async function handleOpenProfile() {
    setShowProfile(true);
    setEditingAddress(false);
    await loadCustomerProfile();
  }
  async function handleOpenOrders() {
    setShowOrders(true);
    setShowProfile(false);
    setSelectedRestaurant(null);

    setOrdersLoading(true);
    setOrdersError("");

    try {
      const data: any = await getCustomerOrders();

      const orders = Array.isArray(data)
        ? data
        : Array.isArray(data.orders)
          ? data.orders
          : Array.isArray(data.items)
            ? data.items
            : [];

      setCustomerOrders(orders);
    } catch (err) {
      setOrdersError(
        err instanceof Error
          ? err.message
          : "Unable to load your orders."
      );
    } finally {
      setOrdersLoading(false);
    }
  }
    // LOAD CUSTOMER ORDER HISTORY
  async function handleCancelCustomerOrder(orderId: string) {
    const confirmed = window.confirm(
      "Are you sure you want to cancel this order?"
    );

    if (!confirmed) return;

    setOrdersLoading(true);
    setOrdersError("");

    try {
      await cancelOrder(orderId);

      const data: any = await getCustomerOrders();

      const orders = Array.isArray(data)
        ? data
        : Array.isArray(data.orders)
          ? data.orders
          : Array.isArray(data.items)
            ? data.items
            : [];

      setCustomerOrders(orders);
    } catch (err) {
      setOrdersError(
        err instanceof Error
          ? err.message
          : "Unable to cancel order."
      );
    } finally {
      setOrdersLoading(false);
    }
  }
  

  // SAVE CUSTOMER PROFILE
  async function handleSaveProfile(
    event: React.FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    setProfileError("");
    setProfileSuccess("");

    if (
      !profileName.trim() ||
      !profilePhone.trim() ||
      !profileCity.trim()
    ) {
      setProfileError("Please complete all required profile fields.");
      return;
    }

    const normalizedPhone = profilePhone.replace(/[\s()-]/g, "");

    if (!/^\+?[0-9]{10,15}$/.test(normalizedPhone)) {
      setProfileError("Please enter a valid phone number.");
      return;
    }

    const budget = Number(profileBudget);

    if (!Number.isFinite(budget) || budget <= 0) {
      setProfileError("Please enter a valid food budget.");
      return;
    }

    setProfileSaving(true);

    try {
      const updatedProfile = await updateCustomerProfile({
        full_name: profileName.trim(),
        phone: normalizedPhone,
        city: profileCity.trim(),
        diet: profileDiet,
        budget,
      });

      setProfile(updatedProfile);

      setCustomerName(
        updatedProfile.full_name ||
        updatedProfile.email ||
        "Customer"
      );

      setCity(updatedProfile.city || "Hyderabad");

      setProfileName(updatedProfile.full_name || "");
      setProfilePhone(updatedProfile.phone || "");
      setProfileCity(updatedProfile.city || "");
      setProfileDiet(
        updatedProfile.diet === "nonveg" ? "nonveg" : "veg"
      );
      setProfileBudget(String(updatedProfile.budget));

      setEditingProfile(false);
      setProfileSuccess("Profile updated successfully!");
    } catch (err) {
      const errorMessage =
        err instanceof Error
          ? err.message
          : "Unable to update profile.";

      setProfileError(errorMessage);

      if (errorMessage.toLowerCase().includes("session has expired")) {
        handleLogout();
      }
    } finally {
      setProfileSaving(false);
    }
  }

  // SAVE DELIVERY ADDRESS
  async function handleSaveAddress(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();

    setProfileError("");
    setProfileSuccess("");

    if (
      !addressLine1.trim() ||
      !addressCity.trim() ||
      !addressState.trim() ||
      !addressPincode.trim()
    ) {
      setProfileError("Please complete all required address fields.");
      return;
    }

    if (!/^\d{6}$/.test(addressPincode.trim())) {
      setProfileError("PIN code must contain exactly 6 digits.");
      return;
    }

    if (
      profile?.city &&
      addressCity.trim().toLowerCase() !== profile.city.trim().toLowerCase()
    ) {
      setProfileError(
        `Delivery city must match your registered city: ${profile.city}.`
      );
      return;
    }

    const address: AddressRequest = {
      line1: addressLine1.trim(),
      line2: addressLine2.trim() || null,
      city: addressCity.trim(),
      state: addressState.trim(),
      pincode: addressPincode.trim(),
      latitude: addressLatitude,
      longitude: addressLongitude,
    };

    setProfileSaving(true);

    try {
      const result = await updateDeliveryAddress(address);

      setProfile((previous) =>
        previous
          ? {
              ...previous,
              address: result.address,
            }
          : previous
      );

      setAddressLine1(result.address.line1);
      setAddressLine2(result.address.line2 || "");
      setAddressCity(result.address.city);
      setAddressState(result.address.state);
      setAddressPincode(result.address.pincode);
      setAddressLatitude(
        typeof result.address.latitude === "number"
          ? result.address.latitude
          : null
      );

      setAddressLongitude(
        typeof result.address.longitude === "number"
          ? result.address.longitude
          : null
      );

      setEditingAddress(false);
      setProfileSuccess("Delivery address saved successfully!");
    } catch (err) {
      const errorMessage =
        err instanceof Error ? err.message : "Unable to save address.";

      setProfileError(errorMessage);

      if (errorMessage.toLowerCase().includes("session has expired")) {
        handleLogout();
      }
    } finally {
      setProfileSaving(false);
    }
  }

  // AUTHENTICATION
  async function handleAuthentication(
    event: React.FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();
    setAuthError("");

    if (authMode === "register") {
      if (authPassword !== confirmPassword) {
        setAuthError("Passwords do not match.");
        return;
      }

      if (authPassword.length < 8) {
        setAuthError("Password must contain at least 8 characters.");
        return;
      }

      if (!authName.trim() || !authCity.trim() || !authPhone.trim()) {
        setAuthError("Please complete all required fields, including your phone number.");
        return;
      }

      const normalizedPhone = authPhone.replace(/[\s()-]/g, "");
      if (!/^\+?[0-9]{10,15}$/.test(normalizedPhone)) {
        setAuthError("Enter a valid phone number with 10 to 15 digits.");
        return;
      }
    }

    setAuthLoading(true);

    try {
      if (authMode === "register") {
        await registerCustomer({
          full_name: authName.trim(),
          email: authEmail.trim(),
          password: authPassword,
          phone: authPhone.replace(/[\s()-]/g, ""),
          city: authCity.trim(),
        });
      }

      const result = await loginCustomer(
        authEmail.trim(),
        authPassword
      );

      setCustomerName(result.full_name || result.email);
      setAuthenticated(true);
      setCity(authCity.trim() || "Hyderabad");

      setAuthPassword("");
      setConfirmPassword("");
      setAuthError("");

      const profileData = await getCustomerProfile();

      setProfile(profileData);
      setCustomerName(
        profileData.full_name || profileData.email || "Customer"
      );
      setCity(profileData.city || "Hyderabad");

      setAddressLine1(profileData.address?.line1 || "");
      setAddressLine2(profileData.address?.line2 || "");
      setAddressCity(profileData.address?.city || profileData.city || "");
      setAddressState(profileData.address?.state || "");
      setAddressPincode(profileData.address?.pincode || "");
      setAddressLatitude(
        typeof profileData.address?.latitude === "number"
          ? profileData.address.latitude
          : null
      );

      setAddressLongitude(
        typeof profileData.address?.longitude === "number"
          ? profileData.address.longitude
          : null
      );
      void refreshCart();
    } catch (err) {
      setAuthError(
        err instanceof Error ? err.message : "Authentication failed."
      );
    } finally {
      setAuthLoading(false);
    }
  }

  // LOGOUT
  function handleLogout() {
    stopVoiceOrdering();

    logout();
    setAuthenticated(false);
    setAuthMode("login");
    setAuthName("");
    setAuthEmail("");
    setAuthPassword("");
    setConfirmPassword("");
    setCustomerName("");
    setHistory([]);
    setMessage("");
    setChatError("");
    setSelectedRestaurant(null);
    setDishes([]);
    setRestaurants([]);

    setProfile(null);
    setShowProfile(false);
    setEditingAddress(false);
  }

  // RESTAURANT SEARCH
  async function handleSearch() {
    if (!city.trim()) {
      setError("Please enter a city.");
      return;
    }

    try {
      setLoading(true);
      setError("");
      setSelectedRestaurant(null);
      setDishes([]);

      const data = await searchRestaurants(city.trim());
      setRestaurants(data.restaurants);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Search failed.");
    } finally {
      setLoading(false);
    }
  }

  // RESTAURANT MENU
  async function handleViewMenu(restaurant: Restaurant) {
    try {
      setMenuLoading(true);
      setError("");
      setSelectedRestaurant(restaurant);

      const data = await getRestaurantMenu(restaurant.id);
      setDishes(data.menu);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Menu loading failed."
      );
      setDishes([]);
    } finally {
      setMenuLoading(false);
    }
  }

  function goBack() {
    setSelectedRestaurant(null);
    setDishes([]);
    setError("");
  }

  // CUSTOMER CART + CHECKOUT

  async function refreshCart() {
    try {
      const latestCart = await getCart();
      setCart(latestCart);
      return latestCart;
    } catch (err) {
      setCartNotice(
        err instanceof Error ? err.message : "Unable to load cart."
      );
      return null;
    }
  }

  async function handleAddDish(dish: Dish) {
    setCartBusy(true);
    setCartNotice("");

    try {
      await addToCart(dish.id, 1);

      // Immediately update the real cart.
      const latestCart = await getCart();
      setCart(latestCart);

      setOrderPreview(null);
      setCartNotice(`${dish.name} added to your cart.`);
    } catch (err) {
      setCartNotice(
        err instanceof Error ? err.message : "Unable to add dish."
      );
    } finally {
      setCartBusy(false);
    }
  }
  
  const handleUpdateCartQuantity = async (
    dishId: string,
    quantity: number
  ) => {
    try {
      setCartBusy(true);
      await updateCartQuantity(dishId, quantity);
      await refreshCart();
      setOrderPreview(null);
      setCartNotice("Cart quantity updated.");
    } catch (error) {
      setCartNotice(
        error instanceof Error ? error.message : "Unable to update cart."
      );
    } finally {
      setCartBusy(false);
    }
  };

  const handleRemoveCartItem = async (dishId: string) => {
    try {
      setCartBusy(true);
      await removeCartItem(dishId);
      await refreshCart();
      setOrderPreview(null);
      setCartNotice("Item removed from cart.");
    } catch (error) {
      setCartNotice(
        error instanceof Error ? error.message : "Unable to remove item."
      );
    } finally {
      setCartBusy(false);
    }
  };

  const handleClearCart = async () => {
    try {
      setCartBusy(true);
      await clearCart();
      await refreshCart();
      setOrderPreview(null);
      setCartNotice("Your cart is now empty.");
    } catch (error) {
      setCartNotice(
        error instanceof Error ? error.message : "Unable to clear cart."
      );
    } finally {
      setCartBusy(false);
    }
  };
  async function handlePreviewOrder() {
    setCartBusy(true);
    setCartNotice("");

    try {
      const latestCart = await getCart();
      setCart(latestCart);

      if (!latestCart?.items?.length) {
        throw new Error("Your cart is empty. Please add food first.");
      }

      const preview = await previewCartOrder();

      if (!preview.confirmation_id) {
        throw new Error("Unable to create order confirmation.");
      }

      setOrderPreview(preview);
    } catch (err) {
      setCartNotice(
        err instanceof Error ? err.message : "Unable to preview order."
      );
    } finally {
      setCartBusy(false);
    }
  }

  
  
  async function handlePlaceOrder() {
    if (!orderPreview?.confirmation_id || cartBusy) return;

    setCartBusy(true);
    setCartNotice("");

    try {
      const result = await placeCartOrder(
        orderPreview.confirmation_id,
        paymentMethod
      );

      // RAZORPAY ONLINE PAYMENT
      if (paymentMethod === "RAZORPAY") {
        const payment = (result as any).payment;

        if (
          !payment?.razorpay_order_id ||
          !payment?.razorpay_key_id
        ) {
          throw new Error("Razorpay order details are missing.");
        }

        const RazorpayCheckout = (window as any).Razorpay;

        if (!RazorpayCheckout) {
          throw new Error("Razorpay Checkout script is not loaded.");
        }

        const options = {
          key: payment.razorpay_key_id,
          amount: payment.amount,
          currency: payment.currency,
          name: "Twiggy Genie",
          description: "Food Order Payment",
          order_id: payment.razorpay_order_id,

          handler: async function (response: any) {
            try {
              setCartNotice("Verifying your payment. Please wait...");

              const verification = await verifyRazorpayPayment({
                order_id: result.order_id,
                razorpay_order_id: response.razorpay_order_id,
                razorpay_payment_id: response.razorpay_payment_id,
                razorpay_signature: response.razorpay_signature,
              });

              if (verification.payment_status !== "PAID") {
                setCartNotice(
                  `Payment status: ${verification.payment_status}. Your order is created, but payment is not confirmed as captured yet. Please check My Orders.`
                );

                setOrderPreview(null);
                await refreshCart();
                await handleOpenOrders();
                return;
              }

              const reply =
                `Payment successful! Your order ID is ${verification.order_id}.`;

              setOrderPreview(null);
              setCartNotice(reply);

              setChatMessages((previous) => [
                ...previous,
                { role: "assistant", text: reply },
              ]);

              await refreshCart();
              await handleOpenOrders();

              if (voiceConversationRef.current) {
                speakResponse(
                  "Payment successful. Your food order has been confirmed."
                );
              }
            } catch (err) {
              const errorMessage =
                err instanceof Error
                  ? err.message
                  : "Payment verification failed.";

              console.error("Razorpay verification error:", err);

              setCartNotice(
                `${errorMessage} Please check My Orders before attempting another payment.`
              );
            }
          },

          modal: {
            ondismiss: function () {
              setCartNotice(
                "Payment window closed. Your order was created, but payment is not confirmed. Please check My Orders."
              );
            },
          },

          theme: {
            color: "#16a34a",
          },
        };

        const razorpay = new RazorpayCheckout(options);

        razorpay.open();

        // The backend order has already been created.
        // Clear the preview to prevent duplicate order placement.
        setOrderPreview(null);
        return;
      }

      // CASH ON DELIVERY
      const reply =
        `Order placed successfully! Your order ID is ${result.order_id}.`;

      setOrderPreview(null);
      setCartNotice(reply);

      setChatMessages((previous) => [
        ...previous,
        { role: "assistant", text: reply },
      ]);

      await refreshCart();
      await handleOpenOrders();

      if (voiceConversationRef.current) {
        speakResponse(
          "Your order has been placed successfully. You can see your order ID on the screen."
        );
      }
    } catch (err) {
      const errorMessage =
        err instanceof Error
          ? err.message
          : "Unable to place order.";

      console.error("Order placement error:", err);

      setCartNotice(errorMessage);

      setChatMessages((previous) => [
        ...previous,
        { role: "assistant", text: errorMessage },
      ]);

      if (voiceConversationRef.current) {
        speakResponse(errorMessage);
      }
    } finally {
      setCartBusy(false);
    }
  }

  function isOrderConfirmation(text: string): boolean {
    return /^(yes|yeah|yep|okay|ok|sure|confirm|confirmed|go ahead|do it|place it|place this order|place that order|place the order|proceed)$/i.test(
      text.trim()
    );
  }

  function isOrderCancellation(text: string): boolean {
    return /^(no|nope|cancel|cancel order|don't|do not|stop|not now)$/i.test(
      text.trim()
    );
  }

  function isOrderRequest(text: string): boolean {
    return /\b(checkout|review my order|place my order|order now|proceed to checkout)\b/i.test(
      text.trim()
    );
  }

  function isViewCartRequest(text: string): boolean {
    return /\b(show|view|open|check|display|see)\b/i.test(text) &&
      /\b(cart|basket|bag)\b/i.test(text);
  }

  function isCODRequest(text: string): boolean {
    return /\b(cod|cash on delivery|pay on delivery)\b/i.test(text);
  }

  function isOrderHistoryRequest(text: string): boolean {
    return /\b(my orders|previous orders|past orders|order history|show orders|view orders|list my orders)\b/i.test(
      text.trim()
    );
  }

    // BASIC VOICE NAVIGATION
  function handleVoiceNavigation(command: string): boolean {
    const text = command.toLowerCase().trim();

    if (
      text.includes("stop voice ordering") ||
      text.includes("stop listening") ||
      text === "stop voice"
    ) {
      stopVoiceOrdering();
      return true;
    }

    if (
      text.includes("open profile") ||
      text.includes("show profile")
    ) {
      setShowProfile(true);
      setEditingAddress(false);
      void loadCustomerProfile();

      const reply = "Opening your profile.";

      setChatMessages((previous) => [
        ...previous,
        { role: "assistant", text: reply },
      ]);

      speakResponse(reply);
      return true;
    }

    if (
      text.includes("close profile") ||
      text.includes("back to home")
    ) {
      setShowProfile(false);

      const reply = "Returning to the home page.";

      setChatMessages((previous) => [
        ...previous,
        { role: "assistant", text: reply },
      ]);

      speakResponse(reply);
      return true;
    }

    if (
      text.includes("show restaurants") ||
      text.includes("find restaurants")
    ) {
      setShowProfile(false);
      setSelectedRestaurant(null);
      setDishes([]);

      const reply = "Showing restaurants.";

      setChatMessages((previous) => [
        ...previous,
        { role: "assistant", text: reply },
      ]);

      speakResponse(reply);
      return true;
    }

    if (
      text.includes("go back") ||
      text.includes("back to restaurants")
    ) {
      if (selectedRestaurant) {
        goBack();
        speakResponse("Going back to restaurants.");
        return true;
      }
    }

    return false;
  }

  // GENIE CHAT + DIRECT ORDER CONFIRMATION
  async function handleSendMessage(spokenMessage?: string) {
    const userMessage = (spokenMessage ?? message).trim();

    if (!userMessage || sendingRef.current) return;

    if (handleVoiceNavigation(userMessage)) {
      setMessage("");
      return;
    }

    const normalized = userMessage.toLowerCase().trim();

    setChatMessages((previous) => [
      ...previous,
      { role: "user", text: userMessage },
    ]);

    setMessage("");
    setChatError("");
    
    // SELECT CASH ON DELIVERY
    if (isCODRequest(normalized)) {
      setPaymentMethod("COD");

      const reply =
        "Cash on Delivery selected. Say confirm to place your order.";

      setChatMessages((previous) => [
        ...previous,
        { role: "assistant", text: reply },
      ]);

      if (voiceConversationRef.current) {
        speakResponse(reply);
      }

      return;
    }
    // VIEW REAL CART
    if (isViewCartRequest(normalized)) {
      sendingRef.current = true;
      setChatLoading(true);

      try {
        const latestCart = await refreshCart();

        const reply = !latestCart?.items?.length
          ? "Your cart is empty. Add some delicious food first."
          : [
              "Here is your current cart:",
              ...latestCart.items.map(
                (item) =>
                  `${item.dish_name}, quantity ${item.quantity}, ₹${item.line_total}`
              ),
              `Subtotal: ₹${latestCart.subtotal}`,
              "Say review my order when you are ready.",
            ].join("\n");

        setChatMessages((previous) => [
          ...previous,
          { role: "assistant", text: reply },
        ]);

        if (voiceConversationRef.current) speakResponse(reply);
      } finally {
        sendingRef.current = false;
        setChatLoading(false);
      }

      return;
    }

    // OPEN CUSTOMER ORDER HISTORY
    if (isOrderHistoryRequest(userMessage)) {
      setMessage("");

      await handleOpenOrders();

      const reply = "Sure! Here are your previous orders.";

      setChatMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          text: reply,
        },
      ]);

      if (voiceConversationRef.current) {
        speakResponse(reply);
      }

      return;
    }
    
    // CANCEL PENDING PREVIEW
    if (orderPreview?.confirmation_id && isOrderCancellation(normalized)) {
      setOrderPreview(null);

      const reply =
        "Order confirmation cancelled. Your cart has not been changed.";

      setChatMessages((previous) => [
        ...previous,
        { role: "assistant", text: reply },
      ]);

      if (voiceConversationRef.current) speakResponse(reply);
      return;
    }

    // CONFIRM PENDING ORDER
    if (orderPreview?.confirmation_id && isOrderConfirmation(normalized)) {
      sendingRef.current = true;
      setChatLoading(true);

      try {
        await handlePlaceOrder();
      } finally {
        sendingRef.current = false;
        setChatLoading(false);
      }

      return;
    }

    // REVIEW ORDER
    if (!orderPreview?.confirmation_id && isOrderRequest(normalized)) {
      sendingRef.current = true;
      setChatLoading(true);

      try {
        await handlePreviewOrder();

        // Preview is displayed in the cart panel.
        const reply =
          "Your order preview is ready. Please check the items and total on the screen, then confirm or cancel.";

        setChatMessages((previous) => [
          ...previous,
          { role: "assistant", text: reply },
        ]);

        if (voiceConversationRef.current) speakResponse(reply);
      } finally {
        sendingRef.current = false;
        setChatLoading(false);
      }

      return;
    }

    // NORMAL GENIE CHAT
    sendingRef.current = true;
    stopGenieSpeaking();
    setChatLoading(true);

    let responseText = "";
    let shouldLogout = false;

    try {
      const response = await chatWithGenie(userMessage, history);

      setHistory(response.history);

      responseText = response.reply;

      // Refresh cart after Genie uses its MCP tools.
      await refreshCart();

      // Refresh customer profile to get the latest saved budget.
      try {
        const latestProfile = await getCustomerProfile();

        setProfile(latestProfile);
      } catch (profileRefreshError) {
        console.error(
          "Failed to refresh customer profile:",
          profileRefreshError
        );
      }

      setChatMessages((previous) => [
        ...previous,
        { role: "assistant", text: response.reply },
      ]);
    } catch (err) {
      const errorMessage =
        err instanceof Error
          ? err.message
          : "Unable to contact Genie.";

      setChatError(errorMessage);
      responseText = errorMessage;

      if (errorMessage.toLowerCase().includes("session has expired")) {
        shouldLogout = true;
      }
    } finally {
      sendingRef.current = false;
      setChatLoading(false);
    }

    if (shouldLogout) {
      handleLogout();
      return;
    }

    if (voiceConversationRef.current && responseText) {
      speakResponse(responseText);
    }
  }

  function handleChatKeyDown(
    event: React.KeyboardEvent<HTMLTextAreaElement>
  ) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void handleSendMessage();
    }
  }

  // ROLE SELECTION
  if (selectedRole === null) {
    return <RoleSelection onSelectRole={setSelectedRole} />;
  }

  // RESTAURANT DASHBOARD
  if (selectedRole === "restaurant") {
    return <RestaurantDashboard onBack={() => setSelectedRole(null)} />;
  }

  // DELIVERY DASHBOARD
  if (selectedRole === "delivery") {
    return <DeliveryDashboard onBack={() => setSelectedRole(null)} />;
  }
  // ADMIN DASHBOARD
  if (selectedRole === "admin") {
    if (!adminAuthenticated) {
      return (
        <AdminAuth
          onLogin={() => setAdminAuthenticated(true)}
          onBack={() => setSelectedRole(null)}
        />
      );
    }

    return (
      <AdminDashboard
        onLogout={() => {
          setAdminAuthenticated(false);
          setSelectedRole(null);
        }}
      />
    );
  }


  // LOGIN AND REGISTRATION SCREEN
  if (!authenticated) {
    return (
      <div className="app auth-background">
        <header className="navbar">
          <h2>🍃 Twiggy Genie</h2>
          <span>AI Food Assistant</span>
        </header>

        <main className="container">
          <section className="auth-card">
            <div className="auth-heading">
              <div className="auth-logo">🍃</div>

              <h1>
                {authMode === "login"
                  ? "Welcome Back!"
                  : "Create Your Account"}
              </h1>

              <p>
                {authMode === "login"
                  ? "Login to discover delicious food with Twiggy Genie."
                  : "Join Twiggy Genie and discover your favourite food."}
              </p>
            </div>

            <form onSubmit={handleAuthentication}>
              {authMode === "register" && (
                <div className="auth-field">
                  <label htmlFor="auth-name">Full Name</label>
                  <input
                    id="auth-name"
                    type="text"
                    value={authName}
                    onChange={(e) => setAuthName(e.target.value)}
                    placeholder="Enter your full name"
                    autoComplete="name"
                    minLength={2}
                    maxLength={160}
                    required
                  />
                </div>
              )}

              {authMode === "register" && (
                <div className="auth-field">
                  <label htmlFor="auth-phone">Mobile Number</label>
                  <input
                    id="auth-phone"
                    type="tel"
                    value={authPhone}
                    onChange={(e) => setAuthPhone(e.target.value)}
                    placeholder="Enter your mobile number"
                    autoComplete="tel"
                    inputMode="tel"
                    maxLength={18}
                    required
                  />
                  <small>
                    Required for delivery coordination and order updates.
                  </small>
                </div>
              )}

              <div className="auth-field">
                <label htmlFor="auth-email">Email Address</label>
                <input
                  id="auth-email"
                  type="email"
                  value={authEmail}
                  onChange={(e) => setAuthEmail(e.target.value)}
                  placeholder="Enter your email address"
                  autoComplete="email"
                  required
                />
              </div>

              <div className="auth-field">
                <label htmlFor="auth-password">Password</label>

                <div className="password-input-wrapper">
                  <input
                    id="auth-password"
                    type={showPassword ? "text" : "password"}
                    value={authPassword}
                    onChange={(e) => setAuthPassword(e.target.value)}
                    placeholder="Enter your password"
                    autoComplete={
                      authMode === "login"
                        ? "current-password"
                        : "new-password"
                    }
                    minLength={authMode === "register" ? 8 : 1}
                    maxLength={72}
                    required
                  />

                  <button
                    type="button"
                    className="password-toggle"
                    onClick={() => setShowPassword(!showPassword)}
                  >
                    {showPassword ? "Hide" : "Show"}
                  </button>
                </div>
              </div>
              {authMode === "login" && (
                <button
                  type="button"
                  className="forgot-password-link"
                  onClick={() => {
                    setShowCustomerRecovery(true);
                    setAuthError("");
                  }}
                >
                  Forgot Password?
                </button>
              )}

              {authMode === "register" && (
                <>
                  <div className="auth-field">
                    <label htmlFor="confirm-password">
                      Confirm Password
                    </label>

                    <div className="password-input-wrapper">
                      <input
                        id="confirm-password"
                        type={showConfirmPassword ? "text" : "password"}
                        value={confirmPassword}
                        onChange={(e) => setConfirmPassword(e.target.value)}
                        placeholder="Re-enter your password"
                        autoComplete="new-password"
                        minLength={8}
                        maxLength={72}
                        required
                      />

                      <button
                        type="button"
                        className="password-toggle"
                        onClick={() =>
                          setShowConfirmPassword(!showConfirmPassword)
                        }
                      >
                        {showConfirmPassword ? "Hide" : "Show"}
                      </button>
                    </div>

                    {confirmPassword && (
                      <small
                        className={
                          authPassword === confirmPassword
                            ? "password-match"
                            : "password-mismatch"
                        }
                      >
                        {authPassword === confirmPassword
                          ? "✓ Passwords match"
                          : "✕ Passwords do not match"}
                      </small>
                    )}
                  </div>

                  <div className="auth-field">
                    <label htmlFor="auth-city">Delivery City</label>

                    <input
                      id="auth-city"
                      type="text"
                      value={authCity}
                      onChange={(e) =>
                        handleManualCityChange(e.target.value)
                      }
                      placeholder="Enter your delivery city"
                      required
                    />

                    <button
                      type="button"
                      className="location-button"
                      onClick={getCurrentLocation}
                      disabled={locationLoading}
                    >
                      {locationLoading
                        ? "📍 Detecting location..."
                        : "📍 Use My Current Location"}
                    </button>

                    {locationInfo && (
                      <div className="location-result">
                        <strong>
                          {locationVerified
                            ? "✓ Location detected"
                            : "⚠ Outside delivery area"}
                        </strong>

                        <p>Locality: {locationInfo.city}</p>
                        <p>District: {locationInfo.district}</p>
                        <p>State: {locationInfo.state}</p>

                        {locationInfo.postcode && (
                          <p>PIN Code: {locationInfo.postcode}</p>
                        )}

                        <small>
                          Location accuracy: approximately{" "}
                          {Math.round(locationInfo.accuracy)} metres
                        </small>

                        <small>{locationInfo.address}</small>

                        <div className="map-preview">
                          <iframe
                            title="Your selected location"
                            src={`https://www.openstreetmap.org/export/embed.html?bbox=${locationInfo.longitude - 0.01}%2C${locationInfo.latitude - 0.01}%2C${locationInfo.longitude + 0.01}%2C${locationInfo.latitude + 0.01}&layer=mapnik&marker=${locationInfo.latitude}%2C${locationInfo.longitude}`}
                            loading="lazy"
                          />
                        </div>

                        <a
                          href={`https://www.openstreetmap.org/?mlat=${locationInfo.latitude}&mlon=${locationInfo.longitude}#map=16/${locationInfo.latitude}/${locationInfo.longitude}`}
                          target="_blank"
                          rel="noreferrer"
                          className="map-open-link"
                        >
                          Open Full Map ↗
                        </a>
                      </div>
                    )}

                    {locationError && (
                      <p className="location-error" role="alert">
                        {locationError}
                      </p>
                    )}

                    <small className="location-hint">
                      You can enter a supported delivery city manually.
                    </small>
                  </div>
                </>
              )}

              {authError && (
                <p className="error" role="alert">
                  {authError}
                </p>
              )}

              <button
                type="submit"
                className="auth-submit"
                disabled={authLoading || locationLoading}
              >
                {authLoading
                  ? "Please wait..."
                  : authMode === "login"
                    ? "Login →"
                    : "Create Account →"}
              </button>
            </form>
            {showCustomerRecovery && (
              <PasswordRecovery
                accountType="customer"
                onBack={() => {
                  setShowCustomerRecovery(false);
                  setAuthError("");
                }}
              />
            )}
            <p className="auth-switch">
              {authMode === "login"
                ? "Don't have an account? "
                : "Already have an account? "}

              <button
                type="button"
                onClick={() => {
                  setAuthMode(
                    authMode === "login" ? "register" : "login"
                  );
                  setAuthError("");
                  setConfirmPassword("");
                }}
              >
                {authMode === "login" ? "Register" : "Login"}
              </button>
            </p>
          </section>
        </main>
      </div>
    );
  }

  // MAIN APPLICATION
  return (
    <div className="app">
      <header className="navbar">
        <h2>🍃 Twiggy Genie</h2>

        <div className="navbar-user">
          <button type="button" onClick={() => setSelectedRole(null)}>
            Switch Role
          </button>

          <span>Welcome, {customerName}</span>

          <button
            type="button"
            className="profile-button"
            onClick={handleOpenProfile}
          >
            👤 Profile
          </button>

          <button
            type="button"
            className="profile-button"
            onClick={() => void handleOpenOrders()}
          >
            📦 My Orders
          </button>

          <button type="button" onClick={handleLogout}>
            Logout
          </button>
        </div>
      </header>

      <main className="container">
        {/* CUSTOMER PROFILE */}
        {showProfile && (
          <section className="search-box profile-section">
            <div className="profile-header">
              <div>
                <h2>👤 My Profile</h2>
                <p>Manage your account and delivery address.</p>
              </div>

              <button
                type="button"
                className="back-button"
                onClick={() => {
                  setShowProfile(false);
                  setProfileError("");
                  setProfileSuccess("");
                  setEditingAddress(false);
                }}
              >
                ✕ Close
              </button>
            </div>

            {profileLoading ? (
              <p className="empty">Loading your profile...</p>
            ) : (
              <>
                {profileError && (
                  <p className="error" role="alert">
                    {profileError}
                  </p>
                )}

                {profileSuccess && (
                  <p className="profile-success" role="status">
                    ✓ {profileSuccess}
                  </p>
                )}

                {profile && (
                  <>
                    {/* PERSONAL INFORMATION */}
                    <div className="profile-details">
                      <div className="profile-address-heading">
                        <h3>Personal Information</h3>

                        {!editingProfile && (
                          <button
                            type="button"
                            onClick={() => {
                              setProfileName(profile.full_name || "");
                              setProfilePhone(profile.phone || "");
                              setProfileCity(profile.city || "");
                              setProfileDiet(
                                profile.diet === "nonveg" ? "nonveg" : "veg"
                              );
                              setProfileBudget(String(profile.budget || 500));

                              setEditingAddress(false);
                              setEditingProfile(true);
                              setProfileError("");
                              setProfileSuccess("");
                            }}
                          >
                            ✏️ Edit Profile
                          </button>
                        )}
                      </div>

                      {editingProfile ? (
                        <form
                          className="address-form"
                          onSubmit={handleSaveProfile}
                        >
                          <div className="auth-field">
                            <label htmlFor="profile-name">Full Name *</label>
                            <input
                              id="profile-name"
                              type="text"
                              value={profileName}
                              onChange={(e) => setProfileName(e.target.value)}
                              placeholder="Enter your full name"
                              minLength={2}
                              maxLength={160}
                              required
                            />
                          </div>

                          <div className="auth-field">
                            <label htmlFor="profile-phone">Mobile Number *</label>
                            <input
                              id="profile-phone"
                              type="tel"
                              value={profilePhone}
                              onChange={(e) => setProfilePhone(e.target.value)}
                              placeholder="Enter mobile number"
                              maxLength={15}
                              required
                            />
                          </div>

                          <div className="auth-field">
                            <label htmlFor="profile-email">Email</label>
                            <input
                              id="profile-email"
                              type="email"
                              value={profile.email || ""}
                              disabled
                            />
                            <small>Email address cannot be changed here.</small>
                          </div>

                          <div className="auth-field">
                            <label htmlFor="profile-city">Registered City *</label>
                            <input
                              id="profile-city"
                              type="text"
                              value={profileCity}
                              onChange={(e) => setProfileCity(e.target.value)}
                              placeholder="Enter your city"
                              required
                            />
                          </div>

                          <div className="auth-field">
                            <label htmlFor="profile-diet">Food Preference *</label>
                            <select
                              id="profile-diet"
                              value={profileDiet}
                              onChange={(e) =>
                                setProfileDiet(e.target.value as "veg" | "nonveg")
                              }
                              required
                            >
                              <option value="veg">Vegetarian</option>
                              <option value="nonveg">Non-Vegetarian</option>
                            </select>
                          </div>

                          <div className="auth-field">
                            <label htmlFor="profile-budget">Food Budget (₹) *</label>
                            <input
                              id="profile-budget"
                              type="number"
                              min="1"
                              value={profileBudget}
                              onChange={(e) => setProfileBudget(e.target.value)}
                              placeholder="Enter your budget"
                              required
                            />
                          </div>

                          <div className="address-actions">
                            <button type="submit" disabled={profileSaving}>
                              {profileSaving ? "Saving..." : "💾 Save Changes"}
                            </button>

                            <button
                              type="button"
                              className="cancel-button"
                              onClick={() => {
                                setEditingProfile(false);
                                setProfileError("");
                                setProfileSuccess("");
                              }}
                              disabled={profileSaving}
                            >
                              Cancel
                            </button>
                          </div>
                        </form>
                      ) : (
                        <>
                          <div className="profile-detail-row">
                            <strong>Full Name</strong>
                            <span>{profile.full_name || "Not available"}</span>
                          </div>

                          <div className="profile-detail-row">
                            <strong>Email</strong>
                            <span>{profile.email || "Not available"}</span>
                          </div>

                          <div className="profile-detail-row">
                            <strong>Mobile Number</strong>
                            <span>{profile.phone || "Not available"}</span>
                          </div>

                          <div className="profile-detail-row">
                            <strong>Registered City</strong>
                            <span>{profile.city}</span>
                          </div>

                          <div className="profile-detail-row">
                            <strong>Food Preference</strong>
                            <span>
                              {profile.diet === "veg"
                                ? "Vegetarian"
                                : "Non-Vegetarian"}
                            </span>
                          </div>

                          <div className="profile-detail-row">
                            <strong>Budget</strong>
                            <span>₹{profile.budget}</span>
                          </div>
                        </>
                      )}
                    </div>

                    {/* DELIVERY ADDRESS */}
                    <div className="profile-address">
                      <div className="profile-address-heading">
                        <div>
                          <h3>📍 Delivery Address</h3>
                          <p>
                            Save your address to reuse it during checkout.
                          </p>
                        </div>

                        {!editingAddress && (
                          <button
                            type="button"
                            onClick={() => {
                              setAddressLine1(profile.address?.line1 || "");
                              setAddressLine2(profile.address?.line2 || "");
                              setAddressCity(
                                profile.address?.city || profile.city
                              );
                              setAddressState(profile.address?.state || "");
                              setAddressPincode(
                                profile.address?.pincode || ""
                              );
                              setAddressLatitude(
                                typeof profile.address?.latitude === "number"
                                  ? profile.address.latitude
                                  : null
                              );
                              setAddressLongitude(
                                typeof profile.address?.longitude === "number"
                                  ? profile.address.longitude
                                  : null
                              );

                              setEditingAddress(true);
                              setProfileError("");
                              setProfileSuccess("");
                            }}
                          >
                            {profile.address
                              ? "✏️ Edit Address"
                              : "+ Add Address"}
                          </button>
                        )}
                      </div>

                      {!editingAddress ? (
                        profile.address ? (
                          <div className="saved-address">
                            <p>{profile.address.line1}</p>

                            {profile.address.line2 && (
                              <p>{profile.address.line2}</p>
                            )}

                            <p>
                              {profile.address.city},{" "}
                              {profile.address.state}
                            </p>

                            <p>PIN: {profile.address.pincode}</p>

                            <span className="address-saved-label">
                              ✓ Address saved
                            </span>
                          </div>
                        ) : (
                          <div className="empty-address">
                            <p>You haven't added a delivery address yet.</p>

                            <button
                              type="button"
                              onClick={() => {
                                setAddressCity(profile.city);
                                setEditingAddress(true);
                              }}
                            >
                              Add Delivery Address
                            </button>
                          </div>
                        )
                      ) : (
                        <form
                          className="address-form"
                          onSubmit={handleSaveAddress}
                        >
                          <div className="auth-field">
                            <label htmlFor="address-line1">
                              House / Flat / Street Address *
                            </label>
                            <input
                              id="address-line1"
                              type="text"
                              value={addressLine1}
                              onChange={(e) =>
                                setAddressLine1(e.target.value)
                              }
                              placeholder="House number, street name"
                              maxLength={250}
                              required
                            />
                          </div>

                          <div className="auth-field">
                            <label htmlFor="address-line2">
                              Area / Landmark (Optional)
                            </label>
                            <input
                              id="address-line2"
                              type="text"
                              value={addressLine2}
                              onChange={(e) =>
                                setAddressLine2(e.target.value)
                              }
                              placeholder="Area, landmark"
                              maxLength={250}
                            />
                          </div>

                          <div className="address-grid">
                            <div className="auth-field">
                              <label htmlFor="address-city">City *</label>
                              <input
                                id="address-city"
                                type="text"
                                value={addressCity}
                                onChange={(e) =>
                                  setAddressCity(e.target.value)
                                }
                                placeholder="City"
                                required
                              />
                            </div>

                            <div className="auth-field">
                              <label htmlFor="address-state">State *</label>
                              <input
                                id="address-state"
                                type="text"
                                value={addressState}
                                onChange={(e) =>
                                  setAddressState(e.target.value)
                                }
                                placeholder="State"
                                required
                              />
                            </div>
                          </div>

                          <div className="auth-field">
                            <label htmlFor="address-pincode">PIN Code *</label>
                            <input
                              id="address-pincode"
                              type="text"
                              inputMode="numeric"
                              value={addressPincode}
                              onChange={(e) =>
                                setAddressPincode(
                                  e.target.value.replace(/\D/g, "").slice(0, 6)
                                )
                              }
                              placeholder="6-digit PIN code"
                              maxLength={6}
                              required
                            />
                          </div>

                          <div className="address-map-section">
                            <h3>📍 Choose Your Delivery Location</h3>
                            <p>
                              Click anywhere on the map or drag the marker
                              to your exact delivery location.
                            </p>

                            <MapContainer
                              center={mapPosition}
                              zoom={15}
                              scrollWheelZoom={true}
                              style={{ height: "320px", width: "100%" }}
                            >
                              <AddressMapController position={mapPosition} />

                              <TileLayer
                                attribution="&copy; OpenStreetMap contributors"
                                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                              />

                              <AddressMapMarker
                                position={mapPosition}
                                onPositionChange={
                                  handleAddressMapPositionChange
                                }
                              />
                            </MapContainer>

                            {addressLatitude !== null &&
                              addressLongitude !== null && (
                                <small>
                                  Selected coordinates:{" "}
                                  {addressLatitude.toFixed(6)},{" "}
                                  {addressLongitude.toFixed(6)}
                                </small>
                              )}
                          </div>

                          <p className="address-city-note">
                            Your delivery city must match your registered
                            city: <strong>{profile.city}</strong>.
                          </p>

                          <div className="address-actions">
                            <button
                              type="submit"
                              disabled={profileSaving}
                            >
                              {profileSaving
                                ? "Saving..."
                                : "💾 Save Address"}
                            </button>

                            <button
                              type="button"
                              className="cancel-button"
                              onClick={() => {
                                setEditingAddress(false);
                                setProfileError("");

                                setAddressLine1(
                                  profile.address?.line1 || ""
                                );
                                setAddressLine2(
                                  profile.address?.line2 || ""
                                );
                                setAddressCity(
                                  profile.address?.city || profile.city
                                );
                                setAddressState(
                                  profile.address?.state || ""
                                );
                                setAddressPincode(
                                  profile.address?.pincode || ""
                                );
                                setAddressLatitude(
                                  typeof profile.address?.latitude === "number"
                                    ? profile.address.latitude
                                    : null
                                );
                                setAddressLongitude(
                                  typeof profile.address?.longitude === "number"
                                    ? profile.address.longitude
                                    : null
                                );
                              }}
                              disabled={profileSaving}
                            >
                              Cancel
                            </button>
                          </div>
                        </form>
                      )}
                    </div>
                  </>
                )}
              </>
            )}
          </section>
        )}
        
        {/* CUSTOMER ORDER HISTORY */}
        {showOrders && (
          <section className="search-box profile-section">
            <div className="profile-header">
              <div>
                <h2>📦 My Orders</h2>
                <p>View your orders and track their progress.</p>
              </div>

              <button
                type="button"
                className="back-button"
                onClick={() => {
                  setShowOrders(false);
                  setSelectedReceipt(null);
                }}
              >
                ← Back
              </button>
            </div>

            <button
              type="button"
              onClick={() => void handleOpenOrders()}
              disabled={ordersLoading}
            >
              {ordersLoading ? "Refreshing..." : "↻ Refresh Orders"}
            </button>

            {ordersError && (
              <p className="error" role="alert">{ordersError}</p>
            )}

            {ordersLoading ? (
              <p className="empty">Loading your orders...</p>
            ) : customerOrders.length === 0 ? (
              <div className="cart-empty">
                <span>📦</span>
                <strong>No orders found</strong>
                <p>Your placed orders will appear here.</p>
              </div>
            ) : (
              <div className="orders-list">
                {customerOrders.map((order: any, index: number) => {
                  const orderId = String(order.order_id || order.id || "");
                  const selectedId = selectedReceipt
                    ? String(selectedReceipt.order_id || selectedReceipt.id || "")
                    : "";
                  const isReceiptOpen = selectedId === orderId;

                  return (
                    <article
                      className="search-box"
                      key={orderId || index}
                    >
                      <h3>Order #{orderId || "N/A"}</h3>

                      <p>
                        Restaurant:{" "}
                        {order.restaurant?.name || order.restaurant_name || "Restaurant"}
                      </p>

                      <p>
                        Total: ₹{Number(order.total || 0).toFixed(2)}
                      </p>

                      <p>
                        Order Status: <strong>{order.status || "Processing"}</strong>
                      </p>

                      <p>
                        Payment Method:{" "}
                        {order.payment?.method || order.payment_method || "Not available"}
                      </p>

                      <p>
                        Payment Status:{" "}
                        {order.payment?.status || order.payment_status || "Not available"}
                      </p>
                      {/* RAZORPAY REFUND DETAILS */}
                      {String(order.payment?.method || "").toUpperCase() === "RAZORPAY" &&
                        String(order.status || "").toUpperCase() === "CANCELLED" &&
                        ["PENDING", "PROCESSED", "FAILED"].includes(
                          String(order.payment?.refund_status || "").toUpperCase()
                        ) && (
                          <div className={`refund-card refund-${String(
                            order.payment.refund_status
                          ).toLowerCase()}`}>
                            <h3>
                              💳 Refund Details
                            </h3>

                            {String(order.payment.refund_status).toUpperCase() === "PENDING" && (
                              <>
                                <strong>⏳ Refund initiated</strong>
                                <p>
                                  Your refund request has been sent to Razorpay and is being processed.
                                </p>
                              </>
                            )}

                            {String(order.payment.refund_status).toUpperCase() === "PROCESSED" && (
                              <>
                                <strong>✓ Refund processed</strong>
                                <p>
                                  Your refund has been processed successfully by Razorpay.
                                </p>
                                <p>
                                  The amount may take 5–7 working days to reach your bank account.
                                </p>
                              </>
                            )}

                            {String(order.payment.refund_status).toUpperCase() === "FAILED" && (
                              <>
                                <strong>⚠️ Refund failed</strong>
                                <p>
                                  Your refund could not be processed. Please contact customer support.
                                </p>
                              </>
                            )}

                            <div className="refund-detail-row">
                              <span>Refund Amount</span>
                              <strong>
                                ₹{(
                                  Number(order.payment.amount_paise || 0) / 100 ||
                                  Number(order.total || 0)
                                ).toFixed(2)}
                              </strong>
                            </div>

                            {order.payment.razorpay_refund_id && (
                              <div className="refund-detail-row">
                                <span>Refund ID</span>
                                <strong>{order.payment.razorpay_refund_id}</strong>
                              </div>
                            )}

                            {order.payment.refunded_at && (
                              <div className="refund-detail-row">
                                <span>Refund Date</span>
                                <strong>
                                  {new Date(order.payment.refunded_at).toLocaleString("en-IN")}
                                </strong>
                              </div>
                            )}

                            <div className="refund-detail-row">
                              <span>Payment Method</span>
                              <strong>Razorpay</strong>
                            </div>
                          </div>
                        )}

                      {order.created_at && (
                        <p>
                          Date: {new Date(order.created_at).toLocaleString("en-IN")}
                        </p>
                      )}

                      <button
                        type="button"
                        className="profile-button"
                        onClick={() => setSelectedReceipt(isReceiptOpen ? null : order)}
                      >
                        {isReceiptOpen ? "🧾 Hide Receipt" : "🧾 View Receipt"}
                      </button>

                      {/* RECEIPT DIRECTLY UNDER ITS ORDER */}
                      {isReceiptOpen && (
                        <section className="receipt-section">
                          <div className="profile-header">
                            <div>
                              <h2>🧾 Order Receipt</h2>
                              <p>Order #{orderId}</p>
                            </div>

                            <button
                              type="button"
                              className="back-button"
                              onClick={() => setSelectedReceipt(null)}
                            >
                              ✕ Close
                            </button>
                          </div>

                          <hr />

                          <h3>Restaurant Details</h3>
                          <p>
                            <strong>Restaurant:</strong>{" "}
                            {order.restaurant?.name || order.restaurant_name || "Not available"}
                          </p>
                          <p>
                            <strong>Order Date:</strong>{" "}
                            {order.created_at
                              ? new Date(order.created_at).toLocaleString("en-IN")
                              : "Not available"}
                          </p>
                          <p>
                            <strong>Order Status:</strong> {order.status || "Processing"}
                          </p>

                          <hr />

                          <h3>Ordered Items</h3>
                          {(order.items || []).map((item: any, itemIndex: number) => {
                            const price = Number(item.unit_price ?? item.price ?? 0);
                            const quantity = Number(item.quantity || 0);
                            const itemTotal = Number(item.item_total ?? price * quantity);

                            return (
                              <div
                                className="cart-line"
                                key={item.id || item.dish_id || itemIndex}
                              >
                                <div>
                                  <strong>{item.dish_name || item.name || "Food Item"}</strong>
                                  <small>₹{price.toFixed(2)} × {quantity}</small>
                                </div>
                                <strong>₹{itemTotal.toFixed(2)}</strong>
                              </div>
                            );
                          })}

                          <hr />

                          <h3>Bill Summary</h3>
                          {[
                            ["Subtotal", order.subtotal],
                            ["Delivery Fee", order.delivery_fee],
                            ["Peak Fee", order.peak_fee],
                            ["Surge Fee", order.surge_fee],
                            ["Offer Discount", -Number(order.offer_discount || 0)],
                          ].map(([label, value]) => (
                            <div className="cart-total" key={String(label)}>
                              <span>{label}</span>
                              <strong>₹{Number(value || 0).toFixed(2)}</strong>
                            </div>
                          ))}

                          <div className="cart-total">
                            <span>Delivery Distance</span>
                            <strong>
                              {Number(order.delivery_distance_km || 0).toFixed(2)} km
                            </strong>
                          </div>

                          <div className="cart-total preview-grand-total">
                            <strong>Total</strong>
                            <strong>₹{Number(order.total || 0).toFixed(2)}</strong>
                          </div>
                          <hr />

                          <h3>Payment Details</h3>
                          <p>
                            <strong>Payment Method:</strong>{" "}
                            {order.payment?.method || order.payment_method || "Not available"}
                          </p>
                          <p>
                            <strong>Payment Status:</strong>{" "}
                            {order.payment?.status || order.payment_status || "Not available"}
                          </p>
                          {order.payment?.razorpay_payment_id && (
                            <p>
                              <strong>Payment ID:</strong>{" "}
                              {order.payment.razorpay_payment_id}
                            </p>
                          )}

                          <hr />

                          <h3>Delivery Address</h3>
                          {order.delivery_address ? (
                            <p>
                              {typeof order.delivery_address === "string"
                                ? order.delivery_address
                                : [
                                    order.delivery_address.line1,
                                    order.delivery_address.line2,
                                    order.delivery_address.city,
                                    order.delivery_address.state,
                                    order.delivery_address.pincode,
                                  ].filter(Boolean).join(", ")}
                            </p>
                          ) : (
                            <p>Delivery address not available</p>
                          )}

                          <hr />

                          <h3>Delivery Details</h3>
                          <p>
                            <strong>Delivery Partner:</strong>{" "}
                            {order.delivery?.partner_name || "Not assigned"}
                          </p>
                          <p>
                            <strong>Partner Phone:</strong>{" "}
                            {order.delivery?.partner_phone || "Not available"}
                          </p>
                          <p>
                            <strong>Delivery Status:</strong>{" "}
                            {order.delivery?.assignment_status || "Not assigned"}
                          </p>
                          <p>
                            <strong>Assigned At:</strong>{" "}
                            {order.delivery?.assigned_at
                              ? new Date(order.delivery.assigned_at).toLocaleString("en-IN")
                              : "Not available"}
                          </p>
                          <p>
                            <strong>Picked Up At:</strong>{" "}
                            {order.delivery?.picked_up_at
                              ? new Date(order.delivery.picked_up_at).toLocaleString("en-IN")
                              : "Not picked up yet"}
                          </p>
                          <p>
                            <strong>Delivered At:</strong>{" "}
                            {order.delivery?.delivered_at
                              ? new Date(order.delivery.delivered_at).toLocaleString("en-IN")
                              : "Not delivered yet"}
                          </p>

                          <hr />

                          <button
                            type="button"
                            className="checkout-button"
                            onClick={() => window.print()}
                          >
                            🖨️ Print Receipt
                          </button>
                        </section>
                      )}

                      {["PLACED", "ACCEPTED"].includes(
                        String(order.status || "").toUpperCase()
                      ) &&
                        (
                          String(
                            order.payment?.status || order.payment_status || ""
                          ).toUpperCase() !== "PAID" ||
                          (
                            String(order.payment?.method || "").toUpperCase() === "RAZORPAY" &&
                            String(order.payment?.refund_status || "NONE").toUpperCase() === "NONE"
                          )
                        ) && (
                          <button
                            type="button"
                            className="cancel-button"
                            onClick={() =>
                              void handleCancelCustomerOrder(orderId)
                            }
                            disabled={ordersLoading}
                          >
                            Cancel Order
                          </button>
                        )}
                    </article>
                  );
                })}
              </div>
            )}
          </section>
        )}


        {/* GENIE CHAT AND RESTAURANTS */}
        {!showProfile && !showOrders && (
          <div className="customer-home-layout">
            <div className="customer-main-column">

              {/* TWIGGY GENIE */}
              <section className={`genie-chat ${chatExpanded ? "expanded" : "compact"}`}>
                <div className="genie-heading">
                  <div className="genie-brand">
                    <div className="genie-avatar">🤖</div>
                    <div>
                      <h2>Twiggy Genie</h2>
                      <span className="genie-online">
                        <span className="online-dot"></span>
                        Your AI food assistant
                      </span>
                    </div>
                  </div>

                  <button
                    type="button"
                    className="chat-toggle"
                    onClick={() => setChatExpanded((v) => !v)}
                  >
                    {chatExpanded ? "Minimize −" : "Chat with Genie ✨"}
                  </button>
                </div>

                {chatExpanded && (
                  <div className="genie-chat-body">
                    <div className="chat-window" aria-live="polite">
                      {chatMessages.length === 0 && (
                        <div className="genie-welcome">
                          <span>👋</span>
                          <div>
                            <strong>Hey! What are you craving today?</strong>
                            <p>
                              Discover restaurants, find dishes and place
                              your order with me.
                            </p>
                          </div>
                        </div>
                      )}

                      {chatMessages.map((chat, index) => (
                        <div
                          key={index}
                          className={`chat-message ${chat.role}`}
                        >
                          <div className="chat-avatar">
                            {chat.role === "assistant" ? "🤖" : "👤"}
                          </div>
                          <div className="chat-bubble">
                            <strong>
                              {chat.role === "assistant" ? "Genie" : "You"}
                            </strong>
                            <p>{chat.text}</p>
                          </div>
                        </div>
                      ))}

                      {chatLoading && (
                        <div className="chat-message assistant">
                          <div className="chat-avatar">🤖</div>
                          <div className="chat-bubble typing-bubble">
                            <strong>Genie</strong>
                            <p>Finding something delicious...</p>
                          </div>
                        </div>
                      )}
                    </div>

                    {chatError && (
                      <p className="error" role="alert">{chatError}</p>
                    )}

                    <div className="genie-input-wrapper">
                      <textarea
                        value={message}
                        onChange={(e) => setMessage(e.target.value)}
                        onKeyDown={handleChatKeyDown}
                        placeholder="Ask Genie... e.g. Find veg biryani under ₹250"
                        rows={2}
                        disabled={chatLoading}
                      />

                      <button
                        type="button"
                        className="genie-send-button"
                        onClick={() => void handleSendMessage()}
                        disabled={chatLoading || !message.trim()}
                      >
                        {chatLoading ? "Sending..." : "Send ➤"}
                      </button>
                    </div>

                    <div className="genie-tools">
                      <button
                        type="button"
                        className="voice-button"
                        onClick={startVoiceOrdering}
                        disabled={voiceConversation || chatLoading}
                      >
                        🎙 Hands-Free
                      </button>

                      <button
                        type="button"
                        className="voice-button"
                        onClick={stopVoiceOrdering}
                        disabled={!voiceConversation}
                      >
                        End Session
                      </button>

                      <button
                        type="button"
                        className="voice-button"
                        onClick={startVoiceRecognition}
                        disabled={chatLoading || voiceConversation}
                      >
                        🎤 Speak Once
                      </button>

                      <button
                        type="button"
                        className="voice-button stop-speaking-button"
                        onClick={stopGenieSpeaking}
                      >
                        🔇 Stop Voice
                      </button>
                    </div>

                    <div className="voice-settings">
                      <label>
                        <input
                          type="checkbox"
                          checked={voiceEnabled}
                          onChange={(e) => {
                            setVoiceEnabled(e.target.checked);
                            if (!e.target.checked) stopGenieSpeaking();
                          }}
                        />
                        Enable voice responses
                      </label>

                      {voiceConversation && (
                        <small className="voice-status">🎙 Hands-free ordering active</small>
                      )}

                      {isListening && (
                        <small className="voice-status">🎤 Listening...</small>
                      )}

                      {isSpeaking && (
                        <small className="voice-status">🔊 Genie is speaking...</small>
                      )}

                      {voiceError && (
                        <p className="error" role="alert">{voiceError}</p>
                      )}
                    </div>
                  </div>
                )}
              </section>

              {/* RESTAURANT HOME */}
              {!selectedRestaurant ? (
                <>
                  <section className="restaurant-search-section">
                    <div className="restaurant-search-heading">
                      <div>
                        <span className="welcome-tag">EXPLORE FOOD</span>
                        <h1>Find your next favourite meal.</h1>
                        <p>Discover restaurants and delicious food near you.</p>
                      </div>
                    </div>

                    <div className="search-area">
                      <input
                        value={city}
                        onChange={(e) => setCity(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === "Enter") handleSearch();
                        }}
                        placeholder="📍 Enter your city"
                      />

                      <button
                        type="button"
                        onClick={handleSearch}
                        disabled={loading}
                      >
                        {loading ? "Searching..." : "Find Restaurants"}
                      </button>
                    </div>
                  </section>
                  
                  {/* CUSTOMER AVAILABLE OFFERS */}
                  <section className="customer-offers-section">
                    <div className="section-heading">
                      <div>
                        <span className="welcome-tag">SPECIAL DEALS</span>
                        <h2>Offers for You 🎉</h2>
                        <p>Save more on your favourite food.</p>
                      </div>
                    </div>

                    {offersLoading && (
                      <p className="empty">Loading available offers...</p>
                    )}

                    {offersError && (
                      <p className="error" role="alert">{offersError}</p>
                    )}

                    {!offersLoading && !offersError && customerOffers.length === 0 && (
                      <p className="empty">No offers available right now. Check back soon!</p>
                    )}

                    {!offersLoading && customerOffers.length > 0 && (
                      <div className="customer-offers-grid">
                        {customerOffers.map((offer) => (
                          <article className="customer-offer-card" key={offer.id}>
                            <span className="offer-tag">
                              {offer.offer_category.replace(/_/g, " ")}
                            </span>

                            <h3>{offer.title}</h3>

                            {offer.description && <p>{offer.description}</p>}

                            <div className="offer-discount">
                              {offer.discount_type === "PERCENTAGE"
                                ? `${offer.discount_value}% OFF`
                                : `₹${offer.discount_value} OFF`}
                            </div>

                            <p>
                              Minimum order: ₹{offer.min_order_value}
                            </p>

                            {offer.max_discount !== null && (
                              <p>Maximum discount: ₹{offer.max_discount}</p>
                            )}

                            {offer.restaurant_name && (
                              <p>Restaurant: {offer.restaurant_name}</p>
                            )}

                            {offer.code && (
                              <div className="offer-code">
                                <span>Coupon Code</span>
                                <strong>{offer.code}</strong>
                                <button
                                  type="button"
                                  onClick={() => {
                                    void navigator.clipboard.writeText(offer.code || "");
                                  }}
                                >
                                  Copy
                                </button>
                              </div>
                            )}

                            <small>
                              {offer.target === "FOOD" ? "Food discount" : "Delivery discount"}
                            </small>
                          </article>
                        ))}
                      </div>
                    )}
                  </section>

                  {error && (
                    <p className="error" role="alert">{error}</p>
                  )}

                  <section className="restaurants-section">
                    <div className="section-heading">
                      <div>
                        <h2>Restaurants in {city}</h2>
                        <p>Choose a restaurant and explore its menu.</p>
                      </div>

                      <span className="count">
                        {restaurants.length} Restaurants
                      </span>
                    </div>

                    <div className="restaurant-grid">
                      {restaurants.map((restaurant) => (
                        <article className="restaurant-card" key={restaurant.id}>
                          <div className="restaurant-image-wrapper">
                            {restaurant.image_url ? (
                              <img
                                src={restaurant.image_url}
                                alt={restaurant.name}
                                className="restaurant-image"
                                loading="lazy"
                              />
                            ) : (
                              <div className="restaurant-image-placeholder">
                                🍽️
                              </div>
                            )}

                            <span
                              className={
                                restaurant.is_open
                                  ? "restaurant-status open"
                                  : "restaurant-status closed"
                              }
                            >
                              {restaurant.is_open ? "Open" : "Closed"}
                            </span>
                          </div>

                          <div className="restaurant-card-content">
                            <div className="restaurant-info">
                              <h3>{restaurant.name}</h3>
                              <p>{restaurant.cuisine}</p>
                            </div>

                            <div className="restaurant-details">
                              <span>⭐ {restaurant.rating}</span>
                              <span>📍 {restaurant.city}</span>
                              <span>Price: {restaurant.price_band}</span>
                            </div>

                            <div className="restaurant-footer">
                              <span className="restaurant-delivery-time">
                                🛵 Delivery available
                              </span>

                              <button
                                type="button"
                                onClick={() => handleViewMenu(restaurant)}
                                disabled={menuLoading || !restaurant.is_open}
                              >
                                View Menu →
                              </button>
                            </div>
                          </div>
                        </article>
                      ))}
                    </div>

                    {!loading && restaurants.length === 0 && (
                      <p className="empty">
                        No restaurants found. Try searching for a city.
                      </p>
                    )}
                  </section>
                </>
              ) : (
                /* RESTAURANT MENU */
                <section className="menu-page">
                  <button
                    type="button"
                    className="back-button"
                    onClick={goBack}
                  >
                    ← Back to Restaurants
                  </button>

                  <div className="menu-header">
                    <span className="menu-tag">RESTAURANT MENU</span>

                    <h1>{selectedRestaurant.name}</h1>

                    <p>
                      {selectedRestaurant.cuisine} ·{" "}
                      {selectedRestaurant.city} · ⭐{" "}
                      {selectedRestaurant.rating}
                    </p>

                    <span
                      className={
                        selectedRestaurant.is_open ? "open" : "closed"
                      }
                    >
                      {selectedRestaurant.is_open
                        ? "● Open now"
                        : "● Closed"}
                    </span>
                  </div>

                  <div className="menu-title">
                    <div>
                      <h2>Explore the Menu</h2>
                      <p>Find something delicious for yourself.</p>
                    </div>

                    <span className="count">
                      {dishes.length} Items
                    </span>
                  </div>

                  {error && (
                    <p className="error" role="alert">
                      {error}
                    </p>
                  )}

                  {menuLoading ? (
                    <p className="empty">
                      Loading delicious food...
                    </p>
                  ) : (
                    <div className="dish-grid">
                      {dishes.map((dish) => (
                        <article className="dish-card" key={dish.id}>
                          <div
                            className="dish-image"
                            style={{
                              backgroundImage: `url("${
                                dish.image_url
                                  ? dish.image_url.startsWith("http")
                                    ? dish.image_url
                                    : `${import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"}${dish.image_url}`
                                  : foodPhoto(dish.name)
                              }")`,
                            }}
                          >
                            <span className="dish-photo-tag">
                              {dish.veg_type}
                            </span>
                          </div>

                          <div className="dish-content">
                            <div className="dish-top">
                              <span
                                className={
                                  dish.veg_type.toLowerCase() === "veg"
                                    ? "veg-label"
                                    : "nonveg-label"
                                }
                              >
                                ● {dish.veg_type}
                              </span>

                              <span className="dish-rating">
                                ⭐ {dish.rating}
                              </span>
                            </div>

                            <h3>{dish.name}</h3>

                            <div className="dish-details">
                              <span>
                                🌶️ Spice level: {dish.spice_level}
                              </span>

                              <span>
                                ⏱️ {dish.prep_minutes} min
                              </span>

                              <span>
                                {dish.jain_friendly
                                  ? "🌿 Jain friendly"
                                  : "Jain friendly: No"}
                              </span>
                            </div>

                            <p className="allergens">
                              Allergens:{" "}
                              {dish.allergens?.length
                                ? dish.allergens.join(", ")
                                : "None listed"}
                            </p>

                            <div className="dish-footer">
                              <strong>₹{dish.price}</strong>

                              <button
                                type="button"
                                className="add-cart-button"
                                onClick={() => void handleAddDish(dish)}
                                disabled={
                                  cartBusy || !selectedRestaurant.is_open
                                }
                              >
                                + Add
                              </button>
                            </div>
                          </div>
                        </article>
                      ))}
                    </div>
                  )}

                  {!menuLoading && dishes.length === 0 && !error && (
                    <p className="empty">No dishes available.</p>
                  )}
                </section>
              )}
            </div>

            {/* SHOPPING CART - RIGHT SIDE */}
            <aside className="cart-panel">
              <div className="cart-panel-heading">
                <div>
                  <span className="eyebrow">YOUR ORDER</span>
                  <h2>Shopping cart</h2>
                </div>

                <span className="cart-count">
                  {cart?.items?.reduce(
                    (n, item) => n + item.quantity,
                    0
                  ) || 0}
                </span>
              </div>

              {!cart?.items?.length ? (
                <div className="cart-empty">
                  <span>🛍️</span>
                  <strong>Your cart is empty</strong>
                  <p>Add a dish from any restaurant to get started.</p>
                </div>
              ) : (
                <>
                  <div className="cart-lines">
                    {cart.items.map((item) => (
                      <div className="cart-line" key={item.dish_id}>
                        <div>
                          <strong>{item.dish_name}</strong>
                          {item.is_available === false && (
                            <small className="cart-unavailable-warning">
                              ⚠️ Currently unavailable — please remove this item.
                            </small>
                          )}

                          <small>
                            ₹{item.unit_price} × {item.quantity} = ₹
                            {item.line_total}
                          </small>

                          <div className="cart-quantity-controls">
                            <button
                              type="button"
                              disabled={cartBusy}
                              onClick={() =>
                                item.quantity > 1
                                  ? void handleUpdateCartQuantity(
                                      item.dish_id,
                                      item.quantity - 1
                                    )
                                  : void handleRemoveCartItem(item.dish_id)
                              }
                            >
                              −
                            </button>

                            <span>{item.quantity}</span>

                            <button
                              type="button"
                              disabled={cartBusy || item.quantity >= 50}
                              onClick={() =>
                                void handleUpdateCartQuantity(
                                  item.dish_id,
                                  item.quantity + 1
                                )
                              }
                            >
                              +
                            </button>

                            <button
                              type="button"
                              disabled={cartBusy}
                              onClick={() =>
                                void handleRemoveCartItem(item.dish_id)
                              }
                            >
                              Remove
                            </button>
                          </div>
                        </div>

                        <b>₹{item.line_total}</b>
                      </div>
                    ))}
                  </div>

                  <button
                    type="button"
                    className="remove-all-button"
                    disabled={cartBusy || cart.items.length === 0}
                    onClick={() => void handleClearCart()}
                  >
                    Remove All
                  </button>

                  <div className="cart-total">
                    <span>Subtotal</span>
                    <strong>₹{cart.subtotal}</strong>
                  </div>

                  <button
                    type="button"
                    className="checkout-button"
                    onClick={() => void handlePreviewOrder()}
                    disabled={
                      cartBusy ||
                      cart.items.length === 0 ||
                      cart.items.some((item) => item.is_available === false)
                    }
                  >
                    Review order →
                  </button>
                </>
              )}

              {cartNotice && (
                <p className="cart-notice" role="status">
                  {cartNotice}
                </p>
              )}

              {/* ORDER PREVIEW AND PAYMENT */}
              {orderPreview && (
                <div className="order-preview">
                  <h3>Review Your Order</h3>

                  <div className="preview-items">
                    {orderPreview.items?.map((item: any, index: number) => (
                      <div
                        className="cart-line"
                        key={item.id || item.dish_id || index}
                      >
                        <div>
                          <strong>
                            {item.dish_name || item.name}
                          </strong>

                          <small>Quantity: {item.quantity}</small>
                        </div>

                        <b>
                          ₹
                          {item.line_total ??
                            item.total ??
                            item.unit_price}
                        </b>
                      </div>
                    ))}
                  </div>

                  <div className="cart-total">
                    <span>Subtotal</span>
                    <strong>₹{orderPreview.subtotal}</strong>
                  </div>

                  <div className="cart-total">
                    <span>Delivery fee</span>

                    <strong>
                      ₹
                      {orderPreview.delivery_fee ??
                        orderPreview.delivery_charge ??
                        0}
                    </strong>
                  </div>

                  <div className="cart-total">
                    <span>Peak Fee</span>
                    <strong>
                      ₹{Number(orderPreview.peak_fee || 0).toFixed(2)}
                    </strong>
                  </div>

                  <div className="cart-total">
                    <span>Surge Fee</span>
                    <strong>
                      ₹{Number(orderPreview.surge_fee || 0).toFixed(2)}
                    </strong>
                  </div>
                  {Number(orderPreview.offer_discount || 0) > 0 && (
                    <div className="cart-total offer-discount-row">
                      <span>
                        🎉 {orderPreview.offer_title || "Offer Discount"}
                      </span>

                      <strong>
                        -₹{Number(orderPreview.offer_discount).toFixed(2)}
                      </strong>
                    </div>
                  )}
                  
                  <div className="cart-total preview-grand-total">
                    <span>Total payable</span>

                    <strong>
                      ₹
                      {orderPreview.total ??
                        orderPreview.grand_total ??
                        Number(orderPreview.subtotal || 0) +
                          Number(
                            orderPreview.delivery_fee ??
                              orderPreview.delivery_charge ??
                              0
                          )}
                    </strong>
                  </div>

                  <div className="payment-method-section">
                    <h4>Choose Payment Method</h4>

                    <label className="payment-option">
                      <input
                        type="radio"
                        name="paymentMethod"
                        value="RAZORPAY"
                        checked={paymentMethod === "RAZORPAY"}
                        onChange={() => setPaymentMethod("RAZORPAY")}
                      />

                      <span>
                        <strong>Online Payment</strong>
                        <small>Pay securely using Razorpay</small>
                      </span>
                    </label>

                    <label className="payment-option">
                      <input
                        type="radio"
                        name="paymentMethod"
                        value="COD"
                        checked={paymentMethod === "COD"}
                        onChange={() => setPaymentMethod("COD")}
                      />

                      <span>
                        <strong>Cash on Delivery</strong>
                        <small>Pay when your food arrives</small>
                      </span>
                    </label>
                  </div>

                  <p className="preview-expiry">
                    Please confirm your order before the confirmation expires.
                  </p>

                  <button
                    type="button"
                    className="checkout-button"
                    onClick={() => void handlePlaceOrder()}
                    disabled={
                      cartBusy ||
                      !cart ||
                      !cart.items ||
                      cart.items.length === 0 ||
                      cart.items.some((item) => item.is_available === false)
                    }
                  >
                    {cartBusy ? "Processing..." : "Confirm & Place Order"}
                  </button>

                  <button
                    type="button"
                    className="cancel-preview"
                    onClick={() => setOrderPreview(null)}
                    disabled={cartBusy}
                  >
                    Cancel Order
                  </button>
                </div>
              )}
            </aside>
          </div>
        )}
      </main>
    </div>
  );
}

export default App;