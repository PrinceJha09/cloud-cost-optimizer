// Makes the dashboard interactive. html_report.py copies this into the page and
// puts the numbers it needs in data-... attributes.

const find = (selector) => document.querySelector(selector);
const findAll = (selector) => [...document.querySelectorAll(selector)];

// ---- Donut chart: hover shows one service, click filters the recommendations ----

const parts = findAll(".slice, .legend"); // Both carry the same data attributes.
const total = {
  name: "Total",
  cost: find("#center-cost").textContent,
  share: "per month",
};
let selected = null; // Color number of the clicked service.

function highlight(part) {
  const data = part ? part.dataset : total;
  find("#center-name").textContent = data.name;
  find("#center-cost").textContent = data.cost;
  find("#center-share").textContent = data.share;
  for (const other of parts) {
    const isSame = part && other.dataset.color === part.dataset.color;
    other.classList.toggle("active", Boolean(isSame));
    other.classList.toggle("faded", Boolean(part) && !isSame);
  }
}

function showSelected() {
  highlight(parts.find((part) => part.dataset.color === selected));
}

function select(color) {
  selected = color === selected ? null : color; // A second click clears the filter.
  let visible = 0;
  for (const card of findAll("article")) {
    card.hidden = selected !== null && card.dataset.color !== selected;
    if (!card.hidden) visible += 1;
  }
  for (const button of findAll(".legend")) {
    button.setAttribute("aria-pressed", button.dataset.color === selected);
  }
  showSelected();
  find("#filter").hidden = selected === null;
  if (selected !== null) {
    find("#filter-text").textContent = `${visible} for ${find(".legend.active").dataset.name}`;
  }
}

for (const part of parts) {
  part.addEventListener("mouseenter", () => highlight(part));
  part.addEventListener("mouseleave", showSelected);
  part.addEventListener("focus", () => highlight(part));
  part.addEventListener("blur", showSelected);
  part.addEventListener("click", () => select(part.dataset.color));
}
find("#show-all").addEventListener("click", () => select(null));

// ---- Savings: ticking a box recalculates the cost after savings ----

const boxes = findAll(".saving input");

function rupees(amount) {
  const digits = Number.isInteger(amount) ? 0 : 2;
  return "₹" + amount.toLocaleString("en-US", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

function updateCost() {
  // Add up the savings per service, at most the full cost of that service.
  const savings = new Map();
  for (const box of boxes) {
    box.closest(".saving").classList.toggle("off", !box.checked);
    if (!box.checked) continue;
    const { service, cost, saving } = box.dataset;
    const sum = (savings.get(service) || 0) + Number(saving);
    savings.set(service, Math.min(sum, Number(cost)));
  }
  const saved = [...savings.values()].reduce((sum, amount) => sum + amount, 0);

  const now = Number(find("#budget").dataset.total);
  const budget = Number(find("#budget").dataset.budget);
  const round = (amount) => Math.round(amount * 100) / 100;
  const after = round(now - saved);
  const difference = round(Math.abs(budget - after));
  const count = boxes.filter((box) => box.checked).length;

  find("#after-cost").textContent = rupees(after);
  find("#after-difference").textContent =
    `${rupees(difference)} ${after <= budget ? "below" : "above"} the budget`;
  find("#after-count").textContent = `with ${count} of ${boxes.length} savings applied`;
  find("#after-row .bar").style.width = `${(after / Math.max(now, budget)) * 100}%`;
  find("#after-row .value").textContent = rupees(after);
}

for (const box of boxes) {
  box.addEventListener("change", updateCost);
}
for (const button of findAll("[data-select]")) {
  button.addEventListener("click", () => {
    const choice = button.dataset.select;
    for (const box of boxes) {
      box.checked = choice === "all" || (choice === "low" && box.dataset.risk === "low");
    }
    updateCost();
  });
}

// A link to a recommendation must also work while that recommendation is filtered out.
for (const link of findAll(".saving a")) {
  link.addEventListener("click", () => {
    if (find(link.getAttribute("href")).hidden) select(null);
  });
}
