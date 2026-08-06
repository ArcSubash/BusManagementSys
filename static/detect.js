console.log("detect.js loaded! v3");

document.addEventListener("DOMContentLoaded", () => {
    console.log("DOM loaded. Finding elements...");
    const startButton = document.getElementById("startCamera");
    const stopButton = document.getElementById("stopCamera");
    const resultContainer = document.getElementById("detectionResult");
    let detectionInterval = null;
    let isDetecting = false;

    console.log("Start button:", startButton);
    console.log("Stop button:", stopButton);
    
    function startCamera() {
        console.log("startCamera clicked!");
        stopButton.disabled = false;
        startButton.disabled = true;
        resultContainer.innerHTML = `<p class="text-muted">Backend detection active. Auto-detecting every 3 seconds...</p>`;
        
        // Start auto-detection loop
        detectionInterval = setInterval(captureAndDetect, 3000);
        console.log("Detection interval started");
    }

    function stopCamera() {
        if (detectionInterval) {
            clearInterval(detectionInterval);
            detectionInterval = null;
        }
        stopButton.disabled = true;
        startButton.disabled = false;
        resultContainer.innerHTML = `<p class="text-muted">Detection stopped.</p>`;
    }

    async function captureAndDetect() {
        if (isDetecting) return;
        isDetecting = true;
        resultContainer.innerHTML = `<p class="text-info">Scanning for plates...</p>`;

        try {
            console.log("Fetching /api/detect_backend");
            const response = await fetch("/api/detect_backend", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ camera_location: "Backend Camera" }),
            });
            const data = await response.json();

            if (!response.ok) {
                if (response.status === 404) {
                    resultContainer.innerHTML = `<p class="text-muted">No plate detected in current frame.</p>`;
                } else {
                    resultContainer.innerHTML = `<p class="text-danger">Detection failed: ${data.error || response.statusText}</p>`;
                }
                isDetecting = false;
                return;
            }

            const busData = data.bus;
            const status = data.status;
            const confidence = data.confidence.toFixed(2);
            const movement = data.movement_type || "Unknown";

            let html = `<p><strong>Status:</strong> ${status}</p><p><strong>Movement:</strong> ${movement}</p><p><strong>Detected Text:</strong> ${data.detected_text}</p><p><strong>Confidence:</strong> ${confidence}</p>`;
            if (busData) {
                html += `<hr /><p><strong>Bus Number:</strong> ${busData.bus_number}</p><p><strong>Bus Name:</strong> ${busData.bus_name}</p><p><strong>Route:</strong> ${busData.route}</p><p><strong>Driver:</strong> ${busData.driver_name}</p><p><strong>Status:</strong> ${busData.current_status}</p>`;
            } else {
                html += `<p class="text-warning">No matching bus found in the database.</p>`;
            }
            resultContainer.innerHTML = html;
        } catch (error) {
            resultContainer.innerHTML = `<p class="text-danger">Detection error: ${error.message}</p>`;
        }
        
        isDetecting = false;
    }

    if (startButton) {
        startButton.addEventListener("click", startCamera);
        console.log("Attached click listener to startButton");
    }
    if (stopButton) {
        stopButton.addEventListener("click", stopCamera);
    }
    
    // Add onclick directly to the element as a fallback just in case
    startButton.onclick = startCamera;
});
