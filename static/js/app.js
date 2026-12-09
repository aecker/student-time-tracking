// Time tables (enter hours, weekly templates): live totals, adding/removing
// rows, normalising typed times, and matching a template to the contract's
// weekly average. The server re-validates everything on save.
(function () {
  "use strict";

  // ------------------------------------------------------------ time helpers

  function pad(n) { return String(n).padStart(2, "0"); }

  // "9" -> 09:00, "930" -> 09:30, "0930" -> 09:30, "9.30"/"9,30" -> 09:30
  function normalizeTime(value) {
    const v = (value || "").trim().replace(/[.,h]/, ":");
    let m = v.match(/^(\d{1,2}):(\d{2})$/);
    let h, min;
    if (m) { h = +m[1]; min = +m[2]; }
    else if ((m = v.match(/^(\d{1,2})$/))) { h = +m[1]; min = 0; }
    else if ((m = v.match(/^(\d{1,2})(\d{2})$/))) { h = +m[1]; min = +m[2]; }
    else return value;
    if (h > 23 || min > 59) return value;
    return pad(h) + ":" + pad(min);
  }

  function toMin(value) {
    const m = normalizeTime(value).match(/^(\d{2}):(\d{2})$/);
    return m ? +m[1] * 60 + +m[2] : null;
  }

  function hhmm(min) { return pad(Math.floor(min / 60)) + ":" + pad(min % 60); }

  function fmt(min) {
    const sign = min < 0 ? "−" : "";
    min = Math.abs(Math.round(min));
    return sign + Math.floor(min / 60) + ":" + pad(min % 60);
  }

  // ------------------------------------------------------------ rows

  function input(row, name) { return row.querySelector('input[name$="-' + name + '"]'); }

  function field(row, name) {
    const el = input(row, name);
    return el ? toMin(el.value) : null;
  }

  function isDeleted(row) {
    const box = row.querySelector('input[name$="-DELETE"]');
    return box ? box.checked : false;
  }

  // The block of a row as minutes, or null if start/end are missing.
  function readBlock(row) {
    const s = field(row, "start"), e = field(row, "end");
    if (s === null || e === null) return null;
    const ps = field(row, "pause_start"), pe = field(row, "pause_end");
    return { s: s, e: e, ps: ps !== null && pe !== null ? ps : null, pe: ps !== null && pe !== null ? pe : null };
  }

  function pauseOf(b) { return b.ps !== null && b.pe > b.ps ? b.pe - b.ps : 0; }
  function netOf(b) { return b.e > b.s ? Math.max(0, b.e - b.s - pauseOf(b)) : 0; }

  function setBlock(row, b) {
    input(row, "start").value = hhmm(b.s);
    input(row, "end").value = hhmm(b.e);
    input(row, "pause_start").value = b.ps !== null ? hhmm(b.ps) : "";
    input(row, "pause_end").value = b.pe !== null ? hhmm(b.pe) : "";
  }

  const ROWS = "tr[data-row], tr[data-fixed-minutes]";

  function activeRows(group) {
    return Array.from(group.querySelectorAll("tr[data-row]")).filter(function (r) { return !isDeleted(r); });
  }

  // ------------------------------------------------------------ totals

  function recalc() {
    document.querySelectorAll("[data-week]").forEach(function (container) {
      let week = 0;
      container.querySelectorAll("[data-day]").forEach(function (day) {
        let total = 0;
        day.querySelectorAll("tr[data-row]").forEach(function (row) {
          const b = readBlock(row);
          const deleted = isDeleted(row);
          const pauseCell = row.querySelector(".js-pause");
          const durCell = row.querySelector(".js-duration");
          if (pauseCell) pauseCell.textContent = b && pauseOf(b) ? fmt(pauseOf(b)) : "";
          if (durCell) durCell.textContent = b && b.e > b.s ? fmt(netOf(b)) : "";
          row.classList.toggle("row-deleted", deleted);
          if (b && !deleted) total += netOf(b);
        });
        day.querySelectorAll("tr[data-fixed-minutes]").forEach(function (row) {
          total += Number(row.dataset.fixedMinutes);
        });
        // The day's total goes under the day label of its first row, if it has several rows.
        const rows = day.querySelectorAll(ROWS);
        day.querySelectorAll(".js-day-total").forEach(function (el) { el.textContent = ""; });
        if (rows.length > 1 && total > 0) {
          const out = rows[0].querySelector(".js-day-total");
          if (out) out.textContent = "Σ " + fmt(total);
        }
        week += total;
      });
      const weekOut = container.querySelector(".js-week-total");
      if (weekOut) weekOut.textContent = fmt(week);

      const target = container.dataset.targetMinutes;
      const diffOut = container.querySelector(".js-week-diff");
      if (diffOut && target !== undefined) {
        const d = week - Number(target);
        diffOut.textContent = d === 0 ? "✓" : "Δ " + (d > 0 ? "+" : "") + fmt(d);
        diffOut.className = "js-week-diff " + (d === 0 ? "text-success" : "text-body-secondary");
      }
      const hint = container.querySelector(".js-empty-hint");
      if (hint) hint.hidden = !!container.querySelector("tbody[data-day] " + ROWS.split(", ").join(", tbody[data-day] "));
    });
  }

  // ------------------------------------------------------------ adding rows

  // Insert a row built from a <template> into a day group (before its error row).
  function insertFromTemplate(templateId, group) {
    const container = group.closest("[data-prefix]");
    const prefix = container.dataset.prefix;
    const totalInput = container.querySelector('input[name="' + prefix + '-TOTAL_FORMS"]');
    const index = totalInput.value;
    const holder = document.createElement("tbody");
    holder.innerHTML = document.getElementById(templateId).innerHTML.replaceAll("__prefix__", index);
    const row = holder.querySelector("tr[data-row]");
    group.insertBefore(row, group.querySelector("tr.day-error"));
    totalInput.value = Number(index) + 1;
    return row;
  }

  // Weekly template: a day group has its own <template>.
  function addRow(group) { return insertFromTemplate(group.dataset.template, group); }

  // Weekly template: every weekday shows at least one (empty) row.
  function ensureRows() {
    document.querySelectorAll("tbody[data-template]").forEach(function (group) {
      if (!group.querySelector(ROWS)) addRow(group);
    });
  }

  function groupFor(container, iso) {
    return container.querySelector('tbody[data-day="' + iso + '"]');
  }

  // Enter hours: show only contracts that are active on the chosen day.
  function filterContracts(row) {
    const daySelect = row.querySelector(".js-day-select");
    const contractSelect = row.querySelector(".js-contract-select");
    if (!daySelect || !contractSelect) return;
    let firstEnabled = null;
    Array.from(contractSelect.options).forEach(function (opt) {
      const ok = opt.dataset.days.split(" ").indexOf(daySelect.value) >= 0;
      opt.disabled = !ok;
      opt.hidden = !ok;
      if (ok && !firstEnabled) firstEnabled = opt;
    });
    if (contractSelect.selectedOptions[0] && contractSelect.selectedOptions[0].disabled && firstEnabled) {
      contractSelect.value = firstEnabled.value;
    }
  }

  // Enter hours: one "add row" button; the new row gets a day dropdown.
  function addEntry(button) {
    const form = button.closest("form");
    const template = document.getElementById(button.dataset.template);
    const options = Array.from(template.content.querySelector(".js-day-select").options).map(function (o) { return o.value; });
    const withRows = options.filter(function (iso) {
      const g = groupFor(form, iso);
      return g && g.querySelector(ROWS);
    });
    const lastWithRows = withRows.length ? withRows[withRows.length - 1] : null;
    let day = options.find(function (iso) { return lastWithRows === null || iso > lastWithRows; });
    if (!day) day = options.find(function (iso) { return withRows.indexOf(iso) < 0; }) || options[options.length - 1];

    const row = insertFromTemplate(button.dataset.template, groupFor(form, day));
    row.querySelector(".js-day-select").value = day;
    filterContracts(row);
    input(row, "start").focus();
  }

  // ------------------------------------------------------------ rules (mirror of timesheets/rules.py)

  function dayValid(blocks) {
    for (const b of blocks) {
      if (b.s < 480 || b.e > 1200 || b.e <= b.s) return false;
      if (b.ps !== null && !(b.s < b.ps && b.ps < b.pe && b.pe < b.e)) return false;
    }
    const sorted = blocks.slice().sort(function (a, b) { return a.s - b.s; });
    for (let i = 1; i < sorted.length; i++) if (sorted[i].s < sorted[i - 1].e) return false;
    const intervals = [];
    blocks.forEach(function (b) {
      if (b.ps !== null) { intervals.push([b.s, b.ps], [b.pe, b.e]); } else { intervals.push([b.s, b.e]); }
    });
    intervals.sort(function (a, b) { return a[0] - b[0]; });
    let worked = 0, brk = 0, stretch = 0, longest = 0;
    intervals.forEach(function (iv, i) {
      if (i > 0) {
        const gap = iv[0] - intervals[i - 1][1];
        if (gap >= 15) { brk += gap; stretch = 0; }
      }
      worked += iv[1] - iv[0];
      stretch += iv[1] - iv[0];
      longest = Math.max(longest, stretch);
    });
    if (worked > 600 || longest > 360) return false;
    if (worked > 540 && brk < 45) return false;
    if (worked > 360 && brk < 30) return false;
    return true;
  }

  // Same block with a different net duration: moves the end (dropping the
  // pause if the new end would fall before it).
  function withNet(b, net) {
    if (b.ps !== null && net > b.ps - b.s) return { s: b.s, ps: b.ps, pe: b.pe, e: b.pe + net - (b.ps - b.s) };
    return { s: b.s, ps: null, pe: null, e: b.s + net };
  }

  function clearRow(row) {
    const box = row.querySelector('input[name$="-DELETE"]');
    if (box) { box.checked = true; return; }
    ["start", "pause_start", "pause_end", "end"].forEach(function (n) { input(row, n).value = ""; });
  }

  // ------------------------------------------------------------ match weekly average

  // Blocks of the user's other contracts (overlapping in time) on the same weekday.
  function foreignBlocks(section, weekday) {
    const out = [];
    document.querySelectorAll("[data-target-minutes]").forEach(function (other) {
      if (other === section) return;
      if (other.dataset.start > section.dataset.end || other.dataset.end < section.dataset.start) return;
      const g = other.querySelector('tbody[data-day="' + weekday + '"]');
      if (!g) return;
      activeRows(g).forEach(function (r) {
        const b = readBlock(r);
        if (b && b.e > b.s) out.push(b);
      });
    });
    return out;
  }

  function matchAverage(section) {
    const groups = Array.from(section.querySelectorAll("tbody[data-day]"));
    const filled = [];
    groups.forEach(function (g) {
      activeRows(g).forEach(function (r) {
        const b = readBlock(r);
        if (b && b.e > b.s) filled.push({ g: g, r: r, b: b });
      });
    });
    const current = filled.reduce(function (sum, x) { return sum + netOf(x.b); }, 0);
    let diff = Number(section.dataset.targetMinutes) - current;
    if (diff === 0) return;

    if (diff < 0) {
      // Shorten from the last block backwards; remove blocks that would vanish.
      let reduce = -diff;
      for (let i = filled.length - 1; i >= 0 && reduce > 0; i--) {
        const x = filled[i];
        const net = netOf(x.b);
        if (reduce >= net) { clearRow(x.r); reduce -= net; }
        else { setBlock(x.r, withNet(x.b, net - reduce)); reduce = 0; }
      }
    } else {
      const last = filled[filled.length - 1];
      if (last) {
        // Extend the last block as far as the rules allow (with the other contracts' blocks that day).
        const others = activeRows(last.g).filter(function (r) { return r !== last.r; })
          .map(readBlock).filter(function (b) { return b; })
          .concat(foreignBlocks(section, last.g.dataset.day));
        const net = netOf(last.b);
        for (let n = net + diff; n > net; n -= 5) {
          const nb = withNet(last.b, n);
          if (dayValid(others.concat([nb]))) { setBlock(last.r, nb); diff -= n - net; break; }
        }
      }
      // Rest: new blocks on the following weekdays that have no blocks of this
      // contract yet, starting at the same time as the last block (or, if the
      // other contracts' blocks are in the way, right after a break).
      const preferred = last ? last.b.s : 9 * 60;
      for (let gi = last ? groups.indexOf(last.g) + 1 : 0; diff > 0 && gi < groups.length; gi++) {
        const g = groups[gi];
        const rows = activeRows(g);
        if (rows.some(function (r) { return readBlock(r); })) continue;
        const foreign = foreignBlocks(section, g.dataset.day);
        const starts = [preferred, 480];
        foreign.forEach(function (b) { starts.push(b.e + 30, b.e + 45); });
        let best = null;
        starts.forEach(function (s) {
          for (let n = Math.min(diff, 600); n >= 5; n -= 5) {
            const nb = { s: s, e: s + n, ps: null, pe: null };
            if (dayValid(foreign.concat([nb]))) {
              if (!best || n > best.e - best.s) best = nb;
              break;
            }
          }
        });
        if (best) {
          setBlock(rows[0] || addRow(g), best);
          diff -= best.e - best.s;
        }
      }
      if (diff > 0) {
        const button = section.querySelector(".js-match-average");
        window.alert(button.dataset.msgNoRoom + " (" + fmt(diff) + ")");
      }
    }
    dirty = true;
    recalc();
  }

  // ------------------------------------------------------------ events

  let dirty = false;

  document.addEventListener("click", function (event) {
    const add = event.target.closest(".js-add-row");
    if (add) {
      const row = addRow(add.closest("tbody"));
      input(row, "start").focus();
      dirty = true;
      recalc();
      return;
    }
    const addEntryButton = event.target.closest(".js-add-entry");
    if (addEntryButton) {
      addEntry(addEntryButton);
      dirty = true;
      recalc();
      return;
    }
    const match = event.target.closest(".js-match-average");
    if (match) {
      matchAverage(match.closest("[data-week]"));
      return;
    }
    const remove = event.target.closest(".js-remove-row");
    if (remove) {
      const row = remove.closest("tr");
      const next = row.nextElementSibling;
      if (next && next.classList.contains("row-error")) next.remove();
      row.remove();
      ensureRows();
      recalc();
    }
  });

  document.addEventListener("change", function (event) {
    const daySelect = event.target.closest(".js-day-select");
    if (daySelect) {
      const row = daySelect.closest("tr");
      const group = groupFor(daySelect.closest("form"), daySelect.value);
      group.insertBefore(row, group.querySelector("tr.day-error"));
      filterContracts(row);
    }
    recalc();
  });

  document.addEventListener("focusout", function (event) {
    if (event.target.classList && event.target.classList.contains("time-input")) {
      event.target.value = normalizeTime(event.target.value);
      recalc();
    }
  });

  document.addEventListener("input", function (event) {
    if (event.target.closest("form.js-track")) dirty = true;
    recalc();
  });
  // Saving the tracked form clears the unsaved-changes flag; other forms (e.g.
  // "fill from template") leave it, so the browser still warns about losing edits.
  document.addEventListener("submit", function (event) {
    if (event.target.classList.contains("js-track")) dirty = false;
  });
  window.addEventListener("beforeunload", function (event) {
    if (dirty) { event.preventDefault(); event.returnValue = ""; }
  });
  document.addEventListener("DOMContentLoaded", function () {
    ensureRows();
    document.querySelectorAll("tr[data-row]").forEach(filterContracts);
    recalc();
  });
})();
