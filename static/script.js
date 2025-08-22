document.getElementById("file-input").addEventListener("change", async function () {
    let file = this.files[0];
    let formData = new FormData();
    formData.append("file", file);

    let chatBox = document.getElementById("chat-box");
    let loadingSpinner = document.getElementById("loading-spinner");
    let chatwithtitle = document.getElementById("chat-with-title").innerHTML;
    chatBox.innerHTML += `<div class="message bot-message">⬆️ Uploading: ${file.name}...</div>`;
    loadingSpinner.style.display = "block";

    let response = await fetch("/upload/", { method: "POST", body: formData });
    let result = await response.json();
    chatwithtitle = "Chat with "+ file.name;
    console.log(chatwithtitle);
    document.getElementById("chat-with-title").innerHTML = chatwithtitle;
    loadingSpinner.style.display = "none";
    chatBox.innerHTML += `<div class="message bot-message">📌 Uploaded: ${result.filename}</div>`;

    // Show summary first
    chatBox.innerHTML += `<div class="message bot-message"><b>Summary:</b><br>${result.summary}</div>`;

    if (file.name.endsWith(".pdf")) {
        document.getElementById("pdf-viewer").src = `/uploads/${file.name}`;
    }
});

// Function to send message
async function sendMessage() {
    let questionInput = document.getElementById("question-input");
    let chatBox = document.getElementById("chat-box");
    let loadingSpinner = document.getElementById("loading-spinner");

    let question = questionInput.value;
    if (!question) return;

    chatBox.innerHTML += `<div class="message user-message"><b>You:</b> ${question}</div>`;
    questionInput.value = ""; // Clear input field
    loadingSpinner.style.display = "block";

    let formData = new URLSearchParams();
    formData.append("question", question);

    let response = await fetch("/ask/", { method: "POST", body: formData });
    let result = await response.json();

    loadingSpinner.style.display = "none";
    chatBox.innerHTML += `<div class="message bot-message">${result.answer}</div>`;
}

// Listen for Ctrl + Enter (or Cmd + Enter) to send the message
document.addEventListener('keydown', function(event) {
    const inputElement = document.getElementById("question-input");

    // Check if Ctrl (or Cmd on macOS) and Enter are pressed together
    if ((event.ctrlKey || event.metaKey) && event.key === 'Enter' && inputElement === document.activeElement) {
        sendMessage(); // Send message
    }
});

// Optionally, handle clicking "Send" button to also trigger sendMessage()
document.getElementById("ask-btn").addEventListener("click", function() {
    sendMessage(); // Trigger sendMessage function when the button is clicked
});
const resizer = document.getElementById("resizer");
const documentPreview = document.querySelector(".document-preview");
const chatContainer = document.querySelector(".chat-container");

let isResizing = false;

// Mouse down to start resizing
resizer.addEventListener('mousedown', (e) => {
    isResizing = true;
    document.body.style.userSelect = 'none'; // Disable text selection
    document.body.style.cursor = 'ew-resize'; // Set cursor to resizing
});

// Mouse move to resize
document.addEventListener('mousemove', (e) => {
    if (!isResizing) return;

    // Get the new width for the document preview
    let containerWidth = document.querySelector(".container").offsetWidth;
    let mouseX = e.clientX;

    // Calculate new widths in percentage
    let newDocWidth = (mouseX / containerWidth) * 100;
    let newChatWidth = 100 - newDocWidth;

    // Ensure the widths are within a reasonable range (30% - 70%)
    if (newDocWidth >= 30 && newDocWidth <= 70) {
        documentPreview.style.flexBasis = `${newDocWidth}%`;
        chatContainer.style.flexBasis = `${newChatWidth}%`;
    }
});

// Mouse up to stop resizing
document.addEventListener('mouseup', () => {
    isResizing = false;
    document.body.style.cursor = 'default'; // Reset cursor
    document.body.style.userSelect = 'auto'; // Re-enable text selection
});