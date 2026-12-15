// Sidebar panel for the aiyin_label integration.
// Renders the label to a 1-bit bitmap in the browser (WYSIWYG) and sends it
// to the aiyin_label.print action as base64 PNG.

const HEAD_PX = 96;
const DOTS_PER_MM = 8;
const SCALE = 3;

const STYLE = `
  :host { display:block; padding:16px; color:var(--primary-text-color);
          background:var(--primary-background-color); min-height:100%; box-sizing:border-box;
          font-family:var(--paper-font-body1_-_font-family, Roboto, sans-serif); }
  .wrap { max-width:760px; margin:0 auto; display:flex; flex-direction:column; gap:16px; }
  .card { background:var(--card-background-color); border-radius:12px; padding:16px;
          box-shadow:var(--ha-card-box-shadow, none); border:1px solid var(--divider-color); }
  h1 { font-size:22px; font-weight:400; margin:0; display:flex; align-items:center; gap:12px; }
  .menu { background:none; border:none; color:inherit; font-size:22px; cursor:pointer; padding:0; }
  .tabs { display:flex; gap:8px; margin-bottom:12px; }
  .tab { flex:1; padding:10px; border-radius:8px; border:1px solid var(--divider-color);
         background:none; color:inherit; cursor:pointer; font-size:15px; }
  .tab.on { background:var(--primary-color); color:var(--text-primary-color, #fff); border-color:var(--primary-color); }
  textarea, input, select { width:100%; box-sizing:border-box; padding:10px; border-radius:8px;
         border:1px solid var(--divider-color); background:var(--secondary-background-color);
         color:inherit; font-size:15px; font-family:inherit; }
  textarea { min-height:90px; resize:vertical; }
  label { font-size:13px; color:var(--secondary-text-color); display:block; margin-bottom:4px; }
  .grid { display:grid; grid-template-columns:repeat(auto-fit, minmax(140px, 1fr)); gap:12px; }
  .row { display:flex; gap:8px; align-items:center; }
  .row input[type=checkbox] { width:auto; }
  .drop { border:2px dashed var(--divider-color); border-radius:10px; padding:24px; text-align:center;
          cursor:pointer; color:var(--secondary-text-color); }
  .drop.over { border-color:var(--primary-color); color:var(--primary-color); }
  .preview { display:flex; justify-content:center; padding:16px; background:var(--secondary-background-color);
             border-radius:10px; overflow:auto; }
  canvas.pv { image-rendering:pixelated; background:#fff; border-radius:6px; box-shadow:0 1px 4px rgba(0,0,0,.4); }
  .print { width:100%; padding:14px; font-size:17px; border:none; border-radius:10px; cursor:pointer;
           background:var(--primary-color); color:var(--text-primary-color, #fff); }
  .print:disabled { opacity:.5; cursor:default; }
  .status { min-height:20px; font-size:14px; text-align:center; }
  .err { color:var(--error-color, #db4437); }
  .ok { color:var(--success-color, #43a047); }
  .hidden { display:none; }
`;

const DEFAULT_MARGIN_MM = 1.8;

class AiyinLabelPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._mode = "text";
    this._img = null;
    this._entries = [];
    this._built = false;
    this._onPaste = (e) => this._handlePaste(e);
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (!this._built) this._build();
    if (first) this._loadEntries();
  }

  set narrow(v) { this._narrow = v; if (this._menuBtn) this._menuBtn.classList.toggle("hidden", !v); }
  set panel(_) {}

  connectedCallback() {
    window.addEventListener("paste", this._onPaste);
    // Pick up changed printer settings when the panel is opened again.
    if (this._hass && this._built) this._loadEntries();
  }
  disconnectedCallback() { window.removeEventListener("paste", this._onPaste); }

  _build() {
    this._built = true;
    const r = this.shadowRoot;
    r.innerHTML = `
      <style>${STYLE}</style>
      <div class="wrap">
        <h1><button class="menu hidden" id="menu">☰</button>Label printer</h1>

        <div class="card">
          <div class="tabs">
            <button class="tab on" data-mode="text">Text</button>
            <button class="tab" data-mode="image">Image</button>
          </div>

          <div id="textPane">
            <label>Text (Enter = new line)</label>
            <textarea id="text" placeholder="Garage&#10;M4 screws"></textarea>
            <div class="grid" style="margin-top:12px">
              <div><label>Font size (0 = automatic)</label><input id="fsize" type="number" min="0" max="200" value="0"></div>
              <div><label>Alignment</label>
                <select id="align"><option value="center">Center</option><option value="left">Left</option><option value="right">Right</option></select></div>
              <div class="row" style="padding-top:20px"><input id="bold" type="checkbox"><label style="margin:0">Bold</label></div>
            </div>
          </div>

          <div id="imagePane" class="hidden">
            <div id="exact" style="font-size:14px; margin-bottom:10px"></div>
            <div class="drop" id="drop">Drag an image here, click to choose,<br>or paste with Ctrl+V (e.g. from Paint)</div>
            <input id="file" type="file" accept="image/*" class="hidden">
            <div class="grid" style="margin-top:12px">
              <div><label>Conversion</label>
                <select id="conv"><option value="dither">Dithering (photos)</option><option value="threshold">Threshold (logo/text)</option></select></div>
              <div><label>Threshold / brightness</label><input id="thr" type="range" min="0" max="255" value="128"></div>
              <div class="row" style="padding-top:20px"><input id="inv" type="checkbox"><label style="margin:0">Invert</label></div>
            </div>
          </div>
        </div>

        <div class="card">
          <div class="grid">
            <div><label>Printer</label><select id="printer"></select></div>
            <div><label>Label length (mm)</label><input id="len" type="number" min="5" max="200" value="30"></div>
            <div><label>Orientation</label>
              <select id="orient"><option value="land">Landscape</option><option value="port">Portrait</option></select></div>
            <div class="row" style="padding-top:20px"><input id="flip" type="checkbox"><label style="margin:0">Rotate 180°</label></div>
            <div><label>Density</label>
              <select id="dens"><option value="0">Light</option><option value="1" selected>Normal</option><option value="2">Dark</option></select></div>
            <div><label>Copies</label><input id="copies" type="number" min="1" max="50" value="1"></div>
          </div>
        </div>

        <div class="preview"><canvas class="pv" id="pv"></canvas></div>
        <div id="size" style="text-align:center; font-size:13px; opacity:.75; margin:-4px 0 12px"></div>
        <button class="print" id="print">Print</button>
        <div class="status" id="status"></div>
      </div>`;

    const $ = (id) => r.getElementById(id);
    this._$ = $;
    this._menuBtn = $("menu");
    this._menuBtn.classList.toggle("hidden", !this._narrow);
    this._menuBtn.addEventListener("click", () =>
      this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true })));

    r.querySelectorAll(".tab").forEach((b) => b.addEventListener("click", () => this._setMode(b.dataset.mode)));

    ["text", "fsize", "align", "bold", "conv", "thr", "inv", "len", "orient", "flip", "printer"].forEach((id) => {
      $(id).addEventListener("input", () => this._render());
      $(id).addEventListener("change", () => this._render());
    });

    const drop = $("drop"), file = $("file");
    drop.addEventListener("click", () => file.click());
    file.addEventListener("change", () => file.files[0] && this._loadFile(file.files[0]));
    drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("over"); });
    drop.addEventListener("dragleave", () => drop.classList.remove("over"));
    drop.addEventListener("drop", (e) => {
      e.preventDefault(); drop.classList.remove("over");
      const f = [...e.dataTransfer.files].find((x) => x.type.startsWith("image/"));
      if (f) this._loadFile(f);
    });

    $("print").addEventListener("click", () => this._print());
    this._render();
  }

  async _loadEntries() {
    try {
      this._entries = await this._hass.callWS({ type: "aiyin_label/printers" });
    } catch (e) {
      this._entries = [];
    }
    const sel = this._$("printer");
    const previous = sel.value;
    sel.innerHTML = this._entries.length
      ? this._entries.map((e) => `<option value="${e.entry_id}">${e.title.replace(/</g, "&lt;")}</option>`).join("")
      : `<option value="">No printer configured</option>`;
    if (this._entries.some((e) => e.entry_id === previous)) sel.value = previous;
    this._$("print").disabled = !this._entries.length;
    this._render();
  }

  _setMode(mode) {
    this._mode = mode;
    this.shadowRoot.querySelectorAll(".tab").forEach((b) => b.classList.toggle("on", b.dataset.mode === mode));
    this._$("textPane").classList.toggle("hidden", mode !== "text");
    this._$("imagePane").classList.toggle("hidden", mode !== "image");
    this._render();
  }

  _handlePaste(e) {
    const item = [...(e.clipboardData?.items || [])].find((i) => i.type.startsWith("image/"));
    if (!item) return;
    e.preventDefault();
    this._loadFile(item.getAsFile());
  }

  _loadFile(file) {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      this._img = img;
      this._$("drop").textContent = `${file.name || "Pasted image"} (${img.width}×${img.height}) — click or paste to replace`;
      this._setMode("image");
    };
    img.onerror = () => this._status("Could not load image", "err");
    img.src = url;
  }

  // ---- rendering ----

  _size() {
    const len = Math.max(5, Math.min(200, Number(this._$("len").value) || 30));
    const lenPx = Math.max(DOTS_PER_MM, Math.round((len - this._margin()) * DOTS_PER_MM));
    return this._$("orient").value === "land" ? [lenPx, HEAD_PX] : [HEAD_PX, lenPx];
  }

  // Start margin of the selected printer (set per printer in the integration's settings).
  _margin() {
    const entry = this._entries.find((e) => e.entry_id === this._$("printer").value);
    const v = entry ? Number(entry.start_margin_mm) : DEFAULT_MARGIN_MM;
    return Number.isNaN(v) ? DEFAULT_MARGIN_MM : Math.max(0, Math.min(10, v));
  }

  _render() {
    if (!this._built) return;
    const [w, h] = this._size();
    const c = document.createElement("canvas");
    c.width = w; c.height = h;
    const ctx = c.getContext("2d", { willReadFrequently: true });
    ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, w, h);

    let bits;
    if (this._mode === "text") {
      this._drawText(ctx, w, h);
      bits = this._toBits(ctx, w, h, "threshold", 140, false);
    } else if (this._img) {
      const s = Math.min(w / this._img.width, h / this._img.height);
      const dw = Math.round(this._img.width * s), dh = Math.round(this._img.height * s);
      ctx.drawImage(this._img, Math.round((w - dw) / 2), Math.round((h - dh) / 2), dw, dh);
      bits = this._toBits(ctx, w, h, this._$("conv").value, Number(this._$("thr").value), this._$("inv").checked);
    } else {
      bits = new Uint8Array(w * h);
    }

    // final 1-bit canvas (what gets sent)
    const out = document.createElement("canvas");
    out.width = w; out.height = h;
    const octx = out.getContext("2d");
    const od = octx.createImageData(w, h);
    for (let i = 0; i < bits.length; i++) {
      const v = bits[i] ? 0 : 255;
      od.data[i * 4] = od.data[i * 4 + 1] = od.data[i * 4 + 2] = v;
      od.data[i * 4 + 3] = 255;
    }
    octx.putImageData(od, 0, 0);
    this._out = out;

    // Preview = whole label: the printable design plus the unreachable start strip (grey).
    // The first raster row is the right edge in landscape and the top edge in portrait;
    // "Rotate 180°" swaps that.
    const land = this._$("orient").value === "land";
    const flip = this._$("flip").checked;
    const mPx = Math.round(this._margin() * DOTS_PER_MM);
    const pw = land ? w + mPx : w, ph = land ? h : h + mPx;
    const dx = land && flip ? mPx : 0, dy = !land && !flip ? mPx : 0;
    const pv = this._$("pv");
    pv.width = pw; pv.height = ph;
    pv.style.width = `${pw * SCALE}px`; pv.style.height = `${ph * SCALE}px`;
    const pctx = pv.getContext("2d");
    pctx.fillStyle = "#c8c8c8"; pctx.fillRect(0, 0, pw, ph);
    pctx.drawImage(out, dx, dy);

    // Tell the user the exact image size that prints 1:1 with the current printer, length and orientation.
    this._$("size").textContent =
      `Printable area: ${w} × ${h} px (label ${this._$("len").value || 30} mm minus ${this._margin()} mm start margin, shown grey)`;
    const exact = this._$("exact");
    const size = `<b>${w} × ${h} px</b>`;
    if (!this._img) {
      exact.innerHTML = `For a pixel-for-pixel print, use an image of exactly ${size}. Other sizes are scaled to fit.`;
    } else if (this._img.width === w && this._img.height === h) {
      exact.innerHTML = `Image is ${size}: it matches the printable area and prints pixel for pixel.`;
    } else {
      exact.innerHTML = `Image is ${this._img.width} × ${this._img.height} px and is being rescaled, which blurs fine detail. ` +
        `For a pixel-for-pixel print, use exactly ${size}.`;
    }
  }

  _drawText(ctx, w, h) {
    const text = this._$("text").value || "";
    const lines = text.split("\n");
    const bold = this._$("bold").checked ? "bold " : "";
    const align = this._$("align").value;
    const m = 4;
    const fits = (s) => {
      ctx.font = `${bold}${s}px sans-serif`;
      const maxW = Math.max(...lines.map((l) => ctx.measureText(l).width));
      return maxW <= w - 2 * m && lines.length * s * 1.1 <= h - 2 * m;
    };
    let size = Number(this._$("fsize").value) || 0;
    if (!size) {
      size = 8;
      for (let s = h; s >= 8; s--) if (fits(s)) { size = s; break; }
    }
    ctx.font = `${bold}${size}px sans-serif`;
    ctx.fillStyle = "#000";
    ctx.textBaseline = "middle";
    ctx.textAlign = align;
    const x = align === "left" ? m : align === "right" ? w - m : w / 2;
    const lh = size * 1.1;
    const top = h / 2 - (lh * (lines.length - 1)) / 2;
    lines.forEach((l, i) => ctx.fillText(l, x, top + i * lh));
  }

  // returns Uint8Array, 1 = black
  _toBits(ctx, w, h, mode, thr, invert) {
    const d = ctx.getImageData(0, 0, w, h).data;
    const g = new Float32Array(w * h);
    for (let i = 0; i < w * h; i++) {
      let v = 0.299 * d[i * 4] + 0.587 * d[i * 4 + 1] + 0.114 * d[i * 4 + 2];
      if (invert) v = 255 - v;
      g[i] = v;
    }
    const bits = new Uint8Array(w * h);
    if (mode === "threshold") {
      for (let i = 0; i < g.length; i++) bits[i] = g[i] < thr ? 1 : 0;
      return bits;
    }
    // Floyd–Steinberg; slider shifts brightness around 128
    const bias = 128 - thr;
    for (let i = 0; i < g.length; i++) g[i] = Math.max(0, Math.min(255, g[i] + bias));
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const i = y * w + x;
        const old = g[i];
        const nv = old < 128 ? 0 : 255;
        bits[i] = nv === 0 ? 1 : 0;
        const err = old - nv;
        if (x + 1 < w) g[i + 1] += (err * 7) / 16;
        if (y + 1 < h) {
          if (x > 0) g[i + w - 1] += (err * 3) / 16;
          g[i + w] += (err * 5) / 16;
          if (x + 1 < w) g[i + w + 1] += err / 16;
        }
      }
    }
    return bits;
  }

  // ---- printing ----

  _status(msg, cls = "") {
    const s = this._$("status");
    s.textContent = msg;
    s.className = `status ${cls}`;
  }

  async _print() {
    const entry = this._$("printer").value;
    if (!entry) return;
    if (this._mode === "image" && !this._img) return this._status("Choose or paste an image first", "err");
    if (this._mode === "text" && !this._$("text").value.trim()) return this._status("Type some text first", "err");

    const land = this._$("orient").value === "land";
    const flip = this._$("flip").checked;
    const rotate = land ? (flip ? 270 : 90) : (flip ? 180 : 0);
    const b64 = this._out.toDataURL("image/png").split(",")[1];

    const btn = this._$("print");
    btn.disabled = true;
    this._status("Printing…");
    try {
      await this._hass.callService("aiyin_label", "print", {
        config_entry_id: entry,
        image_base64: b64,
        length_mm: Number(this._$("len").value) || 30,
        start_margin_mm: this._margin(),
        rotate,
        density: Number(this._$("dens").value),
        copies: Math.max(1, Math.min(50, Number(this._$("copies").value) || 1)),
      });
      this._status("Printed ✓", "ok");
    } catch (e) {
      this._status(`Failed: ${e.message || e}`, "err");
    } finally {
      btn.disabled = false;
    }
  }
}

customElements.define("aiyin-label-panel", AiyinLabelPanel);
