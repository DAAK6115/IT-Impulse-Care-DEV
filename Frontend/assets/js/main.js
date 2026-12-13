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

    customInput.addEventListener("input", () => {
      customInput.classList.remove("is-invalid");
      updateInfo();
    });

    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const type = getType();
      const amount = currentAmount();
      const email = $("#email").value.trim();

      if (type === "financier" && amount < 100) {
        customInput.classList.add("is-invalid");
        customInput.focus();
        toast("Indiquez un montant d'au moins 100 FCFA");
        return;
      }
      if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
        $("#email").classList.add("is-invalid");
        $("#email").focus();
        toast("L'adresse email semble incorrecte");
        return;
      }

      const profile = getProfile();
      const params = new URLSearchParams({ type });
      if (type === "financier") params.set("montant", amount);
      if (profile === "particulier") {
        const prenom = $("#prenom").value.trim();
        const nom = $("#nom").value.trim();
        if (prenom || nom) params.set("nom", [prenom, nom ? nom[0].toUpperCase() + "." : ""].join(" ").trim());
      } else if (profile !== "anonyme") {
        const org = $("#org-name").value.trim();
        if (org) params.set("nom", org);
      }
      window.location.href = `merci.html?${params.toString()}`;
    });

    $("#email").addEventListener("input", (e) => e.target.classList.remove("is-invalid"));
    updateInfo();
  }

  /* Compteurs animés de la colonne latérale */
  function initProgress() {
    const card = $(".progress-card");
    if (!card) return;
    const raised = Number(card.dataset.raised);
    const goal = Number(card.dataset.goal);
    const pct = Math.round((raised / goal) * 100);

    $("#raised").innerHTML = `${formatFCFA(raised)}<br>FCFA`;
    $("#goal").textContent = `sur ${formatFCFA(goal)} FCFA`;
    $("#pct").textContent = `${pct} %`;

    const ring = $("#donut-ring");
    const C = 2 * Math.PI * 40;
    ring.style.strokeDasharray = C;
    ring.style.strokeDashoffset = C;
    requestAnimationFrame(() =>
      requestAnimationFrame(() => {
        ring.style.transition = "stroke-dashoffset 1.2s ease";
        ring.style.strokeDashoffset = C * (1 - pct / 100);
        $("#bar-fill").style.width = pct + "%";
      })
    );
  }

  /* ---------- Page : Merci ---------- */
  function initMerci() {
    const card = $("#thanks-card");
    if (!card) return;

    const q = new URLSearchParams(location.search);
    const type = q.get("type") || "financier";
    const amount = parseInt(q.get("montant"), 10) || 2500;
    const givenName = (q.get("nom") || "Aminata K.").slice(0, 40);
    const today = new Date().toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" });

    const giftText =
      type === "financier"
        ? `a offert ${formatFCFA(amount)} FCFA pour soutenir les initiatives solidaires en Côte d'Ivoire.`
        : "a fait un don matériel pour soutenir les initiatives solidaires en Côte d'Ivoire.";

    $("#thanks-amount").textContent =
      type === "financier" ? `Votre don de ${formatFCFA(amount)} FCFA a bien été reçu.` : "Votre don matériel a bien été enregistré.";
    $("#card-what").textContent = giftText;
    $("#card-date").textContent = today;

    let mode = "nom";
    const displayName = () => (mode === "anonyme" ? "Un cœur généreux" : givenName);
    const render = () => ($("#card-who").textContent = displayName());
    singleSelect($("#name-toggle"), (v) => {
      mode = v;
      render();
    });
    render();

    $("#download-png").addEventListener("click", async () => {
      try {
        const blob = await drawCard({ name: displayName(), text: giftText, date: today });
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

    $("#download-pdf").addEventListener("click", () => window.print());

    $("#share").addEventListener("click", async () => {
      const shareData = {
        title: "OuiCare — Chaque geste compte",
        text: `${displayName()} ${giftText} Et vous ?`,
        url: new URL("index.html", location.href).href,
      };
      try {
        if (navigator.share) {
          try {
            const blob = await drawCard({ name: displayName(), text: giftText, date: today });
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

  /* ---------- Page : Nos initiatives ---------- */
  const INITIATIVES = [
    {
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

  function initInitiatives() {
    const grid = $("#initiative-grid");
    if (!grid) return;

    const card = (it) => `
      <article class="initiative">
        <div class="initiative-media">
          <img src="${it.img}" alt="${it.alt}" loading="lazy">
          <span class="tag">${it.tag}</span>
        </div>
        <div class="initiative-body">
          <div>
            <h3>${it.title}</h3>
            <div class="meta">
              <span>${ICONS.pin}${it.place}</span>
              ${it.date ? `<span>${ICONS.calendar}${it.date}</span>` : ""}
            </div>
            <p>${it.text}</p>
          </div>
          <a class="round-arrow" href="contribuer.html" aria-label="Soutenir : ${it.title}">${ICONS.arrow}</a>
        </div>
      </article>`;

    const render = (filter) => {
      const list = filter === "toutes" ? INITIATIVES : INITIATIVES.filter((i) => i.cats.includes(filter));
      grid.innerHTML = list.length
        ? list.map(card).join("")
        : '<p class="empty-state">Aucune initiative dans cette catégorie pour le moment. Revenez bientôt !</p>';
      // Les cartes « Nos causes » suivent le même filtre
      $$(".cause").forEach((c) => c.classList.toggle("is-hidden", filter !== "toutes" && c.dataset.cat !== filter));
    };

    singleSelect($("#filters"), render);
    render("toutes");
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
})();
