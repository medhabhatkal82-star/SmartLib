
/* =================================
   SMARTLIB CHAT AND HISTORY
================================= */

let conversations = [];

try {
    conversations = JSON.parse(
        localStorage.getItem("smartlibHistory") || "[]"
    );

    if (!Array.isArray(conversations)) {
        conversations = [];
    }
} catch (error) {
    conversations = [];
}

let currentConversationId = null;

/* SAVE HISTORY */

function saveHistory() {
    localStorage.setItem(
        "smartlibHistory",
        JSON.stringify(conversations)
    );

    displayHistory();
}

/* CREATE NEW CONVERSATION */

function newConversation() {
    currentConversationId = null;

    const chatBox = document.getElementById("chat-box");

    chatBox.innerHTML = `
        <div class="bot-message">
            Hello! Welcome to SmartLib.
            How can I help you find a book today?
        </div>
    `;

    document.getElementById("user-input").value = "";

    stopSpeaking();
}

/* GET CURRENT CONVERSATION */

function getCurrentConversation() {

    if (!currentConversationId) {

        currentConversationId = Date.now().toString();

        conversations.push({
            id: currentConversationId,
            title: "New Conversation",
            date: new Date().toLocaleString(),
            messages: []
        });
    }

    return conversations.find(
        conversation => conversation.id === currentConversationId
    );
}

/* DISPLAY CHAT HISTORY */

function displayHistory() {

    const historyList = document.getElementById("history-list");

    if (!historyList) return;

    historyList.innerHTML = "";

    if (conversations.length === 0) {
        historyList.innerHTML =
            "<p>No previous conversations yet.</p>";
        return;
    }

    conversations.slice().reverse().forEach(conversation => {

        const item = document.createElement("div");
        item.className = "history-item";

        const details = document.createElement("span");

        details.textContent =
            conversation.title + " | " + conversation.date;

        const openButton = document.createElement("button");
        openButton.textContent = "Open";

        openButton.onclick = function () {
            openConversation(conversation.id);
        };

        const deleteButton = document.createElement("button");
        deleteButton.textContent = "Delete";

        deleteButton.onclick = function () {
            deleteConversation(conversation.id);
        };

        item.appendChild(details);
        item.appendChild(openButton);
        item.appendChild(deleteButton);

        historyList.appendChild(item);
    });
}

/* OPEN PREVIOUS CONVERSATION */

function openConversation(id) {

    const conversation = conversations.find(
        item => item.id === id
    );

    if (!conversation) return;

    currentConversationId = id;

    const chatBox = document.getElementById("chat-box");
    chatBox.innerHTML = "";

    conversation.messages.forEach(message => {

        if (message.type === "user") {
            const div = document.createElement("div");
            div.className = "user-message";
            div.textContent = message.text;
            chatBox.appendChild(div);
        }

        if (message.type === "bot") {
            displayBotMessage(message.text);
        }

    });

    chatBox.scrollTop = chatBox.scrollHeight;
}

/* DELETE ONE CONVERSATION */

function deleteConversation(id) {

    conversations = conversations.filter(
        conversation => conversation.id !== id
    );

    if (currentConversationId === id) {
        currentConversationId = null;
        newConversation();
    }

    saveHistory();
}

/* CLEAR ALL HISTORY */

function clearHistory() {

    const confirmClear = confirm(
        "Are you sure you want to clear all chat history?"
    );

    if (!confirmClear) return;

    conversations = [];
    currentConversationId = null;

    localStorage.removeItem("smartlibHistory");

    newConversation();
    displayHistory();
}

/* =================================
   FORMAT BOT MESSAGE WITH LINKS
================================= */

