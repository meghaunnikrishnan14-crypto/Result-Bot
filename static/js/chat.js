const chatForm = document.getElementById('chatForm');
const messageInput = document.getElementById('messageInput');
const sendButton = document.getElementById('sendButton');
const messagesContainer = document.getElementById('messages');
const welcomeScreen = document.getElementById('welcomeScreen');
const chatScroll = document.getElementById('chatScroll');
const sidebar = document.getElementById('sidebar');
const sidebarOverlay = document.getElementById('sidebarOverlay');

let isLoading = false;

function escapeHtml(value) {
    const div = document.createElement('div');
    div.textContent = value;
    return div.innerHTML;
}

function formatMessage(value) {
    return escapeHtml(value).replace(/\n/g, '<br>');
}

function scrollToLatest() {
    requestAnimationFrame(() => {
        chatScroll.scrollTop = chatScroll.scrollHeight;
    });
}

function updateSendButton() {
    sendButton.disabled = isLoading || messageInput.value.trim().length === 0;
}

function resizeInput() {
    messageInput.style.height = 'auto';
    messageInput.style.height = `${Math.min(messageInput.scrollHeight, 128)}px`;
}

function showConversation() {
    welcomeScreen.classList.add('hidden');
    messagesContainer.classList.remove('hidden');
}

function addUserMessage(question) {
    showConversation();
    messagesContainer.insertAdjacentHTML('beforeend', `
        <div class="message-enter flex justify-end">
            <div class="max-w-[82%] rounded-lg rounded-br-sm bg-indigoPrimary px-4 py-3 text-sm leading-6 text-white shadow-sm sm:max-w-[70%]">
                ${formatMessage(question)}
            </div>
        </div>
    `);
    scrollToLatest();
}

function addAssistantMessage(answer) {
    messagesContainer.insertAdjacentHTML('beforeend', `
        <div class="message-enter flex items-start gap-3">
            <div class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-50 text-indigoPrimary">
                <i data-lucide="bot" class="h-4 w-4"></i>
            </div>
            <div class="max-w-[82%] rounded-lg rounded-tl-sm border border-slate-200 bg-white px-4 py-3 text-sm leading-6 text-slate-700 shadow-sm sm:max-w-[70%]">
                ${formatMessage(answer)}
            </div>
        </div>
    `);
    lucide.createIcons();
    scrollToLatest();
}

function addTypingIndicator() {
    const indicator = document.createElement('div');
    indicator.id = 'typingIndicator';
    indicator.className = 'message-enter flex items-start gap-3';
    indicator.innerHTML = `
        <div class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-50 text-indigoPrimary">
            <i data-lucide="bot" class="h-4 w-4"></i>
        </div>
        <div class="flex h-11 items-center gap-1 rounded-lg rounded-tl-sm border border-slate-200 bg-white px-4 shadow-sm" aria-label="Assistant is typing">
            <span class="typing-dot h-1.5 w-1.5 rounded-full bg-slate-400"></span>
            <span class="typing-dot h-1.5 w-1.5 rounded-full bg-slate-400"></span>
            <span class="typing-dot h-1.5 w-1.5 rounded-full bg-slate-400"></span>
        </div>
    `;
    messagesContainer.appendChild(indicator);
    lucide.createIcons();
    scrollToLatest();
}

function removeTypingIndicator() {
    document.getElementById('typingIndicator')?.remove();
}

async function sendQuestion(question) {
    const cleanedQuestion = question.trim();
    if (!cleanedQuestion || isLoading) return;

    addUserMessage(cleanedQuestion);
    messageInput.value = '';
    resizeInput();
    isLoading = true;
    updateSendButton();
    addTypingIndicator();

    try {
        const response = await fetch('/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ question: cleanedQuestion })
        });
        const data = await response.json();

        removeTypingIndicator();
        if (!response.ok) {
            addAssistantMessage(data.error || 'The chatbot could not answer right now. Please try again.');
            return;
        }
        addAssistantMessage(data.answer);
    } catch (error) {
        removeTypingIndicator();
        addAssistantMessage('Unable to connect to the chatbot. Please check that Ollama and the Flask server are running.');
    } finally {
        isLoading = false;
        updateSendButton();
        messageInput.focus();
    }
}

chatForm.addEventListener('submit', (event) => {
    event.preventDefault();
    sendQuestion(messageInput.value);
});

messageInput.addEventListener('input', () => {
    resizeInput();
    updateSendButton();
});

messageInput.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.shiftKey) {
        event.preventDefault();
        if (!sendButton.disabled) chatForm.requestSubmit();
    }
});

document.querySelectorAll('.suggestion-card').forEach((card) => {
    card.addEventListener('click', () => sendQuestion(card.dataset.question));
});

function openSidebar() {
    sidebar.classList.remove('-translate-x-full');
    sidebarOverlay.classList.remove('hidden');
}

function closeSidebar() {
    sidebar.classList.add('-translate-x-full');
    sidebarOverlay.classList.add('hidden');
}

document.getElementById('openSidebar').addEventListener('click', openSidebar);
document.getElementById('closeSidebar').addEventListener('click', closeSidebar);
sidebarOverlay.addEventListener('click', closeSidebar);

document.getElementById('newChatButton').addEventListener('click', () => {
    messagesContainer.innerHTML = '';
    messagesContainer.classList.add('hidden');
    welcomeScreen.classList.remove('hidden');
    messageInput.value = '';
    resizeInput();
    updateSendButton();
    closeSidebar();
});

lucide.createIcons();
updateSendButton();
