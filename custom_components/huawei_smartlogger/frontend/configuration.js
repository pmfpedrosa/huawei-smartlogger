/* Local Home Assistant configuration UI. No external scripts or libraries. */
class SmartLoggerConfiguration extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._selected = new Set();
    this._activeTab = "smartlogger";
    this._busy = false;
  }

  set hass(value) {
    this._hass = value;
    if (this.isConnected && !this._loaded && !this._busy) this._load();
  }

  connectedCallback() {
    if (!this.shadowRoot.firstChild) this._build();
    if (this._hass && !this._loaded && !this._busy) this._load();
  }

  _build() {
    this.shadowRoot.innerHTML = `
      <style>
        :host{display:block;color:var(--primary-text-color,#19313a);background:var(--primary-background-color,#f3f6f7);font:15px var(--paper-font-body1_-_font-family,system-ui,sans-serif);min-height:100vh}
        *{box-sizing:border-box}[hidden]{display:none!important}main{max-width:1280px;margin:auto;padding:28px 24px}h1{font-size:27px;margin:0 0 8px}h2{font-size:18px;margin:0}p{line-height:1.55}.muted{color:var(--secondary-text-color,#61767c)}
        .card{background:var(--card-background-color,white);border:1px solid var(--divider-color,#dce4e5);border-radius:12px;padding:20px;margin-top:18px}
        .tabs{display:flex;gap:6px;border-bottom:1px solid var(--divider-color,#dce4e5);margin:22px 0 0}.tabs button{border:0;border-bottom:3px solid transparent;border-radius:0;padding:14px 22px;background:transparent;color:var(--secondary-text-color,#61767c)}.tabs button[aria-selected=true]{border-bottom-color:var(--primary-color,#147d78);color:var(--primary-text-color,#19313a);font-weight:700}
        button,input{font:inherit;border:1px solid var(--divider-color,#bcced0);border-radius:7px;padding:10px 14px;background:var(--card-background-color,white);color:inherit}button{cursor:pointer}button:disabled{opacity:.5;cursor:default}input[type=checkbox]{width:18px;height:18px;accent-color:var(--primary-color,#147d78)}input[type=number]{width:130px}input[type=search]{max-width:360px;width:100%}.primary{background:var(--primary-color,#147d78);color:white;border-color:transparent}.line{display:flex;align-items:center;gap:14px;flex-wrap:wrap}.spread{justify-content:space-between}label{display:flex;align-items:center;gap:10px}.field{display:flex;align-items:center;gap:10px}.small{font-size:13px}.note{margin:12px 0 0}.toolbar{margin:18px 0}.scroll{overflow:auto;max-height:58vh}table{border-collapse:collapse;width:100%;font-size:14px}th,td{text-align:left;padding:11px 9px;border-bottom:1px solid var(--divider-color,#e4ebec);vertical-align:top}th{position:sticky;top:0;background:var(--secondary-background-color,#f2f6f6);z-index:1}td.address{font-variant-numeric:tabular-nums;font-weight:600;white-space:nowrap}td.value{white-space:nowrap}.detail{font-size:12px;display:block;margin-top:4px;color:var(--secondary-text-color,#61767c)}.error{color:var(--error-color,#b23c31)}.status{min-height:24px;margin-top:18px}.footer{display:flex;justify-content:space-between;align-items:center;gap:16px;margin-top:20px}.footer .buttons{display:flex;gap:10px}a{color:var(--primary-color,#147d78)}
        @media(max-width:650px){main{padding:18px 12px}.card{padding:13px}h1{font-size:23px}.tabs button{padding:12px 16px}.footer{align-items:flex-start;flex-direction:column}.scroll{max-height:55vh}th,td{padding:9px 7px}.field{align-items:flex-start;flex-direction:column}}
      </style>
      <main>
        <h1 id="title">Configure SmartLogger</h1>
        <p class="muted">Choose the registers to create as Home Assistant entities. Both tabs save together for this connection.</p>
        <div class="tabs" role="tablist" aria-label="Register groups">
          <button type="button" id="tab-smartlogger" role="tab" aria-selected="true" aria-controls="smartlogger" tabindex="0">SmartLogger</button>
          <button type="button" id="tab-grid_meter" role="tab" aria-selected="false" aria-controls="grid_meter" tabindex="-1">Grid meter</button>
        </div>
        <section id="smartlogger" class="card" role="tabpanel" aria-labelledby="tab-smartlogger">
          <h2>SmartLogger registers</h2><p class="small muted">Plant and logger values, followed by any advanced device profiles. Register addresses are in ascending numerical order. Write-only commands and reserved logger fields cannot be selected.</p>
          <div class="table-host"></div>
        </section>
        <section id="grid_meter" class="card" role="tabpanel" aria-labelledby="tab-grid_meter" hidden>
          <h2>External grid meter</h2>
          <p class="small muted">All 44 power-meter records from Modbus manual section 2.4, plus the five public device records. These values come from the meter connected to the SmartLogger.</p>
          <div class="line">
            <label><input id="meter-enabled" type="checkbox">Enable grid meter</label>
            <label class="field">Meter Modbus address<input id="meter-unit" type="number" min="1" max="247" step="1" value="1"></label>
            <button type="button" id="read-meter">Apply &amp; read meter</button>
          </div>
          <p class="small note muted">Use the meter's RS485/logical address from the SmartLogger WebUI, not the SmartLogger unit ID. No <code>meter:N</code> text is required here. Records labelled “Reserved” remain selectable; records 16–25 are documented for DL/T 645 meters only.</p>
          <p id="meter-dirty" class="small error" hidden>Apply the meter settings before saving or selecting its registers.</p>
          <div class="table-host"></div>
        </section>
        <p id="status" class="status" role="status" aria-live="polite">Loading configuration…</p>
        <div class="footer"><span id="selection-count" class="muted"></span><div class="buttons"><button type="button" id="cancel">Cancel</button><button type="button" id="refresh">Refresh values</button><button type="button" id="save" class="primary">Save both tabs</button></div></div>
        <p class="small muted">Values are a snapshot. Unsupported records show their read error and can still be selected. Unselected registers are not polled after saving.</p>
        <p id="done" hidden><a href="/config/integrations/dashboard?domain=huawei_smartlogger">Return to integrations</a></p>
      </main>`;
    this.$ = (id) => this.shadowRoot.getElementById(id);
    for (const tab of ["smartlogger", "grid_meter"]) {
      const button = this.$(`tab-${tab}`);
      button.addEventListener("click", () => this._showTab(tab));
      button.addEventListener("keydown", (event) => {
        if (["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) {
          event.preventDefault();
          const next = event.key === "Home" ? "smartlogger" : event.key === "End" ? "grid_meter" : tab === "smartlogger" ? "grid_meter" : "smartlogger";
          this._showTab(next);
          this.$(`tab-${next}`).focus();
        }
      });
    }
    for (const id of ["meter-enabled", "meter-unit"]) this.$(id).addEventListener("change", () => {
      this._meterDirty = true;
      this.$("meter-dirty").hidden = false;
      this._renderTables();
      this._buttons();
    });
    this.$("read-meter").addEventListener("click", () => this._read(true));
    this.$("refresh").addEventListener("click", () => this._read(false));
    this.$("save").addEventListener("click", () => this._save());
    this.$("cancel").addEventListener("click", () => this._discard());
    this._buttons();
  }

  _showTab(tab) {
    this._activeTab = tab;
    for (const name of ["smartlogger", "grid_meter"]) {
      this.$(name).hidden = name !== tab;
      this.$(`tab-${name}`).setAttribute("aria-selected", String(name === tab));
      this.$(`tab-${name}`).tabIndex = name === tab ? 0 : -1;
    }
  }

  _buttons() {
    const disabled = this._busy || !this._loaded || this._saved;
    this.$("cancel").disabled = disabled;
    for (const id of ["read-meter", "meter-enabled", "meter-unit"]) this.$(id).disabled = disabled;
    this.$("save").disabled = disabled || this._meterDirty;
    this.$("refresh").disabled = disabled || this._meterDirty;
  }

  _message(text, error = false) {
    this.$("status").textContent = text;
    this.$("status").classList.toggle("error", error);
  }

  async _rpc(action, fields = {}) {
    return this._hass.callWS({ type: "huawei_smartlogger/configuration", flow_id: this._flowId, action, ...fields });
  }

  async _load() {
    this._flowId = new URLSearchParams(window.location.search).get("flow_id");
    if (!this._flowId) { this._message("Open this screen from the integration's setup or Configure dialog.", true); return; }
    this._busy = true;
    try { this._accept(await this._rpc("get")); }
    catch (error) {
      this._message(error.message || "Could not load configuration. Open Configure again.", true);
      this.$("done").hidden = false;
    }
    finally { this._busy = false; this._buttons(); this._renderTables(); }
  }

  _accept(state) {
    this._state = state;
    this._selected = new Set(state.selected);
    this._loaded = true;
    this._meterDirty = false;
    this.$("title").textContent = `Configure ${state.name}`;
    this.$("meter-enabled").checked = state.grid_meter_enabled;
    this.$("meter-unit").value = state.grid_meter_unit_id;
    this.$("meter-dirty").hidden = true;
    this._renderTables();
    this._message("Select the required registers in either tab, then save both tabs together.");
  }

  _renderTables() {
    if (!this._state) return;
    for (const tab of ["smartlogger", "grid_meter"]) {
      const host = this.$(tab).querySelector(".table-host");
      const previousFilter = host.querySelector("input[type=search]")?.value || "";
      host.replaceChildren();
      const toolbar = document.createElement("div");
      toolbar.className = "line spread toolbar";
      const search = document.createElement("input");
      search.type = "search";
      search.placeholder = "Filter name or register address";
      search.setAttribute("aria-label", `Filter ${tab === "grid_meter" ? "grid meter" : "SmartLogger"} registers`);
      search.value = previousFilter;
      toolbar.append(search);
      const actions = document.createElement("div"); actions.className = "line";
      for (const [label, selected] of [["Select visible", true], ["Clear visible", false]]) {
        const button = document.createElement("button"); button.type = "button"; button.textContent = label;
        button.disabled = this._busy || this._saved || (tab === "grid_meter" && this._meterDirty);
        button.addEventListener("click", () => {
          for (const input of host.querySelectorAll("tbody tr:not([hidden]) input[type=checkbox]:not(:disabled)")) {
            input.checked = selected;
            selected ? this._selected.add(input.value) : this._selected.delete(input.value);
          }
          this._count();
        });
        actions.append(button);
      }
      toolbar.append(actions); host.append(toolbar);
      const scroll = document.createElement("div"); scroll.className = "scroll";
      const table = document.createElement("table");
      table.setAttribute("aria-label", `${tab === "grid_meter" ? "Grid meter" : "SmartLogger"} registers in ascending address order`);
      const thead = document.createElement("thead"); const tr = document.createElement("tr");
      for (const title of ["Entity", "Register", "Variable", "Type", "Unit", "Current value", "Unit ID"]) {
        const th = document.createElement("th"); th.scope = "col"; th.textContent = title; tr.append(th);
      }
      thead.append(tr); table.append(thead);
      const tbody = document.createElement("tbody");
      const rows = this._state.rows.filter(row => row.tab === tab).sort((a, b) => a.address - b.address || a.unit_id - b.unit_id || a.key.localeCompare(b.key));
      for (const row of rows) {
        const line = document.createElement("tr");
        line.dataset.address = row.address;
        line.dataset.key = row.key;
        line.dataset.filter = `${row.address} ${row.name} ${row.device}`.toLowerCase();
        const cell = document.createElement("td"); const input = document.createElement("input");
        input.type = "checkbox"; input.value = row.key; input.checked = this._selected.has(row.key);
        input.disabled = !row.selectable || this._busy || this._saved || (tab === "grid_meter" && this._meterDirty);
        input.setAttribute("aria-label", `Create entity for ${row.device} ${row.name}, register ${row.address}`);
        input.addEventListener("change", () => { input.checked ? this._selected.add(row.key) : this._selected.delete(row.key); this._count(); });
        cell.append(input); line.append(cell);
        const values = [row.address, row.name, row.datatype, row.unit || "—", row.error || (row.value === null ? "—" : String(row.value)), row.unit_id];
        values.forEach((value, index) => {
          const td = document.createElement("td"); td.textContent = String(value);
          if (index === 0) td.className = "address";
          if (index === 4) td.className = row.error ? "small muted" : "value";
          if (index === 1) {
            const detail = document.createElement("span"); detail.className = "detail";
            detail.textContent = [row.device, row.note].filter(Boolean).join(" · "); td.append(detail);
          }
          line.append(td);
        });
        tbody.append(line);
      }
      table.append(tbody); scroll.append(table); host.append(scroll);
      const filter = () => { for (const row of tbody.rows) row.hidden = !row.dataset.filter.includes(search.value.toLowerCase()); };
      search.addEventListener("input", filter); filter();
    }
    this._count();
  }

  _count() { this.$("selection-count").textContent = `${this._selected.size} ${this._selected.size === 1 ? "entity" : "entities"} selected across both tabs`; }

  async _read(applyMeter) {
    if (this._busy) return;
    const fields = { variables: [...this._selected] };
    if (applyMeter) {
      const unit = Number(this.$("meter-unit").value);
      if (!Number.isInteger(unit) || unit < 1 || unit > 247) { this._message("Enter a meter address between 1 and 247.", true); return; }
      fields.grid_meter_enabled = this.$("meter-enabled").checked;
      fields.grid_meter_unit_id = unit;
    }
    this._busy = true; this._buttons(); this._renderTables(); this._message("Reading register values. Please wait…");
    try { this._accept(await this._rpc("read", fields)); }
    catch (error) { this._message(error.message || "Could not read the registers.", true); }
    finally { this._busy = false; this._buttons(); this._renderTables(); }
  }

  async _save() {
    if (this._busy || this._meterDirty) return;
    this._busy = true; this._buttons(); this._renderTables(); this._message("Saving both tabs…");
    try {
      await this._rpc("save", { variables: [...this._selected] });
      this._saved = true; this.$("done").hidden = false;
      this._message("Configuration saved. You can close this window and return to Home Assistant.");
    } catch (error) { this._message(error.message || "Could not save this configuration.", true); }
    finally { this._busy = false; this._buttons(); this._renderTables(); }
  }

  async _discard() {
    if (this._busy || this._saved) return;
    this._busy = true; this._buttons();
    try {
      await this._rpc("discard");
      this._saved = true; this.$("done").hidden = false;
      this._message("Configuration cancelled. No changes were saved.");
    } catch (error) { this._message(error.message || "Could not cancel this configuration.", true); }
    finally { this._busy = false; this._buttons(); this._renderTables(); }
  }
}

if (!customElements.get("huawei-smartlogger-config")) customElements.define("huawei-smartlogger-config", SmartLoggerConfiguration);
