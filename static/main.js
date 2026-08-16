const apiBase = "/api";

async function fetchBuses() {
  const response = await fetch(`${apiBase}/buses`);
  return response.ok ? response.json() : [];
}

async function fetchLogs() {
  const response = await fetch(`${apiBase}/logs`);
  return response.ok ? response.json() : [];
}

async function fetchReports(period = "daily") {
  const response = await fetch(`${apiBase}/reports?period=${period}`);
  return response.ok ? response.json() : { recognized_count: 0, unknown_count: 0, total_detections: 0 };
}

async function createBus(payload) {
  const response = await fetch(`${apiBase}/buses`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return response.ok;
}

async function deleteBus(busId) {
  const response = await fetch(`${apiBase}/buses/${busId}`, { method: "DELETE" });
  return response.ok;
}

async function renderDashboard() {
  const buses = await fetchBuses();
  const logs = await fetchLogs();
  const reports = await fetchReports();

  document.getElementById("total-buses").innerText = buses.length;
  document.getElementById("today-entries").innerText = logs.length;
  document.getElementById("detections-recognized").innerText = reports.recognized_count;
  document.getElementById("detections-unknown").innerText = reports.unknown_count;
  document.getElementById("report-total").innerText = reports.total_detections;
  document.getElementById("report-recognized").innerText = reports.recognized_count;
  document.getElementById("report-unknown").innerText = reports.unknown_count;

  function getBadgeClass(status) {
    status = (status || "").toLowerCase();
    if (status.includes("inside") || status === "entry" || status === "recognized") return "badge-success";
    if (status.includes("outside") || status === "exit") return "badge-warning";
    if (status === "unknown") return "badge-neutral";
    return "badge-info";
  }

  const busesBody = document.querySelector("#busesTable tbody");
  busesBody.innerHTML = "";
  buses.forEach((bus) => {
    const row = document.createElement("tr");
    row.innerHTML = `
      <td><strong>${bus.bus_number}</strong></td>
      <td>${bus.bus_name}</td>
      <td>${bus.route}</td>
      <td>${bus.driver_name}</td>
      <td><span class="badge-status ${getBadgeClass(bus.current_status)}">${bus.current_status}</span></td>
      <td>${bus.available_seats}/${bus.seat_capacity}</td>
      <td>
        <button class="btn btn-sm btn-outline-light btn-delete" data-id="${bus.id}">Delete</button>
      </td>
    `;
    busesBody.appendChild(row);
  });

  const logsBody = document.querySelector("#logsTable tbody");
  logsBody.innerHTML = "";
  logs.forEach((log) => {
    const row = document.createElement("tr");
    row.innerHTML = `
      <td>${log.date}</td>
      <td>${log.time}</td>
      <td><strong>${log.bus_number}</strong></td>
      <td><span class="badge-status ${getBadgeClass(log.movement_type)}">${log.movement_type || "Unknown"}</span></td>
      <td>${log.camera_location}</td>
      <td>${(log.detection_confidence * 100).toFixed(1)}%</td>
      <td><span class="badge-status ${getBadgeClass(log.entry_status)}">${log.entry_status}</span></td>
    `;
    logsBody.appendChild(row);
  });

  document.querySelectorAll(".btn-delete").forEach((button) => {
    button.addEventListener("click", async () => {
      const busId = button.dataset.id;
      if (confirm("Delete this bus?")) {
        await deleteBus(busId);
        await renderDashboard();
      }
    });
  });
}

async function showAddBusModal() {
  const busModal = new bootstrap.Modal(document.getElementById("busModal"));
  busModal.show();
}

async function saveBus() {
  const payload = {
    bus_number: document.getElementById("busNumber").value,
    bus_name: document.getElementById("busName").value,
    route: document.getElementById("route").value,
    driver_name: document.getElementById("driverName").value,
    driver_phone: document.getElementById("driverPhone").value,
    conductor_name: document.getElementById("conductorName").value,
    departure_time: document.getElementById("departureTime").value,
    arrival_time: document.getElementById("arrivalTime").value,
    current_status: document.getElementById("currentStatus").value,
    seat_capacity: parseInt(document.getElementById("seatCapacity").value, 10),
    available_seats: parseInt(document.getElementById("availableSeats").value, 10),
  };

  const success = await createBus(payload);
  if (success) {
    const modal = bootstrap.Modal.getInstance(document.getElementById("busModal"));
    modal.hide();
    await renderDashboard();
  } else {
    alert("Unable to create bus. Please check data and try again.");
  }
}

function initReportButtons() {
  const buttons = document.querySelectorAll(".report-btn");
  buttons.forEach((button) => {
    button.addEventListener("click", async () => {
      buttons.forEach((btn) => btn.classList.remove("active"));
      button.classList.add("active");
      const period = button.dataset.period;
      const reports = await fetchReports(period);
      document.getElementById("report-total").innerText = reports.total_detections;
      document.getElementById("report-recognized").innerText = reports.recognized_count;
      document.getElementById("report-unknown").innerText = reports.unknown_count;
    });
  });
}

async function logout() {
  await fetch("/auth/logout", { method: "POST" });
  window.location.href = "/login";
}

async function init() {
  if (document.getElementById("logoutBtn")) {
    document.getElementById("logoutBtn").addEventListener("click", logout);
  }
  if (document.getElementById("addBusBtn")) {
    document.getElementById("addBusBtn").addEventListener("click", showAddBusModal);
  }
  if (document.getElementById("saveBusBtn")) {
    document.getElementById("saveBusBtn").addEventListener("click", saveBus);
  }
  initReportButtons();
  await renderDashboard();
}

window.addEventListener("DOMContentLoaded", init);
