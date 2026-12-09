// Live calculation of pause and net durations, and adding/removing rows in
// formset tables (week view and weekly template). The server re-validates
// everything on save.
(function () {
  "use strict";

  function toMin(value) {
    if (!value) return null;
    const [h, m] = value.split(":").map(Number);
    return Number.isNaN(h) || Number.isNaN(m) ? null : h * 60 + m;
  }

  function fmt(min) {
    const sign = min < 0 ? "−" : "";
    min = Math.abs(Math.round(min));
    return sign + Math.floor(min / 60) + ":" + String(min % 60).padStart(2, "0");
  }

  function field(row, name) {
    const el = row.querySelector('input[name$="-' + name + '"]');
    return el ? toMin(el.value) : null;
  }

  function rowMinutes(row) {
    const s = field(row, "start"), e = field(row, "end");
    const ps = field(row, "pause_start"), pe = field(row, "pause_end");
    const pause = ps !== null && pe !== null && pe > ps ? pe - ps : 0;
    const dur = s !== null && e !== null && e > s ? Math.max(0, e - s - pause) : null;
    return { pause, dur };
  }

  function isDeleted(row) {
    const box = row.querySelector('input[name$="-DELETE"]');
    return box ? box.checked : false;
  }

  function recalc() {
    let week = 0;
    document.querySelectorAll("[data-day]").forEach(function (day) {
      let total = 0;
      day.querySelectorAll("tr[data-row]").forEach(function (row) {
        const { pause, dur } = rowMinutes(row);
        const deleted = isDeleted(row);
        const pauseCell = row.querySelector(".js-pause");
        const durCell = row.querySelector(".js-duration");
        if (pauseCell) pauseCell.textContent = pause ? fmt(pause) : "";
        if (durCell) durCell.textContent = dur !== null ? fmt(dur) : "";
        row.classList.toggle("row-deleted", deleted);
        if (dur !== null && !deleted) total += dur;
      });
      day.querySelectorAll("tr[data-fixed-minutes]").forEach(function (row) {
        total += Number(row.dataset.fixedMinutes);
      });
      const out = day.querySelector(".js-day-total");
      if (out) out.textContent = fmt(total);
      week += total;
    });
    const weekOut = document.querySelector(".js-week-total");
    if (weekOut) weekOut.textContent = fmt(week);
  }

  let dirty = false;

  document.addEventListener("click", function (event) {
    const add = event.target.closest(".js-add-row");
    if (add) {
      const form = add.closest("form");
      const prefix = form.dataset.prefix;
      const totalInput = form.querySelector('input[name="' + prefix + '-TOTAL_FORMS"]');
      const template = document.getElementById(add.dataset.template);
      const target = document.getElementById(add.dataset.target);
      const index = totalInput.value;
      target.insertAdjacentHTML("beforeend", template.innerHTML.replaceAll("__prefix__", index));
      totalInput.value = Number(index) + 1;
      const firstTime = target.lastElementChild.querySelector('input[type="time"]');
      if (firstTime) firstTime.focus();
      dirty = true;
      recalc();
      return;
    }
    const remove = event.target.closest(".js-remove-row");
    if (remove) {
      remove.closest("tr").remove();
      recalc();
    }
  });

  document.addEventListener("input", function (event) {
    if (event.target.closest("form.js-track")) dirty = true;
    recalc();
  });
  document.addEventListener("change", recalc);
  document.addEventListener("submit", function () { dirty = false; });
  window.addEventListener("beforeunload", function (event) {
    if (dirty) { event.preventDefault(); event.returnValue = ""; }
  });
  document.addEventListener("DOMContentLoaded", recalc);
})();
