/* =========================================================
   OuiCare — interactions du frontend (aucune dépendance)
   ========================================================= */
(function () {
  "use strict";

  /* ---------- Icônes (traits style "lucide") ---------- */
  const svg = (paths, extra = "") =>
    `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" ${extra}>${paths}</svg>`;

  const ICONS = {
    user: svg('<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>'),
    menu: svg('<path d="M4 7h16M4 12h16M4 17h16"/>'),
    close: svg('<path d="M6 6l12 12M18 6L6 18"/>'),
    arrow: svg('<path d="M5 12h14M13 6l6 6-6 6"/>', 'class="arrow"'),
    heart: svg('<path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 0 0-7.8 7.8L12 21l8.8-8.6a5.5 5.5 0 0 0 0-7.8z"/>'),
    check: svg('<path d="M5 12.5l4.5 4.5L19 7.5"/>'),
    pin: svg('<path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>'),
    calendar: svg('<rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/>'),
  };

  /* Petits traits orange "étincelles" */
  const SPARKS =
    '<svg class="sparks" viewBox="0 0 50 44" fill="none" stroke="currentColor" stroke-width="5" stroke-linecap="round" aria-hidden="true"><path d="M30 6l6 10"/><path d="M6 24l12 5"/></svg>';

  const LOGO =
    '<span class="oui">Oui</span><span class="care">Care</span>' +
    '<svg class="smile" viewBox="0 0 60 12" fill="none" aria-hidden="true"><path d="M3 3c14 9 38 9 54 0" stroke="#f39c3d" stroke-width="5" stroke-linecap="round"/></svg>';

  const NAV = [
    { id: "accueil", label: "Accueil", href: "index.html" },
    { id: "initiatives", label: "Nos initiatives", href: "initiatives.html" },
    { id: "associations", label: "Associations", href: "associations.html" },
    { id: "apropos", label: "À propos", href: "a-propos.html" },
    { id: "equipe", label: "L'équipe", href: "equipe.html" },
    { id: "contact", label: "Contact", href: "contact.html" },
  ];

  /* ---------- Utilitaires ---------- */
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  const formatFCFA = (n) => Number(n).toLocaleString("fr-FR").replace(/ | /g, " ");

  let toastTimer;
  function toast(message) {
    let el = $(".toast");
    if (!el) {
      el = document.createElement("div");
      el.className = "toast";
      el.setAttribute("role", "status");
      document.body.appendChild(el);
    }
    el.textContent = message;
    el.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("show"), 2600);
  }

  /* Groupes de boutons à sélection unique */
  function singleSelect(group, onChange) {
    const buttons = $$("[data-value]", group);
    buttons.forEach((btn) => {
      btn.setAttribute("aria-pressed", btn.classList.contains("is-selected"));
      btn.addEventListener("click", () => {
        buttons.forEach((b) => {
          b.classList.toggle("is-selected", b === btn);
          b.setAttribute("aria-pressed", b === btn);
        });
        if (onChange) onChange(btn.dataset.value, btn);
      });
    });
    const current = buttons.find((b) => b.classList.contains("is-selected"));
    return () => (buttons.find((b) => b.classList.contains("is-selected")) || current).dataset.value;
  }

  const esc = (s) =>
    String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

  const formatDate = (value, opts = { day: "numeric", month: "long", year: "numeric" }) => {
    const d = value instanceof Date ? value : new Date(/^\d{4}-\d{2}-\d{2}$/.test(value) ? `${value}T00:00:00` : value);
    return isNaN(d) ? "" : d.toLocaleDateString("fr-FR", opts);
  };

  const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

  /* Bouton désactivé pendant un envoi */
  function setBusy(btn, busy, label = "Envoi en cours…") {
    if (!btn) return;
    if (busy) {
      btn.dataset.idle = btn.innerHTML;
      btn.disabled = true;
      btn.setAttribute("aria-busy", "true");
      btn.textContent = label;
    } else {
      btn.disabled = false;
      btn.removeAttribute("aria-busy");
      if (btn.dataset.idle) btn.innerHTML = btn.dataset.idle;
    }
  }

  /* ---------- API du backend (Django, /api/v1/) ----------
     Par défaut : même adresse que le site (le backend sert le dossier Frontend/, quel que soit son port).
     Page ouverte depuis un serveur de fichiers local (Live Server 5500, npx serve 3000, Vite 5173) :
     backend de dev sur http://localhost:8000.
     Pour un autre backend : <script>window.OUICARE_API_BASE = "https://…/api/v1"</script> avant main.js. */
  const STATIC_DEV_PORTS = ["5500", "5501", "3000", "5173"];
  const API_BASE = (() => {
    if (window.OUICARE_API_BASE) return String(window.OUICARE_API_BASE).replace(/\/+$/, "");
    const local = /^(localhost|127\.0\.0\.1)$/.test(location.hostname);
    if (location.protocol === "file:" || (local && STATIC_DEV_PORTS.includes(location.port))) return "http://localhost:8000/api/v1";
    return "/api/v1";
  })();

  /* Premier message lisible d'une réponse d'erreur DRF ({"champ": ["…"]}, {"detail": "…"}…) */
  function apiMessage(data) {
    if (data == null) return "Une erreur est survenue. Réessayez.";
    if (typeof data === "string") return data;
    if (Array.isArray(data)) return apiMessage(data[0]);
    if (data.detail) return String(data.detail);
    const key = Object.keys(data)[0];
    return key ? apiMessage(data[key]) : "Une erreur est survenue. Réessayez.";
  }

  class ApiError extends Error {
    constructor(status, data) {
      super(apiMessage(data));
      this.status = status;
      this.data = data && typeof data === "object" ? data : {};
    }
  }

  async function api(path, { method = "GET", body, timeout = 20000 } = {}) {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), timeout);
    let res;
    try {
      res = await fetch(API_BASE + path, {
        method,
        headers: body ? { Accept: "application/json", "Content-Type": "application/json" } : { Accept: "application/json" },
        body: body ? JSON.stringify(body) : undefined,
        signal: ctrl.signal,
      });
    } catch (_) {
      throw new ApiError(0, { detail: "Le serveur OuiCare est injoignable. Vérifiez votre connexion et réessayez." });
    } finally {
      clearTimeout(timer);
    }
    const data = await res.json().catch(() => null);
    if (!res.ok) throw new ApiError(res.status, data || { detail: `Erreur ${res.status}. Réessayez dans un instant.` });
    return data;
  }

  /* Dernier don (référence + jeton d'accès) : permet de revenir sur la page Merci */
  const LAST_KEY = "ouicare:derniere-contribution";
  const remember = (v) => { try { sessionStorage.setItem(LAST_KEY, JSON.stringify(v)); } catch (_) { /* stockage bloqué */ } };
  const recall = () => { try { return JSON.parse(sessionStorage.getItem(LAST_KEY) || "null"); } catch (_) { return null; } };
  const thanksUrl = (reference, token) => `merci.html?${new URLSearchParams({ reference, token })}`;

  /* ---------- En-tête, icônes et formes communes ---------- */
  function renderChrome() {
    const header = $(".site-header");
    if (header) {
      const active = header.dataset.active;
      header.innerHTML = `
        <div class="container">
          <a class="logo" href="index.html" aria-label="OuiCare — accueil">${LOGO}</a>
          <nav class="main-nav" id="main-nav" aria-label="Navigation principale">
            <ul>${NAV.map(
              (l) =>
                `<li><a href="${l.href}" class="${l.id === active ? "active" : ""}"${
                  l.id === active ? ' aria-current="page"' : ""
                }>${l.label}</a></li>`
            ).join("")}</ul>
          </nav>
          <div class="header-actions">
            <button class="avatar-btn" type="button" aria-label="Mon compte">${ICONS.user}</button>
            <button class="menu-toggle" type="button" aria-label="Ouvrir le menu" aria-controls="main-nav" aria-expanded="false">${ICONS.menu}</button>
          </div>
        </div>`;

      const toggle = $(".menu-toggle", header);
      const nav = $(".main-nav", header);
      toggle.addEventListener("click", () => {
        const open = nav.classList.toggle("open");
        toggle.setAttribute("aria-expanded", open);
        toggle.setAttribute("aria-label", open ? "Fermer le menu" : "Ouvrir le menu");
        toggle.innerHTML = open ? ICONS.close : ICONS.menu;
      });
      $(".avatar-btn", header).addEventListener("click", () => toast("Espace membre bientôt disponible"));
    }

    $$("[data-icon]").forEach((el) => (el.outerHTML = ICONS[el.dataset.icon] || ""));
    $$("[data-sparks]").forEach((el) => (el.outerHTML = SPARKS));
    $$("[data-logo]").forEach((el) => (el.innerHTML = LOGO));

    if (!document.body.hasAttribute("data-no-blobs")) {
      const blobs = document.createElement("div");
      blobs.className = "blobs";
      blobs.setAttribute("aria-hidden", "true");
      blobs.innerHTML = '<span class="blob blob-green"></span><span class="blob blob-orange"></span>';
      document.body.appendChild(blobs);
    }
  }

  /* ---------- Page : Contribuer ---------- */
  const DONOR_TYPES = { particulier: "individual", business: "business", association: "association", anonyme: "anonymous" };
  /* Champ du formulaire correspondant à chaque champ de l'API (pour surligner les erreurs) */
  const FIELD_INPUTS = {
    first_name: "#prenom", last_name: "#nom", organization_name: "#org-name", email: "#email",
    phone: "#phone", material_description: "#material", amount: "#custom-amount-input",
  };

  function markApiErrors(err, map) {
    Object.keys(err.data || {}).forEach((key) => {
      const el = map[key] && $(map[key]);
      if (el && el.offsetParent !== null) el.classList.add("is-invalid");
    });
  }

  function initContribuer() {
    const form = $("#contribute-form");
    if (!form) return;

    const nameRow = $("#name-fields");
    const orgRow = $("#org-field");
    const amountSection = $("#amount-section");
    const materialSection = $("#material-section");
    const customWrap = $("#custom-amount");
    const customInput = $("#custom-amount-input");
    const infoText = $("#amount-info");
    const submitBtn = $("#submit-btn");
    const campaignGroup = $("#campaign-group");

    /* Initiative soutenue : liste des campagnes ouvertes, présélection via ?campagne=slug */
    const selectCampaign = (slug) => {
      const buttons = $$("[data-value]", campaignGroup);
      if (slug && buttons.some((b) => b.dataset.value === slug)) {
        buttons.forEach((b) => b.classList.toggle("is-selected", b.dataset.value === slug));
      } else if (buttons.length && !buttons.some((b) => b.classList.contains("is-selected"))) {
        buttons[0].classList.add("is-selected");
      }
      return singleSelect(campaignGroup);
    };
    let getCampaign = selectCampaign(new URLSearchParams(location.search).get("campagne"));

    api("/campaigns/")
      .then((data) => {
        const open = (data.results || []).filter((c) => c.is_open);
        if (!open.length) {
          campaignGroup.innerHTML = '<p class="empty-state">Aucune collecte n\'est ouverte pour le moment. Revenez bientôt&nbsp;!</p>';
          getCampaign = () => "";
          submitBtn.disabled = true;
          return;
        }
        const previous = getCampaign();
        campaignGroup.innerHTML = open
          .map(
            (c) => `<button type="button" class="choice campaign-choice" data-value="${esc(c.slug)}">
                <strong>${esc(c.title)}</strong>
                <small>${esc(c.location)} · ${Math.min(100, Math.round(c.progress_percent || 0))} % de l'objectif</small>
              </button>`
          )
          .join("");
        getCampaign = selectCampaign(new URLSearchParams(location.search).get("campagne") || previous);
      })
      .catch((err) => toast(err.message));

    const getProfile = singleSelect($("#profile-group"), (value) => {
      nameRow.classList.toggle("is-hidden", value !== "particulier");
      orgRow.classList.toggle("is-hidden", value !== "business" && value !== "association");
      $("#org-label").textContent = value === "business" ? "Nom de l'entreprise" : "Nom de l'association";
    });

    const getType = singleSelect($("#type-group"), (value) => {
      const financial = value === "financier";
      amountSection.classList.toggle("is-hidden", !financial);
      materialSection.classList.toggle("is-hidden", financial);
      $("#info-box").classList.toggle("is-hidden", !financial);
    });

    const updateInfo = () => {
      const amount = currentAmount();
      infoText.textContent =
        amount > 0
          ? `${formatFCFA(amount)} FCFA, et même moins, c'est déjà beaucoup. Chaque contribution compte.`
          : "Chaque contribution compte, quel que soit le montant.";
    };

    const getAmount = singleSelect($("#amount-group"), (value) => {
      const custom = value === "autre";
      customWrap.classList.toggle("is-hidden", !custom);
      if (custom) customInput.focus();
      updateInfo();
    });

    function currentAmount() {
      const v = getAmount();
      return v === "autre" ? parseInt(customInput.value, 10) || 0 : parseInt(v, 10);
    }

    customInput.addEventListener("input", updateInfo);
    form.addEventListener("input", (e) => e.target.classList && e.target.classList.remove("is-invalid"));

    const fail = (selector, message) => {
      const el = $(selector);
      el.classList.add("is-invalid");
      el.focus();
      toast(message);
    };

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      $$(".is-invalid", form).forEach((el) => el.classList.remove("is-invalid"));

      const financial = getType() === "financier";
      const profile = getProfile();
      const amount = currentAmount();
      const email = $("#email").value.trim();
      const phone = $("#phone").value.trim();
      const prenom = $("#prenom").value.trim();
      const nom = $("#nom").value.trim();
      const org = $("#org-name").value.trim();
      const material = $("#material").value.trim();
      const campaign = getCampaign();

      if (!campaign) return toast("Choisissez l'initiative que vous souhaitez soutenir");
      if (profile === "particulier" && !prenom) return fail("#prenom", "Indiquez votre prénom (ou choisissez « Anonyme »)");
      if ((profile === "business" || profile === "association") && !org)
        return fail("#org-name", profile === "business" ? "Indiquez le nom de l'entreprise" : "Indiquez le nom de l'association");
      if (email && !EMAIL_RE.test(email)) return fail("#email", "L'adresse email semble incorrecte");
      if (financial && amount < 100) return fail("#custom-amount-input", "Indiquez un montant d'au moins 100 FCFA");
      if (!financial && !material) return fail("#material", "Décrivez votre don matériel ou votre service");
      if (!financial && !email && !phone) return fail("#phone", "Indiquez un email ou un téléphone pour organiser la remise du don");

      const body = { campaign, donor_type: DONOR_TYPES[profile], kind: financial ? "financial" : "material" };
      if (profile === "particulier") Object.assign(body, { first_name: prenom, last_name: nom });
      if (profile === "business" || profile === "association") body.organization_name = org;
      if (email) body.email = email;
      if (financial) body.amount = amount;
      else Object.assign(body, { material_description: material, ...(phone ? { phone } : {}) });

      setBusy(submitBtn, true, financial ? "Redirection vers le paiement…" : "Envoi en cours…");
      try {
        const res = await api("/contributions/", { method: "POST", body });
        remember({ reference: res.reference, token: res.access_token });
        // Don financier : page de paiement (SasPay ou simulateur) ; don matériel : directement la page Merci
        window.location.href =
          res.payment && res.payment.checkout_url ? res.payment.checkout_url : thanksUrl(res.reference, res.access_token);
      } catch (err) {
        setBusy(submitBtn, false);
        markApiErrors(err, FIELD_INPUTS);
        toast(err.message);
      }
    });

    updateInfo();
  }

  /* Compteurs de la colonne latérale : montants réellement confirmés (API /stats/) */
  function initProgress() {
    const card = $(".progress-card");
    if (!card) return;

    const ring = $("#donut-ring");
    const C = 2 * Math.PI * 40;
    ring.style.strokeDasharray = C;
    ring.style.strokeDashoffset = C;

    api("/stats/")
      .then((s) => {
        const raised = s.total_collected || 0;
        const goal = s.total_goal || 0;
        const pct = goal > 0 ? Math.min(100, Math.round((raised / goal) * 100)) : 0;

        $("#raised").innerHTML = `${formatFCFA(raised)}<br>FCFA`;
        $("#goal").textContent = goal ? `sur ${formatFCFA(goal)} FCFA` : "Objectif bientôt annoncé";
        $("#pct").textContent = `${pct} %`;
        $("#progress-bar").setAttribute("aria-valuenow", pct);
        $("#stat-contributors").textContent = formatFCFA(s.contributors_count || 0);
        $("#stat-nominations").textContent = formatFCFA(s.nominations_count || 0);

        requestAnimationFrame(() =>
          requestAnimationFrame(() => {
            ring.style.transition = "stroke-dashoffset 1.2s ease";
            ring.style.strokeDashoffset = C * (1 - pct / 100);
            $("#bar-fill").style.width = pct + "%";
          })
        );
      })
      .catch(() => {
        $("#raised").innerHTML = "–<br>FCFA";
        $("#goal").textContent = "Compteur indisponible pour le moment";
      });
  }

  /* ---------- Page : Merci (retour après paiement) ---------- */
  function initMerci() {
    const card = $("#thanks-card");
    if (!card) return;

    const q = new URLSearchParams(location.search);
    let reference = q.get("reference");
    let token = q.get("token");
    if (!reference || !token) {
      const last = recall();
      if (last) ({ reference, token } = last);
    }

    const badge = $("#status-badge");
    const title = $("#thanks-title");
    const lead = $("#thanks-amount");
    const next = $("#thanks-next");
    const banner = $("#milestone-banner");
    const show = (selector, visible) => $(selector).classList.toggle("is-hidden", !visible);
    const setBadge = (text, icon) => (badge.innerHTML = esc(text) + (icon ? " " + ICONS[icon] : ""));

    let info = null; // dernier statut renvoyé par l'API
    let mode = "nom";

    const generic = "pour soutenir les initiatives solidaires en Côte d'Ivoire.";
    const displayName = () => (mode === "anonyme" || !info || !info.display_name ? "Un cœur généreux" : info.display_name);
    const giftText = () =>
      info && info.kind === "financial" ? `a offert ${formatFCFA(info.amount)} FCFA ${generic}` : `a fait un don matériel ${generic}`;
    const cardDate = () => formatDate(info && info.confirmed_at ? info.confirmed_at : new Date());
    const renderCard = () => {
      $("#card-who").textContent = displayName();
      $("#card-what").textContent = giftText();
      $("#card-date").textContent = cardDate();
    };

    singleSelect($("#name-toggle"), (v) => {
      mode = v;
      renderCard();
    });

    /* La carte n'apparaît que pour un don confirmé ou une proposition de don matériel enregistrée */
    function showOnly(...ids) {
      ["#pending-actions", "#failed-actions", "#card-tools"].forEach((id) => show(id, ids.includes(id)));
      show(".thanks-card-wrap", ids.includes("#card-tools"));
    }

    function renderEmpty(message) {
      setBadge("Aucun don à afficher");
      title.textContent = "Faites votre geste !";
      lead.textContent = message;
      next.textContent = "";
      showOnly("#pending-actions");
      const link = $("#checkout-link");
      link.href = "contribuer.html";
      link.innerHTML = `Je contribue ${ICONS.arrow}`;
      show("#refresh-status", false);
    }

    function render() {
      const campaign = info.campaign ? ` pour « ${info.campaign.title} »` : "";
      const amount = `${formatFCFA(info.amount)} FCFA`;
      renderCard();
      show("#milestone-banner", false);

      if (info.status === "confirmed") {
        setBadge("Don reçu", "check");
        title.textContent = "Merci pour votre geste !";
        lead.textContent =
          info.kind === "financial" ? `Votre don de ${amount}${campaign} a bien été reçu.` : `Votre don matériel${campaign} a bien été reçu.`;
        next.textContent = "Voici votre carte de remerciement. Téléchargez-la et partagez-la pour donner envie à d'autres de contribuer.";
        showOnly("#card-tools");
        show("#download-pdf", true);
        show("#copy-note", true);
        const unlocked = info.unlocked_milestones || [];
        if (unlocked.length) {
          banner.textContent =
            `Grâce à vous, ${unlocked.length > 1 ? "les paliers" : "le palier"} ` +
            unlocked.map((m) => `« ${m.title} »`).join(", ") +
            ` ${unlocked.length > 1 ? "sont débloqués" : "est débloqué"} !`;
          show("#milestone-banner", true);
        }
      } else if (info.status === "pending" && info.kind === "material") {
        setBadge("Proposition reçue", "check");
        title.textContent = "Merci pour votre geste !";
        lead.textContent = `Votre proposition de don matériel${campaign} est bien enregistrée.`;
        next.textContent = "Notre équipe vous contacte très vite pour organiser la remise. En attendant, voici votre carte de remerciement.";
        showOnly("#card-tools");
        show("#download-pdf", false); // l'attestation PDF est délivrée une fois le don reçu par l'équipe
        show("#copy-note", false);
      } else if (info.status === "pending") {
        setBadge("Paiement en attente");
        title.textContent = "Presque fini !";
        lead.textContent = `Votre don de ${amount}${campaign} attend la confirmation du paiement.`;
        next.textContent = "Cette page se met à jour automatiquement dès que le paiement est validé.";
        showOnly("#pending-actions");
        const link = $("#checkout-link");
        show("#checkout-link", Boolean(info.checkout_url));
        if (info.checkout_url) link.href = info.checkout_url;
        show("#refresh-status", true);
      } else {
        setBadge("Paiement non abouti");
        title.textContent = "Paiement non abouti.";
        lead.textContent = `Votre don de ${amount}${campaign} n'a pas pu être finalisé.`;
        next.textContent = "Aucun montant n'est comptabilisé tant que le paiement n'est pas confirmé. Vous pouvez réessayer.";
        showOnly("#failed-actions");
        show("#retry-payment", info.status === "failed");
      }
    }

    if (!reference || !token) {
      renderEmpty("Nous n'avons pas trouvé de don récent sur cet appareil.");
      return;
    }

    const query = `?token=${encodeURIComponent(token)}`;
    const base = `/contributions/${encodeURIComponent(reference)}`;
    let polls = 0;
    let timer;

    async function refresh() {
      clearTimeout(timer);
      try {
        info = await api(`${base}/status/${query}`);
      } catch (err) {
        if (err.status === 404) return renderEmpty("Ce don est introuvable. Le lien est peut-être incomplet.");
        toast(err.message);
        if (polls++ < 60) timer = setTimeout(refresh, 5000);
        return;
      }
      remember({ reference, token });
      render();
      // Paiement en attente : on revérifie toutes les 3 s (pendant 3 minutes au plus)
      if (info.status === "pending" && info.kind === "financial" && polls++ < 60) timer = setTimeout(refresh, 3000);
    }

    $("#refresh-status").addEventListener("click", () => {
      polls = 0;
      refresh();
    });

    $("#retry-payment").addEventListener("click", async (e) => {
      const btn = e.currentTarget;
      setBusy(btn, true, "Redirection vers le paiement…");
      try {
        const res = await api(`${base}/pay/${query}`, { method: "POST" });
        window.location.href = res.payment.checkout_url;
      } catch (err) {
        setBusy(btn, false);
        toast(err.message);
      }
    });

    $("#download-png").addEventListener("click", async () => {
      try {
        const blob = await drawCard({ name: displayName(), text: giftText(), date: cardDate() });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = "carte-ouicare.png";
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        toast("Carte téléchargée !");
      } catch (err) {
        console.error(err);
        toast("Impossible de générer l'image");
      }
    });

    /* Carte PDF officielle générée par le backend */
    $("#download-pdf").addEventListener("click", () => {
      window.location.href = `${API_BASE}${base}/card/${query}&show_name=${mode === "nom" ? "true" : "false"}`;
    });

    $("#share").addEventListener("click", async () => {
      const shareData = {
        title: "OuiCare — Chaque geste compte",
        text: `${displayName()} ${giftText()} Et vous ?`,
        url: new URL("contribuer.html", location.href).href,
      };
      try {
        if (navigator.share) {
          try {
            const blob = await drawCard({ name: displayName(), text: giftText(), date: cardDate() });
            const file = new File([blob], "carte-ouicare.png", { type: "image/png" });
            if (navigator.canShare && navigator.canShare({ files: [file] })) shareData.files = [file];
          } catch (_) { /* partage sans image */ }
          await navigator.share(shareData);
        } else {
          await navigator.clipboard.writeText(`${shareData.text} ${shareData.url}`);
          toast("Lien copié dans le presse-papiers");
        }
      } catch (err) {
        if (err && err.name !== "AbortError") toast("Le partage n'est pas disponible");
      }
    });

    refresh();
  }

  /* ---------- Page : Contact ---------- */
  function initContact() {
    const form = $("#contact-form");
    if (!form) return;
    const btn = $("#contact-submit");
    form.addEventListener("input", (e) => e.target.classList && e.target.classList.remove("is-invalid"));

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const name = $("#c-name").value.trim();
      const email = $("#c-email").value.trim();
      const message = $("#c-msg").value.trim();
      const fail = (selector, text) => {
        $(selector).classList.add("is-invalid");
        $(selector).focus();
        toast(text);
      };
      if (!name) return fail("#c-name", "Indiquez votre nom");
      if (!EMAIL_RE.test(email)) return fail("#c-email", "Indiquez une adresse email valide pour que l'on puisse vous répondre");
      if (!message) return fail("#c-msg", "Écrivez votre message");

      setBusy(btn, true);
      try {
        await api("/contact/", { method: "POST", body: { name, email, message } });
        form.reset();
        toast("Merci ! Votre message a bien été envoyé à l'équipe OuiCare.");
      } catch (err) {
        markApiErrors(err, { name: "#c-name", email: "#c-email", message: "#c-msg" });
        toast(err.message);
      } finally {
        setBusy(btn, false);
      }
    });
  }

  /* Dessine la carte de remerciement sur un canvas (export PNG) */
  async function drawCard({ name, text, date }) {
    if (document.fonts && document.fonts.ready) await document.fonts.ready;
    const W = 1080, H = 1350;
    const c = document.createElement("canvas");
    c.width = W;
    c.height = H;
    const ctx = c.getContext("2d");
    const F = '"Plus Jakarta Sans", system-ui, sans-serif';

    // fond arrondi
    const r = 80;
    ctx.beginPath();
    ctx.moveTo(r, 0);
    ctx.arcTo(W, 0, W, H, r);
    ctx.arcTo(W, H, 0, H, r);
    ctx.arcTo(0, H, 0, 0, r);
    ctx.arcTo(0, 0, W, 0, r);
    ctx.closePath();
    ctx.fillStyle = "#fff4e4";
    ctx.fill();
    ctx.save();
    ctx.clip();

    const circle = (x, y, rad, color) => {
      ctx.beginPath();
      ctx.arc(x, y, rad, 0, Math.PI * 2);
      ctx.fillStyle = color;
      ctx.fill();
    };
    circle(W - 60, 160, 290, "#c8b3f0");
    circle(220, H + 40, 300, "#6fbf4e");
    circle(W - 80, H + 80, 340, "#f39c3d");
    ctx.restore();

    // logo
    ctx.textBaseline = "alphabetic";
    ctx.font = `800 72px ${F}`;
    ctx.fillStyle = "#0f9140";
    ctx.fillText("Oui", 90, 190);
    const ouiW = ctx.measureText("Oui").width;
    ctx.fillStyle = "#1e63c6";
    ctx.fillText("Care", 90 + ouiW - 4, 190);
    ctx.strokeStyle = "#f39c3d";
    ctx.lineWidth = 10;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(104, 212);
    ctx.quadraticCurveTo(90 + ouiW / 2 + 10, 240, 90 + ouiW + 10, 212);
    ctx.stroke();

    // "Merci"
    ctx.fillStyle = "#17161f";
    ctx.font = `800 230px ${F}`;
    ctx.fillText("Merci", 80, 650);
    const mW = ctx.measureText("Merci").width;
    ctx.fillStyle = "#f39c3d";
    ctx.fillRect(84, 680, mW, 20);

    // nom
    ctx.fillStyle = "#17161f";
    ctx.font = `800 80px ${F}`;
    ctx.fillText(name, 84, 810);

    // texte (retour à la ligne)
    ctx.font = `500 42px ${F}`;
    const words = text.split(" ");
    let line = "", y = 900;
    for (const w of words) {
      const test = line ? line + " " + w : w;
      if (ctx.measureText(test).width > 820 && line) {
        ctx.fillText(line, 84, y);
        line = w;
        y += 62;
      } else line = test;
    }
    if (line) ctx.fillText(line, 84, y);

    // date
    ctx.font = `600 38px ${F}`;
    ctx.fillText(date, 84, H - 90);

    // pastille "Chaque geste compte."
    ctx.save();
    ctx.translate(W - 330, H - 250);
    ctx.rotate(-0.04);
    ctx.fillStyle = "#fff";
    ctx.beginPath();
    ctx.roundRect ? ctx.roundRect(0, 0, 270, 130, 30) : ctx.rect(0, 0, 270, 130);
    ctx.fill();
    ctx.fillStyle = "#17161f";
    ctx.font = `700 38px ${F}`;
    ctx.fillText("Chaque geste", 28, 56);
    ctx.fillText("compte.", 28, 102);
    ctx.restore();

    return new Promise((res, rej) => c.toBlob((b) => (b ? res(b) : rej(new Error("toBlob"))), "image/png"));
  }

  /* ---------- Page : Nos initiatives ----------
     Les campagnes viennent de l'API (/campaigns/). Cette liste locale complète leurs données
     (photo, rubriques secondaires) et sert de secours si le serveur est injoignable. */
  const INITIATIVES = [
    {
      slug: "noel-des-demunis-sakassou",
      title: "Noël des Démunis",
      tag: "Solidarité communautaire",
      cats: ["solidarite", "enfance"],
      place: "Sakassou",
      date: "24 déc. 2026",
      text: "Offrir un moment de joie et de partage aux personnes dans le besoin.",
      img: "assets/img/noel-demunis.jpg",
      alt: "Un groupe d'enfants qui sourient",
    },
    {
      slug: "reussite-scolaire-touzoubo",
      title: "Soutenir la réussite scolaire des élèves de Touzoubo",
      tag: "Éducation",
      cats: ["education", "enfance", "developpement"],
      place: "Touzoubo",
      date: "",
      text: "Appuyer la scolarité et les conditions d'apprentissage des élèves.",
      img: "assets/img/touzoubo.jpg",
      alt: "Des élèves en classe",
    },
  ];

  const CAUSE_IMAGES = {
    education: "assets/img/causes/education.jpg",
    sante: "assets/img/causes/sante.jpg",
    enfance: "assets/img/causes/enfance.jpg",
    solidarite: "assets/img/causes/solidarite.jpg",
    developpement: "assets/img/causes/developpement.jpg",
  };

  /* Campagne de l'API -> carte d'initiative */
  function fromCampaign(c) {
    const local = INITIATIVES.find((i) => i.slug === c.slug) || {};
    const cat = c.category === "developpement_local" ? "developpement" : c.category;
    return {
      slug: c.slug,
      title: c.title,
      tag: local.tag || c.category_label,
      cats: Array.from(new Set([cat, ...(local.cats || [])])),
      place: c.location,
      date: c.event_date ? formatDate(c.event_date, { day: "numeric", month: "short", year: "numeric" }) : local.date || "",
      text: c.summary || local.text || "",
      img: c.cover_image || local.img || CAUSE_IMAGES[cat] || "assets/img/hero-enfant.jpg",
      alt: local.alt || c.title,
      open: c.is_open,
      collected: c.collected_amount,
      goal: c.goal_amount,
      pct: Math.min(100, Math.round(c.progress_percent || 0)),
    };
  }

  function initInitiatives() {
    const grid = $("#initiative-grid");
    if (!grid) return;

    let items = INITIATIVES.map((i) => ({ ...i, open: true }));

    const progress = (it) =>
      it.goal
        ? `<div class="initiative-progress">
            <div class="bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${it.pct}" aria-label="Collecte : ${it.pct} %"><span style="width:${it.pct}%"></span></div>
            <small><strong>${formatFCFA(it.collected)} FCFA</strong> collectés sur ${formatFCFA(it.goal)} FCFA</small>
          </div>`
        : "";

    const card = (it) => `
      <article class="initiative">
        <div class="initiative-media">
          <img src="${esc(it.img)}" alt="${esc(it.alt)}" loading="lazy">
          <span class="tag">${esc(it.tag)}</span>
        </div>
        <div class="initiative-body">
          <div>
            <h3>${esc(it.title)}</h3>
            <div class="meta">
              <span>${ICONS.pin}${esc(it.place)}</span>
              ${it.date ? `<span>${ICONS.calendar}${esc(it.date)}</span>` : ""}
            </div>
            <p>${esc(it.text)}</p>
            ${progress(it)}
          </div>
          ${
            it.open
              ? `<a class="round-arrow" href="contribuer.html?campagne=${encodeURIComponent(it.slug)}" aria-label="Soutenir : ${esc(it.title)}">${ICONS.arrow}</a>`
              : ""
          }
        </div>
      </article>`;

    const render = (filter) => {
      const list = filter === "toutes" ? items : items.filter((i) => i.cats.includes(filter));
      grid.innerHTML = list.length
        ? list.map(card).join("")
        : '<p class="empty-state">Aucune initiative dans cette catégorie pour le moment. Revenez bientôt !</p>';
      // Les cartes « Nos causes » suivent le même filtre
      $$(".cause").forEach((c) => c.classList.toggle("is-hidden", filter !== "toutes" && c.dataset.cat !== filter));
    };

    const getFilter = singleSelect($("#filters"), render);
    render("toutes");

    api("/campaigns/")
      .then((data) => {
        items = (data.results || []).map(fromCampaign);
        render(getFilter());
      })
      .catch(() => { /* serveur injoignable : on garde la liste locale */ });
  }

  /* ---------- "Nominer un proche" : partage d'une invitation ---------- */
  function initNominate() {
    $$("[data-nominate]").forEach((link) =>
      link.addEventListener("click", async (e) => {
        e.preventDefault();
        const data = {
          title: "OuiCare — Je te nomine !",
          text: "J'ai fait mon geste solidaire avec OuiCare. À ton tour : chaque geste compte !",
          url: new URL("contribuer.html", location.href).href,
        };
        try {
          if (navigator.share) await navigator.share(data);
          else {
            await navigator.clipboard.writeText(`${data.text} ${data.url}`);
            toast("Invitation copiée : envoyez-la à un proche !");
          }
        } catch (err) {
          if (err && err.name !== "AbortError") toast("Le partage n'est pas disponible");
        }
      })
    );
  }

  /* ---------- Démarrage ---------- */
  renderChrome();
  initNominate();
  initContribuer();
  initProgress();
  initMerci();
  initInitiatives();
  initContact();
})();
