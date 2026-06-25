const API_URL = "http://127.0.0.1:8000";

function setLoading(isLoading) {
    const button = document.querySelector(".upload-box button");
    button.disabled = isLoading;
    button.textContent = isLoading ? "Analyzing..." : "Analyze Paper";
}

function showError(message) {
    window.alert(message);
}

function renderFindings(findings) {
    const list = document.getElementById("findings");
    if (!Array.isArray(findings) || findings.length === 0) {
        list.innerHTML = "<li>No findings were extracted.</li>";
        return;
    }
    list.innerHTML = findings.map(item => `<li>${item}</li>`).join("");
}

async function uploadFile() {
    const fileInput = document.getElementById("pdfFile");
    const file = fileInput.files[0];

    if (!file) {
        showError("Please select a PDF file to upload.");
        return;
    }

    if (file.type !== "application/pdf" && !file.name.toLowerCase().endsWith(".pdf")) {
        showError("Only PDF files are accepted.");
        return;
    }

    if (file.size > 20 * 1024 * 1024) {
        showError("File size must be smaller than 20 MB.");
        return;
    }

    const formData = new FormData();
    formData.append("file", file);

    document.getElementById("filename").innerText = file.name;
    document.getElementById("title").innerText = "Processing...";
    document.getElementById("pages").innerText = "Processing...";
    document.getElementById("keywords").innerText = "Extracting keywords...";
    document.getElementById("summary").innerText = "Generating summary...";
    renderFindings([]);
    setLoading(true);

    try {
        const response = await fetch(`${API_URL}/upload`, {
            method: "POST",
            body: formData,
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Upload failed. Please try again.");
        }

        document.getElementById("title").innerText = data.title || "Untitled Paper";
        document.getElementById("filename").innerText = data.file_name || file.name;
        document.getElementById("pages").innerText = data.page_count ?? "Unknown";
        document.getElementById("keywords").innerText = data.keywords.length
            ? data.keywords.join(", ")
            : "No keywords extracted.";
        document.getElementById("summary").innerText = data.summary || "No summary generated.";
        renderFindings(data.key_findings || []);
        showError("Paper analyzed successfully.");
    } catch (error) {
        console.error(error);
        showError(error.message || "Backend connection failed.");
        document.getElementById("keywords").innerText = "Upload failed.";
        document.getElementById("summary").innerText = "Upload failed.";
    } finally {
        setLoading(false);
    }
}
