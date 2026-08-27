async function triggerCheck() {
  const button = document.getElementById("check-now");
  if (!button) return;

  button.disabled = true;
  const original = button.textContent;
  button.textContent = "Comprobando…";

  try {
    const res = await fetch("/api/check", { method: "POST" });
    if (res.status === 409) {
      button.textContent = "Ya en curso";
    } else if (!res.ok) {
      button.textContent = "Error";
    } else {
      button.textContent = "Lanzado";
      setTimeout(() => window.location.reload(), 4000);
      return;
    }
  } catch (err) {
    button.textContent = "Error de red";
  }

  setTimeout(() => {
    button.disabled = false;
    button.textContent = original;
  }, 2500);
}

window.initPriceChart = function initPriceChart() {
  const canvas = document.getElementById("price-chart");
  if (!canvas || typeof Chart === "undefined") return;

  const labels = window.PRICE_HISTORY || [];
  const values = window.PRICE_VALUES || [];
  const productName = window.PRODUCT_NAME || "Precio";
  if (!labels.length) return;

  new Chart(canvas, {
    type: "line",
    data: {
      labels,
      datasets: [
        {
          label: `${productName} (€)`,
          data: values,
          borderColor: "#0f5c4c",
          backgroundColor: "rgba(15, 92, 76, 0.12)",
          tension: 0.25,
          fill: true,
          pointRadius: 3,
        },
      ],
    },
    options: {
      responsive: true,
      plugins: {
        title: {
          display: true,
          text: productName,
          font: { size: 16, weight: "600" },
        },
        legend: { display: true },
      },
      scales: {
        y: {
          beginAtZero: false,
          ticks: {
            callback: (value) => `${value} €`,
          },
        },
      },
    },
  });
};

document.addEventListener("DOMContentLoaded", () => {
  const button = document.getElementById("check-now");
  if (button) {
    button.addEventListener("click", triggerCheck);
  }
});
