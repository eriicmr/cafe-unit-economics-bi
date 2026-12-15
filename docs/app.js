/* Café Vereda • Bistrô — Interactive Client-Side BI Engine */
(function () {
  const D = window.CAFE_DATA;
  if (!D) {
    console.error("CAFE_DATA not loaded");
    return;
  }

  const state = {
    tab: "pnl",
    month: "ALL",       // "ALL" or 0..5
    menuGroup: "ALL",   // "ALL" or "Kitchen & Food" / "Coffee & Non-Alcoholic" / "Bar & Retail"
    pm: "ALL",          // "ALL" or 0..6
    matrixGroup: "Kitchen & Food",
    maxLiftPct: 20,
    elasticityPct: 5,
    pixShiftPct: 25,
  };

  const charts = {};
  const COLORS = {
    navy: "#162b4d",
    teal: "#0f766e",
    tealLight: "#0d9488",
    amber: "#d97706",
    coral: "#dc2626",
    purple: "#6d28d9",
    slate: "#64748b",
    grid: "#e2e8f0",
  };

  const GRP_BITS = {
    "Kitchen & Food": 1,
    "Coffee & Non-Alcoholic": 2,
    "Bar & Retail": 4,
  };

  const fmtBRL = (v, dec = 0) =>
    "R$ " +
    Number(v || 0).toLocaleString("en-US", {
      minimumFractionDigits: dec,
      maximumFractionDigits: dec,
    });
  const fmtInt = (v) => Math.round(v || 0).toLocaleString("en-US");
  const fmtPct = (v, dec = 1) => Number(v || 0).toFixed(dec) + "%";

  function filterCube() {
    const mFilter = state.month === "ALL" ? null : Number(state.month);
    const pmFilter = state.pm === "ALL" ? null : Number(state.pm);
    const grpFilter = state.menuGroup === "ALL" ? null : state.menuGroup;
    const out = [];
    for (let i = 0; i < D.cube.length; i++) {
      const r = D.cube[i];
      if (mFilter !== null && r[0] !== mFilter) continue;
      if (pmFilter !== null && r[3] !== pmFilter) continue;
      if (grpFilter !== null && D.menu[r[2]].grp !== grpFilter) continue;
      out.push(r);
    }
    return out;
  }

  function countDistinctOrders(dowFilter = null, mOverride = undefined) {
    const mFilter = mOverride !== undefined ? mOverride : state.month === "ALL" ? null : Number(state.month);
    const pmFilter = state.pm === "ALL" ? null : Number(state.pm);
    const gbit = state.menuGroup === "ALL" ? null : GRP_BITS[state.menuGroup];
    let total = 0;
    for (let i = 0; i < D.orders.length; i++) {
      const o = D.orders[i];
      if (mFilter !== null && o[0] !== mFilter) continue;
      if (dowFilter !== null && o[1] !== dowFilter) continue;
      if (pmFilter !== null && o[2] !== pmFilter) continue;
      if (gbit !== null && (o[3] & gbit) === 0) continue;
      total += o[4];
    }
    return total;
  }

  function getOpenDaysByDow() {
    const mFilter = state.month === "ALL" ? null : Number(state.month);
    const map = { 2: 0, 3: 0, 4: 0, 5: 0, 6: 0, 7: 0 };
    for (const [mIdx, dow, cnt] of D.openDays) {
      if (mFilter !== null && mIdx !== mFilter) continue;
      map[dow] = (map[dow] || 0) + cnt;
    }
    return map;
  }

  function destroyChart(key) {
    if (charts[key]) {
      charts[key].destroy();
      delete charts[key];
    }
  }

  function renderKPIs(rows) {
    let gross = 0, disc = 0, net = 0, svc = 0, mdr = 0, tax = 0, cashPre = 0, cmv = 0, contrib = 0, units = 0;
    for (const r of rows) {
      units += r[4];
      gross += r[5];
      disc += r[6];
      net += r[7];
      svc += r[8];
      mdr += r[9];
      tax += r[10];
      cashPre += r[11];
      cmv += r[12];
      contrib += r[13];
    }
    const orders = countDistinctOrders();
    const cmvPct = net > 0 ? (cmv / net) * 100 : 0;
    const marginPct = net > 0 ? (contrib / net) * 100 : 0;
    const cashContrib = cashPre - cmv;
    const gap = contrib - cashContrib;
    const avgTicket = orders > 0 ? net / orders : 0;

    document.getElementById("kpi-net").textContent = fmtBRL(net);
    document.getElementById("kpi-net-sub").textContent = `Gross ${fmtBRL(gross)} • Disc ${fmtBRL(disc)}`;

    document.getElementById("kpi-contrib").textContent = fmtBRL(contrib);
    document.getElementById("kpi-contrib-sub").textContent = `${fmtPct(marginPct)} operating margin (accrual)`;

    const cmvEl = document.getElementById("kpi-cmv");
    cmvEl.textContent = fmtPct(cmvPct);
    cmvEl.className = "kpi-value " + (cmvPct > D.meta.cmvTargetPct ? "alert" : "ok");
    document.getElementById("kpi-cmv-sub").textContent = `${fmtBRL(cmv)} total CMV • Target <= 35.0%`;

    document.getElementById("kpi-cash").textContent = fmtBRL(cashContrib);
    document.getElementById("kpi-cash-sub").textContent = `Non-cash gap: ${fmtBRL(gap)} (tabs & staff)`;

    document.getElementById("kpi-orders").textContent = fmtInt(orders);
    document.getElementById("kpi-orders-sub").textContent = `Avg ticket ${fmtBRL(avgTicket, 2)} • ${fmtInt(units)} units`;

    // Update filter summary pill
    const mTxt = state.month === "ALL" ? "All 6 Months" : D.monthLabels[Number(state.month)];
    const gTxt = state.menuGroup === "ALL" ? "All Menu Groups" : state.menuGroup;
    const pTxt = state.pm === "ALL" ? "All Payment Methods" : D.paymentMethods[Number(state.pm)].name;
    document.getElementById("active-filter-summary").textContent = `${mTxt}  |  ${gTxt}  |  ${pTxt}`;

    return { gross, disc, net, svc, mdr, tax, cashPre, cmv, contrib, cashContrib, gap, units, orders };
  }

  /* ---------------- TAB 1: P&L & CASH BRIDGE ---------------- */
  function renderTabPnL(rows, totals) {
    // Monthly series (always shows all 6 months for trend context, filtered by Menu Group & Payment Method)
    const pmFilter = state.pm === "ALL" ? null : Number(state.pm);
    const grpFilter = state.menuGroup === "ALL" ? null : state.menuGroup;
    const mNet = [0, 0, 0, 0, 0, 0];
    const mContrib = [0, 0, 0, 0, 0, 0];
    for (const r of D.cube) {
      if (pmFilter !== null && r[3] !== pmFilter) continue;
      if (grpFilter !== null && D.menu[r[2]].grp !== grpFilter) continue;
      mNet[r[0]] += r[7];
      mContrib[r[0]] += r[13];
    }

    const activeMonth = state.month === "ALL" ? null : Number(state.month);
    const barColorsNet = mNet.map((_, i) => (activeMonth === null || activeMonth === i ? COLORS.navy : "rgba(22,43,77,0.22)"));
    const barColorsCon = mContrib.map((_, i) => (activeMonth === null || activeMonth === i ? COLORS.teal : "rgba(15,118,110,0.22)"));

    destroyChart("monthly");
    charts.monthly = new Chart(document.getElementById("chart-monthly"), {
      type: "bar",
      data: {
        labels: ["Jun", "Jul", "Aug", "Sep", "Oct", "Nov"],
        datasets: [
          { label: "Net Billed Sales", data: mNet.map((v) => Math.round(v)), backgroundColor: barColorsNet, borderRadius: 4 },
          { label: "Operating Contribution", data: mContrib.map((v) => Math.round(v)), backgroundColor: barColorsCon, borderRadius: 4 },
          {
            type: "line",
            label: "Monthly Fixed OpEx Ref (R$ 10.5k)",
            data: [10500, 10500, 10500, 10500, 10500, 10500],
            borderColor: COLORS.slate,
            borderDash: [5, 4],
            borderWidth: 1.6,
            pointRadius: 0,
            fill: false,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: "top", align: "start", labels: { boxWidth: 12, font: { size: 11.5 } } },
          tooltip: {
            callbacks: {
              label: (ctx) => `${ctx.dataset.label}: ${fmtBRL(ctx.parsed.y)}`,
            },
          },
        },
        scales: {
          y: {
            beginAtZero: true,
            grid: { color: COLORS.grid },
            ticks: { callback: (v) => "R$ " + (v / 1000).toFixed(0) + "k", font: { size: 11 } },
          },
          x: { grid: { display: false }, ticks: { font: { size: 11.5, weight: "600" } } },
        },
      },
    });

    // Waterfall: Net Billed -> -CMV -> -Tax & MDR -> Operating Contrib -> -Non-Cash Gap -> Counter Cash Contrib
    const net = totals.net;
    const afterCmv = net - totals.cmv;
    const taxMdr = totals.tax + totals.mdr;
    const afterTaxMdr = totals.contrib;
    const cashC = totals.cashContrib;

    const wfData = [
      [0, net],
      [afterCmv, net],
      [afterTaxMdr, afterCmv],
      [0, afterTaxMdr],
      [Math.min(cashC, afterTaxMdr), Math.max(cashC, afterTaxMdr)],
      [0, Math.max(0, cashC)],
    ];
    const wfLabels = ["Net Billed", "Prod. Cost\n(CMV)", "Tax & MDR", "Operating\nContrib.", "ON HOLD &\nStaff Gap", "Counter Cash\nContrib."];
    const wfColors = [COLORS.navy, COLORS.coral, COLORS.amber, COLORS.teal, COLORS.purple, COLORS.tealLight];
    const wfActual = [net, -totals.cmv, -taxMdr, afterTaxMdr, -totals.gap, cashC];

    destroyChart("waterfall");
    charts.waterfall = new Chart(document.getElementById("chart-waterfall"), {
      type: "bar",
      data: {
        labels: wfLabels,
        datasets: [{ data: wfData, backgroundColor: wfColors, borderRadius: 4, borderSkipped: false }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: (ctx) => {
                const v = wfActual[ctx.dataIndex];
                return (v >= 0 ? "" : "-") + fmtBRL(Math.abs(v), 2);
              },
            },
          },
        },
        scales: {
          y: {
            beginAtZero: true,
            grid: { color: COLORS.grid },
            ticks: { callback: (v) => "R$ " + (v / 1000).toFixed(0) + "k", font: { size: 11 } },
          },
          x: { grid: { display: false }, ticks: { font: { size: 10.5 } } },
        },
      },
    });

    // Category P&L Table
    const catMap = {};
    for (const r of rows) {
      const m = D.menu[r[2]];
      if (!catMap[m.cat]) catMap[m.cat] = { cat: m.cat, grp: m.grp, units: 0, net: 0, cmv: 0, contrib: 0 };
      catMap[m.cat].units += r[4];
      catMap[m.cat].net += r[7];
      catMap[m.cat].cmv += r[12];
      catMap[m.cat].contrib += r[13];
    }
    const catList = Object.values(catMap).sort((a, b) => b.contrib - a.contrib);
    const tbody = document.getElementById("tbody-categories");
    tbody.innerHTML =
      catList
        .map((c) => {
          const cmvPct = c.net > 0 ? (c.cmv / c.net) * 100 : 0;
          const mPct = c.net > 0 ? (c.contrib / c.net) * 100 : 0;
          const share = totals.net > 0 ? (c.net / totals.net) * 100 : 0;
          const badgeCls = cmvPct > 45 ? "crit" : cmvPct > 35 ? "warn" : "ok";
          return `<tr>
            <td><strong>${c.cat}</strong></td>
            <td>${c.grp}</td>
            <td class="num">${fmtInt(c.units)}</td>
            <td class="num">${fmtBRL(c.net, 2)}</td>
            <td class="num">${fmtPct(share)}</td>
            <td class="num"><span class="badge ${badgeCls}">${fmtPct(cmvPct)}</span></td>
            <td class="num"><strong>${fmtBRL(c.contrib, 2)}</strong></td>
            <td class="num">${fmtPct(mPct)}</td>
          </tr>`;
        })
        .join("") +
      `<tr class="total-row">
        <td>TOTAL</td><td>—</td>
        <td class="num">${fmtInt(totals.units)}</td>
        <td class="num">${fmtBRL(totals.net, 2)}</td>
        <td class="num">100.0%</td>
        <td class="num">${fmtPct(totals.net > 0 ? (totals.cmv / totals.net) * 100 : 0)}</td>
        <td class="num">${fmtBRL(totals.contrib, 2)}</td>
        <td class="num">${fmtPct(totals.net > 0 ? (totals.contrib / totals.net) * 100 : 0)}</td>
      </tr>`;
  }

  /* ---------------- TAB 2: MENU ENGINEERING & REPRICING LAB ---------------- */
  function renderTabMenu(rows) {
    // Use selected menuGroup if specific, otherwise use Tab 2's dedicated matrixGroup toggle
    const targetGrp = state.menuGroup !== "ALL" ? state.menuGroup : state.matrixGroup;
    document.querySelectorAll(".matrix-grp-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.group === targetGrp);
      btn.disabled = state.menuGroup !== "ALL";
      btn.style.opacity = state.menuGroup !== "ALL" && btn.dataset.group !== targetGrp ? "0.45" : "1";
    });

    // Aggregate SKUs within targetGrp
    const skuMap = {};
    for (const r of rows) {
      const m = D.menu[r[2]];
      if (m.grp !== targetGrp) continue;
      if (!skuMap[m.sku]) {
        skuMap[m.sku] = { ...m, units: 0, net: 0, cmv: 0, contrib: 0 };
      }
      skuMap[m.sku].units += r[4];
      skuMap[m.sku].net += r[7];
      skuMap[m.sku].cmv += r[12];
      skuMap[m.sku].contrib += r[13];
    }
    const items = Object.values(skuMap).filter((x) => x.units > 0);
    const totalUnits = items.reduce((s, x) => s + x.units, 0);
    const totalContrib = items.reduce((s, x) => s + x.contrib, 0);
    const popBench = items.length > 0 ? 0.7 * (totalUnits / items.length) : 0;
    const marginBench = totalUnits > 0 ? totalContrib / totalUnits : 0;

    const maxLiftFrac = state.maxLiftPct / 100;
    const elastFrac = state.elasticityPct / 100;
    const monthsScale = state.month === "ALL" ? 2.0 : 12.0; // annualization multiplier

    let simSkus = 0;
    let simPeriodUplift = 0;
    let baseNet = 0;
    let baseCmv = 0;
    let newNet = 0;
    let newCmv = 0;

    const enriched = items.map((x) => {
      const uContrib = x.contrib / x.units;
      const highPop = x.units >= popBench;
      const highM = uContrib >= marginBench;
      const quad = highPop && highM ? "Star" : highPop ? "Plowhorse" : highM ? "Puzzle" : "Dog";

      let liftBRL = 0;
      let uplift = 0;
      baseNet += x.net;
      baseCmv += x.cmv;
      if (x.cmvPct > 35.0) {
        const idealPrice = Math.round((x.cost / 0.35) * 2) / 2;
        const cappedPrice = Math.min(x.price * (1 + maxLiftFrac), idealPrice);
        liftBRL = Math.max(0, Number((cappedPrice - x.price).toFixed(2)));
        if (liftBRL > 0) {
          simSkus += 1;
          uplift = x.units * (1 - elastFrac) * (liftBRL * 0.918) - x.units * elastFrac * uContrib;
          simPeriodUplift += uplift;
          newNet += x.net * (1 - elastFrac) + x.units * (1 - elastFrac) * liftBRL;
          newCmv += x.cmv * (1 - elastFrac);
        } else {
          newNet += x.net;
          newCmv += x.cmv;
        }
      } else {
        newNet += x.net;
        newCmv += x.cmv;
      }

      return { ...x, uContrib, quad, liftBRL, newPrice: x.price + liftBRL, uplift };
    });

    // Update Simulator Readouts
    document.getElementById("sim-lift-val").textContent = `+${state.maxLiftPct}%`;
    document.getElementById("sim-elast-val").textContent = `-${state.elasticityPct}%`;
    document.getElementById("sim-skus-count").textContent = fmtInt(simSkus);
    document.getElementById("sim-period-uplift").textContent = (simPeriodUplift >= 0 ? "+" : "-") + fmtBRL(Math.abs(simPeriodUplift));
    document.getElementById("sim-annual-uplift").textContent = (simPeriodUplift >= 0 ? "+" : "-") + fmtBRL(Math.abs(simPeriodUplift * monthsScale));
    const oldCmvPct = baseNet > 0 ? (baseCmv / baseNet) * 100 : 0;
    const newCmvPct = newNet > 0 ? (newCmv / newNet) * 100 : 0;
    document.getElementById("sim-new-cmv").textContent = `${fmtPct(oldCmvPct)} → ${fmtPct(newCmvPct)}`;

    // Scatter datasets by CMV severity
    const dsOk = [], dsWarn = [], dsCrit = [];
    for (const it of enriched) {
      const pt = {
        x: it.units,
        y: Number(it.uContrib.toFixed(2)),
        r: Math.max(5, Math.min(18, Math.sqrt(Math.max(10, it.contrib)) * 0.34)),
        meta: it,
      };
      if (it.cmvPct > 45) dsCrit.push(pt);
      else if (it.cmvPct > 35) dsWarn.push(pt);
      else dsOk.push(pt);
    }

    const benchmarkPlugin = {
      id: "quadrantLines",
      afterDatasetsDraw(chart) {
        const { ctx, chartArea, scales } = chart;
        if (!chartArea) return;
        const xPx = scales.x.getPixelForValue(popBench);
        const yPx = scales.y.getPixelForValue(marginBench);
        ctx.save();
        ctx.strokeStyle = "rgba(22, 43, 77, 0.55)";
        ctx.lineWidth = 1.25;
        ctx.setLineDash([5, 4]);
        if (xPx >= chartArea.left && xPx <= chartArea.right) {
          ctx.beginPath();
          ctx.moveTo(xPx, chartArea.top);
          ctx.lineTo(xPx, chartArea.bottom);
          ctx.stroke();
        }
        if (yPx >= chartArea.top && yPx <= chartArea.bottom) {
          ctx.beginPath();
          ctx.moveTo(chartArea.left, yPx);
          ctx.lineTo(chartArea.right, yPx);
          ctx.stroke();
        }
        ctx.setLineDash([]);
        ctx.font = "700 10.5px Inter, sans-serif";
        ctx.fillStyle = "rgba(15, 118, 110, 0.85)";
        ctx.textAlign = "right";
        ctx.fillText("STARS (Protect)", chartArea.right - 8, chartArea.top + 16);
        ctx.fillStyle = "rgba(185, 28, 28, 0.85)";
        ctx.fillText("PLOWHORSES (Reprice / BOM)", chartArea.right - 8, chartArea.bottom - 8);
        ctx.textAlign = "left";
        ctx.fillStyle = "rgba(22, 43, 77, 0.8)";
        ctx.fillText("PUZZLES (Upsell)", chartArea.left + 8, chartArea.top + 16);
        ctx.fillStyle = "rgba(100, 116, 139, 0.85)";
        ctx.fillText("DOGS (Audit)", chartArea.left + 8, chartArea.bottom - 8);
        ctx.restore();
      },
    };

    const maxUnits = Math.max(10, ...enriched.map((it) => it.units));
    const maxMargin = Math.max(10, ...enriched.map((it) => it.uContrib));

    destroyChart("matrix");
    charts.matrix = new Chart(document.getElementById("chart-matrix"), {
      type: "bubble",
      data: {
        datasets: [
          { label: "On Target (<=35% CMV)", data: dsOk, backgroundColor: "rgba(15, 118, 110, 0.72)", borderColor: "#0f172a", borderWidth: 0.9 },
          { label: "Alert (35%–45% CMV)", data: dsWarn, backgroundColor: "rgba(217, 119, 6, 0.78)", borderColor: "#0f172a", borderWidth: 0.9 },
          { label: "Critical (>45% CMV)", data: dsCrit, backgroundColor: "rgba(220, 38, 38, 0.82)", borderColor: "#0f172a", borderWidth: 1.0 },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        layout: { padding: { top: 8, right: 12 } },
        plugins: {
          legend: { position: "top", align: "start", labels: { boxWidth: 11, font: { size: 11.5 } } },
          tooltip: {
            callbacks: {
              label: (ctx) => {
                const it = ctx.raw.meta;
                return [
                  `${it.name} (${it.quad})`,
                  `Units: ${fmtInt(it.units)} | Price: ${fmtBRL(it.price, 2)} | Cost: ${fmtBRL(it.cost, 2)}`,
                  `CMV: ${fmtPct(it.cmvPct)} | Unit Contrib: ${fmtBRL(it.uContrib, 2)} | Total: ${fmtBRL(it.contrib, 2)}`,
                  it.liftBRL > 0 ? `Suggested Price: ${fmtBRL(it.newPrice, 2)} (+${fmtBRL(it.liftBRL, 2)})` : "CMV on target",
                ];
              },
            },
          },
        },
        scales: {
          x: {
            beginAtZero: true,
            suggestedMax: Math.ceil(maxUnits * 1.15),
            title: { display: true, text: `Units Sold (70% Popularity Benchmark = ${popBench.toFixed(0)} units)`, font: { size: 11.5, weight: "600" } },
            grid: { color: COLORS.grid },
          },
          y: {
            beginAtZero: true,
            suggestedMax: Math.ceil(maxMargin * 1.28),
            title: { display: true, text: `Unit Contribution Margin BRL (Weighted Avg = ${fmtBRL(marginBench, 2)})`, font: { size: 11.5, weight: "600" } },
            grid: { color: COLORS.grid },
          },
        },
      },
      plugins: [benchmarkPlugin],
    });

    // High-CMV Repricing Audit Table (sorted by est profit uplift desc, then CMV desc)
    const auditList = enriched
      .filter((x) => x.cmvPct > 35.0)
      .sort((a, b) => b.uplift - a.uplift || b.cmvPct - a.cmvPct);

    const tbody = document.getElementById("tbody-menu-audit");
    if (auditList.length === 0) {
      tbody.innerHTML = `<tr><td colspan="9" style="text-align:center;color:var(--text-muted);padding:18px;">No SKUs exceed the 35% CMV alert threshold in this filtered slice.</td></tr>`;
    } else {
      tbody.innerHTML = auditList
        .map((it) => {
          const qCls = it.quad.toLowerCase();
          const cCls = it.cmvPct > 45 ? "crit" : "warn";
          return `<tr>
            <td><strong>${it.name}</strong><br><span style="font-size:11px;color:var(--text-muted)">${it.sku} • ${it.cat} (${it.src})</span></td>
            <td><span class="badge ${qCls}">${it.quad}</span></td>
            <td class="num">${fmtInt(it.units)}</td>
            <td class="num">${fmtBRL(it.price, 2)}</td>
            <td class="num">${fmtBRL(it.cost, 2)}</td>
            <td class="num"><span class="badge ${cCls}">${fmtPct(it.cmvPct)}</span></td>
            <td class="num">${fmtBRL(it.newPrice, 2)}</td>
            <td class="num">+${fmtBRL(it.liftBRL, 2)}</td>
            <td class="num" style="color:${it.uplift >= 0 ? "var(--teal)" : "var(--coral)"};font-weight:700">${it.uplift >= 0 ? "+" : "-"}${fmtBRL(Math.abs(it.uplift), 2)}</td>
          </tr>`;
        })
        .join("");
    }
  }

  /* ---------------- TAB 3: MDR, AR AGING & OPERATING HOURS ---------------- */
  function renderTabOps(rows) {
    // Payment Method summary (filtered by Month & Menu Group, ignores pm filter so comparison stays visible)
    const mFilter = state.month === "ALL" ? null : Number(state.month);
    const grpFilter = state.menuGroup === "ALL" ? null : state.menuGroup;
    const pmStats = D.paymentMethods.map((p) => ({ ...p, net: 0, mdrPaid: 0, mdrOnSvc: 0 }));
    let totNet = 0, totMdr = 0, totMdrSvc = 0;

    for (const r of D.cube) {
      if (mFilter !== null && r[0] !== mFilter) continue;
      if (grpFilter !== null && D.menu[r[2]].grp !== grpFilter) continue;
      const ps = pmStats[r[3]];
      ps.net += r[7];
      ps.mdrPaid += r[9];
      if (ps.isCash === 1) {
        const tipMdr = r[8] * ps.mdr;
        ps.mdrOnSvc += tipMdr;
        totMdrSvc += tipMdr;
      }
      totNet += r[7];
      totMdr += r[9];
    }

    const orderNames = ["Pix", "Credit Card", "Debit Card", "Meal Voucher (VR/VA)", "Cash", "STAFF PAYROLL", "ON HOLD"];
    pmStats.sort((a, b) => orderNames.indexOf(a.name) - orderNames.indexOf(b.name));

    destroyChart("mdr");
    charts.mdr = new Chart(document.getElementById("chart-mdr"), {
      type: "bar",
      data: {
        labels: pmStats.map((p) => `${p.name}\n(${(p.mdr * 100).toFixed(1)}%)`),
        datasets: [
          {
            label: "Share of Net Sales (%)",
            data: pmStats.map((p) => (totNet > 0 ? Number(((p.net / totNet) * 100).toFixed(1)) : 0)),
            backgroundColor: COLORS.navy,
            borderRadius: 4,
          },
          {
            label: "Share of Total MDR Fees (%)",
            data: pmStats.map((p) => (totMdr > 0 ? Number(((p.mdrPaid / totMdr) * 100).toFixed(1)) : 0)),
            backgroundColor: COLORS.coral,
            borderRadius: 4,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: "top", align: "start", labels: { boxWidth: 12, font: { size: 11.5 } } },
          tooltip: {
            callbacks: {
              label: (ctx) => {
                const ps = pmStats[ctx.dataIndex];
                if (ctx.datasetIndex === 0) return `Sales Share: ${ctx.parsed.y}% (${fmtBRL(ps.net, 2)})`;
                return `MDR Fee Share: ${ctx.parsed.y}% (${fmtBRL(ps.mdrPaid, 2)})`;
              },
            },
          },
        },
        scales: {
          y: { beginAtZero: true, max: 55, grid: { color: COLORS.grid }, ticks: { callback: (v) => v + "%" } },
          x: { grid: { display: false }, ticks: { font: { size: 10.5 } } },
        },
      },
    });

    // Pix Shift Simulator
    const creditMdr = pmStats.find((p) => p.name === "Credit Card")?.mdrPaid || 0;
    const vrMdr = pmStats.find((p) => p.name === "Meal Voucher (VR/VA)")?.mdrPaid || 0;
    const shiftFrac = state.pixShiftPct / 100;
    const annualMult = state.month === "ALL" ? 2.0 : 12.0;
    const periodSave = (creditMdr + vrMdr) * shiftFrac;

    document.getElementById("sim-pix-val").textContent = `${state.pixShiftPct}%`;
    document.getElementById("sim-pix-period").textContent = "+" + fmtBRL(periodSave, 2);
    document.getElementById("sim-pix-annual").textContent = "+" + fmtBRL(periodSave * annualMult, 2);
    document.getElementById("sim-tip-mdr").textContent = fmtBRL(totMdrSvc, 2);

    // Operating-Hour Productivity (Tue-Sun)
    const openDays = getOpenDaysByDow();
    const dows = [2, 3, 4, 5, 6, 7];
    const dowRevHr = [];
    const dowConHr = [];
    const dowLabels = [];
    for (const dow of dows) {
      let dNet = 0, dCon = 0;
      for (const r of rows) {
        if (r[1] === dow) {
          dNet += r[7];
          dCon += r[13];
        }
      }
      const hrs = (openDays[dow] || 1) * D.meta.openHoursByDow[String(dow)];
      dowRevHr.push(Number((dNet / hrs).toFixed(2)));
      dowConHr.push(Number((dCon / hrs).toFixed(2)));
      dowLabels.push(`${D.meta.dayNames[String(dow)]} (${D.meta.openHoursByDow[String(dow)]}h)`);
    }

    destroyChart("weekday");
    charts.weekday = new Chart(document.getElementById("chart-weekday"), {
      type: "bar",
      data: {
        labels: dowLabels,
        datasets: [
          { label: "Net Sales / Open Hour (R$)", data: dowRevHr, backgroundColor: COLORS.navy, borderRadius: 4 },
          { label: "Operating Contrib. / Open Hour (R$)", data: dowConHr, backgroundColor: COLORS.teal, borderRadius: 4 },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: "top", align: "start", labels: { boxWidth: 12, font: { size: 11.5 } } },
          tooltip: { callbacks: { label: (ctx) => `${ctx.dataset.label}: ${fmtBRL(ctx.parsed.y, 2)}/h` } },
        },
        scales: {
          y: { beginAtZero: true, grid: { color: COLORS.grid }, ticks: { callback: (v) => "R$ " + v } },
          x: { grid: { display: false }, ticks: { font: { size: 11 } } },
        },
      },
    });

    // AR Aging Table (static Nov 30 snapshot from SQL 04 Part B)
    const arBody = document.getElementById("tbody-ar");
    let arTot = 0;
    arBody.innerHTML =
      D.arAging
        .map((a) => {
          arTot += a.total_unpaid_brl;
          const badge = a.max_days_past_due > 30 ? "crit" : a.max_days_past_due > 15 ? "warn" : "ok";
          return `<tr>
            <td><strong>${a.account_holder}</strong></td>
            <td class="num">${a.unpaid_orders}</td>
            <td class="num">${a.oldest_unpaid_date}</td>
            <td class="num"><span class="badge ${badge}">${a.max_days_past_due}d</span></td>
            <td class="num">${fmtBRL(a.bucket_0_15d_brl, 2)}</td>
            <td class="num">${fmtBRL(a.bucket_16_30d_brl, 2)}</td>
            <td class="num">${fmtBRL(a.bucket_31plus_d_brl, 2)}</td>
            <td class="num"><strong>${fmtBRL(a.total_unpaid_brl, 2)}</strong></td>
          </tr>`;
        })
        .join("") +
      `<tr class="total-row">
        <td>TOTAL UNPAID RECEIVABLES (AS OF 2026-11-30)</td>
        <td class="num">${D.arAging.reduce((s, a) => s + a.unpaid_orders, 0)}</td>
        <td class="num">—</td><td class="num">—</td>
        <td class="num">${fmtBRL(D.arAging.reduce((s, a) => s + a.bucket_0_15d_brl, 0), 2)}</td>
        <td class="num">${fmtBRL(D.arAging.reduce((s, a) => s + a.bucket_16_30d_brl, 0), 2)}</td>
        <td class="num">${fmtBRL(D.arAging.reduce((s, a) => s + a.bucket_31plus_d_brl, 0), 2)}</td>
        <td class="num">${fmtBRL(arTot, 2)}</td>
      </tr>`;

    // Basket Pairs Table (SQL 05 Part B)
    document.getElementById("tbody-basket").innerHTML = D.basketPairs
      .map(
        (b, idx) => `<tr>
          <td class="num">${idx + 1}</td>
          <td><strong>${b.item_a}</strong></td>
          <td>${b.item_b}</td>
          <td class="num">${b.co_occurrence_orders}</td>
          <td class="num" style="color:var(--teal);font-weight:700">${fmtBRL(b.combined_unit_margin_brl, 2)}</td>
        </tr>`
      )
      .join("");
  }

  function renderAll() {
    const rows = filterCube();
    const totals = renderKPIs(rows);
    if (state.tab === "pnl") renderTabPnL(rows, totals);
    else if (state.tab === "menu") renderTabMenu(rows);
    else if (state.tab === "ops") renderTabOps(rows);
  }

  function initControls() {
    // Populate Month slicer
    const selM = document.getElementById("filter-month");
    D.monthLabels.forEach((lbl, idx) => {
      const opt = document.createElement("option");
      opt.value = String(idx);
      opt.textContent = lbl;
      selM.appendChild(opt);
    });

    // Populate Payment Method slicer
    const selP = document.getElementById("filter-pm");
    D.paymentMethods.forEach((p, idx) => {
      const opt = document.createElement("option");
      opt.value = String(idx);
      opt.textContent = p.name;
      selP.appendChild(opt);
    });

    selM.addEventListener("change", (e) => { state.month = e.target.value; renderAll(); });
    document.getElementById("filter-group").addEventListener("change", (e) => { state.menuGroup = e.target.value; renderAll(); });
    selP.addEventListener("change", (e) => { state.pm = e.target.value; renderAll(); });

    document.getElementById("btn-reset").addEventListener("click", () => {
      state.month = "ALL";
      state.menuGroup = "ALL";
      state.pm = "ALL";
      selM.value = "ALL";
      document.getElementById("filter-group").value = "ALL";
      selP.value = "ALL";
      renderAll();
    });

    // Tabs
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.tab = btn.dataset.tab;
        document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b === btn));
        document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === "panel-" + state.tab));
        renderAll();
      });
    });

    // Matrix Group Toggle
    document.querySelectorAll(".matrix-grp-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.matrixGroup = btn.dataset.group;
        renderAll();
      });
    });

    // Simulators
    document.getElementById("slider-lift").addEventListener("input", (e) => {
      state.maxLiftPct = Number(e.target.value);
      renderTabMenu(filterCube());
    });
    document.getElementById("slider-elast").addEventListener("input", (e) => {
      state.elasticityPct = Number(e.target.value);
      renderTabMenu(filterCube());
    });
    document.getElementById("slider-pix").addEventListener("input", (e) => {
      state.pixShiftPct = Number(e.target.value);
      renderTabOps(filterCube());
    });
  }

  initControls();
  renderAll();
})();
