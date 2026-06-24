async function uploadFile() {

    const file = document.getElementById("pdfFile").files[0];

    if (!file) {
        alert("Please select a PDF file");
        return;
    }

    const formData = new FormData();
    formData.append("file", file);

    try {

        document.getElementById("filename").innerText =
            "Processing...";

        document.getElementById("pages").innerText =
            "Processing...";

        document.getElementById("summary").innerText =
            "Generating AI Summary...";

        const response = await fetch(
            "http://127.0.0.1:8000/upload",
            {
                method: "POST",
                body: formData
            }
        );

        const data = await response.json();

        if (data.status === "success") {

            document.getElementById("filename").innerText =
                data.file_name;

            document.getElementById("pages").innerText =
                data.pages;

            document.getElementById("summary").innerText =
                data.summary;

            alert("Paper analyzed successfully!");

        } else {

            alert("Error: " + data.message);

        }

    } catch (error) {

        console.error(error);

        alert("Backend connection failed");

    }

}