function formatBotMessage(container, reply) {

    // Recognise both HTTP and HTTPS URLs.
    const urlPattern = /https?:\/\/[^\s<>"']+/gi;

    let lastIndex = 0;
    let match;

    while ((match = urlPattern.exec(reply)) !== null) {

        // Add normal text before the URL.
        container.appendChild(
            document.createTextNode(reply.substring(lastIndex, match.index))
        );

        // Remove trailing punctuation from the URL.
        let url = match[0];
        let punctuation = "";

        while (/[.,!?)]$/.test(url)) {
            punctuation = url.slice(-1) + punctuation;
            url = url.slice(0, -1);
        }

        try {

            const parsedUrl = new URL(url);

            // Accept HTTP or HTTPS Google Books links.
            if (
                (parsedUrl.protocol === "https:" ||
                 parsedUrl.protocol === "http:") &&
                (
                    parsedUrl.hostname === "play.google.com" ||
                    parsedUrl.hostname === "books.google.com"
                )
            ) {

                // Convert HTTP to HTTPS.
                parsedUrl.protocol = "https:";

                const link = document.createElement("a");

                link.href = parsedUrl.href;
                link.textContent = "Open in Google Books";
                link.target = "_blank";
                link.rel = "noopener noreferrer";

                link.style.color = "#2563eb";
                link.style.fontWeight = "bold";
                link.style.textDecoration = "underline";
                link.style.cursor = "pointer";

                container.appendChild(link);

            } else {

                container.appendChild(
                    document.createTextNode(url)
                );
            }

        } catch (error) {

            container.appendChild(
                document.createTextNode(url)
            );
        }

        container.appendChild(
            document.createTextNode(punctuation)
        );

        lastIndex = urlPattern.lastIndex;
    }

    // Add remaining text.
    container.appendChild(
        document.createTextNode(reply.substring(lastIndex))
    );
}

/* =================================
   BOOK LOCATION DISPLAY
================================= */

