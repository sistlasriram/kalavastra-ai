/**
 * Frontend controller for Role-Based Entry, Phone/Password Auth,
 * Forgot Password via Phone OTP, Dashboard Shell, and Telugu Voice Navigation.
 */
(function () {
  const TOKEN_KEY = "handloom_auth_token";
  const LANG_KEY = "handloom_lang";

  const state = {
    lang: localStorage.getItem(LANG_KEY) || "te",
    view: "entry", // 'entry' | 'auth' | 'dashboard'
    selectedRole: "customer", // 'customer' | 'tailor' | 'weaver'
    authMode: "login", // 'login' | 'register' | 'forgot'
    wsTab: "onboarding",
    marketCategory: "all",
    marketData: null,
    feasibilityData: null,
    cartData: { items: [], subtotal: 0, item_count: 0 },
    wishlistIds: new Set(),
    tailorsList: [],
    activeTailorOrder: null,
    activeInteractPeer: null,
    user: null,
  };

  const ROLE_META = {
    customer: {
      svg: `<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 2L3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4z"></path><line x1="3" y1="6" x2="21" y2="6"></line><path d="M16 10a4 4 0 0 1-8 0"></path></svg>`,
      color: "#0f766e",
      te: "కస్టమర్",
      en: "Customer",
    },
    tailor: {
      svg: `<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="6" cy="6" r="3"></circle><circle cx="6" cy="18" r="3"></circle><line x1="20" y1="4" x2="8.12" y2="15.88"></line><line x1="14.47" y1="14.48" x2="20" y2="20"></line><line x1="8.12" y1="8.12" x2="12" y2="12"></line></svg>`,
      color: "#c2410c",
      te: "టైలర్",
      en: "Tailor",
    },
    weaver: {
      svg: `<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 4v16"></path><path d="M9 4v16"></path><path d="M15 4v16"></path><path d="M20 4v16"></path><path d="M2 8h20"></path><path d="M2 16h20"></path><path d="M6 12h12"></path></svg>`,
      color: "#9f1239",
      te: "చేనేత కళాకారుడు",
      en: "Handloom Weaver",
    },
  };

  const ROLE_DASH_MODULES = {
    customer: [
      {
        icon: "🛍️",
        teTitle: "చేనేత మార్కెట్‌ప్లేస్",
        enTitle: "Handloom Marketplace",
        teDesc: "నేరుగా చేనేత కళాకారుల వద్ద నుండి వస్త్రాలు మరియు చీరలు బ్రౌజ్ చేయండి.",
        enDesc: "Browse authentic sarees, dupattas, and fabrics directly from weavers.",
        statusTe: "Phase 6 లో వస్తుంది",
        statusEn: "Phase 6",
      },
      {
        icon: "🧍",
        teTitle: "AI వర్చువల్ ఫిట్టింగ్ & అవతార్",
        enTitle: "AI Virtual Fitting & Avatar",
        teDesc: "మీ శరీర కొలతలతో 3D అవతార్ తయారు చేసి దుస్తులు ముందే చూసుకోండి.",
        enDesc: "Generate a personalized avatar from measurements and preview garments.",
        statusTe: "Phase 5 లో వస్తుంది",
        statusEn: "Phase 5",
      },
      {
        icon: "✂️",
        teTitle: "కస్టమ్ టైలరింగ్ & ఆల్టరేషన్",
        enTitle: "Custom Tailoring & Orders",
        teDesc: "టైలర్లకు మీ కొలతలు మరియు ప్రత్యేక డిజైన్ సూచనలు పంపండి.",
        enDesc: "Connect with tailors for custom stitching and track your orders.",
        statusTe: "Phase 5-6 లో వస్తుంది",
        statusEn: "Phase 5-6",
      },
    ],
    tailor: [
      {
        icon: "👗",
        teTitle: "ఫ్యాబ్రిక్-టు-గార్మెంట్ మ్యాచింగ్",
        enTitle: "Fabric-to-Garment Matching",
        teDesc: "చేనేత వస్త్రం రకాన్ని బట్టి సరైన దుస్తుల నమూనా & ఆల్టరేషన్ సూచనలు.",
        enDesc: "Match handloom fabrics with suitable garment styles & alterations.",
        statusTe: "Phase 5 లో వస్తుంది",
        statusEn: "Phase 5",
      },
      {
        icon: "📐",
        teTitle: "కటింగ్ ఆప్టిమైజేషన్ & వేస్ట్ తగ్గింపు",
        enTitle: "Cutting Layout Optimizer",
        teDesc: "వస్త్రం వృథాను తగ్గించే ఉత్తమ కటింగ్ లేఅవుట్‌లను పొందండి.",
        enDesc: "Generate optimal 2D cutting layouts and calculate fabric utilization.",
        statusTe: "Phase 5 లో వస్తుంది",
        statusEn: "Phase 5",
      },
      {
        icon: "📋",
        teTitle: "కస్టమర్ కొలతలు & ఆర్డర్లు",
        enTitle: "Measurements & Tailor Orders",
        teDesc: "కస్టమర్ కొలతలు, పోర్ట్‌ఫోలియో మరియు ఆర్డర్ స్థితిని నిర్వహించండి.",
        enDesc: "Manage customer measurements, tailoring instructions, and orders.",
        statusTe: "Phase 6 లో వస్తుంది",
        statusEn: "Phase 6",
      },
    ],
    weaver: [
      {
        icon: "📈",
        teTitle: "మార్కెట్ ఇంటెలిజెన్స్ & డిమాండ్ ఫోర్‌కాస్ట్",
        enTitle: "Market Intelligence & Demand Forecast",
        teDesc: "పండుగలు, ప్రాంతీయ ట్రెండ్‌లు మరియు రాబోయే డిమాండ్ అంచనాలు.",
        enDesc: "View colour/motif trends, regional demand, and seasonal forecasts.",
        statusTe: "Phase 2 లో వస్తుంది",
        statusEn: "Phase 2",
      },
      {
        icon: "⚖️",
        teTitle: "మగ్గం వనరులు & సాధ్యత విశ్లేషణ",
        enTitle: "Weaver Resource & Feasibility Analyzer",
        teDesc: "మీ నూలు, రంగులు, మగ్గం మరియు బడ్జెట్‌కు తగిన ఉత్పత్తుల సూచనలు.",
        enDesc: "Match opportunities against your yarn, dyes, loom type, and budget.",
        statusTe: "Phase 2 లో వస్తుంది",
        statusEn: "Phase 2",
      },
      {
        icon: "🎨",
        teTitle: "AI డిజైన్ & ధర మార్గదర్శనం",
        enTitle: "AI Textile Design & Pricing Guidance",
        teDesc: "మీ ఆలోచనను రంగులు, బార్డర్ మరియు పల్లు డిజైన్‌గా మార్చుకోండి.",
        enDesc: "Generate textile motifs, colour palettes, and pricing guidance.",
        statusTe: "Phase 3 లో వస్తుంది",
        statusEn: "Phase 3",
      },
      {
        icon: "🔊",
        teTitle: "స్మార్ట్ మగ్గం & AR గైడెన్స్",
        enTitle: "Smart Loom Audio & AR Assistance",
        teDesc: "మగ్గం శబ్ద పర్యవేక్షణ మరియు కెమెరా ద్వారా దశలవారీ నేత సహాయం.",
        enDesc: "Acoustic anomaly alerts and camera-based weaving guidance.",
        statusTe: "Phase 4 లో వస్తుంది",
        statusEn: "Phase 4",
      },
    ],
  };

  // DOM helpers
  const $ = (id) => document.getElementById(id);

  function t(key) {
    return (window.HANDLOOM_I18N[state.lang] || {})[key] || key;
  }

  function getMsg(payload) {
    if (!payload) return "";
    return state.lang === "te"
      ? payload.message_te || payload.message_en
      : payload.message_en || payload.message_te;
  }

  const API_BASE = (window.KALAVASTRA_API_BASE || "").replace(/\/+$/, "");

  async function api(path, { method = "GET", body = null } = {}) {
    const token = localStorage.getItem(TOKEN_KEY);
    const headers = { "Content-Type": "application/json" };
    if (token) headers["Authorization"] = `Bearer ${token}`;

    const url = path.startsWith("http") ? path : `${API_BASE}${path}`;
    const res = await fetch(url, {
      method,
      headers,
      body: body ? JSON.stringify(body) : null,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const err = new Error(getMsg(data) || "Request failed");
      err.code = data.code;
      err.payload = data;
      throw err;
    }
    return data;
  }

  function applyTranslations() {
    document.documentElement.lang = state.lang;
    const dict = window.HANDLOOM_I18N[state.lang];
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      if (dict[key]) el.textContent = dict[key];
    });
    if ($("mpSearchInput") && dict.searchPlaceholder) {
      $("mpSearchInput").placeholder = dict.searchPlaceholder;
    }
    if ($("orchGoal") && dict.orchGoalPlaceholder) {
      $("orchGoal").placeholder = dict.orchGoalPlaceholder;
    }
    if ($("voiceCmdInput") && dict.voiceCmdPlaceholder) {
      $("voiceCmdInput").placeholder = dict.voiceCmdPlaceholder;
    }
    if ($("supportInput") && dict.supportInputPlaceholder) {
      $("supportInput").placeholder = dict.supportInputPlaceholder;
    }
    if ($("interactPhoneInput") && dict.interactPhonePlaceholder) {
      $("interactPhoneInput").placeholder = dict.interactPhonePlaceholder;
    }
    if ($("interactMsgInput") && dict.interactMsgPlaceholder) {
      $("interactMsgInput").placeholder = dict.interactMsgPlaceholder;
    }
    $("btnLangTe").classList.toggle("active", state.lang === "te");
    $("btnLangEn").classList.toggle("active", state.lang === "en");
    window.voiceHelper.setLanguage(state.lang);
    updateRoleBanner();
    renderVoiceQuickChips();
    if (state.view === "dashboard" && state.user) {
      renderDashboard();
    }
  }

  function setLanguage(lang) {
    state.lang = lang === "en" ? "en" : "te";
    localStorage.setItem(LANG_KEY, state.lang);
    applyTranslations();

    if (state.user && localStorage.getItem(TOKEN_KEY)) {
      api("/api/profile/language", {
        method: "PATCH",
        body: { language: state.lang },
      }).catch(() => {});
    }

    const confirmText =
      state.lang === "te"
        ? "తెలుగు భాష ఎంచుకోబడింది."
        : "Switched to English language.";
    window.voiceHelper.speak(confirmText, { force: false });
  }

  function showView(viewName) {
    state.view = viewName;
    $("viewEntry").classList.toggle("active", viewName === "entry");
    $("viewAuth").classList.toggle("active", viewName === "auth");
    $("viewDashboard").classList.toggle("active", viewName === "dashboard");
    renderVoiceQuickChips();
  }

  function renderVoiceQuickChips() {
    const container = $("voiceQuickChips");
    if (!container) return;
    const isTe = state.lang === "te";
    let chips = [];

    if (state.view === "entry") {
      chips = isTe
        ? [
            { label: "🎙️ కస్టమర్", cmd: "కస్టమర్" },
            { label: "🎙️ టైలర్", cmd: "టైలర్" },
            { label: "🎙️ చేనేత", cmd: "చేనేత" },
            { label: "🔊 సహాయం", cmd: "సహాయం" },
          ]
        : [
            { label: "🎙️ Customer", cmd: "customer" },
            { label: "🎙️ Tailor", cmd: "tailor" },
            { label: "🎙️ Weaver", cmd: "weaver" },
            { label: "🔊 Help", cmd: "help" },
          ];
    } else if (state.view === "auth") {
      chips = isTe
        ? [
            { label: "🎙️ లాగిన్", cmd: "లాగిన్" },
            { label: "🎙️ రిజిస్టర్", cmd: "రిజిస్టర్" },
            { label: "🎙️ ఓటీపీ", cmd: "ఓటీపీ" },
            { label: "🎙️ వెనక్కి", cmd: "వెనక్కి" },
            { label: "🔊 సహాయం", cmd: "సహాయం" },
          ]
        : [
            { label: "🎙️ Login", cmd: "login" },
            { label: "🎙️ Register", cmd: "register" },
            { label: "🎙️ Forgot OTP", cmd: "otp" },
            { label: "🎙️ Back", cmd: "back" },
            { label: "🔊 Help", cmd: "help" },
          ];
    } else if (state.view === "dashboard" && state.user && state.user.role === "customer") {
      chips = isTe
        ? [
            { label: "🎙️ చేనేత షాప్", cmd: "షాపింగ్" },
            { label: "🎙️ చీరలు", cmd: "చీరలు" },
            { label: "🎙️ టైలరింగ్", cmd: "టైలరింగ్" },
            { label: "🎙️ నా బ్యాగ్", cmd: "బ్యాగ్" },
            { label: "🎙️ విష్‌లిస్ట్", cmd: "విష్‌లిస్ట్" },
            { label: "💬 సపోర్ట్", cmd: "సపోర్ట్" },
            { label: "📱 ఇంటరాక్ట్", cmd: "ఇంటరాక్ట్" },
            { label: "📦 ట్రాకింగ్ & SMS", cmd: "ట్రాకింగ్" },
            { label: "🎙️ ఆర్డర్లు", cmd: "ఆర్డర్లు" },
            { label: "🔊 సహాయం", cmd: "సహాయం" },
          ]
        : [
            { label: "🎙️ Handloom Shop", cmd: "shop" },
            { label: "🎙️ Sarees", cmd: "sarees" },
            { label: "🎙️ Tailoring", cmd: "tailoring" },
            { label: "🎙️ My Bag", cmd: "bag" },
            { label: "🎙️ Wishlist", cmd: "wishlist" },
            { label: "💬 Support", cmd: "support" },
            { label: "📱 Interact", cmd: "interact" },
            { label: "📦 Track & SMS", cmd: "track order" },
            { label: "🎙️ Orders", cmd: "orders" },
            { label: "🔊 Help", cmd: "help" },
          ];
    } else if (state.view === "dashboard" && state.user && state.user.role === "tailor") {
      chips = isTe
        ? [
            { label: "🎙️ కస్టమర్ ఆర్డర్లు", cmd: "కస్టమర్ ఆర్డర్లు" },
            { label: "🎙️ కటింగ్ & టైలరింగ్", cmd: "కటింగ్" },
            { label: "🎙️ 3D వర్చువల్ ఫిట్", cmd: "ఫిట్టింగ్" },
            { label: "📱 ఇంటరాక్ట్", cmd: "ఇంటరాక్ట్" },
            { label: "🎙️ నా ప్రొఫైల్", cmd: "ప్రొఫైల్" },
            { label: "🔊 సహాయం", cmd: "సహాయం" },
          ]
        : [
            { label: "🎙️ Customer Orders", cmd: "customer orders" },
            { label: "🎙️ Tailoring & Cutting", cmd: "cutting" },
            { label: "🎙️ 3D Virtual Fit", cmd: "fitting" },
            { label: "📱 Interact", cmd: "interact" },
            { label: "🎙️ Profile", cmd: "profile" },
            { label: "🔊 Help", cmd: "help" },
          ];
    } else if (state.view === "dashboard" && state.user && state.user.role === "weaver") {
      chips = isTe
        ? [
            { label: "🎙️ మార్కెట్ & డిమాండ్", cmd: "మార్కెట్" },
            { label: "🎙️ వనరుల సాధ్యత", cmd: "సాధ్యత" },
            { label: "🎙️ AI డిజైన్ & ధర", cmd: "డిజైన్" },
            { label: "🎙️ స్మార్ట్ మగ్గం", cmd: "మగ్గం" },
            { label: "🤖 AI ఆర్కెస్ట్రేటర్", cmd: "ఆర్కెస్ట్రేటర్" },
            { label: "🎙️ మార్కెట్‌ప్లేస్", cmd: "షాప్" },
            { label: "🎙️ ఆర్డర్లు", cmd: "ఆర్డర్లు" },
            { label: "🔊 సహాయం", cmd: "సహాయం" },
          ]
        : [
            { label: "🎙️ Market & Demand", cmd: "market" },
            { label: "🎙️ Feasibility", cmd: "feasibility" },
            { label: "🎙️ AI Design & Pricing", cmd: "design" },
            { label: "🎙️ Smart Loom", cmd: "loom" },
            { label: "🤖 AI Orchestrator", cmd: "orchestrator" },
            { label: "🎙️ Marketplace", cmd: "shop" },
            { label: "🎙️ Orders", cmd: "orders" },
            { label: "🔊 Help", cmd: "help" },
          ];
    } else {
      chips = isTe
        ? [{ label: "🔊 సహాయం", cmd: "సహాయం" }]
        : [{ label: "🔊 Help", cmd: "help" }];
    }

    container.innerHTML = "";
    chips.forEach((c) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "voice-chip";
      btn.textContent = c.label;
      btn.addEventListener("click", () => handleVoiceCommand(c.cmd));
      container.appendChild(btn);
    });
  }

  function hideAlert() {
    $("authAlert").classList.add("hidden");
    $("btnSwitchToRegisterFromAlert").classList.add("hidden");
  }

  function showAlert(message, type = "error", { showRegisterCta = false } = {}) {
    const alertBox = $("authAlert");
    alertBox.className = `alert ${type}`;
    $("authAlertText").textContent = message;
    $("btnSwitchToRegisterFromAlert").classList.toggle(
      "hidden",
      !showRegisterCta
    );
    alertBox.classList.remove("hidden");
  }

  function showSmsToast(phone, messageOrOtp) {
    const container = $("smsToastContainer");
    const toast = document.createElement("div");
    toast.className = "sms-toast";
    const text = String(messageOrOtp || "");
    const isPlainOtp = /^\d{6}$/.test(text.trim());
    const digits = String(phone || "").replace(/\D/g, "");
    const displayPhone = digits.length >= 10 ? `+91-XXXXXX${digits.slice(-4)}` : `+91-${phone}`;
    if (isPlainOtp) {
      toast.innerHTML =
        state.lang === "te"
          ? `<div>📩 <strong>SMS సందేశం (${displayPhone})</strong></div><div>మీ Handloom AI OTP: <strong>${text}</strong> (5 నిమిషాలు చెల్లుతుంది)</div>`
          : `<div>📩 <strong>SMS Alert (${displayPhone})</strong></div><div>Your Handloom AI OTP is: <strong>${text}</strong> (valid 5 mins)</div>`;
    } else {
      toast.innerHTML =
        state.lang === "te"
          ? `<div>📩 <strong>ఆర్డర్ SMS పంపబడింది (${displayPhone})</strong></div><div style="font-size:0.84rem;margin-top:4px;">${text}</div>`
          : `<div>📩 <strong>Order SMS Dispatched (${displayPhone})</strong></div><div style="font-size:0.84rem;margin-top:4px;">${text}</div>`;
    }
    container.appendChild(toast);
    setTimeout(() => toast.remove(), 25000);
  }

  function updateRoleBanner() {
    const meta = ROLE_META[state.selectedRole] || ROLE_META.customer;
    $("authRoleIcon").innerHTML = meta.svg;
    $("authRoleIcon").style.color = meta.color;
    $("authRoleHeading").textContent = meta[state.lang];
  }

  function setAuthMode(mode) {
    state.authMode = mode;
    hideAlert();
    $("tabLogin").classList.toggle("active", mode === "login");
    $("tabRegister").classList.toggle("active", mode === "register");
    $("tabForgot").classList.toggle("active", mode === "forgot");

    $("formLogin").classList.toggle("hidden", mode !== "login");
    $("formRegister").classList.toggle("hidden", mode !== "register");
    $("formForgot").classList.toggle("hidden", mode !== "forgot");

    // Reset OTP step 2 visibility when switching into forgot tab cleanly
    if (mode === "forgot" && !$("forgotOtp").value) {
      $("otpVerifySection").classList.add("hidden");
      $("otpStep1Pill").classList.add("active");
      $("otpStep2Pill").classList.remove("active");
    }

    if (state.view === "auth") {
      window.voiceHelper.speak(t(`speakAuth_${mode}`), { force: false });
    }
  }

  function openRolePortal(role, mode = "login") {
    state.selectedRole = role;
    updateRoleBanner();
    showView("auth");
    setAuthMode(mode);
    const roleLabel = ROLE_META[role][state.lang];
    const intro =
      state.lang === "te"
        ? `${roleLabel} పోర్టల్ తెరవబడింది. ${t(`speakAuth_${mode}`)}`
        : `${roleLabel} portal opened. ${t(`speakAuth_${mode}`)}`;
    window.voiceHelper.speak(intro, { force: false });
  }

  function renderDashboard() {
    const user = state.user;
    if (!user) return;
    const meta = ROLE_META[user.role] || ROLE_META.customer;

    $("dashAvatar").innerHTML = meta.svg;
    $("dashAvatar").style.color = meta.color;
    $("dashRoleChip").textContent = meta[state.lang];
    $("dashGreeting").textContent =
      state.lang === "te"
        ? `నమస్కారం, ${user.name}!`
        : `Welcome, ${user.name}!`;
    $("dashPhone").textContent = user.phone;

    const location = user.profile && user.profile.location;
    $("dashLocationWrap").classList.toggle("hidden", !location);
    if (location) $("dashLocation").textContent = location;

    const role = user.role;
    const isCustomer = role === "customer";
    const isWeaver = role === "weaver";
    const isTailor = role === "tailor";

    // Role-tailored tab visibility:
    // - Weaver: Profile, Market & Forecast, Feasibility, AI Design & Pricing, Smart Loom, AI Orchestrator (Gemini), Marketplace, Orders (NO Tailor/Cutting, NO Virtual Fitting)
    // - Tailor: Customer Orders, Tailoring & Cutting, Virtual Fitting, Interact, Profile, Orders (NO AI Orchestrator)
    // - Customer: Handloom Shop, Tailoring & Fit Studio (with embedded Virtual Fit), Interact, Support, My Bag, Wishlist, Orders, Profile
    $("wsTabFeasibility").classList.toggle("hidden", !isWeaver);
    $("wsTabLoom").classList.toggle("hidden", !isWeaver);
    $("wsTabTailorOrders").classList.toggle("hidden", !isTailor);
    $("wsTabMarket").classList.toggle("hidden", !isWeaver);
    $("wsTabDesign").classList.toggle("hidden", !isWeaver);
    $("wsTabTailor").classList.toggle("hidden", !isTailor);
    $("wsTabFitting").classList.toggle("hidden", !isTailor);
    $("wsTabOrchestrator").classList.toggle("hidden", !isWeaver);
    $("wsTabMarketplace").classList.toggle("hidden", isTailor);
    if ($("wsTabMarketplace")) {
      $("wsTabMarketplace").textContent = isWeaver ? t("wsTabWeaverProducts") : t("wsTabMarketplace");
    }
    $("wsTabCustomerTailoring").classList.toggle("hidden", !isCustomer);
    $("wsTabCart").classList.toggle("hidden", !isCustomer);
    $("wsTabWishlist").classList.toggle("hidden", !isCustomer);
    if ($("wsTabCustomerSupport")) $("wsTabCustomerSupport").classList.toggle("hidden", !isCustomer);
    if ($("wsTabInteract")) $("wsTabInteract").classList.toggle("hidden", !(isCustomer || isTailor));
    if ($("wsTabTracking")) $("wsTabTracking").classList.toggle("hidden", !isCustomer);
    if (isCustomer) syncCustomerSmsBadges();
    $("btnCustomerQuickCart").classList.toggle("hidden", !isCustomer);
    if ($("btnHeroTailoring")) $("btnHeroTailoring").classList.toggle("hidden", !isCustomer);
    $("shopHeroBanner").classList.toggle("hidden", !isCustomer);
    if ($("weaverCatalogBanner")) $("weaverCatalogBanner").classList.toggle("hidden", !isWeaver);
    if ($("artisansSection")) $("artisansSection").classList.toggle("hidden", isWeaver);
    $("btnToggleNewProduct").classList.toggle("hidden", !isWeaver);

    $("formWeaverOnboarding").classList.toggle("hidden", !isWeaver);
    $("formTailorOnboarding").classList.toggle("hidden", !isTailor);
    $("formCustomerOnboarding").classList.toggle("hidden", !isCustomer);

    populateOnboardingForm(user);
    if ((state.wsTab === "feasibility" || state.wsTab === "loom" || state.wsTab === "market" || state.wsTab === "design" || state.wsTab === "orchestrator") && !isWeaver) {
      setWorkspaceTab(isCustomer ? "marketplace" : isTailor ? "tailor_orders" : "onboarding");
    } else if ((state.wsTab === "cart" || state.wsTab === "wishlist" || state.wsTab === "customer_tailoring" || state.wsTab === "customer_support" || state.wsTab === "tracking") && !isCustomer) {
      setWorkspaceTab(isTailor ? "tailor_orders" : "onboarding");
    } else if ((state.wsTab === "tailor_orders" || state.wsTab === "tailor" || state.wsTab === "fitting") && !isTailor) {
      setWorkspaceTab(isCustomer ? "marketplace" : "onboarding");
    } else if (state.wsTab === "interact" && !(isCustomer || isTailor)) {
      setWorkspaceTab("onboarding");
    } else {
      setWorkspaceTab(state.wsTab);
    }

    refreshNotificationBadge();
    if (isCustomer) refreshCustomerBadges();
    if (isCustomer || isTailor) refreshInteractBadge();
    if (isTailor) loadTailorOrdersQueue();
    if (state.marketData) renderMarketIntelligence();
    if (state.feasibilityData && isWeaver) renderFeasibilityResults();
  }

  function showDashAlert(message, type = "success") {
    const box = $("dashAlert");
    box.className = `alert ${type}`;
    $("dashAlertText").textContent = message;
    box.classList.remove("hidden");
  }

  function hideDashAlert() {
    $("dashAlert").classList.add("hidden");
  }

  function syncChipsForInput(inputId) {
    const inputEl = $(inputId);
    const picker = document.querySelector(`.chip-picker[data-target="${inputId}"]`);
    if (!inputEl || !picker) return;
    const selected = inputEl.value
      .split(",")
      .map((s) => s.trim().toLowerCase())
      .filter(Boolean);
    picker.querySelectorAll(".pick-chip").forEach((chip) => {
      const val = chip.getAttribute("data-val").toLowerCase();
      chip.classList.toggle("selected", selected.includes(val));
    });
  }

  function populateOnboardingForm(user) {
    const p = user.profile || {};
    if (user.role === "weaver") {
      if (p.loom_type) $("wvLoomType").value = p.loom_type;
      $("wvLocation").value = p.location || "";
      $("wvMaterials").value = p.materials || "";
      $("wvColours").value = p.colours_available || "";
      $("wvSkills").value = p.skills || "";
      $("wvBudget").value = p.budget ? String(p.budget) : "";
      $("wvCapacity").value = p.production_capacity ? String(p.production_capacity) : "";
      syncChipsForInput("wvMaterials");
      syncChipsForInput("wvColours");
      syncChipsForInput("wvSkills");
    } else if (user.role === "tailor") {
      $("tlServices").value = p.services || "";
      $("tlExperience").value = p.experience_years ? String(p.experience_years) : "";
      $("tlLocation").value = p.location || "";
      $("tlPortfolio").value = p.portfolio_url || "";
      syncChipsForInput("tlServices");
    } else if (user.role === "customer") {
      $("cuPreferences").value = p.preferences || "";
      syncChipsForInput("cuPreferences");
      try {
        const m = typeof p.measurements === "string" ? JSON.parse(p.measurements || "{}") : p.measurements || {};
        $("cuHeight").value = m.height_cm || "";
        if (m.fit_style) $("cuFit").value = m.fit_style;
      } catch (_err) {}
    }
  }

  function setWorkspaceTab(tabName, { announce = false } = {}) {
    state.wsTab = tabName;
    hideDashAlert();
    document.querySelectorAll(".ws-tab").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-ws-tab") === tabName);
    });
    const panels = {
      onboarding: "wsPanelOnboarding",
      market: "wsPanelMarket",
      feasibility: "wsPanelFeasibility",
      design: "wsPanelDesign",
      loom: "wsPanelLoom",
      tailor_orders: "wsPanelTailorOrders",
      tailor: "wsPanelTailor",
      fitting: "wsPanelFitting",
      orchestrator: "wsPanelOrchestrator",
      marketplace: "wsPanelMarketplace",
      customer_tailoring: "wsPanelCustomerTailoring",
      cart: "wsPanelCart",
      wishlist: "wsPanelWishlist",
      customer_support: "wsPanelCustomerSupport",
      interact: "wsPanelInteract",
      tracking: "wsPanelTracking",
      orders: "wsPanelOrders",
    };
    Object.entries(panels).forEach(([key, elId]) => {
      const el = $(elId);
      if (el) el.classList.toggle("hidden", key !== tabName);
    });

    if (tabName === "market") loadMarketIntelligence();
    if (tabName === "design") loadDesignGallery();
    if (tabName === "loom") loadLoomHistory();
    if (tabName === "orchestrator") loadOrchestratorStatus();
    if (tabName === "tailor_orders") loadTailorOrdersQueue();
    if (tabName === "fitting") initOrRefreshVirtualFit3D();
    if (tabName === "marketplace") loadMarketplace();
    if (tabName === "customer_tailoring") loadCustomerTailoringStudio();
    if (tabName === "cart") loadCart();
    if (tabName === "wishlist") loadWishlist();
    if (tabName === "customer_support") loadCustomerSupportChat();
    if (tabName === "interact") loadInteractContacts();
    if (tabName === "tracking") loadTrackingCenter();
    if (tabName === "orders") loadOrdersAndNotifications();

    if (announce && state.view === "dashboard" && state.user) {
      const guideText = _getContextualTabGuide(tabName);
      if (guideText) {
        window.voiceHelper.speak(guideText, { force: false });
      }
    }
  }

  function buildForecastSvg(actualHistory, forecast) {
    const allVals = [
      ...actualHistory.map((p) => p.actual_units),
      ...forecast.map((p) => p.predicted_units),
    ];
    const minVal = Math.max(0, Math.min(...allVals) * 0.8);
    const maxVal = Math.max(...allVals) * 1.12 || 100;
    const totalPts = actualHistory.length + forecast.length;
    const w = 320;
    const h = 110;
    const padX = 16;
    const padY = 14;

    const getX = (idx) => padX + (idx / Math.max(totalPts - 1, 1)) * (w - padX * 2);
    const getY = (val) => h - padY - ((val - minVal) / Math.max(maxVal - minVal, 1)) * (h - padY * 2);

    const actualCoords = actualHistory.map((pt, i) => [getX(i), getY(pt.actual_units)]);
    const lastActual = actualCoords[actualCoords.length - 1];
    const predCoords = forecast.map((pt, i) => [
      getX(actualHistory.length + i),
      getY(pt.predicted_units),
    ]);

    const actualPath = actualCoords
      .map((c, idx) => `${idx === 0 ? "M" : "L"}${c[0].toFixed(1)},${c[1].toFixed(1)}`)
      .join(" ");
    const predPath = [lastActual, ...predCoords]
      .map((c, idx) => `${idx === 0 ? "M" : "L"}${c[0].toFixed(1)},${c[1].toFixed(1)}`)
      .join(" ");

    const splitX = lastActual[0].toFixed(1);
    const dots = predCoords
      .map(
        (c) =>
          `<circle cx="${c[0].toFixed(1)}" cy="${c[1].toFixed(1)}" r="3.4" fill="#d97706" stroke="#fff" stroke-width="1.2" />`
      )
      .join("");

    return `
      <svg viewBox="0 0 ${w} ${h}" aria-label="Demand history and forecast chart">
        <line x1="${splitX}" y1="6" x2="${splitX}" y2="${h - 6}" stroke="#cbd5e1" stroke-dasharray="3 3" />
        <path d="${actualPath}" fill="none" stroke="#0f766e" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" />
        <path d="${predPath}" fill="none" stroke="#d97706" stroke-width="2.6" stroke-dasharray="5 4" stroke-linecap="round" stroke-linejoin="round" />
        ${dots}
        <text x="${padX}" y="${h - 2}" font-size="9" fill="#64748b">Jan</text>
        <text x="${splitX}" y="${h - 2}" font-size="9" fill="#0f766e" text-anchor="middle">Dec</text>
        <text x="${w - padX}" y="${h - 2}" font-size="9" fill="#b45309" text-anchor="end">Mar (Pred)</text>
      </svg>
    `;
  }

  async function loadMarketIntelligence() {
    try {
      const q = state.marketCategory && state.marketCategory !== "all"
        ? `?category=${encodeURIComponent(state.marketCategory)}`
        : "";
      state.marketData = await api(`/api/market/intelligence${q}`);
      renderMarketIntelligence();
    } catch (err) {
      showDashAlert(err.message, "error");
    }
  }

  function renderMarketIntelligence() {
    const data = state.marketData;
    if (!data) return;

    const topCol = data.top_colours && data.top_colours[0] ? data.top_colours[0].colour : "—";
    const topReg = data.top_regions && data.top_regions[0] ? data.top_regions[0].region : "—";
    const topOpp = data.opportunities && data.opportunities[0] ? data.opportunities[0] : null;

    $("marketSummaryRow").innerHTML = `
      <div class="summary-kpi-card">
        <div class="summary-kpi-label">${state.lang === "te" ? "అగ్ర ట్రెండింగ్ రంగు" : "Top Trending Colour"}</div>
        <div class="summary-kpi-val">${topCol}</div>
        <div class="summary-kpi-sub">${state.lang === "te" ? "వినియోగదారుల డిమాండ్ ఆధారితం" : "Consumer demand signal"}</div>
      </div>
      <div class="summary-kpi-card">
        <div class="summary-kpi-label">${state.lang === "te" ? "కీలక ప్రాంతీయ మార్కెట్" : "Leading Regional Hub"}</div>
        <div class="summary-kpi-val">${topReg}</div>
        <div class="summary-kpi-sub">${state.lang === "te" ? "అత్యధిక ఆర్డర్ అంచనా" : "Highest projected orders"}</div>
      </div>
      <div class="summary-kpi-card">
        <div class="summary-kpi-label">${state.lang === "te" ? "వేగంగా పెరుగుతున్న ఉత్పత్తి" : "Fastest Emerging Opportunity"}</div>
        <div class="summary-kpi-val">${topOpp ? (state.lang === "te" ? topOpp.name_te : topOpp.name) : "—"}</div>
        <div class="summary-kpi-sub">${topOpp ? `+${topOpp.growth_pct}% (${topOpp.confidence_pct}% conf)` : ""}</div>
      </div>
    `;

    const grid = $("marketGrid");
    grid.innerHTML = "";
    data.opportunities.forEach((opp) => {
      const card = document.createElement("article");
      card.className = "market-card";
      const title = state.lang === "te" ? opp.name_te : opp.name;
      const desc = state.lang === "te" ? opp.description_te : opp.description;
      const trendLabel = state.lang === "te" ? opp.emerging_label_te : opp.emerging_label;
      const growthSign = opp.growth_pct >= 0 ? "+" : "";

      card.innerHTML = `
        <div class="market-card-top">
          <div>
            <span class="market-cat-tag">${opp.category} • ${opp.material}</span>
            <h3>${title}</h3>
          </div>
          <span class="growth-pill">${growthSign}${opp.growth_pct}% • ${trendLabel}</span>
        </div>
        <div class="market-meta-line">
          🎨 ${opp.recommended_colours} &nbsp;|&nbsp; 🗓️ ${opp.season}
        </div>
        <div class="forecast-svg-box">
          ${buildForecastSvg(opp.actual_history, opp.forecast)}
        </div>
        <div class="forecast-stats-bar">
          <div>
            <span class="fstat-label">${state.lang === "te" ? "అంచనా డిమాండ్ (Q1)" : "Q1 Forecast"}</span>
            <span class="fstat-val">${opp.next_quarter_demand} ${state.lang === "te" ? "యూనిట్లు" : "units"}</span>
          </div>
          <div>
            <span class="fstat-label">${state.lang === "te" ? "నమ్మకం (Conf.)" : "Confidence"}</span>
            <span class="fstat-val">${opp.confidence_pct}%</span>
          </div>
          <div>
            <span class="fstat-label">${state.lang === "te" ? "సగటు ధర" : "Avg Price"}</span>
            <span class="fstat-val">₹${Number(opp.avg_market_price).toLocaleString("en-IN")}</span>
          </div>
        </div>
        <div class="market-meta-line">${desc}</div>
      `;
      grid.appendChild(card);
    });
  }

  async function runFeasibilityAnalysis() {
    hideDashAlert();
    try {
      state.feasibilityData = await api("/api/weaver/feasibility", { method: "POST", body: {} });
      renderFeasibilityResults();
      const summaryMsg =
        state.lang === "te"
          ? `విశ్లేషణ పూర్తయింది! మీ వనరులకు ${state.feasibilityData.feasible_count} ఉత్పత్తులు అనుకూలంగా ఉన్నాయి.`
          : `Analysis complete! ${state.feasibilityData.feasible_count} opportunities are feasible for your resources.`;
      showDashAlert(summaryMsg, "success");
      window.voiceHelper.speak(summaryMsg, { force: false });
    } catch (err) {
      showDashAlert(err.message, "error");
      window.voiceHelper.speak(err.message, { force: true });
    }
  }

  function renderFeasibilityResults() {
    const data = state.feasibilityData;
    const grid = $("feasibilityResultsGrid");
    if (!data || !grid) return;

    grid.innerHTML = "";
    data.results.forEach((item) => {
      const statusCls =
        item.feasibility_status === "Feasible"
          ? "status-feasible"
          : item.feasibility_status === "Partially Feasible"
          ? "status-partial"
          : "status-not";
      const badgeCls =
        item.feasibility_status === "Feasible"
          ? "feasible"
          : item.feasibility_status === "Partially Feasible"
          ? "partial"
          : "not";

      const title = state.lang === "te" ? item.name_te : item.name;
      const notes = state.lang === "te" ? item.notes_te : item.notes_en;
      const statusText =
        state.lang === "te"
          ? item.feasibility_status === "Feasible"
            ? "అనుకూలం (Feasible)"
            : item.feasibility_status === "Partially Feasible"
            ? "పాక్షికం (Partial)"
            : "అనుకూలం కాదు"
          : item.feasibility_status;

      const matchedHtml = item.matched_factors
        .map((m) => `<span class="factor-tag-ok">✓ ${m}</span>`)
        .join("");
      const missingHtml = item.missing_factors
        .map((m) => `<span class="factor-tag-miss">✕ ${m}</span>`)
        .join("");

      const altHtml =
        item.alternative_name || item.alternative_name_te
          ? `<div class="alt-tip">💡 ${
              state.lang === "te"
                ? `ప్రత్యామ్నాయ సూచన: ${item.alternative_name_te}`
                : `Suggested Alternative: ${item.alternative_name}`
            }</div>`
          : "";

      const card = document.createElement("article");
      card.className = `feasibility-card ${statusCls}`;
      card.innerHTML = `
        <div class="feasibility-head">
          <div>
            <span class="market-cat-tag">${item.category} • ${item.required_loom}</span>
            <h3>${title}</h3>
          </div>
          <span class="feas-badge ${badgeCls}">${statusText} (${item.score}%)</span>
        </div>
        <div class="score-bar-track">
          <div class="score-bar-fill" style="width:${item.score}%"></div>
        </div>
        <div class="market-meta-line">${notes}</div>
        <div class="factor-tags">${matchedHtml}${missingHtml}</div>
        ${altHtml}
      `;
      grid.appendChild(card);
    });
  }

  function enterDashboard(user) {
    state.user = user;
    if (user.language && user.language !== state.lang) {
      state.lang = user.language;
      localStorage.setItem(LANG_KEY, state.lang);
      applyTranslations();
    }
    state.wsTab =
      user.role === "customer"
        ? "marketplace"
        : user.role === "tailor"
        ? "tailor_orders"
        : "onboarding";
    renderDashboard();
    showView("dashboard");

    const greet =
      user.role === "customer"
        ? state.lang === "te"
          ? `స్వాగతం ${user.name}! చేనేత షాపింగ్ స్టోర్‌లో మీకు నచ్చిన చీరలు మరియు వస్త్రాలను ఎంచుకోండి.`
          : `Welcome ${user.name}! Browse authentic handloom sarees and fabrics in our store.`
        : state.lang === "te"
        ? `స్వాగతం ${user.name}! మీరు ${ROLE_META[user.role].te} డ్యాష్‌బోర్డ్‌లో ఉన్నారు.`
        : `Welcome ${user.name}! You are now in the ${ROLE_META[user.role].en} dashboard.`;
    window.voiceHelper.speak(greet, { force: false });
  }

  function highlightVoiceTarget(el) {
    if (!el) return;
    el.classList.add("voice-action-highlight");
    setTimeout(() => el.classList.remove("voice-action-highlight"), 1400);
  }

  const voiceHistory = [];
  let userToggledHandsFree = false;

  // Handle realistic voice commands using Gemini AI NLU (/api/voice/assist) with instant local fallback
  async function handleVoiceCommand(transcript, altCandidates = [], audioPayload = null) {
    const normalize = (s) => (s || "").replace(/[\u200c\u200d]/g, "").trim();
    const raw = normalize(transcript);
    if (!raw && !(audioPayload && audioPayload.audio_base64)) return;
    const pool = [raw, ...(altCandidates || []).map(normalize)].filter(Boolean);
    const text = pool.join(" | ").toLowerCase();
    const isTe = state.lang === "te";
    const hasAny = (...needles) => needles.some((n) => text.includes(n));

    // Ultra-fast instant voice controls
    if (hasAny("unmute", "turn on voice", "అన్‌మ్యూట్", "అన్ మ్యూట్", "వాయిస్ ఆన్")) {
      window.voiceHelper.setMuted(false);
      window.voiceHelper.speak(
        isTe ? "వాయిస్ సహాయకుడు ఆన్ చేయబడింది." : "Voice assistant unmuted and ready.",
        { force: true }
      );
      return;
    }
    if (hasAny("mute", "silence", "మ్యూట్")) {
      window.voiceHelper.setMuted(true);
      window.voiceHelper.updateUI(
        "voiceMutedTag",
        isTe ? "వాయిస్ మ్యూట్ చేయబడింది." : "Voice assistant muted."
      );
      return;
    }
    if (hasAny("stop", "ఆపు", "ఆపండి")) {
      window.voiceHelper.stopSpeaking();
      window.voiceHelper.updateUI("voiceReady", isTe ? "వాయిస్ నిలిపివేయబడింది." : "Voice stopped.");
      return;
    }
    if (hasAny("english", "ఇంగ్లీష్", "ఆంగ్లం")) {
      setLanguage("en");
      window.voiceHelper.speak("Switched application and voice helper to English.", { force: true });
      return;
    }
    if (hasAny("telugu", "తెలుగు")) {
      setLanguage("te");
      window.voiceHelper.speak("యాప్ మరియు వాయిస్ సహాయకుడు తెలుగులోకి మార్చబడ్డాయి.", { force: true });
      return;
    }
    if (hasAny("help", "guide", "what can i do", "సహాయం", "హెల్ప్", "వివరాలు", "గైడ్")) {
      speakCurrentPageGuide();
      return;
    }

    // Direct Auth form dictation (digits, name, location)
    if (state.view === "auth" && state.authMode === "register") {
      const nameMatch = raw.match(/(?:my name is|name is|నా పేరు)\s+(.+)/i);
      if (nameMatch && nameMatch[1]) {
        $("regName").value = nameMatch[1].trim();
        window.voiceHelper.speak(
          isTe ? `పేరు ${$("regName").value} నమోదు చేయబడింది.` : `Entered name ${$("regName").value}.`,
          { force: true }
        );
        return;
      }
      const locMatch = raw.match(/(?:location|village|city|మా ఊరు|నగరం)\s+(.+)/i);
      if (locMatch && locMatch[1]) {
        $("regLocation").value = locMatch[1].trim();
        window.voiceHelper.speak(
          isTe ? `ఊరు ${$("regLocation").value} నమోదు చేయబడింది.` : `Entered location ${$("regLocation").value}.`,
          { force: true }
        );
        return;
      }
    }
    const spokenDigits = window.voiceHelper.extractDigits(raw);
    if (spokenDigits.length >= 6 && state.view === "auth") {
      if (state.authMode === "login") $("loginPhone").value = spokenDigits.slice(-10);
      if (state.authMode === "register") $("regPhone").value = spokenDigits.slice(-10);
      if (state.authMode === "forgot") {
        if ($("otpVerifySection").classList.contains("hidden")) $("forgotPhone").value = spokenDigits.slice(-10);
        else if (spokenDigits.length === 6) $("forgotOtp").value = spokenDigits;
      }
      window.voiceHelper.speak(
        isTe ? `నంబర్ ${spokenDigits} నమోదు చేయబడింది.` : `Entered number ${spokenDigits}.`,
        { force: true }
      );
      return;
    }
    if (state.view === "auth") {
      if (hasAny("send otp", "get otp", "ఓటీపీ పంప")) {
        setAuthMode("forgot");
        if ($("btnSendOtp")) $("btnSendOtp").click();
        return;
      }
      if (hasAny("submit", "login now", "sign in now", "లాగిన్ చేయండి")) {
        const activeForm =
          state.authMode === "register"
            ? $("formRegister")
            : state.authMode === "forgot"
            ? $("formForgot")
            : $("formLogin");
        if (activeForm) activeForm.requestSubmit();
        return;
      }
    }

    // Route through Backend Google Gemini NLU & Live SQL Assistant (/api/voice/assist)
    if (audioPayload && audioPayload.audio_base64) {
      window.voiceHelper.updateUI(
        "voiceListeningTag",
        isTe ? "Google Gemini ఆడియోను విశ్లేషిస్తోంది..." : "Google Gemini processing voice..."
      );
    }
    try {
      const aiRes = await api("/api/voice/assist", {
        method: "POST",
        body: {
          transcript: raw,
          alternatives: altCandidates,
          audio_base64: audioPayload ? audioPayload.audio_base64 : "",
          audio_mime: audioPayload ? audioPayload.audio_mime : "",
          language: state.lang,
          current_view: state.view,
          current_tab: state.wsTab,
          history: voiceHistory.slice(-6),
        },
      });

      const badge = $("voiceEngineBadge");
      if (badge) {
        badge.textContent = aiRes.gemini_configured ? "Gemini AI (te/en)" : "Local AI NLU";
      }
      const userUtterance = aiRes.transcript || raw;
      if (userUtterance) {
        voiceHistory.push({ role: "user", text: userUtterance });
      }
      if (aiRes.spoken_reply) {
        voiceHistory.push({ role: "assistant", text: aiRes.spoken_reply });
      }
      if (voiceHistory.length > 12) {
        voiceHistory.splice(0, voiceHistory.length - 12);
      }
      if (aiRes.transcript && !raw) {
        window.voiceHelper.updateUI("voiceReady", `"${aiRes.transcript}"`);
      }

      const action = aiRes.action || "answer";
      const target = aiRes.target || "";

      if (action === "voice_control") {
        if (target === "logout" && $("btnLogout")) $("btnLogout").click();
        else if (target === "mute") window.voiceHelper.setMuted(true);
        else if (target === "unmute") window.voiceHelper.setMuted(false);
        else if (target === "hands_free_on") window.voiceHelper.setHandsFree(true);
        else if (target === "hands_free_off") {
          window.voiceHelper.setHandsFree(false);
          window.voiceHelper.stopListening();
        } else if (target === "stop") {
          window.voiceHelper.stopSpeaking();
          window.voiceHelper.stopListening();
        } else if (target === "te" || target === "en") setLanguage(target);
      } else if (action === "ui_action") {
        if (target === "scroll_down") window.scrollBy({ top: 420, behavior: "smooth" });
        else if (target === "scroll_up") window.scrollBy({ top: -420, behavior: "smooth" });
        else if (target === "scroll_top") window.scrollTo({ top: 0, behavior: "smooth" });
        else if (target === "go_back") {
          if (state.view === "auth") showView("entry");
          else if (state.view === "dashboard" && $("btnLogout")) showView("entry");
        } else if (target === "open_order_track" && $("btnHeaderOrderTrack")) {
          $("btnHeaderOrderTrack").click();
        } else if (target === "save_profile") {
          setWorkspaceTab("onboarding");
          setTimeout(() => {
            const form =
              state.user?.role === "weaver"
                ? $("formWeaverOnboarding")
                : state.user?.role === "tailor"
                ? $("formTailorOnboarding")
                : $("formCustomerOnboarding");
            if (form) {
              highlightVoiceTarget(form);
              form.requestSubmit();
            }
          }, 250);
        }
      } else if (action === "role_portal" && state.view !== "dashboard") {
        if (target === "customer" || target === "tailor" || target === "weaver") {
          openRolePortal(target, "login");
        } else if (target === "register" || target === "login" || target === "forgot") {
          if (state.view === "entry") openRolePortal(state.selectedRole, target);
          else setAuthMode(target);
        } else if (target === "entry") {
          showView("entry");
        }
      } else if (state.view === "dashboard" && state.user) {
        if (action === "navigate" && target) {
          setWorkspaceTab(target);
          highlightVoiceTarget(document.querySelector(`.ws-tab[data-ws-tab="${target}"]`));
        } else if (action === "search" && aiRes.search_query) {
          $("mpSearchInput").value = aiRes.search_query;
          setWorkspaceTab("marketplace");
          highlightVoiceTarget($("mpSearchInput"));
        } else if (action === "filter_category" && aiRes.category) {
          $("mpCategorySelect").value = aiRes.category;
          setWorkspaceTab("marketplace");
          highlightVoiceTarget($("mpCategorySelect"));
        } else if (action === "customer_action" && state.user.role === "customer") {
          if (target === "add_first_to_bag") {
            setWorkspaceTab("marketplace");
            setTimeout(() => {
              const btn = document.querySelector("#marketplaceGrid .btn-add-bag");
              if (btn) {
                highlightVoiceTarget(btn);
                btn.click();
              }
            }, 300);
          } else if (target === "add_first_to_wishlist") {
            setWorkspaceTab("marketplace");
            setTimeout(() => {
              const btn = document.querySelector("#marketplaceGrid .btn-wishlist-heart");
              if (btn) {
                highlightVoiceTarget(btn);
                btn.click();
              }
            }, 300);
          } else if (target === "open_first_product") {
            setWorkspaceTab("marketplace");
            setTimeout(() => {
              const btn = document.querySelector("#marketplaceGrid .btn-view-prod");
              if (btn) {
                highlightVoiceTarget(btn);
                btn.click();
              }
            }, 300);
          } else if (target === "checkout") {
            setWorkspaceTab("cart");
            setTimeout(() => {
              if ($("formCheckout")) {
                highlightVoiceTarget($("formCheckout"));
                $("formCheckout").scrollIntoView({ behavior: "smooth", block: "center" });
              }
            }, 300);
          } else if (target === "place_order") {
            setWorkspaceTab("cart");
            setTimeout(() => {
              if ($("formCheckout")) {
                highlightVoiceTarget($("formCheckout"));
                $("formCheckout").requestSubmit();
              }
            }, 300);
          } else if (target === "bag_summary") {
            setWorkspaceTab("cart");
          } else if (target === "track_order") {
            setWorkspaceTab("tracking");
            setTimeout(() => {
              const trackInput = document.querySelector("#formDashTrackOrder input");
              if (trackInput && aiRes.order_id) trackInput.value = aiRes.order_id;
              if ($("formDashTrackOrder")) {
                highlightVoiceTarget($("formDashTrackOrder"));
                $("formDashTrackOrder").requestSubmit();
              }
            }, 250);
          } else if (target === "ask_support") {
            setWorkspaceTab("customer_support");
            setTimeout(() => {
              const q = (aiRes.text_value || raw || "").trim();
              if ($("supportInput") && q) $("supportInput").value = q;
              if ($("formSupportChat") && q) {
                highlightVoiceTarget($("formSupportChat"));
                $("formSupportChat").requestSubmit();
              }
            }, 250);
          } else if (target === "book_tailor") {
            setWorkspaceTab("customer_tailoring");
            setTimeout(() => {
              if ($("formCustomerTailorBook")) {
                highlightVoiceTarget($("formCustomerTailorBook"));
                $("formCustomerTailorBook").scrollIntoView({ behavior: "smooth", block: "center" });
              }
            }, 250);
          } else if (target === "send_chat") {
            setWorkspaceTab("interact");
            setTimeout(() => {
              const msgInp = document.querySelector("#formInteractSend input");
              const msgVal = (aiRes.text_value || raw || "").trim();
              if (msgInp && msgVal) msgInp.value = msgVal;
              if ($("formInteractSend") && msgVal) {
                highlightVoiceTarget($("formInteractSend"));
                $("formInteractSend").requestSubmit();
              }
            }, 250);
          }
        } else if (action === "tailor_action" && state.user.role === "tailor") {
          if (target === "next_order_cut") {
            setWorkspaceTab("tailor_orders");
            setTimeout(() => {
              const firstBtn = document.querySelector("#tailorOrdersQueueGrid .btn-next-tailor-cut");
              if (firstBtn) {
                highlightVoiceTarget(firstBtn);
                firstBtn.click();
              }
            }, 350);
          } else if (target === "run_cutting") {
            setWorkspaceTab("tailor");
            setTimeout(() => {
              if ($("formCuttingOpt")) {
                highlightVoiceTarget($("formCuttingOpt"));
                $("formCuttingOpt").requestSubmit();
              }
            }, 250);
          } else if (target === "run_tailor_match") {
            setWorkspaceTab("tailor");
            setTimeout(() => {
              if ($("formTailorMatch")) {
                highlightVoiceTarget($("formTailorMatch"));
                $("formTailorMatch").requestSubmit();
              }
            }, 250);
          } else if (target === "run_virtual_fit") {
            setWorkspaceTab("fitting");
            setTimeout(() => {
              if ($("formVirtualFit")) {
                highlightVoiceTarget($("formVirtualFit"));
                $("formVirtualFit").requestSubmit();
              }
            }, 250);
          } else if (target === "send_chat") {
            setWorkspaceTab("interact");
            setTimeout(() => {
              const msgInp = document.querySelector("#formInteractSend input");
              const msgVal = (aiRes.text_value || raw || "").trim();
              if (msgInp && msgVal) msgInp.value = msgVal;
              if ($("formInteractSend") && msgVal) {
                highlightVoiceTarget($("formInteractSend"));
                $("formInteractSend").requestSubmit();
              }
            }, 250);
          } else if (target === "set_measurement" && aiRes.field && aiRes.value) {
            setWorkspaceTab("fitting");
            const cap = aiRes.field.charAt(0).toUpperCase() + aiRes.field.slice(1);
            const numEl = $(`vf${cap}`);
            const rngEl = $(`vf${cap}Range`);
            const valEl = $(`vf${cap}Val`);
            if (numEl) {
              numEl.value = aiRes.value;
              if (rngEl) rngEl.value = aiRes.value;
              if (valEl) valEl.textContent = aiRes.value;
              highlightVoiceTarget(numEl);
              if (window.__refreshTailor3DFit) window.__refreshTailor3DFit();
            }
          } else if (target === "set_color" && aiRes.color && $("vfColour")) {
            setWorkspaceTab("fitting");
            $("vfColour").value = aiRes.color;
            highlightVoiceTarget($("vfColour"));
            if (window.__refreshTailor3DFit) window.__refreshTailor3DFit();
          } else if (target.startsWith("cam_")) {
            setWorkspaceTab("fitting");
            const camBtn = document.querySelector(`.vf-cam-btn[data-cam="${aiRes.cam || target.replace("cam_", "")}"]`);
            if (camBtn) {
              highlightVoiceTarget(camBtn);
              camBtn.click();
            }
          } else if (target === "set_pattern" && aiRes.pattern && $("vfPattern")) {
            setWorkspaceTab("fitting");
            $("vfPattern").value = aiRes.pattern;
            highlightVoiceTarget($("vfPattern"));
            if (window.__refreshTailor3DFit) window.__refreshTailor3DFit();
          }
        } else if (action === "weaver_action" && state.user.role === "weaver") {
          if (target === "run_feasibility") {
            setWorkspaceTab("feasibility");
            if ($("btnRunFeasibility")) {
              highlightVoiceTarget($("btnRunFeasibility"));
              $("btnRunFeasibility").click();
            }
          } else if (target === "open_new_product") {
            setWorkspaceTab("marketplace");
            if ($("formNewProduct")) {
              $("formNewProduct").classList.remove("hidden");
              highlightVoiceTarget($("formNewProduct"));
            }
          } else if (target === "generate_design") {
            setWorkspaceTab("design");
            setTimeout(() => {
              if ($("dsPrompt") && (aiRes.design_prompt || raw)) {
                $("dsPrompt").value = aiRes.design_prompt || raw;
              }
              if ($("formDesignGen")) {
                highlightVoiceTarget($("formDesignGen"));
                $("formDesignGen").requestSubmit();
              }
            }, 250);
          } else if (target === "run_pricing") {
            setWorkspaceTab("design");
            setTimeout(() => {
              if ($("formPricing")) {
                highlightVoiceTarget($("formPricing"));
                $("formPricing").requestSubmit();
              }
            }, 250);
          } else if (target === "run_loom_check") {
            setWorkspaceTab("loom");
            setTimeout(() => {
              const btn = document.querySelector("#wsPanelLoom button[type='submit'], #wsPanelLoom .btn-primary");
              if (btn) {
                highlightVoiceTarget(btn);
                btn.click();
              }
            }, 250);
          } else if (target === "run_orchestrator") {
            setWorkspaceTab("orchestrator");
            setTimeout(() => {
              if ($("btnRunOrchestrator")) {
                highlightVoiceTarget($("btnRunOrchestrator"));
                $("btnRunOrchestrator").click();
              }
            }, 250);
          }
        }
      }

      if (aiRes.spoken_reply) {
        window.voiceHelper.speak(aiRes.spoken_reply, { force: true });
        return;
      }
    } catch (_err) {
      // Fall through to synchronous client router if backend call fails
    }

    handleVoiceCommandLocalFallback(raw, text, isTe, hasAny);
  }

  function handleVoiceCommandLocalFallback(raw, text, isTe, hasAny) {

    // Entry / Auth role & mode commands (only when NOT logged into dashboard)
    if (state.view !== "dashboard") {
      if (hasAny("customer", "కస్టమర్", "కొనుగోలు")) {
        openRolePortal("customer", "login");
        return;
      }
      if (hasAny("tailor", "టైలర్", "దర్జీ")) {
        openRolePortal("tailor", "login");
        return;
      }
      if (hasAny("weaver", "చేనేత", "నేత", "మగ్గం")) {
        openRolePortal("weaver", "login");
        return;
      }
      if (hasAny("register", "sign up", "create account", "రిజిస్టర్", "నమోదు", "కొత్త")) {
        if (state.view === "entry") openRolePortal(state.selectedRole, "register");
        else setAuthMode("register");
        return;
      }
      if (hasAny("forgot", "otp", "reset", "మర్చిపోయ", "ఓటీపీ")) {
        if (state.view === "entry") openRolePortal(state.selectedRole, "forgot");
        else setAuthMode("forgot");
        return;
      }
      if (hasAny("login", "sign in", "లాగిన్")) {
        if (state.view === "entry") openRolePortal(state.selectedRole, "login");
        else setAuthMode("login");
        return;
      }
      if (hasAny("back", "home", "వెనక్కి", "మార్చు", "హోమ్")) {
        showView("entry");
        window.voiceHelper.speak(t("speakEntryHelp"), { force: true });
        return;
      }

      if (state.view === "auth" && state.authMode === "register") {
        const nameMatch = raw.match(/(?:my name is|name is|నా పేరు)\s+(.+)/i);
        if (nameMatch && nameMatch[1]) {
          $("regName").value = nameMatch[1].trim();
          window.voiceHelper.speak(
            isTe ? `పేరు ${$("regName").value} నమోదు చేయబడింది.` : `Entered name ${$("regName").value}.`,
            { force: true }
          );
          return;
        }
        const locMatch = raw.match(/(?:location|village|city|మా ఊరు|నగరం)\s+(.+)/i);
        if (locMatch && locMatch[1]) {
          $("regLocation").value = locMatch[1].trim();
          window.voiceHelper.speak(
            isTe ? `ఊరు ${$("regLocation").value} నమోదు చేయబడింది.` : `Entered location ${$("regLocation").value}.`,
            { force: true }
          );
          return;
        }
      }
    }

    // Logged-in Dashboard voice navigation & in-module actions across Customer, Tailor & Weaver
    if (state.view === "dashboard" && state.user) {
      const role = state.user.role;

      if (role === "tailor") {
        if (hasAny("next tailor", "open first order", "cut first", "తదుపరి టైలరింగ్", "మొదటి ఆర్డర్")) {
          setWorkspaceTab("tailor_orders");
          setTimeout(() => {
            const firstBtn = document.querySelector("#tailorOrdersQueueGrid .btn-next-tailor-cut");
            if (firstBtn) firstBtn.click();
          }, 350);
          return;
        }
        if (hasAny("customer order", "tailor order", "queue", "కస్టమర్ ఆర్డర్", "నోటిఫికేషన్")) {
          setWorkspaceTab("tailor_orders");
          speakCurrentPageGuide();
          return;
        }
        if (hasAny("cut", "alteration", "fabric match", "కటింగ్", "ఆల్టరేషన్", "కుట్టు", "టైలరింగ్")) {
          setWorkspaceTab("tailor");
          speakCurrentPageGuide();
          return;
        }
        if (hasAny("front view", "side view", "back view", "spin", "3/4", "ముందు వైపు", "పక్క వైపు", "వెనుక వైపు")) {
          setWorkspaceTab("fitting");
          let cam = "spin";
          if (hasAny("front", "ముందు")) cam = "front";
          else if (hasAny("side", "పక్క")) cam = "side";
          else if (hasAny("back", "వెనుక")) cam = "back";
          const camBtn = document.querySelector(`.vf-cam-btn[data-cam="${cam}"]`);
          if (camBtn) camBtn.click();
          window.voiceHelper.speak(
            isTe ? `3D అవతార్ ${cam} కోణం చూపిస్తున్నాను.` : `Switched 3D avatar to ${cam} view.`,
            { force: true }
          );
          return;
        }
        if (hasAny("ikat", "temple", "lotus", "floral", "peacock", "check", "kalamkari", "ఇక్కత్", "తామర", "నెమలి", "కలంకారీ")) {
          setWorkspaceTab("fitting");
          const vfPat = $("vfPattern");
          if (vfPat) {
            const matchOpt = Array.from(vfPat.options).find((o) =>
              text.split(/\W+/).some((w) => w.length > 3 && o.value.toLowerCase().includes(w))
            );
            if (matchOpt) {
              vfPat.value = matchOpt.value;
              if (window.__refreshTailor3DFit) window.__refreshTailor3DFit();
              window.voiceHelper.speak(
                isTe ? `${matchOpt.value} నమూనా 3D అవతార్‌పై చూపిస్తున్నాను.` : `Applied ${matchOpt.value} pattern onto the 3D avatar.`,
                { force: true }
              );
              return;
            }
          }
        }
        if (hasAny("fit", "avatar", "3d", "try on", "pattern", "ఫిట్", "అవతార్", "నమూనా")) {
          setWorkspaceTab("fitting");
          speakCurrentPageGuide();
          return;
        }
      }

      if (role === "weaver") {
        if (hasAny("orchestr", "workflow", "agent", "ఆర్కెస్ట్రేటర్", "ఏజెంట్")) {
          setWorkspaceTab("orchestrator");
          speakCurrentPageGuide();
          return;
        }
        if (hasAny("check feasibility", "analyze feasibility", "run feasibility", "సాధ్యత తనిఖీ")) {
          setWorkspaceTab("feasibility");
          if ($("btnRunFeasibility")) $("btnRunFeasibility").click();
          window.voiceHelper.speak(
            isTe ? "మీ మగ్గం వనరుల సాధ్యత విశ్లేషణ చేస్తున్నాను." : "Running your loom resource feasibility analysis.",
            { force: true }
          );
          return;
        }
        if (hasAny("market", "demand", "forecast", "trend", "మార్కెట్", "డిమాండ్", "ట్రెండ్")) {
          setWorkspaceTab("market");
          speakCurrentPageGuide();
          return;
        }
        if (hasAny("feasib", "resource", "సాధ్యత", "వనరు")) {
          setWorkspaceTab("feasibility");
          speakCurrentPageGuide();
          return;
        }
        if (hasAny("design", "price", "pricing", "cost", "డిజైన్", "ధర", "ఖర్చు")) {
          setWorkspaceTab("design");
          speakCurrentPageGuide();
          return;
        }
        if (hasAny("loom", "audio", "camera", "monitor", "మగ్గం", "శబ్దం", "కెమెరా")) {
          setWorkspaceTab("loom");
          speakCurrentPageGuide();
          return;
        }
        if (hasAny("add product", "new product", "publish", "కొత్త ఉత్పత్తి")) {
          setWorkspaceTab("marketplace");
          if ($("formNewProduct") && $("formNewProduct").classList.contains("hidden")) {
            $("formNewProduct").classList.remove("hidden");
          }
          window.voiceHelper.speak(
            isTe ? "కొత్త చేనేత ఉత్పత్తిని జోడించే ఫారం తెరిచాను." : "Opened the form to publish a new handloom product.",
            { force: true }
          );
          return;
        }
      }

      if (role === "customer") {
        if (hasAny("track", "tracking", "sms log", "delivery status", "ట్రాక్", "ట్రాకింగ్", "ఎస్ఎంఎస్")) {
          setWorkspaceTab("tracking");
          speakCurrentPageGuide();
          return;
        }
        if (hasAny("support", "customer care", "chat", "return", "సపోర్ట్", "చాట్")) {
          setWorkspaceTab("customer_support");
          speakCurrentPageGuide();
          return;
        }
        if (hasAny("wish", "wishlist", "wish list", "saved", "favorites", "favourites", "విష్", "సేవ్ చేసిన")) {
          setWorkspaceTab("wishlist");
          speakCurrentPageGuide();
          return;
        }
        if (hasAny("cart", "bag", "checkout", "బ్యాగ్", "కార్ట్", "చెక్ అవుట్")) {
          setWorkspaceTab("cart");
          speakCurrentPageGuide();
          return;
        }
        if (hasAny("tailor", "stitch", "alter", "measurement", "fit", "avatar", "టైలర్", "టైలరింగ్", "కుట్టు", "కొలతలు", "ఫిట్")) {
          setWorkspaceTab("customer_tailoring");
          speakCurrentPageGuide();
          return;
        }
        const searchMatch = raw.match(/(?:search for|search|find|show me|వెతుకు|చూపించు)\s+(.+)/i);
        if (searchMatch && searchMatch[1]) {
          const q = searchMatch[1].trim();
          $("mpSearchInput").value = q;
          setWorkspaceTab("marketplace");
          window.voiceHelper.speak(
            isTe ? `${q} కోసం చేనేత వస్త్రాలను వెతుకుతున్నాను.` : `Searching handloom store for ${q}.`,
            { force: true }
          );
          return;
        }
        const catMap = [
          { words: ["saree", "sarees", "చీర", "చీరలు"], val: "Saree", te: "చేనేత చీరలను చూపిస్తున్నాను.", en: "Showing handloom sarees." },
          { words: ["kurta", "kurtas", "కుర్తా", "కుర్తాలు"], val: "Kurta", te: "చేనేత కుర్తాలను చూపిస్తున్నాను.", en: "Showing handloom kurtas." },
          { words: ["dupatta", "dupattas", "దుపట్టా", "చున్నీ"], val: "Dupatta", te: "చేనేత దుపట్టాలను చూపిస్తున్నాను.", en: "Showing handloom dupattas." },
          { words: ["stole", "stoles", "స్టోల్"], val: "Stole", te: "చేనేత స్టోల్స్ చూపిస్తున్నాను.", en: "Showing handloom stoles." },
          { words: ["fabric", "fabrics", "cloth", "వస్త్రం", "ఫ్యాబ్రిక్"], val: "Fabric", te: "చేనేత వస్త్రాలను చూపిస్తున్నాను.", en: "Showing handloom fabrics." },
        ];
        const matchedCat = catMap.find((c) => hasAny(...c.words));
        if (matchedCat) {
          $("mpCategorySelect").value = matchedCat.val;
          setWorkspaceTab("marketplace");
          window.voiceHelper.speak(isTe ? matchedCat.te : matchedCat.en, { force: true });
          return;
        }
      }

      if ((role === "customer" || role === "tailor") && hasAny("interact", "message tailor", "message customer", "chat with tailor", "chat with customer", "ఇంటరాక్ట్")) {
        setWorkspaceTab("interact");
        speakCurrentPageGuide();
        return;
      }
      if (hasAny("profile", "account", "settings", "ప్రొఫైల్", "ఖాతా")) {
        setWorkspaceTab("onboarding");
        speakCurrentPageGuide();
        return;
      }
      if (hasAny("order", "alert", "notif", "enquiry", "enquiries", "ఆర్డర్", "అలర్ట్", "నోటిఫికేషన్")) {
        setWorkspaceTab(role === "tailor" && hasAny("customer", "కస్టమర్") ? "tailor_orders" : "orders");
        speakCurrentPageGuide();
        return;
      }
      if ((role === "customer" || role === "weaver") && hasAny("shop", "store", "marketplace", "products", "home", "షాపింగ్", "షాప్", "మార్కెట్‌ప్లేస్", "హోమ్")) {
        $("mpCategorySelect").value = "all";
        setWorkspaceTab("marketplace");
        speakCurrentPageGuide();
        return;
      }
    }

    // Fallback: if 6+ digits were spoken on auth screen, fill active phone/OTP input
    const digits = window.voiceHelper.extractDigits(raw);
    if (digits.length >= 6 && state.view === "auth") {
      if (state.authMode === "login") $("loginPhone").value = digits.slice(-10);
      if (state.authMode === "register") $("regPhone").value = digits.slice(-10);
      if (state.authMode === "forgot") {
        if ($("otpVerifySection").classList.contains("hidden")) {
          $("forgotPhone").value = digits.slice(-10);
        } else if (digits.length === 6) {
          $("forgotOtp").value = digits;
        }
      }
      const msg = isTe
        ? `నంబర్ ${digits} నమోదు చేయబడింది.`
        : `Entered number ${digits}.`;
      window.voiceHelper.speak(msg, { force: true });
      return;
    }

    let fallback;
    if (state.view === "dashboard" && state.user) {
      if (state.user.role === "tailor") {
        fallback = isTe
          ? "కస్టమర్ ఆర్డర్లు, కటింగ్, 3D ఫిట్టింగ్, ఇంటరాక్ట్, ప్రొఫైల్ లేదా మ్యూట్ అని చెప్పండి."
          : "Try saying Go to Customer Orders, Cutting, 3D Fitting, Interact, Profile, Mute, or Help.";
      } else if (state.user.role === "weaver") {
        fallback = isTe
          ? "మార్కెట్, సాధ్యత, డిజైన్, మగ్గం, ఆర్కెస్ట్రేటర్, షాప్, ఆర్డర్లు లేదా మ్యూట్ అని చెప్పండి."
          : "Try saying Go to Market, Feasibility, AI Design, Smart Loom, AI Orchestrator, Marketplace, Orders, Mute, or Help.";
      } else {
        fallback = isTe
          ? "షాపింగ్, చీరలు, నా విష్‌లిస్ట్, నా బ్యాగ్, టైలరింగ్, ఆర్డర్లు లేదా మ్యూట్ అని చెప్పండి."
          : "Try saying Go to my wishlist, Open my bag, Show sarees, Go to tailoring, Orders, Mute, or Help.";
      }
    } else {
      fallback = isTe
        ? "దయచేసి కస్టమర్, టైలర్, చేనేత, రిజిస్టర్, లాగిన్ లేదా మ్యూట్ అని చెప్పండి."
        : "Please say Customer, Tailor, Weaver, Register, Login, Forgot OTP, or Help.";
    }
    window.voiceHelper.speak(fallback, { force: true });
  }

  function _getContextualTabGuide(tabName) {
    if (!state.user) return "";
    const isTe = state.lang === "te";
    const role = state.user.role;
    const tab = tabName || state.wsTab;

    if (tab === "cart") {
      const count = Number((state.cartData && state.cartData.item_count) || 0);
      const subtotal = Number((state.cartData && state.cartData.subtotal) || 0);
      return isTe
        ? `మీ షాపింగ్ బ్యాగ్‌లో ${count} వస్తువులు ఉన్నాయి. మొత్తం విలువ ₹${subtotal}. డెలివరీ చిరునామా మరియు ఐచ్ఛికంగా టైలర్‌ను ఎంచుకుని ఆర్డర్ చేయండి.`
        : `Your Shopping Bag has ${count} items totaling ₹${subtotal}. Enter your delivery address, optionally assign a tailor, and place your order.`;
    }
    if (tab === "wishlist") {
      const savedCount = state.wishlistIds ? state.wishlistIds.size : 0;
      return isTe
        ? `మీ విష్‌లిస్ట్‌లో ప్రస్తుతం ${savedCount} చేనేత వస్త్రాలు సేవ్ చేయబడి ఉన్నాయి. ఇక్కడ నుండి వాటిని బ్యాగ్‌లో చేర్చవచ్చు.`
        : `You have ${savedCount} saved handloom items in your Wishlist. Move any saved item directly into your shopping bag.`;
    }
    if (tab === "tailor_orders") {
      const pendingBadge = $("tailorOrdersBadge") ? $("tailorOrdersBadge").textContent : "0";
      return `${t("speakGuide_tailor_orders")}${
        isTe
          ? ` ప్రస్తుతం ${pendingBadge} కస్టమర్ ఆర్డర్లు ఉన్నాయి.`
          : ` Currently ${pendingBadge} customer orders are listed.`
      }`;
    }
    if (tab === "onboarding") return t(`speakGuide_onboarding_${role}`);
    if (tab === "customer_tailoring") return t("speakTailoringWelcome");
    if (tab === "marketplace") return t("speakShopWelcome");

    const guideKey = `speakGuide_${tab}`;
    const guideDict = window.HANDLOOM_I18N[state.lang] || {};
    if (guideDict[guideKey]) return guideDict[guideKey];
    return isTe
      ? `మీరు ${ROLE_META[role].te} డ్యాష్‌బోర్డ్‌లో ఉన్నారు.`
      : `You are in the ${ROLE_META[role].en} dashboard.`;
  }

  function speakCurrentPageGuide() {
    if (state.view === "entry") {
      window.voiceHelper.speak(t("speakEntryHelp"), { force: true });
    } else if (state.view === "auth") {
      window.voiceHelper.speak(t(`speakAuth_${state.authMode}`), { force: true });
    } else if (state.view === "dashboard" && state.user) {
      window.voiceHelper.speak(_getContextualTabGuide(state.wsTab), { force: true });
    }
  }

  // Event Wiring
  function bindEvents() {
    $("btnLangTe").addEventListener("click", () => setLanguage("te"));
    $("btnLangEn").addEventListener("click", () => setLanguage("en"));

    $("btnToggleVoicePanel").addEventListener("click", () => {
      $("voiceBar").classList.toggle("collapsed");
    });

    $("chkAutoSpeak").addEventListener("change", (e) => {
      window.voiceHelper.setAutoSpeak(e.target.checked);
    });
    if ($("chkHandsFree")) {
      $("chkHandsFree").addEventListener("change", (e) => {
        window.voiceHelper.setHandsFree(e.target.checked);
        const msg = e.target.checked
          ? state.lang === "te"
            ? "హాండ్స్-ఫ్రీ మోడ్ ఆన్ చేయబడింది. మాట్లాడండి బటన్ నొక్కి నిరంతరంగా ఆదేశాలు ఇవ్వండి."
            : "Hands-Free mode enabled. Tap Speak once and keep giving voice commands."
          : state.lang === "te"
          ? "హాండ్స్-ఫ్రీ మోడ్ ఆఫ్ చేయబడింది."
          : "Hands-Free mode turned off.";
        window.voiceHelper.updateUI("voiceReady", msg);
      });
    }

    $("btnSpeakPageHelp").addEventListener("click", speakCurrentPageGuide);
    if ($("btnVoiceMute")) {
      $("btnVoiceMute").addEventListener("click", () => {
        const isMuted = window.voiceHelper.toggleMute();
        if (!isMuted) {
          window.voiceHelper.speak(
            state.lang === "te" ? "వాయిస్ సహాయకుడు ఆన్ చేయబడింది." : "Voice assistant is now active.",
            { force: true }
          );
        }
      });
    }
    if ($("btnVoiceStop")) {
      $("btnVoiceStop").addEventListener("click", () => {
        window.voiceHelper.stopSpeaking();
        window.voiceHelper.stopListening();
        window.voiceHelper.updateUI(
          "voiceReady",
          state.lang === "te" ? "వాయిస్ నిలిపివేయబడింది." : "Voice stopped."
        );
      });
    }
    $("btnSpeakAuthIntro").addEventListener("click", speakCurrentPageGuide);
    $("btnSpeakDashWelcome").addEventListener("click", speakCurrentPageGuide);

    $("btnVoiceMic").addEventListener("click", () => {
      window.voiceHelper.listen({
        onResult: handleVoiceCommand,
        onAudio: (audio_base64, audio_mime) => handleVoiceCommand("", [], { audio_base64, audio_mime }),
      });
    });

    // Right-Side Floating Voice Dock (Simple Mic + Telugu/English Selector + HUD)
    if ($("btnFloatingMic")) {
      $("btnFloatingMic").addEventListener("click", () => {
        if ($("floatingVoiceHud")) $("floatingVoiceHud").classList.remove("hidden");
        if (!userToggledHandsFree && !window.voiceHelper.handsFree) {
          window.voiceHelper.setHandsFree(true);
        }
        window.voiceHelper.listen({
          onResult: handleVoiceCommand,
          onAudio: (audio_base64, audio_mime) => handleVoiceCommand("", [], { audio_base64, audio_mime }),
        });
      });
    }
    document.querySelectorAll(".floating-lang-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const lang = btn.getAttribute("data-lang") || "te";
        setLanguage(lang);
        window.voiceHelper.speak(
          lang === "te"
            ? "వాయిస్ సహాయకుడు తెలుగులోకి మార్చబడింది. ఇప్పుడు మాట్లాడండి."
            : "Voice assistant switched to English. Tap the mic to speak.",
          { force: true }
        );
      });
    });
    if ($("btnToggleFloatingHud")) {
      $("btnToggleFloatingHud").addEventListener("click", () => {
        if ($("floatingVoiceHud")) $("floatingVoiceHud").classList.toggle("hidden");
      });
    }
    if ($("btnCloseFloatingHud")) {
      $("btnCloseFloatingHud").addEventListener("click", () => {
        if ($("floatingVoiceHud")) $("floatingVoiceHud").classList.add("hidden");
      });
    }
    if ($("btnFloatingHandsFree")) {
      $("btnFloatingHandsFree").addEventListener("click", () => {
        userToggledHandsFree = true;
        const next = !window.voiceHelper.handsFree;
        window.voiceHelper.setHandsFree(next);
        window.voiceHelper.speak(
          state.lang === "te"
            ? next ? "హాండ్స్-ఫ్రీ నిరంతర వాయిస్ ఆన్ చేయబడింది." : "హాండ్స్-ఫ్రీ ఆఫ్ చేయబడింది."
            : next ? "Hands-free continuous voice enabled." : "Hands-free mode turned off.",
          { force: true }
        );
      });
    }
    if ($("btnFloatingStop")) {
      $("btnFloatingStop").addEventListener("click", () => {
        window.voiceHelper.stopSpeaking();
        window.voiceHelper.stopListening();
        window.voiceHelper.updateUI(
          "voiceReady",
          state.lang === "te" ? "వాయిస్ నిలిపివేయబడింది." : "Voice stopped."
        );
      });
    }
    if ($("floatingCmdForm")) {
      $("floatingCmdForm").addEventListener("submit", (e) => {
        e.preventDefault();
        const cmdText = ($("floatingCmdInput").value || "").trim();
        if (!cmdText) return;
        $("floatingCmdInput").value = "";
        handleVoiceCommand(cmdText);
      });
    }

    api("/api/voice/status")
      .then((st) => {
        window.voiceHelper.geminiConfigured = Boolean(st && st.gemini_configured);
        const badge = $("voiceEngineBadge");
        if (badge) {
          badge.textContent = st && st.gemini_configured ? "Gemini AI (te/en)" : "Local AI NLU";
        }
      })
      .catch(() => {});

    if ($("voiceCmdForm")) {
      $("voiceCmdForm").addEventListener("submit", (e) => {
        e.preventDefault();
        const cmdText = ($("voiceCmdInput").value || "").trim();
        if (!cmdText) return;
        $("voiceCmdInput").value = "";
        handleVoiceCommand(cmdText);
      });
    }

    // Role card clicks + per-card Telugu speaker buttons
    document.querySelectorAll(".role-speak-btn").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const role = btn.getAttribute("data-speak-role");
        window.voiceHelper.speakKey(`speakRole_${role}`, { force: true });
      });
    });

    document.querySelectorAll(".role-card").forEach((card) => {
      card.addEventListener("click", () => {
        openRolePortal(card.getAttribute("data-role"), "login");
      });
    });

    $("btnBackToRoles").addEventListener("click", () => {
      showView("entry");
      window.voiceHelper.speak(t("speakEntryHelp"), { force: false });
    });

    $("brandHome").addEventListener("click", () => {
      if (state.user) showView("dashboard");
      else showView("entry");
    });

    // Auth tabs & quick links
    document.querySelectorAll(".auth-tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        setAuthMode(tab.getAttribute("data-auth-mode"));
      });
    });

    $("btnGoRegister").addEventListener("click", () => setAuthMode("register"));
    $("btnGoLoginFromReg").addEventListener("click", () => setAuthMode("login"));
    $("btnGoForgot").addEventListener("click", () => {
      if ($("loginPhone").value.trim()) {
        $("forgotPhone").value = $("loginPhone").value.trim();
      }
      setAuthMode("forgot");
    });

    $("btnSwitchToRegisterFromAlert").addEventListener("click", () => {
      $("regPhone").value = $("loginPhone").value.trim();
      setAuthMode("register");
    });

    // Toggle password visibility
    document.querySelectorAll(".btn-toggle-pw").forEach((btn) => {
      btn.addEventListener("click", () => {
        const input = $(btn.getAttribute("data-target"));
        input.type = input.type === "password" ? "text" : "password";
      });
    });

    // Per-field Telugu voice prompt buttons
    document.querySelectorAll(".btn-field-speak").forEach((btn) => {
      btn.addEventListener("click", () => {
        window.voiceHelper.speakKey(btn.getAttribute("data-speak-key"), { force: true });
      });
    });

    // Auto-speak guidance when user focuses/clicks into an input slot (e.g., Full Name, Phone, Password, OTP)
    const FIELD_FOCUS_VOICE = {
      regName: "helpName",
      regPhone: "helpPhone",
      regLocation: "helpLocation",
      regPassword: "helpNewPassword",
      regConfirmPassword: "helpConfirmPassword",
      loginPhone: "helpPhone",
      loginPassword: "helpPassword",
      forgotPhone: "helpForgotPhone",
      forgotOtp: "helpOtp",
      forgotNewPw: "helpNewPassword",
      forgotConfirmPw: "helpConfirmPassword",
    };

    Object.entries(FIELD_FOCUS_VOICE).forEach(([inputId, speakKey]) => {
      const inputEl = $(inputId);
      if (!inputEl) return;
      inputEl.addEventListener("focus", () => {
        window.voiceHelper.speakKey(speakKey, { force: false });
      });
    });

    // Per-field Realistic Gemini Voice Dictation (Phone / Name / Location / OTP / Password)
    document.querySelectorAll(".btn-field-mic").forEach((btn) => {
      btn.addEventListener("click", () => {
        const targetId = btn.getAttribute("data-dictate-target");
        const mode = btn.getAttribute("data-dictate-type") || "text";
        const el = $(targetId);
        if (!el) return;

        const handleFieldInput = async (transcript, audioPayload = null) => {
          btn.classList.remove("listening");
          try {
            const res = await api("/api/voice/dictate", {
              method: "POST",
              body: {
                field_type: mode,
                transcript: transcript || "",
                audio_base64: audioPayload ? audioPayload.audio_base64 : "",
                audio_mime: audioPayload ? audioPayload.audio_mime : "",
                language: state.lang,
              },
            });

            if (res.command_action === "send_otp" && $("btnSendOtp")) {
              if (res.spoken_reply) window.voiceHelper.speak(res.spoken_reply, { force: true });
              $("btnSendOtp").click();
              return;
            }
            if (res.command_action === "submit_form") {
              if (res.spoken_reply) window.voiceHelper.speak(res.spoken_reply, { force: true });
              const form = el.closest("form");
              if (form) form.requestSubmit();
              return;
            }

            let val = res.extracted_value || "";
            if (!val && transcript) {
              if (mode === "phone") val = window.voiceHelper.extractDigits(transcript).slice(-10);
              else if (mode === "otp") val = window.voiceHelper.extractDigits(transcript).slice(0, 6);
              else val = transcript.trim();
            }

            if (val) {
              el.value = val;
              highlightVoiceTarget(el);
              el.dispatchEvent(new Event("input", { bubbles: true }));
            }
            if (res.spoken_reply) {
              window.voiceHelper.speak(res.spoken_reply, { force: true });
            }
          } catch (_err) {
            if (transcript) {
              if (mode === "phone") el.value = window.voiceHelper.extractDigits(transcript).slice(-10);
              else if (mode === "otp") el.value = window.voiceHelper.extractDigits(transcript).slice(0, 6);
              else el.value = transcript.trim();
              highlightVoiceTarget(el);
            }
          }
        };

        document.querySelectorAll(".btn-field-mic.listening").forEach((b) => b.classList.remove("listening"));
        btn.classList.add("listening");
        window.voiceHelper.listen({
          onResult: (transcript) => handleFieldInput(transcript, null),
          onAudio: (audio_base64, audio_mime) => handleFieldInput("", { audio_base64, audio_mime }),
          onError: () => btn.classList.remove("listening"),
        });
      });
    });

    // Submit Login
    $("formLogin").addEventListener("submit", async (e) => {
      e.preventDefault();
      hideAlert();
      try {
        const res = await api("/api/auth/login", {
          method: "POST",
          body: {
            role: state.selectedRole,
            phone: $("loginPhone").value,
            password: $("loginPassword").value,
          },
        });
        localStorage.setItem(TOKEN_KEY, res.token);
        enterDashboard(res.user);
      } catch (err) {
        const isNotFound = err.code === "USER_NOT_FOUND";
        showAlert(err.message, "error", { showRegisterCta: isNotFound });
        window.voiceHelper.speak(err.message, { force: true });
      }
    });

    // Submit Register
    $("formRegister").addEventListener("submit", async (e) => {
      e.preventDefault();
      hideAlert();
      const pw = $("regPassword").value;
      const confirm = $("regConfirmPassword").value;
      if (pw !== confirm) {
        const msg =
          state.lang === "te"
            ? "పాస్‌వర్డ్ మరియు నిర్ధారణ పాస్‌వర్డ్ సరిపోలడం లేదు."
            : "Password and Confirm Password do not match.";
        showAlert(msg, "error");
        window.voiceHelper.speak(msg, { force: true });
        return;
      }

      try {
        const res = await api("/api/auth/register", {
          method: "POST",
          body: {
            role: state.selectedRole,
            name: $("regName").value,
            phone: $("regPhone").value,
            location: $("regLocation").value,
            password: pw,
            language: state.lang,
          },
        });
        localStorage.setItem(TOKEN_KEY, res.token);
        enterDashboard(res.user);
      } catch (err) {
        showAlert(err.message, "error");
        window.voiceHelper.speak(err.message, { force: true });
      }
    });

    // Send OTP for Forgot Password
    $("btnSendOtp").addEventListener("click", async () => {
      hideAlert();
      const phone = $("forgotPhone").value.trim();
      try {
        const res = await api("/api/auth/forgot-password/send-otp", {
          method: "POST",
          body: {
            role: state.selectedRole,
            phone,
          },
        });
        const msg = getMsg(res);
        showAlert(msg, "success");
        $("otpVerifySection").classList.remove("hidden");
        $("otpStep1Pill").classList.remove("active");
        $("otpStep2Pill").classList.add("active");

        if (res.dev_otp) {
          showSmsToast(phone.replace(/\D/g, "").slice(-10), res.dev_otp);
        }
        window.voiceHelper.speak(msg, { force: true });
      } catch (err) {
        showAlert(err.message, "error");
        window.voiceHelper.speak(err.message, { force: true });
      }
    });

    // Verify OTP & Reset Password
    $("formForgot").addEventListener("submit", async (e) => {
      e.preventDefault();
      hideAlert();
      const newPw = $("forgotNewPw").value;
      const confirmPw = $("forgotConfirmPw").value;
      if (newPw !== confirmPw) {
        const msg =
          state.lang === "te"
            ? "కొత్త పాస్‌వర్డ్ మరియు నిర్ధారణ సరిపోలడం లేదు."
            : "New password and confirmation do not match.";
        showAlert(msg, "error");
        window.voiceHelper.speak(msg, { force: true });
        return;
      }

      try {
        const res = await api("/api/auth/forgot-password/reset", {
          method: "POST",
          body: {
            role: state.selectedRole,
            phone: $("forgotPhone").value,
            otp: $("forgotOtp").value,
            new_password: newPw,
          },
        });
        const msg = getMsg(res);
        window.voiceHelper.speak(msg, { force: true });
        $("loginPhone").value = $("forgotPhone").value;
        $("forgotOtp").value = "";
        $("forgotNewPw").value = "";
        $("forgotConfirmPw").value = "";
        setAuthMode("login");
        showAlert(msg, "success");
      } catch (err) {
        showAlert(err.message, "error");
        window.voiceHelper.speak(err.message, { force: true });
      }
    });

    // Logout
    $("btnLogout").addEventListener("click", async () => {
      await api("/api/auth/logout", { method: "POST" }).catch(() => {});
      localStorage.removeItem(TOKEN_KEY);
      state.user = null;
      state.feasibilityData = null;
      state.wsTab = "onboarding";
      showView("entry");
      const bye =
        state.lang === "te"
          ? "మీరు విజయవంతంగా లాగ్ అవుట్ అయ్యారు."
          : "You have logged out successfully.";
      window.voiceHelper.speak(bye, { force: false });
    });

    // Phase 2 Workspace Tabs (announce contextual guide on every tab click)
    document.querySelectorAll(".ws-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        setWorkspaceTab(btn.getAttribute("data-ws-tab"), { announce: true });
      });
    });

    // Multi-select chip pickers for Onboarding
    document.querySelectorAll(".chip-picker").forEach((picker) => {
      const targetId = picker.getAttribute("data-target");
      const inputEl = $(targetId);
      if (!inputEl) return;

      picker.querySelectorAll(".pick-chip").forEach((chip) => {
        chip.addEventListener("click", () => {
          const val = chip.getAttribute("data-val");
          const list = inputEl.value
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean);
          const idx = list.findIndex((item) => item.toLowerCase() === val.toLowerCase());
          if (idx >= 0) {
            list.splice(idx, 1);
          } else {
            list.push(val);
          }
          inputEl.value = list.join(", ");
          syncChipsForInput(targetId);
        });
      });

      inputEl.addEventListener("input", () => syncChipsForInput(targetId));
    });

    $("btnSpeakWeaverProfile").addEventListener("click", () => {
      window.voiceHelper.speakKey("speakWeaverGuide", { force: true });
    });

    async function saveWeaverProfile(andAnalyze = false) {
      hideDashAlert();
      try {
        const res = await api("/api/weaver/onboarding", {
          method: "POST",
          body: {
            loom_type: $("wvLoomType").value,
            location: $("wvLocation").value,
            materials: $("wvMaterials").value,
            colours_available: $("wvColours").value,
            skills: $("wvSkills").value,
            budget: Number($("wvBudget").value || 0),
            production_capacity: Number($("wvCapacity").value || 0),
          },
        });
        state.user = res.user;
        renderDashboard();
        const msg = getMsg(res);
        showDashAlert(msg, "success");
        window.voiceHelper.speak(msg, { force: false });
        if (andAnalyze) {
          setWorkspaceTab("feasibility");
          await runFeasibilityAnalysis();
        }
      } catch (err) {
        showDashAlert(err.message, "error");
        window.voiceHelper.speak(err.message, { force: true });
      }
    }

    $("formWeaverOnboarding").addEventListener("submit", async (e) => {
      e.preventDefault();
      await saveWeaverProfile(false);
    });

    $("btnSaveAndAnalyze").addEventListener("click", async () => {
      await saveWeaverProfile(true);
    });

    $("formTailorOnboarding").addEventListener("submit", async (e) => {
      e.preventDefault();
      hideDashAlert();
      try {
        const res = await api("/api/tailor/onboarding", {
          method: "POST",
          body: {
            services: $("tlServices").value,
            experience_years: Number($("tlExperience").value || 0),
            location: $("tlLocation").value,
            portfolio_url: $("tlPortfolio").value,
          },
        });
        state.user = res.user;
        renderDashboard();
        const msg = getMsg(res);
        showDashAlert(msg, "success");
        window.voiceHelper.speak(msg, { force: false });
      } catch (err) {
        showDashAlert(err.message, "error");
        window.voiceHelper.speak(err.message, { force: true });
      }
    });

    $("formCustomerOnboarding").addEventListener("submit", async (e) => {
      e.preventDefault();
      hideDashAlert();
      try {
        const res = await api("/api/customer/onboarding", {
          method: "POST",
          body: {
            preferences: $("cuPreferences").value,
            measurements: {
              height_cm: Number($("cuHeight").value || 0) || null,
              fit_style: $("cuFit").value,
            },
          },
        });
        state.user = res.user;
        renderDashboard();
        const msg = getMsg(res);
        showDashAlert(msg, "success");
        window.voiceHelper.speak(msg, { force: false });
      } catch (err) {
        showDashAlert(err.message, "error");
        window.voiceHelper.speak(err.message, { force: true });
      }
    });

    document.querySelectorAll("#marketCategoryFilters .filter-pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        state.marketCategory = pill.getAttribute("data-cat");
        document
          .querySelectorAll("#marketCategoryFilters .filter-pill")
          .forEach((p) => p.classList.toggle("active", p === pill));
        loadMarketIntelligence();
      });
    });

    $("btnRunFeasibility").addEventListener("click", runFeasibilityAnalysis);

    // ==================== MODULES 4-14 EVENT HANDLERS ====================
    // Module 4: AI Design Generation
    $("formDesignGen").addEventListener("submit", async (e) => {
      e.preventDefault();
      hideDashAlert();
      try {
        const res = await api("/api/designs/generate", {
          method: "POST",
          body: {
            prompt: $("dsPrompt").value,
            category: $("dsCategory").value,
            colour_palette: $("dsColours").value,
            motif: $("dsMotif").value,
            border_style: $("dsBorder").value,
            parent_design_id: $("dsParentId").value || null,
          },
        });
        $("dsParentId").value = "";
        $("btnCancelModify").classList.add("hidden");
        showDashAlert(getMsg(res), "success");
        window.voiceHelper.speak(getMsg(res), { force: false });
        await loadDesignGallery();
      } catch (err) {
        showDashAlert(err.message, "error");
      }
    });

    $("btnCancelModify").addEventListener("click", () => {
      $("dsParentId").value = "";
      $("btnCancelModify").classList.add("hidden");
    });

    // Module 5: Pricing & Production Guidance
    $("formPricing").addEventListener("submit", async (e) => {
      e.preventDefault();
      hideDashAlert();
      try {
        const res = await api("/api/pricing/guidance", {
          method: "POST",
          body: {
            category: $("prCategory").value,
            material: $("prMaterial").value,
            raw_material_cost: Number($("prRawCost").value || 0),
            weaving_hours: Number($("prHours").value || 1),
            hourly_labour_rate: Number($("prRate").value || 0),
            target_margin_pct: Number($("prMargin").value || 25),
          },
        });
        const cb = res.cost_breakdown;
        const pg = res.pricing_guidance;
        const mb = res.market_benchmark;
        const pr = res.production_guidance;
        const box = $("pricingResultBox");
        box.classList.remove("hidden");
        box.innerHTML = `
          <div><strong>${state.lang === "te" ? "అంచనా ఉత్పత్తి ఖర్చు:" : "Est. Production Cost:"}</strong> ₹${cb.total_production_cost.toLocaleString("en-IN")} (Material ₹${cb.raw_material_cost} + Labour ₹${cb.labour_cost} + Dye/Loom ₹${cb.dye_cost + cb.loom_overhead})</div>
          <div><strong>${state.lang === "te" ? "సూచించిన అమ్మకపు ధర:" : "Suggested Selling Price:"}</strong> ₹${pg.suggested_selling_price.toLocaleString("en-IN")} (Range ₹${pg.conservative_price.toLocaleString("en-IN")} – ₹${pg.premium_price.toLocaleString("en-IN")})</div>
          <div><strong>${state.lang === "te" ? "మార్కెట్ సగటు:" : "Market Benchmark Avg:"}</strong> ₹${mb.market_avg_price.toLocaleString("en-IN")} | <strong>Recommended Qty:</strong> ${pr.recommended_quantity} units</div>
          <div class="market-meta-line">${state.lang === "te" ? res.disclaimer_te : res.disclaimer_en}</div>
        `;
      } catch (err) {
        showDashAlert(err.message, "error");
      }
    });

    // Module 6: Smart Loom Audio & Camera
    function fileToBase64(file) {
      return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result);
        reader.onerror = reject;
        reader.readAsDataURL(file);
      });
    }

    async function runLoomAudio(payload) {
      try {
        const res = await api("/api/loom/audio", { method: "POST", body: payload });
        const box = $("loomAudioResult");
        box.classList.remove("hidden");
        box.innerHTML = `
          <div><strong>${res.anomaly_detected ? "⚠️ Anomaly Detected" : "✅ Healthy Rhythm"}:</strong> ${res.condition_label} (${Math.round(res.confidence * 100)}%)</div>
          <div>${state.lang === "te" ? res.guidance_te : res.guidance}</div>
          <div class="market-meta-line">RMS: ${res.metrics.rms_level} | Crest: ${res.metrics.crest_factor} | High-Freq Ratio: ${res.metrics.high_freq_energy_ratio}</div>
          <div class="market-meta-line">${res.hardware_notice}</div>
        `;
        window.voiceHelper.speak(state.lang === "te" ? res.guidance_te : res.guidance, { force: false });
        await loadLoomHistory();
      } catch (err) {
        showDashAlert(err.message, "error");
      }
    }

    $("btnAnalyzeWavFile").addEventListener("click", async () => {
      const f = $("loomAudioFile").files[0];
      if (!f) return showDashAlert("Select a .wav file or use sample buttons.", "error");
      const b64 = await fileToBase64(f);
      await runLoomAudio({ audio_base64: b64, filename: f.name });
    });
    $("btnSampleNormalWav").addEventListener("click", () => runLoomAudio({ sample_mode: "normal" }));
    $("btnSampleAnomalyWav").addEventListener("click", () => runLoomAudio({ sample_mode: "anomaly" }));

    async function runLoomCamera(payload) {
      try {
        const res = await api("/api/loom/camera", { method: "POST", body: payload });
        const box = $("loomCameraResult");
        box.classList.remove("hidden");
        box.innerHTML = `
          <img src="${res.media_url}" class="loom-img" alt="AR Loom Inspection" />
          <div><strong>${res.condition_label}</strong> (${Math.round(res.confidence * 100)}%)</div>
          <div>${state.lang === "te" ? res.guidance_te : res.guidance}</div>
        `;
        await loadLoomHistory();
      } catch (err) {
        showDashAlert(err.message, "error");
      }
    }

    $("btnInspectLoomImage").addEventListener("click", async () => {
      const f = $("loomImageFile").files[0];
      if (!f) return showDashAlert("Choose an image or click Reference Frame Test.", "error");
      const b64 = await fileToBase64(f);
      await runLoomCamera({ image_base64: b64, filename: f.name });
    });
    $("btnInspectSampleLoom").addEventListener("click", () => runLoomCamera({}));

    // Modules 7 & 9: Tailor Matching & Cutting Optimization
    $("formTailorMatch").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const res = await api("/api/tailor/match", {
          method: "POST",
          body: {
            material: $("tmMaterial").value,
            fabric_length_cm: Number($("tmLength").value || 250),
            alteration_request: $("tmAlteration").value,
          },
        });
        const box = $("tailorMatchResult");
        box.classList.remove("hidden");
        box.innerHTML = `
          <div><strong>Recommended Garments:</strong> ${res.recommended_garments.join(", ")}</div>
          <div><strong>Lining & Needle:</strong> ${res.lining_advice} (${res.needle_spec})</div>
          <div><strong>Tailoring Steps:</strong><ul>${res.structured_instructions.map((s) => `<li>${s}</li>`).join("")}</ul></div>
        `;
      } catch (err) {
        showDashAlert(err.message, "error");
      }
    });

    async function runSynchronizedCuttingAndVirtualFit() {
      const measurements = {
        height_cm: Number($("cutHeight").value || 165),
        chest_cm: Number($("cutChest").value || 92),
        waist_cm: Number($("cutWaist").value || 76),
        hip_cm: Number($("cutHip").value || 98),
        shoulder_cm: Number($("cutShoulder").value || 40),
      };
      const colourHex = $("cutColourHex").value || "#0f766e";
      const borderHex = $("cutBorderHex").value || "#d97706";
      const garmentType = $("cutGarment").value;

      const [cutRes, fitRes] = await Promise.all([
        api("/api/tailor/cutting-optimize", {
          method: "POST",
          body: {
            garment_type: garmentType,
            fabric_width_cm: Number($("cutWidth").value || 112),
            fabric_length_cm: Number($("cutLength").value || 250),
            allow_rotation: $("cutAllowRotate").checked,
            measurements,
            colour_hex: colourHex,
            border_hex: borderHex,
          },
        }),
        api("/api/virtual-fitting/preview", {
          method: "POST",
          body: {
            garment_style: garmentType,
            colour_hex: colourHex,
            border_hex: borderHex,
            measurements,
          },
        }),
      ]);

      const piecesHtml = (cutRes.pieces_used || [])
        .map(
          (p) =>
            `<span class="factor-tag-ok">${p.name}: ${p.width_cm}×${p.height_cm}cm (×${p.qty || 1})</span>`
        )
        .join("");

      const box = $("cuttingResultBox");
      box.classList.remove("hidden");
      box.innerHTML = `
        <div><strong>${state.lang === "te" ? "వినియోగం" : "Utilization"}:</strong> ${cutRes.utilization_pct}% &nbsp;|&nbsp; <strong>${state.lang === "te" ? "వృథా" : "Waste"}:</strong> ${cutRes.waste_pct}% &nbsp;|&nbsp; <strong>${state.lang === "te" ? "వాడిన పొడవు" : "Used Length"}:</strong> ${cutRes.used_length_cm} cm (${cutRes.placed_count}/${cutRes.total_pieces})</div>
        <div class="factor-tags">${piecesHtml}</div>
        <div class="two-col-grid" style="align-items:center;">
          <div>${cutRes.svg_preview}</div>
          <div style="text-align:center;">
            <img src="${fitRes.preview_url}" class="avatar-img" style="max-width:210px;" alt="Synced Virtual Fit" />
            <div class="market-meta-line" style="margin-top:6px;">${state.lang === "te" ? "సరిపోలిన వర్చువల్ ఫిట్" : "Synchronized Virtual Fit"} (${garmentType}: ${measurements.chest_cm}/${measurements.waist_cm}/${measurements.hip_cm} cm)</div>
          </div>
        </div>
      `;
    }

    $("formCuttingOpt").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await runSynchronizedCuttingAndVirtualFit();
      } catch (err) {
        showDashAlert(err.message, "error");
      }
    });
    window.__runTailorCutSync = runSynchronizedCuttingAndVirtualFit;

    // Module 8: Real-Time 3D Virtual Fitting Avatar + Instant Pattern/Measurement Sync
    let avatar3DEngine = null;
    let cachedMpProductsForPattern = null;

    function _getVfMeasurements() {
      return {
        height_cm: Number($("vfHeight").value || 165),
        chest_cm: Number($("vfChest").value || 92),
        waist_cm: Number($("vfWaist").value || 76),
        hip_cm: Number($("vfHip").value || 98),
        shoulder_cm: Number($("vfShoulder").value || 40),
      };
    }

    function _syncMeasurementBadges() {
      const pairs = [
        ["vfHeight", "vfHeightRange", "vfHeightVal"],
        ["vfChest", "vfChestRange", "vfChestVal"],
        ["vfWaist", "vfWaistRange", "vfWaistVal"],
        ["vfHip", "vfHipRange", "vfHipVal"],
        ["vfShoulder", "vfShoulderRange", "vfShoulderVal"],
      ];
      pairs.forEach(([numId, rngId, lblId]) => {
        const val = $(numId) ? $(numId).value : "";
        if ($(rngId)) $(rngId).value = val;
        if ($(lblId)) $(lblId).textContent = val;
      });
    }

    async function _renderPatternMatchedDesigns() {
      const grid = $("vfPatternDesignsGrid");
      if (!grid || !window.buildHandloomPatternSwatch) return;
      const patternName = $("vfPattern") ? $("vfPattern").value : "Pochampally Diamond Ikat";
      const garmentStyle = $("vfStyle") ? $("vfStyle").value : "Pochampally Silk Saree";
      const primaryHex = $("vfColour") ? $("vfColour").value : "#0f766e";
      const borderHex = $("vfBorderColour") ? $("vfBorderColour").value : "#d97706";
      const isTe = state.lang === "te";

      if (!cachedMpProductsForPattern) {
        try {
          const mp = await api("/api/marketplace/products");
          cachedMpProductsForPattern = mp.products || [];
        } catch (_e) {
          cachedMpProductsForPattern = [];
        }
      }

      const patKey = patternName.toLowerCase().split(" ")[0];
      const catalogMatches = cachedMpProductsForPattern
        .filter((p) =>
          `${p.pattern || ""} ${p.motif || ""} ${p.name || ""} ${p.category || ""}`
            .toLowerCase()
            .includes(patKey)
        )
        .slice(0, 2);

      const presetsByPattern = {
        "Pochampally Diamond Ikat": [
          { title: "Telia Crimson & Gold Ikat", title_te: "తెలియా క్రిమ్సన్ & గోల్డ్ ఇక్కత్", c: "#9f1239", b: "#d97706", style: "Pochampally Silk Saree" },
          { title: "Peacock Teal & Temple Zari", title_te: "నెమలి నీలం & ఆలయ జరీ", c: "#0f766e", b: "#ca8a04", style: "Handloom Kurta" },
          { title: "Midnight Indigo Double Ikat", title_te: "ఇండిగో డబుల్ ఇక్కత్", c: "#312e81", b: "#e11d48", style: "Tailored Blouse" },
        ],
        "Temple Zari Border": [
          { title: "Gadwal Emerald Temple Border", title_te: "గద్వాల్ పచ్చ ఆలయ బార్డర్", c: "#047857", b: "#d97706", style: "Gadwal Zari Saree" },
          { title: "Bridal Maroon Korvai Temple", title_te: "వధువు మెరూన్ కోర్వై", c: "#7f1d1d", b: "#f59e0b", style: "Lehenga Choli" },
          { title: "Royal Mustard & Silk Zari", title_te: "పసుపు & పట్టు జరీ", c: "#b45309", b: "#881337", style: "Tailored Blouse" },
        ],
        "Lotus Floral Jaal": [
          { title: "Rose Crimson Lotus Jaal", title_te: "క్రిమ్సన్ తామరపూల జాల్", c: "#be123c", b: "#eab308", style: "Anarkali Gown" },
          { title: "Forest Green Floral Weave", title_te: "ఆకుపచ్చ పూల నేత", c: "#166534", b: "#d97706", style: "Gadwal Zari Saree" },
          { title: "Deep Plum Lotus Silk", title_te: "ప్లమ్ తామరపూల పట్టు", c: "#581c87", b: "#f59e0b", style: "Tailored Blouse" },
        ],
        "Kanjeevaram Peacock Butti": [
          { title: "Bridal Kanjeevaram Red & Gold", title_te: "కంచిపట్టు ఎరుపు & బంగారం", c: "#991b1b", b: "#f59e0b", style: "Gadwal Zari Saree" },
          { title: "Mayura Teal Peacock Butti", title_te: "మయూర నీలం నెమలి బుట్టి", c: "#0f766e", b: "#b91c1c", style: "Lehenga Choli" },
          { title: "Purple Zari Peacock Motif", title_te: "పర్పుల్ నెమలి బుట్టి", c: "#6b21a8", b: "#d97706", style: "Tailored Blouse" },
        ],
        "Mangalagiri Checks & Stripes": [
          { title: "Pastel Sage Mangalagiri Checks", title_te: "మంగళగిరి గీతల నేత", c: "#115e59", b: "#b45309", style: "Handloom Kurta" },
          { title: "Terracotta Dobby Checks", title_te: "టెర్రకోట డోబీ చెక్స్", c: "#9a3412", b: "#ca8a04", style: "Tailored Blouse" },
          { title: "Navy Indigo Handloom Checks", title_te: "నీలిమందు చేనేత చెక్స్", c: "#1e3a8a", b: "#d97706", style: "Handloom Kurta" },
        ],
        "Kalamkari Heritage Print": [
          { title: "Srikalahasti Indigo Creeper", title_te: "శ్రీకాళహస్తి కలంకారీ తీగ", c: "#312e81", b: "#d97706", style: "Anarkali Gown" },
          { title: "Earthy Maroon Kalamkari", title_te: "మెరూన్ కలంకారీ శైలి", c: "#7f1d1d", b: "#ca8a04", style: "Handloom Kurta" },
          { title: "Olive Gold Heritage Creeper", title_te: "ఆలివ్ గోల్డ్ కలంకారీ", c: "#3f6212", b: "#b45309", style: "Pochampally Silk Saree" },
        ],
      };

      const cardsData = [
        {
          title: `${patternName} (${isTe ? "ప్రస్తుత కస్టమ్" : "Active Custom"})`,
          title_te: `${patternName} (ప్రస్తుత రంగులు)`,
          c: primaryHex,
          b: borderHex,
          style: garmentStyle,
          badge: isTe ? "ప్రస్తుత 3D" : "Active on 3D",
        },
        ...(presetsByPattern[patternName] || presetsByPattern["Pochampally Diamond Ikat"]),
      ];

      grid.innerHTML = "";
      cardsData.forEach((item) => {
        const swatchUrl = window.buildHandloomPatternSwatch(patternName, item.c, item.b, 260).toDataURL("image/png");
        const card = document.createElement("article");
        card.className = "market-card";
        card.innerHTML = `
          <div style="display:flex;gap:12px;align-items:center;">
            <img src="${swatchUrl}" alt="${item.title}" style="width:86px;height:86px;object-fit:cover;border-radius:10px;border:1px solid var(--border);flex-shrink:0;" />
            <div style="flex:1;min-width:0;">
              <span class="market-cat-tag">${item.badge || patternName}</span>
              <h4 style="margin:4px 0;">${isTe && item.title_te ? item.title_te : item.title}</h4>
              <div class="market-meta-line">${item.style}</div>
              <button type="button" class="btn-secondary btn-sm vf-apply-design-btn" style="margin-top:6px;">
                ${isTe ? "3D పై చూడండి" : "Apply to 3D Try-On"}
              </button>
            </div>
          </div>
        `;
        card.querySelector(".vf-apply-design-btn").addEventListener("click", () => {
          $("vfColour").value = item.c;
          $("vfBorderColour").value = item.b;
          const styleOpt = Array.from($("vfStyle").options).find((o) => o.value === item.style);
          if (styleOpt) $("vfStyle").value = item.style;
          initOrRefreshVirtualFit3D(true);
        });
        grid.appendChild(card);
      });

      catalogMatches.forEach((p) => {
        const card = document.createElement("article");
        card.className = "market-card";
        card.innerHTML = `
          <div style="display:flex;gap:12px;align-items:center;">
            ${p.image_url ? `<img src="${p.image_url}" alt="${p.name}" style="width:86px;height:86px;object-fit:cover;border-radius:10px;border:1px solid var(--border);flex-shrink:0;" />` : ""}
            <div style="flex:1;min-width:0;">
              <span class="market-cat-tag">${isTe ? "స్టోర్ వస్త్రం" : "Weaver Catalog"} • ₹${Number(p.price).toLocaleString("en-IN")}</span>
              <h4 style="margin:4px 0;">${isTe && p.name_te ? p.name_te : p.name}</h4>
              <div class="market-meta-line">${p.material} • ${p.pattern || patternName}</div>
              <button type="button" class="btn-secondary btn-sm vf-apply-cat-btn" style="margin-top:6px;">
                ${isTe ? "3D పై చూడండి" : "Try Fabric in 3D"}
              </button>
            </div>
          </div>
        `;
        card.querySelector(".vf-apply-cat-btn").addEventListener("click", () => {
          const pal = (p.colour_palette || "").toLowerCase();
          if (pal.includes("crimson") || pal.includes("red")) $("vfColour").value = "#9f1239";
          else if (pal.includes("emerald") || pal.includes("green")) $("vfColour").value = "#047857";
          else if (pal.includes("indigo") || pal.includes("blue")) $("vfColour").value = "#312e81";
          else if (pal.includes("teal")) $("vfColour").value = "#0f766e";
          $("vfBorderColour").value = "#d97706";
          initOrRefreshVirtualFit3D(true);
        });
        grid.appendChild(card);
      });
    }

    function initOrRefreshVirtualFit3D(refreshDesigns = true) {
      const canvas = $("avatar3dCanvas");
      if (!canvas || !window.Avatar3DEngine) return;
      _syncMeasurementBadges();
      const measurements = _getVfMeasurements();
      const opts = {
        garmentStyle: $("vfStyle") ? $("vfStyle").value : "Pochampally Silk Saree",
        pattern: $("vfPattern") ? $("vfPattern").value : "Pochampally Diamond Ikat",
        colourHex: $("vfColour") ? $("vfColour").value : "#0f766e",
        borderHex: $("vfBorderColour") ? $("vfBorderColour").value : "#d97706",
        measurements,
      };
      if (!avatar3DEngine) {
        avatar3DEngine = new window.Avatar3DEngine(canvas, opts);
      } else {
        avatar3DEngine.update(opts);
      }

      const specs = $("vfLiveFitSpecs");
      if (specs) {
        const isTe = state.lang === "te";
        const easeChest = (measurements.chest_cm + 4).toFixed(0);
        const easeWaist = (measurements.waist_cm + 3).toFixed(0);
        specs.innerHTML = isTe
          ? `${opts.garmentStyle} • ${opts.pattern} | కొలతలు: ఎత్తు ${measurements.height_cm} / ఛాతీ ${measurements.chest_cm} (+4cm ఈజ్: ${easeChest}) / నడుము ${measurements.waist_cm} (+3cm: ${easeWaist}) / తుంటి ${measurements.hip_cm} / భుజం ${measurements.shoulder_cm} సెం.మీ`
          : `${opts.garmentStyle} • ${opts.pattern} | Measurements: H ${measurements.height_cm} / Chest ${measurements.chest_cm} (Finished: ${easeChest}) / Waist ${measurements.waist_cm} (${easeWaist}) / Hip ${measurements.hip_cm} / Shoulder ${measurements.shoulder_cm} cm`;
      }
      if (refreshDesigns) {
        _renderPatternMatchedDesigns();
      }
    }

    // Bind paired range sliders & numeric measurement inputs for instant 3D preview
    [
      ["vfHeight", "vfHeightRange"],
      ["vfChest", "vfChestRange"],
      ["vfWaist", "vfWaistRange"],
      ["vfHip", "vfHipRange"],
      ["vfShoulder", "vfShoulderRange"],
    ].forEach(([numId, rngId]) => {
      const numEl = $(numId);
      const rngEl = $(rngId);
      if (rngEl && numEl) {
        rngEl.addEventListener("input", () => {
          numEl.value = rngEl.value;
          initOrRefreshVirtualFit3D(false);
        });
        numEl.addEventListener("input", () => {
          rngEl.value = numEl.value;
          initOrRefreshVirtualFit3D(false);
        });
      }
    });

    ["vfColour", "vfBorderColour"].forEach((id) => {
      if ($(id)) {
        $(id).addEventListener("input", () => initOrRefreshVirtualFit3D(true));
      }
    });
    ["vfStyle", "vfPattern"].forEach((id) => {
      if ($(id)) {
        $(id).addEventListener("change", () => initOrRefreshVirtualFit3D(true));
      }
    });

    document.querySelectorAll("#vfQuickPalettes button").forEach((btn) => {
      btn.addEventListener("click", () => {
        $("vfColour").value = btn.getAttribute("data-c");
        $("vfBorderColour").value = btn.getAttribute("data-b");
        initOrRefreshVirtualFit3D(true);
      });
    });

    document.querySelectorAll(".vf-cam-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll(".vf-cam-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        if (avatar3DEngine) avatar3DEngine.setViewPreset(btn.getAttribute("data-cam"));
      });
    });

    $("formVirtualFit").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        initOrRefreshVirtualFit3D(true);
        const res = await api("/api/virtual-fitting/preview", {
          method: "POST",
          body: {
            garment_style: $("vfStyle").value,
            pattern: $("vfPattern").value,
            colour_hex: $("vfColour").value,
            border_hex: $("vfBorderColour").value,
            measurements: _getVfMeasurements(),
          },
        });
        const body = $("avatarPreviewBody");
        body.innerHTML = `
          <img src="${res.preview_url}" class="avatar-img" style="max-width:260px;" alt="HD Virtual Try-On Snapshot" />
          <div><strong>${res.garment_style} • ${res.pattern || $("vfPattern").value}</strong></div>
          <div class="market-meta-line">${state.lang === "te" ? res.limitations_te : res.limitations_en}</div>
        `;
        showDashAlert(
          state.lang === "te" ? "3D వర్చువల్ ఫిట్టింగ్ HD స్నాప్‌షాట్ సిద్ధమైంది!" : "HD Virtual Try-On snapshot saved!",
          "success"
        );
      } catch (err) {
        showDashAlert(err.message, "error");
      }
    });
    window.__refreshTailor3DFit = () => initOrRefreshVirtualFit3D(true);

    // Module 10: Storefront Search, Sort, Category Pills, Voice Search & Checkout
    $("btnMpSearch").addEventListener("click", loadMarketplace);
    $("mpSortSelect").addEventListener("change", loadMarketplace);
    $("mpCategorySelect").addEventListener("change", () => {
      const val = $("mpCategorySelect").value;
      document.querySelectorAll("#shopQuickCats .filter-pill").forEach((p) => {
        p.classList.toggle("active", p.getAttribute("data-cat") === val);
      });
      loadMarketplace();
    });
    document.querySelectorAll("#shopQuickCats .filter-pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        const cat = pill.getAttribute("data-cat");
        $("mpCategorySelect").value = cat;
        document.querySelectorAll("#shopQuickCats .filter-pill").forEach((p) => p.classList.toggle("active", p === pill));
        loadMarketplace();
      });
    });
    $("btnSpeakShopGuide").addEventListener("click", () => {
      window.voiceHelper.speak(t("speakShopWelcome"), { force: true });
    });
    $("btnCustomerQuickCart").addEventListener("click", () => setWorkspaceTab("cart", { announce: true }));
    if ($("btnHeroTailoring")) {
      $("btnHeroTailoring").addEventListener("click", () => {
        setWorkspaceTab("customer_tailoring", { announce: true });
      });
    }
    $("btnVoiceShopSearch").addEventListener("click", () => {
      window.voiceHelper.listen({
        onResult: (spoken) => {
          $("mpSearchInput").value = spoken;
          loadMarketplace();
        },
      });
    });
    $("btnClosePdModal").addEventListener("click", () => {
      $("productDetailModal").classList.add("hidden");
    });
    $("productDetailModal").addEventListener("click", (e) => {
      if (e.target === $("productDetailModal")) $("productDetailModal").classList.add("hidden");
    });
    $("btnSpeakCartSummary").addEventListener("click", () => {
      const msg =
        state.lang === "te"
          ? `మీ షాపింగ్ బ్యాగ్‌లో ${state.cartData.item_count} వస్తువులు ఉన్నాయి. మొత్తం ధర ${state.cartData.subtotal} రూపాయలు.`
          : `Your shopping bag has ${state.cartData.item_count} items with a subtotal of ₹${state.cartData.subtotal}.`;
      window.voiceHelper.speak(msg, { force: true });
    });
    // Payment Method Details Switching + Formatting + Validation (COD / UPI / Card)
    function _detectCardNetwork(digits) {
      if (digits.startsWith("4")) return "Visa";
      if (/^5[1-5]/.test(digits) || /^2[2-7]/.test(digits)) return "Mastercard";
      if (/^(60|65|81|82|508)/.test(digits)) return "RuPay";
      return "Debit / Credit Card";
    }

    function _syncPaymentDetailPanels(announce = false) {
      const checked = document.querySelector('input[name="payMethod"]:checked');
      const val = checked ? checked.value : "COD";
      const isUpi = val.toLowerCase().includes("upi");
      const isCard = val.toLowerCase().includes("card");
      const isCod = !isUpi && !isCard;

      if ($("payPanelCod")) $("payPanelCod").classList.toggle("hidden", !isCod);
      if ($("payPanelUpi")) $("payPanelUpi").classList.toggle("hidden", !isUpi);
      if ($("payPanelCard")) $("payPanelCard").classList.toggle("hidden", !isCard);

      if (isCod && $("codPhone") && !$("codPhone").value && state.user && state.user.phone) {
        $("codPhone").value = state.user.phone;
      }
      if (isCard && $("cardHolder") && !$("cardHolder").value && state.user && state.user.name) {
        $("cardHolder").value = state.user.name.toUpperCase();
      }

      if (announce) {
        const isTe = state.lang === "te";
        const hint = isUpi
          ? isTe
            ? "యూపీఐ యాప్ మరియు మీ యూపీఐ ఐడి నమోదు చేసి తనిఖీ నొక్కండి."
            : "Select your UPI app and verify your UPI ID."
          : isCard
          ? isTe
            ? "కార్డ్ రకం, పేరు, 16 అంకెల కార్డ్ నంబర్, గడువు మరియు సీవీవీ నమోదు చేయండి."
            : "Enter your cardholder name, 16-digit card number, expiry, and CVV."
          : isTe
          ? "క్యాష్ ఆన్ డెలివరీ కోసం కాంటాక్ట్ ఫోన్ మరియు డెలివరీ సమయం ఎంచుకోండి."
          : "Confirm your contact phone and preferred delivery slot for Cash on Delivery.";
        window.voiceHelper.speak(hint, { force: false });
      }
    }

    document.querySelectorAll('input[name="payMethod"]').forEach((r) => {
      r.addEventListener("change", () => _syncPaymentDetailPanels(true));
    });

    if ($("btnVerifyUpi")) {
      $("btnVerifyUpi").addEventListener("click", () => {
        const uid = ($("upiId").value || "").trim();
        const st = $("upiVerifyStatus");
        const isTe = state.lang === "te";
        if (/^[A-Za-z0-9._-]{2,}@[A-Za-z]{2,}$/.test(uid)) {
          st.style.color = "var(--teal)";
          st.textContent = isTe
            ? `✓ ధృవీకరించబడింది: ${$("upiApp").value} (${uid})`
            : `✓ Verified Handle: ${$("upiApp").value} (${uid})`;
        } else {
          st.style.color = "var(--burgundy)";
          st.textContent = isTe
            ? "✕ దయచేసి సరైన యూపీఐ ఐడి (ఉదా: name@ybl) నమోదు చేయండి."
            : "✕ Enter a valid UPI ID (e.g., name@ybl or mobile@okaxis).";
        }
      });
    }

    if ($("cardNumber")) {
      $("cardNumber").addEventListener("input", (e) => {
        const digits = e.target.value.replace(/\D/g, "").slice(0, 16);
        e.target.value = digits.replace(/(\d{4})(?=\d)/g, "$1 ");
        if ($("cardNetworkBadge")) {
          $("cardNetworkBadge").textContent = digits.length >= 2 ? _detectCardNetwork(digits) : "RuPay / Visa / Mastercard";
        }
      });
    }

    if ($("cardExpiry")) {
      $("cardExpiry").addEventListener("input", (e) => {
        const digits = e.target.value.replace(/\D/g, "").slice(0, 4);
        e.target.value = digits.length > 2 ? `${digits.slice(0, 2)}/${digits.slice(2)}` : digits;
      });
    }

    $("formCheckout").addEventListener("submit", async (e) => {
      e.preventDefault();
      hideDashAlert();
      const payEl = document.querySelector('input[name="payMethod"]:checked');
      const payMethod = payEl ? payEl.value : "COD";
      const isUpi = payMethod.toLowerCase().includes("upi");
      const isCard = payMethod.toLowerCase().includes("card");
      const selTailor = $("chkTailorSelect") ? $("chkTailorSelect").value : "";
      const notes = $("chkTailorNotes") ? $("chkTailorNotes").value : "";
      const isTe = state.lang === "te";

      let paymentDetails = {};
      if (isUpi) {
        const upiId = ($("upiId") ? $("upiId").value : "").trim();
        if (!/^[A-Za-z0-9._-]{2,}@[A-Za-z]{2,}$/.test(upiId)) {
          const msg = isTe ? "దయచేసి సరైన యూపీఐ ఐడి నమోదు చేయండి (ఉదా: name@ybl)." : "Please enter a valid UPI ID (e.g., name@ybl).";
          showDashAlert(msg, "error");
          window.voiceHelper.speak(msg, { force: true });
          return;
        }
        paymentDetails = {
          upi_app: $("upiApp") ? $("upiApp").value : "PhonePe",
          upi_id: upiId,
        };
      } else if (isCard) {
        const rawDigits = ($("cardNumber") ? $("cardNumber").value : "").replace(/\D/g, "");
        const holder = ($("cardHolder") ? $("cardHolder").value : "").trim();
        const expiry = ($("cardExpiry") ? $("cardExpiry").value : "").trim();
        const cvv = ($("cardCvv") ? $("cardCvv").value : "").replace(/\D/g, "");
        if (holder.length < 2 || rawDigits.length !== 16 || !/^(0[1-9]|1[0-2])\/\d{2}$/.test(expiry) || cvv.length < 3) {
          const msg = isTe
            ? "దయచేసి కార్డ్‌పై పేరు, 16 అంకెల కార్డ్ నంబర్, గడువు (MM/YY) మరియు CVV సరిగ్గా నమోదు చేయండి."
            : "Please enter valid Cardholder Name, 16-digit Card Number, Expiry (MM/YY), and CVV.";
          showDashAlert(msg, "error");
          window.voiceHelper.speak(msg, { force: true });
          return;
        }
        // Only send masked last 4 digits & network; never send full PAN or CVV over API
        paymentDetails = {
          card_type: $("cardType") ? $("cardType").value : "Debit Card",
          network: _detectCardNetwork(rawDigits),
          card_holder: holder,
          last4: rawDigits.slice(-4),
          expiry,
        };
      } else {
        const codPhone = ($("codPhone") ? $("codPhone").value : "").replace(/\D/g, "");
        if (codPhone && codPhone.length !== 10) {
          const msg = isTe ? "దయచేసి 10 అంకెల డెలివరీ కాంటాక్ట్ ఫోన్ నమోదు చేయండి." : "Please enter a valid 10-digit contact phone for COD.";
          showDashAlert(msg, "error");
          window.voiceHelper.speak(msg, { force: true });
          return;
        }
        paymentDetails = {
          phone: codPhone,
          slot: $("codSlot") ? $("codSlot").value : "Morning (9 AM - 1 PM)",
          door_mode: $("codDoorMode") ? $("codDoorMode").value : "Cash at Doorstep",
        };
      }

      try {
        const smsConsent = $("chkSmsConsent") ? $("chkSmsConsent").checked : true;
        const res = await api("/api/cart/checkout", {
          method: "POST",
          body: {
            shipping_address: $("chkAddress").value,
            payment_method: payMethod,
            payment_details: paymentDetails,
            tailor_id: selTailor || null,
            customization_notes: notes,
            sms_consent: smsConsent,
          },
        });
        const msg = getMsg(res);
        showDashAlert(msg, "success");
        if (res.sms_notification && res.sms_notification.preview) {
          showSmsToast((state.user && state.user.phone) || "", res.sms_notification.preview);
        }
        window.voiceHelper.speak(msg, { force: true });
        $("formCheckout").reset();
        if ($("chkSmsConsent") && state.user) $("chkSmsConsent").checked = state.user.sms_consent !== false;
        if ($("upiVerifyStatus")) $("upiVerifyStatus").textContent = "";
        _syncPaymentDetailPanels(false);
        await refreshCustomerBadges();
        await refreshNotificationBadge();
        state.activeTrackRef = res.tracking_id || (res.order && res.order.order_id) || "";
        setWorkspaceTab("tracking");
      } catch (err) {
        showDashAlert(err.message, "error");
        window.voiceHelper.speak(err.message, { force: true });
      }
    });
    _syncPaymentDetailPanels(false);
    if ($("chkTailorSelect")) {
      $("chkTailorSelect").addEventListener("change", renderCheckoutBill);
    }
    if ($("btnTailorMarkRead")) {
      $("btnTailorMarkRead").addEventListener("click", async () => {
        await api("/api/notifications/read-all", { method: "POST", body: {} });
        await loadTailorOrdersQueue();
        await refreshNotificationBadge();
      });
    }

    // Separate Customer Tailoring Studio Events
    $("btnSpeakTailoringGuide").addEventListener("click", () => {
      window.voiceHelper.speak(t("speakTailoringWelcome"), { force: true });
    });

    $("btnPreviewTailorFit").addEventListener("click", async () => {
      hideDashAlert();
      try {
        const res = await api("/api/virtual-fitting/preview", {
          method: "POST",
          body: {
            garment_style: $("ctGarment").value,
            colour_hex: $("ctColour").value,
            border_hex: "#d97706",
            measurements: {
              height_cm: Number($("ctHeight").value),
              chest_cm: Number($("ctChest").value),
              waist_cm: Number($("ctWaist").value),
              hip_cm: Number($("ctHip").value),
              shoulder_cm: Number($("ctShoulder").value),
            },
          },
        });
        $("ctAvatarId").value = res.avatar_id;
        const box = $("ctAvatarPreviewBox");
        box.classList.remove("hidden");
        box.innerHTML = `
          <img src="${res.preview_url}" class="avatar-img" style="max-width:210px;" alt="${res.garment_style}" />
          <div class="market-meta-line">${state.lang === "te" ? res.limitations_te : res.limitations_en}</div>
        `;
      } catch (err) {
        showDashAlert(err.message, "error");
      }
    });

    $("formCustomerTailorBook").addEventListener("submit", async (e) => {
      e.preventDefault();
      hideDashAlert();
      try {
        const res = await api("/api/tailoring/book", {
          method: "POST",
          body: {
            tailor_id: $("ctTailorId").value,
            garment_type: $("ctGarment").value,
            fabric_source: $("ctFabric").value,
            customization_notes: $("ctNotes").value,
            shipping_address: $("ctAddress").value,
            avatar_id: $("ctAvatarId").value,
            colour_hex: $("ctColour").value,
            border_hex: "#d97706",
            measurements: {
              height_cm: Number($("ctHeight").value),
              chest_cm: Number($("ctChest").value),
              waist_cm: Number($("ctWaist").value),
              hip_cm: Number($("ctHip").value),
              shoulder_cm: Number($("ctShoulder").value),
            },
          },
        });
        const msg = getMsg(res);
        showDashAlert(msg, "success");
        window.voiceHelper.speak(msg, { force: true });
        await refreshNotificationBadge();
        setWorkspaceTab("orders");
      } catch (err) {
        showDashAlert(err.message, "error");
        window.voiceHelper.speak(err.message, { force: true });
      }
    });

    $("btnToggleNewProduct").addEventListener("click", () => {
      const opening = $("formNewProduct").classList.contains("hidden");
      $("formNewProduct").classList.toggle("hidden");
      if (opening) {
        window.voiceHelper.speak(
          state.lang === "te"
            ? "కొత్త చేనేత ఉత్పత్తిని ప్రచురించడానికి పేరు, ధర మరియు నమూనా వివరాలను నమోదు చేయండి."
            : "Enter product name, category, price, and stock to publish your new handloom piece.",
          { force: false }
        );
      }
    });
    $("formNewProduct").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const res = await api("/api/marketplace/products", {
          method: "POST",
          body: {
            name: $("prdName").value,
            category: $("prdCategory").value,
            material: $("prdMaterial").value,
            price: Number($("prdPrice").value),
            stock: Number($("prdStock").value),
            colour_palette: $("prdColours").value,
            description: $("prdDesc").value,
          },
        });
        showDashAlert(getMsg(res), "success");
        $("formNewProduct").reset();
        $("formNewProduct").classList.add("hidden");
        await loadMarketplace();
      } catch (err) {
        showDashAlert(err.message, "error");
      }
    });

    // Module 12: Multi-Agent Google Gemini Orchestrator (Handloom Weaver module only — zero prompt storage)
    async function loadOrchestratorStatus() {
      const badge = $("orchEngineBadge");
      if (!badge || !state.user || state.user.role !== "weaver") return;
      try {
        const st = await api("/api/agents/runs");
        badge.textContent = st.gemini_configured
          ? "Google Gemini AI Connected"
          : "Google Gemini Ready (Local Fallback)";
        badge.title = st.gemini_configured
          ? "Connected to Google Gemini 2.0 Flash"
          : "Set GEMINI_API_KEY in .env to enable Cloud Google Gemini synthesis";
      } catch (_err) {}
    }

    const formOrch = $("formOrchestrator");
    if (formOrch) {
      formOrch.addEventListener("submit", async (e) => {
        e.preventDefault();
        const btn = $("btnRunOrchestrator");
        const box = $("orchestratorOutputBox");
        const goalText = ($("orchGoal").value || "").trim();
        if (!goalText) return;
        btn.disabled = true;
        try {
          const res = await api("/api/agents/orchestrate", {
            method: "POST",
            body: {
              goal: goalText,
              category: $("orchCategory") ? $("orchCategory").value : "",
              material: $("orchMaterial") ? $("orchMaterial").value : "",
              pattern: $("orchPattern") ? $("orchPattern").value : "",
            },
          });
          // Clear prompt immediately so it is never persisted in DOM or app state
          $("orchGoal").value = "";

          const isTe = state.lang === "te";
          const out = res.outputs || {};
          const rec = res.recommendation || {};
          const marketOut = out.MarketResearchAgent || {};
          const demandOut = out.DemandForecastingAgent || {};
          const feaOut = out.WeaverResourceAgent || {};
          const designOut = out.DesignGenerationAgent || {};
          const designObj = designOut.design || {};
          const designConcepts = Array.isArray(designOut.design_concepts) && designOut.design_concepts.length
            ? designOut.design_concepts
            : (designObj.image_url ? [designObj] : []);
          const pricingOut = out.PricingAgent || {};

          const topOpp = (marketOut.top_opportunities || [])[0] || {};
          const topFc = (demandOut.forecasts || [])[0] || {};
          const feaMatch = feaOut.top_match || {};
          const costBk = pricingOut.cost_breakdown || {};
          const priceGd = pricingOut.pricing_guidance || {};
          const planSteps = isTe
            ? (rec.production_plan_te || rec.production_plan_en || [])
            : (rec.production_plan_en || []);
          const aiProvider = res.ai_provider || rec.ai_provider || "KalaVastra Multi-Agent Engine";

          if ($("orchEngineBadge")) {
            $("orchEngineBadge").textContent = aiProvider;
          }

          const reason = isTe ? (rec.reason_te || rec.reason_en || "") : (rec.reason_en || "");
          const factorsHtml = (rec.factors || [])
            .map((f) => `<span class="factor-tag">${f}</span>`)
            .join(" ");
          const feaHeading = feaOut.onboarding_required
            ? (isTe ? "మగ్గం ప్రొఫైల్ అవసరం" : "Save Loom Profile")
            : `${feaMatch.feasibility_status || "Feasible"} (${feaMatch.score || 0}%)`;
          const feaSub = feaOut.onboarding_required
            ? (isTe ? "ఖచ్చితమైన సాధ్యత కోసం ప్రొఫైల్‌లో మగ్గం వివరాలు సేవ్ చేయండి" : "Save loom & yarn details in My Profile for exact score")
            : `${isTe ? "సరిపోలిన అవకాశాలు" : "Feasible Matches"}: ${feaOut.feasible_count || 0}`;

          box.classList.remove("hidden");
          box.innerHTML = `
            <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:18px;align-items:start;">
              <div style="background:#faf6ee;border:1px solid var(--border);border-radius:14px;padding:12px;">
                ${
                  designObj.image_url
                    ? `<img id="orchPrimaryImg" src="${designObj.image_url}" alt="AI Handloom Design Preview" style="width:100%;height:auto;border-radius:10px;display:block;box-shadow:0 8px 20px rgba(45,26,12,0.14);" />`
                    : ""
                }
                <div id="orchPrimaryTags" style="margin-top:10px;display:flex;flex-wrap:wrap;gap:6px;">
                  <span class="market-cat-tag">${designObj.category || "Saree"}</span>
                  <span class="factor-tag">${designObj.motif || "Traditional Motif"}</span>
                  <span class="factor-tag">${designObj.border_style || "Zari Border"}</span>
                </div>
                <div class="market-meta-line" style="margin-top:8px;">
                  <strong>${isTe ? "రంగులు" : "Palette"}:</strong> <span id="orchPrimaryPalette">${designObj.colour_palette || "Crimson, Turmeric Gold"}</span>
                </div>
                <div class="market-meta-line">
                  <strong>${isTe ? "నేత & పల్లు" : "Weave & Pallu"}:</strong> <span id="orchPrimaryWeave">${designObj.pattern || ""} • ${designObj.pallu_style || ""}</span>
                </div>
                <div class="market-meta-line" style="font-size:0.78rem;opacity:0.85;">
                  ${isTe ? "AI ఇంజిన్" : "AI Engine"}: ${aiProvider}
                </div>
                ${
                  designConcepts.length > 1
                    ? `<div style="margin-top:10px;">
                         <div style="font-size:0.76rem;font-weight:700;color:var(--burgundy);margin-bottom:6px;">
                           ${isTe ? "విభిన్న డిజైన్ ఎంపికలు (క్లిక్ చేసి చూడండి)" : "Diverse Design Concepts (click to preview)"}
                         </div>
                         <div id="orchConceptGallery" style="display:grid;grid-template-columns:repeat(3,1fr);gap:6px;">
                           ${designConcepts
                             .map(
                               (c, i) => `
                             <button type="button" class="orch-concept-thumb" data-idx="${i}" style="border:${i === 0 ? "2px solid #0d9488" : "1px solid var(--border)"};border-radius:8px;padding:3px;background:#fff;cursor:pointer;text-align:left;">
                               <img src="${c.image_url}" alt="${c.concept_label || c.pattern || "Design"}" style="width:100%;height:54px;object-fit:cover;border-radius:5px;display:block;" />
                               <div style="font-size:0.65rem;font-weight:600;margin-top:3px;line-height:1.15;color:#1f2937;">${c.concept_label || c.pattern || `Style ${i + 1}`}</div>
                             </button>`
                             )
                             .join("")}
                         </div>
                       </div>`
                    : ""
                }
              </div>

              <div>
                <h3 style="margin-top:0;color:var(--burgundy);">${rec.title || (isTe ? "చేనేత AI ఆర్కెస్ట్రేటర్ సిఫార్సు" : "Weaver AI Orchestrator Recommendation")}</h3>
                <p style="line-height:1.55;">${reason}</p>
                <div style="display:flex;flex-wrap:wrap;gap:6px;margin:10px 0;">${factorsHtml}</div>

                <div class="market-grid" style="grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px;margin-top:12px;">
                  <div class="summary-kpi-card" style="padding:12px;">
                    <div class="summary-kpi-label">${isTe ? "1. మార్కెట్ ఏజెంట్" : "1. Market Agent"}</div>
                    <div style="font-weight:700;margin:4px 0;">${isTe && topOpp.name_te ? topOpp.name_te : (topOpp.name || "Handloom Silk")}</div>
                    <div class="market-meta-line">+${topOpp.growth_pct || 0}% • ${topOpp.season || "Festive"}</div>
                  </div>
                  <div class="summary-kpi-card" style="padding:12px;">
                    <div class="summary-kpi-label">${isTe ? "2. డిమాండ్ ఏజెంట్" : "2. Demand Agent"}</div>
                    <div style="font-weight:700;margin:4px 0;">${topFc.next_quarter_demand || 0} ${isTe ? "యూనిట్లు" : "units / Qtr"}</div>
                    <div class="market-meta-line">${isTe ? "విశ్వాసం" : "Confidence"}: ${topFc.confidence_pct || 0}% • RMSE ${topFc.eval_rmse || 0}</div>
                  </div>
                  <div class="summary-kpi-card" style="padding:12px;">
                    <div class="summary-kpi-label">${isTe ? "3. మగ్గం సాధ్యత ఏజెంట్" : "3. Weaver Feasibility Agent"}</div>
                    <div style="font-weight:700;margin:4px 0;">${feaHeading}</div>
                    <div class="market-meta-line">${feaSub}</div>
                  </div>
                  <div class="summary-kpi-card" style="padding:12px;">
                    <div class="summary-kpi-label">${isTe ? "4. ధర ఏజెంట్" : "4. Pricing Agent"}</div>
                    <div style="font-weight:700;margin:4px 0;">₹${Number(priceGd.suggested_selling_price || 0).toLocaleString("en-IN")}</div>
                    <div class="market-meta-line">${isTe ? "అంచనా ఖర్చు" : "Est. Cost"}: ₹${Number(costBk.total_production_cost || 0).toLocaleString("en-IN")} • +₹${Number(priceGd.estimated_profit_per_unit || 0).toLocaleString("en-IN")}</div>
                  </div>
                </div>

                ${
                  planSteps.length
                    ? `<div style="margin-top:12px;padding:10px 12px;border-radius:10px;background:#f4f9f7;border:1px solid #cce3dc;">
                        <strong>${isTe ? "5. చేనేత ఉత్పత్తి ప్రణాళిక" : "5. Loom-to-Market Action Plan"}:</strong>
                        <ul style="margin:6px 0 0 18px;padding:0;line-height:1.5;">
                          ${planSteps.map((st) => `<li>${st}</li>`).join("")}
                        </ul>
                      </div>`
                    : ""
                }

                <div class="market-meta-line" style="margin-top:10px;">
                  ${isTe ? "పనిచేసిన ఏజెంట్లు" : "Coordinated Agents"}: ${(res.selected_agents || []).join(", ")} • ${res.duration_ms}ms
                </div>
                <div style="margin-top:10px;display:flex;gap:10px;flex-wrap:wrap;">
                  <button type="button" class="btn-secondary btn-sm" id="btnSpeakOrchResult">${isTe ? "🔊 వివరణ వినండి" : "🔊 Speak Summary"}</button>
                  <button type="button" class="btn-primary btn-sm" id="btnApproveOrchRun">${isTe ? "✓ సిఫార్సును ఆమోదించండి" : "✓ Acknowledge Recommendation"}</button>
                </div>
              </div>
            </div>
          `;

          box.querySelectorAll(".orch-concept-thumb").forEach((thumb) => {
            thumb.addEventListener("click", () => {
              const idx = Number(thumb.getAttribute("data-idx") || "0");
              const c = designConcepts[idx];
              if (!c) return;
              box.querySelectorAll(".orch-concept-thumb").forEach((b) => {
                b.style.border = b === thumb ? "2px solid #0d9488" : "1px solid var(--border)";
              });
              if ($("orchPrimaryImg") && c.image_url) $("orchPrimaryImg").src = c.image_url;
              if ($("orchPrimaryTags")) {
                $("orchPrimaryTags").innerHTML = `
                  <span class="market-cat-tag">${c.category || "Saree"}</span>
                  <span class="factor-tag">${c.motif || "Traditional Motif"}</span>
                  <span class="factor-tag">${c.border_style || "Zari Border"}</span>
                `;
              }
              if ($("orchPrimaryPalette")) $("orchPrimaryPalette").textContent = c.colour_palette || "";
              if ($("orchPrimaryWeave")) $("orchPrimaryWeave").textContent = `${c.pattern || ""} • ${c.pallu_style || ""}`;
            });
          });

          const speakBtn = $("btnSpeakOrchResult");
          if (speakBtn) {
            speakBtn.addEventListener("click", () => {
              if (window.voiceHelper && reason) window.voiceHelper.speak(reason, { force: true });
            });
          }
          const appBtn = $("btnApproveOrchRun");
          if (appBtn) {
            appBtn.addEventListener("click", async () => {
              const ok = await api(`/api/agents/runs/${res.run_id}/approve`, { method: "POST", body: {} });
              showDashAlert(getMsg(ok), "success");
              appBtn.disabled = true;
            });
          }
          showDashAlert(isTe ? "AI ఆర్కెస్ట్రేటర్ పూర్తయింది (ప్రాంప్ట్ సేవ్ చేయబడలేదు)." : "AI Orchestrator completed (prompt not stored).", "success");
        } catch (err) {
          showDashAlert(err.message, "error");
        } finally {
          btn.disabled = false;
        }
      });
    }

    // Module 14B: Customer Support Chat (Google Gemini AI)
    if ($("formSupportChat")) {
      $("formSupportChat").addEventListener("submit", async (e) => {
        e.preventDefault();
        const txt = ($("supportInput").value || "").trim();
        if (!txt) return;
        $("supportInput").value = "";
        await sendCustomerSupportMessage(txt);
      });
    }
    if ($("btnSupportMic")) {
      $("btnSupportMic").addEventListener("click", () => {
        window.voiceHelper.listen({
          onResult: async (spoken) => {
            if (!spoken) return;
            await sendCustomerSupportMessage(spoken);
          },
        });
      });
    }
    if ($("btnClearSupportChat")) {
      $("btnClearSupportChat").addEventListener("click", async () => {
        const res = await api("/api/support/clear", { method: "POST", body: {} });
        showDashAlert(getMsg(res), "success");
        await loadCustomerSupportChat();
      });
    }
    if ($("btnSpeakLastSupport")) {
      $("btnSpeakLastSupport").addEventListener("click", () => {
        const lastBot = Array.from(document.querySelectorAll("#supportChatThread .support-msg-assistant")).pop();
        if (lastBot) {
          window.voiceHelper.speak(lastBot.getAttribute("data-spoken") || lastBot.textContent, { force: true });
        } else {
          speakCurrentPageGuide();
        }
      });
    }

    // Module 14C: Customer <-> Tailor Direct Interact Chat via Mobile Number
    if ($("formInteractConnect")) {
      $("formInteractConnect").addEventListener("submit", async (e) => {
        e.preventDefault();
        const rawPhone = ($("interactPhoneInput").value || "").trim();
        if (!rawPhone) return;
        await openInteractThreadByPhone(rawPhone);
      });
    }
    if ($("formInteractSend")) {
      $("formInteractSend").addEventListener("submit", async (e) => {
        e.preventDefault();
        const txt = ($("interactMsgInput").value || "").trim();
        if (!txt) return;
        $("interactMsgInput").value = "";
        await sendInteractDirectMessage(txt);
      });
    }
    if ($("btnInteractMic")) {
      $("btnInteractMic").addEventListener("click", () => {
        window.voiceHelper.listen({
          onResult: async (spoken) => {
            if (!spoken) return;
            $("interactMsgInput").value = spoken;
            await sendInteractDirectMessage(spoken);
          },
        });
      });
    }
    if ($("btnInteractRefresh")) {
      $("btnInteractRefresh").addEventListener("click", async () => {
        await loadInteractContacts();
        if (state.activeInteractPeer && state.activeInteractPeer.phone) {
          await openInteractThreadByPhone(state.activeInteractPeer.phone);
        }
      });
    }
    if ($("btnInteractSpeakLast")) {
      $("btnInteractSpeakLast").addEventListener("click", () => {
        const msgs = Array.from(document.querySelectorAll("#interactChatThread .interact-msg-item"));
        const last = msgs.pop();
        if (last) {
          window.voiceHelper.speak(last.getAttribute("data-spoken") || last.textContent, { force: true });
        } else {
          speakCurrentPageGuide();
        }
      });
    }

    // Module 14: Mark notifications read
    $("btnMarkNotifsRead").addEventListener("click", async () => {
      await api("/api/notifications/read-all", { method: "POST", body: {} });
      await loadOrdersAndNotifications();
      await refreshNotificationBadge();
    });

    // SMS OTP Verification + Real-Time Order Tracking Bindings
    async function _triggerSmsOtpSend(inputEl, confirmBtn) {
      const res = await api("/api/sms/send-verify-otp", { method: "POST", body: {} });
      showDashAlert(getMsg(res), "success");
      if (res.dev_otp) {
        showSmsToast((state.user && state.user.phone) || "", `Verification OTP: ${res.dev_otp}`);
      }
      if (inputEl) {
        inputEl.style.display = "inline-block";
        inputEl.focus();
      }
      if (confirmBtn) confirmBtn.style.display = "inline-block";
    }

    async function _confirmSmsOtp(inputEl, confirmBtn, consentChk) {
      const otp = (inputEl ? inputEl.value : "").trim();
      const consent = consentChk ? consentChk.checked : true;
      const res = await api("/api/sms/confirm-verify-otp", {
        method: "POST",
        body: { otp, sms_consent: consent },
      });
      if (state.user) {
        state.user.phone_verified = true;
        state.user.sms_consent = res.sms_consent;
      }
      if (inputEl) {
        inputEl.value = "";
        inputEl.style.display = "none";
      }
      if (confirmBtn) confirmBtn.style.display = "none";
      syncCustomerSmsBadges();
      showDashAlert(getMsg(res), "success");
    }

    if ($("btnChkSendSmsOtp")) {
      $("btnChkSendSmsOtp").addEventListener("click", async () => {
        try {
          await _triggerSmsOtpSend($("chkSmsOtpInput"), $("btnChkConfirmSmsOtp"));
        } catch (err) {
          showDashAlert(err.message, "error");
        }
      });
    }
    if ($("btnChkConfirmSmsOtp")) {
      $("btnChkConfirmSmsOtp").addEventListener("click", async () => {
        try {
          await _confirmSmsOtp($("chkSmsOtpInput"), $("btnChkConfirmSmsOtp"), $("chkSmsConsent"));
        } catch (err) {
          showDashAlert(err.message, "error");
        }
      });
    }
    if ($("btnTrackSendVerifyOtp")) {
      $("btnTrackSendVerifyOtp").addEventListener("click", async () => {
        try {
          await _triggerSmsOtpSend($("trackVerifyOtpInput"), $("btnTrackConfirmVerifyOtp"));
        } catch (err) {
          showDashAlert(err.message, "error");
        }
      });
    }
    if ($("btnTrackConfirmVerifyOtp")) {
      $("btnTrackConfirmVerifyOtp").addEventListener("click", async () => {
        try {
          await _confirmSmsOtp($("trackVerifyOtpInput"), $("btnTrackConfirmVerifyOtp"), $("chkGlobalSmsConsent"));
          await loadSmsHistoryTable();
        } catch (err) {
          showDashAlert(err.message, "error");
        }
      });
    }
    if ($("chkGlobalSmsConsent")) {
      $("chkGlobalSmsConsent").addEventListener("change", async (e) => {
        try {
          const res = await api("/api/sms/consent", {
            method: "PATCH",
            body: { sms_consent: e.target.checked },
          });
          if (state.user) state.user.sms_consent = res.sms_consent;
          syncCustomerSmsBadges();
          showDashAlert(getMsg(res), "success");
        } catch (err) {
          showDashAlert(err.message, "error");
        }
      });
    }
    if ($("formDashTrackOrder")) {
      $("formDashTrackOrder").addEventListener("submit", async (e) => {
        e.preventDefault();
        const ref = ($("dashTrackOrderInput").value || "").trim();
        if (!ref) return;
        state.activeTrackRef = ref;
        await loadTrackedOrderDetails(ref);
      });
    }
    if ($("btnRefreshDashTracking")) {
      $("btnRefreshDashTracking").addEventListener("click", async () => {
        await loadTrackingCenter();
      });
    }
    if ($("btnRefreshSmsHistory")) {
      $("btnRefreshSmsHistory").addEventListener("click", async () => {
        await loadSmsHistoryTable();
      });
    }
    if ($("btnOpenPublicTracker")) {
      $("btnOpenPublicTracker").addEventListener("click", () => openPublicTrackingModal(""));
    }
    if ($("btnClosePublicTrackModal")) {
      $("btnClosePublicTrackModal").addEventListener("click", () => {
        $("publicTrackingModal").classList.add("hidden");
      });
    }
    if ($("publicTrackingModal")) {
      $("publicTrackingModal").addEventListener("click", (e) => {
        if (e.target === $("publicTrackingModal")) $("publicTrackingModal").classList.add("hidden");
      });
    }
    if ($("btnSendPublicTrackOtp")) {
      $("btnSendPublicTrackOtp").addEventListener("click", async () => {
        const ref = ($("pubTrackRef").value || "").trim();
        const phone = ($("pubTrackPhone").value || "").trim();
        const box = $("publicTrackAlert");
        try {
          const res = await api("/api/orders/track/send-otp", {
            method: "POST",
            body: { order_ref: ref, phone },
          });
          box.className = "alert success";
          $("publicTrackAlertText").textContent = getMsg(res);
          box.classList.remove("hidden");
          if (res.dev_otp) showSmsToast(phone, `Tracking OTP: ${res.dev_otp}`);
        } catch (err) {
          box.className = "alert error";
          $("publicTrackAlertText").textContent = err.message;
          box.classList.remove("hidden");
        }
      });
    }
    if ($("formPublicTrackOtp")) {
      $("formPublicTrackOtp").addEventListener("submit", async (e) => {
        e.preventDefault();
        const ref = ($("pubTrackRef").value || "").trim();
        const phone = ($("pubTrackPhone").value || "").trim();
        const otp = ($("pubTrackOtp").value || "").trim();
        const box = $("publicTrackAlert");
        try {
          const res = await api("/api/orders/track", {
            method: "POST",
            body: { order_ref: ref, phone, otp },
          });
          box.classList.add("hidden");
          $("publicTrackResult").innerHTML = renderTrackingBundleHtml(res);
        } catch (err) {
          box.className = "alert error";
          $("publicTrackAlertText").textContent = err.message;
          box.classList.remove("hidden");
        }
      });
    }

    // Post-Delivery Return / Exchange Modal Listeners
    if ($("btnCloseReturnModal")) {
      $("btnCloseReturnModal").addEventListener("click", () => {
        $("returnExchangeModal").classList.add("hidden");
      });
    }
    if ($("returnExchangeModal")) {
      $("returnExchangeModal").addEventListener("click", (e) => {
        if (e.target === $("returnExchangeModal")) $("returnExchangeModal").classList.add("hidden");
      });
    }
    document.querySelectorAll('input[name="retType"]').forEach((r) => {
      r.addEventListener("change", () => {
        const isEx = r.value === "Exchange" && r.checked;
        if ($("retRefundPanel")) $("retRefundPanel").classList.toggle("hidden", isEx);
        if ($("retExchangePanel")) $("retExchangePanel").classList.toggle("hidden", !isEx);
      });
    });
    if ($("formReturnExchange")) {
      $("formReturnExchange").addEventListener("submit", async (e) => {
        e.preventDefault();
        const oid = $("retOrderIdInput") ? $("retOrderIdInput").value : "";
        const typeEl = document.querySelector('input[name="retType"]:checked');
        const reqType = typeEl ? typeEl.value : "Return";
        try {
          const res = await api(`/api/orders/${oid}/return-exchange`, {
            method: "POST",
            body: {
              request_type: reqType,
              reason: $("retReasonSelect").value,
              details: $("retDetails").value,
              refund_method: $("retRefundMethod") ? $("retRefundMethod").value : "",
              exchange_product_id: $("retExchangeProductSelect") ? $("retExchangeProductSelect").value : "",
              exchange_preference: $("retExchangePref") ? $("retExchangePref").value : "",
            },
          });
          $("returnExchangeModal").classList.add("hidden");
          const msg = getMsg(res);
          showDashAlert(msg, "success");
          if (res.sms_notification && res.sms_notification.preview) {
            showSmsToast((state.user && state.user.phone) || "", res.sms_notification.preview);
          }
          window.voiceHelper.speak(msg, { force: true });
          await loadOrdersAndNotifications();
          await refreshNotificationBadge();
        } catch (err) {
          showDashAlert(err.message, "error");
        }
      });
    }
  }

  // ==================== TAILOR ORDERS QUEUE & NEXT-TO-CUT WORKFLOW ====================
  function _inferMaterialFromFabricText(txt) {
    const tLow = (txt || "").toLowerCase();
    if (tLow.includes("pure silk") || tLow.includes("pochampally")) return "Pure Silk";
    if (tLow.includes("cotton-silk") || tLow.includes("gadwal")) return "Cotton-Silk Blend";
    if (tLow.includes("linen")) return "Linen-Cotton Blend";
    if (tLow.includes("organic")) return "Organic Cotton";
    return "Mercerized Cotton";
  }

  function _inferTemplateFromGarment(g) {
    const low = (g || "").toLowerCase();
    if (low.includes("blouse")) return "Blouse";
    if (low.includes("shirt")) return "Shirt";
    if (low.includes("skirt") || low.includes("lehenga") || low.includes("gown") || low.includes("saree")) return "Skirt";
    return "Kurta";
  }

  async function openTailorOrderInWorkspace(order) {
    state.activeTailorOrder = order;
    const m = order.measurements || {};
    const template = _inferTemplateFromGarment(order.garment_type);
    const mat = _inferMaterialFromFabricText(order.fabric_source || order.tailoring_instructions);

    $("tmMaterial").value = mat;
    $("tmAlteration").value = order.customization_notes || order.tailoring_instructions || "";
    $("cutGarment").value = template;
    $("cutHeight").value = m.height_cm || 165;
    $("cutChest").value = m.chest_cm || 92;
    $("cutWaist").value = m.waist_cm || 76;
    $("cutHip").value = m.hip_cm || 98;
    $("cutShoulder").value = m.shoulder_cm || 40;
    $("cutColourHex").value = order.colour_hex || "#0f766e";
    $("cutBorderHex").value = order.border_hex || "#d97706";

    // Sync exact same customer order measurements & colours into Tailor's 3D Virtual Fitting controls
    $("vfHeight").value = m.height_cm || 165;
    $("vfChest").value = m.chest_cm || 92;
    $("vfWaist").value = m.waist_cm || 76;
    $("vfHip").value = m.hip_cm || 98;
    $("vfShoulder").value = m.shoulder_cm || 40;
    $("vfColour").value = order.colour_hex || "#0f766e";
    $("vfBorderColour").value = order.border_hex || "#d97706";
    const vfMatchOpt = Array.from($("vfStyle").options).find((o) =>
      o.value.toLowerCase().includes((order.garment_type || "").toLowerCase()) ||
      o.value.toLowerCase().includes(template.toLowerCase())
    );
    if (vfMatchOpt) $("vfStyle").value = vfMatchOpt.value;
    if (window.__refreshTailor3DFit) window.__refreshTailor3DFit();

    // Adjust fabric bolt length automatically based on garment & customer height
    const autoLen =
      template === "Blouse"
        ? Math.max(100, Math.round((Number(m.height_cm || 165) * 0.65)))
        : Math.max(220, Math.round((Number(m.height_cm || 165) * 1.55)));
    $("cutLength").value = autoLen;
    $("tmLength").value = autoLen;

    const banner = $("activeTailorOrderBanner");
    banner.classList.remove("hidden");
    banner.innerHTML = `
      <div>
        <strong>${state.lang === "te" ? "క్రియాశీల కస్టమర్ ఆర్డర్" : "Active Customer Order"}: ${order.customer_name} (${order.order_id})</strong>
        <div class="market-meta-line">
          ${order.garment_type} • ${mat} ${order.fabric_source ? `(${order.fabric_source})` : ""} •
          H:${m.height_cm || 165} / C:${m.chest_cm || 92} / W:${m.waist_cm || 76} / Hip:${m.hip_cm || 98} / Sh:${m.shoulder_cm || 40} cm
        </div>
      </div>
      <div style="display:flex;align-items:center;gap:8px;">
        <span style="display:inline-block;width:20px;height:20px;border-radius:6px;background:${order.colour_hex || "#0f766e"};border:1px solid #ccc;"></span>
        <span style="display:inline-block;width:20px;height:20px;border-radius:6px;background:${order.border_hex || "#d97706"};border:1px solid #ccc;"></span>
      </div>
    `;

    setWorkspaceTab("tailor");
    window.voiceHelper.speak(
      state.lang === "te"
        ? `${order.customer_name} ఆర్డర్ కొలతలు మరియు రంగులు కటింగ్ మరియు 3D ఫిట్టింగ్ లోకి లోడ్ చేయబడ్డాయి.`
        : `Loaded ${order.customer_name}'s measurements and colours into 2D Cutting and 3D Virtual Fit.`,
      { force: false }
    );
    if (window.__runTailorCutSync) {
      await window.__runTailorCutSync();
    }
  }

  async function loadTailorOrdersQueue() {
    if (!state.user || state.user.role !== "tailor") return;
    try {
      const [ordRes, ntfRes] = await Promise.all([
        api("/api/orders"),
        api("/api/notifications"),
      ]);
      const orders = ordRes.orders || [];
      const notifs = ntfRes.notifications || [];
      const isTe = state.lang === "te";

      const pendingCount = orders.filter((o) => o.status !== "Delivered" && o.status !== "Cancelled").length;
      const badge = $("tailorOrdersBadge");
      if (badge) {
        badge.textContent = String(pendingCount);
        badge.classList.toggle("hidden", pendingCount === 0);
      }

      const ntfList = $("tailorOrderNotifsList");
      if (ntfList) {
        const orderNotifs = notifs.filter((n) => n.category === "order" || n.category === "tailoring").slice(0, 6);
        ntfList.innerHTML = orderNotifs.length
          ? orderNotifs
              .map(
                (n) => `
                <div class="notif-item ${n.is_read ? "" : "unread"}" style="padding:10px 12px;border-radius:10px;border:1px solid var(--border);background:${n.is_read ? "#fff" : "#fef7ee"};">
                  <div style="display:flex;justify-content:space-between;gap:8px;align-items:center;">
                    <strong>🔔 ${n.title}</strong>
                    <span class="market-cat-tag">${n.is_read ? (isTe ? "చదివారు" : "Read") : (isTe ? "కొత్త ఆర్డర్" : "New Alert")}</span>
                  </div>
                  <div class="market-meta-line" style="margin-top:4px;">${n.message}</div>
                </div>
              `
              )
              .join("")
          : `<div class="market-meta-line">${
              isTe ? "ఇంకా కొత్త ఆర్డర్ నోటిఫికేషన్లు లేవు." : "No customer order notifications yet."
            }</div>`;
      }
      await refreshNotificationBadge();

      const grid = $("tailorOrdersQueueGrid");
      grid.innerHTML = "";
      if (!orders.length) {
        grid.innerHTML = `<div class="market-meta-line">${
          isTe
            ? "ఇంకా కస్టమర్ల నుండి ఆర్డర్లు రాలేదు."
            : "No customer orders available yet."
        }</div>`;
        return;
      }

      orders.forEach((o) => {
        const m = o.measurements || {};
        const itemsHtml = (o.items && o.items.length)
          ? o.items.map((it) => `${isTe && it.name_te ? it.name_te : it.name} ×${it.quantity} (₹${Number(it.unit_price).toLocaleString("en-IN")})`).join(", ")
          : (o.garment_type || "Custom Tailoring");
        const orderTypeBadge = o.is_store_order
          ? (isTe ? "స్టోర్ ఉత్పత్తి ఆర్డర్" : "Store Product Order")
          : (isTe ? "టైలరింగ్ ఆర్డర్" : "Tailoring Order");

        const card = document.createElement("article");
        card.className = "market-card";
        card.innerHTML = `
          <div class="market-card-top">
            <div>
              <span class="market-cat-tag">${o.order_id} • ${o.status} • ${orderTypeBadge}</span>
              <h3>${o.garment_type || o.product_name || "Custom Tailoring"}</h3>
            </div>
            <span class="growth-pill">₹${Number(o.total_amount).toLocaleString("en-IN")}</span>
          </div>
          ${
            o.product_image_url
              ? `<div style="display:flex;gap:12px;align-items:center;margin:6px 0;">
                   <img src="${o.product_image_url}" alt="${o.product_name || "Ordered Handloom"}" style="width:74px;height:74px;object-fit:cover;border-radius:10px;border:1px solid var(--border);flex-shrink:0;" />
                   <div class="market-meta-line"><strong>${isTe ? "ఆర్డర్ వస్తువులు" : "Items Ordered"}:</strong><br/>${itemsHtml}</div>
                 </div>`
              : `<div class="market-meta-line">📦 <strong>${isTe ? "ఆర్డర్ వివరాలు" : "Items"}:</strong> ${itemsHtml}</div>`
          }
          <div class="market-meta-line">👤 <strong>${o.customer_name}</strong> (${o.customer_phone || ""})</div>
          <div class="market-meta-line">📍 ${o.shipping_address || "Store Pickup"} • ${o.payment_method || "COD"}</div>
          <div class="market-meta-line">🧵 ${o.fabric_source || o.tailoring_instructions || "Handloom Fabric"}</div>
          <div class="factor-tags">
            <span class="factor-tag-ok">H: ${m.height_cm || 165}cm</span>
            <span class="factor-tag-ok">Chest: ${m.chest_cm || 92}cm</span>
            <span class="factor-tag-ok">Waist: ${m.waist_cm || 76}cm</span>
            <span class="factor-tag-ok">Hip: ${m.hip_cm || 98}cm</span>
            <span class="factor-tag-ok">Sh: ${m.shoulder_cm || 40}cm</span>
          </div>
          <div style="display:flex;align-items:center;gap:8px;font-size:0.82rem;color:var(--muted);">
            <span>${isTe ? "రంగులు" : "Colours"}:</span>
            <span style="display:inline-block;width:16px;height:16px;border-radius:4px;background:${o.colour_hex || "#0f766e"};border:1px solid #cbd5e1;"></span>
            <span style="display:inline-block;width:16px;height:16px;border-radius:4px;background:${o.border_hex || "#d97706"};border:1px solid #cbd5e1;"></span>
            <span>${o.customization_notes || ""}</span>
          </div>
          ${o.avatar_preview_url ? `<img src="${o.avatar_preview_url}" class="avatar-img" style="max-width:140px;" alt="Customer Virtual Fit" />` : ""}
          <div class="card-btn-row">
            <button type="button" class="btn-primary btn-sm btn-next-tailor-cut">
              ${isTe ? "తదుపరి: టైలరింగ్ & కటింగ్ →" : "Next: Tailor & Cut →"}
            </button>
            ${
              o.customer_phone
                ? `<button type="button" class="btn-secondary btn-sm btn-chat-cust-phone">💬 ${
                    isTe ? "చాట్" : "Chat"
                  } (${o.customer_phone})</button>`
                : ""
            }
            ${(o.status === "Pending" || o.status === "Order Placed") ? `<button type="button" class="btn-secondary btn-sm btn-tl-status" data-st="Order Confirmed">${o.is_store_order ? (isTe ? "ఆర్డర్ స్వీకరించండి" : "Accept Order") : (isTe ? "నిర్ధారించు" : "Confirm")}</button>` : ""}
            ${(o.status === "Confirmed" || o.status === "Order Confirmed" || o.status === "Order Processing" || o.status === "Production Started") ? `<button type="button" class="btn-secondary btn-sm btn-tl-status" data-st="Tailoring Started">${isTe ? "కుట్టడం ప్రారంభించు" : "Start Tailoring"}</button>` : ""}
            ${(o.status === "Tailoring" || o.status === "Tailoring Started") ? `<button type="button" class="btn-secondary btn-sm btn-tl-status" data-st="Shipped">${isTe ? "షిప్ చేయండి" : "Mark Shipped"}</button>` : ""}
            ${o.status === "Shipped" ? `<button type="button" class="btn-secondary btn-sm btn-tl-status" data-st="Out for Delivery">${isTe ? "డెలివరీకి బయలుదేరింది" : "Out for Delivery"}</button>` : ""}
            ${o.status === "Out for Delivery" ? `<button type="button" class="btn-primary btn-sm btn-tl-status" data-st="Delivered">${isTe ? "డెలివరీ పూర్తయింది" : "Mark Delivered"}</button>` : ""}
          </div>
        `;
        card.querySelector(".btn-next-tailor-cut").addEventListener("click", () => {
          openTailorOrderInWorkspace(o);
        });
        const chatCustBtn = card.querySelector(".btn-chat-cust-phone");
        if (chatCustBtn) {
          chatCustBtn.addEventListener("click", () => openInteractWithPhone(o.customer_phone));
        }
        card.querySelectorAll(".btn-tl-status").forEach((btn) => {
          btn.addEventListener("click", async () => {
            const res = await api(`/api/orders/${o.order_id}/status`, {
              method: "PATCH",
              body: { status: btn.getAttribute("data-st") },
            });
            showDashAlert(getMsg(res), "success");
            if (res.sms_notification && res.sms_notification.preview) {
              showSmsToast(o.customer_phone || "", res.sms_notification.preview);
            }
            await loadTailorOrdersQueue();
          });
        });
        grid.appendChild(card);
      });
    } catch (err) {
      showDashAlert(err.message, "error");
    }
  }

  // ==================== DATA LOADERS FOR PANELS 4-10 ====================
  async function loadDesignGallery() {
    try {
      const data = await api("/api/designs");
      const grid = $("designGalleryGrid");
      grid.innerHTML = "";
      if (!data.designs.length) {
        grid.innerHTML = `<div class="market-meta-line">No AI designs generated yet. Enter a prompt above to generate your first handloom concept!</div>`;
        return;
      }
      data.designs.forEach((d) => {
        const card = document.createElement("article");
        card.className = "market-card";
        card.innerHTML = `
          <img src="${d.image_url}" class="design-img" alt="${d.motif}" />
          <div class="market-card-top">
            <div>
              <span class="market-cat-tag">${d.category} • ${d.status}</span>
              <h3>${d.motif}</h3>
            </div>
          </div>
          <div class="market-meta-line">🎨 ${d.colour_palette} | ${d.border_style}</div>
          <div class="market-meta-line">${d.model_used}</div>
          <div class="card-btn-row">
            <button type="button" class="btn-secondary btn-sm btn-modify-des">Modify / Regenerate</button>
            ${d.status !== "Approved" ? `<button type="button" class="btn-primary btn-sm btn-approve-des">Approve</button>` : ""}
            ${state.user && state.user.role === "weaver" ? `<button type="button" class="btn-secondary btn-sm btn-publish-des">Publish Product</button>` : ""}
          </div>
        `;
        card.querySelector(".btn-modify-des").addEventListener("click", () => {
          $("dsParentId").value = d.ai_design_id;
          $("dsPrompt").value = `Modify: ${d.prompt}`;
          $("dsCategory").value = d.category;
          $("dsColours").value = d.colour_palette;
          $("btnCancelModify").classList.remove("hidden");
          $("dsPrompt").focus();
        });
        const appBtn = card.querySelector(".btn-approve-des");
        if (appBtn) {
          appBtn.addEventListener("click", async () => {
            const ok = await api(`/api/designs/${d.ai_design_id}/approve`, { method: "POST", body: {} });
            showDashAlert(getMsg(ok), "success");
            await loadDesignGallery();
          });
        }
        const pubBtn = card.querySelector(".btn-publish-des");
        if (pubBtn) {
          pubBtn.addEventListener("click", async () => {
            const price = window.prompt("Enter selling price in ₹ for marketplace listing:", "6500");
            if (!price) return;
            const ok = await api("/api/marketplace/products", {
              method: "POST",
              body: {
                name: `${d.motif} ${d.category}`,
                category: d.category,
                material: "Pure Silk",
                price: Number(price),
                stock: 3,
                colour_palette: d.colour_palette,
                motif: d.motif,
                pattern: d.pattern,
                image_url: d.image_url,
                generated_by: "AI",
                description: d.prompt,
              },
            });
            showDashAlert(getMsg(ok), "success");
          });
        }
        grid.appendChild(card);
      });
    } catch (err) {
      showDashAlert(err.message, "error");
    }
  }

  async function loadLoomHistory() {
    try {
      const data = await api("/api/loom/history");
      const grid = $("loomHistoryGrid");
      grid.innerHTML = "";
      data.weaving_steps.forEach((st) => {
        const card = document.createElement("article");
        card.className = "module-card";
        card.innerHTML = `
          <span class="market-cat-tag">Step ${st.step} • ${st.component}</span>
          <p style="margin-top:8px;">${state.lang === "te" ? st.te : st.en}</p>
        `;
        grid.appendChild(card);
      });
      data.history.slice(0, 4).forEach((h) => {
        const card = document.createElement("article");
        card.className = "market-card";
        card.innerHTML = `
          <span class="market-cat-tag">${h.monitor_type.toUpperCase()} • ${h.anomaly_detected ? "Anomaly" : "Healthy"}</span>
          <h3>${h.condition_label}</h3>
          <div class="market-meta-line">${state.lang === "te" ? (h.guidance_te || h.guidance) : h.guidance}</div>
        `;
        grid.appendChild(card);
      });
    } catch (_err) {}
  }

  async function refreshCustomerBadges() {
    if (!state.user || state.user.role !== "customer") return;
    try {
      const [cRes, wRes] = await Promise.all([api("/api/cart"), api("/api/wishlist")]);
      state.cartData = cRes;
      state.wishlistIds = new Set(wRes.product_ids || []);
      const cBadge = $("cartBadge");
      const wBadge = $("wishlistBadge");
      if (cBadge) {
        cBadge.textContent = String(cRes.item_count || 0);
        cBadge.classList.toggle("hidden", !cRes.item_count);
      }
      if (wBadge) {
        wBadge.textContent = String(state.wishlistIds.size);
        wBadge.classList.toggle("hidden", state.wishlistIds.size === 0);
      }
    } catch (_err) {}
  }

  function speakProductCard(p) {
    const title = state.lang === "te" && p.name_te ? p.name_te : p.name;
    const text =
      state.lang === "te"
        ? `${title}. దీని ధర ${Math.round(p.price)} రూపాయలు. ${p.material} తో ${p.weaver_name} నేశారు. ${p.stock > 0 ? `${p.stock} అందుబాటులో ఉన్నాయి.` : "ప్రస్తుతం స్టాక్ లేదు."}`
        : `${title}. Priced at ₹${Math.round(p.price)}, handwoven in ${p.material} by ${p.weaver_name}. ${p.stock > 0 ? `${p.stock} available in stock.` : "Currently out of stock."}`;
    window.voiceHelper.speak(text, { force: true });
  }

  async function addToCustomerBag(productId) {
    try {
      const res = await api("/api/cart", {
        method: "POST",
        body: { product_id: productId, quantity: 1 },
      });
      state.cartData = res;
      await refreshCustomerBadges();
      const msg = getMsg(res);
      showDashAlert(msg, "success");
      window.voiceHelper.speak(msg, { force: false });
    } catch (err) {
      showDashAlert(err.message, "error");
      window.voiceHelper.speak(err.message, { force: true });
    }
  }

  async function openProductDetailModal(productId) {
    try {
      const data = await api(`/api/marketplace/products/${productId}`);
      const p = data.product;
      const reviews = data.reviews || [];
      const isCustomer = state.user && state.user.role === "customer";
      const title = state.lang === "te" && p.name_te ? p.name_te : p.name;

      const reviewsHtml = reviews.length
        ? reviews
            .map(
              (r) => `<div class="stack-item"><strong>${r.customer_name}</strong> • ⭐ ${r.rating}/5<div>${r.comment || ""}</div></div>`
            )
            .join("")
        : `<div class="market-meta-line">${state.lang === "te" ? "ఇంకా రివ్యూలు లేవు. మొదటి రివ్యూ ఇవ్వండి!" : "No reviews yet. Be the first to review!"}</div>`;

      $("pdModalContent").innerHTML = `
        <div class="two-col-grid">
          <div>
            ${p.image_url ? `<img src="${p.image_url}" class="pd-hero-img" alt="${p.name}" />` : ""}
            <div class="card-btn-row" style="margin-top:12px;">
              <button type="button" class="btn-secondary btn-sm" id="pdBtnSpeak">🔊 ${state.lang === "te" ? "వివరాలు వినండి" : "Hear Details"}</button>
              <button type="button" class="btn-secondary btn-sm" id="pdBtnTryOn">🧍 ${state.lang === "te" ? "వర్చువల్ ట్రై-ఆన్" : "Try On Avatar"}</button>
            </div>
          </div>
          <div style="display:flex;flex-direction:column;gap:10px;">
            <span class="market-cat-tag">${p.category} • ${p.material}</span>
            <h2 id="pdTitle" style="margin:0;">${title}</h2>
            <div style="font-size:1.35rem;font-weight:800;color:var(--teal);">₹${Number(p.price).toLocaleString("en-IN")}</div>
            <div class="market-meta-line">🧵 <strong>Weaver:</strong> ${p.weaver_name} (${p.weaver_location || "Telangana"})</div>
            <div class="market-meta-line">🎨 <strong>Colours:</strong> ${p.colour_palette} • <strong>Motif:</strong> ${p.motif}</div>
            <div class="market-meta-line">⭐ <strong>Rating:</strong> ${p.avg_rating || "New"} (${p.review_count} reviews) • <strong>Stock:</strong> ${p.stock}</div>
            <p style="margin:4px 0;font-size:0.9rem;">${p.description}</p>
            ${
              isCustomer
                ? `<div class="card-btn-row">
                    ${p.stock > 0 ? `<button type="button" class="btn-primary" id="pdAddBag">🛍️ ${state.lang === "te" ? "బ్యాగ్‌లో చేర్చండి" : "Add to Bag"}</button>` : `<span class="stock-badge out">Out of Stock</span>`}
                    ${p.stock > 0 ? `<button type="button" class="btn-secondary" id="pdBuyNow">${state.lang === "te" ? "ఇప్పుడే కొనండి" : "Buy Now"}</button>` : ""}
                   </div>`
                : ""
            }
          </div>
        </div>

        <hr style="border:none;border-top:1px solid var(--border);margin:18px 0;" />

        <div class="two-col-grid">
          <div>
            <h3 style="margin-top:0;">${state.lang === "te" ? "కస్టమర్ రివ్యూలు (Reviews)" : "Customer Reviews"}</h3>
            <div class="stack-list" style="max-height:200px;">${reviewsHtml}</div>
            ${
              isCustomer
                ? `<form id="pdReviewForm" style="margin-top:10px;display:flex;flex-direction:column;gap:8px;">
                    <div class="form-row-2">
                      <select id="pdRevRating"><option value="5">⭐⭐⭐⭐⭐ (5)</option><option value="4">⭐⭐⭐⭐ (4)</option><option value="3">⭐⭐⭐ (3)</option><option value="2">⭐⭐ (2)</option><option value="1">⭐ (1)</option></select>
                      <button type="submit" class="btn-secondary btn-sm">${state.lang === "te" ? "రివ్యూ పంపండి" : "Submit Review"}</button>
                    </div>
                    <input type="text" id="pdRevComment" placeholder="Share weave quality & fit feedback..." required />
                   </form>`
                : ""
            }
          </div>
          <div>
            <h3 style="margin-top:0;">${state.lang === "te" ? "చేనేత కళాకారుడిని అడగండి (Ask Weaver)" : "Ask the Weaver"}</h3>
            ${
              state.user
                ? `<form id="pdEnquiryForm" style="display:flex;flex-direction:column;gap:8px;">
                    <textarea id="pdEnqMsg" rows="2" placeholder="Ask about custom colours, blouse piece, or delivery time..." required></textarea>
                    <button type="submit" class="btn-primary btn-sm">${state.lang === "te" ? "సందేశం పంపండి" : "Send Enquiry"}</button>
                   </form>`
                : ""
            }
          </div>
        </div>
      `;

      $("productDetailModal").classList.remove("hidden");
      speakProductCard(p);
      $("pdBtnSpeak").addEventListener("click", () => speakProductCard(p));
      $("pdBtnTryOn").addEventListener("click", () => {
        $("productDetailModal").classList.add("hidden");
        if (state.user && state.user.role === "tailor") {
          const styleOpt = Array.from($("vfStyle").options).find((o) =>
            o.value.toLowerCase().includes(p.category.toLowerCase())
          );
          if (styleOpt) $("vfStyle").value = styleOpt.value;
          setWorkspaceTab("fitting", { announce: true });
        } else {
          const ctGarmentEl = $("ctGarment");
          if (ctGarmentEl) {
            const ctOpt = Array.from(ctGarmentEl.options).find((o) =>
              o.value.toLowerCase().includes(p.category.toLowerCase())
            );
            if (ctOpt) ctGarmentEl.value = ctOpt.value;
          }
          setWorkspaceTab("customer_tailoring", { announce: true });
        }
      });

      const addBtn = $("pdAddBag");
      if (addBtn) addBtn.addEventListener("click", () => addToCustomerBag(p.product_id));
      const buyBtn = $("pdBuyNow");
      if (buyBtn) {
        buyBtn.addEventListener("click", async () => {
          await addToCustomerBag(p.product_id);
          $("productDetailModal").classList.add("hidden");
          setWorkspaceTab("cart");
        });
      }

      const revForm = $("pdReviewForm");
      if (revForm) {
        revForm.addEventListener("submit", async (e) => {
          e.preventDefault();
          const res = await api("/api/reviews", {
            method: "POST",
            body: {
              product_id: p.product_id,
              rating: Number($("pdRevRating").value),
              comment: $("pdRevComment").value,
            },
          });
          showDashAlert(getMsg(res), "success");
          await openProductDetailModal(p.product_id);
          await loadMarketplace();
        });
      }

      const enqForm = $("pdEnquiryForm");
      if (enqForm) {
        enqForm.addEventListener("submit", async (e) => {
          e.preventDefault();
          const res = await api("/api/enquiries", {
            method: "POST",
            body: {
              artisan_id: p.weaver_id,
              product_id: p.product_id,
              subject: p.name,
              message: $("pdEnqMsg").value,
            },
          });
          showDashAlert(getMsg(res), "success");
          $("pdEnqMsg").value = "";
        });
      }
    } catch (err) {
      showDashAlert(err.message, "error");
    }
  }

  async function loadMarketplace() {
    try {
      const s = encodeURIComponent($("mpSearchInput").value.trim());
      const c = encodeURIComponent($("mpCategorySelect").value);
      const sortBy = encodeURIComponent($("mpSortSelect").value);
      const isCustomer = state.user && state.user.role === "customer";
      const isWeaver = state.user && state.user.role === "weaver";

      const weaverParam = isWeaver ? `&weaver_id=${encodeURIComponent(state.user.user_id)}` : "";
      const reqs = [
        api(`/api/marketplace/products?search=${s}&category=${c}&sort_by=${sortBy}${weaverParam}`),
      ];
      if (!isWeaver) {
        reqs.push(api("/api/marketplace/artisans"));
      }
      if (isCustomer) {
        reqs.push(api("/api/wishlist"));
      }
      const results = await Promise.all(reqs);
      const prodRes = results[0];
      if (!isWeaver && results[1]) {
        const artRes = results[1];
        state.tailorsList = artRes.tailors || [];
        if (isCustomer && results[2]) {
          state.wishlistIds = new Set(results[2].product_ids || []);
        }
        const artGrid = $("artisansGrid");
        if (artGrid) {
          artGrid.innerHTML = "";
          (artRes.weavers || []).forEach((w) => {
            const card = document.createElement("article");
            card.className = "module-card";
            card.innerHTML = `
              <span class="market-cat-tag">${state.lang === "te" ? "చేనేత కళాకారుడు" : "WEAVER"} • ${w.loom_type || "Handloom"}</span>
              <h3 style="margin-top:8px;">${w.name}</h3>
              <p>📍 ${w.location || "Telangana"} | ${w.skills || ""}</p>
              <span class="module-status">${w.materials || "Silk & Cotton"}</span>
            `;
            artGrid.appendChild(card);
          });
        }
      } else {
        if ($("artisansGrid")) $("artisansGrid").innerHTML = "";
      }

      const summaryEl = $("mpCatalogSummary");
      if (summaryEl) {
        const total = (prodRes.products || []).length;
        const catLabel = c === "all" ? (state.lang === "te" ? "అన్ని విభాగాలు" : "All Categories") : decodeURIComponent(c);
        if (isWeaver) {
          summaryEl.textContent =
            state.lang === "te"
              ? `${catLabel}: మీరు నేసి ప్రచురించిన ${total} వస్త్రాలు`
              : `${catLabel}: ${total} saree(s) & handloom items woven by you`;
        } else {
          summaryEl.textContent =
            state.lang === "te"
              ? `${catLabel}: ${total} చేనేత మోడల్స్ అందుబాటులో ఉన్నాయి`
              : `${catLabel}: ${total} authentic handloom models available`;
        }
      }

      const grid = $("marketplaceProductsGrid");
      grid.innerHTML = "";
      if (!prodRes.products.length) {
        grid.innerHTML = isWeaver
          ? `<div class="market-meta-line">${state.lang === "te" ? "మీరు ఇంకా ఏ చీరలు లేదా వస్త్రాలు ప్రచురించలేదు. మీ మగ్గంపై నేసిన వస్త్రాలను జోడించడానికి పైన ఉన్న '+ కొత్త ఉత్పత్తి జాబితా' బటన్‌ను నొక్కండి." : "You haven't published any woven sarees or clothes yet. Click '+ Add New Product' above to list items woven by you."}</div>`
          : `<div class="market-meta-line">${state.lang === "te" ? "మీ వెతుకులాటకు సరిపోయే వస్త్రాలు కనుగొనబడలేదు." : "No handloom products matched your search."}</div>`;
      }
      prodRes.products.forEach((p) => {
        const card = document.createElement("article");
        card.className = "market-card";
        const isOwner = state.user && state.user.user_id === p.weaver_id;
        const saved = state.wishlistIds.has(p.product_id);
        const stockClass = p.stock === 0 ? "out" : p.stock <= 3 ? "low" : "";
        const stockText =
          state.lang === "te"
            ? p.stock === 0
              ? "స్టాక్ లేదు"
              : p.stock <= 3
              ? `${p.stock} మాత్రమే ఉన్నాయి`
              : `అందుబాటులో ఉంది (${p.stock})`
            : p.stock === 0
            ? "Out of Stock"
            : p.stock <= 3
            ? `Only ${p.stock} left`
            : `In Stock (${p.stock})`;
        const title = state.lang === "te" && p.name_te ? p.name_te : p.name;

        card.innerHTML = `
          <div class="product-img-wrap">
            ${p.image_url ? `<img src="${p.image_url}" class="mp-product-img" alt="${title}" />` : ""}
            <button type="button" class="btn-product-speak" title="🔊">🔊</button>
            ${isCustomer ? `<button type="button" class="btn-wishlist-heart ${saved ? "saved" : ""}" title="♡">${saved ? "♥" : "♡"}</button>` : ""}
            <span class="stock-badge ${stockClass}">${stockText}</span>
          </div>
          <div class="market-card-top">
            <div>
              <span class="market-cat-tag">${p.category} • ${p.material}</span>
              <h3>${title}</h3>
            </div>
            <span class="growth-pill">₹${Number(p.price).toLocaleString("en-IN")}</span>
          </div>
          <div class="market-meta-line">🧵 ${p.weaver_name} (${p.weaver_location || "Telangana"}) • ⭐ ${p.avg_rating || (state.lang === "te" ? "కొత్తది" : "New")} (${p.review_count || 0})</div>
          <div class="card-btn-row">
            <button type="button" class="btn-secondary btn-sm btn-view-prod">${state.lang === "te" ? "వివరాలు & రివ్యూలు" : "View Details"}</button>
            ${isCustomer && p.stock > 0 ? `<button type="button" class="btn-primary btn-sm btn-add-bag">🛍️ ${state.lang === "te" ? "బ్యాగ్‌లో చేర్చు" : "Add to Bag"}</button>` : ""}
            ${isOwner ? `<button type="button" class="btn-danger-outline btn-sm btn-del-prod">${state.lang === "te" ? "తొలగించు" : "Delete"}</button>` : ""}
          </div>
        `;

        card.querySelector(".btn-product-speak").addEventListener("click", () => speakProductCard(p));
        card.querySelector(".btn-view-prod").addEventListener("click", () => openProductDetailModal(p.product_id));

        const wishBtn = card.querySelector(".btn-wishlist-heart");
        if (wishBtn) {
          wishBtn.addEventListener("click", async () => {
            const wRes = await api("/api/wishlist/toggle", {
              method: "POST",
              body: { product_id: p.product_id },
            });
            state.wishlistIds = new Set(wRes.product_ids || []);
            await refreshCustomerBadges();
            await loadMarketplace();
            showDashAlert(getMsg(wRes), "success");
          });
        }

        const bagBtn = card.querySelector(".btn-add-bag");
        if (bagBtn) {
          bagBtn.addEventListener("click", () => addToCustomerBag(p.product_id));
        }

        const delBtn = card.querySelector(".btn-del-prod");
        if (delBtn) {
          delBtn.addEventListener("click", async () => {
            const delRes = await api(`/api/marketplace/products/${p.product_id}`, { method: "DELETE" });
            showDashAlert(getMsg(delRes), "success");
            await loadMarketplace();
          });
        }
        grid.appendChild(card);
      });
    } catch (err) {
      showDashAlert(err.message, "error");
    }
  }

  async function loadCustomerTailoringStudio() {
    if (!state.user || state.user.role !== "customer") return;
    try {
      const artRes = await api("/api/marketplace/artisans?role=tailor");
      state.tailorsList = artRes.tailors || [];
      const list = $("customerTailorsList");
      list.innerHTML = "";

      if (!state.tailorsList.length) {
        list.innerHTML = `<div class="market-meta-line">${state.lang === "te" ? "నమోదిత టైలర్లు లేరు." : "No registered tailors yet."}</div>`;
        return;
      }

      const currentSelectedId = $("ctTailorId").value;
      state.tailorsList.forEach((tl) => {
        const card = document.createElement("div");
        const isSel = currentSelectedId === tl.user_id;
        card.className = `tailor-select-card ${isSel ? "selected" : ""}`;
        const expText =
          state.lang === "te"
            ? `${tl.experience_years} సంవత్సరాల అనుభవం`
            : `${tl.experience_years} yrs experience`;
        const specs = (tl.specialty_garments || []).map((s) => `<span class="factor-tag-ok">${s}</span>`).join("");

        card.innerHTML = `
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px;">
            <div>
              <strong>${tl.name}</strong>
              <div class="market-meta-line">📍 ${tl.location || "Telangana"} • 📱 +91-${tl.phone} • ${expText} • ${tl.completed_orders || 0} ${state.lang === "te" ? "ఆర్డర్లు" : "orders"}</div>
            </div>
            <div style="display:flex;gap:6px;flex-wrap:wrap;">
              <button type="button" class="btn-secondary btn-sm btn-chat-tailor-phone">💬 ${state.lang === "te" ? "చాట్" : "Chat"}</button>
              <button type="button" class="btn-primary btn-sm btn-pick-tailor">${isSel ? (state.lang === "te" ? "✓ ఎంచుకోబడింది" : "✓ Selected") : (state.lang === "te" ? "ఎంచుకోండి" : "Select Tailor")}</button>
            </div>
          </div>
          <div class="factor-tags" style="margin-top:8px;">${specs}</div>
          ${tl.portfolio_url ? `<div class="market-meta-line" style="margin-top:6px;">🔗 ${tl.portfolio_url}</div>` : ""}
        `;
        card.querySelector(".btn-chat-tailor-phone").addEventListener("click", () => {
          openInteractWithPhone(tl.phone);
        });
        card.querySelector(".btn-pick-tailor").addEventListener("click", () => {
          $("ctTailorId").value = tl.user_id;
          $("selectedTailorInfo").innerHTML = `<strong>${tl.name}</strong> • ${expText} • ${tl.services || ""}`;
          loadCustomerTailoringStudio();
        });
        list.appendChild(card);
      });
    } catch (err) {
      showDashAlert(err.message, "error");
    }
  }

  function renderCheckoutBill() {
    const subtotal = Number(state.cartData.subtotal || 0);
    const hasTailor = Boolean($("chkTailorSelect") && $("chkTailorSelect").value);
    const tailoringFee = hasTailor ? 650 : 0;
    const grandTotal = subtotal + tailoringFee;
    $("checkoutBillBox").innerHTML = `
      <div style="display:flex;justify-content:space-between;"><span>${state.lang === "te" ? "వస్తువుల మొత్తం" : "Items Subtotal"}</span><strong>₹${subtotal.toLocaleString("en-IN")}</strong></div>
      ${
        hasTailor
          ? `<div style="display:flex;justify-content:space-between;"><span>${state.lang === "te" ? "టైలరింగ్ ఫీజు" : "Custom Tailoring"}</span><strong>₹650</strong></div>`
          : ""
      }
      <div style="display:flex;justify-content:space-between;"><span>${state.lang === "te" ? "డెలివరీ చార్జీ" : "Handloom Delivery"}</span><strong style="color:var(--teal);">${state.lang === "te" ? "ఉచితం" : "FREE"}</strong></div>
      <hr style="border:none;border-top:1px solid var(--border);margin:4px 0;" />
      <div style="display:flex;justify-content:space-between;font-size:1.05rem;"><strong>${state.lang === "te" ? "మొత్తం చెల్లింపు" : "Grand Total"}</strong><strong style="color:var(--burgundy);">₹${grandTotal.toLocaleString("en-IN")}</strong></div>
    `;
  }

  async function loadCart() {
    if (!state.user || state.user.role !== "customer") return;
    try {
      const [cartRes, artRes] = await Promise.all([
        api("/api/cart"),
        api("/api/marketplace/artisans?role=tailor"),
      ]);
      state.cartData = cartRes;
      await refreshCustomerBadges();

      const sel = $("chkTailorSelect");
      if (sel) {
        const curVal = sel.value;
        const tailors = artRes.tailors || [];
        sel.innerHTML = `<option value="">${
          state.lang === "te"
            ? "చేనేత వస్త్రం మాత్రమే (మాస్టర్ టైలర్లకు చూపించబడుతుంది)"
            : "Handloom Product Only (Open to Master Tailors)"
        }</option>`;
        tailors.forEach((tl) => {
          const opt = document.createElement("option");
          opt.value = tl.user_id;
          opt.textContent = `${tl.name} (${tl.experience_years || 0} yrs • ${tl.location || "TS"}) + ₹650`;
          sel.appendChild(opt);
        });
        if (curVal) sel.value = curVal;
      }

      const list = $("cartItemsList");
      list.innerHTML = "";
      if (!cartRes.items.length) {
        list.innerHTML = `
          <div class="market-meta-line">${state.lang === "te" ? "మీ షాపింగ్ బ్యాగ్ ఖాళీగా ఉంది." : "Your shopping bag is currently empty."}</div>
          <button type="button" class="btn-secondary btn-sm" id="btnShopFromEmptyCart">${state.lang === "te" ? "షాపింగ్ ప్రారంభించండి" : "Browse Handloom Store"}</button>
        `;
        $("btnShopFromEmptyCart").addEventListener("click", () => setWorkspaceTab("marketplace"));
        $("btnPlaceOrderCheckout").disabled = true;
      } else {
        $("btnPlaceOrderCheckout").disabled = false;
        cartRes.items.forEach((it) => {
          const row = document.createElement("div");
          row.className = "cart-row";
          row.innerHTML = `
            ${it.image_url ? `<img src="${it.image_url}" class="cart-thumb" alt="${it.name}" />` : ""}
            <div class="cart-info">
              <strong>${state.lang === "te" && it.name_te ? it.name_te : it.name}</strong>
              <div class="market-meta-line">🧵 ${it.weaver_name} • ₹${Number(it.price).toLocaleString("en-IN")} each</div>
              <div style="margin-top:6px;display:flex;align-items:center;gap:12px;flex-wrap:wrap;">
                <div class="qty-stepper">
                  <button type="button" class="qty-btn btn-qty-dec">−</button>
                  <span>${it.quantity}</span>
                  <button type="button" class="qty-btn btn-qty-inc">+</button>
                </div>
                <strong>₹${Number(it.line_total).toLocaleString("en-IN")}</strong>
                <button type="button" class="link-btn btn-rem-cart" style="color:var(--burgundy);">${state.lang === "te" ? "తొలగించు" : "Remove"}</button>
              </div>
            </div>
          `;
          row.querySelector(".btn-qty-dec").addEventListener("click", async () => {
            await api(`/api/cart/${it.cart_item_id}`, { method: "PATCH", body: { quantity: it.quantity - 1 } });
            await loadCart();
          });
          row.querySelector(".btn-qty-inc").addEventListener("click", async () => {
            try {
              await api(`/api/cart/${it.cart_item_id}`, { method: "PATCH", body: { quantity: it.quantity + 1 } });
              await loadCart();
            } catch (err) {
              showDashAlert(err.message, "error");
            }
          });
          row.querySelector(".btn-rem-cart").addEventListener("click", async () => {
            await api(`/api/cart/${it.cart_item_id}`, { method: "DELETE" });
            await loadCart();
          });
          list.appendChild(row);
        });
      }
      renderCheckoutBill();
    } catch (err) {
      showDashAlert(err.message, "error");
    }
  }

  async function loadWishlist() {
    if (!state.user || state.user.role !== "customer") return;
    try {
      const data = await api("/api/wishlist");
      const grid = $("wishlistGrid");
      grid.innerHTML = "";
      if (!data.items.length) {
        grid.innerHTML = `<div class="market-meta-line">${state.lang === "te" ? "మీరు ఇంకా ఏ వస్త్రాలను సేవ్ చేయలేదు." : "Your wishlist is empty. Tap ♡ on any item in the store to save it here."}</div>`;
        return;
      }
      data.items.forEach((p) => {
        const card = document.createElement("article");
        card.className = "market-card";
        card.innerHTML = `
          ${p.image_url ? `<img src="${p.image_url}" class="mp-product-img" alt="${p.name}" />` : ""}
          <div class="market-card-top">
            <div><span class="market-cat-tag">${p.category}</span><h3>${state.lang === "te" && p.name_te ? p.name_te : p.name}</h3></div>
            <span class="growth-pill">₹${Number(p.price).toLocaleString("en-IN")}</span>
          </div>
          <div class="card-btn-row">
            ${p.stock > 0 ? `<button type="button" class="btn-primary btn-sm btn-wl-bag">🛍️ Move to Bag</button>` : ""}
            <button type="button" class="btn-danger-outline btn-sm btn-wl-rem">Remove</button>
          </div>
        `;
        const bBtn = card.querySelector(".btn-wl-bag");
        if (bBtn) {
          bBtn.addEventListener("click", async () => {
            await addToCustomerBag(p.product_id);
            setWorkspaceTab("cart");
          });
        }
        card.querySelector(".btn-wl-rem").addEventListener("click", async () => {
          await api("/api/wishlist/toggle", { method: "POST", body: { product_id: p.product_id } });
          await refreshCustomerBadges();
          await loadWishlist();
        });
        grid.appendChild(card);
      });
    } catch (err) {
      showDashAlert(err.message, "error");
    }
  }

  function _renderSupportTopics() {
    const box = $("supportQuickTopics");
    if (!box) return;
    const isTe = state.lang === "te";
    const topics = isTe
      ? [
          "నా ఆర్డర్ స్థితి ఏమిటి?",
          "టైలర్ మరియు కొలతలు ఎలా ఎంచుకోవాలి?",
          "COD, UPI, కార్డ్ చెల్లింపుల వివరాలు",
          "7 రోజుల రిటర్న్ & పట్టు చీర సంరక్షణ",
          "పండుగ చీరలను సిఫార్సు చేయండి",
        ]
      : [
          "Where is my latest order?",
          "How do I choose a tailor & enter measurements?",
          "COD, UPI & Debit/Credit Card payment help",
          "7-day return policy & silk saree care",
          "Recommend trending festive sarees",
        ];
    box.innerHTML = "";
    topics.forEach((q) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "filter-pill";
      btn.textContent = q;
      btn.addEventListener("click", () => sendCustomerSupportMessage(q));
      box.appendChild(btn);
    });
  }

  function _appendSupportBubble(msgObj) {
    const thread = $("supportChatThread");
    if (!thread) return;
    const isBot = msgObj.sender === "assistant";
    const wrap = document.createElement("div");
    wrap.className = isBot ? "support-msg-assistant" : "support-msg-customer";
    if (isBot) wrap.setAttribute("data-spoken", msgObj.message || "");
    wrap.style.cssText = isBot
      ? "align-self:flex-start;max-width:85%;background:#ffffff;border:1px solid var(--border);border-radius:14px 14px 14px 4px;padding:10px 14px;box-shadow:0 2px 6px rgba(0,0,0,0.04);"
      : "align-self:flex-end;max-width:82%;background:#1e3a8a;color:#ffffff;border-radius:14px 14px 4px 14px;padding:10px 14px;";

    if (isBot) {
      const safeText = (msgObj.message || "").replace(/</g, "&lt;");
      wrap.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:4px;">
          <strong style="font-size:0.78rem;color:var(--teal);">✨ ${msgObj.provider || "Customer Support"}</strong>
          <button type="button" class="link-btn btn-speak-sup" title="Listen" style="font-size:0.85rem;">🔊</button>
        </div>
        <div style="line-height:1.5;font-size:0.92rem;color:var(--ink);">${safeText}</div>
      `;
      wrap.querySelector(".btn-speak-sup").addEventListener("click", () => {
        window.voiceHelper.speak(msgObj.message, { force: true });
      });
    } else {
      const safeText = (msgObj.message || "").replace(/</g, "&lt;");
      wrap.innerHTML = `<div style="line-height:1.45;font-size:0.92rem;">${safeText}</div>`;
    }
    thread.appendChild(wrap);
    thread.scrollTop = thread.scrollHeight;
  }

  async function loadCustomerSupportChat() {
    if (!state.user || state.user.role !== "customer") return;
    _renderSupportTopics();
    try {
      const data = await api("/api/support/messages");
      const badge = $("supportEngineBadge");
      if (badge) {
        badge.textContent = data.gemini_configured
          ? "Google Gemini 2.0 Flash • Live Support"
          : "Customer Care AI (Set GEMINI_API_KEY in .env for Cloud Gemini)";
      }
      const thread = $("supportChatThread");
      thread.innerHTML = "";
      if (!data.messages || !data.messages.length) {
        const welcomeMsg =
          state.lang === "te"
            ? `నమస్కారం ${state.user.name}! నేను కళావస్త్ర AI కస్టమర్ సపోర్ట్ సహాయకుడిని. మీ ఆర్డర్లు, టైలరింగ్ కొలతలు, చెల్లింపులు లేదా చీరల గురించి ఏదైనా అడగండి.`
            : `Hello ${state.user.name}! Welcome to KalaVastra 24×7 Customer Support. Ask me about your orders, tailoring measurements, payments, returns, or handloom weaves.`;
        _appendSupportBubble({
          sender: "assistant",
          message: welcomeMsg,
          provider: data.model || "Customer Support",
        });
      } else {
        data.messages.forEach((m) => _appendSupportBubble(m));
      }
    } catch (err) {
      showDashAlert(err.message, "error");
    }
  }

  async function sendCustomerSupportMessage(text) {
    if (!state.user || state.user.role !== "customer") return;
    const btn = $("btnSendSupport");
    if (btn) btn.disabled = true;
    const thread = $("supportChatThread");
    // Remove empty welcome placeholder if first real turn
    if (thread && thread.children.length === 1 && !thread.querySelector(".support-msg-customer")) {
      thread.innerHTML = "";
    }
    _appendSupportBubble({ sender: "customer", message: text });

    const typingId = "supTypingTmp";
    if (thread) {
      const tp = document.createElement("div");
      tp.id = typingId;
      tp.className = "market-meta-line";
      tp.textContent = state.lang === "te" ? "సమాధానం సిద్ధమవుతోంది..." : "Support agent is typing...";
      thread.appendChild(tp);
      thread.scrollTop = thread.scrollHeight;
    }

    try {
      const res = await api("/api/support/chat", {
        method: "POST",
        body: { message: text, language: state.lang },
      });
      if ($(typingId)) $(typingId).remove();
      if (res.assistant_message) {
        _appendSupportBubble(res.assistant_message);
        window.voiceHelper.speak(res.assistant_message.message, { force: false });
      }
    } catch (err) {
      if ($(typingId)) $(typingId).remove();
      showDashAlert(err.message, "error");
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function refreshInteractBadge() {
    if (!state.user || (state.user.role !== "customer" && state.user.role !== "tailor")) return;
    try {
      const res = await api("/api/interact/contacts");
      const badge = $("interactBadge");
      if (badge) {
        badge.textContent = String(res.total_unread || 0);
        badge.classList.toggle("hidden", !res.total_unread);
      }
    } catch (_e) {}
  }

  function openInteractWithPhone(phone) {
    const clean = (phone || "").replace(/\D/g, "").slice(-10);
    if ($("interactPhoneInput")) $("interactPhoneInput").value = clean;
    setWorkspaceTab("interact", { announce: true });
    if (clean.length === 10) {
      openInteractThreadByPhone(clean);
    }
  }

  async function loadInteractContacts() {
    if (!state.user || (state.user.role !== "customer" && state.user.role !== "tailor")) return;
    try {
      const data = await api("/api/interact/contacts");
      const badge = $("interactBadge");
      if (badge) {
        badge.textContent = String(data.total_unread || 0);
        badge.classList.toggle("hidden", !data.total_unread);
      }
      const list = $("interactContactsList");
      if (!list) return;
      list.innerHTML = "";
      const contacts = data.contacts || [];
      if (!contacts.length) {
        list.innerHTML = `<div class="market-meta-line">${
          state.lang === "te" ? "ఇంకా కాంటాక్ట్‌లు నమోదు కాలేదు." : "No contacts registered yet."
        }</div>`;
        return;
      }
      contacts.forEach((c) => {
        const isSel = state.activeInteractPeer && state.activeInteractPeer.user_id === c.user_id;
        const card = document.createElement("div");
        card.className = `tailor-select-card ${isSel ? "selected" : ""}`;
        card.style.cursor = "pointer";
        const meta = c.role === "tailor"
          ? `📍 ${c.location || "TS"} • ${c.experience_years || 0} yrs`
          : (c.preferences || (state.lang === "te" ? "కస్టమర్" : "Registered Customer"));
        card.innerHTML = `
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
            <div>
              <strong>${c.name}</strong>
              <div class="market-meta-line">📱 +91-${c.phone} • ${meta}</div>
            </div>
            ${c.unread_count ? `<span class="notif-badge">${c.unread_count}</span>` : ""}
          </div>
          ${
            c.last_message
              ? `<div class="market-meta-line" style="margin-top:4px;color:var(--teal);font-weight:600;">💬 ${c.last_message.slice(0, 55)}</div>`
              : ""
          }
        `;
        card.addEventListener("click", () => {
          $("interactPhoneInput").value = c.phone;
          openInteractThreadByPhone(c.phone);
        });
        list.appendChild(card);
      });
    } catch (err) {
      showDashAlert(err.message, "error");
    }
  }

  function _renderInteractMessages(peer, messages) {
    state.activeInteractPeer = peer;
    const titleEl = $("interactPeerTitle");
    const metaEl = $("interactPeerMeta");
    const thread = $("interactChatThread");
    const isTe = state.lang === "te";

    if (titleEl) {
      titleEl.textContent = `${peer.name} (+91-${peer.phone})`;
    }
    if (metaEl) {
      metaEl.textContent =
        peer.role === "tailor"
          ? `${peer.services || "Tailoring"} • ${peer.experience_years || 0} yrs • ${peer.location || ""}`
          : `${isTe ? "నమోదిత కస్టమర్" : "Registered Customer"}`;
    }

    if (!thread) return;
    thread.innerHTML = "";
    if (!messages.length) {
      thread.innerHTML = `<div class="market-meta-line">${
        isTe
          ? `${peer.name} (+91-${peer.phone}) తో చాట్ ప్రారంభించండి.`
          : `Connected with ${peer.name} (+91-${peer.phone}). Send your first message below!`
      }</div>`;
      return;
    }

    messages.forEach((m) => {
      const isSelf = state.user && m.sender_id === state.user.user_id;
      const bubble = document.createElement("div");
      bubble.className = "interact-msg-item";
      bubble.setAttribute("data-spoken", m.message || "");
      bubble.style.cssText = isSelf
        ? "align-self:flex-end;max-width:82%;background:#0f766e;color:#ffffff;border-radius:14px 14px 4px 14px;padding:10px 14px;"
        : "align-self:flex-start;max-width:84%;background:#ffffff;border:1px solid var(--border);border-radius:14px 14px 14px 4px;padding:10px 14px;";
      const safeMsg = (m.message || "").replace(/</g, "&lt;");
      bubble.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:3px;font-size:0.75rem;opacity:0.85;">
          <span>${isSelf ? (isTe ? "మీరు" : "You") : peer.name} (+91-${m.sender_phone})</span>
          <button type="button" class="link-btn btn-speak-ic" style="color:inherit;font-size:0.82rem;">🔊</button>
        </div>
        <div style="line-height:1.45;font-size:0.92rem;">${safeMsg}</div>
      `;
      bubble.querySelector(".btn-speak-ic").addEventListener("click", () => {
        window.voiceHelper.speak(m.message, { force: true });
      });
      thread.appendChild(bubble);
    });
    thread.scrollTop = thread.scrollHeight;
  }

  async function openInteractThreadByPhone(rawPhone) {
    try {
      const data = await api(`/api/interact/messages?peer_phone=${encodeURIComponent(rawPhone.trim())}`);
      _renderInteractMessages(data.peer, data.messages || []);
      await loadInteractContacts();
      await refreshNotificationBadge();
    } catch (err) {
      showDashAlert(err.message, "error");
      window.voiceHelper.speak(err.message, { force: true });
    }
  }

  async function sendInteractDirectMessage(text) {
    const phone =
      ($("interactPhoneInput") && $("interactPhoneInput").value.trim()) ||
      (state.activeInteractPeer && state.activeInteractPeer.phone) ||
      "";
    if (!phone) {
      const errMsg =
        state.lang === "te"
          ? "దయచేసి ముందుగా మొబైల్ నంబర్ నమోదు చేయండి లేదా ఒక కాంటాక్ట్ ఎంచుకోండి."
          : "Please enter a 10-digit mobile number or select a contact first.";
      showDashAlert(errMsg, "error");
      window.voiceHelper.speak(errMsg, { force: true });
      return;
    }
    try {
      await api("/api/interact/send", {
        method: "POST",
        body: { recipient_phone: phone, message: text },
      });
      await openInteractThreadByPhone(phone);
    } catch (err) {
      showDashAlert(err.message, "error");
      window.voiceHelper.speak(err.message, { force: true });
    }
  }

  async function refreshNotificationBadge() {
    if (!state.user) return;
    try {
      const data = await api("/api/notifications");
      const badge = $("notifBadge");
      if (badge) {
        badge.textContent = String(data.unread_count || 0);
        badge.classList.toggle("hidden", !data.unread_count);
      }
    } catch (_err) {}
  }

  async function loadOrdersAndNotifications() {
    try {
      const [ordRes, enqRes, ntfRes] = await Promise.all([
        api("/api/orders"),
        api("/api/enquiries"),
        api("/api/notifications"),
      ]);

      const a = ntfRes.analytics;
      $("systemAnalyticsRow").innerHTML = `
        <div class="summary-kpi-card"><div class="summary-kpi-label">Marketplace Products</div><div class="summary-kpi-val">${a.total_products}</div></div>
        <div class="summary-kpi-card"><div class="summary-kpi-label">Artisans (Weavers/Tailors)</div><div class="summary-kpi-val">${a.total_weavers} / ${a.total_tailors}</div></div>
        <div class="summary-kpi-card"><div class="summary-kpi-label">Total Orders</div><div class="summary-kpi-val">${a.total_orders}</div></div>
        <div class="summary-kpi-card"><div class="summary-kpi-label">${state.lang === "te" ? "AI డిజైన్లు" : "AI Designs"}</div><div class="summary-kpi-val">${a.total_ai_designs}</div></div>
      `;

      const oGrid = $("ordersGrid");
      oGrid.innerHTML = "";
      if (!ordRes.orders.length) {
        oGrid.innerHTML = `<div class="market-meta-line">No orders yet. Customers can place orders from the Marketplace tab!</div>`;
      }
      ordRes.orders.forEach((o) => {
        const card = document.createElement("article");
        card.className = "market-card";
        const isArtisan = state.user && (state.user.role === "weaver" || state.user.role === "tailor");
        const isCustomer = state.user && state.user.role === "customer";
        const isTe = state.lang === "te";
        const itemsSummary = (o.items && o.items.length)
          ? o.items.map((it) => `${isTe && it.name_te ? it.name_te : it.name} ×${it.quantity}`).join(", ")
          : `${o.product_name || "Handloom Order"} (×${o.quantity || 1})`;
        const stages = [
          "Order Placed",
          "Order Confirmed",
          "Order Processing",
          "Production Started",
          "Tailoring Started",
          "Shipped",
          "Out for Delivery",
          "Delivered",
        ];
        const postReturnStatuses = [
          "Return Requested",
          "Exchange Requested",
          "Return Approved",
          "Exchange Approved",
          "Pickup Scheduled",
          "Returned & Refunded",
          "Exchanged",
          "Return Rejected",
        ];
        const canonStatus = o.canonical_status || o.status || "Order Placed";
        const isPostRet = postReturnStatuses.includes(canonStatus);
        const stageIdx = isPostRet ? stages.length - 1 : stages.indexOf(canonStatus);
        const stepperHtml = canonStatus === "Cancelled"
          ? `<div class="factor-tag-miss">✕ Order Cancelled</div>`
          : `<div class="order-stepper" style="flex-wrap:wrap;gap:4px;">${stages.map((st, idx) => `<div class="order-step ${idx <= stageIdx ? "done" : ""}" style="font-size:0.7rem;padding:3px 6px;">${st}</div>`).join("")}${isPostRet ? `<div class="order-step done" style="font-size:0.7rem;padding:3px 6px;background:#fef3c7;color:#92400e;border-color:#f59e0b;">${canonStatus}</div>` : ""}</div>`;

        const nextBtnMap = {
          "Order Placed": { st: "Order Confirmed", label: isTe ? "ఆర్డర్ నిర్ధారించు" : "Confirm Order" },
          "Order Confirmed": { st: "Order Processing", label: isTe ? "ప్రాసెసింగ్ ప్రారంభించు" : "Start Processing" },
          "Order Processing": { st: "Production Started", label: isTe ? "నేత తయారీ ప్రారంభించు" : "Start Production" },
          "Production Started": { st: o.tailor_id ? "Tailoring Started" : "Shipped", label: o.tailor_id ? (isTe ? "టైలరింగ్ ప్రారంభించు" : "Start Tailoring") : (isTe ? "షిప్ చేయండి" : "Mark Shipped") },
          "Tailoring Started": { st: "Shipped", label: isTe ? "షిప్ చేయండి" : "Mark Shipped" },
          "Shipped": { st: "Out for Delivery", label: isTe ? "డెలివరీకి పంపండి" : "Out for Delivery" },
          "Out for Delivery": { st: "Delivered", label: isTe ? "డెలివరీ పూర్తయింది" : "Mark Delivered" },
        };
        const nextAct = nextBtnMap[canonStatus];
        const ret = o.return_exchange;

        let retBoxHtml = "";
        let retActionBtns = "";
        if (ret) {
          const isRet = ret.request_type === "Return";
          const retDetailLine = isRet
            ? `${isTe ? "రిఫండ్" : "Refund"}: ₹${Number(ret.refund_amount || 0).toLocaleString("en-IN")} (${ret.refund_method || "UPI"})`
            : `${isTe ? "మార్పిడి కోరిక" : "Exchange Pref"}: ${ret.exchange_preference || "Different shade/size"}`;
          retBoxHtml = `
            <div style="margin:8px 0;padding:8px 10px;border-radius:8px;background:#fffbeb;border:1px solid #fde68a;font-size:0.83rem;">
              <div><strong>${isRet ? (isTe ? "↩️ రిటర్న్" : "↩️ Return") : (isTe ? "🔄 మార్పిడి (Exchange)" : "🔄 Exchange")}:</strong> <span class="market-cat-tag">${ret.status}</span> (${ret.request_id})</div>
              <div>${isTe ? "కారణం" : "Reason"}: ${ret.reason}${ret.details ? ` — ${ret.details}` : ""}</div>
              <div style="color:#92400e;">${retDetailLine}</div>
              ${ret.resolution_note ? `<div style="color:var(--teal);">${ret.resolution_note}</div>` : ""}
            </div>
          `;
          if (isArtisan) {
            if (ret.status === "Requested") {
              retActionBtns = `
                <button type="button" class="btn-primary btn-sm btn-ret-status" data-req="${ret.request_id}" data-st="Approved">${isTe ? "ఆమోదించు (+SMS)" : "Approve (+SMS)"}</button>
                <button type="button" class="btn-danger-outline btn-sm btn-ret-status" data-req="${ret.request_id}" data-st="Rejected">${isTe ? "తిరస్కరించు" : "Decline"}</button>
              `;
            } else if (ret.status === "Approved") {
              retActionBtns = `<button type="button" class="btn-secondary btn-sm btn-ret-status" data-req="${ret.request_id}" data-st="Pickup Scheduled">${isTe ? "పికప్ షెడ్యూల్ (+SMS)" : "Schedule Pickup (+SMS)"}</button>`;
            } else if (ret.status === "Pickup Scheduled") {
              const finSt = isRet ? "Refunded" : "Exchanged";
              const finLabel = isRet ? (isTe ? "రిఫండ్ పూర్తి (+SMS)" : "Complete Refund (+SMS)") : (isTe ? "ఎక్స్చేంజ్ పంపండి (+SMS)" : "Dispatch Exchange (+SMS)");
              retActionBtns = `<button type="button" class="btn-primary btn-sm btn-ret-status" data-req="${ret.request_id}" data-st="${finSt}">${finLabel}</button>`;
            }
          }
        }

        card.innerHTML = `
          <div class="market-card-top">
            <div>
              <span class="market-cat-tag">${o.order_id} • ${o.tracking_id || ""} • ${o.payment_method || "COD"}</span>
              <h3>${itemsSummary}</h3>
            </div>
            <span class="growth-pill">₹${Number(o.total_amount).toLocaleString("en-IN")}</span>
          </div>
          ${stepperHtml}
          <div class="market-meta-line">Weaver: ${o.weaver_name || "—"} | Tailor: ${o.tailor_name || "None"}</div>
          ${o.shipping_address ? `<div class="market-meta-line">📍 ${o.shipping_address}</div>` : ""}
          <div class="market-meta-line">Notes: ${o.customization_notes || "Standard"}</div>
          ${retBoxHtml}
          <div class="card-btn-row">
            ${isArtisan && nextAct ? `<button type="button" class="btn-primary btn-sm btn-ord-status" data-st="${nextAct.st}">${nextAct.label} (+SMS)</button>` : ""}
            ${retActionBtns}
            ${isCustomer ? `<button type="button" class="btn-secondary btn-sm btn-open-track">📦 ${isTe ? "ట్రాక్ & SMS" : "Track & SMS"}</button>` : ""}
            ${isCustomer && canonStatus === "Delivered" && !ret ? `<button type="button" class="btn-secondary btn-sm btn-open-ret" data-rtype="Return">${t("returnBtn")}</button><button type="button" class="btn-secondary btn-sm btn-open-ret" data-rtype="Exchange">${t("exchangeBtn")}</button>` : ""}
            ${isCustomer && ["Pending", "Order Placed", "Order Confirmed"].includes(canonStatus) ? `<button type="button" class="btn-danger-outline btn-sm btn-ord-status" data-st="Cancelled">${isTe ? "ఆర్డర్ రద్దు" : "Cancel Order"}</button>` : ""}
          </div>
        `;
        const trackBtn = card.querySelector(".btn-open-track");
        if (trackBtn) {
          trackBtn.addEventListener("click", () => {
            state.activeTrackRef = o.tracking_id || o.order_id;
            setWorkspaceTab("tracking");
          });
        }
        card.querySelectorAll(".btn-open-ret").forEach((rBtn) => {
          rBtn.addEventListener("click", () => {
            openReturnExchangeModal(o, rBtn.getAttribute("data-rtype"));
          });
        });
        card.querySelectorAll(".btn-ret-status").forEach((rsBtn) => {
          rsBtn.addEventListener("click", async () => {
            const reqId = rsBtn.getAttribute("data-req");
            const nextRetSt = rsBtn.getAttribute("data-st");
            const res = await api(`/api/returns/${reqId}/status`, {
              method: "PATCH",
              body: { status: nextRetSt },
            });
            showDashAlert(getMsg(res), "success");
            if (res.sms_notification && res.sms_notification.preview) {
              showSmsToast(o.customer_phone || "", res.sms_notification.preview);
            }
            await loadOrdersAndNotifications();
          });
        });
        card.querySelectorAll(".btn-ord-status").forEach((btn) => {
          btn.addEventListener("click", async () => {
            const nextSt = btn.getAttribute("data-st");
            const res = await api(`/api/orders/${o.order_id}/status`, { method: "PATCH", body: { status: nextSt } });
            showDashAlert(getMsg(res), "success");
            if (res.sms_notification && res.sms_notification.preview) {
              showSmsToast(o.customer_phone || "", res.sms_notification.preview);
            }
            await loadOrdersAndNotifications();
          });
        });
        oGrid.appendChild(card);
      });

      const eList = $("enquiriesList");
      eList.innerHTML = enqRes.enquiries.length ? "" : `<div class="market-meta-line">No enquiries yet.</div>`;
      enqRes.enquiries.forEach((eq) => {
        const div = document.createElement("div");
        div.className = "stack-item";
        const canReply = state.user && state.user.user_id === eq.artisan_id && !eq.reply;
        div.innerHTML = `
          <div><strong>${eq.subject}</strong> (${eq.status})</div>
          <div>${eq.customer_name} → ${eq.artisan_name}: "${eq.message}"</div>
          ${eq.reply ? `<div style="color:var(--teal);margin-top:4px;"><strong>Reply:</strong> ${eq.reply}</div>` : ""}
          ${canReply ? `<button type="button" class="btn-secondary btn-sm btn-reply-enq" style="margin-top:6px;">Reply</button>` : ""}
        `;
        const rBtn = div.querySelector(".btn-reply-enq");
        if (rBtn) {
          rBtn.addEventListener("click", async () => {
            const txt = window.prompt("Enter reply to customer:");
            if (!txt) return;
            await api(`/api/enquiries/${eq.enquiry_id}/reply`, { method: "POST", body: { reply: txt } });
            await loadOrdersAndNotifications();
          });
        }
        eList.appendChild(div);
      });

      const nList = $("notificationsList");
      nList.innerHTML = ntfRes.notifications.length ? "" : `<div class="market-meta-line">No notifications yet.</div>`;
      ntfRes.notifications.forEach((n) => {
        const div = document.createElement("div");
        div.className = `stack-item ${n.is_read ? "" : "unread"}`;
        div.innerHTML = `<strong>${n.title}</strong><div>${n.message}</div>`;
        nList.appendChild(div);
      });
    } catch (err) {
      showDashAlert(err.message, "error");
    }
  }

  // ==================== SMS CONSENT, VERIFICATION & REAL-TIME TRACKING ====================
  function syncCustomerSmsBadges() {
    if (!state.user) return;
    const isTe = state.lang === "te";
    const verified = !!state.user.phone_verified;
    const consent = state.user.sms_consent !== false;
    const digits = String(state.user.phone || "");
    const masked = digits.length >= 10 ? `+91-XXXXXX${digits.slice(-4)}` : digits;

    const verifyText = verified
      ? (isTe ? `✓ OTP ధృవీకరించబడింది (${masked})` : `✓ OTP Verified (${masked})`)
      : (isTe ? `మొబైల్: ${masked} (ధృవీకరించలేదు)` : `Mobile: ${masked} (Unverified)`);

    if ($("chkPhoneVerifyBadge")) {
      $("chkPhoneVerifyBadge").textContent = verifyText;
      $("chkPhoneVerifyBadge").className = verified ? "factor-tag-ok" : "factor-tag";
    }
    if ($("chkSmsConsent")) $("chkSmsConsent").checked = consent;

    if ($("dashPhoneVerifyBadge")) {
      $("dashPhoneVerifyBadge").textContent = verified ? (isTe ? "✓ ధృవీకరించబడింది" : "✓ OTP Verified") : (isTe ? "ధృవీకరించలేదు" : "Unverified");
      $("dashPhoneVerifyBadge").className = verified ? "factor-tag-ok" : "factor-tag";
    }
    if ($("dashMaskedMobileLine")) {
      $("dashMaskedMobileLine").textContent = `${isTe ? "నమోదిత మొబైల్" : "Registered Mobile"}: ${masked}`;
    }
    if ($("chkGlobalSmsConsent")) $("chkGlobalSmsConsent").checked = consent;
  }

  function renderTrackingBundleHtml(bundle) {
    const isTe = state.lang === "te";
    const itemsText = (bundle.items && bundle.items.length)
      ? bundle.items.map((it) => `${isTe && it.name_te ? it.name_te : it.name} ×${it.quantity}`).join(", ")
      : (bundle.order_id || "Handloom Order");
    const stepsHtml = (bundle.timeline || [])
      .map((st) => {
        const dotColor = st.completed ? "#0f766e" : "#cbd5e1";
        const bg = st.is_current ? "#ecfdf5" : st.completed ? "#f8fafc" : "#ffffff";
        const ts = st.timestamp ? new Date(st.timestamp).toLocaleString() : (isTe ? "వేచి ఉంది" : "Pending");
        const desc = isTe ? (st.description_te || st.description_en) : st.description_en;
        return `
          <div style="display:flex;gap:12px;align-items:flex-start;padding:10px 12px;border-radius:10px;background:${bg};border:1px solid ${st.is_current ? "#0f766e" : "var(--border)"};">
            <div style="width:14px;height:14px;border-radius:999px;background:${dotColor};margin-top:4px;flex-shrink:0;"></div>
            <div style="flex:1;">
              <div style="display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;">
                <strong>${st.step}${st.is_current ? ` (${isTe ? "ప్రస్తుత స్థితి" : "Current"})` : ""}</strong>
                <span style="font-size:0.78rem;color:var(--muted);">${ts}</span>
              </div>
              <div style="font-size:0.84rem;color:var(--muted);">${desc || ""}</div>
              ${st.note ? `<div style="font-size:0.8rem;color:var(--teal);margin-top:2px;">${st.note}</div>` : ""}
            </div>
          </div>
        `;
      })
      .join("");

    const smsMini = (bundle.sms_history || [])
      .slice(0, 4)
      .map(
        (s) => `
          <div style="font-size:0.82rem;padding:8px 10px;border-radius:8px;background:#f8fafc;border:1px solid var(--border);margin-top:6px;">
            <div><strong>${s.message_type}</strong> • <span class="factor-tag-ok">${s.delivery_status}</span> • ${s.masked_mobile}</div>
            <div style="color:var(--muted);margin-top:3px;">${s.message_content}</div>
          </div>
        `
      )
      .join("");

    return `
      <div style="padding:12px;border-radius:12px;background:#faf6ee;border:1px solid var(--border);margin-bottom:10px;">
        <div style="display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;">
          <strong>${bundle.order_id} • ${bundle.tracking_id}</strong>
          <span class="growth-pill">₹${Number(bundle.total_amount || 0).toLocaleString("en-IN")}</span>
        </div>
        <div class="market-meta-line" style="margin-top:4px;">${itemsText} • ${bundle.masked_mobile || ""}</div>
        <div class="market-meta-line">${isTe ? "డెలివరీ చిరునామా" : "Address"}: ${bundle.shipping_address || "—"}</div>
      </div>
      <div class="stack-list">${stepsHtml}</div>
      ${smsMini ? `<div style="margin-top:12px;"><strong>${isTe ? "ఈ ఆర్డర్ SMS అలర్ట్‌లు" : "SMS Alerts Sent for This Order"}:</strong>${smsMini}</div>` : ""}
    `;
  }

  async function loadTrackedOrderDetails(ref) {
    try {
      const bundle = await api(`/api/orders/track?order_ref=${encodeURIComponent(ref)}`);
      if ($("dashTrackOrderInput")) $("dashTrackOrderInput").value = bundle.tracking_id || bundle.order_id;
      if ($("trackResultMeta")) {
        $("trackResultMeta").textContent = `${bundle.tracking_id} • ${bundle.canonical_status}`;
      }
      if ($("dashTrackingTimelineBox")) {
        $("dashTrackingTimelineBox").innerHTML = renderTrackingBundleHtml(bundle);
      }
    } catch (err) {
      showDashAlert(err.message, "error");
    }
  }

  async function loadSmsHistoryTable() {
    try {
      const res = await api("/api/sms/history");
      const gw = res.gateway || {};
      const isTe = state.lang === "te";
      if ($("smsGatewayBadge")) {
        $("smsGatewayBadge").textContent = `${(gw.provider || "dev").toUpperCase()} • DLT Sender: ${gw.dlt_sender_id || "KLVSTR"}`;
      }
      if ($("smsHistorySub")) {
        $("smsHistorySub").textContent = `${res.masked_mobile || ""} • ${
          res.phone_verified ? (isTe ? "OTP ధృవీకరించబడింది" : "OTP Verified") : (isTe ? "OTP ధృవీకరణ పెండింగ్" : "OTP Verification Available")
        }`;
      }
      const wrap = $("smsHistoryTableWrap");
      if (!wrap) return;
      if (!res.history || !res.history.length) {
        wrap.innerHTML = `<div class="market-meta-line">${isTe ? "ఇంకా SMS నోటిఫికేషన్లు లేవు. మీరు ఆర్డర్ చేసిన వెంటనే ఇక్కడ కనిపిస్తాయి." : "No SMS notifications dispatched yet. Place an order to receive instant confirmation & tracking SMS alerts."}</div>`;
        return;
      }
      wrap.innerHTML = `
        <table style="width:100%;border-collapse:collapse;font-size:0.84rem;">
          <thead>
            <tr style="text-align:left;border-bottom:2px solid var(--border);background:#faf7f2;">
              <th style="padding:8px;">ID / Tracking</th>
              <th style="padding:8px;">Mobile</th>
              <th style="padding:8px;">Type</th>
              <th style="padding:8px;">Message Content</th>
              <th style="padding:8px;">Delivery Status</th>
              <th style="padding:8px;">Provider Response</th>
              <th style="padding:8px;">Timestamp</th>
            </tr>
          </thead>
          <tbody>
            ${res.history
              .map(
                (h) => `
                  <tr style="border-bottom:1px solid var(--border);vertical-align:top;">
                    <td style="padding:8px;white-space:nowrap;"><strong>${h.notification_id}</strong><br/><span style="color:var(--muted);">${h.order_id} • ${h.tracking_id || ""}</span></td>
                    <td style="padding:8px;white-space:nowrap;">${h.masked_mobile}</td>
                    <td style="padding:8px;white-space:nowrap;"><span class="market-cat-tag">${h.message_type}</span></td>
                    <td style="padding:8px;min-width:240px;">${h.message_content}</td>
                    <td style="padding:8px;white-space:nowrap;"><span class="${String(h.delivery_status).includes("Failed") || String(h.delivery_status).includes("Skipped") ? "factor-tag-miss" : "factor-tag-ok"}">${h.delivery_status}</span>${h.retry_count ? `<br/><small>Retries: ${h.retry_count}</small>` : ""}</td>
                    <td style="padding:8px;max-width:210px;word-break:break-word;font-size:0.76rem;color:var(--muted);">${h.provider_name} • ${h.provider_response}</td>
                    <td style="padding:8px;white-space:nowrap;font-size:0.78rem;">${new Date(h.sent_timestamp).toLocaleString()}</td>
                  </tr>
                `
              )
              .join("")}
          </tbody>
        </table>
      `;
    } catch (_err) {}
  }

  async function loadTrackingCenter() {
    syncCustomerSmsBadges();
    try {
      const ordRes = await api("/api/orders");
      const list = $("dashTrackQuickList");
      if (list) {
        list.innerHTML = "";
        if (!ordRes.orders.length) {
          list.innerHTML = `<div class="market-meta-line">No orders yet.</div>`;
        } else {
          ordRes.orders.forEach((o) => {
            const btn = document.createElement("button");
            btn.type = "button";
            btn.className = "stack-item";
            btn.style.cssText = "text-align:left;width:100%;cursor:pointer;";
            btn.innerHTML = `
              <div style="display:flex;justify-content:space-between;gap:8px;">
                <strong>${o.tracking_id || o.order_id}</strong>
                <span class="factor-tag-ok">${o.canonical_status || o.status}</span>
              </div>
              <div style="font-size:0.82rem;color:var(--muted);">${o.order_id} • ₹${Number(o.total_amount).toLocaleString("en-IN")}</div>
            `;
            btn.addEventListener("click", () => {
              state.activeTrackRef = o.tracking_id || o.order_id;
              loadTrackedOrderDetails(state.activeTrackRef);
            });
            list.appendChild(btn);
          });

          const targetRef = state.activeTrackRef || ordRes.orders[0].tracking_id || ordRes.orders[0].order_id;
          state.activeTrackRef = targetRef;
          await loadTrackedOrderDetails(targetRef);
        }
      }
      await loadSmsHistoryTable();
    } catch (err) {
      showDashAlert(err.message, "error");
    }
  }

  function openPublicTrackingModal(preRef = "") {
    if (!$("publicTrackingModal")) return;
    if (preRef && $("pubTrackRef")) $("pubTrackRef").value = preRef;
    if (state.user && state.user.phone && $("pubTrackPhone")) {
      $("pubTrackPhone").value = state.user.phone;
    }
    if ($("publicTrackAlert")) $("publicTrackAlert").classList.add("hidden");
    $("publicTrackingModal").classList.remove("hidden");
    if (state.user && preRef) {
      api(`/api/orders/track?order_ref=${encodeURIComponent(preRef)}`)
        .then((bundle) => {
          $("publicTrackResult").innerHTML = renderTrackingBundleHtml(bundle);
        })
        .catch(() => {});
    }
  }

  async function openReturnExchangeModal(order, defaultType = "Return") {
    const modal = $("returnExchangeModal");
    if (!modal || !order) return;
    const isTe = state.lang === "te";
    $("retOrderIdInput").value = order.order_id;
    const itemsText = (order.items && order.items.length)
      ? order.items.map((it) => `${isTe && it.name_te ? it.name_te : it.name} ×${it.quantity}`).join(", ")
      : (order.product_name || order.order_id);
    $("retOrderSummaryLine").textContent = `${order.order_id} (${order.tracking_id || ""}) • ${itemsText} • ₹${Number(order.total_amount || 0).toLocaleString("en-IN")}`;

    const reqType = defaultType === "Exchange" ? "Exchange" : "Return";
    document.querySelectorAll('input[name="retType"]').forEach((r) => {
      r.checked = r.value === reqType;
    });
    if ($("retRefundPanel")) $("retRefundPanel").classList.toggle("hidden", reqType === "Exchange");
    if ($("retExchangePanel")) $("retExchangePanel").classList.toggle("hidden", reqType !== "Exchange");

    if ($("retDetails")) $("retDetails").value = "";
    if ($("retExchangePref")) $("retExchangePref").value = "";

    const sel = $("retExchangeProductSelect");
    if (sel) {
      sel.innerHTML = `<option value="">${isTe ? "అదే వస్త్రం — వేరే రంగు / సైజు" : "Same Item — Different Shade / Size"}</option>`;
      try {
        const res = await api("/api/marketplace/products");
        (res.products || [])
          .filter((p) => Number(p.stock || 0) > 0)
          .slice(0, 20)
          .forEach((p) => {
            const opt = document.createElement("option");
            opt.value = p.product_id;
            opt.textContent = `${isTe && p.name_te ? p.name_te : p.name} (₹${Number(p.price).toLocaleString("en-IN")})`;
            sel.appendChild(opt);
          });
      } catch (_err) {}
    }
    modal.classList.remove("hidden");
  }

  async function init() {
    applyTranslations();
    bindEvents();

    api("/api/voice/status")
      .then((st) => {
        const badge = $("voiceEngineBadge");
        if (badge) {
          badge.textContent = st.gemini_configured
            ? "Google Gemini AI"
            : "Voice AI (Local NLU)";
          badge.title = st.gemini_configured
            ? "Connected to Google Gemini 2.0 Flash"
            : "Set GEMINI_API_KEY in .env to enable Google Gemini Cloud NLU";
        }
      })
      .catch(() => {});

    const params = new URLSearchParams(window.location.search);
    const trackParam = (params.get("track") || "").trim();

    const token = localStorage.getItem(TOKEN_KEY);
    if (token) {
      try {
        const res = await api("/api/auth/me");
        if (res.user) {
          if (trackParam) state.activeTrackRef = trackParam;
          enterDashboard(res.user);
          if (trackParam && res.user.role === "customer") {
            setWorkspaceTab("tracking");
          } else if (trackParam) {
            openPublicTrackingModal(trackParam);
          }
          return;
        }
      } catch (_err) {
        localStorage.removeItem(TOKEN_KEY);
      }
    }
    showView("entry");
    if (trackParam) openPublicTrackingModal(trackParam);
  }

  document.addEventListener("DOMContentLoaded", init);
})();
