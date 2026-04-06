const chatInput = document.getElementById("chatInput");
const sendBtn = document.getElementById("sendBtn");
const messagesBox = document.getElementById("messagesBox");
const agentStatus = document.getElementById("agentStatus");

/**
 * Auto-resize textarea
 */
chatInput.addEventListener("input", function() {
    this.style.height = 'auto';
    this.style.height = (this.scrollHeight) + 'px';
    if (this.scrollHeight > 200) {
        this.style.overflowY = 'auto';
    } else {
        this.style.overflowY = 'hidden';
    }
});

/**
 * Utility: Scroll to bottom
 */
const scrollToBottom = () => {
    messagesBox.scrollTop = messagesBox.scrollHeight;
};

/**
 * Append a message to the chat
 */
const appendMessage = (role, text, isError = false) => {
    const wrapper = document.createElement("div");
    wrapper.className = `message-wrapper ${role}`;
    
    const content = document.createElement("div");
    content.className = "message-content";
    
    const messageP = document.createElement("p");
    messageP.innerText = text;
    if (isError) messageP.style.color = "#ef4444";
    
    content.appendChild(messageP);
    
    const time = document.createElement("div");
    time.className = "message-time";
    time.innerText = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    content.appendChild(time);
    
    wrapper.appendChild(content);
    messagesBox.appendChild(wrapper);
    scrollToBottom();
};

/**
 * Show/Hide Typing Indicator
 */
let typingIndicator = null;
const showTyping = () => {
    if (typingIndicator) return;
    
    typingIndicator = document.createElement("div");
    typingIndicator.className = "message-wrapper bot typing-indicator";
    typingIndicator.innerHTML = `
        <div class="message-content" style="padding: 10px 20px;">
            <div class="typing">
                <div class="dot"></div>
                <div class="dot"></div>
                <div class="dot"></div>
            </div>
        </div>
    `;
    messagesBox.appendChild(typingIndicator);
    scrollToBottom();
    agentStatus.innerText = "Agent đang suy nghĩ...";
    agentStatus.style.color = "#6366f1";
};

const hideTyping = () => {
    if (typingIndicator) {
        typingIndicator.remove();
        typingIndicator = null;
    }
    agentStatus.innerText = "Đang hoạt động";
    agentStatus.style.color = "#22c55e";
};

/**
 * Send Message Logic
 */
const sendMessage = async () => {
    const message = chatInput.value.trim();
    if (!message) return;

    // Reset UI
    chatInput.value = "";
    chatInput.style.height = 'auto';
    
    // User message
    appendMessage("user", message);
    
    // Show loading
    sendBtn.disabled = true;
    showTyping();

    try {
        const response = await fetch("/api/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message }),
        });

        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }

        const data = await response.json();
        hideTyping();
        
        if (data.error) {
            appendMessage("bot", `Lỗi: ${data.error}`, true);
        } else {
            appendMessage("bot", data.answer);
        }
    } catch (error) {
        hideTyping();
        appendMessage("bot", "Lỗi kết nối máy chủ. Vui lòng kiểm tra backend.", true);
        console.error("Chat error:", error);
    } finally {
        sendBtn.disabled = false;
        chatInput.focus();
    }
};

// Event Listeners
sendBtn.addEventListener("click", sendMessage);

chatInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
    }
});

// Initial Focus
chatInput.focus();