function displayBotMessage(reply) {

    const chatBox = document.getElementById("chat-box");

    const botDiv = document.createElement("div");
    botDiv.className = "bot-message";

    const rack = reply.match(/Rack(?:\s*(?:No\.?|Number))?\s*[:#-]\s*([^\n,]+)/i);

    const shelf = reply.match(/Shelf(?:\s*(?:No\.?|Number))?\s*[:#-]\s*([^\n,]+)/i);

    const row = reply.match(/Row(?:\s*(?:No\.?|Number))?\s*[:#-]\s*([^\n,]+)/i);

    if (rack && shelf && row) {

        const cleanReply = reply
            .replace(/Rack(?:\s*(?:No\.?|Number))?\s*[:#-]\s*[^\n,]+/i, "")
            .replace(/Shelf(?:\s*(?:No\.?|Number))?\s*[:#-]\s*[^\n,]+/i, "")
            .replace(/Row(?:\s*(?:No\.?|Number))?\s*[:#-]\s*[^\n,]+/i, "")
            .trim();

        if (cleanReply) {
            const messageText = document.createElement("p");
            formatBotMessage(messageText, cleanReply);
            botDiv.appendChild(messageText);
        }

        const locationCards = document.createElement("div");
        locationCards.className = "location-cards";

        const values = [
            { label: "Rack", value: rack[1].trim() },
            { label: "Shelf", value: shelf[1].trim() },
            { label: "Row", value: row[1].trim() }
        ];

        values.forEach(item => {

            const card = document.createElement("div");
            card.className = "location-card";

            const heading = document.createElement("span");
            heading.textContent = item.label;

            const value = document.createElement("strong");
            value.textContent = item.value;

            card.appendChild(heading);
            card.appendChild(value);

            locationCards.appendChild(card);
        });

        botDiv.appendChild(locationCards);

    } else {

        // Display normal answers and clickable Google Books links.
        formatBotMessage(botDiv, reply);
    }

    chatBox.appendChild(botDiv);

    chatBox.scrollTop = chatBox.scrollHeight;
}

/* =================================
   SEND CHAT MESSAGE
================================= */

async function sendMessage() {

    const input = document.getElementById("user-input");
    const chatBox = document.getElementById("chat-box");

    const message = input.value.trim();

    if (!message) return;

    const conversation = getCurrentConversation();
    const conversationId = conversation.id;

    const userDiv = document.createElement("div");
    userDiv.className = "user-message";
    userDiv.textContent = message;

    chatBox.appendChild(userDiv);

    conversation.messages.push({
        type: "user",
        text: message
    });

    if (conversation.messages.filter(m => m.type === "user").length === 1) {
        conversation.title = message.length > 35
            ? message.substring(0, 35) + "..."
            : message;
    }

    conversation.date = new Date().toLocaleString();

    saveHistory();

    input.value = "";

    try {

        const response = await fetch("/chat", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ message: message })
        });

        if (!response.ok) {
            throw new Error("Server error");
        }

        const data = await response.json();

        const savedConversation = conversations.find(
            item => item.id === conversationId
        );

        if (!savedConversation) return;

        savedConversation.messages.push({
            type: "bot",
            text: data.reply
        });

        saveHistory();

        if (currentConversationId === conversationId) {
            displayBotMessage(data.reply);
            speakText(data.reply);
        }

    } catch (error) {

        if (currentConversationId === conversationId) {

            const errorDiv = document.createElement("div");
            errorDiv.className = "bot-message";

            errorDiv.textContent =
                "Sorry, something went wrong. Please try again.";

            chatBox.appendChild(errorDiv);
        }
    }

    if (currentConversationId === conversationId) {
        chatBox.scrollTop = chatBox.scrollHeight;
    }
}

/* =================================
   TEXT TO SPEECH
================================= */

function speakText(text) {

    if (!("speechSynthesis" in window)) {

        document.getElementById("voice-status").textContent =
            "Voice output is not supported in this browser.";

        return;
    }

    window.speechSynthesis.cancel();

    // Avoid reading the long URLs aloud.
    const cleanText = text.replace(/https?:\/\/\S+/gi, "Preview book");

    const speech = new SpeechSynthesisUtterance(cleanText);

    speech.lang = "en-IN";
    speech.rate = 1;
    speech.pitch = 1;

    speech.onstart = function () {
        document.getElementById("voice-status").textContent =
            "🔊 SmartLib is speaking...";
    };

    speech.onend = function () {
        document.getElementById("voice-status").textContent =
            "Voice reply completed.";
    };

    window.speechSynthesis.speak(speech);
}

/* STOP VOICE REPLY */

function stopSpeaking() {

    if ("speechSynthesis" in window) {

        window.speechSynthesis.cancel();

        document.getElementById("voice-status").textContent =
            "Voice reply stopped.";
    }
}

/* =================================
   VOICE INPUT
================================= */

function startVoiceInput() {

    const SpeechRecognition =
        window.SpeechRecognition ||
        window.webkitSpeechRecognition;

    const status = document.getElementById("voice-status");
    const input = document.getElementById("user-input");
    const micButton = document.getElementById("mic-button");

    if (!SpeechRecognition) {

        status.textContent =
            "Voice input is not supported. Please try Chrome or Edge.";

        return;
    }

    const recognition = new SpeechRecognition();

    recognition.lang = "en-IN";
    recognition.continuous = false;
    recognition.interimResults = false;

    status.textContent = "🎙️ Listening... Speak now";
    micButton.textContent = "🔴";

    recognition.onresult = function (event) {

        const spokenText = event.results[0][0].transcript;

        input.value = spokenText;

        status.textContent =
            "✅ Voice converted to text! Click Send.";
    };

    recognition.onerror = function (event) {
        status.textContent = "Voice error: " + event.error;
    };

    recognition.onend = function () {
        micButton.textContent = "🎤";
    };

    try {
        recognition.start();
    } catch (error) {

        status.textContent =
            "Could not start microphone. Please try again.";

        micButton.textContent = "🎤";
    }
}

/* LOAD HISTORY WHEN PAGE OPENS */

document.addEventListener("DOMContentLoaded", function () {
    displayHistory();
});

/* =================================
   FLOATING CHATBOT OPEN / CLOSE
================================= */

function toggleChatbot() {

    const popup = document.getElementById("chat-popup");

    if (!popup) return;

    popup.classList.toggle("open");

    if (popup.classList.contains("open")) {
        document.getElementById("user-input").focus();
    }
}