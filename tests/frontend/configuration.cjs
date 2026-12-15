/* Isolated development test, not automation of the user's existing browser. */
const assert = require("node:assert/strict");
const { spawn } = require("node:child_process");
const fs = require("node:fs/promises");
const path = require("node:path");
const { chromium } = require("playwright");

(async () => {
  const root = path.resolve(__dirname, "../..");
  const fixture = spawn(process.env.HUAWEI_TEST_PYTHON || "python", [path.join(__dirname, "preview_server.py")],
    { cwd: root, windowsHide: true, stdio: ["ignore", "pipe", "pipe"] });
  let url, browser;
  const errors = [];
  fixture.stderr.on("data", data => errors.push(String(data)));
  try {
    url = await new Promise((resolve, reject) => {
      let output = "";
      const timer = setTimeout(() => reject(new Error(`Preview startup timed out: ${errors.join("")}`)), 15000);
      fixture.once("exit", code => { clearTimeout(timer); reject(new Error(`Preview exited ${code}: ${errors.join("")}`)); });
      fixture.stdout.on("data", data => {
        output += String(data);
        if (output.includes("\n")) {
          clearTimeout(timer);
          try { resolve(JSON.parse(output.split("\n")[0]).url); } catch (error) { reject(error); }
        }
      });
    });
    browser = await chromium.launch({ headless: true, ...(process.platform === "win32" ? { channel: "msedge" } : {}) });
    const page = await browser.newPage({ viewport: { width: 1280, height: 1000 } });
    const pageErrors = [];
    page.on("pageerror", error => pageErrors.push(error.message));
    await page.goto(`${url}/?flow_id=preview`);
    const save = page.getByRole("button", { name: "Save both tabs", exact: true });
    await save.waitFor();
    await page.waitForFunction(() => !document.querySelector("huawei-smartlogger-config").shadowRoot.querySelector("#save").disabled);
    assert.equal(await page.getByRole("tab", { name: "SmartLogger", exact: true }).getAttribute("aria-selected"), "true");
    const loggerPower = page.getByRole("checkbox", { name: "Create entity for SmartLogger Active power, register 40525", exact: true });
    await loggerPower.check();
    const addresses = async tab => page.locator(`#${tab} tbody tr`).evaluateAll(rows => rows.map(row => Number(row.dataset.address)));
    let order = await addresses("smartlogger");
    assert.deepEqual(order, [...order].sort((a, b) => a - b));
    await fs.mkdir(path.join(root, "dist"), { recursive: true });
    await page.screenshot({ path: path.join(root, "dist/smartlogger-tab-preview.png"), fullPage: true });

    await page.getByRole("tab", { name: "Grid meter", exact: true }).click();
    assert.equal(await page.locator("#grid_meter tbody tr").count(), 49);
    assert.equal(await page.locator("#grid_meter tbody input:not(:disabled)").count(), 0);
    await page.getByRole("checkbox", { name: "Enable grid meter", exact: true }).check();
    assert.equal(await save.isEnabled(), false);
    await page.getByRole("spinbutton", { name: "Meter Modbus address", exact: true }).fill("11");
    await page.getByRole("button", { name: "Apply & read meter", exact: true }).click();
    await page.waitForFunction(() => !document.querySelector("huawei-smartlogger-config").shadowRoot.querySelector("#save").disabled);
    assert.match(await page.locator('#grid_meter tr[data-address="32341"]').innerText(), /Modbus exception/);
    assert.equal(await page.locator('#grid_meter tr[data-address="32341"] td:last-child').innerText(), "11");
    await page.getByRole("spinbutton", { name: "Meter Modbus address", exact: true }).fill("1");
    await page.getByRole("button", { name: "Apply & read meter", exact: true }).click();
    await page.waitForFunction(() => !document.querySelector("huawei-smartlogger-config").shadowRoot.querySelector("#save").disabled);
    order = await addresses("grid_meter");
    assert.deepEqual(order, [...order].sort((a, b) => a - b));
    assert.equal(order.filter(address => address < 65521).length, 44);
    for (const address of [32282, 32285, 32289, 32291]) {
      assert.equal(await page.locator(`#grid_meter tr[data-address="${address}"] input`).isEnabled(), true);
    }
    const total = page.locator('#grid_meter tr[data-address="32341"] input');
    await total.check();
    await page.locator('#grid_meter tr[data-address="32282"] input').check();
    await page.getByRole("tab", { name: "SmartLogger", exact: true }).click();
    assert.equal(await loggerPower.isChecked(), true);
    await page.getByRole("tab", { name: "Grid meter", exact: true }).click();
    assert.equal(await total.isChecked(), true);
    await page.getByRole("searchbox", { name: "Filter grid meter registers", exact: true }).fill("32341");
    assert.equal(await page.locator("#grid_meter tbody tr:not([hidden])").count(), 1);
    assert.match(await page.locator('#grid_meter tr[data-address="32341"]').innerText(), /54321/);
    await page.getByRole("button", { name: "Clear visible", exact: true }).click();
    assert.equal(await total.isChecked(), false);
    await page.getByRole("button", { name: "Select visible", exact: true }).click();
    assert.equal(await total.isChecked(), true);
    await page.screenshot({ path: path.join(root, "dist/grid-meter-tab-preview.png"), fullPage: true });
    await save.click();
    await page.getByRole("status").filter({ hasText: "Configuration saved" }).waitFor();
    const result = await (await fetch(`${url}/saved`)).json();
    assert.deepEqual(result.selected.sort(), ["logger:0:40525", "meter:1:32282", "meter:1:32341"].sort());
    assert.equal(result.devices, "meter:1");
    await page.reload();
    await page.getByRole("button", { name: "Cancel", exact: true }).waitFor({ state: "visible" });
    await page.waitForFunction(() => !document.querySelector("huawei-smartlogger-config").shadowRoot.querySelector("#cancel").disabled);
    await page.getByRole("tab", { name: "Grid meter", exact: true }).click();
    await page.locator('#grid_meter tr[data-address="32341"] input').uncheck();
    await page.getByRole("button", { name: "Cancel", exact: true }).click();
    await page.getByRole("status").filter({ hasText: "Configuration cancelled" }).waitFor();
    const unchanged = await (await fetch(`${url}/saved`)).json();
    assert.deepEqual(unchanged, result);
    assert.equal(await save.isEnabled(), false);
    assert.deepEqual(pageErrors, []);
    console.log("PASS: two tabs, all 44 meter records, numeric order, reads, selections, save and cancel without changes");
  } finally {
    if (browser) await browser.close();
    if (url) await fetch(`${url}/stop`).catch(() => {});
    if (fixture.exitCode === null) {
      await Promise.race([new Promise(resolve => fixture.once("exit", resolve)), new Promise(resolve => setTimeout(resolve, 3000))]);
      if (fixture.exitCode === null) fixture.kill();
    }
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
